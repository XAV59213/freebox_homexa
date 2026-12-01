from __future__ import annotations
from collections.abc import Mapping

from collections.abc import Iterable
from functools import partial
from dataclasses import replace

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    REVOLUTIONS_PER_MINUTE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfDataRate,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .discovery import DiscoveryCandidate, async_setup_discovery
from .const import (
    CONF_CREATE_LAN_DEVICES,
    CONF_CREATE_WIFI_SENSORS,
    DEFAULT_CREATE_LAN_DEVICES,
    DEFAULT_CREATE_WIFI_SENSORS,
    DOMAIN,
    option_enabled,
)
from .entity import FreeboxHomeEntity
from .device_groups import GROUP_SERVER, lan_client_name
from .router import FreeboxConfigEntry, FreeboxRouter, is_freebox_repeater
from .tnt_const import selected_channels
from .tnt_setup import TNT_COORDINATORS_KEY
from .tnt_sensor import HomexaTntSensor
from .lan_group_sensors import async_setup_lan_group_sensors
from .lan_ports import (
    LanPortStatsFailure,
    lan_port_link_speed,
    lan_port_rate_kbps,
    lan_port_translation,
)
from .voicemail import async_setup_voicemail_sensor
from .wifi_ap_sensors import async_setup_wifi_ap_sensors
from .registry_compat import as_version
from .availability import FreeboxReachableMixin, FreeboxLanReachableMixin

_LOGGER = logging.getLogger(__name__)

CONNECTION_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="rate_down",
        name="Vitesse de téléchargement Freebox",
        device_class=SensorDeviceClass.DATA_RATE,
        native_unit_of_measurement=UnitOfDataRate.KILOBYTES_PER_SECOND,
        icon="mdi:download-network",
    ),
    SensorEntityDescription(
        key="rate_up",
        name="Vitesse de téléversement Freebox",
        device_class=SensorDeviceClass.DATA_RATE,
        native_unit_of_measurement=UnitOfDataRate.KILOBYTES_PER_SECOND,
        icon="mdi:upload-network",
    ),
    SensorEntityDescription(
        key="ipv4",
        entity_category=EntityCategory.DIAGNOSTIC,
        name="IP Externe Freebox",
        icon="mdi:ip-network",
    ),
    SensorEntityDescription(
        key="uptime",
        entity_category=EntityCategory.DIAGNOSTIC,
        name="Temps de fonctionnement Freebox",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement="s",
        icon="mdi:clock-outline",
    ),
)

CALL_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(key="missed", entity_category=EntityCategory.DIAGNOSTIC, name="Appels manqués Freebox", icon="mdi:phone-missed"),
)

# Journal complet (entrants, sortants, manqués) pour la carte « Homexa Appels ».
CALL_LOG_SENSOR = SensorEntityDescription(
    key="calls_log", name="Derniers appels Freebox", icon="mdi:phone-log"
)
DISK_PARTITION_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="partition_free_space",
        entity_category=EntityCategory.DIAGNOSTIC,
        name="espace libre",
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:harddisk",
    ),
)

LAN_PORT_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="rx_bytes_rate",
        translation_key="port_rx_rate",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.KILOBYTES_PER_SECOND,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="tx_bytes_rate",
        translation_key="port_tx_rate",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.KILOBYTES_PER_SECOND,
        entity_registry_enabled_default=False,
    ),
)

LAN_PORT_SPEED_SENSOR = SensorEntityDescription(
    key="speed",
    translation_key="port_link_speed",
    device_class=SensorDeviceClass.DATA_RATE,
    native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
    entity_category=EntityCategory.DIAGNOSTIC,
)


def _is_lan_client(device: dict[str, Any], router_mac: str) -> bool:
    if device.get("attrs") is not None:
        return False
    return not is_freebox_repeater(device, router_mac)


def _is_wifi_client(device: dict[str, Any]) -> bool:
    wifi = device.get("wifi") or {}
    return "wifi_signal_dbm" in wifi or wifi.get("connectivity") == "wifi"


@callback
def _async_remove_unselected_tnt_entities(
    hass: HomeAssistant, entry: ConfigEntry, unique_prefix: str, channels: list[str]
) -> None:
    """Retire du registre les capteurs TNT des chaînes décochées dans les options."""
    registry = er.async_get(hass)
    prefix = f"{unique_prefix}_tnt_"
    wanted = {f"{prefix}{channel_id}" for channel_id in channels}
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            reg_entry.domain == "sensor"
            and reg_entry.unique_id.startswith(prefix)
            and reg_entry.unique_id not in wanted
        ):
            _LOGGER.debug("Capteur TNT retiré (chaîne décochée) : %s", reg_entry.entity_id)
            registry.async_remove(reg_entry.entity_id)


# Entités mises à jour par le relevé central du routeur (dispatcher) : pas de limite.
PARALLEL_UPDATES = 0


def temperature_sensor_description(sensor_name: str) -> SensorEntityDescription:
    """Keep historical identity/name while classifying hardware telemetry."""
    return SensorEntityDescription(
        key=sensor_name, name=f"Freebox {sensor_name}",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        entity_category=EntityCategory.DIAGNOSTIC,
    )


def fan_sensor_description(fan_id: str) -> SensorEntityDescription:
    """RPM d'un ventilateur. L'identité est ``fan_<id>``, pas le libellé Freebox."""
    key = f"fan_{fan_id}"
    return SensorEntityDescription(
        key=key,
        name=key,
        native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        translation_key="fan_rpm",
        translation_placeholders={"fan_id": fan_id},
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: FreeboxConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    router: FreeboxRouter = entry.runtime_data
    entities: list[SensorEntity] = []
    create_wifi = option_enabled(
        entry, CONF_CREATE_WIFI_SENSORS, DEFAULT_CREATE_WIFI_SENSORS
    )
    create_devices = option_enabled(
        entry, CONF_CREATE_LAN_DEVICES, DEFAULT_CREATE_LAN_DEVICES
    )

    def candidates() -> Iterable[DiscoveryCandidate]:
        for sensor_name in router.sensors_temperature:
            yield f"temperature:{sensor_name}", partial(FreeboxSensor, router, temperature_sensor_description(sensor_name))
        for fan_key in router.sensors_fans:
            yield f"fan:{fan_key}", partial(
                FreeboxSensor, router, fan_sensor_description(fan_key.removeprefix("fan_")))
        for disk in router.disks.values():
            for partition in disk["partitions"].values():
                for description in DISK_PARTITION_SENSORS:
                    yield f"disk:{disk['id']}:{partition['id']}:{description.key}", partial(
                        FreeboxDiskSensor, router, disk, partition, description)
        for port_id in router.lan_ports:
            for description in LAN_PORT_SENSORS:
                yield (
                    f"lan_port:{port_id}:{description.key}",
                    partial(FreeboxLanPortRateSensor, router, port_id, description),
                )
            yield (
                f"lan_port:{port_id}:speed",
                partial(FreeboxLanPortSpeedSensor, router, port_id, LAN_PORT_SPEED_SENSOR),
            )
        for node in router.home_devices.values():
            if any(endpoint["name"] == "battery" and endpoint["ep_type"] == "signal"
                   and endpoint.get("value") is not None for endpoint in node["show_endpoints"]):
                endpoint = next(endpoint for endpoint in node["show_endpoints"]
                    if endpoint["name"] == "battery" and endpoint["ep_type"] == "signal"
                    and endpoint.get("value") is not None)
                yield f"battery:{node['id']}", partial(FreeboxBatterySensor, hass, router, node, endpoint)

    entities.extend(FreeboxSensor(router, description) for description in CONNECTION_SENSORS)
    entities.extend(FreeboxCallSensor(router, description) for description in CALL_SENSORS)
    entities.append(FreeboxCallLogSensor(router, CALL_LOG_SENSOR))
    async_setup_discovery(hass, entry, router,
        [router.signal_sensor_update, router.signal_home_device_new, router.signal_home_device_update],
        candidates, async_add_entities)

    coordinator = hass.data[DOMAIN].get(TNT_COORDINATORS_KEY, {}).get(entry.entry_id)
    if coordinator is not None:
        channels = selected_channels(entry.options)
        entities.extend(
            HomexaTntSensor(coordinator, channel_id, router.mac, router) for channel_id in channels
        )
        _async_remove_unselected_tnt_entities(hass, entry, router.mac, channels)

    if entities:
        async_add_entities(entities, True)
    async_setup_voicemail_sensor(router, async_add_entities)

    tracked_wifi: set[str] = set()

    @callback
    def add_wifi_signal_sensors() -> None:
        if router.closing or not create_wifi:
            return
        new_sensors: list[FreeboxWifiSignalSensor] = []
        for mac, device in router.devices.items():
            if mac in tracked_wifi:
                continue
            if device.get("attrs") is not None:
                continue
            if not _is_wifi_client(device):
                continue
            new_sensors.append(FreeboxWifiSignalSensor(router, device, create_devices))
            tracked_wifi.add(mac)
        if new_sensors:
            async_add_entities(new_sensors, True)
            _LOGGER.info("%s capteur(s) RSSI Wi-Fi ajouté(s)", len(new_sensors))

    entry.async_on_unload(
        async_dispatcher_connect(hass, router.signal_device_new, add_wifi_signal_sensors)
    )
    entry.async_on_unload(
        async_dispatcher_connect(hass, router.signal_device_update, add_wifi_signal_sensors)
    )
    add_wifi_signal_sensors()
    async_setup_wifi_ap_sensors(router, entry, async_add_entities)
    async_setup_lan_group_sensors(router, entry, async_add_entities)


class FreeboxSensor(FreeboxReachableMixin, SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    @property
    def name(self) -> str | None:
        """Preserve constructor-only display fallback, never mask loaded HA labels."""
        if getattr(self, "platform_data", None) is None:
            raw = getattr(self, "_attr_name", None)
            if isinstance(raw, str):
                return raw
            name = self.entity_description.name
            if isinstance(name, str):
                label = name.removesuffix(" Freebox").removeprefix("Freebox ")
                partition = getattr(self, "_attr_translation_placeholders", {}).get("partition")
                return f"{partition} {label}" if partition else label
            return None
        translated = super().name
        return translated if isinstance(translated, str) else None

    @property
    def available(self) -> bool:
        return super().available and getattr(self._router, "sensors_available", True) is not False

    def __init__(self, router: FreeboxRouter, description: SensorEntityDescription) -> None:
        self.entity_description = replace(description, icon=None, translation_key=description.key if description.icon else description.translation_key)
        self._router = router
        self._attr_unique_id = f"{router.mac} {description.name}"
        # Keep the historical description (and unique ID), change display only.
        if (
            description.key not in {"rate_down", "rate_up", "ipv4", "uptime", "missed", "calls_log", "partition_free_space"}
            and not str(description.key).startswith("fan_")
            and isinstance(description.name, str)
        ):
            self._attr_name = description.name.removesuffix(" Freebox").removeprefix("Freebox ")
        self._attr_device_info = router.device_info

    @callback
    def async_update_state(self) -> None:
        if self.entity_description.translation_key == "fan_rpm":
            # Mesure isolée : une température homonyme ne remplace pas le RPM.
            state = getattr(self._router, "sensors_fans", {}).get(self.entity_description.key)
        elif self.entity_description.key in ["ipv4"]:
            state = self._router._attrs.get("IPv4")
        elif self.entity_description.key == "uptime":
            state = self._router.sensors_connection.get("uptime")
        else:
            state = self._router.sensors.get(self.entity_description.key)
        if state is None:
            self._attr_native_value = None
        elif self.native_unit_of_measurement == UnitOfDataRate.KILOBYTES_PER_SECOND:
            # Freebox OS connection.rate_* are bytes/s (not bandwidth_* bits/s).
            # https://dev.freebox.fr/sdk/os/connection/
            self._attr_native_value = round(state / 1000, 2)
        else:
            self._attr_native_value = state

    @callback
    def async_on_demand_update(self) -> None:
        self.async_update_state()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self.async_update_state()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, self._router.signal_sensor_update, self.async_on_demand_update
            )
        )


class FreeboxCallSensor(FreeboxSensor):
    def __init__(self, router: FreeboxRouter, description: SensorEntityDescription) -> None:
        super().__init__(router, description)
        self._call_list_for_type: list[dict[str, Any]] = []

    @property
    def available(self) -> bool:
        return super().available and self._router.calls_available

    @callback
    def async_update_state(self) -> None:
        self._call_list_for_type = [
            call
            for call in self._router.call_list or []
            if call.get("new", False) and self.entity_description.key == call.get("type")
        ]
        self._attr_native_value = len(self._call_list_for_type)



class FreeboxCallLogSensor(FreeboxSensor):
    """Derniers appels (tous types). État = nombre d'appels non lus.

    Aucun nom ni numéro dans les attributs d'état : la carte homexa-calls-card
    lit la liste via la commande WebSocket ``freebox_homexa/calls``.
    """

    @property
    def available(self) -> bool:
        return super().available and self._router.calls_available

    @callback
    def async_update_state(self) -> None:
        self._attr_native_value = sum(
            1 for c in self._router.call_list or [] if isinstance(c, dict) and c.get("new", False)
        )


def _disk_entity_unique_id(unique_id: str, mac: str, disk_id: int) -> bool:
    parts = unique_id.split(" ")
    return len(parts) == 4 and parts[0] == mac and parts[1] == "partition_free_space" and parts[2] == str(disk_id)


def _adopt_disk_device(router: FreeboxRouter, disk_id: int) -> None:
    """Replace a stored integer disk identifier with its string form, same device."""
    registry = dr.async_get(router.hass)
    target = (DOMAIN, str(disk_id))
    for device in dr.async_entries_for_config_entry(registry, router.entry_id):
        legacy = False
        rewritten: set[tuple[str, str]] = set()
        usable = True
        for ident in device.identifiers:
            if not isinstance(ident, tuple) or len(ident) < 2 or not isinstance(ident[0], str):
                usable = False
                break
            domain = ident[0]
            raw: object = ident[1]
            if domain == DOMAIN and raw == disk_id and not isinstance(raw, str):
                legacy = True
                rewritten.add(target)
            elif isinstance(raw, str):
                rewritten.add((domain, raw))
            else:
                usable = False
                break
        if not usable or not legacy or target in device.identifiers:
            continue
        entities = er.async_entries_for_device(
            er.async_get(router.hass), device.id, include_disabled_entities=True
        )
        disk_only = bool(entities) and all(
            _disk_entity_unique_id(entity.unique_id, router.mac, disk_id) for entity in entities
        )
        named_disk = not entities and device.name == f"Disque {disk_id}"
        if disk_only or named_disk:
            registry.async_update_device(device.id, new_identifiers=rewritten)


class FreeboxDiskSensor(FreeboxSensor):
    def __init__(self, router: FreeboxRouter, disk: Mapping[str, object],
                 partition: Mapping[str, object], description: SensorEntityDescription) -> None:
        super().__init__(router, description)
        disk_id = disk["id"]
        partition_id = partition["id"]
        model = disk["model"]
        if not isinstance(disk_id, int) or not isinstance(partition_id, int):
            raise ValueError("Invalid SDK disk or partition identity")
        if model is not None and not isinstance(model, str):
            raise ValueError("Invalid SDK disk model")
        self._disk_id = disk_id
        self._partition_id = partition_id
        self._attr_translation_placeholders = {"partition": str(partition["label"])}
        self._attr_unique_id = f"{router.mac} {description.key} {disk['id']} {partition['id']}"
        _adopt_disk_device(router, disk_id)
        device_info: DeviceInfo = {
            "identifiers": {(DOMAIN, str(disk_id))},
            "model": model,
            "name": f"Disque {disk['id']}",
            "sw_version": as_version(disk.get("firmware")),
        }
        parent_id = router.parent_for(f"disk:{disk['id']}", f"Disque {disk['id']}", GROUP_SERVER)
        if parent_id:
            device_info["via_device_id"] = parent_id
        self._attr_device_info = device_info

    @property
    def available(self) -> bool:
        disk = self._router.disks.get(self._disk_id)
        return (super().available and self._router.disks_available
                and disk is not None and self._partition_id in disk.get("partitions", {}))

    @callback
    def async_update_state(self) -> None:
        disk = self._router.disks.get(self._disk_id)
        if disk is None:
            self._attr_native_value = None
            return
        partition = disk["partitions"].get(self._partition_id)
        if partition is None:
            self._attr_native_value = None
            return
        total_bytes = partition.get("total_bytes")
        free_bytes = partition.get("free_bytes")
        if (not isinstance(total_bytes, (int, float)) or isinstance(total_bytes, bool)
                or total_bytes <= 0 or not isinstance(free_bytes, (int, float))
                or isinstance(free_bytes, bool) or not 0 <= free_bytes <= total_bytes):
            self._attr_native_value = None
        else:
            self._attr_native_value = round((free_bytes / total_bytes) * 100, 2)


class FreeboxLanPortSensor(FreeboxSensor):
    """Capteur d'un port LAN, rattaché au Freebox Server."""

    def __init__(self, router: FreeboxRouter, port_id: int, description: SensorEntityDescription) -> None:
        super().__init__(router, description)
        self._port_id = port_id
        port = router.lan_ports.get(port_id) or {"id": port_id}
        translation_key = description.translation_key or description.key
        self._attr_translation_key, self._attr_translation_placeholders = lan_port_translation(port, translation_key)
        self._attr_unique_id = f"{router.mac}_lan_port_{port_id}_{description.key}"

    @property
    def available(self) -> bool:
        return super().available and self._router.lan_ports_available and self._port_id in self._router.lan_ports


class FreeboxLanPortRateSensor(FreeboxLanPortSensor):
    """Débit reçu ou émis. Créé désactivé : aucun appel stats tant qu'il reste éteint."""

    _attr_entity_registry_enabled_default = False

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._router.watch_lan_port_stats(self._port_id))
        await super().async_added_to_hass()

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        return not isinstance(self._router.lan_ports[self._port_id]["stats"], LanPortStatsFailure)

    @callback
    def async_update_state(self) -> None:
        port = self._router.lan_ports.get(self._port_id)
        stats = None if port is None else port["stats"]
        self._attr_native_value = lan_port_rate_kbps(stats, self.entity_description.key)


class FreeboxLanPortSpeedSensor(FreeboxLanPortSensor):
    """Vitesse de lien négociée, en Mbit/s, seulement quand le lien est monté."""

    @callback
    def async_update_state(self) -> None:
        self._attr_native_value = lan_port_link_speed(self._router.lan_ports.get(self._port_id))


class FreeboxBatterySensor(FreeboxHomeEntity, SensorEntity):
    _home_use_device_class_name = True
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = PERCENTAGE

    @property
    def native_value(self) -> int | None:
        return self.get_value("signal", "battery")


class FreeboxWifiSignalSensor(FreeboxLanReachableMixin, SensorEntity):
    _attr_translation_key = "wifi_signal"
    """Force du signal Wi-Fi (RSSI) d'un client vu par la Freebox."""

    # Noisy per-client diagnostic; core client inventory remains available.
    # Registry defaults apply only to newly discovered entities.
    _attr_entity_registry_enabled_default = False

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self, router: FreeboxRouter, device: dict[str, Any], create_lan_devices: bool
    ) -> None:
        self._router = router
        self._create_lan_devices = create_lan_devices
        self._mac = device["l2ident"]["id"]
        name = lan_client_name(device)
        self._attr_unique_id = f"{router.mac}_{self._mac}_wifi_signal"
        self._attr_extra_state_attributes: dict[str, Any] = {}
        self._attr_native_value = None
        self._apply_device_info(device, name)

    def _apply_device_info(self, device: dict[str, Any], name: str) -> None:
        if self._router.is_repeater_host(device):
            self._attr_translation_key = "wifi_signal"
            self._attr_device_info = self._router.repeater_device_info(
                self._mac, name, device.get("model"), device.get("vendor_name")
            )
            return

        if self._create_lan_devices:
            self._attr_translation_key = "wifi_signal"
            device_info = DeviceInfo(
                connections={(CONNECTION_NETWORK_MAC, self._mac)},
                manufacturer=device.get("vendor_name") or "Inconnu",
                name=name,
            )
            model = device.get("model")
            if isinstance(model, str) and model.strip():
                device_info["model"] = model.strip()
            parent_id = self._router.lan_client_parent(self._mac, name)
            if parent_id:
                device_info["via_device_id"] = parent_id
            self._attr_device_info = device_info
            return

        self._attr_translation_key = "wifi_signal_named"
        self._attr_translation_placeholders = {"name": name}
        self._attr_device_info = None

    @callback
    def async_update_state(self) -> None:
        device = self._router.devices.get(self._mac)
        if not device or device.get("active") is False:
            self._attr_native_value = None
            self._attr_extra_state_attributes = {}
            self._attr_available = False
            return
        wifi = device.get("wifi") or {}
        signal = wifi.get("wifi_signal_dbm")
        self._attr_available = (signal is not None or self._router.wifi_stations_available)
        self._attr_native_value = signal
        self._attr_extra_state_attributes = {
            key: value
            for key, value in wifi.items()
            if key != "wifi_signal_dbm"
        }

    @callback
    def async_on_demand_update(self) -> None:
        self.async_update_state()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self.async_update_state()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                self._router.signal_device_update,
                self.async_on_demand_update,
            )
        )
