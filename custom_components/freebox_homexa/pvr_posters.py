"""Mémoire des affiches des enregistrements.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
"""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .pvr_api import normalize_channel
from .pvr_repeat import _program_timestamp

RETENTION = 60 * 24 * 3600
MAX_ENTRIES = 400


def _overlap_ok(left_start: int, left_end: int, right_start: int, right_end: int) -> bool:
    """Le créneau de droite couvre au moins la moitié du créneau de gauche."""
    if not (left_start and left_end and right_start and right_end) or left_end <= left_start:
        return False
    return (min(left_end, right_end) - max(left_start, right_start)) * 2 >= left_end - left_start


def _url(value: object) -> str | None:
    if isinstance(value, str) and value.startswith(("http://", "https://")):
        return value
    return None


class PosterMemory:
    """Affiches retenues : uuid, chaîne, créneau et URL."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, object]] = Store(hass, 1, f"{DOMAIN}.{entry_id}.pvr_posters")
        self.entries: list[dict[str, object]] = []
        self._dirty = False

    async def async_load(self) -> None:
        data = await self._store.async_load()
        saved = data.get("entries") if isinstance(data, dict) else None
        self.entries = []
        if isinstance(saved, list):
            for item in saved:
                if isinstance(item, dict) and isinstance(item.get("poster"), str):
                    row: dict[str, object] = {}
                    for key, value in item.items():
                        if isinstance(key, str):
                            row[key] = value
                    self.entries.append(row)

    async def async_save_if_needed(self) -> None:
        if self._dirty:
            await self._store.async_save({"entries": self.entries})
            self._dirty = False

    def learn(self, records: list[dict[str, object]], programs: dict[str, list[dict[str, object]]]) -> None:
        """Associe chaque enregistrement au programme du guide qu'il couvre."""
        for record in records:
            uuid = record.get("channel_uuid")
            record_start = _program_timestamp(record.get("start"))
            record_end = _program_timestamp(record.get("end"))
            if not isinstance(uuid, str) or record_start is None or record_end is None:
                continue
            for program in programs.get(uuid, []):
                program_start = _program_timestamp(program.get("start"))
                program_end = _program_timestamp(program.get("stop") or program.get("end"))
                poster = _url(program.get("poster")) or _url(program.get("icon"))
                if (
                    poster is None
                    or program_start is None
                    or program_end is None
                    or not _overlap_ok(program_start, program_end, record_start, record_end)
                ):
                    continue
                if self.find(uuid, record.get("channel_name"), record_start, record_end) == poster:
                    break
                self.entries = [
                    entry for entry in self.entries
                    if not (entry.get("uuid") == uuid and entry.get("start") == record_start and entry.get("end") == record_end)
                ]
                self.entries.append({
                    "uuid": uuid,
                    "channel": normalize_channel(record.get("channel_name") if isinstance(record.get("channel_name"), str) else None),
                    "start": record_start,
                    "end": record_end,
                    "poster": poster,
                })
                self._dirty = True
                break
        limit = int(dt_util.utcnow().timestamp()) - RETENTION
        kept = [
            entry for entry in self.entries
            if isinstance(entry.get("end"), int) and not isinstance(entry.get("end"), bool) and entry["end"] >= limit
        ][-MAX_ENTRIES:]
        if len(kept) != len(self.entries):
            self.entries = kept
            self._dirty = True

    def find(self, uuid: str | None, channel_name: object, start: object, end: object) -> str | None:
        """Affiche mémorisée (même chaîne, créneau recouvert à moitié)."""
        record_start = _program_timestamp(start)
        record_end = _program_timestamp(end)
        if record_start is None or record_end is None:
            return None
        channel = normalize_channel(channel_name if isinstance(channel_name, str) else None)
        for entry in reversed(self.entries):
            entry_start = entry.get("start")
            entry_end = entry.get("end")
            poster = entry.get("poster")
            if not isinstance(entry_start, int) or isinstance(entry_start, bool):
                continue
            if not isinstance(entry_end, int) or isinstance(entry_end, bool):
                continue
            if not isinstance(poster, str):
                continue
            same = (uuid and entry.get("uuid") == uuid) or (channel and entry.get("channel") == channel)
            if same and _overlap_ok(record_start, record_end, entry_start, entry_end):
                return poster
        return None
