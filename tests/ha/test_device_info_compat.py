"""DeviceInfo is built in one shot, with the same fields as before.

Home Assistant 2026.11 made DeviceInfo a dataclass. Reading or writing it as a
mapping, or comparing it to a dict, warns and will break in 2027.12. These
tests use as_dict() when that method exists, and they fail if that warning is
logged while the device info is produced.
"""
import logging
import warnings

from homeassistant.components.sensor import SensorEntityDescription
from homeassistant.helpers import device_registry as dr

from custom_components.freebox_homexa.base_class import FreeboxBaseClass
from custom_components.freebox_homexa.const import DOMAIN
from custom_components.freebox_homexa.device_groups import GROUP_HOME, group_identifier
from custom_components.freebox_homexa.cover import FreeboxBasicShutter
from custom_components.freebox_homexa.entity import FreeboxHomeEntity
from custom_components.freebox_homexa.media_player import player_device_info
from custom_components.freebox_homexa.registry_compat import build_device_info, device_info_dict
from custom_components.freebox_homexa.sensor import FreeboxDiskSensor, FreeboxWifiSignalSensor
from test_home_platforms import home_context

_DEPRECATION_MARKERS = (
    "set the attribute instead",
    "read the attribute instead",
    "compare `as_dict()` instead",
    "compares a `DeviceInfo`",
    "sets `DeviceInfo[",
    "reads `DeviceInfo[",
    "checks if ",
)


def _assert_no_deviceinfo_deprecation(caplog, caught: list[warnings.WarningMessage]) -> None:
    logged = "\n".join(record.getMessage() for record in caplog.records)
    for marker in _DEPRECATION_MARKERS:
        assert marker not in logged
        assert all(marker not in str(item.message) for item in caught)


async def test_device_info_keeps_fields_without_mapping_warnings(hass, home_context, caplog):
    router, node = home_context
    entry = hass.config_entries.async_get_entry(router.entry_id)
    devices = dr.async_get(hass)
    server = devices.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, router.mac)},
        connections={(dr.CONNECTION_NETWORK_MAC, router.mac)},
        name=router.name,
    )
    router.device_id = server.id
    caplog.set_level(logging.DEBUG)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        bare = device_info_dict(router.device_info)
        router._attrs["serial"] = "  FBX-SYNTH  "
        with_serial = device_info_dict(router.device_info)
        router._attrs["serial"] = 7
        ignored_serial = device_info_dict(router.device_info)

        router.repeaters["2066CF4B4969"] = {
            "name": "Cave",
            "macs": ["20:66:CF:4B:49:69"],
            "model": "RP01",
            "serial": "SN-SYNTH",
        }
        router.repeater_aliases["2066CF4B4969"] = "2066CF4B4969"
        repeater = device_info_dict(router.repeater_device_info("20:66:CF:4B:49:69", "Cave"))

        disk = FreeboxDiskSensor(
            router,
            {"id": 7, "model": "Synthetic", "firmware": 3},
            {"id": 2, "label": "Data"},
            SensorEntityDescription(key="free"),
        )
        disk_info = device_info_dict(disk.device_info)

        phone = {"l2ident": {"id": "AA:BB:CC:DD:EE:10"}, "primary_name": "Telephone", "model": " Pixel "}
        signal = device_info_dict(FreeboxWifiSignalSensor(router, phone, True).device_info)
        plain = dict(phone)
        plain["model"] = "   "
        signal_without_model = device_info_dict(FreeboxWifiSignalSensor(router, plain, True).device_info)

        shutter = device_info_dict(FreeboxBasicShutter(hass, router, node).device_info)
        player = device_info_dict(player_device_info(
            router, {"id": 3, "device_name": "Salon", "mac": "AA:BB:CC:DD:EE:01", "device_model": "Pop"},
        ))
        player_without_mac = device_info_dict(player_device_info(
            router, {"id": 4, "device_name": "Chambre"},
        ))
        legacy = device_info_dict(FreeboxBaseClass(hass, router, {
            "id": 42, "label": "Legacy", "category": "pir", "props": {"FwVersion": "1.0"},
        }).device_info)
        alarm = device_info_dict(FreeboxHomeEntity(hass, router, {
            "id": 8, "label": "Alarme", "category": "alarm", "status": "active",
            "type": {"endpoints": []}, "show_endpoints": [], "props": {},
        }).device_info)
        explicit_none = device_info_dict(build_device_info(
            identifiers={(DOMAIN, "explicit")},
            sw_version=None,
        ))

    _assert_no_deviceinfo_deprecation(caplog, caught)

    assert bare["identifiers"] == {(DOMAIN, router.mac)}
    assert bare["connections"] == {(dr.CONNECTION_NETWORK_MAC, router.mac)}
    assert bare["manufacturer"] == "Freebox SAS"
    assert bare["name"] == router.name
    assert bare["model"] == router.model
    assert bare["configuration_url"] == f"https://{router._host}:{router._port}/"
    assert "serial_number" not in bare
    assert "hw_version" not in bare
    assert with_serial["serial_number"] == "FBX-SYNTH"
    assert with_serial["identifiers"] == bare["identifiers"]
    assert "serial_number" not in ignored_serial

    assert repeater["identifiers"] == {(DOMAIN, "repeater_2066CF4B4969")}
    assert repeater["connections"] == {(dr.CONNECTION_NETWORK_MAC, "20:66:cf:4b:49:69")}
    assert repeater["serial_number"] == "SN-SYNTH"
    assert repeater["model"] == "RP01"
    assert repeater["name"] == "Cave"
    assert repeater["via_device_id"]

    assert disk_info["identifiers"] == {(DOMAIN, "7")}
    assert disk_info["model"] == "Synthetic"
    assert disk_info["name"] == "Disque 7"
    assert disk_info["sw_version"] == "3"
    assert "serial_number" not in disk_info
    assert disk_info["via_device_id"] == server.id

    assert signal["model"] == "Pixel"
    assert signal["manufacturer"] == "Inconnu"
    assert signal["connections"] == {(dr.CONNECTION_NETWORK_MAC, "AA:BB:CC:DD:EE:10")}
    assert signal["via_device_id"]
    assert "identifiers" not in signal
    assert "model" not in signal_without_model

    assert shutter["identifiers"] == {(DOMAIN, 42)}
    assert shutter["sw_version"] is None
    assert "serial_number" not in shutter
    assert shutter["via_device_id"]

    assert player["identifiers"] == {(DOMAIN, "player_3")}
    assert player["connections"] == {("mac", "AA:BB:CC:DD:EE:01")}
    assert player["model"] == "Freebox Player Pop"
    assert "via_device_id" not in player
    assert "sw_version" not in player
    assert "connections" not in player_without_mac

    assert legacy["identifiers"] == {(DOMAIN, "42")}
    assert legacy["sw_version"] == "1.0"
    assert legacy["manufacturer"] == "Free SAS"
    assert alarm["identifiers"] == {group_identifier(router.mac, GROUP_HOME)}
    assert explicit_none["sw_version"] is None
    assert "serial_number" not in explicit_none
