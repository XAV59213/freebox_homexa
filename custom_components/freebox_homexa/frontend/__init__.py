"""Register the Lovelace Homexa card and the optional sidebar panel."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

import hashlib
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from aiohttp import web

from homeassistant.components import frontend, panel_custom
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.config_entries import ConfigEntry
if TYPE_CHECKING:
    from homeassistant.helpers.http import HomeAssistantView
    from homeassistant.components.http.server import StaticPathConfig
else:
    # Keep the established public re-exports for older supported HA releases.
    from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from ..const import (
    CALLS_CARD_FILENAME,
    CARD_FILENAME,
    CONF_PANEL_ADMIN_ONLY,
    CONF_PANEL_ENABLED,
    CONF_PANEL_TITLE,
    DEFAULT_PANEL_ADMIN_ONLY,
    DEFAULT_PANEL_ENABLED,
    DEFAULT_PANEL_TITLE,
    DOMAIN,
    PANEL_COMPONENT_NAME,
    PANEL_FILENAME,
    PANEL_ICON,
    PANEL_URL_PATH,
    PHONE_CARD_FILENAME,
    SERVER_CARD_FILENAME,
    STATIC_CARD_PATH,
    PVR_CARD_FILENAME,
    URL_BASE,
    VERSION,
)
from ..tnt_const import TNT_CARD_FILENAME

_LOGGER = logging.getLogger(__name__)

_MAX_RESOURCE_RETRIES = 12
_RETRY_SECONDS = 5


def _lovelace_data(hass: HomeAssistant) -> Any:
    return hass.data.get("lovelace")


def _resources(lovelace: Any) -> Any:
    if lovelace is None:
        return None
    if isinstance(lovelace, dict):
        return lovelace.get("resources")
    return getattr(lovelace, "resources", None)


def _path_only(url: object) -> str:
    return str(url).split("?", 1)[0]


class HomexaCardView(HomeAssistantView):
    """Always serve the card JS from the integration package."""

    url = STATIC_CARD_PATH
    name = "api:freebox_homexa:card"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        path = Path(__file__).parent / CARD_FILENAME
        body = await request.app["hass"].async_add_executor_job(path.read_text, "utf-8")
        return web.Response(
            text=body,
            content_type="text/javascript",
            headers={"Cache-Control": "no-cache"},
        )


class JSModuleRegistration:
    """Serve and register the Freebox Homexa Lovelace card."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._retries = 0
        self._started_listen = False

    async def async_register(self) -> None:
        await self._async_register_path()
        try:
            self.hass.http.register_view(HomexaCardView())
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Vue HTTP de la carte déjà enregistrée")

        add_extra_js_url(self.hass, f"{STATIC_CARD_PATH}?v={VERSION}")
        # Carte « Homexa TNT » : servie depuis ce dossier via le chemin statique
        # URL_BASE (aucune copie dans www, aucun /local/, aucun CDN). Chargée
        # avec add_extra_js_url uniquement : aucune ressource Lovelace créée,
        # et celles des autres intégrations ne sont jamais lues ni modifiées.
        # Carte « Enregistrements » : même chemin statique, sans ressource Lovelace.
        # Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
        add_extra_js_url(self.hass, f"{URL_BASE}/{PVR_CARD_FILENAME}?v={VERSION}")
        add_extra_js_url(self.hass, f"{URL_BASE}/{TNT_CARD_FILENAME}?v={VERSION}")
        # Carte « Homexa Appels » (journal téléphonique), même mécanisme.
        add_extra_js_url(self.hass, f"{URL_BASE}/{CALLS_CARD_FILENAME}?v={VERSION}")
        # Carte « Homexa Téléphone » : chemin statique + module, sans ressource Lovelace.
        add_extra_js_url(self.hass, f"{URL_BASE}/{PHONE_CARD_FILENAME}?v={VERSION}")
        # Carte « Freebox Server » : même chemin statique, même cache-buster, aucune
        # ressource Lovelace créée ni modifiée.
        add_extra_js_url(self.hass, f"{URL_BASE}/{SERVER_CARD_FILENAME}?v={VERSION}")

        if self.hass.is_running:
            await self._async_register_lovelace_resources()
        elif not self._started_listen:
            self._started_listen = True

            @callback
            def _schedule_started(_event: Event) -> None:
                self.hass.async_create_task(self._async_register_lovelace_resources())

            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _schedule_started)

    async def _async_register_path(self) -> None:
        try:
            await self.hass.http.async_register_static_paths(
                [StaticPathConfig(URL_BASE, str(Path(__file__).parent), False)]
            )
        except RuntimeError:
            _LOGGER.debug("Chemin statique déjà enregistré : %s", URL_BASE)

    async def _async_register_lovelace_resources(self) -> None:
        resources = _resources(_lovelace_data(self.hass))
        if resources is None:
            self._schedule_retry("ressources Lovelace indisponibles")
            return

        load = getattr(resources, "async_load", None)
        if callable(load) and not getattr(resources, "loaded", False):
            try:
                await load()
            except Exception:  # noqa: BLE001
                self._schedule_retry("async_load failed")
                return

        try:
            items = list(resources.async_items())
        except Exception:  # noqa: BLE001
            self._schedule_retry("async_items failed")
            return

        try:
            await self._async_sync_modules(resources, items)
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Échec d'enregistrement de la carte Lovelace")
            self._schedule_retry("create/update failed")

    def _schedule_retry(self, reason: str) -> None:
        if self._retries >= _MAX_RESOURCE_RETRIES:
            _LOGGER.warning(
                "Carte Lovelace non enregistrée après %s essais (%s). "
                "Ajoute %s en module JavaScript : Paramètres → Tableaux de bord → Ressources",
                _MAX_RESOURCE_RETRIES,
                reason,
                f"{STATIC_CARD_PATH}?v={VERSION}",
            )
            return
        self._retries += 1
        async_call_later(self.hass, _RETRY_SECONDS, self._retry_resources)

    async def _retry_resources(self, _now: Any) -> None:
        await self._async_register_lovelace_resources()

    async def _async_sync_modules(self, resources: Any, items: Iterable[Mapping[str, object]]) -> None:
        wanted = {STATIC_CARD_PATH}
        versioned_static = f"{STATIC_CARD_PATH}?v={VERSION}"
        matching = [item for item in items if _path_only(item.get("url", "")) in wanted]

        if matching:
            for resource in matching:
                path = _path_only(resource.get("url", ""))
                versioned = f"{path}?v={VERSION}"
                if resource.get("url") != versioned:
                    await resources.async_update_item(
                        resource["id"],
                        {"res_type": "module", "url": versioned},
                    )
            return

        await resources.async_create_item({"res_type": "module", "url": versioned_static})
        _LOGGER.info("Carte Lovelace Homexa enregistrée : %s", versioned_static)


def _option_bool(entry: ConfigEntry, key: str, default: bool) -> bool:
    """Lit une option booléenne du panneau. Absente = défaut (opt-in)."""
    raw = entry.options.get(key, default)
    return raw is True if isinstance(raw, bool) else default


def _option_title(entry: ConfigEntry) -> str:
    raw = entry.options.get(CONF_PANEL_TITLE, DEFAULT_PANEL_TITLE)
    if not isinstance(raw, str):
        return DEFAULT_PANEL_TITLE
    cleaned = raw.strip()
    return cleaned or DEFAULT_PANEL_TITLE


async def _ensure_static_path(hass: HomeAssistant) -> None:
    """Sert le dossier frontend, y compris si l'enregistrement des cartes a été sauté."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("_panel_static_registered") or getattr(hass, "http", None) is None:
        return
    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(URL_BASE, str(Path(__file__).parent), False)]
        )
    except RuntimeError:
        _LOGGER.debug("Chemin statique déjà enregistré : %s", URL_BASE)
    domain_data["_panel_static_registered"] = True


async def panel_version(hass: HomeAssistant) -> str:
    """Version de l'intégration plus empreinte du JS du panneau."""
    path = Path(__file__).parent / PANEL_FILENAME
    try:
        content = await hass.async_add_executor_job(path.read_bytes)
    except OSError:
        return VERSION
    return f"{VERSION}-{hashlib.sha256(content).hexdigest()[:8]}"


def async_unregister_panel(hass: HomeAssistant) -> None:
    """Retire le panneau latéral s'il a été enregistré par cette intégration."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if not domain_data.get("_panel_registered"):
        return
    frontend.async_remove_panel(hass, PANEL_URL_PATH)
    domain_data["_panel_registered"] = False
    domain_data.pop("_panel_config", None)


async def async_register_panel(
    hass: HomeAssistant,
    *,
    enabled: bool = DEFAULT_PANEL_ENABLED,
    title: str = DEFAULT_PANEL_TITLE,
    require_admin: bool = DEFAULT_PANEL_ADMIN_ONLY,
) -> bool:
    """Enregistre ou retire le panneau latéral selon les options."""
    if not enabled:
        async_unregister_panel(hass)
        return False
    if getattr(hass, "http", None) is None:
        return False
    await _ensure_static_path(hass)
    clean_title = str(title or DEFAULT_PANEL_TITLE).strip() or DEFAULT_PANEL_TITLE
    ver = await panel_version(hass)
    desired = (clean_title, bool(require_admin), ver)
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("_panel_registered"):
        if domain_data.get("_panel_config") == desired:
            return True
        frontend.async_remove_panel(hass, PANEL_URL_PATH)
        domain_data["_panel_registered"] = False
    try:
        await panel_custom.async_register_panel(
            hass,
            webcomponent_name=PANEL_COMPONENT_NAME,
            frontend_url_path=PANEL_URL_PATH,
            sidebar_title=clean_title,
            sidebar_icon=PANEL_ICON,
            module_url=f"{URL_BASE}/{PANEL_FILENAME}?v={ver}",
            require_admin=bool(require_admin),
            embed_iframe=False,
            config={},
        )
    except ValueError:
        _LOGGER.warning("Impossible d'enregistrer le panneau latéral /%s", PANEL_URL_PATH)
        return False
    domain_data["_panel_registered"] = True
    domain_data["_panel_config"] = desired
    return True


async def async_sync_panel(
    hass: HomeAssistant,
    *,
    excluding_entry_id: str | None = None,
    including_entry: ConfigEntry | None = None,
) -> None:
    """Synchronise le panneau unique avec les entrées Homexa chargées.

    `including_entry` : entrée en cours de setup, pas encore renvoyée par
    `async_loaded_entries` (sinon le panneau serait retiré au démarrage).
    Le panneau est affiché si au moins une entrée chargée a panel_enabled.
    Titre et admin_only viennent de la première entrée activée.
    """
    loaded = list(hass.config_entries.async_loaded_entries(DOMAIN))
    if including_entry is not None and all(
        item.entry_id != including_entry.entry_id for item in loaded
    ):
        loaded.append(including_entry)
    remaining = [item for item in loaded if item.entry_id != excluding_entry_id]
    enabled_entries = [
        item for item in remaining if _option_bool(item, CONF_PANEL_ENABLED, DEFAULT_PANEL_ENABLED)
    ]
    if not enabled_entries:
        async_unregister_panel(hass)
        return
    primary = enabled_entries[0]
    await async_register_panel(
        hass,
        enabled=True,
        title=_option_title(primary),
        require_admin=_option_bool(primary, CONF_PANEL_ADMIN_ONLY, DEFAULT_PANEL_ADMIN_ONLY),
    )
