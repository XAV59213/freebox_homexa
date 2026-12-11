"""Répétition hebdomadaire des enregistrements.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.

L'API Freebox a des générateurs dont le format n'est pas documenté : la répétition
est gérée ici. Une occurrence déjà programmée, ou annulée ensuite, n'est jamais recréée.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
import logging
import uuid as uuidlib

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .pvr_api import FreeboxPvrError, RecordRequest, find_record_for_program, normalize_channel

_LOGGER = logging.getLogger(__name__)

HORIZON = timedelta(days=8)
DONE_RETENTION = 60 * 60 * 24 * 30


def compute_end(start: datetime, end_time: time) -> datetime:
    """Fin à l'heure donnée, le jour même, ou le lendemain si elle n'est pas après le début."""
    local = dt_util.as_local(start)
    end = local.replace(hour=end_time.hour, minute=end_time.minute, second=0, microsecond=0)
    if end <= local:
        end = (local + timedelta(days=1)).replace(
            hour=end_time.hour, minute=end_time.minute, second=0, microsecond=0
        )
    return end


def same_title(left: str | None, right: str | None) -> bool:
    """Même programme une fois les titres normalisés, ou l'un commence par l'autre."""
    normalized_left, normalized_right = normalize_channel(left), normalize_channel(right)
    if not normalized_left or not normalized_right:
        return False
    return (
        normalized_left == normalized_right
        or normalized_left.startswith(normalized_right)
        or normalized_right.startswith(normalized_left)
    )


def _program_timestamp(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if not isinstance(value, str) or not value:
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is None:
        return None
    return int(parsed.timestamp())


def match_guide_program(
    programs: list[dict[str, object]], occ_start: int, occ_end: int
) -> dict[str, object] | None:
    """Programme du guide sur le créneau : début à ±90 min et recouvrement maximal."""
    best: dict[str, object] | None = None
    best_overlap = 0
    for program in programs:
        start = _program_timestamp(program.get("start"))
        stop_value = program.get("stop")
        end = _program_timestamp(stop_value if stop_value else program.get("end"))
        if start is None or end is None or abs(start - occ_start) > 90 * 60:
            continue
        overlap = min(end, occ_end) - max(start, occ_start)
        if overlap > best_overlap:
            matched = dict(program)
            matched["_start"] = start
            matched["_end"] = end
            best, best_overlap = matched, overlap
    return best


@dataclass
class RepeatRule:
    """Une chaîne, un jour, une heure locale et une durée."""

    id: str
    channel_uuid: str
    channel_name: str
    title: str
    weekday: int
    time: str
    duration: int
    margin_before: int
    margin_after: int
    quality: str
    subtitle: str | None = None
    paused: bool = False
    done: list[int] = field(default_factory=list)
    record_ids: list[int] = field(default_factory=list)
    notified: list[int] = field(default_factory=list)
    occ_records: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "channel_uuid": self.channel_uuid,
            "channel_name": self.channel_name,
            "title": self.title,
            "weekday": self.weekday,
            "time": self.time,
            "duration": self.duration,
            "margin_before": self.margin_before,
            "margin_after": self.margin_after,
            "quality": self.quality,
            "subtitle": self.subtitle,
            "paused": self.paused,
            "done": list(self.done),
            "record_ids": list(self.record_ids),
            "notified": list(self.notified),
            "occ_records": dict(self.occ_records),
        }


def occurrences(rule: RepeatRule, now: datetime, horizon: timedelta = HORIZON) -> list[tuple[int, int]]:
    """Occurrences (début, fin) en timestamp, sans les marges, jusqu'à now + horizon."""
    zone = dt_util.get_default_time_zone()
    hour_text, _, minute_text = rule.time.partition(":")
    try:
        hour, minute = int(hour_text), int(minute_text)
    except ValueError:
        return []
    local_now = now.astimezone(zone)
    day = local_now.date() - timedelta(days=1)
    result: list[tuple[int, int]] = []
    while True:
        if day.weekday() == rule.weekday:
            start = datetime(day.year, day.month, day.day, hour, minute, tzinfo=zone)
            end = start + timedelta(minutes=rule.duration)
            if start > local_now + horizon:
                break
            if end > local_now:
                result.append((int(start.timestamp()), int(end.timestamp())))
        if datetime(day.year, day.month, day.day, tzinfo=zone) > local_now + horizon:
            break
        day += timedelta(days=1)
    return result


def _as_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value)


def _int_list(value: object) -> list[int]:
    if not isinstance(value, list):
        return []
    numbers: list[int] = []
    for item in value:
        number = _as_int(item)
        if number is not None:
            numbers.append(number)
    return numbers


def rule_from_dict(raw: object) -> RepeatRule | None:
    if not isinstance(raw, dict):
        return None
    identity = raw.get("id")
    channel_uuid = raw.get("channel_uuid")
    channel_name = raw.get("channel_name")
    title = raw.get("title")
    weekday = _as_int(raw.get("weekday"))
    clock = raw.get("time")
    duration = _as_int(raw.get("duration"))
    if (
        not isinstance(identity, str)
        or not isinstance(channel_uuid, str)
        or not isinstance(channel_name, str)
        or not isinstance(title, str)
        or weekday is None
        or not isinstance(clock, str)
        or duration is None
    ):
        return None
    occ: dict[str, int] = {}
    raw_occ = raw.get("occ_records")
    if isinstance(raw_occ, dict):
        for key, value in raw_occ.items():
            number = _as_int(value)
            if isinstance(key, str) and number is not None:
                occ[key] = number
    subtitle = raw.get("subtitle")
    quality = raw.get("quality")
    return RepeatRule(
        id=identity,
        channel_uuid=channel_uuid,
        channel_name=channel_name,
        title=title,
        weekday=weekday,
        time=clock,
        duration=max(1, duration),
        margin_before=_as_int(raw.get("margin_before")) or 0,
        margin_after=_as_int(raw.get("margin_after")) or 0,
        quality=quality if isinstance(quality, str) else "auto",
        subtitle=subtitle if isinstance(subtitle, str) else None,
        paused=raw.get("paused") is True,
        done=_int_list(raw.get("done")),
        record_ids=_int_list(raw.get("record_ids")),
        notified=_int_list(raw.get("notified")),
        occ_records=occ,
    )


class RepeatManager:
    """Règles de répétition d'une Freebox, stockées dans .storage."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self.hass = hass
        self._store: Store[dict[str, object]] = Store(hass, 1, f"{DOMAIN}.{entry_id}.pvr_repeats")
        self.rules: list[RepeatRule] = []

    async def async_load(self) -> None:
        data = await self._store.async_load()
        saved = data.get("rules") if isinstance(data, dict) else None
        self.rules = []
        if isinstance(saved, list):
            for item in saved:
                rule = rule_from_dict(item)
                if rule is not None:
                    self.rules.append(rule)

    async def async_save(self) -> None:
        await self._store.async_save({"rules": [rule.as_dict() for rule in self.rules]})

    def find(self, channel_uuid: str, weekday: int, clock: str) -> RepeatRule | None:
        for rule in self.rules:
            if rule.channel_uuid == channel_uuid and rule.weekday == weekday and rule.time == clock:
                return rule
        return None

    def get(self, rule_id: str) -> RepeatRule | None:
        for rule in self.rules:
            if rule.id == rule_id:
                return rule
        return None

    def rule_for_record(self, record_id: object) -> RepeatRule | None:
        number = _as_int(record_id)
        if number is None:
            return None
        for rule in self.rules:
            if number in rule.record_ids:
                return rule
        return None

    async def async_add(
        self,
        *,
        channel_uuid: str,
        channel_name: str,
        title: str,
        subtitle: str | None,
        start: int,
        end: int,
        margin_before: int,
        margin_after: int,
        quality: str,
        first_record_id: object = None,
    ) -> RepeatRule:
        local = dt_util.as_local(dt_util.utc_from_timestamp(start))
        weekday, clock = local.weekday(), local.strftime("%H:%M")
        rule = self.find(channel_uuid, weekday, clock)
        if rule is None:
            rule = RepeatRule(
                id=uuidlib.uuid4().hex[:8],
                channel_uuid=channel_uuid,
                channel_name=channel_name,
                title=title,
                subtitle=None,
                weekday=weekday,
                time=clock,
                duration=max(1, round((end - start) / 60)),
                margin_before=int(margin_before),
                margin_after=int(margin_after),
                quality=quality,
            )
            self.rules.append(rule)
        if start not in rule.done:
            rule.done.append(start)
        record_id = _as_int(first_record_id)
        if record_id is not None and record_id not in rule.record_ids:
            rule.record_ids.append(record_id)
        if record_id is not None:
            rule.occ_records[str(start)] = record_id
        await self.async_save()
        return rule

    async def async_remove(self, rule_id: str) -> RepeatRule | None:
        rule = self.get(rule_id)
        if rule is not None:
            self.rules.remove(rule)
            await self.async_save()
        return rule

    async def async_set_paused(self, rule_id: str, paused: bool) -> RepeatRule | None:
        rule = self.get(rule_id)
        if rule is not None:
            rule.paused = paused
            await self.async_save()
        return rule

    def next_occurrence(self, rule: RepeatRule) -> int | None:
        found = occurrences(rule, dt_util.utcnow(), timedelta(days=8))
        return found[0][0] if found else None

    async def async_ensure(self, client: object, records: list[dict[str, object]]) -> bool:
        """Programme les occurrences manquantes. Une occurrence annulée (déjà dans done) n'est pas recréée."""
        create = getattr(client, "create_record", None)
        if not callable(create):
            return False
        now = dt_util.utcnow()
        now_ts = int(now.timestamp())
        created = False
        changed = False
        for rule in self.rules:
            if rule.paused:
                continue
            for start, end in occurrences(rule, now):
                if start in rule.done:
                    continue
                existing = find_record_for_program(records, rule.channel_uuid, start, end)
                if existing is None:
                    request = RecordRequest(
                        channel_uuid=rule.channel_uuid,
                        channel_name=rule.channel_name,
                        title=rule.title,
                        subtitle=rule.subtitle,
                        start=start,
                        end=end,
                        margin_before=rule.margin_before,
                        margin_after=rule.margin_after,
                        quality=rule.quality,
                    )
                    if start - request.margin_before * 60 < now_ts + 30:
                        continue
                    try:
                        created_row = await create(request)
                    except FreeboxPvrError:
                        _LOGGER.warning("PVR : répétition impossible à créer")
                        continue
                    existing = created_row if isinstance(created_row, dict) else {}
                    created = True
                rule.done.append(start)
                record_id = _as_int(existing.get("id")) if isinstance(existing, dict) else None
                if record_id is not None and record_id not in rule.record_ids:
                    rule.record_ids.append(record_id)
                if record_id is not None:
                    rule.occ_records[str(start)] = record_id
                changed = True
            limit = now_ts - DONE_RETENTION
            kept_notified = [stamp for stamp in rule.notified if stamp >= limit]
            if len(kept_notified) != len(rule.notified):
                rule.notified = kept_notified
                changed = True
            kept_occ = {
                key: value for key, value in rule.occ_records.items() if key.isdigit() and int(key) >= limit
            }
            if len(kept_occ) != len(rule.occ_records):
                rule.occ_records = kept_occ
                changed = True
            kept_done = [stamp for stamp in rule.done if stamp >= limit]
            if len(kept_done) != len(rule.done):
                rule.done = kept_done
                changed = True
            if len(rule.record_ids) > 20:
                rule.record_ids = rule.record_ids[-20:]
                changed = True
        if changed:
            await self.async_save()
        return created
