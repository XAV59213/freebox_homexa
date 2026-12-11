"""Actions d'enregistrement TV.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, time

import voluptuous as vol

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    SERVICE_CANCEL,
    SERVICE_DELETE_FINISHED,
    SERVICE_PAUSE_RECORD,
    SERVICE_PAUSE_REPEAT,
    SERVICE_RECORD,
    SERVICE_RESUME_RECORD,
    SERVICE_RESUME_REPEAT,
    SERVICE_STOP_RECORD,
    SERVICE_STOP_REPEAT,
)
from .pvr_api import (
    ChannelNotFound,
    FreeboxPvrError,
    PermissionMissing,
    RecordRequest,
    find_channel,
    find_record_for_program,
    parse_aliases,
    record_identifier,
)
from .pvr_const import (
    ATTR_CHANNEL_NAME,
    ATTR_CHANNEL_UUID,
    ATTR_END,
    ATTR_END_TIME,
    ATTR_RECORD_ID,
    ATTR_REPEAT_ID,
    ATTR_REPEAT_WEEKLY,
    ATTR_SLOT,
    ATTR_START,
    ATTR_SUBTITLE,
    ATTR_TITLE,
    CONF_PVR_CHANNEL_ALIASES,
    GUIDE_SLOTS,
    QUALITIES,
    RUNNING_STATES,
    SLOT_ATTRIBUTE,
    margin_after,
    margin_before,
    options_map,
    quality_option,
)
from .pvr_coordinator import PvrCoordinator, PvrData
from .pvr_repeat import compute_end

_NAME = vol.All(cv.string, vol.Length(min=1, max=255))
_SHORT = vol.All(cv.string, vol.Length(min=1, max=100))
_ENTRY = vol.All(cv.string, vol.Length(max=64))


def _target() -> dict[vol.Optional, object]:
    """Champs de ciblage neufs : un marqueur Voluptuous ne se partage pas entre schémas."""
    return {
        vol.Optional("config_entry_id"): _ENTRY,
        vol.Optional("device_id"): vol.Any(cv.string, [cv.string]),
    }

RECORD_SCHEMA = vol.Schema({
    vol.Optional(ATTR_ENTITY_ID): cv.entity_id,
    vol.Optional(ATTR_SLOT, default="now"): vol.In(GUIDE_SLOTS),
    vol.Optional(ATTR_CHANNEL_NAME): _SHORT,
    vol.Optional(ATTR_CHANNEL_UUID): _SHORT,
    vol.Optional(ATTR_TITLE): _NAME,
    vol.Optional(ATTR_SUBTITLE): vol.Any(None, "", _NAME),
    vol.Optional(ATTR_START): vol.Any(cv.datetime, cv.positive_int),
    vol.Optional(ATTR_END): vol.Any(cv.datetime, cv.positive_int),
    vol.Optional(ATTR_END_TIME): cv.time,
    vol.Optional(ATTR_REPEAT_WEEKLY, default=False): cv.boolean,
    vol.Optional("margin_before"): vol.All(vol.Coerce(int), vol.Range(min=0, max=60)),
    vol.Optional("margin_after"): vol.All(vol.Coerce(int), vol.Range(min=0, max=120)),
    vol.Optional("quality"): vol.In(QUALITIES),
    **_target(),
})

CANCEL_SCHEMA = vol.Schema({
    vol.Optional(ATTR_RECORD_ID): vol.All(vol.Coerce(int), vol.Range(min=0)),
    vol.Optional(ATTR_ENTITY_ID): cv.entity_id,
    vol.Optional(ATTR_SLOT, default="now"): vol.In(GUIDE_SLOTS),
    vol.Optional(ATTR_CHANNEL_NAME): _SHORT,
    vol.Optional(ATTR_CHANNEL_UUID): _SHORT,
    vol.Optional(ATTR_START): vol.Any(cv.datetime, cv.positive_int),
    **_target(),
})

_RECORD_ID_SCHEMA = vol.Schema({
    vol.Required(ATTR_RECORD_ID): vol.All(vol.Coerce(int), vol.Range(min=0)),
    **_target(),
})
_REPEAT_ID_SCHEMA = vol.Schema({
    vol.Required(ATTR_REPEAT_ID): _SHORT,
    **_target(),
})
STOP_REPEAT_SCHEMA = vol.Schema({
    vol.Required(ATTR_REPEAT_ID): _SHORT,
    vol.Optional("cancel_scheduled", default=False): cv.boolean,
    vol.Optional("keep_record_id"): vol.Coerce(int),
    **_target(),
})

PVR_SCHEMAS = {
    SERVICE_RECORD: RECORD_SCHEMA,
    SERVICE_CANCEL: CANCEL_SCHEMA,
    SERVICE_PAUSE_RECORD: _RECORD_ID_SCHEMA,
    SERVICE_RESUME_RECORD: _RECORD_ID_SCHEMA,
    SERVICE_STOP_RECORD: _RECORD_ID_SCHEMA,
    SERVICE_DELETE_FINISHED: _RECORD_ID_SCHEMA,
    SERVICE_PAUSE_REPEAT: _REPEAT_ID_SCHEMA,
    SERVICE_RESUME_REPEAT: _REPEAT_ID_SCHEMA,
    SERVICE_STOP_REPEAT: STOP_REPEAT_SCHEMA,
}


def call_map(call: ServiceCall) -> dict[str, object]:
    mapped: dict[str, object] = {}
    for key, value in call.data.items():
        if isinstance(key, str):
            mapped[key] = value
    return mapped


def to_timestamp(value: object) -> int | None:
    """Convertit datetime, chaîne ISO ou timestamp."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise _invalid(str(value))
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        parsed = dt_util.parse_datetime(value)
        if parsed is None:
            raise _invalid(value)
        value = parsed
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt_util.get_default_time_zone())
        return int(value.timestamp())
    raise _invalid(str(value))


def _invalid(value: str) -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="pvr_invalid_datetime",
        translation_placeholders={"value": value},
    )


def _error(key: str, **placeholders: str) -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain=DOMAIN, translation_key=key, translation_placeholders=placeholders or None,
    )


def _api_error(err: Exception) -> HomeAssistantError:
    if isinstance(err, PermissionMissing):
        return HomeAssistantError(translation_domain=DOMAIN, translation_key="pvr_permission_missing")
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="pvr_api_error",
        translation_placeholders={"error": type(err).__name__},
    )


def snapshot(coordinator: PvrCoordinator) -> PvrData:
    if coordinator.permission_missing:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="pvr_permission_missing")
    if not coordinator.last_update_success:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="pvr_api_error", translation_placeholders={"error": "unavailable"},
        )
    data = coordinator.data
    if not isinstance(data, PvrData):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="pvr_api_error", translation_placeholders={"error": "unavailable"},
        )
    return data


def program_from_entity(hass: HomeAssistant, data: Mapping[str, object]) -> dict[str, object]:
    """Lit un créneau du guide TNT embarqué (now, next, prime_time, second_part)."""
    entity_id = data.get(ATTR_ENTITY_ID)
    if not isinstance(entity_id, str):
        raise _error("pvr_missing_fields")
    state = hass.states.get(entity_id)
    if state is None:
        raise _error("pvr_entity_not_found", entity_id=entity_id)
    slot = data.get(ATTR_SLOT)
    slot_name = slot if isinstance(slot, str) else "now"
    attribute = SLOT_ATTRIBUTE.get(slot_name)
    if attribute is None:
        raise _error("pvr_no_program", entity_id=entity_id, slot=slot_name)
    program = state.attributes.get(attribute)
    if not isinstance(program, dict) or not program.get("start"):
        raise _error("pvr_no_program", entity_id=entity_id, slot=slot_name)
    channel = state.attributes.get(ATTR_CHANNEL_NAME)
    title = program.get("title")
    return {
        ATTR_CHANNEL_NAME: channel if isinstance(channel, str) and channel else state.name,
        ATTR_TITLE: title if isinstance(title, str) and title else state.state,
        ATTR_SUBTITLE: program.get("subtitle") if isinstance(program.get("subtitle"), str) else None,
        ATTR_START: program.get("start"),
        ATTR_END: program.get("stop") or program.get("end"),
    }


def resolve_channel(coordinator: PvrCoordinator, name: str | None, uuid: str | None) -> dict[str, object]:
    channels = snapshot(coordinator).channels
    if uuid:
        found = channels.get(uuid)
        if isinstance(found, dict):
            return found
        return {"uuid": uuid, "name": name or uuid}
    options = options_map(coordinator.config_entry)
    raw_aliases = options.get(CONF_PVR_CHANNEL_ALIASES)
    aliases = parse_aliases(raw_aliases if isinstance(raw_aliases, str) else "")
    try:
        return find_channel(channels, name or "", aliases)
    except ChannelNotFound as err:
        raise _error("pvr_channel_not_found", channel=name or "") from err


def _int_option(data: Mapping[str, object], key: str, default: int, low: int, high: int) -> int:
    if key not in data:
        return default
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _error("pvr_missing_fields")
    number = int(value)
    if number < low or number > high:
        raise _error("pvr_missing_fields")
    return number


async def async_perform_record(
    hass: HomeAssistant, coordinator: PvrCoordinator, data: Mapping[str, object],
) -> dict[str, object]:
    """Programme un enregistrement. Un programme déjà enregistré renvoie l'existant."""
    fields: dict[str, object] = {}
    if isinstance(data.get(ATTR_ENTITY_ID), str):
        fields.update(program_from_entity(hass, data))
    for key in (ATTR_CHANNEL_NAME, ATTR_TITLE, ATTR_SUBTITLE, ATTR_START, ATTR_END):
        if data.get(key) not in (None, ""):
            fields[key] = data[key]
    start = to_timestamp(fields.get(ATTR_START))
    end = to_timestamp(fields.get(ATTR_END))
    end_time = data.get(ATTR_END_TIME)
    if start is not None and isinstance(end_time, time):
        end = int(compute_end(dt_util.utc_from_timestamp(start), end_time).timestamp())
    title = fields.get(ATTR_TITLE)
    channel_name = fields.get(ATTR_CHANNEL_NAME)
    uuid_given = data.get(ATTR_CHANNEL_UUID) if isinstance(data.get(ATTR_CHANNEL_UUID), str) else None
    if not isinstance(title, str) or start is None or end is None or not (isinstance(channel_name, str) or uuid_given):
        raise _error("pvr_missing_fields")
    if end <= start:
        raise _error("pvr_end_before_start")
    now = int(dt_util.utcnow().timestamp())
    if end <= now:
        raise _error("pvr_already_finished")

    options = options_map(coordinator.config_entry)
    channel = resolve_channel(coordinator, channel_name if isinstance(channel_name, str) else None, uuid_given)
    uuid = channel.get("uuid")
    if not isinstance(uuid, str) or not uuid:
        raise _error("pvr_channel_not_found", channel=channel_name if isinstance(channel_name, str) else "")
    before = _int_option(data, "margin_before", margin_before(options), 0, 60)
    after = _int_option(data, "margin_after", margin_after(options), 0, 120)
    before_option = before
    quality = data.get("quality")
    if not isinstance(quality, str) or quality not in QUALITIES:
        quality = quality_option(options)
    resolved_name = channel.get("name")
    display_name = resolved_name if isinstance(resolved_name, str) and resolved_name else (
        channel_name if isinstance(channel_name, str) else uuid
    )
    program_start = start
    records = snapshot(coordinator).records
    subtitle = fields.get(ATTR_SUBTITLE) if isinstance(fields.get(ATTR_SUBTITLE), str) else None

    async def _repeat(record_id: object, m_before: int, m_after: int, rep_end: int) -> str | None:
        if data.get(ATTR_REPEAT_WEEKLY) is not True:
            return None
        rule = await coordinator.repeats.async_add(
            channel_uuid=uuid,
            channel_name=display_name,
            title=title,
            subtitle=subtitle,
            start=program_start,
            end=rep_end,
            margin_before=m_before,
            margin_after=m_after,
            quality=quality,
            first_record_id=record_id,
        )
        await coordinator.async_refresh()
        return rule.id

    existing = find_record_for_program(records, uuid, start, end)
    if existing is not None:
        if isinstance(end_time, time):
            new_end = int(end + after * 60)
            if new_end != existing.get("end"):
                try:
                    await coordinator.client.update_record_end(existing, new_end)
                except (PermissionMissing, FreeboxPvrError) as err:
                    raise _api_error(err) from err
                await coordinator.async_refresh()
                existing = {**existing, "end": new_end}
        rep_end, m_before, m_after = end, before, after
        if "margin_before" not in data and isinstance(existing.get("start"), int):
            m_before = min(60, max(0, round((start - existing["start"]) / 60)))
        if "margin_after" not in data and isinstance(existing.get("end"), int):
            extra = max(0, round((existing["end"] - end) / 60))
            if extra > 120:
                rep_end, extra = existing["end"], 0
            m_after = extra
        repeat_id = await _repeat(existing.get("id"), m_before, m_after, rep_end if isinstance(rep_end, int) else end)
        return {
            "record_id": existing.get("id"),
            "already_programmed": True,
            "channel_uuid": uuid,
            ATTR_REPEAT_ID: repeat_id,
        }

    if start - before * 60 < now + 30:
        start, before = now + 30, 0
    request = RecordRequest(
        channel_uuid=uuid,
        channel_name=display_name,
        title=title,
        subtitle=subtitle,
        start=start,
        end=end,
        margin_before=before,
        margin_after=after,
        quality=quality,
    )
    try:
        result = await coordinator.client.create_record(request)
    except (PermissionMissing, FreeboxPvrError) as err:
        raise _api_error(err) from err
    repeat_id = await _repeat(result.get("id"), before_option, after, end)
    await coordinator.async_refresh()
    return {
        ATTR_REPEAT_ID: repeat_id,
        "record_id": result.get("id"),
        "already_programmed": False,
        "channel_uuid": uuid,
        "channel_name": request.channel_name,
        "start": dt_util.utc_from_timestamp(request.start - request.margin_before * 60).isoformat(),
        "end": dt_util.utc_from_timestamp(request.end + request.margin_after * 60).isoformat(),
        "conflict": result.get("conflict") is True,
    }


async def async_perform_cancel(
    hass: HomeAssistant, coordinator: PvrCoordinator, data: Mapping[str, object],
) -> dict[str, object]:
    record_id = data.get(ATTR_RECORD_ID)
    if isinstance(record_id, bool) or not isinstance(record_id, (int, float)):
        fields: dict[str, object] = {}
        if isinstance(data.get(ATTR_ENTITY_ID), str):
            fields.update(program_from_entity(hass, data))
        if isinstance(data.get(ATTR_CHANNEL_NAME), str):
            fields[ATTR_CHANNEL_NAME] = data[ATTR_CHANNEL_NAME]
        if data.get(ATTR_START) not in (None, ""):
            fields[ATTR_START] = data[ATTR_START]
        start = to_timestamp(fields.get(ATTR_START))
        name = fields.get(ATTR_CHANNEL_NAME)
        uuid = data.get(ATTR_CHANNEL_UUID) if isinstance(data.get(ATTR_CHANNEL_UUID), str) else None
        if start is None or not (isinstance(name, str) or uuid):
            raise _error("pvr_missing_fields")
        channel = resolve_channel(coordinator, name if isinstance(name, str) else None, uuid)
        channel_uuid = channel.get("uuid")
        if not isinstance(channel_uuid, str):
            raise _error("pvr_channel_not_found", channel=name if isinstance(name, str) else "")
        found = find_record_for_program(snapshot(coordinator).records, channel_uuid, start, None)
        if found is None:
            raise _error("pvr_record_not_found")
        record_id = record_identifier(found)
    try:
        await coordinator.client.delete_record(int(record_id))
    except (PermissionMissing, FreeboxPvrError) as err:
        raise _api_error(err) from err
    await coordinator.async_refresh()
    return {"record_id": int(record_id), "cancelled": True}


def _record(coordinator: PvrCoordinator, record_id: int) -> dict[str, object]:
    for record in snapshot(coordinator).records:
        if record.get("id") == record_id:
            return record
    raise _error("pvr_record_id_not_found", record_id=str(record_id))


async def async_perform_pause(coordinator: PvrCoordinator, record_id: int) -> dict[str, object]:
    record = _record(coordinator, record_id)
    if record.get("state") in RUNNING_STATES:
        raise _error("pvr_already_running")
    try:
        await coordinator.client.set_enabled(record, False)
    except (PermissionMissing, FreeboxPvrError) as err:
        raise _api_error(err) from err
    await coordinator.async_refresh()
    return {ATTR_RECORD_ID: record.get("id"), "paused": True}


async def async_perform_resume(coordinator: PvrCoordinator, record_id: int) -> dict[str, object]:
    record = _record(coordinator, record_id)
    try:
        await coordinator.client.set_enabled(record, True)
    except (PermissionMissing, FreeboxPvrError) as err:
        raise _api_error(err) from err
    await coordinator.async_refresh()
    return {ATTR_RECORD_ID: record.get("id"), "paused": False}


async def async_perform_stop(coordinator: PvrCoordinator, record_id: int) -> dict[str, object]:
    record = _record(coordinator, record_id)
    if record.get("state") not in RUNNING_STATES:
        raise _error("pvr_not_running")
    try:
        await coordinator.client.stop_record(record, int(dt_util.utcnow().timestamp()))
    except (PermissionMissing, FreeboxPvrError) as err:
        raise _api_error(err) from err
    await coordinator.async_refresh()
    return {ATTR_RECORD_ID: record.get("id"), "stopped": True}


async def async_perform_delete_finished(coordinator: PvrCoordinator, record_id: int) -> dict[str, object]:
    if not any(record.get("id") == record_id for record in snapshot(coordinator).finished):
        raise _error("pvr_record_id_not_found", record_id=str(record_id))
    try:
        await coordinator.client.delete_finished(record_id)
    except (PermissionMissing, FreeboxPvrError) as err:
        raise _api_error(err) from err
    await coordinator.async_refresh()
    return {ATTR_RECORD_ID: record_id, "deleted": True}


async def async_perform_repeat_pause(coordinator: PvrCoordinator, rule_id: str, paused: bool) -> dict[str, object]:
    rule = await coordinator.repeats.async_set_paused(rule_id, paused)
    if rule is None:
        raise _error("pvr_repeat_not_found")
    now = int(dt_util.utcnow().timestamp())
    wanted = "waiting_start_time" if paused else "disabled"
    changed: list[int] = []
    for record in snapshot(coordinator).records:
        if record.get("id") in rule.record_ids and record.get("state") == wanted and _start_after(record, now):
            try:
                await coordinator.client.set_enabled(record, not paused)
            except (PermissionMissing, FreeboxPvrError) as err:
                raise _api_error(err) from err
            ident = record.get("id")
            if isinstance(ident, int) and not isinstance(ident, bool):
                changed.append(ident)
    await coordinator.async_refresh()
    return {ATTR_REPEAT_ID: rule.id, "paused": paused, "records": changed}


def _start_after(record: Mapping[str, object], now: int) -> bool:
    start = record.get("start")
    return isinstance(start, int) and not isinstance(start, bool) and start > now


async def async_perform_stop_repeat(
    coordinator: PvrCoordinator, rule_id: str, cancel_scheduled: bool, keep_record_id: int | None,
) -> dict[str, object]:
    rule = await coordinator.repeats.async_remove(rule_id)
    if rule is None:
        raise _error("pvr_repeat_not_found")
    cancelled: list[int] = []
    if cancel_scheduled:
        now = int(dt_util.utcnow().timestamp())
        for record in list(snapshot(coordinator).records):
            ident = record.get("id")
            if not isinstance(ident, int) or isinstance(ident, bool) or ident == keep_record_id:
                continue
            if ident in rule.record_ids and record.get("state") == "waiting_start_time" and _start_after(record, now):
                try:
                    await coordinator.client.delete_record(ident)
                except (PermissionMissing, FreeboxPvrError) as err:
                    raise _api_error(err) from err
                cancelled.append(ident)
    await coordinator.async_refresh()
    return {ATTR_REPEAT_ID: rule.id, "stopped": True, "cancelled": cancelled}


def _require_id(data: Mapping[str, object]) -> int:
    value = data.get(ATTR_RECORD_ID)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _error("pvr_record_id_not_found", record_id="")
    return int(value)


def _require_rule(data: Mapping[str, object]) -> str:
    value = data.get(ATTR_REPEAT_ID)
    if not isinstance(value, str) or not value:
        raise _error("pvr_repeat_not_found")
    return value


async def async_pvr_record(hass: HomeAssistant, coordinator: PvrCoordinator, call: ServiceCall) -> dict[str, object]:
    return await async_perform_record(hass, coordinator, call_map(call))


async def async_pvr_cancel(hass: HomeAssistant, coordinator: PvrCoordinator, call: ServiceCall) -> dict[str, object]:
    return await async_perform_cancel(hass, coordinator, call_map(call))


async def async_pvr_pause_record(coordinator: PvrCoordinator, call: ServiceCall) -> dict[str, object]:
    return await async_perform_pause(coordinator, _require_id(call_map(call)))


async def async_pvr_resume_record(coordinator: PvrCoordinator, call: ServiceCall) -> dict[str, object]:
    return await async_perform_resume(coordinator, _require_id(call_map(call)))


async def async_pvr_stop_record(coordinator: PvrCoordinator, call: ServiceCall) -> dict[str, object]:
    return await async_perform_stop(coordinator, _require_id(call_map(call)))


async def async_pvr_delete_finished(coordinator: PvrCoordinator, call: ServiceCall) -> dict[str, object]:
    return await async_perform_delete_finished(coordinator, _require_id(call_map(call)))


async def async_pvr_pause_repeat(coordinator: PvrCoordinator, call: ServiceCall) -> dict[str, object]:
    return await async_perform_repeat_pause(coordinator, _require_rule(call_map(call)), True)


async def async_pvr_resume_repeat(coordinator: PvrCoordinator, call: ServiceCall) -> dict[str, object]:
    return await async_perform_repeat_pause(coordinator, _require_rule(call_map(call)), False)


async def async_pvr_stop_repeat(coordinator: PvrCoordinator, call: ServiceCall) -> dict[str, object]:
    data = call_map(call)
    keep = data.get("keep_record_id")
    keep_id = int(keep) if isinstance(keep, (int, float)) and not isinstance(keep, bool) else None
    return await async_perform_stop_repeat(coordinator, _require_rule(data), data.get("cancel_scheduled") is True, keep_id)


def coordinator_from_hass(hass: HomeAssistant, call: ServiceCall) -> PvrCoordinator:
    """Coordinateur PVR de l'entrée visée. Rien si l'option est décochée."""
    from .services import async_resolve_entries

    found: PvrCoordinator | None = None
    enabled = False
    for entry in async_resolve_entries(hass, call):
        if not pvr_enabled_entry(entry):
            continue
        enabled = True
        value = getattr(entry.runtime_data, "pvr", None)
        if isinstance(value, PvrCoordinator):
            found = value
            break
    if found is None:
        if not enabled:
            raise _error("pvr_disabled")
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="pvr_api_error",
            translation_placeholders={"error": "unavailable"},
        )
    return found


def pvr_enabled_entry(entry: object) -> bool:
    from .pvr_const import pvr_enabled as enabled

    options = getattr(entry, "options", None)
    if not isinstance(options, Mapping):
        return False
    copied: dict[str, object] = {}
    for key, value in options.items():
        if isinstance(key, str):
            copied[key] = value
    return enabled(copied)
