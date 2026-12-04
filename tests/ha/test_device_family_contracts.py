"""Each active entity family attaches to one demonstrated device contract.

Families that call the same constructor are not retested one by one.
Optional serial and hardware fields stay absent when the payload has none.
The historical manufacturer Inconnu is kept.
"""
from copy import deepcopy

from homeassistant.components.sensor import SensorEntityDescription
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryType

from custom_components.freebox_homexa.alarm_control_panel import FreeboxAlarm
from custom_components.freebox_homexa.binary_sensor import FreeboxPirSensor, FreeboxWifiApSensor
from custom_components.freebox_homexa.button import BUTTON_DESCRIPTIONS, FreeboxButton, FreeboxPlayerRemoteButton
from custom_components.freebox_homexa.calendar import FreeboxTvGuideCalendar
from custom_components.freebox_homexa.camera import FreeboxCamera
from custom_components.freebox_homexa.const import DOMAIN
from custom_components.freebox_homexa.cover import FreeboxBasicShutter
from custom_components.freebox_homexa.device_groups import GROUP_HOME, GROUP_LAN_WIFI, group_identifier
from custom_components.freebox_homexa.device_tracker import FreeboxDevice
from custom_components.freebox_homexa.lan_group_sensors import FreeboxLanGroupClientsSensor
from custom_components.freebox_homexa.remote import FreeboxRemote
from custom_components.freebox_homexa.sensor import FreeboxDiskSensor, FreeboxSensor, FreeboxWifiSignalSensor
from custom_components.freebox_homexa.switch import FreeboxShutterInvertSwitchEntity
from custom_components.freebox_homexa.registry_compat import device_info_dict
from custom_components.freebox_homexa.tnt_sensor import TNT_DEVICE_INFO
from test_home_platforms import home_context


async def test_entity_families_share_seven_device_contracts(hass, home_context):
    router, node = home_context
    entry = hass.config_entries.async_get_entry(router.entry_id)
    devices = dr.async_get(hass)
    server = devices.async_get_or_create(config_entry_id=entry.entry_id, **device_info_dict(router.device_info))
    devices.async_update_device(server.id, name_by_user="Mon serveur")
    router.device_id = server.id
    assert server.entry_type is None
    assert (DOMAIN, router.mac) in server.identifiers
    router_info = device_info_dict(router.device_info)
    assert router_info["connections"] == {(dr.CONNECTION_NETWORK_MAC, router.mac)}
    assert "hw_version" not in router_info

    sensor = FreeboxSensor(router, SensorEntityDescription(key="rate_down", name="Débit descendant"))
    button = FreeboxButton(router, BUTTON_DESCRIPTIONS[0])
    gateway = FreeboxWifiApSensor(router, "gateway", {"kind": "gateway", "name": "Wi-Fi"})
    assert device_info_dict(sensor.device_info) == device_info_dict(button.device_info) == device_info_dict(gateway.device_info)
    assert devices.async_get(server.id).name_by_user == "Mon serveur"

    shutter = FreeboxBasicShutter(hass, router, node)
    camera_node = deepcopy(node)
    camera_node["category"] = "camera"
    camera = FreeboxCamera(hass, router, camera_node)
    pir = FreeboxPirSensor(hass, router, node)
    invert = FreeboxShutterInvertSwitchEntity(hass, router, node)
    shutter_info = device_info_dict(shutter.device_info)
    camera_info = device_info_dict(camera.device_info)
    assert shutter_info["identifiers"] == camera_info["identifiers"] == {(DOMAIN, 42)}
    assert device_info_dict(pir.device_info)["identifiers"] == device_info_dict(invert.device_info)["identifiers"]
    assert "input" not in camera_info
    assert camera._ffmpeg._input.startswith("rtsp://")
    assert shutter_info["sw_version"] is None
    versioned = deepcopy(node)
    versioned["props"] = {**node["props"], "FwVersion": "1.2"}
    assert device_info_dict(FreeboxBasicShutter(hass, router, versioned).device_info)["sw_version"] == "1.2"
    assert "serial_number" not in shutter_info
    home = devices.async_get(shutter_info["via_device_id"])
    assert home.identifiers == {group_identifier(router.mac, GROUP_HOME)}
    assert home.entry_type == DeviceEntryType.SERVICE

    alarm = FreeboxAlarm(hass, router, {
        "id": 8, "label": "Alarme", "category": "alarm", "status": "active",
        "type": {"endpoints": []}, "show_endpoints": [], "props": {},
    })
    assert device_info_dict(alarm.device_info)["identifiers"] == {group_identifier(router.mac, GROUP_HOME)}
    assert devices.async_get(home.id).entry_type == DeviceEntryType.SERVICE
    assert devices.async_get(home.id).name_by_user is None

    disk = FreeboxDiskSensor(
        router, {"id": 7, "model": "Synthetic"}, {"id": 2, "label": "Data"},
        SensorEntityDescription(key="free"),
    )
    disk_info = device_info_dict(disk.device_info)
    assert disk_info["identifiers"] == {(DOMAIN, "7")}
    assert "serial_number" not in disk_info
    assert "hw_version" not in disk_info
    stored = devices.async_get_or_create(config_entry_id=entry.entry_id, **disk_info)
    devices.async_update_device(stored.id, name_by_user="Mon disque")
    assert (DOMAIN, "7") in devices.async_get(stored.id).identifiers
    assert devices.async_get(stored.id).name_by_user == "Mon disque"
    assert stored.via_device_id == server.id

    player = {"id": 3, "device_name": "Salon", "mac": "aa:bb:cc:dd:ee:01", "device_model": "Pop"}
    remote = FreeboxRemote(router, player, entry)
    key = FreeboxPlayerRemoteButton(router, player, entry, "home", "Home", "mdi:home", True)
    remote_info = device_info_dict(remote.device_info)
    assert remote_info["identifiers"] == device_info_dict(key.device_info)["identifiers"] == {(DOMAIN, "player_3")}
    assert "via_device_id" not in remote_info
    assert "sw_version" not in remote_info
    player_device = devices.async_get_or_create(config_entry_id=entry.entry_id, **remote_info)
    assert player_device.via_device_id is None

    router.repeaters["2066CF4B4969"] = {"name": "Cave", "macs": ["20:66:CF:4B:49:69"], "model": "RP01"}
    router.repeater_aliases["2066CF4B4969"] = "2066CF4B4969"
    repeater = FreeboxWifiApSensor(router, "cave", {
        "kind": "repeater", "mac": "20:66:CF:4B:49:69", "name": "Cave", "model": "RP01",
    })
    repeater_info = device_info_dict(repeater.device_info)
    assert (DOMAIN, "repeater_2066CF4B4969") in repeater_info["identifiers"]
    parent = devices.async_get(repeater_info["via_device_id"])
    assert parent.identifiers == {group_identifier(router.mac, GROUP_LAN_WIFI)}
    assert parent.entry_type == DeviceEntryType.SERVICE

    phone = {"l2ident": {"id": "aa:bb:cc:dd:ee:10"}, "primary_name": "Telephone"}
    signal = FreeboxWifiSignalSensor(router, phone, True)
    signal_info = device_info_dict(signal.device_info)
    assert signal_info["manufacturer"] == "Inconnu"
    assert "model" not in signal_info
    tracker = FreeboxDevice(router, phone, True)
    # HA 2026.10 fige la propriété à None. 2026.11 expose la connexion MAC,
    # le même appareil que ensure_lan_client_device, sans identifiant Homexa.
    tracker_info = tracker.device_info if tracker.device_info is not None else tracker._attr_device_info
    tracker_fields = device_info_dict(tracker_info)
    assert tracker_fields["connections"] == {(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:10")}
    assert "identifiers" not in tracker_fields

    calendar = FreeboxTvGuideCalendar(router)
    calendar_info = device_info_dict(calendar.device_info)
    tnt_info = device_info_dict(TNT_DEVICE_INFO)
    assert calendar_info["identifiers"] == tnt_info["identifiers"]
    assert calendar_info["entry_type"] == DeviceEntryType.SERVICE
    guide = devices.async_get_or_create(config_entry_id=entry.entry_id, **tnt_info)
    assert guide.entry_type == DeviceEntryType.SERVICE

    group = FreeboxLanGroupClientsSensor(router, GROUP_LAN_WIFI, set())
    group_info = device_info_dict(group.device_info)
    assert group_info["entry_type"] == DeviceEntryType.SERVICE
    assert group_info["identifiers"] == {group_identifier(router.mac, GROUP_LAN_WIFI)}
    assert devices.async_get(server.id).name_by_user == "Mon serveur"
    assert devices.async_get(stored.id).name_by_user == "Mon disque"
