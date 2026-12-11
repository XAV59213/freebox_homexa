"""Réparation lorsque le droit PVR manque sur l'application Homexa.

Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
"""
from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN


def pvr_permission_issue_id(entry_id: str) -> str:
    """Identifiant stable, sans hôte, jeton ni libellé d'appareil."""
    return f"{entry_id}_pvr_permission"


@callback
def async_pvr_permission_issue(hass: HomeAssistant, entry_id: str) -> None:
    ir.async_create_issue(
        hass,
        DOMAIN,
        pvr_permission_issue_id(entry_id),
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="pvr_permission",
    )


@callback
def async_clear_pvr_permission_issue(hass: HomeAssistant, entry_id: str) -> None:
    ir.async_delete_issue(hass, DOMAIN, pvr_permission_issue_id(entry_id))
