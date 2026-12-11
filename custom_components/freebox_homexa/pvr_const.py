"""Constantes PVR.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry

CONF_PVR_ENABLED = "pvr_enabled"
CONF_PVR_MARGIN_BEFORE = "pvr_margin_before"
CONF_PVR_MARGIN_AFTER = "pvr_margin_after"
CONF_PVR_QUALITY = "pvr_quality"
CONF_PVR_CHANNEL_ALIASES = "pvr_channel_aliases"
CONF_PVR_ADJUST_REPEATS = "pvr_adjust_repeats"
CONF_PVR_NOTIFY = "pvr_notify"

DEFAULT_MARGIN_BEFORE = 5
DEFAULT_MARGIN_AFTER = 10
DEFAULT_QUALITY = "auto"
DEFAULT_ADJUST_REPEATS = True
QUALITIES = ("auto", "hd", "sd", "ld")

SCAN_INTERVAL = timedelta(minutes=5)
CHANNELS_REFRESH = timedelta(hours=6)

# Créneaux du guide TNT embarqué. « now » est le créneau « current » des capteurs.
GUIDE_SLOTS = ("now", "current", "next", "prime_time", "second_part")
SLOT_ATTRIBUTE = {
    "now": "current",
    "current": "current",
    "next": "next",
    "prime_time": "prime_time",
    "second_part": "second_part",
}

ACTIVE_STATES = frozenset({"waiting_start_time", "starting", "running"})
UPCOMING_STATES = ACTIVE_STATES | {"disabled"}
RUNNING_STATES = frozenset({"starting", "running"})
FAILED_STATES = frozenset({"failed", "start_error", "running_error"})
FINISHED_LIMIT = 50

ATTR_RECORD_ID = "record_id"
ATTR_SLOT = "slot"
ATTR_CHANNEL_NAME = "channel_name"
ATTR_CHANNEL_UUID = "channel_uuid"
ATTR_TITLE = "title"
ATTR_SUBTITLE = "subtitle"
ATTR_START = "start"
ATTR_END = "end"
ATTR_END_TIME = "end_time"
ATTR_REPEAT_WEEKLY = "repeat_weekly"
ATTR_REPEAT_ID = "repeat_id"
ATTR_ENTITY_ID = "entity_id"


def options_map(entry: ConfigEntry) -> dict[str, object]:
    """Copie les options sans dépendre du type interne de l'entrée."""
    copied: dict[str, object] = {}
    for key, value in entry.options.items():
        if isinstance(key, str):
            copied[key] = value
    return copied


def pvr_enabled(options: Mapping[str, object]) -> bool:
    """Vrai seulement si l'option est explicitement cochée."""
    return options.get(CONF_PVR_ENABLED) is True


def _bounded_int(value: object, default: int, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return default
    try:
        number = int(value)
    except ValueError:
        return default
    if number < low or number > high:
        return default
    return number


def margin_before(options: Mapping[str, object]) -> int:
    return _bounded_int(options.get(CONF_PVR_MARGIN_BEFORE), DEFAULT_MARGIN_BEFORE, 0, 60)


def margin_after(options: Mapping[str, object]) -> int:
    return _bounded_int(options.get(CONF_PVR_MARGIN_AFTER), DEFAULT_MARGIN_AFTER, 0, 120)


def quality_option(options: Mapping[str, object]) -> str:
    value = options.get(CONF_PVR_QUALITY, DEFAULT_QUALITY)
    if isinstance(value, str) and value in QUALITIES:
        return value
    return DEFAULT_QUALITY


def adjust_repeats(options: Mapping[str, object]) -> bool:
    value = options.get(CONF_PVR_ADJUST_REPEATS, DEFAULT_ADJUST_REPEATS)
    if isinstance(value, bool):
        return value
    return DEFAULT_ADJUST_REPEATS


def notify_targets(options: Mapping[str, object]) -> list[str]:
    raw = options.get(CONF_PVR_NOTIFY, [])
    if not isinstance(raw, list):
        return []
    targets: list[str] = []
    for item in raw:
        if isinstance(item, str) and item.startswith("notify.") and item not in targets:
            targets.append(item)
    return targets
