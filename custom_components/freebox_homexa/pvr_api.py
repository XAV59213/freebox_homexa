"""Accès à l'enregistreur TV (PVR) via la session Freebox déjà ouverte par Homexa.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.

freebox-api>=1.3.1 expose ces méthodes sur ``api.tv``. L'API PVR est marquée
instable par Free : les erreurs sont converties, jamais journalisées avec hôte,
jeton ou URL, et ne font pas tomber le reste de l'intégration.
"""
from __future__ import annotations

from collections.abc import Mapping
import logging
import re
from typing import NoReturn, Protocol, runtime_checkable
import unicodedata

import aiohttp
from freebox_api.exceptions import AuthorizationError, HttpRequestError

from .errors import api_error_code
from .repairs import is_structured_permission_denial


def _api_code(err: BaseException) -> str | None:
    code = api_error_code(err)
    if isinstance(code, str) and code.replace("_", "").isalnum() and len(code) <= 64:
        return code
    return None

_LOGGER = logging.getLogger(__name__)

BUILTIN_ALIASES: dict[str, tuple[str, ...]] = {
    "lcp": ("lcpan", "lcpassembleenationale", "lcppublicsenat", "lcp100"),
    "franceinfo": ("franceinfo", "franceinfotv"),
    "bfmtv": ("bfmtv", "bfm"),
    "lequipe": ("lequipe", "lequipe21", "lequipetv"),
    "canalplus": ("canalplus", "canalplusclair", "canalplushd"),
    "tf1seriesfilms": ("tf1seriesfilms", "tf1sf"),
    "rmcdecouverte": ("rmcdecouverte", "rmcdecouvertehd"),
    "t18": ("t18",),
    "novo19": ("novo19",),
}

EDITABLE_FIELDS = frozenset({
    "channel_uuid", "channel_name", "channel_quality", "channel_type", "broadcast_type",
    "media", "path", "name", "subname", "start", "end", "margin_before", "margin_after", "enabled",
})


class FreeboxPvrError(Exception):
    """Erreur PVR sans détail réseau (pas d'hôte, de jeton ni d'URL)."""

    def __init__(self, message: str = "", code: str | None = None) -> None:
        self.code = code
        super().__init__(message)


class ChannelNotFound(FreeboxPvrError):
    """Chaîne introuvable dans la liste Freebox."""

    def __init__(self, name: str) -> None:
        self.channel = name
        super().__init__(name)


class PermissionMissing(FreeboxPvrError):
    """L'application Homexa n'a pas le droit Enregistrements TV (PVR)."""


@runtime_checkable
class TvPvrApi(Protocol):
    """Méthodes PVR déjà fournies par freebox-api 1.3.1."""

    async def get_tv_channels(self) -> object:
        """Liste des chaînes."""

    async def get_programmed_tv_records(self) -> object:
        """Enregistrements programmés."""

    async def get_finished_tv_records(self) -> object:
        """Enregistrements terminés."""

    async def get_tv_records_configuration(self) -> object:
        """Disque et dossier par défaut."""

    async def get_tv_records_media_list(self) -> object:
        """Disques utilisables."""

    async def create_tv_record(self, tv_record: dict[str, object]) -> object:
        """Crée un enregistrement programmé."""

    async def edit_programmed_tv_record(self, record_id: int, tv_record: dict[str, object]) -> object:
        """Modifie un enregistrement programmé."""

    async def delete_programmed_tv_record(self, record_id: int) -> object:
        """Annule un enregistrement programmé."""

    async def delete_finished_tv_record(self, record_id: int) -> object:
        """Supprime un enregistrement terminé."""


def normalize_channel(name: str | None) -> str:
    """Nom comparable : sans accent, minuscules, « + » devient « plus », suffixe HD retiré."""
    if not name:
        return ""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.lower().replace("+", "plus")
    text = re.sub(r"[^a-z0-9]", "", text)
    if text.endswith("hd") and len(text) > 3:
        text = text[:-2]
    return text


def parse_aliases(raw: str | None) -> dict[str, str]:
    """Correspondances « Nom du guide = Nom Freebox » (ou uuid)."""
    result: dict[str, str] = {}
    for line in (raw or "").replace(";", "\n").splitlines():
        if "=" not in line:
            continue
        left, right = line.split("=", 1)
        left, right = left.strip(), right.strip()
        if left and right:
            result[normalize_channel(left)] = right
    return result


def _row(value: object) -> dict[str, object] | None:
    if not isinstance(value, dict):
        return None
    row: dict[str, object] = {}
    for key, item in value.items():
        if isinstance(key, str):
            row[key] = item
    return row


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _flag(value: object, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    return default


def _number(value: object) -> int | None:
    """Entier Freebox, y compris quand l'API l'envoie en texte."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        if text.isdigit() or (text.startswith("-") and text[1:].isdigit()):
            return int(text)
    return None


def _stamp(value: object) -> int:
    number = _number(value)
    return 0 if number is None else number


def channel_map(value: object) -> dict[str, dict[str, object]]:
    """Normalise la réponse chaînes (dictionnaire uuid ou liste)."""
    channels: dict[str, dict[str, object]] = {}

    def _store(key: str, row: dict[str, object]) -> None:
        uuid = _text(row.get("uuid")) or key
        row["uuid"] = uuid
        channels[uuid] = row

    if isinstance(value, dict):
        for key, item in value.items():
            row = _row(item)
            if row is not None and isinstance(key, str):
                _store(key, row)
        return channels
    if isinstance(value, list):
        for index, item in enumerate(value):
            row = _row(item)
            if row is not None:
                _store(_text(row.get("uuid")) or str(index), row)
    return channels


def _normalize_record(row: dict[str, object]) -> dict[str, object]:
    """Garde les champs officiels et accepte id, start, end et byte_size en texte."""
    normalized = dict(row)
    for key in ("id", "start", "end", "byte_size", "duration"):
        number = _number(row.get(key))
        if number is not None:
            normalized[key] = number
    return normalized


def record_list(value: object) -> list[dict[str, object]]:
    """Liste d'enregistrements. ``None`` est une liste vide, pas une erreur.

    Un dictionnaire indexé par identifiant est accepté : certaines réponses
    Freebox n'utilisent pas un tableau. Un autre type est une erreur de format,
    pour ne pas transformer une réponse illisible en liste vide.
    """
    if value is None:
        return []
    items: list[object]
    if isinstance(value, list):
        items = list(value)
    elif isinstance(value, dict):
        if any(key in value for key in ("id", "name", "state", "channel_uuid")):
            items = [value]
        else:
            items = list(value.values())
    else:
        raise FreeboxPvrError("record_format")
    rows: list[dict[str, object]] = []
    for item in items:
        row = _row(item)
        if row is not None:
            rows.append(_normalize_record(row))
    return rows


def record_identifier(record: Mapping[str, object]) -> int:
    number = _number(record.get("id"))
    if number is None:
        raise FreeboxPvrError("record_id")
    return number


def find_channel(
    channels: Mapping[str, Mapping[str, object]],
    name: str,
    user_aliases: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Retrouve la chaîne Freebox correspondant à un nom du guide."""
    available: list[dict[str, object]] = []
    for channel in channels.values():
        row = dict(channel)
        if _flag(row.get("available"), True) and _text(row.get("uuid")):
            available.append(row)
    wanted = normalize_channel(name)
    if not wanted:
        raise ChannelNotFound(name)

    target = (user_aliases or {}).get(wanted)
    if target:
        if target in channels:
            return dict(channels[target])
        wanted = normalize_channel(target)
        if not wanted:
            raise ChannelNotFound(name)

    def _keys(channel: Mapping[str, object]) -> set[str]:
        return {normalize_channel(_text(channel.get("name"))), normalize_channel(_text(channel.get("short_name")))}

    exact = [channel for channel in available if wanted in _keys(channel)]
    if exact:
        exact.sort(key=lambda channel: not _flag(channel.get("has_abo"), True))
        return exact[0]

    for candidate in BUILTIN_ALIASES.get(wanted, ()):
        for channel in available:
            if candidate in _keys(channel):
                return channel

    prefix = [
        channel for channel in available
        if any(key.startswith(wanted) for key in _keys(channel) if key)
    ]
    if len(prefix) == 1:
        return prefix[0]
    raise ChannelNotFound(name)


class RecordRequest:
    """Demande d'enregistrement. Les heures sont des timestamps Unix, sans les marges."""

    def __init__(
        self,
        *,
        channel_uuid: str,
        channel_name: str,
        title: str,
        start: int,
        end: int,
        subtitle: str | None = None,
        margin_before: int = 0,
        margin_after: int = 0,
        quality: str = "auto",
    ) -> None:
        self.channel_uuid = channel_uuid
        self.channel_name = channel_name
        self.title = title
        self.start = start
        self.end = end
        self.subtitle = subtitle
        self.margin_before = margin_before
        self.margin_after = margin_after
        self.quality = quality

    def payload(self, media: str | None, path: str | None) -> dict[str, object]:
        """Corps POST. Les marges sont appliquées sur start/end pour ne pas être comptées deux fois."""
        data: dict[str, object] = {
            "channel_uuid": self.channel_uuid,
            "channel_name": self.channel_name,
            "channel_quality": self.quality,
            "channel_type": "",
            "broadcast_type": "tv",
            "name": self.title[:255],
            "subname": (self.subtitle or "")[:255],
            "start": int(self.start - self.margin_before * 60),
            "end": int(self.end + self.margin_after * 60),
            "margin_before": 0,
            "margin_after": 0,
        }
        if media:
            data["media"] = media
        if path:
            data["path"] = path
        return data


def find_record_for_program(
    records: list[dict[str, object]],
    channel_uuid: str,
    program_start: int,
    program_end: int | None = None,
) -> dict[str, object] | None:
    """Enregistrement du même programme. Un doublon n'est pas recréé."""
    for record in records:
        if record.get("channel_uuid") != channel_uuid:
            continue
        record_start = _stamp(record.get("start"))
        record_end = _stamp(record.get("end"))
        if program_end and program_end > program_start:
            overlap = min(record_end, program_end) - max(record_start, program_start)
            if overlap * 2 >= program_end - program_start:
                return record
        elif record_start <= program_start + 60 and record_end > program_start:
            return record
    return None


class FreeboxPvrClient:
    """Appels PVR sur le client TV déjà authentifié (pas de second jeton)."""

    def __init__(self, tv: TvPvrApi) -> None:
        self._tv = tv

    async def _call(self, method: str) -> object:
        try:
            if method == "channels":
                return await self._tv.get_tv_channels()
            if method == "records":
                return await self._tv.get_programmed_tv_records()
            if method == "finished":
                return await self._tv.get_finished_tv_records()
            if method == "config":
                return await self._tv.get_tv_records_configuration()
            if method == "media":
                return await self._tv.get_tv_records_media_list()
            raise FreeboxPvrError("pvr_unavailable")
        except PermissionMissing:
            raise
        except Exception as err:
            self._raise(err)

    def _raise(self, err: Exception) -> NoReturn:
        if isinstance(err, PermissionMissing):
            raise err
        if is_structured_permission_denial(err):
            raise PermissionMissing("pvr") from err
        if isinstance(err, FreeboxPvrError):
            raise err
        if isinstance(err, (HttpRequestError, AuthorizationError, aiohttp.ClientError, TimeoutError, OSError, AttributeError)):
            raise FreeboxPvrError(type(err).__name__, _api_code(err)) from err
        raise FreeboxPvrError(type(err).__name__, _api_code(err)) from err

    async def get_channels(self) -> dict[str, dict[str, object]]:
        return channel_map(await self._call("channels"))

    async def get_records(self) -> list[dict[str, object]]:
        return record_list(await self._call("records"))

    async def get_finished(self) -> list[dict[str, object]]:
        return record_list(await self._call("finished"))

    async def get_destination(self) -> tuple[str | None, str | None]:
        """Disque et dossier par défaut, si la box les donne."""
        media: str | None = None
        path: str | None = None
        try:
            config = _row(await self._call("config"))
            if config is not None:
                media = _text(config.get("media")) or None
                path = _text(config.get("path")) or None
        except FreeboxPvrError:
            _LOGGER.debug("PVR : configuration illisible")
        if media is None:
            try:
                medias = record_list(await self._call("media"))
                if medias:
                    media = _text(medias[0].get("media")) or _text(medias[0].get("name")) or None
            except FreeboxPvrError:
                _LOGGER.debug("PVR : liste des disques illisible")
        return media, path

    async def create_record(self, request: RecordRequest, path_override: str | None = None) -> dict[str, object]:
        media, path = await self.get_destination()
        payload = request.payload(media, path_override or path or "Enregistrements")
        _LOGGER.debug("PVR : création d'un enregistrement")
        try:
            result = await self._tv.create_tv_record(payload)
        except Exception as err:
            self._raise(err)
        return _row(result) or {}

    def _editable(self, record: Mapping[str, object], changes: Mapping[str, object]) -> dict[str, object]:
        payload: dict[str, object] = {}
        for key in EDITABLE_FIELDS:
            if key not in record:
                continue
            value = record[key]
            if isinstance(value, bool):
                if key == "enabled":
                    payload[key] = value
            elif isinstance(value, (str, int, float)) or value is None:
                payload[key] = value
        for key, value in changes.items():
            if key in EDITABLE_FIELDS:
                payload[key] = value
        return payload

    async def update_record(self, record: Mapping[str, object], changes: dict[str, object]) -> dict[str, object]:
        payload = self._editable(record, changes)
        try:
            result = await self._tv.edit_programmed_tv_record(record_identifier(record), payload)
        except Exception as err:
            self._raise(err)
        return _row(result) or {}

    async def update_record_end(self, record: Mapping[str, object], new_end: int) -> dict[str, object]:
        return await self.update_record(record, {"end": int(new_end)})

    async def set_enabled(self, record: Mapping[str, object], enabled: bool) -> dict[str, object]:
        return await self.update_record(record, {"enabled": enabled})

    async def stop_record(self, record: Mapping[str, object], now: int) -> dict[str, object]:
        return await self.update_record(record, {"end": int(now), "margin_after": 0})

    async def delete_finished(self, record_id: int) -> None:
        try:
            await self._tv.delete_finished_tv_record(int(record_id))
        except Exception as err:
            self._raise(err)

    async def delete_record(self, record_id: int) -> None:
        try:
            await self._tv.delete_programmed_tv_record(int(record_id))
        except Exception as err:
            self._raise(err)
