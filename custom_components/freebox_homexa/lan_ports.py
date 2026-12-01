"""Ports LAN du switch Freebox : identité, vitesse négociée et débits.

Les compteurs ``rx_bytes_rate`` / ``tx_bytes_rate`` de ``switch/port/{id}/stats``
sont en octets/s. Le capteur les expose en kB/s décimaux (/1000), comme les
débits WAN déjà présents.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TypedDict


class LanPortStatsFailure:
    """Le relevé de statistiques de ce port a échoué. Pas une mesure à zéro."""


LAN_PORT_STATS_FAILED = LanPortStatsFailure()

_NAME_REJECTED = set("{}<>")


class LanPortState(TypedDict):
    """État retenu d'un port. Pas de liste d'adresses ni de nom d'hôte."""

    id: int
    name: str | None
    link: str | None
    speed: object
    stats: object


def normalize_lan_port(raw: Mapping[str, object]) -> LanPortState | None:
    """Retourne un port utilisable, ou None si l'identifiant n'est pas stable."""
    port_id = raw.get("id")
    if isinstance(port_id, bool) or not isinstance(port_id, int) or not 0 <= port_id <= 255:
        return None
    link = raw.get("link")
    normalized: LanPortState = {
        "id": port_id,
        "name": _port_name(raw.get("name")),
        "link": link if isinstance(link, str) else None,
        "speed": raw.get("speed"),
        "stats": None,
    }
    return normalized


def _port_name(value: object) -> str | None:
    """Nom affiché fourni par la box. Un libellé vide ou ambigu reste anonyme."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped or len(stripped) > 64 or any(char in _NAME_REJECTED for char in stripped):
        return None
    return stripped


def lan_port_translation(port: Mapping[str, object], translation_key: str) -> tuple[str, dict[str, str]]:
    """Clé de traduction et libellé. Le nom de port n'est pas dans l'API documentée."""
    name = port.get("name")
    if isinstance(name, str) and name:
        return translation_key, {"port_name": name}
    return f"{translation_key}_unnamed", {"port_id": str(port.get("id", ""))}


def lan_port_link_up(port: Mapping[str, object] | None) -> bool:
    """Vrai seulement si un équipement est branché et le lien est monté."""
    return port is not None and port.get("link") == "up"


def lan_port_link_speed(port: Mapping[str, object] | None) -> int | None:
    """Vitesse négociée en Mbit/s. Un port éteint ne publie pas sa dernière vitesse."""
    if port is None or not lan_port_link_up(port):
        return None
    speed = port.get("speed")
    if isinstance(speed, bool):
        return None
    parsed: int | None = None
    if isinstance(speed, int):
        parsed = speed
    elif isinstance(speed, str) and speed.isdigit():
        parsed = int(speed)
    if parsed is None or parsed <= 0 or parsed > 100_000:
        return None
    return parsed


def lan_port_rate_kbps(stats: object, key: str) -> float | None:
    """Débit en kB/s. None si la mesure manque ; 0 reste un vrai zéro."""
    if not isinstance(stats, dict):
        return None
    value = stats.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value < 0:
        return None
    return round(float(value) / 1000, 2)
