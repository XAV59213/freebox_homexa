"""Constantes pour l'intégration Freebox dans Home Assistant."""

from __future__ import annotations
import enum
import ipaddress
import re
from typing import TYPE_CHECKING, Any
from homeassistant.const import Platform
if TYPE_CHECKING:
    from homeassistant.components.alarm_control_panel.const import AlarmControlPanelState as AlarmControlPanelState
else:
    from homeassistant.components.alarm_control_panel import AlarmControlPanelState  # noqa: F401
from homeassistant.config_entries import ConfigEntry

# Legacy Home sandbox contract, present before 7cf0c60 (2025-02-20).
# Retained for external users of base_class; active platforms do not use it.
DUMMY: bool = False

DOMAIN = "freebox_homexa"
SERVICE_REBOOT = "reboot"
SERVICE_RELOAD = "reload"
SERVICE_REMOTE = "remote"
SERVICE_START_FXS_RING = "start_fxs_ring"
SERVICE_STOP_FXS_RING = "stop_fxs_ring"
SERVICE_START_DECT_RING = "start_dect_ring"
SERVICE_STOP_DECT_RING = "stop_dect_ring"
SERVICE_MARK_VOICEMAIL_READ = "mark_voicemail_read"
SERVICE_DELETE_VOICEMAIL = "delete_voicemail"
SERVICE_PLAY_VOICEMAIL = "play_voicemail"
SERVICE_RECORD = "record"
SERVICE_CANCEL = "cancel"
SERVICE_PAUSE_RECORD = "pause_record"
SERVICE_RESUME_RECORD = "resume_record"
SERVICE_STOP_RECORD = "stop_record"
SERVICE_DELETE_FINISHED = "delete_finished"
SERVICE_PAUSE_REPEAT = "pause_repeat"
SERVICE_RESUME_REPEAT = "resume_repeat"
SERVICE_STOP_REPEAT = "stop_repeat"

VALUE_NOT_SET = -1
DEFAULT_DEVICE_NAME = "Unknown device"
REPEATER_MODEL = "F-RP01A"

VERSION = "28.8.127"
URL_BASE = "/freebox_homexa"
CARD_FILENAME = "freebox-homexa-card.js"
STATIC_CARD_PATH = f"{URL_BASE}/{CARD_FILENAME}"
CALLS_CARD_FILENAME = "homexa-calls-card.js"
PHONE_CARD_FILENAME = "homexa-phone-card.js"
SERVER_CARD_FILENAME = "freebox-server-card.js"
PVR_CARD_FILENAME = "homexa-pvr-card.js"
# Panneau latéral Home Assistant (barre de gauche), désactivé par défaut.
PANEL_FILENAME = "freebox-homexa-panel.js"
PANEL_URL_PATH = "freebox-homexa"
PANEL_COMPONENT_NAME = "freebox-homexa-panel"
PANEL_ICON = "mdi:router-wireless"
CONF_PANEL_ENABLED = "panel_enabled"
DEFAULT_PANEL_ENABLED = False
CONF_PANEL_TITLE = "panel_title"
DEFAULT_PANEL_TITLE = "Freebox Homexa"
CONF_PANEL_ADMIN_ONLY = "panel_admin_only"
DEFAULT_PANEL_ADMIN_ONLY = False

# Options (Paramètres → Intégration → Configurer)
CONF_TRACK_LAN_CLIENTS = "track_lan_clients"
CONF_CREATE_WIFI_SENSORS = "create_wifi_sensors"
CONF_CREATE_LAN_DEVICES = "create_lan_devices"
CONF_HOME_POLL_INTERVAL = "home_poll_interval"
CONF_REMOTE_CODE = "remote_code"
CONF_REMOTE_CODES = "remote_codes"
CONF_PLAYER_HOST = "player_host"
CONF_PLAYER_HOSTS = "player_hosts"
CONF_EVENT_INCLUDE_NUMBER = "event_include_number"
CONF_VOICEMAIL_PLAYER_ENABLED = "voicemail_player_enabled"

# freebox-api ouvre toujours https://hôte:port. 443 en local ; un domaine
# distant utilise le https_port publié par /api_version.
DEFAULT_PORT = 443

DEFAULT_TRACK_LAN_CLIENTS = True
DEFAULT_CREATE_WIFI_SENSORS = True
# Désactivé par défaut (nouvelles installations) : Home Assistant demande qu'un
# device_tracker ne crée pas d'appareil ; les entrées existantes gardent True
# (migration 1.2 dans __init__.async_migrate_entry).
DEFAULT_CREATE_LAN_DEVICES = False
DEFAULT_HOME_POLL_INTERVAL = 15
DEFAULT_EVENT_INCLUDE_NUMBER = False
DEFAULT_VOICEMAIL_PLAYER_ENABLED = True
HOME_POLL_INTERVAL_OPTIONS = [5, 10, 15, 20, 25, 30]

# Must stay stable. freebox-api requests a new pairing if this dict differs
# from the saved token file (app_version / hostname used to change every restart).
APP_DESC = {
    "app_id": "hass",
    "app_name": "Home Assistant",
    "app_version": "28.8",
    "device_name": "Home Assistant",
}
API_VERSION = "v6"

PLATFORMS = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CALENDAR,
    Platform.CAMERA,
    Platform.COVER,
    Platform.DEVICE_TRACKER,
    Platform.MEDIA_PLAYER,
    Platform.REMOTE,
    Platform.SENSOR,
    Platform.SWITCH,
]

STORAGE_KEY = DOMAIN
STORAGE_VERSION = 1

ATTR_MODEL = "model"
ATTR_DETECTION = "detection"

CONNECTION_SENSORS_KEYS = {"rate_down", "rate_up"}

DEVICE_ICONS = {
    "freebox_delta": "mdi:television-guide",
    "freebox_hd": "mdi:television-guide",
    "freebox_mini": "mdi:television-guide",
    "freebox_player": "mdi:television-guide",
    "freebox_wifi": "mdi:wifi-sync",
    "ip_camera": "mdi:cctv",
    "ip_phone": "mdi:phone-voip",
    "laptop": "mdi:laptop",
    "multimedia_device": "mdi:play-network",
    "nas": "mdi:nas",
    "networking_device": "mdi:wifi-sync",
    "printer": "mdi:printer",
    "router": "mdi:router-wireless",
    "smartphone": "mdi:cellphone",
    "tablet": "mdi:tablet",
    "television": "mdi:television",
    "vg_console": "mdi:gamepad-variant",
    "workstation": "mdi:desktop-tower-monitor",
}


class FreeboxHomeCategory(enum.StrEnum):
    ALARM = "alarm"
    CAMERA = "camera"
    DWS = "dws"
    IOHOME = "iohome"
    KFB = "kfb"
    OPENER = "opener"
    PIR = "pir"
    RTS = "rts"
    BASIC_SHUTTER = "basic_shutter"
    SHUTTER = "shutter"


CATEGORY_TO_MODEL = {
    FreeboxHomeCategory.PIR: "F-HAPIR01A",
    FreeboxHomeCategory.CAMERA: "F-HACAM01A",
    FreeboxHomeCategory.DWS: "F-HADWS01A",
    FreeboxHomeCategory.KFB: "F-HAKFB01A",
    FreeboxHomeCategory.ALARM: "F-MSEC07A",
    FreeboxHomeCategory.RTS: "RTS",
    FreeboxHomeCategory.IOHOME: "IOHome",
    FreeboxHomeCategory.SHUTTER: "Volet roulant",
    FreeboxHomeCategory.BASIC_SHUTTER: "Volet roulant basic",
    FreeboxHomeCategory.OPENER: "Ouvrant,Porte",
}

HOME_COMPATIBLE_CATEGORIES = [
    FreeboxHomeCategory.ALARM,
    FreeboxHomeCategory.CAMERA,
    FreeboxHomeCategory.DWS,
    FreeboxHomeCategory.IOHOME,
    FreeboxHomeCategory.KFB,
    FreeboxHomeCategory.PIR,
    FreeboxHomeCategory.RTS,
    FreeboxHomeCategory.OPENER,
    FreeboxHomeCategory.SHUTTER,
    FreeboxHomeCategory.BASIC_SHUTTER,
]


def normalize_api_port(port: object) -> int:
    """Port HTTPS de l'API. L'ancien défaut HTTP 80 devient 443."""
    if isinstance(port, bool) or not isinstance(port, (int, str)):
        return DEFAULT_PORT
    if isinstance(port, str):
        stripped = port.strip()
        if not stripped:
            return DEFAULT_PORT
        try:
            value = int(stripped)
        except ValueError:
            return DEFAULT_PORT
    else:
        value = port
    if value == 80:
        return DEFAULT_PORT
    return value


def option_enabled(entry: ConfigEntry, key: str, default: bool = True) -> bool:
    """Lit une option booléenne de la config entry."""
    return bool(entry.options.get(key, default))


def option_home_poll_interval(entry: ConfigEntry) -> int:
    """Intervalle du poll Home (PIR, contacts, alarme, volets), en secondes."""
    try:
        value = int(entry.options.get(CONF_HOME_POLL_INTERVAL, DEFAULT_HOME_POLL_INTERVAL))
    except (TypeError, ValueError):
        return DEFAULT_HOME_POLL_INTERVAL
    if value in HOME_POLL_INTERVAL_OPTIONS:
        return value
    return DEFAULT_HOME_POLL_INTERVAL


def _clean_remote_code(raw: Any) -> str | None:
    if raw is None:
        return None
    code = str(raw).strip()
    return code or None


def remote_code_field(player_id: Any) -> str:
    """Clé d'option pour le code d'un Player."""
    return f"{CONF_REMOTE_CODE}_{player_id}"


def option_remote_code(entry: ConfigEntry, player_id: Any | None = None) -> str | None:
    """Code télécommande réseau : d'abord celui du Player, sinon le code commun."""
    if player_id is not None:
        codes = entry.options.get(CONF_REMOTE_CODES)
        if isinstance(codes, dict):
            found = _clean_remote_code(codes.get(str(player_id)) or codes.get(player_id))
            if found:
                return found
        found = _clean_remote_code(entry.options.get(remote_code_field(player_id)))
        if found:
            return found
    found = _clean_remote_code(entry.options.get(CONF_REMOTE_CODE))
    if found:
        return found
    return _clean_remote_code(entry.data.get(CONF_REMOTE_CODE))


_PLAYER_HOST_LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")


def player_host_field(player_id: int | str) -> str:
    """Clé d'option pour l'adresse d'un Player."""
    return f"{CONF_PLAYER_HOST}_{player_id}"


def normalize_player_host(value: object) -> str:
    """Adresse IP ou nom d'hôte, sans schéma ni chemin. Chaîne vide = non défini.

    Le message d'erreur ne reprend pas la valeur saisie.
    """
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, str):
        raise ValueError("invalid player host")
    host = value.strip()
    if not host:
        return ""
    if not _is_player_host(host):
        raise ValueError("invalid player host")
    return host


def _is_player_host(host: str) -> bool:
    if len(host) > 253 or any(char.isspace() for char in host):
        return False
    if host.startswith("[") and host.endswith("]"):
        inner = host[1:-1]
        if not inner or "%" in inner:
            return False
        try:
            ipaddress.IPv6Address(inner)
        except ValueError:
            return False
        return True
    if any(sep in host for sep in ("/", "\\", "?", "#", "@", ":")) or "://" in host:
        return False
    if host.startswith(".") or host.endswith("."):
        return False
    labels = host.split(".")
    if any(_PLAYER_HOST_LABEL.fullmatch(label) is None for label in labels):
        return False
    if all(label.isdigit() for label in labels):
        try:
            ipaddress.IPv4Address(host)
        except ValueError:
            return False
    return True


def _stored_player_host(raw: object) -> str | None:
    try:
        host = normalize_player_host(raw)
    except ValueError:
        return None
    return host or None


def _player_host_from_map(raw: object, player_id: int | str) -> str | None:
    if not isinstance(raw, dict):
        return None
    found = _stored_player_host(raw.get(str(player_id)))
    if found or isinstance(player_id, str):
        return found
    return _stored_player_host(raw.get(player_id))


def option_player_host(entry: ConfigEntry, player_id: int | str | None = None) -> str | None:
    """Adresse du Player : d'abord la sienne, sinon l'adresse commune. Vide = défaut .local."""
    if player_id is not None and not isinstance(player_id, bool) and isinstance(player_id, (int, str)):
        found = _player_host_from_map(entry.options.get(CONF_PLAYER_HOSTS), player_id)
        if found:
            return found
        found = _stored_player_host(entry.options.get(player_host_field(player_id)))
        if found:
            return found
    return _stored_player_host(entry.options.get(CONF_PLAYER_HOST))
