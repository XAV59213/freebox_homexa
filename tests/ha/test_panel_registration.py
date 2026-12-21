"""Régression : le panneau latéral reste enregistré après le vrai setup d'une entrée."""

from pathlib import Path
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freebox_homexa.const import (
    CONF_PANEL_ADMIN_ONLY,
    CONF_PANEL_ENABLED,
    CONF_PANEL_TITLE,
    DEFAULT_PANEL_ADMIN_ONLY,
    DEFAULT_PANEL_ENABLED,
    DEFAULT_PANEL_TITLE,
    DOMAIN,
    PANEL_URL_PATH,
)
from test_home_platforms import home_context


def _prepare_api(router: object) -> None:
    api = router._api
    api.system.get_config.return_value = {
        "mac": router.mac,
        "model_info": {"pretty_name": "Test", "name": "test"},
        "firmware_version": "4.9.0",
    }
    api.player.get_players.return_value = []
    api.tv.get_tv_channels.return_value = {}
    api.tv.get_tv_programs_by_date.return_value = {}


async def _setup_entry(hass: HomeAssistant, entry: MockConfigEntry, router: object) -> None:
    _prepare_api(router)
    with (
        patch("custom_components.freebox_homexa.async_setup", new=AsyncMock(return_value=True)),
        patch("custom_components.freebox_homexa.JSModuleRegistration.async_register", new=AsyncMock()),
        patch("custom_components.freebox_homexa.get_api", return_value=router._api),
        patch("custom_components.freebox_homexa.FreeboxRouter", return_value=router),
        patch.object(router, "update_all", new=AsyncMock()),
        patch.object(router, "update_home_devices", new=AsyncMock()),
        patch(
            "custom_components.freebox_homexa.tnt_coordinator.ProgrammeTntFrCoordinator._async_update_data",
            new=AsyncMock(return_value={}),
        ),
        patch("custom_components.freebox_homexa.async_setup_reminders", new=AsyncMock()),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()


async def test_real_setup_registers_panel_when_enabled(hass: HomeAssistant, home_context) -> None:
    router, _node = home_context
    entry = hass.config_entries.async_get_entry(router.entry_id)
    assert entry is not None
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_PANEL_ENABLED: True,
            CONF_PANEL_TITLE: "Freebox Homexa",
            CONF_PANEL_ADMIN_ONLY: False,
        },
    )
    await _setup_entry(hass, entry, router)
    # Pendant async_setup_entry, async_loaded_entries n'inclut pas encore l'entrée :
    # le panneau doit quand même être ajouté (including_entry).
    assert PANEL_URL_PATH in hass.data.get("frontend_panels", {})
    panel = hass.data["frontend_panels"][PANEL_URL_PATH]
    assert panel.sidebar_title == "Freebox Homexa"
    assert panel.require_admin is False
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert PANEL_URL_PATH not in hass.data.get("frontend_panels", {})


async def test_real_setup_keeps_panel_off_by_default(hass: HomeAssistant, home_context) -> None:
    router, _node = home_context
    entry = hass.config_entries.async_get_entry(router.entry_id)
    assert entry is not None
    await _setup_entry(hass, entry, router)
    assert PANEL_URL_PATH not in hass.data.get("frontend_panels", {})
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_panel_removed_when_option_turned_off(hass: HomeAssistant, home_context) -> None:
    router, _node = home_context
    entry = hass.config_entries.async_get_entry(router.entry_id)
    assert entry is not None
    hass.config_entries.async_update_entry(entry, options={CONF_PANEL_ENABLED: True})
    await _setup_entry(hass, entry, router)
    assert PANEL_URL_PATH in hass.data.get("frontend_panels", {})
    hass.config_entries.async_update_entry(entry, options={CONF_PANEL_ENABLED: False})
    with (
        patch("custom_components.freebox_homexa.async_setup", new=AsyncMock(return_value=True)),
        patch("custom_components.freebox_homexa.JSModuleRegistration.async_register", new=AsyncMock()),
        patch("custom_components.freebox_homexa.get_api", return_value=router._api),
        patch("custom_components.freebox_homexa.FreeboxRouter", return_value=router),
        patch.object(router, "update_all", new=AsyncMock()),
        patch.object(router, "update_home_devices", new=AsyncMock()),
        patch(
            "custom_components.freebox_homexa.tnt_coordinator.ProgrammeTntFrCoordinator._async_update_data",
            new=AsyncMock(return_value={}),
        ),
        patch("custom_components.freebox_homexa.async_setup_reminders", new=AsyncMock()),
    ):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert PANEL_URL_PATH not in hass.data.get("frontend_panels", {})
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def test_panel_script_exposes_ma_freebox_tab() -> None:
    source = (
        Path(__file__).resolve().parents[2]
        / "custom_components/freebox_homexa/frontend/freebox-homexa-panel.js"
    ).read_text(encoding="utf-8")
    assert 'box: "Ma Freebox"' in source
    assert 'PAGES = ["overview", "box"' in source
    assert 'navBox: "Ma box"' in source
    assert "detectBoxFamily" in source
    assert "history/history_during_period" in source
    assert "fbxgw7" in source
    assert "fbxgw8" in source
    assert "fbxgw9" in source
    assert "/freebox_homexa/img/delta_server.webp" in source
    assert "/freebox_homexa/img/delta_player.webp" in source
    assert "/freebox_homexa/img/pop_s.webp" in source
    img = Path(__file__).resolve().parents[2] / "custom_components/freebox_homexa/frontend/img"
    for name in ("delta_server.webp", "delta_player.webp", "pop_s.webp"):
        assert (img / name).is_file()


async def test_options_flow_includes_panel_defaults(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "freebox.test", "port": 443})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "general"}
    )
    defaults = {
        marker.schema: marker.default() if callable(marker.default) else marker.default
        for marker in result["data_schema"].schema
        if hasattr(marker, "schema")
    }
    assert defaults[CONF_PANEL_ENABLED] is DEFAULT_PANEL_ENABLED
    assert defaults[CONF_PANEL_TITLE] == DEFAULT_PANEL_TITLE
    assert defaults[CONF_PANEL_ADMIN_ONLY] is DEFAULT_PANEL_ADMIN_ONLY
