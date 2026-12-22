"""Flux de configuration pour l'intégration Freebox Homexa."""

import json
import logging
from contextlib import suppress
from pathlib import Path
from typing import Any, NotRequired, TypedDict, TypeVar
from collections.abc import Callable, Mapping

import aiohttp
import voluptuous as vol
from freebox_api.exceptions import (
    AuthorizationError,
    HttpRequestError,
    InsufficientPermissionsError,
    InvalidTokenError,
)
from homeassistant.config_entries import (
    SOURCE_IGNORE,
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import selector
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from homeassistant.helpers.storage import Store

from .const import (
    CONF_CREATE_LAN_DEVICES,
    CONF_CREATE_WIFI_SENSORS,
    CONF_EVENT_INCLUDE_NUMBER,
    CONF_HOME_POLL_INTERVAL,
    CONF_PANEL_ADMIN_ONLY,
    CONF_PANEL_ENABLED,
    CONF_PANEL_TITLE,
    CONF_PLAYER_HOST,
    CONF_PLAYER_HOSTS,
    CONF_REMOTE_CODE,
    CONF_REMOTE_CODES,
    CONF_TRACK_LAN_CLIENTS,
    CONF_VOICEMAIL_PLAYER_ENABLED,
    DEFAULT_CREATE_LAN_DEVICES,
    DEFAULT_CREATE_WIFI_SENSORS,
    DEFAULT_HOME_POLL_INTERVAL,
    DEFAULT_PANEL_ADMIN_ONLY,
    DEFAULT_PANEL_ENABLED,
    DEFAULT_PANEL_TITLE,
    DEFAULT_PORT,
    DEFAULT_TRACK_LAN_CLIENTS,
    DOMAIN,
    HOME_POLL_INTERVAL_OPTIONS,
    STORAGE_VERSION,
    normalize_api_port,
    normalize_player_host,
    player_host_field,
    remote_code_field,
)
from .device_groups import (
    CONF_DEVICE_GROUP_OVERRIDES,
    CONF_DEVICE_TYPE_OVERRIDES,
    CONF_REPEATER_MERGES,
    GROUP_AUTO,
    LAN_TYPE_NAMES,
    group_choices,
    group_label,
    migrate_overrides,
    migrate_repeater_merges,
    migrate_type_overrides,
    repeater_registry_devices,
    type_choices,
)
from .router import get_api, get_hosts_list_if_supported, resolve_token_file
from .sdk_contracts import SystemConfiguration
from .tnt_const import (
    CONF_ANNOUNCE_VOLUME,
    CONF_MEDIA_PLAYER_TARGETS,
    CONF_NOTIFY_TARGET,
    CONF_REMINDER_PROFILES,
    CONF_TMDB_API_KEY,
    CONF_TV_HA_PLAYBACK,
    CONF_TNT_CHANNELS,
    CONF_TNT_CHANNELS_BELGIQUE,
    CONF_TNT_CHANNELS_FRANCE,
    CONF_TTS_ENGINE,
    FRANCE_CHANNELS,
    RTBF_CHANNELS,
    selected_channels,
)

_LOGGER = logging.getLogger(__name__)

# HA chooses its validator engine at bootstrap. Build with the class of its
# public platform schema, preserving both the runtime engine and inferred type.
_SchemaT = TypeVar("_SchemaT")

STORAGE_KEY_CONFIG = f"{DOMAIN}_config"

# Clés que freebox-api compare au descripteur avant de relancer un appairage.
_TOKEN_DESC_KEYS = ("app_id", "app_name", "app_version", "device_name")

FREEBOX_ACCOUNTS_URL = "http://mafreebox.freebox.fr/#Fbx.os.app.settings.Accounts"
FREEBOX_API_URL = "http://mafreebox.freebox.fr/api_version"

_PLACEHOLDERS = {
    "accounts_url": FREEBOX_ACCOUNTS_URL,
    "api_url": FREEBOX_API_URL,
}


def is_wrong_tls_version(err: BaseException) -> bool:
    """Vrai si HTTPS a été tenté sur un port qui ne parle pas TLS."""
    seen: set[int] = set()
    pending: list[BaseException] = [err]
    while pending:
        current = pending.pop()
        marker = id(current)
        if marker in seen:
            continue
        seen.add(marker)
        text = str(current).lower()
        if "wrong_version_number" in text or "wrong version number" in text:
            return True
        if current.__cause__ is not None:
            pending.append(current.__cause__)
        if current.__context__ is not None:
            pending.append(current.__context__)
    return False


def _coerce_home_poll_interval(value: Any) -> int:
    try:
        interval = int(value)
    except (TypeError, ValueError):
        return DEFAULT_HOME_POLL_INTERVAL
    if interval in HOME_POLL_INTERVAL_OPTIONS:
        return interval
    return DEFAULT_HOME_POLL_INTERVAL


def _coerce_remote_code(value: Any) -> str:
    return str(value or "").strip()


def _coerce_panel_title(value: object) -> str:
    """Titre du panneau latéral. Vide ou invalide = titre par défaut."""
    if not isinstance(value, str):
        return DEFAULT_PANEL_TITLE
    cleaned = value.strip()
    return cleaned or DEFAULT_PANEL_TITLE


def _player_label(player: dict[str, Any]) -> str:
    name = player.get("device_name") or player.get("name") or f"Player {player.get('id')}"
    return str(name)


def _players_with_id(players: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [player for player in players if player.get("id") is not None]


def _prefill_shared_remote_code(
    defaults: dict[str, Any], players: list[dict[str, Any]]
) -> None:
    """Un seul Player : le code déjà stocké sous ``remote_code_<id>`` préremplit le champ commun."""
    if _coerce_remote_code(defaults.get(CONF_REMOTE_CODE)):
        return
    found = _players_with_id(players)
    if len(found) != 1:
        return
    pid = found[0].get("id")
    raw_codes = defaults.get(CONF_REMOTE_CODES)
    codes = raw_codes if isinstance(raw_codes, dict) else {}
    stored = defaults.get(remote_code_field(pid)) or codes.get(str(pid)) or codes.get(pid)
    cleaned = _coerce_remote_code(stored)
    if cleaned:
        defaults[CONF_REMOTE_CODE] = cleaned


def _form_player_host(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def _invalid_player_host(value: object) -> bool:
    try:
        normalize_player_host(value)
    except ValueError:
        return True
    return False


def _collect_player_host_errors(
    user_input: Mapping[str, object], players: object
) -> dict[str, str]:
    """Erreurs de formulaire pour l'adresse commune et, s'il y a plusieurs Players, chaque id."""
    errors: dict[str, str] = {}
    if _invalid_player_host(user_input.get(CONF_PLAYER_HOST)):
        errors[CONF_PLAYER_HOST] = "invalid_player_host"
    if not isinstance(players, list):
        return errors
    identified: list[int | str] = []
    for player in players:
        if not isinstance(player, dict):
            continue
        pid = player.get("id")
        if isinstance(pid, bool) or not isinstance(pid, (int, str)):
            continue
        identified.append(pid)
    if len(identified) <= 1:
        return errors
    for pid in identified:
        key = player_host_field(pid)
        if _invalid_player_host(user_input.get(key)):
            errors[key] = "invalid_player_host"
    return errors


def _prefill_shared_player_host(defaults: dict[str, object], players: object) -> None:
    """Un seul Player : l'adresse déjà stockée sous ``player_host_<id>`` préremplit le champ commun."""
    if _form_player_host(defaults.get(CONF_PLAYER_HOST)):
        return
    if not isinstance(players, list):
        return
    only: int | str | None = None
    count = 0
    for player in players:
        if not isinstance(player, dict):
            continue
        pid = player.get("id")
        if isinstance(pid, bool) or not isinstance(pid, (int, str)):
            continue
        count += 1
        only = pid
    if count != 1 or only is None:
        return
    raw_hosts = defaults.get(CONF_PLAYER_HOSTS)
    stored: object = defaults.get(player_host_field(only))
    if not _form_player_host(stored) and isinstance(raw_hosts, dict):
        stored = raw_hosts.get(str(only))
        if not _form_player_host(stored) and isinstance(only, int):
            stored = raw_hosts.get(only)
    cleaned = _form_player_host(stored)
    if cleaned:
        defaults[CONF_PLAYER_HOST] = cleaned


def _player_code_lines(players: list[dict[str, Any]]) -> str:
    """Texte neutre : les clés dynamiques n'ont pas de traduction Home Assistant."""
    found = _players_with_id(players)
    if len(found) < 2:
        return ""
    lines: list[str] = []
    for player in found:
        label = _player_label(player)
        pid = player.get("id")
        lines.append(f"{remote_code_field(pid)} — {label}")
        if isinstance(pid, (int, str)) and not isinstance(pid, bool):
            lines.append(f"{player_host_field(pid)} — {label}")
    return "\n".join(lines)


def _options_schema(
    schema_factory: Callable[[object], _SchemaT],
    defaults: dict[str, Any] | None = None,
    players: list[dict[str, Any]] | None = None,
    *,
    player_toggle: bool = False,
    panel_fields: bool = False,
) -> _SchemaT:
    defaults = defaults or {}
    players = players or []
    fields: dict[object, object] = {
        vol.Required(
            CONF_TRACK_LAN_CLIENTS,
            default=defaults.get(CONF_TRACK_LAN_CLIENTS, DEFAULT_TRACK_LAN_CLIENTS),
        ): bool,
        vol.Required(
            CONF_CREATE_WIFI_SENSORS,
            default=defaults.get(CONF_CREATE_WIFI_SENSORS, DEFAULT_CREATE_WIFI_SENSORS),
        ): bool,
        vol.Required(
            CONF_CREATE_LAN_DEVICES,
            default=defaults.get(CONF_CREATE_LAN_DEVICES, DEFAULT_CREATE_LAN_DEVICES),
        ): bool,
        vol.Optional(
            CONF_REMOTE_CODE,
            default=_coerce_remote_code(defaults.get(CONF_REMOTE_CODE)),
        ): str,
        vol.Optional(
            CONF_PLAYER_HOST,
            default=_form_player_host(defaults.get(CONF_PLAYER_HOST)),
        ): str,
        vol.Optional(
            CONF_EVENT_INCLUDE_NUMBER,
            default=bool(defaults.get(CONF_EVENT_INCLUDE_NUMBER, False)),
        ): bool,
    }
    if panel_fields:
        fields[vol.Required(
            CONF_PANEL_ENABLED,
            default=defaults.get(CONF_PANEL_ENABLED, DEFAULT_PANEL_ENABLED) is True,
        )] = bool
        fields[vol.Optional(
            CONF_PANEL_TITLE,
            default=_coerce_panel_title(defaults.get(CONF_PANEL_TITLE)),
        )] = str
        fields[vol.Required(
            CONF_PANEL_ADMIN_ONLY,
            default=defaults.get(CONF_PANEL_ADMIN_ONLY, DEFAULT_PANEL_ADMIN_ONLY) is True,
        )] = bool
    if player_toggle:
        fields[vol.Required(
            CONF_VOICEMAIL_PLAYER_ENABLED,
            default=bool(defaults.get(CONF_VOICEMAIL_PLAYER_ENABLED, True)),
        )] = bool
    raw_codes = defaults.get(CONF_REMOTE_CODES)
    codes = raw_codes if isinstance(raw_codes, dict) else {}
    raw_hosts = defaults.get(CONF_PLAYER_HOSTS)
    hosts = raw_hosts if isinstance(raw_hosts, dict) else {}
    # Un seul Player : le champ commun suffit. Les clés remote_code_<id> et
    # player_host_<id> restent en mémoire et ne sont pas renommées. Plusieurs
    # Players : un champ par id, dont le libellé brut est expliqué par {player_codes}.
    if len(_players_with_id(players)) > 1:
        for player in players:
            pid = player.get("id")
            if pid is None:
                continue
            key = remote_code_field(pid)
            default = _coerce_remote_code(
                defaults.get(key) or codes.get(str(pid)) or codes.get(pid)
            )
            fields[vol.Optional(key, default=default)] = str
            if isinstance(pid, bool) or not isinstance(pid, (int, str)):
                continue
            host_key = player_host_field(pid)
            stored_host: object = hosts.get(str(pid))
            if not isinstance(stored_host, str) and isinstance(pid, int):
                stored_host = hosts.get(pid)
            host_default = _form_player_host(defaults.get(host_key) or stored_host)
            fields[vol.Optional(host_key, default=host_default)] = str
    return schema_factory(fields)


def _options_from_input(
    user_input: dict[str, Any], players: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    players = players or []
    shared = _coerce_remote_code(user_input.get(CONF_REMOTE_CODE))
    shared_host = normalize_player_host(user_input.get(CONF_PLAYER_HOST))
    per_player: dict[str, str] = {}
    per_player_hosts: dict[str, str] = {}
    extra: dict[str, str] = {}
    for player in players:
        pid = player.get("id")
        if pid is None:
            continue
        code = _coerce_remote_code(user_input.get(remote_code_field(pid)))
        if code:
            per_player[str(pid)] = code
            extra[remote_code_field(pid)] = code
        if isinstance(pid, bool) or not isinstance(pid, (int, str)):
            continue
        host = normalize_player_host(user_input.get(player_host_field(pid)))
        if host:
            per_player_hosts[str(pid)] = host
            extra[player_host_field(pid)] = host
    result = {
        CONF_TRACK_LAN_CLIENTS: user_input[CONF_TRACK_LAN_CLIENTS],
        CONF_CREATE_WIFI_SENSORS: user_input[CONF_CREATE_WIFI_SENSORS],
        CONF_CREATE_LAN_DEVICES: user_input[CONF_CREATE_LAN_DEVICES],
        CONF_HOME_POLL_INTERVAL: _coerce_home_poll_interval(
            user_input.get(CONF_HOME_POLL_INTERVAL, DEFAULT_HOME_POLL_INTERVAL)
        ),
        CONF_REMOTE_CODE: shared,
        CONF_REMOTE_CODES: per_player,
        CONF_PLAYER_HOST: shared_host,
        CONF_PLAYER_HOSTS: per_player_hosts,
        CONF_EVENT_INCLUDE_NUMBER: bool(user_input.get(CONF_EVENT_INCLUDE_NUMBER, False)),
        **extra,
    }
    if CONF_PANEL_ENABLED in user_input or CONF_PANEL_TITLE in user_input or CONF_PANEL_ADMIN_ONLY in user_input:
        result[CONF_PANEL_ENABLED] = user_input.get(CONF_PANEL_ENABLED) is True
        result[CONF_PANEL_TITLE] = _coerce_panel_title(user_input.get(CONF_PANEL_TITLE))
        result[CONF_PANEL_ADMIN_ONLY] = user_input.get(CONF_PANEL_ADMIN_ONLY) is True
    if CONF_VOICEMAIL_PLAYER_ENABLED in user_input:
        result[CONF_VOICEMAIL_PLAYER_ENABLED] = bool(user_input[CONF_VOICEMAIL_PLAYER_ENABLED])
    return result


def _nonempty_str(value: object) -> str | None:
    """Chaîne non vide. Les autres types d'annonce mDNS sont ignorés."""
    if isinstance(value, str) and value:
        return value
    return None


def _mdns_uid(value: object) -> str | None:
    """``uid`` du TXT mDNS : identifiant stable de la Freebox, sans appel réseau."""
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    return cleaned


def _discovery_port(raw_port: object, announced: int | None) -> int:
    """Port HTTPS publié. ``https_port`` du TXT prime sur le port du service."""
    if isinstance(raw_port, str) and raw_port.strip():
        return int(raw_port)
    if isinstance(announced, int) and not isinstance(announced, bool):
        return announced
    return 80


def _json_object(text: str) -> dict[str, object] | None:
    """Objet JSON. None si le fichier n'est pas un objet."""
    try:
        payload: object = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    parsed: dict[str, object] = {}
    for key in payload:
        if isinstance(key, str):
            parsed[key] = payload[key]
    return parsed


def _token_file_allows_probe(path: Path) -> bool:
    """Vrai si le fichier contient déjà un jeton réutilisable par freebox-api.

    Sans descripteur identique, ``open`` posterait ``login/authorize`` et
    afficherait une demande sur l'écran de la Freebox.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return False
    payload = _json_object(text)
    if payload is None:
        return False
    token = payload.get("app_token")
    if not isinstance(token, str) or not token.strip():
        return False
    track_id = payload.get("track_id")
    if isinstance(track_id, bool) or not isinstance(track_id, int):
        return False
    for key in _TOKEN_DESC_KEYS:
        described = payload.get(key)
        if not isinstance(described, str) or not described.strip():
            return False
    return True


def hardware_unique_id(config: object) -> str | None:
    """MAC matérielle stable. L'hôte et l'adresse ne sont pas un identifiant."""
    if not isinstance(config, dict):
        return None
    mac = config.get("mac")
    if not isinstance(mac, str) or not mac.strip():
        return None
    from homeassistant.helpers.device_registry import format_mac

    formatted = format_mac(mac.strip())
    if formatted.count(":") != 5:
        return None
    return formatted


def same_freebox(entry: ConfigEntry, unique_id: str) -> bool:
    """Vrai si l'entrée porte déjà cette MAC, ou encore son hôte historique."""
    current = entry.unique_id
    if current == unique_id:
        return True
    host = entry.data.get(CONF_HOST)
    return isinstance(host, str) and current == host


def adopt_hardware_unique_id(hass: HomeAssistant, entry: ConfigEntry, mac: str) -> None:
    """Passe l'identifiant d'entrée de l'hôte à la MAC. Entités et options inchangées."""
    unique_id = hardware_unique_id({"mac": mac})
    if unique_id is None or entry.unique_id == unique_id or not same_freebox(entry, unique_id):
        return
    if any(
        other.entry_id != entry.entry_id and other.unique_id == unique_id
        for other in hass.config_entries.async_entries(DOMAIN)
    ):
        return
    hass.config_entries.async_update_entry(entry, unique_id=unique_id)


class FreeboxFlowHandler(ConfigFlow, domain=DOMAIN):
    """Gère le flux de configuration pour l'intégration Freebox."""

    VERSION = 1
    # 1.2 : « create_lan_devices » écrit explicitement (True) pour les entrées existantes.
    # 1.3 : port API 80 (HTTP) remplacé par 443. Entités, identifiants et options inchangés.
    MINOR_VERSION = 3

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._options: dict[str, Any] = {}
        self._players: list[dict[str, Any]] = []
        self._suggested_host: str | None = None
        self._suggested_port: int | None = None
        self._probe_error: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return FreeboxOptionsFlowHandler()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is None:
            store: Store[dict[str, object]] = Store(self.hass, STORAGE_VERSION, STORAGE_KEY_CONFIG)
            stored_data = await store.async_load() or {}
            suggested_host = self._suggested_host or stored_data.get(CONF_HOST, "")
            # La découverte zeroconf a déjà choisi https_port : on le garde tel quel.
            if self._suggested_port is not None:
                suggested_port = self._suggested_port
            else:
                suggested_port = normalize_api_port(stored_data.get(CONF_PORT, DEFAULT_PORT))
            # Même formulaire. Le titre dépend seulement de la présence d'une entrée.
            return self.async_show_form(
                step_id="user_another" if self._async_current_entries() else "user",
                data_schema=type(cv.PLATFORM_SCHEMA)(
                    {
                        vol.Required(CONF_HOST, default=suggested_host): str,
                        vol.Required(CONF_PORT, default=suggested_port): int,
                    }
                ),
                description_placeholders=_PLACEHOLDERS,
            )

        self._data = {
            CONF_HOST: user_input.get(CONF_HOST),
            CONF_PORT: normalize_api_port(user_input.get(CONF_PORT, DEFAULT_PORT)),
        }
        # Même adresse saisie deux fois : refus avant l'appairage. L'identité
        # matérielle (MAC) est posée après la lecture de configuration.
        self._async_abort_entries_match({CONF_HOST: self._data[CONF_HOST]})
        return await self.async_step_link()

    async def async_step_user_another(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Même saisie que le premier ajout, avec le titre « une autre Freebox »."""
        return await self.async_step_user(user_input)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Restart pairing when the Freebox token is missing or revoked."""
        self._data = dict(entry_data)
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(
                step_id="reauth_confirm",
                description_placeholders=_PLACEHOLDERS,
            )
        return await self.async_step_link(user_input)

    async def _cleanup_invalid_token(self) -> None:
        try:
            token_file = resolve_token_file(self.hass, self._data.get(CONF_HOST, ""))
            # unlink(missing_ok) dans l'exécuteur : aucune E/S disque dans la boucle.
            await self.hass.async_add_executor_job(lambda: token_file.unlink(missing_ok=True))
        except Exception as err:
            _LOGGER.debug("Impossible de supprimer le token : %s", err)

    async def async_step_link(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(
                step_id="link",
                description_placeholders=_PLACEHOLDERS,
            )

        errors = {}
        port = normalize_api_port(self._data.get(CONF_PORT, DEFAULT_PORT))
        self._data[CONF_PORT] = port
        fbx = await get_api(self.hass, self._data[CONF_HOST])
        try:
            try:
                await fbx.open(
                    self._data[CONF_HOST],
                    str(port),
                )

                system: SystemConfiguration = fbx.system
                system_config = await system.get_config()
                unique_id = hardware_unique_id(system_config)
                if unique_id is None:
                    raise ValueError("Invalid Freebox hardware identity")
                if self.source == SOURCE_REAUTH and not same_freebox(self._get_reauth_entry(), unique_id):
                    return self.async_abort(reason="wrong_account")
                await get_hosts_list_if_supported(fbx)
                try:
                    self._players = await fbx.player.get_players() or []
                except Exception as err:  # noqa: BLE001 — listing optionnel
                    _LOGGER.debug("Liste Player indisponible pendant l'appairage : %s", err)
                    self._players = []

                store: Store[dict[str, object]] = Store(self.hass, STORAGE_VERSION, STORAGE_KEY_CONFIG)
                await store.async_save(self._data)

                if self.source == SOURCE_REAUTH:
                    entry = self._get_reauth_entry()
                    return self.async_update_reload_and_abort(
                        entry,
                        data=self._data,
                        unique_id=unique_id,
                    )

                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return await self.async_step_lan_options()

            finally:
                # Toujours tenter close public ; sa réussite après open échoué dépend du SDK.
                with suppress(Exception):
                    await fbx.close()

        except AuthorizationError as err:
            message = str(err).lower()
            if "denied" in message or "revoked" in message or "invalid" in message:
                _LOGGER.warning("Token Freebox révoqué : %s", err)
                await self._cleanup_invalid_token()
                errors["base"] = "invalid_token"
            else:
                _LOGGER.warning("Autorisation Freebox en attente / timeout, token conservé : %s", err)
                errors["base"] = "register_failed"

        except InvalidTokenError as err:
            _LOGGER.warning("Descripteur / token Freebox invalide : %s", err)
            await self._cleanup_invalid_token()
            errors["base"] = "invalid_token"

        except InsufficientPermissionsError as err:
            _LOGGER.warning("Droits Freebox insuffisants pendant l'appairage : %s", err)
            errors["base"] = "cannot_connect"

        except (HttpRequestError, TimeoutError, aiohttp.ClientError, OSError) as err:
            if is_wrong_tls_version(err):
                # Le message d'aiohttp contient l'hôte : on ne le journalise pas.
                _LOGGER.warning(
                    "Appairage Freebox : HTTPS refusé, le port ne parle pas TLS (%s)",
                    type(err).__name__,
                )
                errors["base"] = "wrong_https_port"
            else:
                _LOGGER.warning(
                    "Connexion Freebox impossible pendant l'appairage (%s): %s",
                    type(err).__name__,
                    err,
                )
                errors["base"] = "cannot_connect"

        except Exception as err:
            _LOGGER.exception("Erreur inconnue pendant l'appairage (%s)", type(err).__name__)
            errors["base"] = "unknown"

        return self.async_show_form(
            step_id="link",
            errors=errors,
            description_placeholders=_PLACEHOLDERS,
        )

    async def async_step_lan_options(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """LAN, intervalle Home, code et adresse du Player avant création des devices."""
        players = self._players or []
        errors: dict[str, str] = {}
        defaults: dict[str, Any] = {}
        if user_input is not None:
            errors = _collect_player_host_errors(user_input, players)
            if not errors:
                self._options = _options_from_input(user_input, players)
                if self._options.get(CONF_REMOTE_CODE):
                    self._data[CONF_REMOTE_CODE] = self._options[CONF_REMOTE_CODE]
                return self.async_create_entry(
                    title=self._data[CONF_HOST],
                    data=self._data,
                    options=self._options,
                )
            defaults = dict(user_input)
        names = ", ".join(_player_label(p) for p in players) or "aucun Player détecté"
        return self.async_show_form(
            step_id="lan_options",
            data_schema=_options_schema(type(cv.PLATFORM_SCHEMA), defaults, players),
            errors=errors,
            description_placeholders={
                "players": names,
                "player_codes": _player_code_lines(players),
            },
        )

    async def _probe_hardware_id(self, host: str, port: int) -> str | None:
        """Lit la MAC sans journaliser le jeton. None si la Freebox ne répond pas."""
        self._probe_error = "cannot_connect"
        fbx = await get_api(self.hass, host)
        try:
            await fbx.open(host, str(port))
            system: SystemConfiguration = fbx.system
            return hardware_unique_id(await system.get_config())
        except Exception as err:
            if is_wrong_tls_version(err):
                self._probe_error = "wrong_https_port"
            _LOGGER.debug("Identification Freebox impossible pendant la découverte")
            return None
        finally:
            with suppress(Exception):
                await fbx.close()

    async def _copy_token(self, old_host: str, new_host: str) -> None:
        """Duplique le jeton vers le nouvel hôte. L'ancien fichier reste en place."""
        if old_host == new_host:
            return
        source = resolve_token_file(self.hass, old_host)
        destination = resolve_token_file(self.hass, new_host)

        def _copy() -> None:
            if not source.is_file() or destination.exists():
                return
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read_bytes())

        await self.hass.async_add_executor_job(_copy)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change l'hôte ou le port après avoir vérifié que c'est la même Freebox."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            new_host = user_input[CONF_HOST].strip()
            new_port = normalize_api_port(user_input.get(CONF_PORT, DEFAULT_PORT))
            for existing in self._async_current_entries():
                if (
                    existing.entry_id != entry.entry_id
                    and existing.unique_id == entry.unique_id
                    and existing.data.get(CONF_HOST) == new_host
                ):
                    return self.async_abort(reason="already_configured")
            unique_id = await self._probe_hardware_id(new_host, new_port)
            if unique_id is None:
                errors["base"] = self._probe_error or "cannot_connect"
            elif not same_freebox(entry, unique_id):
                return self.async_abort(reason="wrong_account")
            else:
                for existing in self._async_current_entries():
                    if existing.entry_id != entry.entry_id and existing.unique_id == unique_id:
                        return self.async_abort(reason="already_configured")
                old_host = entry.data.get(CONF_HOST)
                if isinstance(old_host, str):
                    await self._copy_token(old_host, new_host)
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={**entry.data, CONF_HOST: new_host, CONF_PORT: new_port},
                    unique_id=unique_id,
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=type(cv.PLATFORM_SCHEMA)(
                {
                    vol.Required(CONF_HOST, default=entry.data.get(CONF_HOST, "")): str,
                    vol.Required(
                        CONF_PORT,
                        default=normalize_api_port(entry.data.get(CONF_PORT, DEFAULT_PORT)),
                    ): int,
                }
            ),
            errors=errors,
            description_placeholders=_PLACEHOLDERS,
        )

    def _known_freebox(self, hardware_id: str, host: str) -> ConfigEntry | None:
        """Entrée réelle de cette Freebox. Les entrées ignorées ne sont pas adoptées."""
        entries = [
            item
            for item in self._async_current_entries(include_ignore=False)
            if item.source != SOURCE_IGNORE
        ]
        for item in entries:
            if item.unique_id == hardware_id:
                return item
        legacy = [
            item
            for item in entries
            if item.data.get(CONF_HOST) == host and item.unique_id == host
        ]
        if len(legacy) == 1:
            return legacy[0]
        return None

    async def _has_saved_token(self, host: str) -> bool:
        """Vrai si cet hôte a déjà un jeton. Aucun hôte ni jeton n'est journalisé."""
        path = resolve_token_file(self.hass, host)
        return await self.hass.async_add_executor_job(_token_file_allows_probe, path)

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """Découverte zeroconf.

        Le ``uid`` mDNS est posé tout de suite, sans réseau, pour réunir les
        annonces (IPv4, IPv6, interfaces) et pour qu'un ignore survive.
        La MAC n'est lue que si un jeton existe déjà : ``open`` sans jeton
        demanderait une autorisation sur l'écran de la Freebox. Si la sonde
        échoue et qu'une entrée réelle existe, le flux s'arrête sans la
        modifier. L'identifiant d'une entrée réelle n'est repris que pour
        abandonner (mise à jour d'hôte d'une box déjà reconnue).
        """
        properties = discovery_info.properties
        host = _nonempty_str(properties.get("api_domain")) or discovery_info.host
        port = _discovery_port(properties.get("https_port"), discovery_info.port)
        box_id = _mdns_uid(properties.get("uid"))

        if box_id is not None:
            await self.async_set_unique_id(box_id, raise_on_progress=True)
            self._abort_if_unique_id_configured()

        hardware_id: str | None = None
        if host and await self._has_saved_token(host):
            hardware_id = await self._probe_hardware_id(host, port)

        if hardware_id is not None:
            known = self._known_freebox(hardware_id, host)
            if known is not None:
                old_host = known.data.get(CONF_HOST)
                if isinstance(old_host, str):
                    await self._copy_token(old_host, host)
                self.hass.config_entries.async_update_entry(known, unique_id=hardware_id)
                await self.async_set_unique_id(hardware_id, raise_on_progress=True)
                self._abort_if_unique_id_configured(
                    updates={CONF_HOST: host, CONF_PORT: port}
                )
            await self.async_set_unique_id(hardware_id, raise_on_progress=True)
            self._abort_if_unique_id_configured()
        else:
            # Sonde impossible : cette annonce ne se distingue pas d'une
            # Freebox déjà configurée. On n'ouvre pas de flux et on ne
            # touche à aucune entrée.
            self._async_abort_entries_match()
            if self.unique_id is None and host:
                await self.async_set_unique_id(host, raise_on_progress=True)
                self._abort_if_unique_id_configured()
            elif self.unique_id is None:
                await self._async_handle_discovery_without_unique_id()

        self._suggested_host = host or discovery_info.host
        self._suggested_port = port
        return await self.async_step_user()


def _tnt_schema(
    schema_factory: Callable[[object], _SchemaT],
    channels_default: list[str],
    tmdb_api_key_default: str | None,
    tv_ha_playback_default: bool = False,
) -> _SchemaT:
    """Formulaire « Guide TNT » (adapted from cyclope205/programme-tnt-fr, MIT)."""
    france_options = [
        selector.SelectOptionDict(value=channel_id, label=name)
        for channel_id, name in FRANCE_CHANNELS.items()
    ]
    belgique_options = [
        selector.SelectOptionDict(value=channel_id, label=name)
        for channel_id, name in RTBF_CHANNELS.items()
    ]
    france_default = [c for c in channels_default if c in FRANCE_CHANNELS]
    belgique_default = [c for c in channels_default if c in RTBF_CHANNELS]
    tmdb_selector = selector.selector({"text": {"type": "password"}})
    fields: dict[object, object] = {}
    fields[vol.Optional(CONF_TNT_CHANNELS_FRANCE, default=france_default)] = selector.selector(
        {"select": {"options": france_options, "multiple": True, "mode": "list"}}
    )
    fields[
        vol.Optional(CONF_TNT_CHANNELS_BELGIQUE, default=belgique_default)
    ] = selector.selector(
        {"select": {"options": belgique_options, "multiple": True, "mode": "list"}}
    )
    if tmdb_api_key_default:
        fields[vol.Optional(CONF_TMDB_API_KEY, default=tmdb_api_key_default)] = tmdb_selector
    else:
        fields[vol.Optional(CONF_TMDB_API_KEY)] = tmdb_selector
    fields[vol.Required(CONF_TV_HA_PLAYBACK, default=tv_ha_playback_default is True)] = bool
    return schema_factory(fields)


# --- Profils de rappel : adapted from cyclope205/programme-tnt-fr v3.0.8 (MIT) ---

def _notify_options(hass: HomeAssistant) -> list[selector.SelectOptionDict]:
    """Notify services actually registered on this HA instance.

    Built dynamically (not a hardcoded list) since available targets
    (mobile_app_*, alexa_media_*, ...) differ per install. Excluded:
    "send_message" (needs an entity-based notify target, which this
    install's notify integrations - legacy service-per-device style -
    do not register); "notify" and "persistent_notification" (generic,
    not tied to a specific person's device).

    "alexa_media_*" slugs are kept: the reminder-firing code calls them
    with data={"type": "tts"} so Alexa speaks the message itself, in its
    own voice, with no audio file to fetch. That matters because the
    other option (media_player_targets + tts_engine, using tts.speak)
    needs Amazon's servers to download a generated audio file from this
    HA instance's external URL - which fails for any install that isn't
    reachable from the public internet (e.g. Tailscale-only external_url,
    no Nabu Casa Cloud), producing a "can't access..." error spoken by
    the Echo instead of the reminder.
    """
    services = hass.services.async_services().get("notify", {})
    return [
        selector.SelectOptionDict(value=slug, label=slug)
        for slug in sorted(services)
        if slug not in {"send_message", "notify", "persistent_notification"}
    ]


def _notify_media_player_conflict(
    hass: HomeAssistant,
    notify_targets: list[str],
    media_player_targets: list[str],
) -> bool:
    """True if a notify target and a media_player target hit the same device.

    Alexa Media Player registers both a media_player entity and a
    notify.alexa_media_<slug> service for the same physical Echo. Selecting
    both for one profile double-announces every reminder on that device (see
    _alexa_notify_slug / _async_notify in reminders.py) - block that here
    instead of letting it fail silently at reminder-fire time.
    """
    if not notify_targets or not media_player_targets:
        return False
    notify_slugs = {
        slug[len("notify.") :] if slug.startswith("notify.") else slug
        for slug in notify_targets
    }
    registry = er.async_get(hass)
    for entity_id in media_player_targets:
        entry = registry.async_get(entity_id)
        if entry is None or entry.platform != "alexa_media":
            continue
        slug = "alexa_media_" + entity_id.split(".", 1)[1]
        if slug in notify_slugs:
            return True
    return False


def _profile_name(profile: dict[str, object]) -> str:
    """Saved profile names are identities: never invent or coerce one."""
    name = profile.get("name")
    if not isinstance(name, str):
        raise vol.Invalid("Invalid saved reminder profile name")
    return name


class ReminderProfileFormInput(TypedDict):
    """Payload validated by the public HA form schema before its step callback."""

    name: str
    notify_target: NotRequired[list[str]]
    media_player_targets: NotRequired[list[str]]
    tts_engine: NotRequired[str]
    announce_volume: NotRequired[float]


def _profile_schema(
    schema_factory: Callable[[object], _SchemaT],
    hass: HomeAssistant,
    name_default: object = None,
    notify_default: object = None,
    media_player_default: object = None,
    tts_default: object = None,
    announce_volume_default: object = None,
) -> _SchemaT:
    """Form to create or edit one named reminder profile (a person -> their devices).

    Mirrors the notify/media_player/tts fields of the general settings
    form, but scoped to a single named profile instead of the whole
    integration - so two people who each want reminders on their own
    phone/speaker don't have to share one global target list. Passing
    the *_default arguments pre-fills the form for editing an existing
    profile instead of creating a new one.
    """
    notify_selector = selector.selector(
        {
            "select": {
                "options": _notify_options(hass),
                "multiple": True,
                "mode": "dropdown",
            }
        }
    )
    media_player_selector = selector.selector(
        {"entity": {"domain": "media_player", "multiple": True}}
    )
    tts_selector = selector.selector({"entity": {"domain": "tts", "multiple": False}})
    volume_selector = selector.selector(
        {"number": {"min": 0, "max": 1, "step": 0.05, "mode": "slider"}}
    )
    fields: dict[object, object] = {}
    if name_default is not None:
        fields[vol.Required("name", default=name_default)] = selector.selector({"text": {}})
    else:
        fields[vol.Required("name")] = selector.selector({"text": {}})
    if notify_default:
        fields[vol.Optional(CONF_NOTIFY_TARGET, default=notify_default)] = notify_selector
    else:
        fields[vol.Optional(CONF_NOTIFY_TARGET)] = notify_selector
    if media_player_default:
        fields[
            vol.Optional(CONF_MEDIA_PLAYER_TARGETS, default=media_player_default)
        ] = media_player_selector
    else:
        fields[vol.Optional(CONF_MEDIA_PLAYER_TARGETS)] = media_player_selector
    if tts_default:
        fields[vol.Optional(CONF_TTS_ENGINE, default=tts_default)] = tts_selector
    else:
        fields[vol.Optional(CONF_TTS_ENGINE)] = tts_selector
    if announce_volume_default is not None:
        fields[vol.Optional(CONF_ANNOUNCE_VOLUME, default=announce_volume_default)] = volume_selector
    else:
        fields[vol.Optional(CONF_ANNOUNCE_VOLUME)] = volume_selector
    return schema_factory(fields)


def _pvr_int(value: object, default: int, low: int, high: int) -> int:
    """Entier d'option PVR borné. Une valeur illisible reprend le défaut."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return default
    try:
        number = int(value)
    except ValueError:
        return default
    if number < low or number > high:
        return default
    return number


class FreeboxOptionsFlowHandler(OptionsFlowWithReload):
    """Options : LAN, intervalle Home et télécommandes Player sur le même écran."""

    def __init__(self) -> None:
        self._players: list[dict[str, Any]] = []
        # État des écrans « Profils de rappel » (initialisé à la première ouverture)
        self._profiles: list[dict[str, object]] | None = None
        self._editing_profile: str | None = None

    async def _list_players(self) -> list[dict[str, Any]]:
        router = getattr(self.config_entry, "runtime_data", None)
        if router is None:
            return []
        try:
            return list(await router._api.player.get_players() or [])
        except Exception as err:
            _LOGGER.debug("Liste Player indisponible dans les options : %s", err)
            return []

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=["general", "groups", "types", "repeaters", "tnt", "profiles", "pvr"],
        )

    def _group_fields(self) -> dict[str, str]:
        """Libellé affiché -> clé stable de l'appareil (libellés uniques)."""
        router = getattr(self.config_entry, "runtime_data", None)
        devices = dict(getattr(router, "grouped_devices", {}) or {})
        overrides = migrate_overrides(self.config_entry.options.get(CONF_DEVICE_GROUP_OVERRIDES))
        for key in overrides:  # appareils surchargés mais absents ce coup-ci
            devices.setdefault(key, (key, ""))
        fields: dict[str, str] = {}
        repeater_names = router.repeater_names() if router is not None else {}
        for key, (name, auto) in sorted(devices.items(), key=lambda kv: kv[1][0].lower()):
            auto_label = group_label(auto, repeater_names)
            label = f"{name} (auto : {auto_label})" if auto_label else name
            if label in fields:
                label = f"{label} [{key}]"
            fields[label] = key
        return fields

    async def async_step_groups(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        fields = self._group_fields()
        current = dict(self.config_entry.options)
        overrides = migrate_overrides(current.get(CONF_DEVICE_GROUP_OVERRIDES))
        if user_input is not None:
            new_overrides: dict[str, str] = {}
            for label, key in fields.items():
                value = user_input.get(label, GROUP_AUTO)
                if value and value != GROUP_AUTO:
                    new_overrides[key] = value
            current[CONF_DEVICE_GROUP_OVERRIDES] = new_overrides
            return self.async_create_entry(title="", data=current)
        if not fields:
            return self.async_abort(reason="no_devices")
        choice = selector.selector(
            {
                "select": {
                    "options": group_choices(),
                    "mode": "dropdown",
                    "translation_key": "device_group",
                }
            }
        )
        schema = type(cv.PLATFORM_SCHEMA)(
            {
                vol.Optional(label, default=overrides.get(key, GROUP_AUTO)): choice
                for label, key in fields.items()
            }
        )
        return self.async_show_form(
            step_id="groups",
            data_schema=schema,
            description_placeholders={"count": str(len(fields))},
        )

    def _type_fields(self) -> dict[str, str]:
        """Clients réseau : libellé affiché (« nom (auto : Serveurs) ») -> clé stable."""
        router = getattr(self.config_entry, "runtime_data", None)
        devices = dict(getattr(router, "lan_client_types", {}) or {})
        overrides = migrate_type_overrides(self.config_entry.options.get(CONF_DEVICE_TYPE_OVERRIDES))
        for key in overrides:  # clients forcés mais absents ce coup-ci
            devices.setdefault(key, (key, ""))
        fields: dict[str, str] = {}
        for key, (name, auto) in sorted(devices.items(), key=lambda kv: kv[1][0].lower()):
            auto_label = LAN_TYPE_NAMES.get(auto, "")
            label = f"{name} (auto : {auto_label})" if auto_label else name
            if label in fields:
                label = f"{label} [{key}]"
            fields[label] = key
        return fields

    async def async_step_types(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Type forcé d'un client réseau (sous-groupe dans « filaires » / « Wi-Fi »)."""
        fields = self._type_fields()
        current = dict(self.config_entry.options)
        overrides = migrate_type_overrides(current.get(CONF_DEVICE_TYPE_OVERRIDES))
        if user_input is not None:
            new_overrides: dict[str, str] = {}
            for label, key in fields.items():
                value = user_input.get(label, GROUP_AUTO)
                if value and value != GROUP_AUTO:
                    new_overrides[key] = value
            current[CONF_DEVICE_TYPE_OVERRIDES] = new_overrides
            return self.async_create_entry(title="", data=current)
        if not fields:
            return self.async_abort(reason="no_devices")
        choice = selector.selector(
            {
                "select": {
                    "options": type_choices(),
                    "mode": "dropdown",
                    "translation_key": "device_type",
                }
            }
        )
        schema = type(cv.PLATFORM_SCHEMA)(
            {
                vol.Optional(label, default=overrides.get(key, GROUP_AUTO)): choice
                for label, key in fields.items()
            }
        )
        return self.async_show_form(
            step_id="types",
            data_schema=schema,
            description_placeholders={"count": str(len(fields))},
        )

    async def async_step_tnt(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current = dict(self.config_entry.options)
        if user_input is not None:
            channels = list(user_input.get(CONF_TNT_CHANNELS_FRANCE) or []) + list(
                user_input.get(CONF_TNT_CHANNELS_BELGIQUE) or []
            )
            if not channels:
                errors["base"] = "no_channels"
            else:
                current[CONF_TNT_CHANNELS] = channels
                current[CONF_TMDB_API_KEY] = (user_input.get(CONF_TMDB_API_KEY) or "").strip()
                current[CONF_TV_HA_PLAYBACK] = user_input.get(CONF_TV_HA_PLAYBACK) is True
                return self.async_create_entry(title="", data=current)
        return self.async_show_form(
            step_id="tnt",
            data_schema=_tnt_schema(
                type(cv.PLATFORM_SCHEMA),
                selected_channels(current),
                current.get(CONF_TMDB_API_KEY) or None,
                current.get(CONF_TV_HA_PLAYBACK) is True,
            ),
            errors=errors,
        )

    async def async_step_pvr(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        """Option « Enregistrements TV (PVR) », désactivée par défaut.

        Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
        """
        from .pvr_const import (
            CONF_PVR_ADJUST_REPEATS,
            CONF_PVR_CHANNEL_ALIASES,
            CONF_PVR_ENABLED,
            CONF_PVR_MARGIN_AFTER,
            CONF_PVR_MARGIN_BEFORE,
            CONF_PVR_NOTIFY,
            CONF_PVR_QUALITY,
            DEFAULT_ADJUST_REPEATS,
            DEFAULT_MARGIN_AFTER,
            DEFAULT_MARGIN_BEFORE,
            DEFAULT_QUALITY,
            QUALITIES,
        )

        current = dict(self.config_entry.options)
        if user_input is not None:
            current[CONF_PVR_ENABLED] = user_input.get(CONF_PVR_ENABLED) is True
            current[CONF_PVR_MARGIN_BEFORE] = _pvr_int(
                user_input.get(CONF_PVR_MARGIN_BEFORE), DEFAULT_MARGIN_BEFORE, 0, 60
            )
            current[CONF_PVR_MARGIN_AFTER] = _pvr_int(
                user_input.get(CONF_PVR_MARGIN_AFTER), DEFAULT_MARGIN_AFTER, 0, 120
            )
            quality = user_input.get(CONF_PVR_QUALITY)
            current[CONF_PVR_QUALITY] = quality if isinstance(quality, str) and quality in QUALITIES else DEFAULT_QUALITY
            current[CONF_PVR_ADJUST_REPEATS] = user_input.get(CONF_PVR_ADJUST_REPEATS) is True
            aliases = user_input.get(CONF_PVR_CHANNEL_ALIASES)
            current[CONF_PVR_CHANNEL_ALIASES] = aliases.strip() if isinstance(aliases, str) else ""
            notify = user_input.get(CONF_PVR_NOTIFY)
            current[CONF_PVR_NOTIFY] = (
                [item for item in notify if isinstance(item, str)] if isinstance(notify, list) else []
            )
            return self.async_create_entry(title="", data=current)

        notify_services = sorted(
            f"notify.{name}"
            for name in self.hass.services.async_services_for_domain("notify")
            if name not in ("send_message", "persistent_notification", "notify")
        )
        saved_notify = current.get(CONF_PVR_NOTIFY)
        notify_default = (
            [item for item in saved_notify if isinstance(item, str) and item in notify_services]
            if isinstance(saved_notify, list)
            else []
        )
        saved_quality = current.get(CONF_PVR_QUALITY)
        quality_default = saved_quality if isinstance(saved_quality, str) and saved_quality in QUALITIES else DEFAULT_QUALITY
        aliases_default = current.get(CONF_PVR_CHANNEL_ALIASES)
        schema = vol.Schema({
            vol.Required(CONF_PVR_ENABLED, default=current.get(CONF_PVR_ENABLED) is True): selector.selector({"boolean": {}}),
            vol.Required(
                CONF_PVR_MARGIN_BEFORE, default=_pvr_int(current.get(CONF_PVR_MARGIN_BEFORE), DEFAULT_MARGIN_BEFORE, 0, 60)
            ): selector.selector({"number": {"min": 0, "max": 60, "step": 1, "unit_of_measurement": "min", "mode": "box"}}),
            vol.Required(
                CONF_PVR_MARGIN_AFTER, default=_pvr_int(current.get(CONF_PVR_MARGIN_AFTER), DEFAULT_MARGIN_AFTER, 0, 120)
            ): selector.selector({"number": {"min": 0, "max": 120, "step": 1, "unit_of_measurement": "min", "mode": "box"}}),
            vol.Required(CONF_PVR_QUALITY, default=quality_default): selector.selector({
                "select": {"options": list(QUALITIES), "translation_key": "pvr_quality", "mode": "dropdown"},
            }),
            vol.Required(
                CONF_PVR_ADJUST_REPEATS,
                default=DEFAULT_ADJUST_REPEATS if CONF_PVR_ADJUST_REPEATS not in current else current.get(CONF_PVR_ADJUST_REPEATS) is True,
            ): selector.selector({"boolean": {}}),
            vol.Optional(CONF_PVR_NOTIFY, default=notify_default): selector.selector({
                "select": {"options": notify_services, "multiple": True, "mode": "list"},
            }),
            vol.Optional(
                CONF_PVR_CHANNEL_ALIASES,
                description={"suggested_value": aliases_default if isinstance(aliases_default, str) else ""},
            ): selector.selector({"text": {"multiline": True}}),
        })
        return self.async_show_form(step_id="pvr", data_schema=schema)

    def _get_profiles(self) -> list[dict[str, object]]:
        """Load lazily without dropping unknown preferences or malformed records."""
        if self._profiles is None:
            raw_profiles = self.config_entry.options.get(CONF_REMINDER_PROFILES, [])
            if not isinstance(raw_profiles, list):
                raise vol.Invalid("Invalid saved reminder profiles")
            profiles: list[dict[str, object]] = []
            for raw_profile in raw_profiles:
                if not isinstance(raw_profile, dict):
                    raise vol.Invalid("Invalid saved reminder profile")
                profile: dict[str, object] = {}
                for key, value in raw_profile.items():
                    if not isinstance(key, str):
                        raise vol.Invalid("Invalid saved reminder profile key")
                    profile[key] = value
                _profile_name(profile)
                profiles.append(profile)
            self._profiles = profiles
        return self._profiles

    async def async_step_profiles(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        profiles = self._get_profiles()
        actions = [
            selector.SelectOptionDict(value="add", label="Ajouter un profil"),
        ]
        for profile in profiles:
            actions.append(
                selector.SelectOptionDict(
                    value=f"edit:{profile['name']}",
                    label=f"Modifier {profile['name']}",
                )
            )
            actions.append(
                selector.SelectOptionDict(
                    value=f"remove:{profile['name']}",
                    label=f"Supprimer {profile['name']}",
                )
            )
        actions.append(selector.SelectOptionDict(value="done", label="Terminer"))

        if user_input is not None:
            action = user_input.get("action")
            if action == "add":
                self._editing_profile = None
                return await self.async_step_add_profile()
            if isinstance(action, str) and action.startswith("edit:"):
                self._editing_profile = action[len("edit:") :]
                return await self.async_step_add_profile()
            if isinstance(action, str) and action.startswith("remove:"):
                name = action[len("remove:") :]
                self._profiles = [p for p in profiles if p["name"] != name]
                return await self.async_step_profiles()
            return self._save_profiles()

        names = ", ".join(_profile_name(p) for p in profiles) or "aucun profil configuré"
        return self.async_show_form(
            step_id="profiles",
            data_schema=type(cv.PLATFORM_SCHEMA)(
                {
                    vol.Required("action", default="done"): selector.selector(
                        {"select": {"options": actions, "mode": "list"}}
                    )
                }
            ),
            description_placeholders={"profiles": names},
        )

    async def async_step_add_profile(
        self, user_input: ReminderProfileFormInput | None = None
    ) -> ConfigFlowResult:
        profiles = self._get_profiles()
        errors: dict[str, str] = {}
        editing_name = self._editing_profile
        if user_input is not None:
            name = user_input["name"].strip()
            if not name:
                errors["base"] = "no_name"
            elif any(
                p["name"] == name
                for p in profiles
                if editing_name is None or p["name"] != editing_name
            ):
                errors["base"] = "duplicate_name"
            elif _notify_media_player_conflict(
                self.hass,
                user_input.get("notify_target") or [],
                user_input.get("media_player_targets") or [],
            ):
                errors["base"] = "device_conflict"
            else:
                profile: dict[str, object] = {"name": name}
                if user_input.get("notify_target"):
                    profile[CONF_NOTIFY_TARGET] = user_input["notify_target"]
                if user_input.get("media_player_targets"):
                    profile[CONF_MEDIA_PLAYER_TARGETS] = user_input["media_player_targets"]
                if user_input.get("tts_engine"):
                    profile[CONF_TTS_ENGINE] = user_input["tts_engine"]
                if user_input.get("announce_volume") is not None:
                    profile[CONF_ANNOUNCE_VOLUME] = user_input["announce_volume"]
                if editing_name is not None:
                    updated = []
                    for saved in profiles:
                        if saved["name"] != editing_name:
                            updated.append(saved)
                            continue
                        preserved = dict(saved)
                        for field in (CONF_NOTIFY_TARGET, CONF_MEDIA_PLAYER_TARGETS,
                                      CONF_TTS_ENGINE, CONF_ANNOUNCE_VOLUME):
                            preserved.pop(field, None)
                        preserved.update(profile)
                        updated.append(preserved)
                    self._profiles = updated
                else:
                    profiles.append(profile)
                self._editing_profile = None
                return await self.async_step_profiles()

        existing = None
        if editing_name is not None:
            existing = next(
                (p for p in profiles if p["name"] == editing_name), None
            )

        # Defaults from saved options remain opaque and are forwarded unchanged
        # to HA selectors; submitted data above has a separate validated DTO.
        name_default: object
        notify_default: object
        media_player_default: object
        tts_default: object
        announce_volume_default: object
        if errors and user_input is not None:
            name_default = user_input.get("name")
            notify_default = user_input.get("notify_target")
            media_player_default = user_input.get("media_player_targets")
            tts_default = user_input.get("tts_engine")
            announce_volume_default = user_input.get("announce_volume")
        else:
            name_default = existing["name"] if existing else None
            notify_default = existing.get(CONF_NOTIFY_TARGET) if existing else None
            media_player_default = (
                existing.get(CONF_MEDIA_PLAYER_TARGETS) if existing else None
            )
            tts_default = existing.get(CONF_TTS_ENGINE) if existing else None
            announce_volume_default = (
                existing.get(CONF_ANNOUNCE_VOLUME) if existing else None
            )

        return self.async_show_form(
            step_id="add_profile",
            data_schema=_profile_schema(
                type(cv.PLATFORM_SCHEMA),
                self.hass,
                name_default=name_default,
                notify_default=notify_default,
                media_player_default=media_player_default,
                tts_default=tts_default,
                announce_volume_default=announce_volume_default,
            ),
            errors=errors,
        )

    def _save_profiles(self) -> ConfigFlowResult:
        data = dict(self.config_entry.options)
        data[CONF_REMINDER_PROFILES] = self._profiles or []
        return self.async_create_entry(title="", data=data)

    async def async_step_general(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not self._players:
            self._players = await self._list_players()
        players = self._players
        defaults = dict(self.config_entry.options)
        _prefill_shared_remote_code(defaults, players)
        _prefill_shared_player_host(defaults, players)
        if not _coerce_remote_code(defaults.get(CONF_REMOTE_CODE)):
            defaults[CONF_REMOTE_CODE] = self.config_entry.data.get(CONF_REMOTE_CODE) or ""

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _collect_player_host_errors(user_input, players)
            if not errors:
                options = _options_from_input(user_input, players)
                if CONF_HOME_POLL_INTERVAL in self.config_entry.options:
                    options[CONF_HOME_POLL_INTERVAL] = self.config_entry.options[CONF_HOME_POLL_INTERVAL]
                new_data = dict(self.config_entry.data)
                shared = options.get(CONF_REMOTE_CODE)
                if shared:
                    new_data[CONF_REMOTE_CODE] = shared
                else:
                    new_data.pop(CONF_REMOTE_CODE, None)
                self.hass.config_entries.async_update_entry(self.config_entry, data=new_data)
                # Conserver les options des autres écrans (Guide TNT, rappels…)
                # An absent/temporarily unlistable Player has no field on this form.
                # Preserve its private code and address; only visible fields can explicitly clear one.
                # Un Player seul n'a pas de champ remote_code_<id> ni player_host_<id> :
                # ne pas effacer la clé déjà enregistrée. Plusieurs Players : le champ
                # visible peut être vidé explicitement.
                visible_ids = (
                    set()
                    if len(_players_with_id(players)) <= 1
                    else {str(p["id"]) for p in players if p.get("id") is not None}
                )
                merged = dict(self.config_entry.options)
                for pid in visible_ids:
                    merged.pop(remote_code_field(pid), None)
                    merged.pop(player_host_field(pid), None)
                previous_codes = merged.get(CONF_REMOTE_CODES)
                codes = {
                    key: value
                    for key, value in (previous_codes.items() if isinstance(previous_codes, dict) else ())
                    if str(key) not in visible_ids
                }
                codes.update(options[CONF_REMOTE_CODES])
                previous_hosts = merged.get(CONF_PLAYER_HOSTS)
                hosts: dict[str, str] = {}
                if isinstance(previous_hosts, dict):
                    for key, value in previous_hosts.items():
                        if isinstance(key, bool) or not isinstance(key, (int, str)):
                            continue
                        if str(key) in visible_ids or not isinstance(value, str):
                            continue
                        cleaned = value.strip()
                        if cleaned:
                            hosts[str(key)] = cleaned
                hosts.update(options[CONF_PLAYER_HOSTS])
                merged.update(options)
                merged[CONF_REMOTE_CODES] = codes
                merged[CONF_PLAYER_HOSTS] = hosts
                alone = _players_with_id(players)
                if len(alone) == 1:
                    pid = alone[0]["id"]
                    key = remote_code_field(pid)
                    shared_code = _coerce_remote_code(options.get(CONF_REMOTE_CODE))
                    if key in self.config_entry.options and shared_code:
                        merged[key] = shared_code
                        codes[str(pid)] = shared_code
                        merged[CONF_REMOTE_CODES] = codes
                    if isinstance(pid, (int, str)) and not isinstance(pid, bool):
                        host_key = player_host_field(pid)
                        shared_host = options.get(CONF_PLAYER_HOST)
                        if (
                            host_key in self.config_entry.options
                            and isinstance(shared_host, str)
                            and shared_host
                        ):
                            merged[host_key] = shared_host
                            hosts[str(pid)] = shared_host
                            merged[CONF_PLAYER_HOSTS] = hosts
                return self.async_create_entry(title="", data=merged)
            defaults.update(user_input)

        names = ", ".join(_player_label(p) for p in players) or "aucun Player détecté"
        return self.async_show_form(
            step_id="general",
            data_schema=_options_schema(
                type(cv.PLATFORM_SCHEMA), defaults, players, player_toggle=True, panel_fields=True
            ),
            errors=errors,
            description_placeholders={
                "players": names,
                "player_codes": _player_code_lines(players),
            },
        )

    async def async_step_repeaters(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Fusion manuelle d'un appareil répéteur en double dans le bon répéteur."""
        current = dict(self.config_entry.options)
        merges = migrate_repeater_merges(current.get(CONF_REPEATER_MERGES))
        devices = repeater_registry_devices(self.hass, self.config_entry)
        choices: list[selector.SelectOptionDict] = []
        for dev in devices:
            for ident in dev["identifiers"]:
                mac = ident[len("repeater_") :]
                name = dev.get("name_by_user") or dev.get("name") or mac
                area = f" — {dev['area_id']}" if dev.get("area_id") else ""
                choices.append({"value": mac, "label": f"{name} ({mac}){area}"})
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input.get("clear"):
                merges = {}
            dup = user_input.get("duplicate") or ""
            target = user_input.get("target") or ""
            if dup or target:
                if not dup or not target or dup == target:
                    errors["base"] = "repeater_same"
                else:
                    merges[dup] = target
            if not errors:
                current[CONF_REPEATER_MERGES] = migrate_repeater_merges(merges)
                return self.async_create_entry(title="", data=current)
        if not choices and not merges:
            return self.async_abort(reason="no_devices")
        pick = selector.selector({"select": {"options": choices, "mode": "dropdown"}})
        schema = type(cv.PLATFORM_SCHEMA)(
            {
                vol.Optional("duplicate"): pick,
                vol.Optional("target"): pick,
                vol.Optional("clear", default=False): bool,
            }
        )
        current_txt = "\n".join(f"- {d} → {t}" for d, t in merges.items()) or "aucune"
        return self.async_show_form(
            step_id="repeaters",
            data_schema=schema,
            errors=errors,
            description_placeholders={"merges": current_txt, "count": str(len(devices))},
        )
