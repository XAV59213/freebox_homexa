"""Contrôle des répétitions avec le guide TNT embarqué, le jour de la diffusion.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.

Même titre : sous-titre et horaire mis à jour (option activée par défaut).
Titre différent : notification persistante, et notification mobile facultative
avec les actions Annuler et Garder. Sans réponse, l'enregistrement est gardé.
"""
from __future__ import annotations

from datetime import timedelta
import logging
from collections.abc import Callable

from homeassistant.components import persistent_notification
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .pvr_api import ChannelNotFound, FreeboxPvrError, find_channel, parse_aliases
from .pvr_const import CONF_PVR_CHANNEL_ALIASES, SLOT_ATTRIBUTE, adjust_repeats, notify_targets
from .pvr_repeat import RepeatManager, RepeatRule, match_guide_program, occurrences, same_title
from .tnt_setup import TNT_COORDINATORS_KEY

_LOGGER = logging.getLogger(__name__)

ACTION_CANCEL = "HOMEXA_PVR_CANCEL_"
ACTION_KEEP = "HOMEXA_PVR_KEEP_"

TEXTS = {
    "fr": {
        "title": "Homexa : programme différent",
        "message": (
            "Répétition « {rule} » sur {channel} : {day} à {time}, le guide annonce « {prog} ». "
            "L'enregistrement est maintenu, sauf si vous l'annulez."
        ),
        "cancel": "Annuler",
        "keep": "Garder",
        "days": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
    },
    "en": {
        "title": "Homexa: different program",
        "message": (
            "Repeat “{rule}” on {channel}: on {day} at {time}, the guide lists “{prog}”. "
            "The recording is kept unless you cancel it."
        ),
        "cancel": "Cancel",
        "keep": "Keep",
        "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    },
}


def notification_id(rule_id: str, occ_start: int) -> str:
    return f"{DOMAIN}_pvr_{rule_id}_{occ_start}"


def _copy_program(value: object) -> dict[str, object] | None:
    if not isinstance(value, dict) or not value.get("start"):
        return None
    program: dict[str, object] = {}
    for key, item in value.items():
        if isinstance(key, str):
            program[key] = item
    return program


def guide_programs(
    hass: HomeAssistant,
    entry_id: str,
    channels: dict[str, dict[str, object]],
    aliases: dict[str, str],
) -> dict[str, list[dict[str, object]]]:
    """Programmes du guide TNT Homexa, indexés par uuid de chaîne Freebox."""
    bundle = hass.data.get(DOMAIN)
    coordinators = bundle.get(TNT_COORDINATORS_KEY) if isinstance(bundle, dict) else None
    coordinator = coordinators.get(entry_id) if isinstance(coordinators, dict) else None
    data = getattr(coordinator, "data", None)
    if not isinstance(data, dict):
        return {}
    result: dict[str, list[dict[str, object]]] = {}
    for item in data.values():
        if not isinstance(item, dict):
            continue
        name = item.get("channel_name")
        if not isinstance(name, str) or not name:
            continue
        try:
            uuid = str(find_channel(channels, name, aliases).get("uuid") or "")
        except ChannelNotFound:
            continue
        if not uuid:
            continue
        for attribute in SLOT_ATTRIBUTE.values():
            program = _copy_program(item.get(attribute))
            if program is not None:
                result.setdefault(uuid, []).append(program)
    return result


def guide_channel_names(
    hass: HomeAssistant,
    entry_id: str,
    channels: dict[str, dict[str, object]],
    aliases: dict[str, str],
) -> dict[str, str | None]:
    """Nom affiché du guide vers l'uuid Freebox (None si la chaîne est inconnue)."""
    bundle = hass.data.get(DOMAIN)
    coordinators = bundle.get(TNT_COORDINATORS_KEY) if isinstance(bundle, dict) else None
    coordinator = coordinators.get(entry_id) if isinstance(coordinators, dict) else None
    data = getattr(coordinator, "data", None)
    if not isinstance(data, dict):
        return {}
    result: dict[str, str | None] = {}
    for item in data.values():
        if not isinstance(item, dict):
            continue
        name = item.get("channel_name")
        if not isinstance(name, str) or not name or name in result:
            continue
        try:
            result[name] = str(find_channel(channels, name, aliases).get("uuid") or "") or None
        except ChannelNotFound:
            result[name] = None
    return result


class GuideHost:
    """Données minimales pour le contrôle du guide."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        options: dict[str, object],
        client: object,
        repeats: RepeatManager,
    ) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.options = options
        self.client = client
        self.repeats = repeats
        self.refresh: object | None = None


async def async_check_guide(
    host: GuideHost,
    records: list[dict[str, object]],
    channels: dict[str, dict[str, object]],
) -> bool:
    """Met à jour les répétitions du jour. Vrai si un enregistrement a été modifié."""
    if not host.repeats.rules:
        return False
    aliases = parse_aliases(
        host.options.get(CONF_PVR_CHANNEL_ALIASES) if isinstance(host.options.get(CONF_PVR_CHANNEL_ALIASES), str) else ""
    )
    programs = guide_programs(host.hass, host.entry_id, channels, aliases)
    if not programs:
        return False
    now = dt_util.utcnow()
    now_ts = int(now.timestamp())
    adjust = adjust_repeats(host.options)
    by_id = {record.get("id"): record for record in records}
    modified = False
    save = False
    update = getattr(host.client, "update_record", None)
    for rule in host.repeats.rules:
        if rule.paused:
            continue
        for occ_start, occ_end in occurrences(rule, now, timedelta(hours=24)):
            if occ_start <= now_ts:
                continue
            linked = rule.occ_records.get(str(occ_start))
            record = by_id.get(linked)
            if not isinstance(record, dict) or record.get("state") != "waiting_start_time":
                continue
            program = match_guide_program(programs.get(rule.channel_uuid, []), occ_start, occ_end)
            if program is None:
                continue
            title = program.get("title")
            if same_title(title if isinstance(title, str) else None, rule.title):
                if not adjust or not callable(update):
                    continue
                shift_raw = program.get("_start")
                shift = int(shift_raw) - occ_start if isinstance(shift_raw, int) else 0
                new_start = max(occ_start + shift - rule.margin_before * 60, now_ts + 60)
                new_end = occ_end + shift + rule.margin_after * 60
                subtitle = program.get("subtitle") if isinstance(program.get("subtitle"), str) else ""
                current_sub = record.get("subname") if isinstance(record.get("subname"), str) else ""
                if (record.get("start"), record.get("end"), current_sub) != (new_start, new_end, subtitle):
                    try:
                        await update(record, {"start": new_start, "end": new_end, "subname": subtitle})
                        modified = True
                    except FreeboxPvrError:
                        _LOGGER.warning("PVR : mise à jour de répétition impossible")
            elif occ_start not in rule.notified:
                rule.notified.append(occ_start)
                save = True
                await _async_notify(host, rule, occ_start, record, program)
    if save:
        await host.repeats.async_save()
    return modified


async def _async_notify(
    host: GuideHost,
    rule: RepeatRule,
    occ_start: int,
    record: dict[str, object],
    program: dict[str, object],
) -> None:
    language = str(host.hass.config.language)
    texts = TEXTS["fr" if language.startswith("fr") else "en"]
    local = dt_util.as_local(dt_util.utc_from_timestamp(occ_start))
    days = texts["days"]
    day_name = days[local.weekday()] if isinstance(days, list) else ""
    announced = program.get("title") if isinstance(program.get("title"), str) else ""
    message = str(texts["message"]).format(
        rule=rule.title,
        channel=rule.channel_name,
        day=day_name,
        time=local.strftime("%H:%M"),
        prog=announced,
    )
    nid = notification_id(rule.id, occ_start)
    persistent_notification.async_create(host.hass, message, title=str(texts["title"]), notification_id=nid)
    record_id = record.get("id")
    for service in notify_targets(host.options):
        domain, _, name = service.partition(".")
        if domain != "notify" or not host.hass.services.has_service("notify", name):
            continue
        try:
            await host.hass.services.async_call(
                "notify",
                name,
                {
                    "title": texts["title"],
                    "message": message,
                    "data": {
                        "tag": nid,
                        "actions": [
                            {"action": f"{ACTION_CANCEL}{record_id}", "title": texts["cancel"], "destructive": True},
                            {"action": f"{ACTION_KEEP}{record_id}", "title": texts["keep"]},
                        ],
                    },
                },
                blocking=False,
            )
        except Exception:
            _LOGGER.warning("PVR : notification mobile impossible")


def async_listen_actions(hass: HomeAssistant, host: GuideHost) -> Callable[[], None]:
    """Réponses Annuler / Garder des notifications mobiles."""

    @callback
    def _handle(event: Event) -> None:
        action = event.data.get("action")
        if not isinstance(action, str) or not action.startswith((ACTION_CANCEL, ACTION_KEEP)):
            return
        tail = action.rsplit("_", 1)[-1]
        try:
            record_id = int(tail)
        except ValueError:
            return
        rule = host.repeats.rule_for_record(record_id)
        if rule is None:
            return
        occ = next((int(key) for key, value in rule.occ_records.items() if value == record_id), None)
        if occ is not None:
            persistent_notification.async_dismiss(hass, notification_id(rule.id, occ))
        if action.startswith(ACTION_CANCEL):
            hass.async_create_task(_async_cancel(host, record_id))

    return hass.bus.async_listen("mobile_app_notification_action", _handle)


async def _async_cancel(host: GuideHost, record_id: int) -> None:
    delete = getattr(host.client, "delete_record", None)
    refresh = getattr(host, "refresh", None)
    if not callable(delete):
        return
    try:
        await delete(record_id)
    except FreeboxPvrError:
        _LOGGER.warning("PVR : annulation impossible")
    if callable(refresh):
        await refresh()
