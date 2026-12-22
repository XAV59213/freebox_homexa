"""Capteurs des enregistrements TV.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
"""
from __future__ import annotations

from datetime import datetime

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .pvr_api import parse_aliases
from .pvr_const import (
    ACTIVE_STATES,
    CONF_PVR_CHANNEL_ALIASES,
    FAILED_STATES,
    FINISHED_LIMIT,
    RUNNING_STATES,
    UPCOMING_STATES,
    margin_after,
    margin_before,
    options_map,
)
from .pvr_coordinator import PvrCoordinator, PvrData
from .pvr_guide import guide_channel_names
from .pvr_repeat import RepeatManager, RepeatRule
from .router import FreeboxRouter


def _iso(stamp: object) -> str | None:
    if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or not stamp:
        return None
    return dt_util.as_local(dt_util.utc_from_timestamp(int(stamp))).isoformat()


def _stamp(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return int(value)


def record_to_attr(record: dict[str, object], poster: str | None = None) -> dict[str, object]:
    """Version lisible d'un enregistrement, sans chemin de fichier ni URL d'API."""
    subtitle = record.get("subname")
    return {
        "id": record.get("id"),
        "name": record.get("name"),
        "subname": subtitle if isinstance(subtitle, str) and subtitle else None,
        "channel_name": record.get("channel_name"),
        "channel_uuid": record.get("channel_uuid"),
        "start": _iso(record.get("start")),
        "end": _iso(record.get("end")),
        "start_ts": record.get("start"),
        "end_ts": record.get("end"),
        "state": record.get("state"),
        "error": record.get("error") if isinstance(record.get("error"), str) else None,
        "conflict": record.get("conflict") is True,
        "poster": poster,
    }


def _upcoming(records: list[dict[str, object]], *, with_paused: bool) -> list[dict[str, object]]:
    states = UPCOMING_STATES if with_paused else ACTIVE_STATES
    now = int(dt_util.utcnow().timestamp())
    selected: list[dict[str, object]] = []
    for record in records:
        state = record.get("state")
        if state not in states:
            continue
        if state == "disabled" and _stamp(record.get("end")) <= now:
            continue
        selected.append(record)
    return selected


class PvrEntity(CoordinatorEntity[PvrCoordinator]):
    """Entité PVR rattachée au Freebox Server, identifiant nouveau."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: PvrCoordinator, router: FreeboxRouter, suffix: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{router.mac}_pvr_{suffix}"
        self._attr_device_info = router.device_info

    def _snapshot(self) -> PvrData | None:
        if not self.coordinator.last_update_success:
            return None
        try:
            data = self.coordinator.data
        except Exception:
            return None
        return data if isinstance(data, PvrData) else None


class PvrScheduledSensor(PvrEntity, SensorEntity):
    """Nombre d'enregistrements à venir, avec la liste en attribut."""

    _attr_translation_key = "pvr_scheduled"
    _attr_icon = "mdi:record-rec"
    _unrecorded_attributes = frozenset({
        "records", "repeats", "failed", "guide_channels", "recordings", "margins",
    })

    def __init__(self, coordinator: PvrCoordinator, router: FreeboxRouter) -> None:
        super().__init__(coordinator, router, "scheduled")

    @property
    def native_value(self) -> int | None:
        data = self._snapshot()
        if data is None:
            return None
        return len(_upcoming(data.records, with_paused=False))

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        data = self._snapshot()
        if data is None:
            return {
                "homexa_pvr": "scheduled",
                "permission_missing": self.coordinator.permission_missing,
            }
        options = options_map(self.coordinator.config_entry)
        aliases = parse_aliases(
            options.get(CONF_PVR_CHANNEL_ALIASES) if isinstance(options.get(CONF_PVR_CHANNEL_ALIASES), str) else ""
        )
        repeats = self.coordinator.repeats

        def _one(record: dict[str, object]) -> dict[str, object]:
            poster = self.coordinator.posters.find(
                record.get("channel_uuid") if isinstance(record.get("channel_uuid"), str) else None,
                record.get("channel_name"),
                record.get("start"),
                record.get("end"),
            )
            attr = record_to_attr(record, poster)
            rule = repeats.rule_for_record(record.get("id"))
            attr["repeat_id"] = rule.id if rule else None
            return attr

        upcoming = _upcoming(data.records, with_paused=True)
        finished_items: list[dict[str, object]] = []
        for record in data.finished[:FINISHED_LIMIT]:
            item = record_to_attr(record, self.coordinator.posters.find(
                record.get("channel_uuid") if isinstance(record.get("channel_uuid"), str) else None,
                record.get("channel_name"),
                record.get("start"),
                record.get("end"),
            ))
            duration = record.get("duration")
            if not isinstance(duration, int) or isinstance(duration, bool):
                start_ts, end_ts = _stamp(record.get("start")), _stamp(record.get("end"))
                duration = end_ts - start_ts if end_ts > start_ts else None
            item["duration"] = duration
            size = record.get("byte_size")
            item["byte_size"] = size if isinstance(size, int) and not isinstance(size, bool) else None
            finished_items.append(item)
        return {
            "homexa_pvr": "scheduled",
            "permission_missing": self.coordinator.permission_missing,
            "records": [_one(record) for record in upcoming],
            "paused": sum(1 for record in upcoming if record.get("state") == "disabled"),
            "repeats": [_repeat_attr(rule, repeats) for rule in repeats.rules],
            "conflicts": sum(1 for record in _upcoming(data.records, with_paused=False) if record.get("conflict") is True),
            "failed": [record_to_attr(record) for record in data.records if record.get("state") in FAILED_STATES][-5:],
            "guide_channels": guide_channel_names(
                self.coordinator.hass, self.coordinator.config_entry.entry_id, data.channels, aliases
            ),
            "margins": {"before": margin_before(options), "after": margin_after(options)},
            "recordings": finished_items,
            "total_size": _total_size(data.finished),
        }


def _total_size(records: list[dict[str, object]]) -> int:
    total = 0
    for record in records:
        size = record.get("byte_size")
        if isinstance(size, bool) or size is None:
            continue
        if isinstance(size, (int, float)):
            total += int(size)
        elif isinstance(size, str) and size.strip().isdigit():
            total += int(size.strip())
    return total


def _repeat_attr(rule: RepeatRule, repeats: RepeatManager) -> dict[str, object]:
    return {
        "id": rule.id,
        "title": rule.title,
        "channel_name": rule.channel_name,
        "channel_uuid": rule.channel_uuid,
        "weekday": rule.weekday,
        "time": rule.time,
        "duration": rule.duration,
        "next_start_ts": repeats.next_occurrence(rule),
        "paused": rule.paused,
    }


class PvrNextSensor(PvrEntity, SensorEntity):
    """Heure de début du prochain enregistrement."""

    _attr_translation_key = "pvr_next"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator: PvrCoordinator, router: FreeboxRouter) -> None:
        super().__init__(coordinator, router, "next")

    def _next(self) -> dict[str, object] | None:
        data = self._snapshot()
        if data is None:
            return None
        for record in data.records:
            if record.get("state") == "waiting_start_time":
                return record
        return None

    @property
    def native_value(self) -> datetime | None:
        record = self._next()
        if record is None:
            return None
        stamp = record.get("start")
        if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or not stamp:
            return None
        return dt_util.utc_from_timestamp(int(stamp))

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        record = self._next()
        if record is None:
            return {"homexa_pvr": "next"}
        attr = record_to_attr(record)
        attr["homexa_pvr"] = "next"
        return attr


class PvrRecordingBinarySensor(PvrEntity, BinarySensorEntity):
    """Vrai pendant un enregistrement en cours."""

    _attr_translation_key = "pvr_recording"
    _attr_icon = "mdi:record-circle"

    def __init__(self, coordinator: PvrCoordinator, router: FreeboxRouter) -> None:
        super().__init__(coordinator, router, "recording")

    def _running(self) -> list[dict[str, object]]:
        data = self._snapshot()
        if data is None:
            return []
        return [record for record in data.records if record.get("state") in RUNNING_STATES]

    @property
    def is_on(self) -> bool | None:
        if self._snapshot() is None:
            return None
        return bool(self._running())

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {"homexa_pvr": "recording", "records": [record_to_attr(record) for record in self._running()]}


def _coordinator(router: FreeboxRouter) -> PvrCoordinator | None:
    value = getattr(router, "pvr", None)
    return value if isinstance(value, PvrCoordinator) else None


def pvr_sensors(router: FreeboxRouter) -> list[SensorEntity]:
    """Capteurs créés seulement si l'option PVR a démarré un coordinateur."""
    coordinator = _coordinator(router)
    if coordinator is None:
        return []
    return [PvrScheduledSensor(coordinator, router), PvrNextSensor(coordinator, router)]


def pvr_binary_sensors(router: FreeboxRouter) -> list[BinarySensorEntity]:
    coordinator = _coordinator(router)
    if coordinator is None:
        return []
    return [PvrRecordingBinarySensor(coordinator, router)]
