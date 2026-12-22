"""PVR : guide, manuel, doublon, marges, répétition, droit manquant, option désactivée.

Aucun appareil réel : le client TV est un faux objet.
"""
from datetime import datetime, time, timedelta
from unittest.mock import AsyncMock

from freebox_api.exceptions import InsufficientPermissionsError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freebox_homexa.const import DOMAIN
from custom_components.freebox_homexa.pvr_api import (
    FreeboxPvrClient,
    RecordRequest,
    find_channel,
    find_record_for_program,
    normalize_channel,
    parse_aliases,
)
from custom_components.freebox_homexa.pvr_const import CONF_PVR_ENABLED
from custom_components.freebox_homexa.pvr_coordinator import PvrCoordinator
from custom_components.freebox_homexa.pvr_entities import pvr_binary_sensors, pvr_sensors
from custom_components.freebox_homexa.pvr_issues import pvr_permission_issue_id
from custom_components.freebox_homexa.pvr_repeat import (
    RepeatManager,
    RepeatRule,
    compute_end,
    same_title,
)
from custom_components.freebox_homexa.pvr_services import async_perform_record
from custom_components.freebox_homexa.pvr_setup import async_setup_pvr
from custom_components.freebox_homexa.router import FreeboxRouter
from custom_components.freebox_homexa.services import async_setup_services

MAC = "00:00:00:00:00:2A"
pytestmark = pytest.mark.usefixtures("enable_custom")


class FakeTv:
    """API TV mémoire, sans réseau."""

    def __init__(self) -> None:
        self.records: list[dict[str, object]] = []
        self.finished: list[dict[str, object]] = []
        self.finished_payload: object | None = None
        self.finished_error: Exception | None = None
        self.created: list[dict[str, object]] = []
        self.error: Exception | None = None
        self._next_id = 40

    async def get_tv_channels(self) -> object:
        self._maybe_fail()
        return {
            "uuid-tf1": {"uuid": "uuid-tf1", "name": "TF1", "available": True, "has_abo": True},
            "uuid-eq": {"uuid": "uuid-eq", "name": "L'Equipe HD", "available": True},
            "uuid-canal": {"uuid": "uuid-canal", "name": "Canal+", "available": True},
            "uuid-rmc1": {"uuid": "uuid-rmc1", "name": "RMC Story", "available": True},
            "uuid-rmc2": {"uuid": "uuid-rmc2", "name": "RMC Découverte", "available": True},
        }

    async def get_programmed_tv_records(self) -> object:
        self._maybe_fail()
        return list(self.records)

    async def get_finished_tv_records(self) -> object:
        if self.finished_error is not None:
            raise self.finished_error
        return self.finished_payload if self.finished_payload is not None else list(self.finished)

    async def get_tv_records_configuration(self) -> object:
        return {"media": "disque", "path": "Enregistrements"}

    async def get_tv_records_media_list(self) -> object:
        return []

    async def create_tv_record(self, tv_record: dict[str, object]) -> object:
        self._maybe_fail()
        self.created.append(dict(tv_record))
        row = dict(tv_record)
        row["id"] = self._next_id
        row["state"] = "waiting_start_time"
        row["conflict"] = False
        self._next_id += 1
        self.records.append(row)
        return row

    async def edit_programmed_tv_record(self, record_id: int, tv_record: dict[str, object]) -> object:
        return {"id": record_id, **tv_record}

    async def delete_programmed_tv_record(self, record_id: int) -> object:
        self.records = [row for row in self.records if row.get("id") != record_id]
        return {"success": True}

    async def delete_finished_tv_record(self, record_id: int) -> object:
        self.finished = [row for row in self.finished if row.get("id") != record_id]
        return {"success": True}

    def _maybe_fail(self) -> None:
        if self.error is not None:
            raise self.error


def test_channel_matching_ignores_accents_plus_and_hd() -> None:
    assert normalize_channel("L'Équipe HD") == "lequipe"
    assert normalize_channel("Canal+") == "canalplus"
    channels = {
        "uuid-eq": {"uuid": "uuid-eq", "name": "L'Equipe HD", "available": True},
        "uuid-canal": {"uuid": "uuid-canal", "name": "Canal+ HD", "available": True},
    }
    assert find_channel(channels, "L'Équipe")["uuid"] == "uuid-eq"
    assert find_channel(channels, "Canal +")["uuid"] == "uuid-canal"
    aliases = parse_aliases("BFM TV = BFMTV\n")
    assert aliases["bfmtv"] == "BFMTV"
    mapped = {"u": {"uuid": "u", "name": "BFMTV", "available": True}}
    assert find_channel(mapped, "BFM TV", aliases)["uuid"] == "u"


def test_ambiguous_prefix_is_not_a_match() -> None:
    channels = {
        "a": {"uuid": "a", "name": "RMC Story", "available": True},
        "b": {"uuid": "b", "name": "RMC Découverte", "available": True},
    }
    with pytest.raises(Exception):
        find_channel(channels, "RMC")


def test_duplicate_program_is_the_same_record() -> None:
    records = [{"id": 7, "channel_uuid": "uuid-tf1", "start": 1_000, "end": 2_000, "state": "waiting_start_time"}]
    assert find_record_for_program(records, "uuid-tf1", 1_100, 1_900)["id"] == 7
    assert find_record_for_program(records, "uuid-tf1", 5_000, 6_000) is None


def test_margins_and_quality_are_applied_once() -> None:
    payload = RecordRequest(
        channel_uuid="uuid-tf1",
        channel_name="TF1",
        title="Journal",
        start=10_000,
        end=13_000,
        margin_before=5,
        margin_after=10,
        quality="sd",
    ).payload("disque", "Enregistrements")
    assert payload["start"] == 10_000 - 5 * 60
    assert payload["end"] == 13_000 + 10 * 60
    assert payload["margin_before"] == 0
    assert payload["margin_after"] == 0
    assert payload["channel_quality"] == "sd"


def test_end_time_before_start_is_the_next_day() -> None:
    start = datetime(2026, 12, 11, 23, 30, tzinfo=dt_util.UTC)
    end = compute_end(start, time(0, 45))
    local = dt_util.as_local(end)
    assert local.day != dt_util.as_local(start).day or local.hour == 0
    assert (end.hour, end.minute) == (0, 45) or local.hour == 0
    assert end > start


def test_same_title_accepts_a_longer_episode_name() -> None:
    assert same_title("Les Gardiens du Phare", "Les Gardiens du Phare : épisode spécial")
    assert not same_title("Journal", "Météo")


async def _ready(hass, tv: FakeTv, **options: object) -> tuple[MockConfigEntry, PvrCoordinator, object]:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"host": "freebox.test", "port": 443},
        options={"pvr_enabled": True, "pvr_margin_before": 5, "pvr_margin_after": 10, "pvr_quality": "auto", **options},
    )
    entry.add_to_hass(hass)
    api = AsyncMock()
    api.tv = tv
    router = FreeboxRouter(
        hass, entry, api,
        {"mac": MAC, "model_info": {"name": "Test", "pretty_name": "Test"}, "firmware_version": "4.9.0"},
    )
    entry.runtime_data = router
    entry.mock_state(hass, ConfigEntryState.LOADED)
    coordinator = await async_setup_pvr(hass, entry, router)
    assert coordinator is not None
    await hass.async_block_till_done()
    return entry, coordinator, router


async def test_record_from_guide_slot(hass) -> None:
    tv = FakeTv()
    _entry, coordinator, _router = await _ready(hass, tv)
    start = dt_util.now() + timedelta(hours=3)
    stop = start + timedelta(minutes=50)
    hass.states.async_set("sensor.homexa_tnt_tf1", "Film", {
        "homexa_tnt": True,
        "channel_name": "TF1",
        "current": {"title": "Film du soir", "subtitle": "VF", "start": start.isoformat(), "stop": stop.isoformat()},
    })
    result = await async_perform_record(hass, coordinator, {"entity_id": "sensor.homexa_tnt_tf1", "slot": "now"})
    assert result["already_programmed"] is False
    assert result["record_id"] == 40
    assert tv.created[0]["name"] == "Film du soir"
    assert tv.created[0]["channel_uuid"] == "uuid-tf1"
    assert tv.created[0]["channel_quality"] == "auto"
    # Marges des options : 5 min avant, 10 min après.
    assert tv.created[0]["start"] == int(start.timestamp()) - 5 * 60
    assert tv.created[0]["end"] == int(stop.timestamp()) + 10 * 60


async def test_manual_record_overrides_margins_quality_and_rolls_past_midnight(hass) -> None:
    tv = FakeTv()
    _entry, coordinator, _router = await _ready(hass, tv)
    start = dt_util.as_local(dt_util.now()).replace(hour=23, minute=30, second=0, microsecond=0)
    if start <= dt_util.as_local(dt_util.now()):
        start = start + timedelta(days=1)
    result = await async_perform_record(hass, coordinator, {
        "channel_name": "L'Équipe",
        "title": "La grande soirée",
        "start": start.isoformat(),
        "end_time": time(0, 45),
        "margin_before": 1,
        "margin_after": 2,
        "quality": "hd",
        "repeat_weekly": True,
    })
    assert result["already_programmed"] is False
    assert result["channel_uuid"] == "uuid-eq"
    assert tv.created[0]["channel_quality"] == "hd"
    assert tv.created[0]["start"] == int(start.timestamp()) - 60
    end_stamp = int(tv.created[0]["end"])
    assert end_stamp > int(start.timestamp())
    assert dt_util.utc_from_timestamp(end_stamp - 2 * 60).astimezone(dt_util.get_default_time_zone()).hour == 0
    assert coordinator.repeats.rules
    assert coordinator.repeats.rules[0].title == "La grande soirée"


async def test_duplicate_program_returns_the_existing_recording(hass) -> None:
    tv = FakeTv()
    start = int((dt_util.utcnow() + timedelta(hours=4)).timestamp())
    tv.records.append({
        "id": 9,
        "channel_uuid": "uuid-tf1",
        "channel_name": "TF1",
        "name": "Journal",
        "start": start - 300,
        "end": start + 3600,
        "state": "waiting_start_time",
    })
    _entry, coordinator, _router = await _ready(hass, tv)
    result = await async_perform_record(hass, coordinator, {
        "channel_name": "TF1",
        "title": "Journal",
        "start": start,
        "end": start + 1800,
    })
    assert result == {
        "record_id": 9,
        "already_programmed": True,
        "channel_uuid": "uuid-tf1",
        "repeat_id": None,
    }
    assert tv.created == []


async def test_cancelled_weekly_occurrence_is_not_recreated(hass) -> None:
    manager = RepeatManager(hass, "entry-pvr")
    local = dt_util.as_local(dt_util.utcnow()) + timedelta(days=2)
    rule = RepeatRule(
        id="abcd1234",
        channel_uuid="uuid-tf1",
        channel_name="TF1",
        title="Journal",
        weekday=local.weekday(),
        time=local.strftime("%H:%M"),
        duration=30,
        margin_before=0,
        margin_after=0,
        quality="auto",
    )
    from custom_components.freebox_homexa.pvr_repeat import occurrences

    planned = occurrences(rule, dt_util.utcnow())
    assert planned
    rule.done.append(planned[0][0])
    manager.rules.append(rule)
    client = FakeTv()
    created = await manager.async_ensure(FreeboxPvrClient(client), [])
    assert created is False
    assert client.created == []


async def test_missing_permission_raises_a_repair_and_does_not_crash(hass) -> None:
    tv = FakeTv()
    tv.error = InsufficientPermissionsError("insufficient_rights")
    entry, coordinator, router = await _ready(hass, tv)
    assert router.pvr is coordinator
    issue = ir.async_get(hass).async_get_issue(DOMAIN, pvr_permission_issue_id(entry.entry_id))
    assert issue is not None
    assert issue.translation_key == "pvr_permission"
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_option_off_creates_no_entities_and_does_not_call_the_api(hass) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "freebox.test", "port": 443}, options={})
    entry.add_to_hass(hass)
    tv = FakeTv()
    api = AsyncMock()
    api.tv = tv
    router = FreeboxRouter(
        hass, entry, api,
        {"mac": MAC, "model_info": {"name": "Test", "pretty_name": "Test"}, "firmware_version": "4.9.0"},
    )
    assert await async_setup_pvr(hass, entry, router) is None
    assert router.pvr is None
    assert pvr_sensors(router) == []
    assert pvr_binary_sensors(router) == []
    assert tv.created == []
    assert CONF_PVR_ENABLED not in entry.options


async def test_enabled_option_adds_only_new_unique_ids(hass) -> None:
    tv = FakeTv()
    _entry, _coordinator, router = await _ready(hass, tv)
    sensors = pvr_sensors(router)
    binary = pvr_binary_sensors(router)
    unique_ids = [entity.unique_id for entity in sensors + binary]
    assert unique_ids == [f"{MAC}_pvr_scheduled", f"{MAC}_pvr_next", f"{MAC}_pvr_recording"]
    assert sensors[0].native_value == 0
    assert binary[0].is_on is False
    assert sensors[0].extra_state_attributes["homexa_pvr"] == "scheduled"


async def test_record_service_is_registered(hass) -> None:
    async_setup_services(hass)
    assert hass.services.has_service(DOMAIN, "record")
    assert hass.services.has_service(DOMAIN, "pause_record")
    assert hass.services.has_service(DOMAIN, "stop_repeat")
    tv = FakeTv()
    entry, _coordinator, _router = await _ready(hass, tv)
    start = dt_util.utcnow() + timedelta(hours=5)
    response = await hass.services.async_call(
        DOMAIN,
        "record",
        {
            "channel_name": "Canal+",
            "title": "Manuel",
            "start": start.isoformat(),
            "end": (start + timedelta(minutes=40)).isoformat(),
            "quality": "ld",
            "margin_before": 0,
            "margin_after": 0,
            "config_entry_id": entry.entry_id,
        },
        blocking=True,
        return_response=True,
    )
    assert response["already_programmed"] is False
    assert tv.created[0]["channel_quality"] == "ld"
    assert tv.created[0]["channel_uuid"] == "uuid-canal"


OFFICIAL_FINISHED = {
    "id": "22",
    "media": "Disque dur",
    "path": "Enregistrements",
    "filename": "Gulli - Dessin - 12-03-2025 18h00 30m (22).m2ts",
    "byte_size": "2421095040",
    "has_record_gen": False,
    "record_gen_id": 0,
    "broadcast_type": "tv",
    "channel_uuid": "uuid-gulli",
    "channel_name": "Gulli",
    "channel_type": "dvb",
    "channel_quality": "hd",
    "name": "Dessin animé",
    "subname": "",
    "start": "1741802400",
    "end": "1741804200",
    "state": "finished",
    "error": "none",
    "enabled": True,
    "altered": False,
    "secure": False,
}


def test_finished_list_accepts_null_and_official_fields() -> None:
    from custom_components.freebox_homexa.pvr_api import record_list

    assert record_list(None) == []
    rows = record_list([OFFICIAL_FINISHED])
    assert rows[0]["id"] == 22
    assert rows[0]["start"] == 1741802400
    assert rows[0]["byte_size"] == 2421095040
    assert rows[0]["secure"] is False
    mapped = record_list({"22": OFFICIAL_FINISHED})
    assert mapped[0]["name"] == "Dessin animé"


async def test_finished_recording_is_exposed_on_the_scheduled_sensor(hass) -> None:
    from custom_components.freebox_homexa.diagnostics import async_get_config_entry_diagnostics

    tv = FakeTv()
    tv.finished = [dict(OFFICIAL_FINISHED)]
    entry, coordinator, router = await _ready(hass, tv)
    sensor = pvr_sensors(router)[0]
    recordings = sensor.extra_state_attributes["recordings"]
    assert len(recordings) == 1
    assert recordings[0]["name"] == "Dessin animé"
    assert recordings[0]["channel_name"] == "Gulli"
    assert recordings[0]["state"] == "finished"
    assert recordings[0]["byte_size"] == 2421095040
    assert sensor.extra_state_attributes["total_size"] == 2421095040
    assert coordinator.data.finished[0]["channel_name"] == "Gulli"
    exported = await async_get_config_entry_diagnostics(hass, entry)
    assert exported["pvr"]["finished_count"] == 1
    assert exported["pvr"]["programmed_count"] == 0
    assert exported["pvr"]["permission_missing"] is False
    assert exported["pvr"]["default_disk_present"] is True
    dumped = str(exported["pvr"])
    assert "Dessin" not in dumped
    assert "Enregistrements" not in dumped
    assert "Gulli" not in dumped


async def test_finished_read_failure_warns_once(hass, caplog) -> None:
    import logging

    from freebox_api.exceptions import HttpRequestError

    caplog.set_level(logging.WARNING)

    tv = FakeTv()
    tv.finished_error = HttpRequestError(
        'Request failed (APIResponse: {"success": false, "error_code": "internal_error", "msg": "privé"})'
    )
    _entry, coordinator, router = await _ready(hass, tv)
    assert pvr_sensors(router)[0].extra_state_attributes["recordings"] == []
    assert coordinator.finished_error_type == "FreeboxPvrError"
    assert coordinator.finished_error_code == "internal_error"
    first = [record for record in caplog.records if "enregistrements terminés illisibles" in record.message]
    assert len(first) == 1
    assert first[0].levelname == "WARNING"
    assert "privé" not in first[0].message
    await coordinator.async_refresh()
    again = [record for record in caplog.records if "enregistrements terminés illisibles" in record.message]
    assert len(again) == 1
