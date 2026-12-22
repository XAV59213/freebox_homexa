"""Support pour les appareils Freebox (Freebox v6 et Freebox mini 4K)."""

import logging
from contextlib import suppress

import aiohttp
import homeassistant.helpers.config_validation as cv
from homeassistant.const import CONF_HOST, CONF_PORT, EVENT_HOMEASSISTANT_STOP
from datetime import datetime, timedelta
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from freebox_api.exceptions import (
    AuthorizationError,
    HttpRequestError,
    InsufficientPermissionsError,
    InvalidTokenError,
)
import homeassistant.helpers.device_registry as dr

from .calls_ws import async_register_calls_websocket_api
from .phone_dect import async_release_dect_ring
from .server_ws import async_register_server_websocket_api
from .player_audio import async_register_player_audio_view
from .voicemail_audio import async_register_voicemail_view
from .voicemail_ws import async_register_voicemail_websocket_api
from .const import (
    CONF_CREATE_LAN_DEVICES,
    DEFAULT_CREATE_LAN_DEVICES,
    DEFAULT_PORT,
    DOMAIN,
    PLATFORMS,
    normalize_api_port,
    option_enabled,
    option_home_poll_interval,
)
from .frontend import JSModuleRegistration, async_sync_panel
from .device_groups import (
    CONF_DEVICE_GROUP_OVERRIDES,
    async_cleanup_lan_client_devices_once,
    async_detach_top_level_devices,
    async_merge_repeater_devices,
    async_remove_merged_node_devices,
    async_remove_unused_group_devices,
    migrate_overrides,
)
from .sdk_contracts import SystemConfiguration
from .router import FreeboxConfigEntry, FreeboxRouter, get_api
from .tnt_setup import (
    TNT_COORDINATORS_KEY,
    async_setup_bundled_tnt,
    async_unload_bundled_tnt,
)
from .fxs_ring import async_release_fxs_ring
from .services import async_setup_services, _save_config
from .tnt_reminders import async_setup_reminders
from .registry_compat import as_version

SCAN_INTERVAL = timedelta(seconds=40)
STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}_config"

# Configuration par l'interface uniquement (aucune option YAML lue).
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Services de l'intégration, enregistrés une seule fois (pas par entrée)."""
    hass.data.setdefault(DOMAIN, {})
    async_setup_services(hass)
    async_register_calls_websocket_api(hass)
    async_register_server_websocket_api(hass)
    async_register_voicemail_websocket_api(hass)
    async_register_voicemail_view(hass)
    async_register_player_audio_view(hass)
    from .tv_stream import async_register_tv_stream_websocket

    async_register_tv_stream_websocket(hass)
    try:
        await async_setup_reminders(hass)
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Rappels TNT indisponibles (le reste de l'intégration n'est pas affecté)")
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: FreeboxConfigEntry) -> bool:
    """Migration des entrées de configuration.

    1.1 -> 1.2 : « Créer des appareils pour les clients réseau » passe à désactivé par
    défaut pour les nouvelles installations. Une entrée qui n'a jamais réglé l'option
    reçoit explicitement True : elle garde ses appareils clients, rien ne change.
    1.2 -> 1.3 : le port 80 (ancien défaut HTTP) devient 443. L'API est toujours
    contactée en HTTPS. Entités, identifiants et options inchangés.
    """
    if entry.version > 1:
        # Version plus récente (retour arrière d'Homexa) : non prise en charge.
        return False
    if entry.version == 1 and entry.minor_version < 2:
        options = dict(entry.options)
        if CONF_CREATE_LAN_DEVICES not in options:
            options[CONF_CREATE_LAN_DEVICES] = True
            _LOGGER.info(
                "Migration 1.2 : option « Créer des appareils pour les clients réseau » "
                "conservée (activée) pour cette installation"
            )
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
    if entry.version == 1 and entry.minor_version < 3:
        data = dict(entry.data)
        if CONF_PORT in data:
            port = normalize_api_port(data[CONF_PORT])
            if data[CONF_PORT] != port:
                data[CONF_PORT] = port
                _LOGGER.info(
                    "Migration 1.3 : port API HTTP 80 remplacé par le port HTTPS %s",
                    port,
                )
                hass.config_entries.async_update_entry(entry, data=data, minor_version=3)
                return True
        hass.config_entries.async_update_entry(entry, minor_version=3)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: FreeboxConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})

    if not hass.data[DOMAIN].get("_card_registered"):
        await JSModuleRegistration(hass).async_register()
        hass.data[DOMAIN]["_card_registered"] = True

    store: Store[dict[str, object]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    stored_data = await store.async_load()
    if stored_data is None:
        _LOGGER.info("Aucune configuration Freebox stockée, démarrage avec un cache vide")
        stored_data = {}

    hass.data[DOMAIN]["config"] = stored_data
    hass.data[DOMAIN]["store"] = store

    async def save_data() -> None:
        await _save_config(hass)

    host = entry.data[CONF_HOST]
    port = entry.data.get(CONF_PORT, DEFAULT_PORT)
    api = await get_api(hass, host)

    try:
        connected = False
        try:
            await api.open(host, str(port))
            system: SystemConfiguration = api.system
            response = await system.get_config()
            if not isinstance(response, dict):
                raise ValueError("Invalid system configuration response")
            freebox_config: dict[str, object] = {}
            for key, value in response.items():
                if not isinstance(key, str):
                    raise ValueError("Invalid system configuration key")
                freebox_config[key] = value
            mac = freebox_config.get("mac")
            model_info = freebox_config.get("model_info")
            if not isinstance(mac, str) or not isinstance(model_info, dict):
                raise ValueError("Invalid system identity response")
            model_name = model_info.get("pretty_name")
            if not isinstance(model_name, str):
                raise ValueError("Invalid system model response")
            from .config_flow import adopt_hardware_unique_id

            adopt_hardware_unique_id(hass, entry, mac)
            connected = True
        finally:
            if not connected:
                # Always attempt the public SDK cleanup, also on cancellation.
                # The SDK may itself fail to close after a failed open; preserve
                # the original error rather than touching its private session.
                with suppress(Exception):
                    await api.close()
        _LOGGER.debug("Connexion Freebox établie %s:%s", host, port)
    except (AuthorizationError, InvalidTokenError, InsufficientPermissionsError) as err:
        message = str(err).lower()
        if isinstance(err, AuthorizationError) and "timed out" in message:
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="auth_pending",
            ) from err
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN,
            translation_key="auth_failed",
        ) from err
    except (HttpRequestError, TimeoutError, aiohttp.ClientError, OSError) as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"host": host, "error": str(err)},
        ) from err

    # A successful probe is not the end of setup. Let HA own cleanup for any
    # later failure, including failures before runtime_data/platform forwarding.
    setup_complete = False
    forward_started = False
    router: FreeboxRouter | None = None

    async def _close_failed_setup() -> None:
        if setup_complete:
            return  # Normal unload closes the router through async_unload_entry.
        if router is not None:
            router.closing = True
        if forward_started:
            try:
                if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
                    _LOGGER.error("Nettoyage partiel des plateformes incomplet après échec du setup")
            except Exception:
                _LOGGER.error("Nettoyage des plateformes impossible après échec du setup")
        async_unload_bundled_tnt(hass, entry)
        from .pvr_setup import async_unload_pvr

        with suppress(Exception):
            await async_unload_pvr(hass, entry)
        # Attempt only the public SDK API. Its documented cleanup limitations
        # still apply; a cleanup error must not replace the original setup error.
        with suppress(Exception):
            if router is not None:
                await router.close()
            else:
                await api.close()

    entry.async_on_unload(_close_failed_setup)

    # Migration des surcharges « Groupes des appareils » (groupes par type -> par service).
    saved = entry.options.get(CONF_DEVICE_GROUP_OVERRIDES)
    if saved and migrate_overrides(saved) != saved:
        hass.config_entries.async_update_entry(
            entry,
            options={**entry.options, CONF_DEVICE_GROUP_OVERRIDES: migrate_overrides(saved)},
        )

    device_registry = dr.async_get(hass)
    parent_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, mac)},
        connections={(dr.CONNECTION_NETWORK_MAC, mac)},
        manufacturer="Freebox SAS",
        name="Freebox Server",
        model=model_name,
        sw_version=as_version(freebox_config.get("firmware_version")),
    )

    router = FreeboxRouter(hass, entry, api, freebox_config)
    router.device_id = parent_device.id
    create_lan_devices = option_enabled(
        entry, CONF_CREATE_LAN_DEVICES, DEFAULT_CREATE_LAN_DEVICES
    )
    # Avant le premier relevé : le rangement des clients (ensure_lan_client_device)
    # lit cette valeur dès update_all.
    router.create_lan_devices = create_lan_devices
    # Une fois, pas à chaque setup : supprimer les appareils à chaque chargement
    # fait recréer les suivis, et Home Assistant recharge l'entrée 30 s plus tard.
    removed = async_cleanup_lan_client_devices_once(hass, entry, mac, create_lan_devices)
    if removed:
        _LOGGER.info("%s appareil(s) client réseau retiré(s) du registre", removed)
    await router.update_all()
    # Un appareil par répéteur physique : fusion des doublons avant l'ajout des entités.
    try:
        merged = async_merge_repeater_devices(
            hass,
            entry,
            router.mac,
            router.repeaters,
            (router.wifi_aps.get("gateway") or {}).get("rejected_repeater_macs"),
            set(router.devices),
        )
        if merged:
            _LOGGER.info("%s appareil(s) répéteur en double fusionné(s)", merged)
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Fusion des répéteurs en double impossible")
    try:
        from .device_groups import repeater_registry_devices

        rep_devices = repeater_registry_devices(hass, entry)
        if len(rep_devices) > len(router.repeaters):
            _LOGGER.warning(
                "Répéteurs : %s appareil(s) dans le registre pour %s répéteur(s) détecté(s) "
                "(non fusionnés) : %s. Téléchargez les diagnostics Homexa pour analyse.",
                len(rep_devices),
                len(router.repeaters),
                [
                    (d["name_by_user"] or d["name"], d["model"], d["identifiers"], d["entity_count"])
                    for d in rep_devices
                ],
            )
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Résumé des répéteurs impossible", exc_info=True)
    await router.update_home_devices()

    async def _poll_all(now: datetime | None = None) -> None:
        await router.async_poll(lambda: router.update_all(now))

    async def _poll_home(_now: datetime | None = None) -> None:
        try:
            await router.async_poll(router.update_home_devices)
        except Exception:
            _LOGGER.debug("Poll Home ignoré (API lente ou occupée)", exc_info=True)

    home_interval = option_home_poll_interval(entry)
    _LOGGER.info("Poll Home toutes les %s s", home_interval)

    entry.async_on_unload(async_track_time_interval(hass, _poll_all, SCAN_INTERVAL))
    entry.async_on_unload(
        async_track_time_interval(hass, _poll_home, timedelta(seconds=home_interval))
    )
    # Pas d'update listener : OptionsFlowWithReload recharge après les options,
    # et reauth/reconfigure utilisent async_update_reload_and_abort. Combiner les
    # deux provoquait l'avertissement HA 2026.12 (« has an update listener and
    # should use it for scheduling a reload »).

    entry.runtime_data = router
    try:
        await async_setup_bundled_tnt(hass, entry)
    except Exception:
        _LOGGER.exception("Guide TNT embarqué indisponible")
    # Rappels TNT : services et rappels en attente chargés par async_setup (idempotent).
    try:
        await async_setup_reminders(hass)
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Rappels TNT indisponibles (le reste de l'intégration n'est pas affecté)")
    try:
        from .pvr_setup import async_setup_pvr

        await async_setup_pvr(hass, entry, router)
    except Exception as err:  # noqa: BLE001 — le PVR ne doit pas empêcher le reste de démarrer
        _LOGGER.warning("Enregistrements TV indisponibles (%s)", type(err).__name__)

    forward_started = True
    from .binary_sensor import migrate_raid_unique_ids

    migrate_raid_unique_ids(hass, entry.entry_id, mac)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Parents virtuels créés à la demande par les entités. Les groupes inutilisés
    # sont retirés un peu plus tard : certaines plateformes ajoutent leurs entités
    # via des signaux après le setup (retirer trop tôt détachait p. ex. les volets).
    @callback
    def _cleanup_groups(_now: datetime | None = None) -> None:
        # D'abord détacher Players / TNT de leurs anciens groupes, puis retirer les vides.
        async_detach_top_level_devices(
            hass,
            entry,
            [(DOMAIN, "programme_tnt_fr")]
            + [(DOMAIN, ident) for ident in router.player_identifiers],
        )
        removed = async_remove_unused_group_devices(
            hass, entry, mac, set(router.used_groups)
        )
        for group in list(router.group_device_ids):
            if group not in router.used_groups:
                router.group_device_ids.pop(group, None)
        if removed:
            _LOGGER.debug("Groupes vides retirés : %s", ", ".join(removed))
        merged = async_remove_merged_node_devices(hass, entry, set(router.merged_node_ids))
        if merged:
            _LOGGER.debug("%s ancien(s) appareil(s) alarme retiré(s)", merged)

    entry.async_on_unload(async_call_later(hass, 120, _cleanup_groups))

    async def async_close_connection(event: Event) -> None:
        await async_release_fxs_ring(router)
        await async_release_dect_ring(router)
        await router.close()
        await save_data()

    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, async_close_connection)
    )

    setup_complete = True
    # including_entry : l'entrée en cours de setup n'est pas encore dans
    # async_loaded_entries, sinon le panneau serait retiré au démarrage.
    await async_sync_panel(hass, including_entry=entry)
    _LOGGER.info("Freebox Homexa prêt")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FreeboxConfigEntry) -> bool:
    # Persist before teardown: a swallowed HA Store write failure must not leave
    # an already torn-down entry reporting a successful reload/unload.
    await _save_config(hass)
    router: FreeboxRouter | None = getattr(entry, "runtime_data", None)
    if router is not None:
        # Arrêt FXS tant que la session répond, avant de refuser les nouveaux relevés.
        await async_release_fxs_ring(router)
        await async_release_dect_ring(router)
        # Déchargement / rechargement : les relevés encore en vol ne journalisent plus
        # « Connector is closed » comme une erreur.
        router.closing = True
    try:
        unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    except BaseException:
        # HA keeps an entry loaded when teardown fails or is cancelled. Restore
        # read admission for its surviving platforms; never claim atomic rollback.
        if router is not None:
            router.resume_reads_after_failed_unload()
        raise
    if not unload_ok:
        if router is not None:
            router.resume_reads_after_failed_unload()
        return False
    async_unload_bundled_tnt(hass, entry)
    from .tv_stream import async_stop_tv_stream

    await async_stop_tv_stream(hass)
    from .pvr_setup import async_unload_pvr

    await async_unload_pvr(hass, entry)
    if router is not None:
        await router.close()
    await async_sync_panel(hass, excluding_entry_id=entry.entry_id)
    # Services enregistrés une fois dans async_setup : conservés (ils renvoient une
    # erreur traduite tant qu'aucune entrée n'est chargée). Rappels TNT conservés.
    return True



async def async_remove_entry(hass: HomeAssistant, entry: FreeboxConfigEntry) -> None:
    """Delete only this entry's issue on permanent removal, not on unload."""
    from .pvr_setup import async_remove_pvr
    from .repairs import async_clear_entry_permission_issues

    async_clear_entry_permission_issues(hass, entry.entry_id)
    await async_remove_pvr(hass, entry)


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    entry: FreeboxConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Let the user delete a device only when a full snapshot proves it is gone.

    Home Assistant calls this from the device page. Returning True does not scan
    or delete anything by itself. Integer identifiers, names and options stay
    until the user confirms a device that is actually absent.
    """
    from .device_groups import config_entry_device_removable

    return config_entry_device_removable(getattr(entry, "runtime_data", None), device_entry)
