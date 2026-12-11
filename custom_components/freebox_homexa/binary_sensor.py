"""Support pour les appareils Freebox (Freebox v6 et Freebox mini 4K)."""

from __future__ import annotations

from collections.abc import Iterable
from functools import partial

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
if TYPE_CHECKING:
    from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
else:
    from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers import entity_registry as er

from .discovery import DiscoveryCandidate, async_setup_discovery
from .phone_dect import async_setup_dect_sensors
from .const import DOMAIN, REPEATER_MODEL, FreeboxHomeCategory
from .entity import FreeboxHomeEntity
from .errors import is_shutdown_error
from .availability import FreeboxReachableMixin
from .lan_ports import lan_port_link_up, lan_port_translation
from .router import FreeboxConfigEntry, FreeboxRouter

_LOGGER = logging.getLogger(__name__)

RAID_SENSORS: tuple[BinarySensorEntityDescription, ...] = (
    BinarySensorEntityDescription(
        key="raid_degraded",
        name="degradé",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


def _ap_online(access_point: dict[str, Any]) -> bool | None:
    """En ligne ; None (inconnu) pour la box quand aucune API Wi-Fi n'est lisible."""
    online = access_point.get("online")
    if online is None and access_point.get("kind") == "gateway":
        return None
    return bool(online)


def _ap_attributes(access_point: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": access_point.get("kind"),
        "etat": access_point.get("state"),
        "mac": access_point.get("mac"),
        "clients": access_point.get("client_count", 0),
        "appareils": access_point.get("client_names") or [],
        "detail_appareils": access_point.get("clients") or [],
        "radios": access_point.get("radios") or [],
        **(
            {"wifi_actif": access_point.get("wifi_enabled"), "bss": access_point.get("bss") or []}
            if access_point.get("kind") == "gateway"
            else {}
        ),
    }


# Entités mises à jour par le relevé central du routeur (dispatcher) : pas de limite.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: FreeboxConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Configure les entités de capteurs binaires Freebox."""
    router: FreeboxRouter = entry.runtime_data

    def candidates() -> Iterable[DiscoveryCandidate]:
        for port_id in router.lan_ports:
            yield f"lan_port:{port_id}:link", partial(FreeboxLanPortLinkSensor, router, port_id)
        for raid in router.raids.values():
            for description in RAID_SENSORS:
                # Keep the already-created historical name-based UID on a live rename.
                yield f"raid:{raid['id']}:{description.key}", partial(FreeboxRaidDegradedSensor, router, raid, description)
        for node in router.home_devices.values():
            if node["category"] == FreeboxHomeCategory.PIR:
                yield f"node:{node['id']}", partial(FreeboxPirSensor, hass, router, node)
            elif node["category"] == FreeboxHomeCategory.DWS:
                yield f"node:{node['id']}", partial(FreeboxDwsSensor, hass, router, node)
            if any(endpoint["name"] == "cover" and endpoint["ep_type"] == "signal"
                   and endpoint.get("value") is not None for endpoint in node["show_endpoints"]):
                yield f"tamper:{node['id']}", partial(FreeboxCoverSensor, hass, router, node)

    async_setup_discovery(hass, entry, router,
        [router.signal_sensor_update, router.signal_home_device_new, router.signal_home_device_update],
        candidates, async_add_entities)
    async_setup_dect_sensors(hass, entry, router, async_add_entities)
    from .pvr_entities import pvr_binary_sensors

    pvr_entities = pvr_binary_sensors(router)
    if pvr_entities:
        async_add_entities(pvr_entities, True)

    tracked_aps: set[str] = set()

    @callback
    def add_wifi_aps() -> None:
        if router.closing:
            return
        new_entities: list[FreeboxWifiApSensor] = []
        for ap_id, access_point in router.wifi_aps.items():
            if ap_id in tracked_aps:
                continue
            new_entities.append(FreeboxWifiApSensor(router, ap_id, access_point))
            tracked_aps.add(ap_id)
        if new_entities:
            async_add_entities(new_entities, True)
            _LOGGER.info("%s point(s) d'accès Wi-Fi ajouté(s)", len(new_entities))

    entry.async_on_unload(
        async_dispatcher_connect(hass, router.signal_device_new, add_wifi_aps)
    )
    entry.async_on_unload(
        async_dispatcher_connect(hass, router.signal_device_update, add_wifi_aps)
    )
    add_wifi_aps()



class FreeboxHomeBinarySensor(FreeboxHomeEntity, BinarySensorEntity):
    """Représentation de base d'un capteur binaire Freebox Home."""
    _sensor_name = "trigger"

    def __init__(
        self,
        hass: HomeAssistant,
        router: FreeboxRouter,
        node: dict[str, Any],
        sub_node: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(hass, router, node, sub_node)
        self._node_id = node.get("id")
        if self._node_id is None:
            _LOGGER.error("L'appareil Freebox n'a pas d'ID valide")
            raise ValueError("L'appareil Freebox n'a pas d'ID valide")
        self._command_id = self.get_command_id(
            node["type"]["endpoints"], "signal", self._sensor_name
        )
        self._attr_is_on = self._edit_state(self.get_value("signal", self._sensor_name))

    async def async_update_signal(self) -> None:
        try:
            value = await self.get_home_endpoint_value(self._command_id)
            self._attr_is_on = self._edit_state(value)
            await super().async_update_signal()
        except Exception as err:  # noqa: BLE001
            if is_shutdown_error(err, self._router):
                _LOGGER.debug("Mise à jour du capteur %s interrompue (rechargement) : %s", self._node_id, err)
                return
            _LOGGER.error("Échec de la mise à jour du capteur %s : %s", self._node_id, err)
            self._attr_is_on = None

    def _edit_state(self, state: bool | None) -> bool | None:
        if state is None:
            return None
        if self._sensor_name == "trigger":
            return not state
        return state


class FreeboxPirSensor(FreeboxHomeBinarySensor):
    _attr_device_class = BinarySensorDeviceClass.MOTION


class FreeboxDwsSensor(FreeboxHomeBinarySensor):
    _attr_device_class = BinarySensorDeviceClass.DOOR


class FreeboxCoverSensor(FreeboxHomeBinarySensor):
    _attr_translation_key = "tamper"
    _home_entity_name = "Autoprotection"
    _attr_device_class = BinarySensorDeviceClass.SAFETY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _sensor_name = "cover"

    def __init__(
        self, hass: HomeAssistant, router: FreeboxRouter, node: dict[str, Any]
    ) -> None:
        self._node_id = node.get("id")
        if self._node_id is None:
            raise ValueError("L'appareil Freebox n'a pas d'ID valide")
        cover_node = next(
            (
                ep
                for ep in node["type"]["endpoints"]
                if ep["name"] == self._sensor_name and ep["ep_type"] == "signal"
            ),
            None,
        )
        super().__init__(hass, router, node, cover_node)


class FreeboxWifiApSensor(FreeboxReachableMixin, BinarySensorEntity):
    """État d'un point d'accès Wi-Fi : box ou répéteur."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, router: FreeboxRouter, ap_id: str, access_point: dict[str, Any]) -> None:
        self._router = router
        self._ap_id = ap_id
        kind = access_point.get("kind") or "repeater"
        if kind == "gateway":
            self._attr_translation_key = "wifi_box"
            self._attr_device_info = router.device_info
            self._attr_unique_id = f"{router.mac}_wifi_ap_gateway"
        else:
            mac = access_point.get("mac") or ap_id
            name = access_point.get("name") or f"Répéteur Wi-Fi {str(mac)[-5:]}"
            self._attr_device_info = router.repeater_device_info(
                mac, name, access_point.get("model") or REPEATER_MODEL, access_point.get("vendor_name")
            )
            self._attr_translation_key = "repeater_online"
            self._attr_unique_id = f"{router.mac}_repeater_{mac}"
        self._attr_is_on = _ap_online(access_point)
        self._attr_extra_state_attributes = _ap_attributes(access_point)

    @property
    def available(self) -> bool:
        access_point = self._router.wifi_aps.get(self._ap_id)
        if access_point is None:
            return False
        if access_point.get("kind") == "gateway" and _ap_online(access_point) is None:
            # Unknown with a successful source is valid; all reads failing is not.
            if {"config", "ap", "bss"} <= self._router.wifi_api_errors.keys():
                return False
        return super().available

    @callback
    def async_update_state(self) -> None:
        access_point = self._router.wifi_aps.get(self._ap_id)
        if access_point is None:
            self._attr_is_on = False
            self._attr_extra_state_attributes = {"clients": 0, "appareils": []}
            return
        self._attr_is_on = _ap_online(access_point)
        self._attr_extra_state_attributes = _ap_attributes(access_point)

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


def migrate_raid_unique_ids(hass: HomeAssistant, entry_id: str, mac: str) -> None:
    """Move a RAID unique id off its display name. The entity_id stays."""
    registry = er.async_get(hass)
    prefix = f"{mac}_raid_degraded_"
    planned: list[tuple[str, str]] = []
    for entity in er.async_entries_for_config_entry(registry, entry_id):
        unique_id = entity.unique_id
        if not unique_id.startswith(prefix) or "_" not in unique_id[len(prefix):]:
            continue
        raid_id = unique_id.rsplit("_", 1)[-1]
        new_unique_id = f"{prefix}{raid_id}"
        if new_unique_id == unique_id or registry.async_get_entity_id(entity.domain, DOMAIN, new_unique_id):
            continue
        planned.append((entity.entity_id, new_unique_id))
    for entity_id, new_unique_id in planned:
        current = registry.async_get(entity_id)
        if current is not None and current.unique_id != new_unique_id:
            registry.async_update_entity(entity_id, new_unique_id=new_unique_id)


class FreeboxLanPortLinkSensor(FreeboxReachableMixin, BinarySensorEntity):
    """Lien d'un port LAN. Allumé quand un équipement est branché et le lien est monté."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "port_link"

    def __init__(self, router: FreeboxRouter, port_id: int) -> None:
        self._router = router
        self._port_id = port_id
        self._attr_device_info = router.device_info
        port = router.lan_ports.get(port_id) or {"id": port_id}
        self._attr_translation_key, self._attr_translation_placeholders = lan_port_translation(port, "port_link")
        self._attr_unique_id = f"{router.mac}_lan_port_{port_id}_link"

    @property
    def available(self) -> bool:
        return super().available and self._router.lan_ports_available and self._port_id in self._router.lan_ports

    @property
    def is_on(self) -> bool:
        return lan_port_link_up(self._router.lan_ports.get(self._port_id))

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                self._router.signal_sensor_update,
                self.async_write_ha_state,
            )
        )


class FreeboxRaidDegradedSensor(FreeboxReachableMixin, BinarySensorEntity):
    """Représentation d'un capteur RAID dégradé Freebox."""
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(
        self,
        router: FreeboxRouter,
        raid: dict[str, Any],
        description: BinarySensorEntityDescription,
    ) -> None:
        self.entity_description = description
        self._router = router
        self._attr_device_info = router.device_info
        self._raid_id = raid["id"]
        self._attr_translation_key = "raid_degraded"
        self._attr_translation_placeholders = {"raid_id": str(raid["id"])}
        self._attr_unique_id = f"{router.mac}_{description.key}_{raid['id']}"

    @property
    def available(self) -> bool:
        return (super().available and self._router.raids_available
                and self._raid_id in self._router.raids)

    @callback
    def async_update_state(self) -> None:
        raid = self._router.raids.get(self._raid_id)
        if raid is None:
            self._attr_is_on = None
        else:
            degraded = raid.get("degraded")
            self._attr_is_on = degraded if isinstance(degraded, bool) else None

    @property
    def is_on(self) -> bool | None:
        return self._attr_is_on

    @callback
    def async_on_demand_update(self) -> None:
        self.async_update_state()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self.async_update_state()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                self._router.signal_sensor_update,
                self.async_on_demand_update,
            )
        )
