"""Freebox Player (Delta / Devialet / Mini 4K) media player."""

from __future__ import annotations

from functools import partial
from collections.abc import Iterable

import logging
import math
from typing import TYPE_CHECKING, Any

from homeassistant.components.media_player import (
    MediaPlayerEntity,
)
if TYPE_CHECKING:
    from freebox_api.access import Access
    from homeassistant.components.media_player.const import MediaPlayerDeviceClass, MediaPlayerEntityFeature, MediaPlayerState
else:
    from homeassistant.components.media_player import MediaPlayerDeviceClass, MediaPlayerEntityFeature, MediaPlayerState
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .discovery import DiscoveryCandidate, async_setup_discovery
from .const import DOMAIN, URL_BASE, option_remote_code
from .registry_compat import _UNSET, build_device_info
from .availability import FreeboxReachableMixin
from .player_airmedia import (
    VOICEMAIL_MARKER,
    VOICEMAIL_TITLE,
    PlayerPlaybackError,
    async_open_player_audio,
    async_stop_player_audio,
    is_http_audio,
    remember_player_source,
    take_player_source,
)
from .player_audio import (
    PLAYER_AUDIO_MARKER,
    PLAYER_AUDIO_TITLE,
    async_host_http_audio,
    async_host_sound,
    bundled_sound_name,
)
from .player_diagnostics import cache_player_schema
from .player_remote import async_send_player_keys, filter_ready_players
from .router import FreeboxConfigEntry, FreeboxRouter
from .tv_guide import tnt_artwork_url

from .errors import async_action_errors

_LOGGER = logging.getLogger(__name__)

PLAYER_FEATURES = (
    MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.SELECT_SOURCE
    | MediaPlayerEntityFeature.PLAY_MEDIA
)

COMMON_SOURCES: dict[str, dict[str, str]] = {
    "TV": {"url": "tv:", "remote": "tv"},
    "HDMI (CEC)": {"url": "tv:", "remote": "tv"},
    "YouTube": {"url": "https://www.youtube.com"},
    "Netflix": {"url": "https://www.netflix.com"},
    "Navigateur": {"url": "https://www.google.com"},
}

MINI_4K_SOURCES = ["TV", "HDMI (CEC)", "YouTube", "Navigateur"]
DEVIALET_SOURCES = ["TV", "HDMI (CEC)", "YouTube", "Netflix", "Navigateur"]

MINI_4K_MODELS = {"fbx6lc", "freebox_mini", "mini4k", "mini_4k", "stb_mini"}
DEVIALET_MODELS = {"fbx7hd-delta", "stb_v7", "fbx7hd-one"}
from .player_status import API_VERSION_FALLBACKS, async_read_player_status

# Icônes carrées embarquées dans frontend/ (servies via URL_BASE, sans hotlink).
# youtube.png 256x256 (source brands.home-assistant.io/youtube/icon.png).
# netflix.png 1024x1024 (source Wikimedia Commons Netflix-new-icon.png).
# L'artwork TNT reste prioritaire en live TV.
APP_ARTWORK_URLS = {
    "YouTube": f"{URL_BASE}/youtube.png",
    "Netflix": f"{URL_BASE}/netflix.png",
}



def _normalize_api_version(raw: Any) -> str:
    text = str(raw or "6").strip().lower()
    if text.startswith("v"):
        text = text[1:]
    major = text.split(".")[0] or "6"
    return f"v{major}"


def _player_kind(player: dict[str, Any]) -> str:
    model = str(player.get("device_model") or player.get("stb_type") or "").lower()
    name = str(player.get("device_name") or player.get("name") or "").lower()
    if model in DEVIALET_MODELS or "delta" in model or "devialet" in name:
        return "devialet"
    if model in MINI_4K_MODELS or "mini" in model or "mini 4k" in name or "mini4k" in name:
        return "mini4k"
    if "pop" in model or "pop" in name:
        return "pop"
    return "player"


def _player_model(player: dict[str, Any]) -> str:
    kind = _player_kind(player)
    if kind == "devialet":
        return "Freebox Player Devialet"
    if kind == "mini4k":
        return "Freebox Mini 4K"
    if kind == "pop":
        return "Freebox Player Pop"
    return player.get("device_model") or player.get("stb_type") or "Freebox Player"


def player_device_info(router: FreeboxRouter, player: dict[str, Any]) -> DeviceInfo:
    player_id = player["id"]
    name = player.get("device_name") or player.get("name") or f"Freebox Player {player_id}"
    mac = player.get("mac")
    # Service de premier niveau : pas de via_device (retiré par le nettoyage différé).
    router.player_identifiers.add(f"player_{player_id}")
    return build_device_info(
        identifiers={(DOMAIN, f"player_{player_id}")},
        manufacturer="Freebox SAS",
        model=_player_model(player),
        name=name,
        connections={("mac", mac)} if isinstance(mac, str) and mac else _UNSET,
    )


# Une seule action / mise à jour à la fois vers la Freebox pour cette plateforme.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: FreeboxConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    router: FreeboxRouter = entry.runtime_data
    router.player_discovery_active = True
    if not router.players_initialized:
        await router.async_update_players()

    def candidates() -> Iterable[DiscoveryCandidate]:
        valid_players, _ = filter_ready_players(router.players, log_skipped=False)
        for player in valid_players:
            yield str(player["id"]), partial(FreeboxPlayerMediaPlayer, router, player, entry)

    async_setup_discovery(hass, entry, router, [router.signal_players_update], candidates, async_add_entities)


class FreeboxPlayerMediaPlayer(FreeboxReachableMixin, MediaPlayerEntity):
    """Contrôle du Freebox Player via l'API Player Freebox OS."""

    _attr_device_class = MediaPlayerDeviceClass.TV
    _attr_supported_features = PLAYER_FEATURES
    _attr_has_entity_name = True
    _attr_name = None
    _attr_volume_step = 0.05

    def __init__(
        self,
        router: FreeboxRouter,
        player: dict[str, Any],
        entry: ConfigEntry,
    ) -> None:
        self._router = router
        self._entry = entry
        self._player = player
        self._player_id = player["id"]
        self._kind = _player_kind(player)
        self._api_version = _normalize_api_version(player.get("api_version"))
        self._attr_unique_id = f"{router.mac}_player_{self._player_id}"
        self._attr_device_info = player_device_info(router, player)
        self._attr_available = bool(player.get("reachable", True))
        self._attr_source = None
        self._channel_number: int | str | None = None
        if self._kind == "mini4k":
            self._attr_source_list = list(MINI_4K_SOURCES)
        else:
            self._attr_source_list = list(DEVIALET_SOURCES)

    @property
    def translation_key(self) -> str | None:
        """Source is not the on/off state; expose its current frontend icon key."""
        return {"YouTube": "player_youtube", "Netflix": "player_netflix"}.get(self._attr_source or "")

    def _sync_icon_metadata(self) -> None:
        """Update only integration-owned metadata on a source transition."""
        entry = getattr(self, "registry_entry", None)
        if entry is None or entry.translation_key == self.translation_key:
            return
        from homeassistant.helpers import entity_registry as er
        self.registry_entry = er.async_get(self.hass).async_update_entity(
            self.entity_id, translation_key=self.translation_key
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._sync_icon_metadata()
        key = str(self._player_id)
        self._router.player_status_providers.add(key)
        self.async_on_remove(lambda: self._router.player_status_providers.discard(key))

    @property
    def _remote_code(self) -> str | None:
        return option_remote_code(self._entry, self._player_id)

    def _path(self, suffix: str, version: str | None = None) -> str:
        return f"player/{self._player_id}/api/{version or self._api_version}/{suffix}"

    @property
    def _access(self) -> Access:
        return self._router._api.player._access

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "player_id": self._player_id,
            "api_version": self._api_version,
            "player_model": _player_model(self._player),
            "channel_number": self._channel_number,
            "hdmi_note": "HDMI (CEC) réveille la TV sur la sortie du Player, ce n'est pas une entrée HDMI de la TV.",
        }

    async def _get(self, suffix: str) -> Any:
        return await self._access.get(self._path(suffix))

    async def _put(self, suffix: str, data: dict[str, Any]) -> Any:
        return await self._access.put(self._path(suffix), data)

    async def _post(self, suffix: str, data: dict[str, Any]) -> Any:
        return await self._access.post(self._path(suffix), data)

    async def _command(self, name: str) -> None:
        try:
            await self._post("control/mediactrl", {"cmd": name})
        except Exception:
            # Preserve the established firmware compatibility fallback, but let its
            # failure reach the user-facing error boundary instead of false success.
            await self._post("control/mediactrl", {"name": name})

    def _require_remote_code(self) -> str:
        code = self._remote_code
        if not code:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="remote_code_missing",
                translation_placeholders={"player": str(self._player_id)},
            )
        return str(code)

    async def _send_remote(self, key: str) -> None:
        failures = await async_send_player_keys(
            self._router, self._require_remote_code(), [key], player_id=self._player_id
        )
        if failures:
            raise failures[0][1]

    async def async_update(self) -> None:
        status, self._api_version = await async_read_player_status(
            self._router, self._player_id, self._api_version
        )

        if status is None:
            cache_player_schema(self._router, self._player_id, None, "unavailable")
            # A previously confirmed standby remains controllable through the
            # existing Server remote channel, but never infer off on first contact.
            self._attr_available = (self._attr_state == MediaPlayerState.OFF
                                    and self._remote_code is not None)
            self._router.note_source(("player", self._player_id), self._attr_available, "Player")
            self._router.player_status_available[str(self._player_id)] = self._attr_available
            async_dispatcher_send(self._router.hass, self._router.signal_device_update)
            return

        cache_player_schema(self._router, self._player_id, status, "received")
        self._attr_available = status.get("reachable") is not False
        # Devialet : champs observés dans /player/{id}/api/{version}/status/.
        # Les formats plats restent prioritaires pour les autres firmwares.
        def as_dict(value: Any) -> dict[str, Any]:
            return value if isinstance(value, dict) else {}

        foreground = as_dict(status.get("foreground_app"))
        context = as_dict(foreground.get("context"))
        channel = as_dict(context.get("channel"))
        nested_state = as_dict(as_dict(status.get("player")).get("state"))
        power = str(status.get("power_state") or status.get("power") or "").lower()
        playback = str(
            status.get("playback_state")
            or status.get("state")
            or status.get("playback")
            or nested_state.get("playback_state")
            or ""
        ).lower()

        if power in {"standby", "stopped", "off"}:
            self._attr_state = MediaPlayerState.OFF
        elif playback in {"playing", "play"}:
            self._attr_state = MediaPlayerState.PLAYING
        elif playback in {"paused", "pause"}:
            self._attr_state = MediaPlayerState.PAUSED
        elif power in {"running", "on"}:
            self._attr_state = MediaPlayerState.ON
        elif playback in {"stopped", "stop", "idle"}:
            self._attr_state = MediaPlayerState.IDLE
        else:
            self._attr_state = None

        if self._attr_state == MediaPlayerState.OFF:
            self._router._player_standby.add(str(self._player_id))
        else:
            self._router._player_standby.discard(str(self._player_id))
        if self._attr_state == MediaPlayerState.OFF and self._remote_code is not None:
            self._attr_available = True
        self._router.note_source(("player", self._player_id), self._attr_available, "Player")
        self._router.player_status_available[str(self._player_id)] = self._attr_available
        async_dispatcher_send(self._router.hass, self._router.signal_device_update)

        volume = status.get("volume")
        if volume is None:
            try:
                vol_data = await self._get("control/volume") or {}
                volume = vol_data.get("volume")
                if status.get("mute") is None:
                    status["mute"] = vol_data.get("mute")
            except Exception:
                volume = None
        self._attr_volume_level = None
        if (
            isinstance(volume, (int, float))
            and not isinstance(volume, bool)
            and math.isfinite(volume)
        ):
            self._attr_volume_level = max(0.0, min(1.0, float(volume) / 100.0))

        mute = status.get("mute")
        self._attr_is_volume_muted = (
            bool(mute) if isinstance(mute, (bool, int)) and mute in (0, 1) else None
        )

        title = (
            status.get("title")
            or status.get("program_name")
            or as_dict(status.get("cur_info")).get("title")
        )
        channel_name = channel.get("channelName")
        self._attr_media_channel = channel_name if isinstance(channel_name, str) else None
        number = channel.get("channelNumber")
        self._channel_number = (
            number if isinstance(number, (int, str)) and not isinstance(number, bool) else None
        )
        # Une chaîne n'est pas un titre d'émission : simple repli d'affichage.
        self._attr_media_title = title or self._attr_media_channel
        current = (
            status.get("app") or status.get("source") or status.get("uri")
            or foreground.get("cur_url") or foreground.get("package")
        )
        self._attr_source = None
        self._attr_media_image_url = None
        if self._attr_state == MediaPlayerState.OFF:
            self._attr_media_title = None
            self._attr_media_content_id = None
            self._attr_media_channel = None
            self._channel_number = None
            self._sync_icon_metadata()
            return
        foreground_url = foreground.get("cur_url") if isinstance(foreground, dict) else None
        shown = " ".join(
            part for part in (foreground_url, current if isinstance(current, str) else "") if part
        )
        voice = VOICEMAIL_MARKER in shown
        hosted_audio = PLAYER_AUDIO_MARKER in shown
        ours = voice or hosted_audio
        if isinstance(current, str) and (
            current.startswith("tv:") or current == "fr.freebox.tv"
        ):
            self._attr_source = "TV"
        elif isinstance(current, str) and "youtube" in current.lower():
            self._attr_source = "YouTube"
        elif isinstance(current, str) and "netflix" in current.lower():
            self._attr_source = "Netflix"
        elif current and not ours:
            self._attr_source = str(current)
        # Repli UX uniquement : nom de l'application déjà reconnue, jamais un
        # titre de vidéo inventé. La chaîne TV (ex. BFM TV) reste prioritaire.
        if not self._attr_media_title and self._attr_source in {"YouTube", "Netflix"}:
            self._attr_media_title = self._attr_source
        # Artwork : TNT prioritaire en TV ; sinon logos publics YouTube/Netflix
        # (pas de miniature de vidéo inventée).
        if self._attr_source == "TV":
            hass = getattr(self, "hass", None)
            if hass is not None:
                self._attr_media_image_url = tnt_artwork_url(
                    hass,
                    channel_name=self._attr_media_channel,
                    channel_number=self._channel_number,
                )
        elif self._attr_source in APP_ARTWORK_URLS:
            self._attr_media_image_url = APP_ARTWORK_URLS[self._attr_source]
        if voice:
            self._attr_media_content_id = VOICEMAIL_MARKER
            self._attr_media_title = VOICEMAIL_TITLE
        elif hosted_audio:
            self._attr_media_content_id = PLAYER_AUDIO_MARKER
            self._attr_media_title = PLAYER_AUDIO_TITLE
        else:
            self._attr_media_content_id = None

        self._sync_icon_metadata()

    @async_action_errors
    async def async_set_volume_level(self, volume: float) -> None:
        if isinstance(volume, bool) or not isinstance(volume, (int, float)) or not math.isfinite(volume) or not 0 <= volume <= 1:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_action_value"
            )
        await self._put("control/volume", {"volume": int(round(volume * 100))})

    @async_action_errors
    async def async_mute_volume(self, mute: bool) -> None:
        if not isinstance(mute, bool):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_action_value"
            )
        await self._put("control/volume", {"mute": mute})

    @async_action_errors
    async def async_media_play(self) -> None:
        await self._command("play")

    @async_action_errors
    async def async_media_pause(self) -> None:
        await self._command("pause")

    @async_action_errors
    async def async_media_stop(self) -> None:
        key = self.entity_id or str(self._player_id)
        ours = self._attr_media_content_id == VOICEMAIL_MARKER
        previous = take_player_source(key) if ours else ""
        if ours:
            await async_stop_player_audio(self._router)
        await self._command("stop")
        if previous and previous in COMMON_SOURCES:
            await self.async_select_source(previous)

    @async_action_errors
    async def async_media_next_track(self) -> None:
        await self._command("next")

    @async_action_errors
    async def async_media_previous_track(self) -> None:
        await self._command("prev")

    @async_action_errors
    async def async_select_source(self, source: str) -> None:
        spec = COMMON_SOURCES.get(source)
        if not spec:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_source"
            )
        if spec.get("url"):
            await self._post("control/open", {"url": spec["url"]})
        if spec.get("remote"):
            await self._send_remote(spec["remote"])
        self._attr_source = source
        self.async_write_ha_state()

    def _airmedia_name(self) -> str:
        for key in ("device_name", "name"):
            raw = self._player.get(key)
            if isinstance(raw, str) and raw.strip():
                return raw.strip()
        return ""

    async def _open_audio(self, url: str, marker: str) -> None:
        remember_player_source(self.entity_id or str(self._player_id), self._attr_source)
        try:
            await async_open_player_audio(
                self._router,
                self._numeric_player_id(),
                self._api_version,
                url,
                marker=marker,
                device_name=self._airmedia_name(),
            )
        except PlayerPlaybackError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=(
                    "player_audio_silent" if err.kind == "silent" else "player_audio_refused"
                ),
            ) from err

    def _numeric_player_id(self) -> int:
        raw = self._player_id
        if isinstance(raw, int) and not isinstance(raw, bool):
            return raw
        if isinstance(raw, str) and raw.isdigit():
            return int(raw)
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="player_audio_refused"
        )

    async def _playable(self, media_type: str, media_id: str) -> tuple[str, str]:
        """Résout une source média, puis une URL Home Assistant, sans toucher à ``tv:``."""
        from homeassistant.components import media_source
        from homeassistant.components.media_player.browse_media import (
            async_process_play_media_url,
        )

        resolved_type = media_type if isinstance(media_type, str) else ""
        resolved_id = media_id if isinstance(media_id, str) else ""
        if resolved_id and media_source.is_media_source_id(resolved_id):
            sourced = await media_source.async_resolve_media(
                self.hass, resolved_id, self.entity_id
            )
            if not isinstance(sourced.url, str) or not sourced.url:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="player_audio_refused"
                )
            resolved_id = sourced.url
            if isinstance(sourced.mime_type, str) and sourced.mime_type:
                resolved_type = sourced.mime_type
        if resolved_id:
            resolved_id = async_process_play_media_url(self.hass, resolved_id)
        return resolved_type, resolved_id

    @async_action_errors
    async def async_play_media(self, media_type: str, media_id: str, **kwargs: Any) -> None:
        # Un son embarqué ou une URL audio passe par AirMedia, comme la
        # messagerie. ``tv:``, la vidéo et les autres URI restent sur ``control/open``.
        sound = bundled_sound_name(media_id)
        if sound is not None:
            await self._open_audio(
                await async_host_sound(self.hass, sound), PLAYER_AUDIO_MARKER
            )
            return
        resolved_type, resolved_id = await self._playable(media_type, media_id)
        if PLAYER_AUDIO_MARKER in resolved_id:
            await self._open_audio(resolved_id, PLAYER_AUDIO_MARKER)
            return
        if is_http_audio(resolved_type, resolved_id):
            hosted = await async_host_http_audio(self.hass, resolved_id)
            if hosted:
                await self._open_audio(hosted, PLAYER_AUDIO_MARKER)
            else:
                await self._open_audio(resolved_id, resolved_id)
            return
        payload: dict[str, str] = {"url": resolved_id}
        if "/" in resolved_type:
            payload["type"] = resolved_type
        await self._post("control/open", payload)

    @async_action_errors
    async def async_turn_on(self) -> None:
        if self.state == MediaPlayerState.OFF:
            await self._try_power()
            await self.async_select_source("HDMI (CEC)")

    @async_action_errors
    async def async_turn_off(self) -> None:
        if self.state != MediaPlayerState.OFF:
            await self._try_power()

    async def _try_power(self) -> None:
        # Validate before any preliminary media command can have a side effect.
        self._require_remote_code()
        try:
            await self._command("play_pause")
        except Exception:
            pass
        await self._send_remote("power")
