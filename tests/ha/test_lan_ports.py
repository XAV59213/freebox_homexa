"""Ports LAN : données synthétiques, aucun appareil réel."""
import logging
from datetime import timedelta
from unittest.mock import AsyncMock, Mock

from freebox_api.api.switch import Switch
from freebox_api.exceptions import HttpRequestError, InsufficientPermissionsError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity_platform import EntityPlatform

from custom_components.freebox_homexa.const import DOMAIN
from custom_components.freebox_homexa.lan_ports import (
    LAN_PORT_STATS_FAILED,
    LanPortStatsFailure,
    lan_port_link_speed,
    lan_port_rate_kbps,
)
from custom_components.freebox_homexa.registry_compat import get_device_by_identifier
from custom_components.freebox_homexa.repairs import permission_issue_id
from custom_components.freebox_homexa.sensor import LAN_PORT_SENSORS, FreeboxLanPortRateSensor
from test_dynamic_discovery import forwarded_empty, owned
from test_home_platforms import home_context


SECRET = "SYNTHETIC_SECRET https://box.invalid/token 0612345678"


def _ports():
    return [
        {
            "id": 1, "name": "Ethernet 1", "link": "up", "duplex": "full", "speed": "1000",
            "mac_list": [{"mac": "00:11:22:33:44:55", "hostname": "secret-host"}],
        },
        {"id": 2, "link": "down", "duplex": "half", "speed": "10"},
        {"id": 3, "name": "Ethernet <1>", "link": "up", "speed": "100"},
        {"id": 4, "name": "Freeplug", "link": "up", "speed": 100},
        {"id": "bad"},
        "nope",
        {"id": True, "link": "up", "speed": "1000"},
    ]


def _prime(router):
    router._api.system.get_config.return_value = {
        "sensors": [],
        "fans": [],
        "uptime_val": 10,
        "serial": "SYNTHETIC",
    }
    router._api.connection.get_status.return_value = {"rate_down": 1000, "rate_up": 0, "media": "ftth"}
    router._api.call.get_calls_log.return_value = []
    router._api.storage.get_disks.return_value = []
    router._api.storage.get_raids.return_value = []


def _install(router, box):
    calls: list[str] = []

    async def get(path: str):
        calls.append(path)
        if path == "switch/status/":
            error = box.get("error")
            if error is not None:
                raise error
            return box["status"]
        if path.startswith("switch/port/") and path.endswith("/stats"):
            port_id = int(path.removeprefix("switch/port/").removesuffix("/stats"))
            item = box["stats"].get(port_id, {"rx_bytes_rate": 0, "tx_bytes_rate": 0})
            if isinstance(item, Exception):
                raise item
            return item
        raise AssertionError(path)

    transport = Mock(
        get=AsyncMock(side_effect=get), post=AsyncMock(), put=AsyncMock(), delete=AsyncMock(),
    )
    router._api.switch = Switch(transport)
    return calls, transport


def _uid(router, port_id: int, suffix: str) -> str:
    return f"{router.mac}_lan_port_{port_id}_{suffix}"


async def test_lan_ports_create_speed_link_and_disabled_rates(hass, forwarded_empty, caplog):
    router, entry, _, _, _ = forwarded_empty
    _prime(router)
    box = {
        "status": _ports(),
        "stats": {1: {"rx_bytes_rate": 1500, "tx_bytes_rate": 0}, 4: {"rx_bytes_rate": 250000, "tx_bytes_rate": 500}},
        "error": None,
    }
    calls, transport = _install(router, box)
    options = dict(entry.options)
    before = {entity_id: row.unique_id for entity_id, row in owned(hass, entry).items()}
    download = f"{router.mac} Vitesse de téléchargement Freebox"

    with caplog.at_level(logging.DEBUG):
        await router.update_sensors()
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    assert router.sensors_available and router.lan_ports_available
    assert set(router.lan_ports) == {1, 2, 3, 4}
    assert not any(path.endswith("/stats") for path in calls)
    created = {row.unique_id for row in owned(hass, entry).values()} - set(before.values())
    expected = set()
    for port_id in (1, 2, 3, 4):
        expected.add(_uid(router, port_id, "speed"))
        expected.add(_uid(router, port_id, "link"))
        expected.add(_uid(router, port_id, "rx_bytes_rate"))
        expected.add(_uid(router, port_id, "tx_bytes_rate"))
    assert created == expected
    assert all(row.unique_id == before[entity_id] for entity_id, row in owned(hass, entry).items() if entity_id in before)

    speed_id = registry.async_get_entity_id("sensor", DOMAIN, _uid(router, 1, "speed"))
    down_id = registry.async_get_entity_id("sensor", DOMAIN, _uid(router, 2, "speed"))
    unnamed_speed = registry.async_get_entity_id("sensor", DOMAIN, _uid(router, 3, "speed"))
    link_id = registry.async_get_entity_id("binary_sensor", DOMAIN, _uid(router, 1, "link"))
    down_link = registry.async_get_entity_id("binary_sensor", DOMAIN, _uid(router, 2, "link"))
    unnamed_link = registry.async_get_entity_id("binary_sensor", DOMAIN, _uid(router, 3, "link"))
    rate_id = registry.async_get_entity_id("sensor", DOMAIN, _uid(router, 1, "rx_bytes_rate"))
    tx_id = registry.async_get_entity_id("sensor", DOMAIN, _uid(router, 4, "tx_bytes_rate"))
    assert hass.states.get(speed_id).state == "1000"
    assert hass.states.get(speed_id).attributes["unit_of_measurement"] == "Mbit/s"
    assert hass.states.get(down_id).state == "unknown"
    assert hass.states.get(unnamed_speed).state == "100"
    assert hass.states.get(link_id).state == "on"
    assert hass.states.get(down_link).state == "off"
    assert hass.states.get(unnamed_link).state == "on"
    rate = registry.async_get(rate_id)
    assert rate.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert rate.entity_category is None
    assert hass.states.get(rate_id) is None
    assert registry.async_get(tx_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert registry.async_get(speed_id).disabled_by is None
    assert registry.async_get(link_id).entity_category == "diagnostic"
    assert registry.async_get(link_id).original_device_class == "connectivity"
    server = get_device_by_identifier(dr.async_get(hass), (DOMAIN, router.mac), entry.entry_id)
    assert server is not None
    assert registry.async_get(speed_id).device_id == server.id
    assert registry.async_get(link_id).device_id == server.id
    assert registry.async_get(rate_id).device_id == server.id
    assert registry.async_get(unnamed_link).translation_key == "port_link_unnamed"
    assert registry.async_get(link_id).translation_key == "port_link"

    box["status"][1]["link"] = "up"
    box["status"][1]["speed"] = "100"
    await router.update_sensors()
    await hass.async_block_till_done()
    assert hass.states.get(down_link).state == "on"
    assert hass.states.get(down_id).state == "100"
    assert registry.async_get(down_id).entity_id == down_id
    assert registry.async_get(down_id).unique_id == _uid(router, 2, "speed")

    box["error"] = InsufficientPermissionsError(SECRET)
    with caplog.at_level(logging.DEBUG):
        await router.update_sensors()
        await hass.async_block_till_done()
    assert router.sensors_available
    assert not router.lan_ports_available
    assert hass.states.get(link_id).state == "unavailable"
    assert hass.states.get(speed_id).state == "unavailable"
    assert registry.async_get(speed_id).unique_id == _uid(router, 1, "speed")
    issue = ir.async_get(hass).async_get_issue(DOMAIN, permission_issue_id(entry.entry_id, "switch"))
    assert issue is not None and issue.translation_placeholders == {"source": "switch"}
    assert SECRET not in caplog.text
    assert "secret-host" not in caplog.text
    assert "00:11:22:33:44:55" not in caplog.text
    assert "https://" not in caplog.text
    assert entry.options == options
    kept = registry.async_get_entity_id("sensor", DOMAIN, download)
    if kept is not None:
        assert registry.async_get(kept).unique_id == download
    transport.post.assert_not_called()
    transport.put.assert_not_called()
    transport.delete.assert_not_called()


async def test_enabled_rates_read_only_watched_ports_and_isolate_failures(hass, home_context):
    router, _ = home_context
    _prime(router)
    box = {
        "status": [
            {"id": 1, "name": "Ethernet 1", "link": "up", "speed": "1000"},
            {"id": 4, "name": "Freeplug", "link": "up", "speed": "100"},
        ],
        "stats": {
            1: TimeoutError("synthetic"),
            4: {"rx_bytes_rate": 250000, "tx_bytes_rate": 0},
        },
        "error": None,
    }
    calls, transport = _install(router, box)
    await router.update_sensors()
    rx = FreeboxLanPortRateSensor(router, 4, LAN_PORT_SENSORS[0])
    tx = FreeboxLanPortRateSensor(router, 4, LAN_PORT_SENSORS[1])
    failed = FreeboxLanPortRateSensor(router, 1, LAN_PORT_SENSORS[0])
    assert rx.entity_registry_enabled_default is False
    assert rx.unique_id == _uid(router, 4, "rx_bytes_rate")
    assert tx.unique_id == _uid(router, 4, "tx_bytes_rate")
    registry = er.async_get(hass)
    for entity in (rx, tx, failed):
        registry.async_get_or_create(
            "sensor", DOMAIN, entity.unique_id, disabled_by=None,
            config_entry=hass.config_entries.async_get_entry(router.entry_id),
        )
    entry = hass.config_entries.async_get_entry(router.entry_id)
    platform = EntityPlatform(
        hass=hass, logger=logging.getLogger(__name__), domain="sensor",
        platform_name="freebox_homexa", platform=None,
        scan_interval=timedelta(seconds=30), entity_namespace=None,
    )
    platform.config_entry = entry
    try:
        await platform.async_add_entities([rx, tx, failed])
        await hass.async_block_till_done()
        calls.clear()
        await router.update_sensors()
        await hass.async_block_till_done()
        assert rx.native_value == 250.0
        assert rx.native_unit_of_measurement == "kB/s"
        assert tx.native_value == 0.0
        assert failed.available is False
        assert router.lan_ports_available
        stats_calls = [path for path in calls if path.endswith("/stats")]
        assert set(stats_calls) == {"switch/port/1/stats", "switch/port/4/stats"}
        assert len(stats_calls) == 2
    finally:
        await platform.async_reset()
    calls.clear()
    await router.update_sensors()
    assert not any(path.endswith("/stats") for path in calls)
    transport.post.assert_not_called()
    transport.put.assert_not_called()


def test_invalid_measurements_stay_unknown():
    assert lan_port_link_speed({"link": "up", "speed": True}) is None
    assert lan_port_link_speed({"link": "up", "speed": "auto"}) is None
    assert lan_port_link_speed({"link": "up", "speed": 0}) is None
    assert lan_port_link_speed({"link": "up", "speed": 100_001}) is None
    assert lan_port_link_speed({"link": "up"}) is None
    assert lan_port_rate_kbps({"rx_bytes_rate": True}, "rx_bytes_rate") is None
    assert lan_port_rate_kbps({"rx_bytes_rate": "1500"}, "rx_bytes_rate") is None
    assert lan_port_rate_kbps({"rx_bytes_rate": float("inf")}, "rx_bytes_rate") is None
    assert lan_port_rate_kbps({"rx_bytes_rate": -5}, "rx_bytes_rate") is None
    assert lan_port_rate_kbps(LAN_PORT_STATS_FAILED, "rx_bytes_rate") is None


async def test_non_dict_port_stats_mark_only_that_port(hass, home_context):
    router, _ = home_context
    _prime(router)
    box = {
        "status": [{"id": 1, "name": "Ethernet 1", "link": "up", "speed": "1000"}],
        "stats": {1: ["not-a-dict"]},
        "error": None,
    }
    _install(router, box)
    router.watch_lan_port_stats(1)
    await router.update_sensors()
    assert router.lan_ports_available
    assert router.sensors_available
    assert isinstance(router.lan_ports[1]["stats"], LanPortStatsFailure)


async def test_missing_switch_data_creates_nothing_and_keeps_other_sensors(hass, forwarded_empty, caplog):
    router, entry, _, _, _ = forwarded_empty
    _prime(router)
    cases = (
        None,
        [],
        HttpRequestError('Request failed (APIResponse: {"error_code": "invalid_api_method", "msg": "' + SECRET + '"})'),
        "not-a-list",
    )
    for status in cases:
        box = {"status": status, "stats": {}, "error": status if isinstance(status, Exception) else None}
        if not isinstance(status, Exception):
            box["status"] = status
            box["error"] = None
        calls, transport = _install(router, box)
        before = set(owned(hass, entry))
        with caplog.at_level(logging.DEBUG):
            await router.update_sensors()
            await hass.async_block_till_done()
        assert router.sensors_available
        added = [row for entity_id, row in owned(hass, entry).items() if entity_id not in before]
        assert added == []
        assert SECRET not in caplog.text
        assert "https://" not in caplog.text
        transport.post.assert_not_called()
        if isinstance(status, Exception) or status == "not-a-list":
            assert not router.lan_ports_available
            assert ir.async_get(hass).async_get_issue(DOMAIN, permission_issue_id(entry.entry_id, "switch")) is None
        else:
            assert router.lan_ports_available and router.lan_ports == {}
            assert calls == ["switch/status/"]
