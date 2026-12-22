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
import ipaddress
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
TNT_STREAM_PATH = "/fbxdvb/stream"
PLAYLIST_FALLBACK_HOST = "mafreebox.freebox.fr"
DATA_TV_STREAM = "tv_stream"
_PLAYLIST_TIMEOUT = 8
_HLS_READY_TIMEOUT = 20
_TNT_HLS_READY_TIMEOUT = 6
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


class TvStreamError(Exception):
    """Échec d'une étape de lecture, sans URL ni jeton dans le message."""

    def __init__(self, step: str, message: str) -> None:
        super().__init__(message)
        self.step = step


class PlaylistFetchError(RuntimeError):
    """Échec de playlist, avec le statut HTTP s'il est connu."""

    def __init__(self, status: int | None) -> None:
        super().__init__("playlist_unavailable")
        self.status = status


def _log_step_failure(step: str, err: BaseException) -> None:
    status = err.status if isinstance(err, PlaylistFetchError) else None
    if isinstance(status, int):
        _LOGGER.warning(
            "Lecture TV dans Home Assistant échouée à l'étape %s (HTTP %s, %s)",
            step,
            status,
            type(err).__name__,
        )
        return
    _LOGGER.warning(
        "Lecture TV dans Home Assistant échouée à l'étape %s (%s)",
        step,
        type(err).__name__,
    )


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


def _is_private_host(host: str) -> bool:
    try:
        return ipaddress.ip_address(host).is_private
    except ValueError:
        return False


def is_allowed_tv_source(source: str, host: str) -> bool:
    """N'accepte que les flux RTSP TV de la playlist officielle Freebox."""
    parsed = urlparse(source)
    if parsed.scheme != "rtsp" or parsed.username or parsed.password:
        return False
    source_host = (parsed.hostname or "").casefold()
    query = parse_qs(parsed.query)
    if parsed.path == STREAM_PATH:
        allowed = {host.casefold(), PLAYLIST_FALLBACK_HOST}
        # La playlist officielle peut publier fbxtv_pub sur l'adresse locale de la box.
        if source_host not in allowed and not _is_private_host(source_host):
            return False
        service = query.get("service", [""])[0]
        if not service.isdigit():
            return False
        # Les radios Freebox utilisent des identifiants à partir de 100000.
        if int(service) >= 100000:
            return False
        flavour = query.get("flavour", [""])[0].lower()
        return flavour in {"", "sd", "hd", "ld", "auto"}
    if parsed.path == TNT_STREAM_PATH:
        # TF1 et d'autres chaînes TNT ne sont parfois listées qu'en fbxdvb,
        # sur l'adresse locale du Player publiée par la playlist officielle.
        if source_host != host.casefold() and not _is_private_host(source_host):
            return False
        sid = query.get("sid", [""])[0]
        return sid.isdigit()
    return False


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


def match_playlist_channels(
    channels: list[PlaylistChannel], channel_id: str
) -> list[PlaylistChannel]:
    """Entrées playlist de la chaîne, IPTV fbxtv_pub d'abord, TNT fbxdvb en dernier."""
    if channel_id not in ALL_CHANNELS:
        return []
    number = FREEBOX_CHANNEL_NUMBERS.get(channel_id)
    aliases = _channel_aliases(channel_id)
    ranked: list[tuple[int, int, int, PlaylistChannel]] = []
    for item in channels:
        flavour_rank = _FLAVOUR_RANK.get(item.flavour, 9)
        source_rank = 0 if STREAM_PATH in item.source else 1
        if isinstance(number, int) and item.number == number:
            ranked.append((0, source_rank, flavour_rank, item))
            continue
        item_alias = _normalize_name(item.name)
        if item_alias and item_alias in aliases:
            ranked.append((1, source_rank, flavour_rank, item))
    ranked.sort(key=lambda row: (row[0], row[1], row[2]))
    ordered: list[PlaylistChannel] = []
    seen: set[str] = set()
    for _match, _source, _flavour, item in ranked:
        if item.source in seen:
            continue
        seen.add(item.source)
        ordered.append(item)
    return ordered


def match_playlist_channel(
    channels: list[PlaylistChannel], channel_id: str
) -> PlaylistChannel | None:
    """Associe un channel_id Homexa à une entrée de playlist (IPTV SD d'abord)."""
    matched = match_playlist_channels(channels, channel_id)
    return matched[0] if matched else None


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


async def _async_fetch_playlist_from_host(hass: HomeAssistant, host: str) -> str:
    """Télécharge la playlist officielle. L'URL n'est jamais journalisée."""
    session = async_get_clientsession(hass)
    url = playlist_http_url(host)
    async with asyncio.timeout(_PLAYLIST_TIMEOUT):
        response = await session.get(url, allow_redirects=True)
        try:
            status = response.status
            if status != 200:
                raise PlaylistFetchError(status)
            text = await response.text()
        finally:
            response.release()
    if not isinstance(text, str):
        raise PlaylistFetchError(200)
    cleaned = text.lstrip("\ufeff").strip()
    if "#EXTM3U" not in cleaned:
        raise PlaylistFetchError(200)
    return cleaned


async def async_fetch_playlist(hass: HomeAssistant, host: str) -> str:
    """Essaie l'hôte configuré, puis le nom local officiel de la Freebox."""
    hosts = [host]
    if host.casefold() != PLAYLIST_FALLBACK_HOST:
        hosts.append(PLAYLIST_FALLBACK_HOST)
    last_error: BaseException | None = None
    for candidate in hosts:
        try:
            return await _async_fetch_playlist_from_host(hass, candidate)
        except Exception as err:  # noqa: BLE001
            last_error = err
            _log_step_failure("playlist", err)
    raise TvStreamError("playlist", "Playlist TV Freebox indisponible") from last_error


async def _async_ensure_stream_component(hass: HomeAssistant) -> None:
    if "stream" in hass.config.components:
        return
    if not await async_setup_component(hass, "stream", {}):
        raise TvStreamError("stream_setup", "Composant stream indisponible")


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
    try:
        playlist_text = await async_fetch_playlist(hass, host)
    except TvStreamError:
        raise
    except Exception as err:
        _log_step_failure("playlist", err)
        raise TvStreamError("playlist", "Playlist TV Freebox indisponible") from err
    playlist = parse_playlist(playlist_text, host)
    candidates = match_playlist_channels(playlist, channel_id)
    if not candidates:
        _LOGGER.warning(
            "Lecture TV dans Home Assistant : aucune entrée playlist pour la chaîne demandée"
        )
        raise LookupError("unknown_channel")
    try:
        await _async_ensure_stream_component(hass)
    except Exception as err:
        _log_step_failure("stream_setup", err)
        raise TvStreamError("stream_setup", "Composant stream indisponible") from err
    from homeassistant.components.stream import (
        CONF_RTSP_TRANSPORT,
        HLS_PROVIDER,
        create_stream,
    )

    await async_stop_tv_stream(hass)
    # La passerelle RTSP Freebox refuse souvent le TCP interleaved (461).
    # UDP est le transport qui ouvre réellement fbxtv_pub. TCP n'est tenté
    # que si UDP n'a pas produit de HLS.
    tried_tnt = False
    tried_iptv = False
    for candidate in candidates:
        tnt = TNT_STREAM_PATH in candidate.source
        tried_tnt = tried_tnt or tnt
        tried_iptv = tried_iptv or not tnt
        transports = ("udp",) if tnt else ("udp", "tcp")
        timeout = _TNT_HLS_READY_TIMEOUT if tnt else _HLS_READY_TIMEOUT
        for transport in transports:
            stream = None
            try:
                stream = create_stream(
                    hass,
                    candidate.source,
                    {CONF_RTSP_TRANSPORT: transport},
                    _TvStreamSettings(),
                    stream_label=f"freebox_homexa_tv_{channel_id}",
                )
                provider = stream.add_provider(HLS_PROVIDER)
                await stream.start()
                ready = False
                try:
                    async with asyncio.timeout(timeout):
                        ready = bool(await provider.recv())
                except TimeoutError:
                    ready = False
                if ready:
                    url = stream.endpoint_url(HLS_PROVIDER)
                    hass.data.setdefault(DOMAIN, {})[DATA_TV_STREAM] = _ActiveStream(
                        channel_id, stream
                    )
                    _LOGGER.debug("Flux TV Home Assistant démarré pour une chaîne")
                    label = ALL_CHANNELS[channel_id]
                    return {"url": url, "channel_id": channel_id, "channel_name": label}
                await stream.stop()
            except Exception as err:
                _log_step_failure("stream", err)
                stop = getattr(stream, "stop", None)
                if callable(stop):
                    await stop()
    if tried_iptv:
        raise TvStreamError(
            "hls",
            "Home Assistant n'a pas pu convertir ce flux TV en HLS. Le codec audio ou les horodatages ne sont pas pris en charge.",
        )
    if tried_tnt:
        raise TvStreamError(
            "hls",
            "Le tuner TNT du Player ne répond pas. Cette chaîne n'a pas de flux IPTV Freebox utilisable.",
        )
    raise TvStreamError("hls", "Flux HLS indisponible")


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
    except TvStreamError as err:
        _log_step_failure(err.step, err)
        connection.send_error(_message_id(msg), "home_assistant_error", str(err))
        return
    except Exception as err:  # noqa: BLE001
        _log_step_failure("start", err)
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
