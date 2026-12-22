"""Lecture TV Freebox dans Home Assistant via le composant stream (RTSP → HLS).

Sources officielles uniquement : playlist
``http://<freebox>/freeboxtv/playlist.m3u`` et flux
``rtsp://<freebox>/fbxtv_pub/stream``. Aucune entité caméra n'est créée :
le flux HLS est démarré à la demande et servi par les vues HA ``/api/hls``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
import logging
import re
import unicodedata
from urllib.parse import parse_qs, urlparse

from homeassistant.components import websocket_api
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import websocket_command
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.setup import async_setup_component
import voluptuous as vol

from .const import DOMAIN
from .tnt_const import ALL_CHANNELS, CONF_TV_HA_PLAYBACK, FREEBOX_CHANNEL_NUMBERS

__all__ = ["CONF_TV_HA_PLAYBACK"]

_LOGGER = logging.getLogger(__name__)

DEFAULT_TV_HA_PLAYBACK = False

PLAYLIST_PATH = "/freeboxtv/playlist.m3u"
STREAM_PATH = "/fbxtv_pub/stream"
DATA_TV_STREAM = "tv_stream"
_PLAYLIST_TIMEOUT = 8
_HOST_RE = re.compile(r"^[A-Za-z0-9._:-]+$")
_CHANNEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
_FLAVOUR_RANK = {"sd": 0, "hd": 1, "ld": 2, "auto": 3, "": 4}
_NAME_NOISE = re.compile(
    r"\b(hd|sd|ld|auto|bas debit|basse definition|haute definition)\b",
    re.IGNORECASE,
)
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class PlaylistChannel:
    """Une entrée TV retenue dans la playlist Freebox."""

    name: str
    number: int | None
    flavour: str
    source: str


@dataclass
class _TvStreamSettings:
    """Réglages attendus par ``create_stream`` (même forme que les caméras)."""

    preload_stream: bool = False
    orientation: int = 1


@dataclass
class _ActiveStream:
    channel_id: str
    stream: object


def tv_ha_playback_enabled(options: Mapping[str, object]) -> bool:
    """L'option est opt-in : absente ou autre que True = désactivée."""
    return options.get(CONF_TV_HA_PLAYBACK) is True


def sanitize_freebox_host(host: object) -> str | None:
    """Hôte Freebox utilisable pour la playlist HTTP, sans chemin ni URL."""
    if not isinstance(host, str):
        return None
    text = host.strip()
    if not text or not _HOST_RE.fullmatch(text):
        return None
    return text


def playlist_http_url(host: str) -> str:
    """URL HTTP officielle de la playlist, construite seulement après sanitization."""
    return f"http://{host}{PLAYLIST_PATH}"


def _normalize_name(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    lowered = stripped.casefold().replace("+", " plus ")
    cleaned = _NAME_NOISE.sub(" ", lowered)
    return _NON_ALNUM.sub("", cleaned)


def _parse_extinf(line: str) -> tuple[int | None, str]:
    payload = line.split(":", 1)[1] if ":" in line else line
    title = payload.split(",", 1)[1].strip() if "," in payload else payload.strip()
    number: int | None = None
    name = title
    if " - " in title:
        left, right = title.split(" - ", 1)
        if left.strip().isdigit():
            number = int(left.strip())
            name = right.strip()
    return number, name


def _flavour_from(name: str, source: str) -> str:
    query = parse_qs(urlparse(source).query)
    raw = query.get("flavour", [""])[0].strip().lower()
    if raw in _FLAVOUR_RANK:
        return raw
    lowered = name.casefold()
    if "bas débit" in lowered or "bas debit" in lowered or "(ld)" in lowered:
        return "ld"
    if re.search(r"\bhd\b", lowered):
        return "hd"
    return "sd"


def is_allowed_tv_source(source: str, host: str) -> bool:
    """N'accepte que le RTSP TV public de la Freebox configurée."""
    parsed = urlparse(source)
    if parsed.scheme != "rtsp" or parsed.path != STREAM_PATH:
        return False
    if parsed.username or parsed.password:
        return False
    source_host = (parsed.hostname or "").casefold()
    allowed = {host.casefold(), "mafreebox.freebox.fr"}
    if source_host not in allowed:
        return False
    query = parse_qs(parsed.query)
    service = query.get("service", [""])[0]
    if not service.isdigit():
        return False
    # Les radios Freebox utilisent des identifiants à partir de 100000.
    if int(service) >= 100000:
        return False
    flavour = query.get("flavour", [""])[0].lower()
    return flavour in {"", "sd", "hd", "ld", "auto"}


def parse_playlist(text: str, host: str) -> list[PlaylistChannel]:
    """Lit une playlist M3U Freebox et ne garde que les flux TV autorisés."""
    channels: list[PlaylistChannel] = []
    pending_name = ""
    pending_number: int | None = None
    skip_video = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#EXTINF"):
            pending_number, pending_name = _parse_extinf(line)
            skip_video = False
            continue
        if line.startswith("#EXTVLCOPT:no-video"):
            skip_video = True
            continue
        if line.startswith("#"):
            continue
        source = line
        name = pending_name
        number = pending_number
        pending_name = ""
        pending_number = None
        radio = skip_video
        skip_video = False
        if radio or not is_allowed_tv_source(source, host):
            continue
        channels.append(
            PlaylistChannel(
                name=name,
                number=number,
                flavour=_flavour_from(name, source),
                source=source,
            )
        )
    return channels


def _channel_aliases(channel_id: str) -> set[str]:
    aliases = {_normalize_name(channel_id.removesuffix(".fr").removesuffix(".be"))}
    label = ALL_CHANNELS.get(channel_id)
    if isinstance(label, str):
        aliases.add(_normalize_name(label))
    return {alias for alias in aliases if alias}


def match_playlist_channel(
    channels: list[PlaylistChannel], channel_id: str
) -> PlaylistChannel | None:
    """Associe un channel_id Homexa à une entrée de playlist (SD d'abord)."""
    if channel_id not in ALL_CHANNELS:
        return None
    number = FREEBOX_CHANNEL_NUMBERS.get(channel_id)
    aliases = _channel_aliases(channel_id)
    ranked: list[tuple[int, int, PlaylistChannel]] = []
    for item in channels:
        flavour_rank = _FLAVOUR_RANK.get(item.flavour, 9)
        if isinstance(number, int) and item.number == number:
            ranked.append((0, flavour_rank, item))
            continue
        item_alias = _normalize_name(item.name)
        if item_alias and item_alias in aliases:
            ranked.append((1, flavour_rank, item))
    if not ranked:
        return None
    ranked.sort(key=lambda row: (row[0], row[1]))
    return ranked[0][2]


def _entry_for_playback(hass: HomeAssistant) -> tuple[str, str] | None:
    """Première entrée chargée avec l'option active, et son hôte sanitizé."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if not tv_ha_playback_enabled(entry.options):
            continue
        host = sanitize_freebox_host(entry.data.get(CONF_HOST))
        if host:
            return entry.entry_id, host
    return None


def playback_available(hass: HomeAssistant) -> bool:
    return _entry_for_playback(hass) is not None


async def async_fetch_playlist(hass: HomeAssistant, host: str) -> str:
    """Télécharge la playlist officielle. L'URL n'est jamais journalisée."""
    session = async_get_clientsession(hass)
    url = playlist_http_url(host)
    async with asyncio.timeout(_PLAYLIST_TIMEOUT):
        response = await session.get(url)
        try:
            if response.status != 200:
                raise RuntimeError("playlist_unavailable")
            text = await response.text()
        finally:
            response.release()
    if not isinstance(text, str) or "#EXTM3U" not in text:
        raise RuntimeError("playlist_unavailable")
    return text


async def _async_ensure_stream_component(hass: HomeAssistant) -> None:
    if "stream" in hass.config.components:
        return
    if not await async_setup_component(hass, "stream", {}):
        raise RuntimeError("stream_unavailable")


async def async_stop_tv_stream(hass: HomeAssistant) -> None:
    """Arrête le flux TV Homexa en cours, s'il existe."""
    store = hass.data.setdefault(DOMAIN, {})
    active = store.pop(DATA_TV_STREAM, None)
    if not isinstance(active, _ActiveStream):
        return
    stop = getattr(active.stream, "stop", None)
    if callable(stop):
        await stop()


async def async_start_tv_stream(hass: HomeAssistant, channel_id: str) -> dict[str, str]:
    """Démarre le HLS HA pour une chaîne et renvoie l'URL de lecture."""
    if not _CHANNEL_ID_RE.fullmatch(channel_id) or channel_id not in ALL_CHANNELS:
        raise ValueError("unknown_channel")
    target = _entry_for_playback(hass)
    if target is None:
        raise PermissionError("disabled")
    host = target[1]
    playlist = parse_playlist(await async_fetch_playlist(hass, host), host)
    matched = match_playlist_channel(playlist, channel_id)
    if matched is None:
        raise LookupError("unknown_channel")
    await _async_ensure_stream_component(hass)
    from homeassistant.components.stream import (
        CONF_RTSP_TRANSPORT,
        HLS_PROVIDER,
        create_stream,
    )

    await async_stop_tv_stream(hass)
    stream = create_stream(
        hass,
        matched.source,
        {CONF_RTSP_TRANSPORT: "udp"},
        _TvStreamSettings(),
        stream_label=f"freebox_homexa_tv_{channel_id}",
    )
    stream.add_provider(HLS_PROVIDER)
    await stream.start()
    url = stream.endpoint_url(HLS_PROVIDER)
    hass.data.setdefault(DOMAIN, {})[DATA_TV_STREAM] = _ActiveStream(channel_id, stream)
    _LOGGER.debug("Flux TV Home Assistant démarré pour une chaîne")
    label = ALL_CHANNELS[channel_id]
    return {"url": url, "channel_id": channel_id, "channel_name": label}


def _message_id(msg: dict[str, object]) -> int:
    message_id = msg["id"]
    if not isinstance(message_id, int):
        raise vol.Invalid("Expected message id", path=["id"])
    return message_id


@callback
def async_register_tv_stream_websocket(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, websocket_tv_stream_info)
    websocket_api.async_register_command(hass, websocket_tv_stream_start)
    websocket_api.async_register_command(hass, websocket_tv_stream_stop)


@websocket_command({"type": "freebox_homexa/tv_stream_info"})
@callback
def websocket_tv_stream_info(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, object]
) -> None:
    connection.send_result(_message_id(msg), {"enabled": playback_available(hass)})


@websocket_command(
    {
        "type": "freebox_homexa/tv_stream_start",
        "channel_id": str,
    }
)
@websocket_api.async_response
async def websocket_tv_stream_start(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, object]
) -> None:
    channel_id = msg.get("channel_id")
    if not isinstance(channel_id, str) or not channel_id:
        connection.send_error(_message_id(msg), "invalid_format", "Chaîne invalide")
        return
    try:
        result = await async_start_tv_stream(hass, channel_id)
    except PermissionError:
        connection.send_error(
            _message_id(msg), "not_allowed", "Lecture TV dans Home Assistant désactivée"
        )
        return
    except ValueError:
        connection.send_error(_message_id(msg), "not_found", "Chaîne introuvable")
        return
    except LookupError:
        connection.send_error(_message_id(msg), "not_found", "Chaîne introuvable")
        return
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Flux TV Home Assistant indisponible")
        connection.send_error(
            _message_id(msg),
            "home_assistant_error",
            "Flux TV indisponible sur le réseau local",
        )
        return
    connection.send_result(_message_id(msg), result)


@websocket_command({"type": "freebox_homexa/tv_stream_stop"})
@websocket_api.async_response
async def websocket_tv_stream_stop(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, object]
) -> None:
    await async_stop_tv_stream(hass)
    connection.send_result(_message_id(msg), {"stopped": True})
