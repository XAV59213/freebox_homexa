"""Services de l'intégration, enregistrés une seule fois (async_setup).

Chaque appel retrouve l'entrée chargée concernée : `config_entry_id` ou `device_id`
(facultatifs) s'ils sont fournis, sinon l'unique entrée chargée.
"""

from __future__ import annotations

import logging
from copy import deepcopy
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr

from .const import (
    DOMAIN,
    SERVICE_REBOOT,
    SERVICE_RELOAD,
    SERVICE_REMOTE,
    SERVICE_DELETE_VOICEMAIL,
    SERVICE_MARK_VOICEMAIL_READ,
    SERVICE_CANCEL,
    SERVICE_DELETE_FINISHED,
    SERVICE_PAUSE_RECORD,
    SERVICE_PAUSE_REPEAT,
    SERVICE_PLAY_VOICEMAIL,
    SERVICE_RECORD,
    SERVICE_RESUME_RECORD,
    SERVICE_RESUME_REPEAT,
    SERVICE_START_DECT_RING,
    SERVICE_STOP_RECORD,
    SERVICE_STOP_REPEAT,
    SERVICE_START_FXS_RING,
    SERVICE_STOP_DECT_RING,
    SERVICE_STOP_FXS_RING,
)
from .fxs_ring import (
    FXS_RING_MAX_SECONDS,
    FXS_RING_MIN_SECONDS,
    async_ring_for_entry,
    async_stop_for_entry,
    duration_from_call,
)
from .phone_dect import DECT_RING_DEFAULT_SECONDS, async_dect_for_entry, async_dect_stop_for_entry
from .voicemail import async_delete_voicemail, async_mark_voicemail_read
from .voicemail_audio import async_play_on_player
from .player_remote import (
    VALID_COMMANDS,
    async_send_player_keys,
    parse_keys,
    player_id_from_identifiers,
    resolve_remote_code,
)

from .errors import async_action_errors

_LOGGER = logging.getLogger(__name__)

ATTR_PLAYER_ID = "player_id"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_DEVICE_ID = "device_id"


def _loaded_entries(hass: HomeAssistant) -> list[ConfigEntry]:
    return [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        and getattr(entry, "runtime_data", None) is not None
    ]


def _entry_ids_from_call(hass: HomeAssistant, call: ServiceCall) -> set[str]:
    """Entrées visées explicitement par l'appel (config_entry_id / device_id)."""
    wanted: set[str] = set()
    for key in (ATTR_CONFIG_ENTRY_ID, ATTR_DEVICE_ID):
        value = call.data.get(key)
        values = value if isinstance(value, (list, tuple, set)) else [value] if value else []
        for item in values:
            if key == ATTR_CONFIG_ENTRY_ID:
                wanted.add(str(item))
                continue
            device = dr.async_get(hass).async_get(str(item))
            if device is None:
                continue
            entry_id = getattr(device, "config_entry_id", None)
            if entry_id:
                wanted.add(entry_id)
            else:  # anciennes versions de Home Assistant
                wanted.update(getattr(device, "config_entries", None) or ())
    return wanted


def async_resolve_entries(
    hass: HomeAssistant, call: ServiceCall, *, allow_many: bool = False
) -> list[ConfigEntry]:
    """Entrées chargées visées par l'appel ; erreur traduite si aucune / ambiguë."""
    loaded = _loaded_entries(hass)
    if not loaded:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_loaded_entry",
            translation_placeholders={"service": call.service},
        )
    wanted = _entry_ids_from_call(hass, call)
    if wanted:
        entries = [entry for entry in loaded if entry.entry_id in wanted]
        if not entries:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="entry_not_loaded",
                translation_placeholders={"service": call.service},
            )
        return entries
    if len(loaded) > 1 and not allow_many:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="multiple_entries",
            translation_placeholders={"service": call.service},
        )
    return loaded


def _player_id_from_call(hass: HomeAssistant, call: ServiceCall) -> int | None:
    """Player visé : `player_id`, sinon un `device_id` d'appareil Player Homexa."""
    raw = call.data.get(ATTR_PLAYER_ID)
    if raw not in (None, ""):
        try:
            return int(raw)
        except (TypeError, ValueError) as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="remote_invalid_player",
                translation_placeholders={"player": str(raw)},
            ) from err
    value = call.data.get(ATTR_DEVICE_ID)
    values = value if isinstance(value, (list, tuple, set)) else [value] if value else []
    for item in values:
        device = dr.async_get(hass).async_get(str(item))
        if device is not None:
            found = player_id_from_identifiers(getattr(device, "identifiers", None))
            if found is not None:
                return found
    return None


def _router(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    return entry.runtime_data


async def _save_config(hass: HomeAssistant) -> None:
    data = hass.data.get(DOMAIN, {})
    store = data.get("store")
    if store is not None and "config" in data:
        snapshot = deepcopy(data["config"])
        await store.async_save(snapshot)
        if await store.async_load() != snapshot:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="storage_write_failed"
            )


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Enregistre les services reboot / reload / remote (une seule fois)."""

    @async_action_errors
    async def async_reboot(call: ServiceCall) -> None:
        entries = async_resolve_entries(hass, call)
        await _save_config(hass)
        for entry in entries:
            await _router(hass, entry).reboot()

    @async_action_errors
    async def async_reload_config(call: ServiceCall) -> None:
        # Recharge aussi une entrée en échec (ex. en attente d'autorisation) : c'est
        # justement à cela que sert « reload ». Sans cible : toutes les entrées actives.
        entries = [
            entry
            for entry in hass.config_entries.async_entries(DOMAIN)
            if entry.disabled_by is None
        ]
        wanted = _entry_ids_from_call(hass, call)
        if wanted:
            entries = [entry for entry in entries if entry.entry_id in wanted]
        if not entries:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="entry_not_loaded" if wanted else "no_loaded_entry",
                translation_placeholders={"service": call.service},
            )
        await _save_config(hass)
        for entry in entries:
            if not await hass.config_entries.async_reload(entry.entry_id):
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="command_failed"
                )

    @async_action_errors
    async def async_freebox_player_remote(call: ServiceCall) -> None:
        """Touches de télécommande vers le Freebox Player (même chemin que l'entité).

        Cible facultative : `player_id`, ou `device_id` d'un appareil Player Homexa.
        """
        keys = parse_keys(call.data.get("code", ""))
        if not keys:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="remote_empty_command"
            )
        invalid = [key for key in keys if key not in VALID_COMMANDS]
        if invalid:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="remote_invalid_key",
                translation_placeholders={"key": ", ".join(invalid)},
            )
        player_id = _player_id_from_call(hass, call)
        for entry in async_resolve_entries(hass, call):
            router = _router(hass, entry)
            try:
                players = list(await router._api.player.get_players() or [])
            except Exception as err:  # noqa: BLE001 — liste facultative (code commun possible)
                _LOGGER.debug("Liste des Player indisponible : %s", err)
                players = []
            remote_code, target = resolve_remote_code(entry, player_id, players)
            if not remote_code:
                if player_id is None and not players:
                    raise ServiceValidationError(
                        translation_domain=DOMAIN, translation_key="remote_no_player"
                    )
                if player_id is None and len(players) > 1:
                    raise ServiceValidationError(
                        translation_domain=DOMAIN, translation_key="remote_multiple_players"
                    )
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="remote_code_missing",
                    translation_placeholders={
                        "player": str(target) if target is not None else "-"
                    },
                )
            failures = await async_send_player_keys(
                router, remote_code, keys, player_id=target
            )
            if failures:
                if isinstance(failures[0][1], HomeAssistantError):
                    raise failures[0][1]
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="command_failed"
                ) from failures[0][1]

    @async_action_errors
    async def async_start_fxs_ring(call: ServiceCall) -> None:
        """Fait sonner le port FXS. Une durée programme toujours l'arrêt."""
        duration = duration_from_call(call)
        for entry in async_resolve_entries(hass, call):
            await async_ring_for_entry(entry, duration)

    @async_action_errors
    async def async_stop_fxs_ring(call: ServiceCall) -> None:
        """Arrête la sonnerie du port FXS."""
        for entry in async_resolve_entries(hass, call):
            await async_stop_for_entry(entry)

    def _dect_duration(call: ServiceCall) -> float:
        try:
            value = duration_from_call(call)
        except ServiceValidationError:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="dect_ring_duration",
                translation_placeholders={
                    "minimum": str(FXS_RING_MIN_SECONDS),
                    "maximum": str(FXS_RING_MAX_SECONDS),
                },
            ) from None
        if value is None:
            return float(DECT_RING_DEFAULT_SECONDS)
        return value

    @async_action_errors
    async def async_service_start_dect_ring(call: ServiceCall) -> None:
        """Fait sonner les combinés DECT. Sans durée : 30 secondes."""
        duration = _dect_duration(call)
        for entry in async_resolve_entries(hass, call):
            await async_dect_for_entry(entry, duration)

    @async_action_errors
    async def async_service_stop_dect_ring(call: ServiceCall) -> None:
        """Arrête la sonnerie DECT."""
        for entry in async_resolve_entries(hass, call):
            await async_dect_stop_for_entry(entry)

    def _message_id(call: ServiceCall) -> str:
        raw = call.data.get("id")
        if not isinstance(raw, str):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="voicemail_invalid_id",
            )
        return raw

    @async_action_errors
    async def async_service_mark_voicemail_read(call: ServiceCall) -> None:
        ident = _message_id(call)
        for entry in async_resolve_entries(hass, call):
            await async_mark_voicemail_read(entry.runtime_data, ident)

    @async_action_errors
    async def async_service_delete_voicemail(call: ServiceCall) -> None:
        ident = _message_id(call)
        for entry in async_resolve_entries(hass, call):
            await async_delete_voicemail(entry.runtime_data, ident)

    @async_action_errors
    async def async_service_play_voicemail(call: ServiceCall) -> None:
        ident = _message_id(call)
        player = call.data.get("entity_id")
        if not isinstance(player, str):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="voicemail_player",
            )
        for entry in async_resolve_entries(hass, call):
            await async_play_on_player(hass, entry.runtime_data, ident, player)

    for service, handler in (
        (SERVICE_REBOOT, async_reboot),
        (SERVICE_RELOAD, async_reload_config),
        (SERVICE_REMOTE, async_freebox_player_remote),
        (SERVICE_START_FXS_RING, async_start_fxs_ring),
        (SERVICE_STOP_FXS_RING, async_stop_fxs_ring),
        (SERVICE_START_DECT_RING, async_service_start_dect_ring),
        (SERVICE_STOP_DECT_RING, async_service_stop_dect_ring),
        (SERVICE_MARK_VOICEMAIL_READ, async_service_mark_voicemail_read),
        (SERVICE_DELETE_VOICEMAIL, async_service_delete_voicemail),
        (SERVICE_PLAY_VOICEMAIL, async_service_play_voicemail),
    ):
        if not hass.services.has_service(DOMAIN, service):
            hass.services.async_register(DOMAIN, service, handler)

    from .pvr_services import (
        PVR_SCHEMAS,
        async_pvr_cancel as perform_pvr_cancel,
        async_pvr_delete_finished as perform_pvr_delete_finished,
        async_pvr_pause_record as perform_pvr_pause_record,
        async_pvr_pause_repeat as perform_pvr_pause_repeat,
        async_pvr_record as perform_pvr_record,
        async_pvr_resume_record as perform_pvr_resume_record,
        async_pvr_resume_repeat as perform_pvr_resume_repeat,
        async_pvr_stop_record as perform_pvr_stop_record,
        async_pvr_stop_repeat as perform_pvr_stop_repeat,
        coordinator_from_hass,
    )

    async def async_pvr_record(call: ServiceCall) -> dict[str, object]:
        return await perform_pvr_record(hass, coordinator_from_hass(hass, call), call)

    async def async_pvr_cancel(call: ServiceCall) -> dict[str, object]:
        return await perform_pvr_cancel(hass, coordinator_from_hass(hass, call), call)

    async def async_pvr_pause_record(call: ServiceCall) -> dict[str, object]:
        return await perform_pvr_pause_record(coordinator_from_hass(hass, call), call)

    async def async_pvr_resume_record(call: ServiceCall) -> dict[str, object]:
        return await perform_pvr_resume_record(coordinator_from_hass(hass, call), call)

    async def async_pvr_stop_record(call: ServiceCall) -> dict[str, object]:
        return await perform_pvr_stop_record(coordinator_from_hass(hass, call), call)

    async def async_pvr_delete_finished(call: ServiceCall) -> dict[str, object]:
        return await perform_pvr_delete_finished(coordinator_from_hass(hass, call), call)

    async def async_pvr_pause_repeat(call: ServiceCall) -> dict[str, object]:
        return await perform_pvr_pause_repeat(coordinator_from_hass(hass, call), call)

    async def async_pvr_resume_repeat(call: ServiceCall) -> dict[str, object]:
        return await perform_pvr_resume_repeat(coordinator_from_hass(hass, call), call)

    async def async_pvr_stop_repeat(call: ServiceCall) -> dict[str, object]:
        return await perform_pvr_stop_repeat(coordinator_from_hass(hass, call), call)

    for service, handler in (
        (SERVICE_RECORD, async_pvr_record),
        (SERVICE_CANCEL, async_pvr_cancel),
        (SERVICE_PAUSE_RECORD, async_pvr_pause_record),
        (SERVICE_RESUME_RECORD, async_pvr_resume_record),
        (SERVICE_STOP_RECORD, async_pvr_stop_record),
        (SERVICE_DELETE_FINISHED, async_pvr_delete_finished),
        (SERVICE_PAUSE_REPEAT, async_pvr_pause_repeat),
        (SERVICE_RESUME_REPEAT, async_pvr_resume_repeat),
        (SERVICE_STOP_REPEAT, async_pvr_stop_repeat),
    ):
        if not hass.services.has_service(DOMAIN, service):
            hass.services.async_register(
                DOMAIN,
                service,
                handler,
                schema=PVR_SCHEMAS[service],
                supports_response=SupportsResponse.OPTIONAL,
            )
