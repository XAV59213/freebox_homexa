"""Support pour les caméras Freebox dans Home Assistant."""
# DESCRIPTION: Gestion des caméras Freebox avec streaming et détection de mouvement
# OBJECTIF: Intégrer les flux vidéo et la gestion de la détection de mouvement des caméras Freebox

from __future__ import annotations
from urllib.parse import quote
from aiohttp import web
from homeassistant.components.camera import Camera

import logging
from typing import Any

from homeassistant.components.camera.const import CameraEntityFeature
from homeassistant.components.ffmpeg import CONF_EXTRA_ARGUMENTS, CONF_INPUT
from homeassistant.components.ffmpeg.camera import (
    DEFAULT_ARGUMENTS,
    FFmpegCamera,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_platform
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ATTR_DETECTION, FreeboxHomeCategory
from .entity import FreeboxHomeEntity
from .errors import is_shutdown_error, poll_log_level
from .router import FreeboxConfigEntry, FreeboxRouter

from .errors import async_action_errors

_LOGGER = logging.getLogger(__name__)

# SECTION: Configuration des entités
# Une seule action / mise à jour à la fois vers la Freebox pour cette plateforme.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: FreeboxConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Configure les entités de caméras Freebox.

    Initialise la détection automatique des nouvelles caméras et les ajoute à Home Assistant.

    Args:
        hass: Instance de Home Assistant.
        entry: Entrée de configuration pour l'intégration Freebox.
        async_add_entities: Fonction pour ajouter des entités à Home Assistant.
    """
    router: FreeboxRouter = entry.runtime_data
    tracked: set[str] = set()

    @callback
    def update_callback() -> None:
        """Callback pour ajouter de nouvelles caméras détectées."""
        add_entities(hass, router, async_add_entities, tracked)

    # Écoute les nouveaux appareils domestiques et déclenche la mise à jour
    entry.async_on_unload(
        async_dispatcher_connect(hass, router.signal_home_device_new, update_callback)
    )
    update_callback()
    from .tv_stream import tv_ha_playback_enabled

    if tv_ha_playback_enabled(entry.options):
        async_add_entities([FreeboxTvPlaybackCamera(hass, entry.entry_id)])

    # Récupération de la plateforme actuelle pour les services
    entity_platform.async_get_current_platform()

# SECTION: Fonction utilitaire pour ajouter des entités
@callback
def add_entities(
    hass: HomeAssistant,
    router: FreeboxRouter,
    async_add_entities: AddEntitiesCallback,
    tracked: set[str],
) -> None:
    """Ajoute de nouvelles entités de caméras à partir des données du routeur.

    Args:
        hass: Instance de Home Assistant.
        router: Routeur Freebox.
        async_add_entities: Fonction pour ajouter des entités.
        tracked: Ensemble des identifiants de caméras déjà suivis.
    """
    new_tracked: list[FreeboxCamera] = []

    for nodeid, node in router.home_devices.items():
        if (node["category"] != FreeboxHomeCategory.CAMERA) or (nodeid in tracked):
            continue
        new_tracked.append(FreeboxCamera(hass, router, node))
        tracked.add(nodeid)
        _LOGGER.debug("Caméra %s ajoutée pour %s", node['label'], router.name)

    if new_tracked:
        async_add_entities(new_tracked, True)

# SECTION: Classe de la caméra Freebox
class FreeboxCamera(FreeboxHomeEntity, Camera):
    """Représentation d'une caméra Freebox dans Home Assistant.

    Compose le transport FFmpeg public ; le nom relatif Home reste optionnel.
    """

    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(
        self, hass: HomeAssistant, router: FreeboxRouter, node: dict[str, Any]
    ) -> None:
        """Initialise une caméra Freebox.

        Args:
            hass: Instance de Home Assistant.
            router: Routeur Freebox gérant cette entité.
            node: Données de la caméra Freebox.
        """
        super().__init__(hass, router, node)

        # Gestion du mot de passe avec caractères spéciaux
        pathpass = node["props"]["Pass"]
        path = node["props"]["Stream"].replace(pathpass, quote(pathpass, safe=''))

        # Configuration pour FFmpegCamera
        device_info = {
            CONF_NAME: node["label"].strip(),
            CONF_INPUT: str(path),
            CONF_EXTRA_ARGUMENTS: DEFAULT_ARGUMENTS,
        }
        Camera.__init__(self)
        # The helper is a transport delegate only, never a second registered
        # entity. Its required source name must not become the Home entity name.
        self._ffmpeg = FFmpegCamera(hass, device_info)
        self._ffmpeg.hass = hass
        self._input = str(path)

        # Fonctionnalités supportées
        self._supported_features = (
            CameraEntityFeature.ON_OFF | CameraEntityFeature.STREAM
        )

        # Commande pour la détection de mouvement
        self._command_motion_detection = self.get_command_id(
            node["type"]["endpoints"], "slot", ATTR_DETECTION
        )

        # Attributs d'état supplémentaires
        self._video_available: bool | None = None
        self._video_observer_active = False
        self._video_observer_removed = False
        self._attr_extra_state_attributes = {"video_available": None}
        self.update_node(node)
        _LOGGER.debug("Caméra %s initialisée avec succès", self._name)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._video_observer_active = True
        self._video_observer_removed = False
        self.async_on_remove(self._stop_video_observer)

    def _stop_video_observer(self) -> None:
        self._video_observer_active = False
        self._video_observer_removed = True

    def _observe_video(self, available: bool) -> None:
        if self._video_observer_removed or self._router.closing:
            return
        self._video_available = available
        self._attr_extra_state_attributes["video_available"] = available
        self._router.note_source(("camera_image", self._id), available, "Image caméra")
        if self._video_observer_active:
            self.async_write_ha_state()

    async def async_camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        """Observe the public delegated image contract, without retries or a new poll."""
        try:
            image = await self._ffmpeg.async_camera_image(width, height)
        except Exception:
            self._observe_video(False)
            raise
        self._observe_video(bool(image))
        return image

    async def stream_source(self) -> str:
        """Preserve the public FFmpeg source contract, without another poll."""
        return await self._ffmpeg.stream_source()

    async def handle_async_mjpeg_stream(self, request: web.Request) -> web.StreamResponse:
        """Delegate HTTP streaming and its upstream cleanup unchanged."""
        return await self._ffmpeg.handle_async_mjpeg_stream(request)

    @async_action_errors
    async def async_enable_motion_detection(self) -> None:
        """Active la détection de mouvement sur la caméra.

        Envoie la commande pour activer la détection via l'API Freebox.
        """
        await self.async_execute_home_command(self._command_motion_detection, True)
        self._attr_motion_detection_enabled = True

    @async_action_errors
    async def async_disable_motion_detection(self) -> None:
        """Désactive la détection de mouvement sur la caméra.

        Envoie la commande pour désactiver la détection via l'API Freebox.
        """
        await self.async_execute_home_command(self._command_motion_detection, False)
        self._attr_motion_detection_enabled = False

    async def async_update_signal(self) -> None:
        """Met à jour les données de la caméra à partir du routeur Freebox.

        Récupère les dernières informations et met à jour l'état dans Home Assistant.
        """
        try:
            node = self._router.home_devices.get(self._id)
            if node is None:
                self._router.note_source(("home_node", self._id), False, "Appareil Home")
                self._attr_available = False
                self.async_write_ha_state()
                return
            self._attr_available = True
            self._node = node
            self.update_node(node)
            self._router.note_source(("camera", self._id), True, "Source caméra Home")
            self.async_write_ha_state()
            _LOGGER.debug("Caméra %s mise à jour avec succès", self._name)
        except Exception as err:  # noqa: BLE001
            if is_shutdown_error(err, self._router):
                _LOGGER.debug("Mise à jour de la caméra %s interrompue (rechargement) : %s", self._id, err)
                return
            self._attr_available = False
            self._router.note_source(("camera", self._id), False, "Source caméra Home")
            self.async_write_ha_state()
            _LOGGER.debug("Mise à jour caméra impossible (%s)", type(err).__name__)

    def update_node(self, node: dict[str, Any]) -> None:
        """Met à jour les paramètres de la caméra à partir des données du nœud.

        Args:
            node: Données mises à jour de la caméra.
        """
        self._name = node["label"].strip()

        # Mise à jour du statut de streaming
        self._attr_is_streaming = node["status"] == "active"

        # Mise à jour des attributs d'état supplémentaires
        for endpoint in filter(lambda x: x["ep_type"] == "signal", node["show_endpoints"]):
            self._attr_extra_state_attributes[endpoint["name"]] = endpoint["value"]

        self._attr_extra_state_attributes["video_available"] = self._video_available

        # Mise à jour de l'état de la détection de mouvement
        self._attr_motion_detection_enabled = self._attr_extra_state_attributes.get(ATTR_DETECTION, False)


class FreeboxTvPlaybackCamera(Camera):
    """Caméra masquée : source RTSP TV pour le lecteur WebRTC go2rtc."""

    _attr_has_entity_name = True
    _attr_name = "TV Home Assistant"
    _attr_should_poll = False
    _attr_supported_features = CameraEntityFeature.STREAM
    _attr_entity_registry_visible_default = False

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        super().__init__()
        self.hass = hass
        self._entry_id = entry_id
        self._attr_unique_id = f"{entry_id}_tv_ha_playback"
        self._source: str | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        from .tv_stream import register_tv_playback_camera

        register_tv_playback_camera(self.hass, self._entry_id, self)

    async def async_will_remove_from_hass(self) -> None:
        from .tv_stream import unregister_tv_playback_camera

        unregister_tv_playback_camera(self.hass, self._entry_id, self)
        await super().async_will_remove_from_hass()

    def set_stream_source(self, source: str | None) -> None:
        self._source = source

    async def stream_source(self) -> str | None:
        return self._source
