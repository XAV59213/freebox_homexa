"""Boutons Freebox : box + télécommande et apps Player."""

from __future__ import annotations

from functools import partial
from collections.abc import Iterable

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.button import (
    ButtonEntity,
    ButtonEntityDescription,
)
if TYPE_CHECKING:
    from homeassistant.components.button.const import ButtonDeviceClass
else:
    from homeassistant.components.button import ButtonDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .discovery import DiscoveryCandidate, async_setup_discovery
from .const import DOMAIN, option_remote_code
from .media_player import player_device_info
from .sdk_contracts import CallActions
from .router import FreeboxConfigEntry, FreeboxRouter
from .player_remote import async_send_player_keys, filter_ready_players
from .availability import FreeboxReachableMixin, FreeboxPlayerReachableMixin

from .errors import async_action_errors
from .fxs_ring import async_ring_start, async_ring_stop
from .phone_dect import DECT_RING_DEFAULT_SECONDS, async_dect_start, async_dect_stop, has_dect

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class FreeboxButtonEntityDescription(ButtonEntityDescription):
    async_press: Callable[[FreeboxRouter], Awaitable[object]]


def _mark_calls_as_read(router: FreeboxRouter) -> Awaitable[object]:
    """Keep the callback typed without claiming a decoded SDK result."""
    calls: CallActions = router.call
    return calls.mark_calls_log_as_read()


def _start_fxs_ring(router: FreeboxRouter) -> Awaitable[object]:
    """Sonnerie immédiate, sans durée : l'arrêt reste une action séparée."""
    return async_ring_start(router, None)


def _stop_fxs_ring(router: FreeboxRouter) -> Awaitable[object]:
    return async_ring_stop(router)


def _start_dect_ring(router: FreeboxRouter) -> Awaitable[object]:
    """Sonnerie DECT bornée : 30 s, l'arrêt reste possible avant."""
    return async_dect_start(router, float(DECT_RING_DEFAULT_SECONDS))


def _stop_dect_ring(router: FreeboxRouter) -> Awaitable[object]:
    return async_dect_stop(router)


BUTTON_DESCRIPTIONS: tuple[FreeboxButtonEntityDescription, ...] = (
    FreeboxButtonEntityDescription(
        key="reboot",
        name="Redémarrer Freebox",
        device_class=ButtonDeviceClass.RESTART,
        entity_category=EntityCategory.CONFIG,
        async_press=lambda router: router.reboot(),
    ),
    FreeboxButtonEntityDescription(
        key="mark_calls_as_read",
        name="Marquer les appels comme lus",
        entity_category=EntityCategory.DIAGNOSTIC,
        async_press=_mark_calls_as_read,
    ),
    FreeboxButtonEntityDescription(
        key="start_fxs_ring",
        name="Démarrer la sonnerie FXS",
        async_press=_start_fxs_ring,
    ),
    FreeboxButtonEntityDescription(
        key="stop_fxs_ring",
        name="Arrêter la sonnerie FXS",
        async_press=_stop_fxs_ring,
    ),
)

# Créés seulement quand au moins un combiné DECT est connu. Identifiants stables.
DECT_BUTTON_DESCRIPTIONS: tuple[FreeboxButtonEntityDescription, ...] = (
    FreeboxButtonEntityDescription(
        key="start_dect_ring",
        name="Faire sonner les combinés DECT",
        async_press=_start_dect_ring,
    ),
    FreeboxButtonEntityDescription(
        key="stop_dect_ring",
        name="Arrêter la sonnerie DECT",
        async_press=_stop_dect_ring,
    ),
)

# Touches de la télécommande Free (API remote.send_key).
# enabled=False : pavé numérique et couleurs désactivés par défaut.
PLAYER_REMOTE_BUTTONS: tuple[tuple[str, str, str, bool], ...] = (
    ("home", "Accueil", "mdi:home", True),
    ("back", "Retour", "mdi:arrow-u-left-top", True),
    ("ok", "OK", "mdi:checkbox-blank-circle-outline", True),
    ("up", "Haut", "mdi:chevron-up", True),
    ("down", "Bas", "mdi:chevron-down", True),
    ("left", "Gauche", "mdi:chevron-left", True),
    ("right", "Droite", "mdi:chevron-right", True),
    ("tv", "TV", "mdi:television", True),
    ("mute", "Muet", "mdi:volume-off", True),
    ("vol_inc", "Volume +", "mdi:volume-plus", True),
    ("vol_dec", "Volume -", "mdi:volume-minus", True),
    ("prgm_inc", "Programme +", "mdi:skip-next", True),
    ("prgm_dec", "Programme -", "mdi:skip-previous", True),
    ("play", "Lecture", "mdi:play-pause", True),
    ("info", "Info", "mdi:information-outline", True),
    ("epg", "Guide TV", "mdi:television-guide", True),
    ("list", "Liste", "mdi:format-list-bulleted", True),
    ("red", "Rouge", "mdi:square", False),
    ("green", "Vert", "mdi:square", False),
    ("yellow", "Jaune", "mdi:square", False),
    ("blue", "Bleu", "mdi:square", False),
    ("0", "0", "mdi:numeric-0", False),
    ("1", "1", "mdi:numeric-1", False),
    ("2", "2", "mdi:numeric-2", False),
    ("3", "3", "mdi:numeric-3", False),
    ("4", "4", "mdi:numeric-4", False),
    ("5", "5", "mdi:numeric-5", False),
    ("6", "6", "mdi:numeric-6", False),
    ("7", "7", "mdi:numeric-7", False),
    ("8", "8", "mdi:numeric-8", False),
    ("9", "9", "mdi:numeric-9", False),
)

# Apps ouvertes via POST player/.../control/open (pas besoin du code télécommande).
PLAYER_APP_BUTTONS: tuple[tuple[str, str, str, str, bool], ...] = (
    ("youtube", "YouTube", "mdi:youtube", "https://www.youtube.com", True),
    ("netflix", "Netflix", "mdi:netflix", "https://www.netflix.com", True),
    ("disney", "Disney+", "mdi:star-four-points", "https://www.disneyplus.com", True),
    ("prime", "Prime Video", "mdi:amazon", "https://www.primevideo.com", True),
    ("browser", "Navigateur", "mdi:web", "https://www.google.com", True),
    ("canal", "Canal+", "mdi:ticket-confirmation", "https://www.canalplus.com", False),
    ("max", "Max", "mdi:play-box", "https://play.max.com", False),
    ("appletv", "Apple TV", "mdi:apple", "https://tv.apple.com", False),
)


def _player_api_version(player: dict[str, Any]) -> str:
    text = str(player.get("api_version") or "6").strip().lower()
    if text.startswith("v"):
        text = text[1:]
    major = text.split(".")[0] or "6"
    return f"v{major}"


# Une seule action / mise à jour à la fois vers la Freebox pour cette plateforme.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: FreeboxConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    router: FreeboxRouter = entry.runtime_data
    entities: list[ButtonEntity] = [
        FreeboxButton(router, description) for description in BUTTON_DESCRIPTIONS
    ]

    async_add_entities(entities, True)

    def dect_candidates() -> Iterable[DiscoveryCandidate]:
        if has_dect(router):
            for description in DECT_BUTTON_DESCRIPTIONS:
                yield description.key, partial(FreeboxButton, router, description)

    async_setup_discovery(
        hass, entry, router, [router.signal_sensor_update], dect_candidates, async_add_entities
    )

    router.player_discovery_active = True
    if not router.players_initialized:
        await router.async_update_players()

    def candidates() -> Iterable[DiscoveryCandidate]:
        valid_players, _ = filter_ready_players(router.players, log_skipped=False)
        for player in valid_players:
            for key, name, icon, enabled in PLAYER_REMOTE_BUTTONS:
                yield f"remote:{player['id']}:{key}", partial(
                    FreeboxPlayerRemoteButton, router, player, entry, key, name, icon, enabled)
            for key, name, icon, url, enabled in PLAYER_APP_BUTTONS:
                yield f"app:{player['id']}:{key}", partial(
                    FreeboxPlayerAppButton, router, player, key, name, icon, url, enabled)

    async_setup_discovery(hass, entry, router, [router.signal_players_update], candidates, async_add_entities)


class FreeboxButton(FreeboxReachableMixin, ButtonEntity):
    """Bouton d'action sur le Freebox Server."""

    entity_description: FreeboxButtonEntityDescription
    _attr_has_entity_name = True

    def __init__(
        self, router: FreeboxRouter, description: FreeboxButtonEntityDescription
    ) -> None:
        self.entity_description = replace(description, icon=None)
        self._router = router
        self._attr_device_info = router.device_info
        # unique_id historique construit sur le nom français : inchangé.
        self._attr_unique_id = f"{router.mac} {description.name}"
        self._attr_translation_key = description.key

    @async_action_errors
    async def async_press(self) -> None:
        await self.entity_description.async_press(self._router)


class FreeboxPlayerRemoteButton(FreeboxPlayerReachableMixin, ButtonEntity):
    """Touche de la télécommande réseau du Player."""

    _attr_has_entity_name = True

    def __init__(
        self,
        router: FreeboxRouter,
        player: dict[str, Any],
        entry: ConfigEntry,
        key: str,
        name: str,
        icon: str,
        enabled_by_default: bool,
    ) -> None:
        self._router = router
        self._entry = entry
        self._player_id = player["id"]
        self._initial_player_reachable = player.get("reachable") is not False
        self._key = key
        self._attr_translation_key = f"remote_key_{key}"
        self._attr_unique_id = f"{router.mac}_player_{self._player_id}_key_{key}"
        self._attr_device_info = player_device_info(router, player)
        self._attr_entity_registry_enabled_default = enabled_by_default

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._router.register_player_button(
            self._player_id, getattr(self, "_api_version", "v6")
        ))
        self.async_on_remove(async_dispatcher_connect(
            self.hass, self._router.signal_device_update, self.async_write_ha_state
        ))

    @async_action_errors
    async def async_press(self) -> None:
        remote_code = option_remote_code(self._entry, self._player_id)
        if not remote_code:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="remote_code_missing",
                translation_placeholders={"player": str(self._player_id)},
            )
        failures = await async_send_player_keys(
            self._router, str(remote_code), [self._key], player_id=self._player_id
        )
        if failures:
            raise failures[0][1]


class FreeboxPlayerAppButton(FreeboxPlayerReachableMixin, ButtonEntity):
    """Ouvre une app / URL sur le Freebox Player."""

    _attr_has_entity_name = True

    def __init__(
        self,
        router: FreeboxRouter,
        player: dict[str, Any],
        key: str,
        name: str,
        icon: str,
        url: str,
        enabled_by_default: bool,
    ) -> None:
        self._router = router
        self._player_id = player["id"]
        self._initial_player_reachable = player.get("reachable") is not False
        self._api_version = _player_api_version(player)
        self._url = url
        self._app_name = name
        self._attr_translation_key = f"player_app_{key}"
        self._attr_unique_id = f"{router.mac}_player_{self._player_id}_app_{key}"
        self._attr_device_info = player_device_info(router, player)
        self._attr_entity_registry_enabled_default = enabled_by_default

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._router.register_player_button(
            self._player_id, getattr(self, "_api_version", "v6")
        ))
        self.async_on_remove(async_dispatcher_connect(
            self.hass, self._router.signal_device_update, self.async_write_ha_state
        ))

    @async_action_errors
    async def async_press(self) -> None:
        path = f"player/{self._player_id}/api/{self._api_version}/control/open"
        await self._router._api.player._access.post(path, {"url": self._url})
