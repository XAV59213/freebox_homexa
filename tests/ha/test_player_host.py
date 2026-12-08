"""Adresse facultative du Player pour la télécommande réseau. Aucun appareil réel."""
import inspect
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freebox_homexa.button import FreeboxPlayerRemoteButton
from custom_components.freebox_homexa.const import normalize_player_host, option_player_host
from custom_components.freebox_homexa.player_airmedia import _press_ok
from custom_components.freebox_homexa.player_remote import async_send_player_keys

DOMAIN = "freebox_homexa"
CODE = "12345678"
HOST = "Freebox-Player.home"
IPV4 = "192.0.2.10"


class FakeRemote:
    """Imite Remote.set_player_host sans réseau."""

    def __init__(self) -> None:
        self.player_host = "Freebox-Player.local"
        self.events: list[tuple[str, str | None]] = []
        self.keys: list[str] = []

    def set_player_host(
        self,
        access_m: str | None = None,
        host: str | None = None,
        player_id: int | None = None,
    ) -> None:
        assert player_id is None
        self.events.append(("host" if access_m == "host" else "local", host))
        if access_m == "host" and host is not None:
            self.player_host = host
        else:
            self.player_host = "Freebox-Player.local"

    async def send_key(
        self, code: str, key: str, long_press: bool = False, repeat: int = 0
    ) -> bool:
        assert code == CODE
        self.events.append(("key", key))
        self.keys.append(key)
        return True


def _entry(hass, options: dict[str, object]):
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "freebox.test", "port": 443}, options=options)
    entry.add_to_hass(hass)
    return entry


def _router(hass, entry, remote: FakeRemote):
    return SimpleNamespace(
        hass=hass,
        entry_id=entry.entry_id,
        mac="00:00:00:00:00:01",
        player_identifiers=set(),
        _api=SimpleNamespace(remote=remote),
    )


@pytest.mark.parametrize("value", [None, "", "   ", "\t"])
def test_empty_player_host_is_unset(value: object) -> None:
    assert normalize_player_host(value) == ""


@pytest.mark.parametrize(
    ("raw", "cleaned"),
    [
        ("Freebox-Player.home", "Freebox-Player.home"),
        ("  Freebox-Player.home  ", "Freebox-Player.home"),
        ("192.0.2.10", "192.0.2.10"),
        ("[2001:db8::10]", "[2001:db8::10]"),
        ("Player", "Player"),
    ],
)
def test_player_host_strips_valid_values(raw: str, cleaned: str) -> None:
    assert normalize_player_host(raw) == cleaned


@pytest.mark.parametrize(
    "raw",
    [
        "http://192.0.2.10",
        "https://Freebox-Player.home",
        "192.0.2.10/pub/remote_control",
        "192.0.2.10:80",
        "Freebox Player.home",
        "192.0.2",
        "2001:db8::10",
        "-bad.home",
        "bad-.home",
        "player.",
        ".player",
        "a..b",
        1,
        True,
    ],
)
def test_player_host_rejects_scheme_path_and_junk(raw: object) -> None:
    with pytest.raises(ValueError) as caught:
        normalize_player_host(raw)
    assert "192.0.2" not in str(caught.value)
    assert "Freebox" not in str(caught.value)
    assert "http" not in str(caught.value)


def test_installed_sdk_set_player_host_signature() -> None:
    from freebox_api.api.remote import Remote

    signature = inspect.signature(Remote.set_player_host)
    assert list(signature.parameters) == ["self", "access_m", "host", "player_id"]
    assert signature.parameters["access_m"].default is None
    assert signature.parameters["host"].default is None
    remote = Remote.__new__(Remote)
    Remote.set_player_host(remote, access_m="host", host=HOST)
    assert remote.player_host == HOST
    Remote.set_player_host(remote)
    assert remote.player_host == "Freebox-Player.local"


async def test_empty_option_does_not_call_set_player_host(hass, caplog) -> None:
    entry = _entry(hass, {"remote_code": CODE})
    remote = FakeRemote()
    router = _router(hass, entry, remote)
    with caplog.at_level(logging.DEBUG):
        failures = await async_send_player_keys(router, CODE, ["power", "ok"], player_id=1)
    assert failures == []
    assert remote.keys == ["power", "ok"]
    assert [event[0] for event in remote.events] == ["key", "key"]
    assert HOST not in caplog.text
    assert IPV4 not in caplog.text


async def test_set_option_calls_set_player_host_before_keys(hass, caplog) -> None:
    entry = _entry(hass, {"remote_code": CODE, "player_host": f"  {HOST}  "})
    remote = FakeRemote()
    router = _router(hass, entry, remote)
    with caplog.at_level(logging.DEBUG):
        failures = await async_send_player_keys(router, CODE, ["power"], player_id=1)
    assert failures == []
    assert remote.events == [("host", HOST), ("key", "power")]
    assert HOST not in caplog.text


async def test_per_player_host_overrides_the_shared_address(hass, caplog) -> None:
    entry = _entry(hass, {
        "remote_code": CODE,
        "player_host": HOST,
        "player_hosts": {"2": IPV4},
    })
    remote = FakeRemote()
    router = _router(hass, entry, remote)
    with caplog.at_level(logging.DEBUG):
        await async_send_player_keys(router, CODE, ["power"], player_id=2)
        await async_send_player_keys(router, CODE, ["ok"], player_id=3)
    assert remote.events == [("host", IPV4), ("key", "power"), ("host", HOST), ("key", "ok")]
    assert IPV4 not in caplog.text
    assert HOST not in caplog.text


async def test_clearing_the_option_restores_the_default_host_once(hass) -> None:
    entry = _entry(hass, {"remote_code": CODE, "player_host": HOST})
    remote = FakeRemote()
    router = _router(hass, entry, remote)
    await async_send_player_keys(router, CODE, ["power"], player_id=1)
    hass.config_entries.async_update_entry(entry, options={"remote_code": CODE})
    await async_send_player_keys(router, CODE, ["power"], player_id=1)
    await async_send_player_keys(router, CODE, ["ok"], player_id=1)
    assert ("local", None) in remote.events
    assert remote.events[-1] == ("key", "ok")
    assert remote.player_host == "Freebox-Player.local"
    assert sum(1 for kind, _host in remote.events if kind == "local") == 1


async def test_power_button_and_play_media_ok_use_the_player_address(hass, caplog) -> None:
    entry = _entry(hass, {"remote_code": CODE, "player_hosts": {"1": IPV4}})
    remote = FakeRemote()
    router = _router(hass, entry, remote)
    button = FreeboxPlayerRemoteButton(
        router, {"id": 1, "reachable": True}, entry, "power", "Power", "mdi:power", True
    )
    with caplog.at_level(logging.DEBUG):
        await button.async_press()
        assert await _press_ok(router, 1) is True
    assert remote.events == [("host", IPV4), ("key", "power"), ("host", IPV4), ("key", "ok")]
    assert option_player_host(entry, 1) == IPV4
    assert option_player_host(entry, None) is None
    assert IPV4 not in caplog.text


async def _general(hass, entry):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "general"}
    )


async def test_options_flow_rejects_invalid_player_host_then_saves_a_clean_one(hass, caplog) -> None:
    entry = _entry(hass, {"remote_code": "synthetic", "tnt_channels": ["TF1.fr"]})
    with caplog.at_level(logging.DEBUG), patch.object(
        hass.config_entries, "async_reload", new=AsyncMock(return_value=True)
    ) as reload:
        result = await _general(hass, entry)
        assert "player_host" in result["data_schema"]({})
        for bad in ("http://192.0.2.10", "192.0.2.10/tv", "192.0.2.10:80", "not a host"):
            result = await hass.config_entries.options.async_configure(
                result["flow_id"], {"player_host": bad}
            )
            assert result["type"] == FlowResultType.FORM
            assert result["errors"] == {"player_host": "invalid_player_host"}
            assert "player_host" not in entry.options
            assert entry.options["tnt_channels"] == ["TF1.fr"]
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"player_host": f"  {HOST}  "}
        )
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options["player_host"] == HOST
    assert entry.options["remote_code"] == "synthetic"
    assert entry.options["tnt_channels"] == ["TF1.fr"]
    assert "player_host" not in entry.data
    assert IPV4 not in caplog.text
    assert HOST not in caplog.text
    reload.assert_awaited()


async def test_several_players_keep_a_field_per_id_like_the_remote_code(hass) -> None:
    entry = _entry(hass, {"player_host_9": "192.0.2.9", "player_hosts": {"9": "192.0.2.9"}})
    api = AsyncMock()
    api.player.get_players.return_value = [
        {"id": 2, "device_name": "Salon"},
        {"id": 3, "device_name": "Chambre"},
    ]
    entry.runtime_data = SimpleNamespace(_api=api)
    with patch.object(hass.config_entries, "async_reload", new=AsyncMock(return_value=True)):
        result = await _general(hass, entry)
        schema = result["data_schema"]({})
        assert "player_host_2" in schema
        assert "player_host_3" in schema
        assert "player_host_9" not in schema
        assert "player_host_2" in result["description_placeholders"]["player_codes"]
        assert "remote_code_2" in result["description_placeholders"]["player_codes"]
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"player_host_2": "http://192.0.2.10"}
        )
        assert result["errors"] == {"player_host_2": "invalid_player_host"}
        assert entry.options["player_hosts"]["9"] == "192.0.2.9"
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"player_host": HOST, "player_host_2": f" {IPV4} "}
        )
        await hass.async_block_till_done()
    assert entry.options["player_host"] == HOST
    assert entry.options["player_host_2"] == IPV4
    assert entry.options["player_host_9"] == "192.0.2.9"
    assert entry.options["player_hosts"]["2"] == IPV4
    assert entry.options["player_hosts"]["9"] == "192.0.2.9"
    assert "player_host_3" not in entry.options
    assert option_player_host(entry, 2) == IPV4
    assert option_player_host(entry, 3) == HOST
    assert option_player_host(entry, 9) == "192.0.2.9"


async def test_single_player_uses_the_shared_address_and_keeps_a_private_key(hass) -> None:
    entry = _entry(hass, {"player_host_17": IPV4})
    api = AsyncMock()
    api.player.get_players.return_value = [{"id": 17, "name": "Salon"}]
    entry.runtime_data = SimpleNamespace(_api=api)
    with patch.object(hass.config_entries, "async_reload", new=AsyncMock(return_value=True)):
        result = await _general(hass, entry)
        schema = result["data_schema"]({})
        assert schema["player_host"] == IPV4
        assert "player_host_17" not in schema
        assert result["description_placeholders"]["player_codes"] == ""
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"player_host": "  freebox-player.local  "}
        )
        await hass.async_block_till_done()
    assert entry.options["player_host"] == "freebox-player.local"
    assert entry.options["player_host_17"] == "freebox-player.local"
    assert option_player_host(entry, 17) == "freebox-player.local"


async def test_initial_setup_rejects_then_stores_the_player_address(hass) -> None:
    api = AsyncMock()
    api.system.get_config.return_value = {"mac": "00:00:00:00:00:01"}
    api.player.get_players.return_value = [{"id": 1, "name": "Salon"}]
    with patch("custom_components.freebox_homexa.config_flow.Store.async_load", return_value=None), \
         patch("custom_components.freebox_homexa.config_flow.get_api", return_value=api), \
         patch("custom_components.freebox_homexa.config_flow.get_hosts_list_if_supported", new=AsyncMock()), \
         patch("custom_components.freebox_homexa.config_flow.Store.async_save", new=AsyncMock()), \
         patch("custom_components.freebox_homexa.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": "freebox.test", "port": 443}
        )
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["step_id"] == "lan_options"
        assert "player_host" in result["data_schema"]({})
        assert "player_host_1" not in result["data_schema"]({})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"player_host": "http://192.0.2.10"}
        )
        assert result["errors"] == {"player_host": "invalid_player_host"}
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"player_host": f" {IPV4} "}
        )
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["options"]["player_host"] == IPV4
    assert "player_host" not in result["data"]
    assert "player_host_1" not in result["options"]
