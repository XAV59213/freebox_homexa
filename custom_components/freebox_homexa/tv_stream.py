"""Lecture TV Freebox dans Home Assistant.

Sources officielles uniquement : playlist Freebox TV et flux ``fbxtv_pub``.
Quand go2rtc est chargé, une caméra masquée expose le flux via ffmpeg en RTSP UDP.
Home Assistant ajoute lui-même la source ``ffmpeg:<entité>#audio=opus``.
Sinon le composant stream sert le HLS via ``/api/hls``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
import ipaddress
import json
import logging
import os
import re
import secrets
import shutil
import time
import unicodedata
from urllib.parse import parse_qs, quote, urlparse

from aiohttp import web
from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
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
DATA_TV_HEALTH = "tv_health_task"
_TV_HEALTH_INTERVAL = 30
DATA_TV_CAMERA = "tv_playback_camera"
DATA_TV_VLC = "tv_vlc_tokens"
GO2RTC_DOMAIN = "go2rtc"
_VLC_TOKEN_TTL = 120
_VLC_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_PLAYLIST_TIMEOUT = 8
_HLS_READY_TIMEOUT = 20
_HOST_RE = re.compile(r"^[A-Za-z0-9._:-]+$")
_CHANNEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
_GO2RTC_SAFE_ID = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-"
_URL_IN_TEXT = re.compile(r"\b(?:ffmpeg:)?(?:rtsp|rtsps|https?):[^\s]+", re.IGNORECASE)
_IPV4_IN_TEXT = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
_TOKEN_IN_TEXT = re.compile(r"(?i)\b(?:token|password|passwd|auth)=([^\s&]+)")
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
    stream: object | None = None
    camera_entry_id: str | None = None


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


def go2rtc_ffmpeg_source(rtsp_url: str, video_codec: str = "h264") -> str:
    """Source remise à la caméra HA pour le serveur go2rtc intégré.

    La Freebox refuse le RTP interleaved TCP (SETUP 461). L'entrée ffmpeg
    intégrée ``rtsp/udp`` ouvre ce RTSP en UDP, sans espace dans la source.
    La vidéo H.264 est copiée ; un autre codec vidéo est transcodé en H.264.
    L'audio est passé en Opus. Home Assistant ajoute aussi sa source
    ``ffmpeg:<entité>#audio=opus``, qui relit le flux local une fois que
    cette source principale produit du média. ``#async`` demande à go2rtc
    d'horodater avec l'horloge locale, sans espace, seule option de
    tampon utilisable : go2rtc refuse une source qui contient un blanc.
    """
    video = "copy" if video_codec == "h264" else "h264"
    return f"ffmpeg:{rtsp_url}#input=rtsp/udp#video={video}#audio=opus#async"


def redact_go2rtc_source(source: str) -> str:
    """Source go2rtc avec hôte et adresse remplacés, paramètres conservés."""
    def _hide_host(match: re.Match[str]) -> str:
        return f"{match.group(1)}[host]"

    hidden = re.sub(
        r"((?:ffmpeg:)?rtsps?://)(\[[^\]]+\]|[^/:?#]+)",
        _hide_host,
        source,
        flags=re.IGNORECASE,
    )
    return _IPV4_IN_TEXT.sub("[host]", hidden)


def describe_go2rtc_source(source: str) -> str:
    """Schéma et paramètres ``#`` d'une source go2rtc, sans URL ni hôte."""
    scheme = source.partition(":")[0] or "unknown"
    params: list[str] = []
    if "#" in source:
        for item in source.split("#")[1:]:
            if not item:
                continue
            key, separator, value = item.partition("=")
            if not separator:
                params.append(key)
                continue
            if "://" in value or _IPV4_IN_TEXT.search(value) or " " in value:
                params.append(f"{key}=redacted")
            else:
                params.append(f"{key}={value}")
    joined = ",".join(params) if params else "-"
    return f"scheme={scheme} params={joined}"


def redact_go2rtc_text(text: str) -> str:
    """Retire URL, adresse IP et jeton d'un détail go2rtc."""
    cleaned = _URL_IN_TEXT.sub("[url]", text)
    cleaned = _IPV4_IN_TEXT.sub("[ip]", cleaned)
    cleaned = _TOKEN_IN_TEXT.sub(lambda match: match.group(0).split("=", 1)[0] + "=[token]", cleaned)
    return cleaned.replace("\n", " ").strip()[:240]


def go2rtc_rejects_source(source: str) -> str | None:
    """Motif de refus go2rtc connu avant l'appel, ou None si la forme est acceptable.

    go2rtc ``streams.Validate`` refuse toute source contenant un blanc :
    ``streams: source with spaces may be insecure``.
    """
    if not source or ":" not in source:
        return "streams: source not supported"
    if any(char.isspace() for char in source):
        return "streams: source with spaces may be insecure"
    if "{input}" in source:
        return "streams: source template is not a playable input"
    return None


def _ffprobe_binary(hass: HomeAssistant) -> str | None:
    """Chemin ffprobe à côté du ffmpeg de Home Assistant, s'il existe."""
    try:
        from homeassistant.components.ffmpeg import get_ffmpeg_manager

        ffmpeg_bin = get_ffmpeg_manager(hass).binary
    except Exception:  # noqa: BLE001
        ffmpeg_bin = ""
    if isinstance(ffmpeg_bin, str) and ffmpeg_bin.endswith("ffmpeg"):
        candidate = ffmpeg_bin[: -len("ffmpeg")] + "ffprobe"
        if os.path.isfile(candidate):
            return candidate
    found = shutil.which("ffprobe")
    return found


def parse_ffprobe_codecs(payload: object) -> tuple[str, tuple[str, ...]]:
    """Extrait le codec vidéo et les codecs audio d'une réponse ffprobe."""
    if not isinstance(payload, dict):
        return "unknown", ()
    streams = payload.get("streams")
    if not isinstance(streams, list):
        return "unknown", ()
    video = "unknown"
    audio: list[str] = []
    for item in streams:
        if not isinstance(item, dict):
            continue
        codec = item.get("codec_name")
        kind = item.get("codec_type")
        if not isinstance(codec, str) or not codec:
            continue
        if kind == "video" and video == "unknown":
            video = codec
        elif kind == "audio" and codec not in audio:
            audio.append(codec)
    return video, tuple(audio)


async def async_probe_tv_codecs(
    hass: HomeAssistant, rtsp_url: str
) -> tuple[str, tuple[str, ...]]:
    """Lit les codecs du flux IPTV en UDP. L'URL n'est pas journalisée."""
    binary = _ffprobe_binary(hass)
    if not binary:
        _LOGGER.warning("Lecture TV: ffprobe indisponible, codecs inconnus")
        return "unknown", ()
    started = time.monotonic()
    proc = await asyncio.create_subprocess_exec(
        binary,
        "-v",
        "error",
        "-rtsp_transport",
        "udp",
        "-show_entries",
        "stream=codec_type,codec_name",
        "-of",
        "json",
        rtsp_url,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, _stderr = await asyncio.wait_for(proc.communicate(), timeout=8)
    except TimeoutError:
        proc.kill()
        await proc.communicate()
        _LOGGER.warning("Lecture TV: détection des codecs expirée")
        return "unknown", ()
    elapsed_ms = int((time.monotonic() - started) * 1000)
    if proc.returncode != 0:
        _LOGGER.warning(
            "Lecture TV: détection des codecs échouée (code %s, %s ms)",
            proc.returncode,
            elapsed_ms,
        )
        return "unknown", ()
    try:
        payload = json.loads(stdout.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        _LOGGER.warning("Lecture TV: réponse ffprobe illisible")
        return "unknown", ()
    video, audio = parse_ffprobe_codecs(payload)
    _LOGGER.debug(
        "Lecture TV: codecs video=%s audio=%s (%s ms)",
        video,
        ",".join(audio) if audio else "none",
        elapsed_ms,
    )
    return video, audio


def register_tv_playback_camera(hass: HomeAssistant, entry_id: str, camera: object) -> None:
    """Mémorise la caméra de lecture TV de cette entrée."""
    cameras = hass.data.setdefault(DOMAIN, {}).setdefault(DATA_TV_CAMERA, {})
    if isinstance(cameras, dict):
        cameras[entry_id] = camera


def unregister_tv_playback_camera(hass: HomeAssistant, entry_id: str, camera: object) -> None:
    """Oublie la caméra de lecture si c'est encore celle de cette entrée."""
    store = hass.data.get(DOMAIN)
    if not isinstance(store, dict):
        return
    cameras = store.get(DATA_TV_CAMERA)
    if isinstance(cameras, dict) and cameras.get(entry_id) is camera:
        cameras.pop(entry_id, None)


def _tv_playback_camera(hass: HomeAssistant, entry_id: str) -> object | None:
    store = hass.data.get(DOMAIN)
    if not isinstance(store, dict):
        return None
    cameras = store.get(DATA_TV_CAMERA)
    if not isinstance(cameras, dict):
        return None
    camera = cameras.get(entry_id)
    return camera


def go2rtc_available(hass: HomeAssistant) -> bool:
    """Le composant go2rtc de Home Assistant est chargé."""
    return GO2RTC_DOMAIN in hass.config.components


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
    for index, candidate in enumerate(hosts):
        try:
            return await _async_fetch_playlist_from_host(hass, candidate)
        except Exception as err:  # noqa: BLE001
            last_error = err
            if index + 1 < len(hosts):
                status = err.status if isinstance(err, PlaylistFetchError) else None
                if isinstance(status, int):
                    _LOGGER.debug(
                        "Playlist TV : l'hôte configuré a répondu HTTP %s, essai du nom local officiel",
                        status,
                    )
                else:
                    _LOGGER.debug(
                        "Playlist TV : un hôte est indisponible (%s), essai de l'hôte suivant",
                        type(err).__name__,
                    )
            else:
                _log_step_failure("playlist", err)
    raise TvStreamError("playlist", "Playlist TV Freebox indisponible") from last_error


async def _async_ensure_stream_component(hass: HomeAssistant) -> None:
    if "stream" in hass.config.components:
        return
    if not await async_setup_component(hass, "stream", {}):
        raise TvStreamError("stream_setup", "Composant stream indisponible")


def _cancel_tv_health(hass: HomeAssistant) -> None:
    store = hass.data.setdefault(DOMAIN, {})
    task = store.pop(DATA_TV_HEALTH, None)
    cancel = getattr(task, "cancel", None)
    if callable(cancel):
        cancel()


async def _async_tv_health_loop(hass: HomeAssistant, entry_id: str) -> None:
    """Journalise en debug la santé du flux go2rtc, sans URL."""
    warned = False
    while True:
        await asyncio.sleep(_TV_HEALTH_INTERVAL)
        camera = _tv_playback_camera(hass, entry_id)
        identifier = _go2rtc_camera_identifier(camera) if camera is not None else None
        streams = _go2rtc_streams_add(hass)
        list_streams = getattr(streams, "list", None)
        if identifier is None or not callable(list_streams):
            continue
        try:
            listed = await list_streams()
        except Exception as err:
            _LOGGER.debug(
                "Lecture TV: santé go2rtc illisible (%s)",
                type(err).__name__,
            )
            continue
        stream = listed.get(identifier) if isinstance(listed, dict) else None
        producers, medias = _stream_producer_counts(stream) if stream is not None else (0, 0)
        _LOGGER.debug(
            "Lecture TV: santé flux producteurs=%s medias=%s",
            producers,
            medias,
        )
        if producers == 0 and not warned:
            warned = True
            _LOGGER.warning("Lecture TV: go2rtc n'a plus de producteur pendant la lecture")
        elif producers:
            warned = False


def _start_tv_health(hass: HomeAssistant, entry_id: str) -> None:
    _cancel_tv_health(hass)
    hass.data.setdefault(DOMAIN, {})[DATA_TV_HEALTH] = hass.async_create_task(
        _async_tv_health_loop(hass, entry_id)
    )


async def async_stop_tv_stream(hass: HomeAssistant) -> None:
    """Arrête le flux TV Homexa en cours, s'il existe."""
    store = hass.data.setdefault(DOMAIN, {})
    _cancel_tv_health(hass)
    active = store.pop(DATA_TV_STREAM, None)
    if not isinstance(active, _ActiveStream):
        return
    stop = getattr(active.stream, "stop", None)
    if callable(stop):
        await stop()
    if active.camera_entry_id:
        await _async_clear_tv_camera(hass, active.camera_entry_id)


async def _async_clear_tv_camera(hass: HomeAssistant, entry_id: str) -> None:
    camera = _tv_playback_camera(hass, entry_id)
    setter = getattr(camera, "set_stream_source", None)
    if callable(setter):
        setter(None)
    refresh = getattr(camera, "async_refresh_providers", None)
    if callable(refresh):
        await refresh()


def _go2rtc_camera_identifier(camera: object) -> str | None:
    """Identifiant que HA passe à go2rtc pour cette caméra."""
    unique_id = getattr(camera, "unique_id", None)
    platform = getattr(camera, "platform", None)
    platform_name = getattr(platform, "platform_name", None)
    entity_id = getattr(camera, "entity_id", None)
    raw: str | None = None
    if isinstance(unique_id, str) and unique_id and isinstance(platform_name, str) and platform_name:
        raw = f"{platform_name}_{unique_id}"
    elif isinstance(entity_id, str) and entity_id:
        raw = entity_id
    if raw is None:
        return None
    return quote(raw, safe=_GO2RTC_SAFE_ID)


def _go2rtc_streams_add(hass: HomeAssistant) -> object | None:
    """Client ``streams.add`` du go2rtc intégré, s'il est chargé."""
    for entry in hass.config_entries.async_entries(GO2RTC_DOMAIN):
        provider = getattr(entry, "runtime_data", None)
        client = getattr(provider, "_rest_client", None)
        streams = getattr(client, "streams", None)
        add = getattr(streams, "add", None)
        if callable(add):
            return streams
    return None


def _go2rtc_error_fields(err: BaseException) -> tuple[str, int | None, str]:
    """Type, statut HTTP et corps d'une erreur go2rtc, déjà expurgés."""
    status: int | None = None
    body = ""
    current: BaseException | None = err
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        raw_status = getattr(current, "status", None)
        if isinstance(raw_status, int):
            status = raw_status
        for attr in ("body", "message"):
            value = getattr(current, attr, None)
            if isinstance(value, bytes):
                value = value.decode("utf-8", errors="replace")
            if isinstance(value, str) and value.strip() and not body:
                body = value
        current = current.__cause__ if current.__cause__ is not None else current.__context__
    if not body:
        body = str(err)
    return type(err).__name__, status, redact_go2rtc_text(body)


def _log_go2rtc_failure(err: BaseException) -> None:
    kind, status, body = _go2rtc_error_fields(err)
    if isinstance(status, int):
        _LOGGER.warning(
            "Lecture TV: go2rtc a refusé le flux (%s, HTTP %s, %s)",
            kind,
            status,
            body or "-",
        )
        return
    _LOGGER.warning(
        "Lecture TV: go2rtc a refusé le flux (%s, %s)",
        kind,
        body or "-",
    )


def _stream_producer_counts(stream: object) -> tuple[int, int]:
    """Nombre de producteurs et de médias annoncés, sans lire les URL."""
    producers = getattr(stream, "producers", None)
    if producers is None and isinstance(stream, dict):
        producers = stream.get("producers")
    if not isinstance(producers, list):
        return 0, 0
    medias_found = 0
    for producer in producers:
        medias = getattr(producer, "medias", None)
        if medias is None and isinstance(producer, dict):
            medias = producer.get("medias")
        if isinstance(medias, list):
            medias_found += len(medias)
    return len(producers), medias_found


async def _async_check_go2rtc_stream(streams: object, identifier: str) -> None:
    """Relit le flux ajouté et journalise producteurs et médias, sans URL."""
    list_streams = getattr(streams, "list", None)
    if not callable(list_streams):
        return
    try:
        listed = await list_streams()
    except Exception as err:
        _log_go2rtc_failure(err)
        return
    if not isinstance(listed, dict):
        _LOGGER.debug("Lecture TV: go2rtc liste de flux illisible nom=%s", identifier)
        return
    stream = listed.get(identifier)
    if stream is None:
        _LOGGER.warning(
            "Lecture TV: go2rtc n'a pas le flux après ajout nom=%s",
            identifier,
        )
        raise TvStreamError(
            "go2rtc",
            "Le flux TV ne démarre pas dans go2rtc.",
        )
    producers, medias = _stream_producer_counts(stream)
    _LOGGER.debug(
        "Lecture TV: go2rtc flux nom=%s producteurs=%s medias=%s",
        identifier,
        producers,
        medias,
    )
    if producers == 0:
        _LOGGER.warning(
            "Lecture TV: go2rtc flux sans producteur nom=%s",
            identifier,
        )
        raise TvStreamError(
            "go2rtc",
            "Le flux TV ne démarre pas dans go2rtc.",
        )
    if medias == 0:
        _LOGGER.debug(
            "Lecture TV: go2rtc flux nom=%s sans média annoncé avant lecture",
            identifier,
        )


async def _async_publish_go2rtc_source(
    hass: HomeAssistant, camera: object, source: str
) -> None:
    """Enregistre la source auprès de go2rtc et journalise un refus."""
    identifier = _go2rtc_camera_identifier(camera)
    _LOGGER.debug(
        "Lecture TV: source go2rtc nom=%s %s source=%s",
        identifier or "-",
        describe_go2rtc_source(source),
        redact_go2rtc_source(source),
    )
    rejected = go2rtc_rejects_source(source)
    if rejected is not None:
        _LOGGER.warning(
            "Lecture TV: go2rtc a refusé le flux (ValueError, HTTP 400, %s)",
            rejected,
        )
        raise TvStreamError(
            "go2rtc",
            "Home Assistant n'a pas pu préparer le flux TV dans go2rtc.",
        )
    streams = _go2rtc_streams_add(hass)
    add = getattr(streams, "add", None)
    if streams is None or identifier is None or not callable(add):
        return
    try:
        await add(
            identifier,
            [
                source,
                f"ffmpeg:{identifier}#audio=opus#query=log_level=debug",
            ],
        )
    except Exception as err:
        _log_go2rtc_failure(err)
        raise TvStreamError(
            "go2rtc",
            "Home Assistant n'a pas pu préparer le flux TV dans go2rtc.",
        ) from err
    _LOGGER.debug("Lecture TV: go2rtc a accepté le flux nom=%s réponse=HTTP 200", identifier)
    await _async_check_go2rtc_stream(streams, identifier)


async def _async_prepare_go2rtc(
    hass: HomeAssistant, entry_id: str, rtsp_url: str, video_codec: str
) -> str | None:
    """Prépare la caméra WebRTC. Renvoie l'entity_id, ou None pour le repli HLS."""
    if not go2rtc_available(hass):
        return None
    camera = _tv_playback_camera(hass, entry_id)
    entity_id = getattr(camera, "entity_id", None)
    setter = getattr(camera, "set_stream_source", None)
    refresh = getattr(camera, "async_refresh_providers", None)
    if not isinstance(entity_id, str) or not entity_id or not callable(setter) or not callable(refresh):
        return None
    source = go2rtc_ffmpeg_source(rtsp_url, video_codec)
    setter(source)
    await refresh()
    capabilities = getattr(camera, "camera_capabilities", None)
    stream_types = getattr(capabilities, "frontend_stream_types", None)
    if not stream_types:
        setter(None)
        await refresh()
        return None
    type_names = {getattr(item, "value", item) for item in stream_types}
    if "web_rtc" not in type_names:
        setter(None)
        await refresh()
        return None
    try:
        await _async_publish_go2rtc_source(hass, camera, source)
    except TvStreamError:
        setter(None)
        await refresh()
        raise
    return entity_id


async def async_resolve_tv_iptv_candidates(
    hass: HomeAssistant, channel_id: str
) -> tuple[str, list[PlaylistChannel]]:
    """Retourne l'entrée et les flux fbxtv_pub. Les URL ne sont pas journalisées."""
    if not _CHANNEL_ID_RE.fullmatch(channel_id) or channel_id not in ALL_CHANNELS:
        raise ValueError("unknown_channel")
    target = _entry_for_playback(hass)
    if target is None:
        raise PermissionError("disabled")
    entry_id, host = target
    try:
        playlist_text = await async_fetch_playlist(hass, host)
    except TvStreamError:
        raise
    except Exception as err:
        _log_step_failure("playlist", err)
        raise TvStreamError("playlist", "Playlist TV Freebox indisponible") from err
    playlist = parse_playlist(playlist_text, host)
    candidates = [
        item
        for item in match_playlist_channels(playlist, channel_id)
        if urlparse(item.source).path == STREAM_PATH
    ]
    if not candidates:
        if match_playlist_channels(playlist, channel_id):
            _LOGGER.warning(
                "Lecture TV dans Home Assistant : aucun flux IPTV fbxtv_pub pour cette chaîne"
            )
            raise TvStreamError(
                "iptv",
                "Cette chaîne nécessite une antenne TNT branchée sur le Player.",
            )
        _LOGGER.warning(
            "Lecture TV dans Home Assistant : aucune entrée playlist pour la chaîne demandée"
        )
        raise LookupError("unknown_channel")
    return entry_id, candidates


async def async_tv_vlc_source(hass: HomeAssistant, channel_id: str) -> str:
    """Flux RTSP officiel pour VLC, uniquement fbxtv_pub."""
    _entry_id, candidates = await async_resolve_tv_iptv_candidates(hass, channel_id)
    return candidates[0].source


async def async_start_tv_stream(hass: HomeAssistant, channel_id: str) -> dict[str, str]:
    """Démarre la lecture d'une chaîne : WebRTC go2rtc, sinon HLS."""
    entry_id, candidates = await async_resolve_tv_iptv_candidates(hass, channel_id)
    await async_stop_tv_stream(hass)
    # ffmpeg ouvre le RTSP Freebox en UDP et copie la vidéo H.264. HA ajoute l'Opus.
    # Dès que go2rtc est chargé, on ne passe pas par le composant stream :
    # celui-ci ne remuxe aucun flux fbxtv_pub.
    if go2rtc_available(hass):
        video_codec, audio_codecs = await async_probe_tv_codecs(hass, candidates[0].source)
        webrtc_entity = await _async_prepare_go2rtc(
            hass, entry_id, candidates[0].source, video_codec
        )
        if webrtc_entity:
            hass.data.setdefault(DOMAIN, {})[DATA_TV_STREAM] = _ActiveStream(
                channel_id, camera_entry_id=entry_id
            )
            _start_tv_health(hass, entry_id)
            _LOGGER.debug(
                "Lecture TV: chemin=webrtc video=%s audio=%s video_mode=%s",
                video_codec,
                ",".join(audio_codecs) if audio_codecs else "none",
                "copy" if video_codec == "h264" else "h264",
            )
            label = ALL_CHANNELS[channel_id]
            return {
                "mode": "webrtc",
                "entity_id": webrtc_entity,
                "channel_id": channel_id,
                "channel_name": label,
            }
        raise TvStreamError(
            "go2rtc",
            "La lecture TV par go2rtc n'a pas pu démarrer.",
        )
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
    # La Freebox n'accepte le RTSP qu'en UDP. Le TCP échoue tout de suite.
    # Un seul essai sur la qualité retenue : les autres flavours échouent pareil.
    # fbxdvb n'est pas ouvert : sans antenne TNT, ce flux ne peut pas aboutir.
    stream = None
    try:
        stream = create_stream(
            hass,
            candidates[0].source,
            {CONF_RTSP_TRANSPORT: "udp"},
            _TvStreamSettings(),
            stream_label=f"freebox_homexa_tv_{channel_id}",
        )
        provider = stream.add_provider(HLS_PROVIDER)
        await stream.start()
        ready = False
        try:
            async with asyncio.timeout(_HLS_READY_TIMEOUT):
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
            return {
                "mode": "hls",
                "url": url,
                "channel_id": channel_id,
                "channel_name": label,
            }
        await stream.stop()
    except Exception as err:
        _log_step_failure("stream", err)
        stop = getattr(stream, "stop", None)
        if callable(stop):
            await stop()
    raise TvStreamError(
        "hls",
        "Home Assistant n'a pas pu convertir ce flux TV en HLS. Le codec audio ou les horodatages ne sont pas pris en charge.",
    )


def _message_id(msg: dict[str, object]) -> int:
    message_id = msg["id"]
    if not isinstance(message_id, int):
        raise vol.Invalid("Expected message id", path=["id"])
    return message_id


@callback
def _remember_vlc_playlist(hass: HomeAssistant, source: str) -> str:
    """Jeton court pour la playlist VLC. L'URL RTSP n'est pas journalisée."""
    token = secrets.token_urlsafe(18)
    store = hass.data.setdefault(DOMAIN, {}).setdefault(DATA_TV_VLC, {})
    if isinstance(store, dict):
        now = time.monotonic()
        expired = [
            key
            for key, value in store.items()
            if not isinstance(value, tuple) or value[0] <= now
        ]
        for key in expired:
            store.pop(key, None)
        store[token] = (now + _VLC_TOKEN_TTL, source)
    return token


def _vlc_playlist_source(hass: HomeAssistant, token: str) -> str | None:
    if not _VLC_TOKEN_RE.fullmatch(token):
        return None
    store = hass.data.get(DOMAIN, {}).get(DATA_TV_VLC)
    if not isinstance(store, dict):
        return None
    item = store.get(token)
    if not isinstance(item, tuple) or len(item) != 2:
        return None
    expires, source = item
    if not isinstance(expires, float) or expires <= time.monotonic():
        store.pop(token, None)
        return None
    if not isinstance(source, str) or "/fbxtv_pub/" not in source:
        return None
    return source


class TvVlcPlaylistView(HomeAssistantView):
    """Playlist M3U de courte durée pour VLC. Le jeton remplace l'auth HA."""

    url = "/api/freebox_homexa/tv_vlc/{token}"
    name = "api:freebox_homexa:tv_vlc"
    requires_auth = False

    async def get(self, request: web.Request, token: str) -> web.Response:
        hass = request.app["hass"]
        source = _vlc_playlist_source(hass, token)
        if source is None:
            return web.Response(status=404, text="Playlist TV indisponible")
        body = "#EXTM3U\n#EXTINF:-1,Freebox TV\n" + source + "\n"
        return web.Response(
            text=body,
            content_type="audio/x-mpegurl",
            headers={"Cache-Control": "no-store"},
        )


def async_register_tv_stream_websocket(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, websocket_tv_stream_info)
    websocket_api.async_register_command(hass, websocket_tv_stream_start)
    websocket_api.async_register_command(hass, websocket_tv_stream_stop)
    websocket_api.async_register_command(hass, websocket_tv_stream_vlc)
    websocket_api.async_register_command(hass, websocket_tv_stream_client_error)
    _register_vlc_view(hass)


def _register_vlc_view(hass: HomeAssistant) -> None:
    http = getattr(hass, "http", None)
    if http is None:
        return
    try:
        http.register_view(TvVlcPlaylistView())
    except Exception as err:
        _LOGGER.debug("Vue playlist VLC non enregistrée (%s)", type(err).__name__)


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


@websocket_command(
    {
        "type": "freebox_homexa/tv_stream_vlc",
        "channel_id": str,
    }
)
@websocket_api.async_response
async def websocket_tv_stream_vlc(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, object]
) -> None:
    """Donne au client authentifié le flux fbxtv_pub, sans le journaliser."""
    channel_id = msg.get("channel_id")
    if not isinstance(channel_id, str) or not channel_id:
        connection.send_error(_message_id(msg), "invalid_format", "Chaîne invalide")
        return
    try:
        source = await async_tv_vlc_source(hass, channel_id)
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
        _log_step_failure("vlc", err)
        connection.send_error(
            _message_id(msg),
            "home_assistant_error",
            "Flux TV indisponible sur le réseau local",
        )
        return
    token = _remember_vlc_playlist(hass, source)
    connection.send_result(
        _message_id(msg),
        {"playlist": f"/api/freebox_homexa/tv_vlc/{token}"},
    )


@websocket_command(
    {
        "type": "freebox_homexa/tv_stream_client_error",
        "detail": str,
    }
)
@websocket_api.async_response
async def websocket_tv_stream_client_error(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, object]
) -> None:
    """Journalise un échec de lecture signalé par le panneau, sans URL."""
    if _entry_for_playback(hass) is None:
        connection.send_error(
            _message_id(msg), "not_allowed", "Lecture TV dans Home Assistant désactivée"
        )
        return
    detail = msg.get("detail")
    if not isinstance(detail, str) or not detail.strip():
        connection.send_error(_message_id(msg), "invalid_format", "Détail invalide")
        return
    _LOGGER.warning(
        "Lecture TV: le lecteur a reçu un échec (%s)",
        redact_go2rtc_text(detail),
    )
    connection.send_result(_message_id(msg), {"logged": True})
