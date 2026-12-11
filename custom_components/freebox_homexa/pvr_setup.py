"""Démarrage du PVR sur la session Freebox déjà ouverte.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .pvr_api import FreeboxPvrClient, TvPvrApi
from .pvr_const import options_map, pvr_enabled
from .pvr_coordinator import PvrCoordinator
from .pvr_guide import async_listen_actions
from .pvr_issues import async_clear_pvr_permission_issue

_LOGGER = logging.getLogger(__name__)


def _tv_api(router: object) -> TvPvrApi | None:
    api = getattr(router, "_api", None)
    tv = getattr(api, "tv", None)
    if isinstance(tv, TvPvrApi):
        return tv
    return None


async def async_setup_pvr(hass: HomeAssistant, entry: ConfigEntry, router: object) -> PvrCoordinator | None:
    """Démarre le PVR si l'option est cochée. N'échoue jamais le reste de Homexa."""
    if not pvr_enabled(options_map(entry)):
        return None
    tv = _tv_api(router)
    if tv is None:
        _LOGGER.warning("PVR : API TV indisponible")
        return None
    coordinator = PvrCoordinator(hass, entry, FreeboxPvrClient(tv))
    try:
        await coordinator.repeats.async_load()
        await coordinator.posters.async_load()
        await coordinator.async_refresh()
    except Exception as err:
        _LOGGER.warning("PVR : démarrage incomplet (%s)", type(err).__name__)
    setattr(router, "pvr", coordinator)
    entry.async_on_unload(async_listen_actions(hass, coordinator.guide))
    return coordinator


async def async_unload_pvr(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Arrête le coordinateur sans fermer la session Freebox partagée."""
    router = getattr(entry, "runtime_data", None)
    coordinator = getattr(router, "pvr", None)
    if isinstance(coordinator, PvrCoordinator):
        shutdown = getattr(coordinator, "async_shutdown", None)
        if callable(shutdown):
            result = shutdown()
            if isinstance(result, Awaitable):
                await result
        setattr(router, "pvr", None)


async def async_remove_pvr(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Oublie la réparation et les règles de cette entrée."""
    async_clear_pvr_permission_issue(hass, entry.entry_id)
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.pvr_repeats").async_remove()
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.pvr_posters").async_remove()
