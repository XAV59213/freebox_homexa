"""Coordinateur des enregistrements TV.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .pvr_api import FreeboxPvrClient, FreeboxPvrError, PermissionMissing, parse_aliases
from .pvr_const import CHANNELS_REFRESH, CONF_PVR_CHANNEL_ALIASES, SCAN_INTERVAL, options_map
from .pvr_guide import GuideHost, async_check_guide, guide_programs
from .pvr_issues import async_clear_pvr_permission_issue, async_pvr_permission_issue
from .pvr_posters import PosterMemory
from .pvr_repeat import RepeatManager

_LOGGER = logging.getLogger(__name__)


@dataclass
class PvrData:
    """Instantané des enregistrements et des chaînes."""

    records: list[dict[str, object]] = field(default_factory=list)
    finished: list[dict[str, object]] = field(default_factory=list)
    channels: dict[str, dict[str, object]] = field(default_factory=dict)


class PvrCoordinator(DataUpdateCoordinator[PvrData]):
    """Interroge le PVR. Une erreur ne sort pas de ce coordinateur."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: FreeboxPvrClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{entry.entry_id}_pvr",
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self.repeats = RepeatManager(hass, entry.entry_id)
        self.posters = PosterMemory(hass, entry.entry_id)
        self._channels: dict[str, dict[str, object]] = {}
        self._channels_at: datetime | None = None
        self.permission_missing = False
        self._last_finished: list[dict[str, object]] = []
        self._last_records: list[dict[str, object]] = []
        self.finished_error_type: str | None = None
        self.finished_error_code: str | None = None
        self.default_disk_present = False
        self._finished_warning: str | None = None
        self.guide = GuideHost(hass, entry.entry_id, options_map(entry), client, self.repeats)

        async def _refresh() -> None:
            await self.async_request_refresh()

        self.guide.refresh = _refresh

    async def async_refresh_channels(self) -> None:
        self._channels = await self.client.get_channels()
        self._channels_at = dt_util.utcnow()

    async def _async_update_data(self) -> PvrData:
        self.guide.options = options_map(self.config_entry)
        try:
            if (
                not self._channels
                or self._channels_at is None
                or dt_util.utcnow() - self._channels_at > CHANNELS_REFRESH
            ):
                await self.async_refresh_channels()
            records = await self.client.get_records()
            if self.repeats.rules and await self.repeats.async_ensure(self.client, records):
                records = await self.client.get_records()
            if self.repeats.rules and await async_check_guide(self.guide, records, self._channels):
                records = await self.client.get_records()
        except PermissionMissing as err:
            self.permission_missing = True
            async_pvr_permission_issue(self.hass, self.config_entry.entry_id)
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="pvr_permission_missing") from err
        except FreeboxPvrError as err:
            _LOGGER.warning("PVR : relevé impossible (%s)", type(err).__name__)
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="pvr_api_error",
                translation_placeholders={"error": type(err).__name__},
            ) from err
        except Exception as err:
            _LOGGER.warning("PVR : erreur inattendue (%s)", type(err).__name__)
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="pvr_api_error",
                translation_placeholders={"error": type(err).__name__},
            ) from err
        self.permission_missing = False
        async_clear_pvr_permission_issue(self.hass, self.config_entry.entry_id)
        self._last_records = records
        records.sort(key=lambda record: int(record["start"]) if isinstance(record.get("start"), int) else 0)
        try:
            self.posters.learn(records, guide_programs(
                self.hass, self.config_entry.entry_id, self._channels, _aliases(self.guide.options)
            ))
            await self.posters.async_save_if_needed()
        except Exception:
            _LOGGER.debug("PVR : mémorisation des affiches impossible")
        try:
            finished = await self.client.get_finished()
        except FreeboxPvrError as err:
            self.finished_error_type = type(err).__name__
            self.finished_error_code = err.code if isinstance(err.code, str) else None
            signature = f"{self.finished_error_type}:{self.finished_error_code or ''}"
            if self._finished_warning != signature:
                _LOGGER.warning(
                    "PVR : enregistrements terminés illisibles (%s, %s)",
                    self.finished_error_type,
                    self.finished_error_code or "sans_code",
                )
                self._finished_warning = signature
            finished = list(self._last_finished)
        else:
            self.finished_error_type = None
            self.finished_error_code = None
            self._finished_warning = None
        try:
            media, _path = await self.client.get_destination()
            self.default_disk_present = bool(media)
        except FreeboxPvrError:
            self.default_disk_present = False
        finished.sort(key=lambda record: int(record["start"]) if isinstance(record.get("start"), int) and not isinstance(record.get("start"), bool) else 0, reverse=True)
        self._last_finished = finished
        return PvrData(records=records, channels=dict(self._channels), finished=finished)


def _aliases(options: dict[str, object]) -> dict[str, str]:
    raw = options.get(CONF_PVR_CHANNEL_ALIASES)
    return parse_aliases(raw if isinstance(raw, str) else "")
