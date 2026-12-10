"""Config flow through HA's real flow manager, with the Freebox network mocked."""
import json
from unittest.mock import AsyncMock, patch

import aiohttp
import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = 'freebox_homexa'
HOST = 'freebox.test'
MAC = '00:00:00:00:00:01'
pytestmark = pytest.mark.usefixtures('enable_custom')


@pytest.fixture
def api():
    api = AsyncMock()
    api.system.get_config.return_value = {'mac': '00:00:00:00:00:01'}
    api.player.get_players.return_value = []
    return api


async def start(hass):
    with patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_USER})
    assert result['type'] == FlowResultType.FORM
    assert result['step_id'] == 'user'
    result = await hass.config_entries.flow.async_configure(result['flow_id'], {'host': HOST, 'port': 80})
    assert result['step_id'] == 'link'
    return result


async def finish_recovered_flow(hass, api, result):
    """After an asserted link error, fix its cause and complete that same HA flow."""
    api.open.side_effect = None
    api.system.get_config.side_effect = None
    api.player.get_players.side_effect = None
    with patch("custom_components.freebox_homexa.config_flow.get_api", return_value=api), \
         patch("custom_components.freebox_homexa.config_flow.get_hosts_list_if_supported", new=AsyncMock()), \
         patch("custom_components.freebox_homexa.config_flow.Store.async_save", new=AsyncMock()), \
         patch("custom_components.freebox_homexa.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["step_id"] == "lan_options"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == MAC
    return result


async def test_success(hass, api):
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api), \
         patch('custom_components.freebox_homexa.config_flow.get_hosts_list_if_supported', new=AsyncMock()), \
         patch('custom_components.freebox_homexa.config_flow.Store.async_save', new=AsyncMock()), \
         patch('custom_components.freebox_homexa.async_setup_entry', return_value=True):
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
        assert result['step_id'] == 'lan_options'
        api.close.assert_awaited_once()
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
        assert result['type'] == FlowResultType.CREATE_ENTRY
        assert result['data']['host'] == HOST
        assert result['result'].unique_id == MAC
        await hass.async_block_till_done()


@pytest.mark.parametrize('error', [TimeoutError(), aiohttp.ClientError(), OSError()])
async def test_network_failure_closes_and_no_entry(hass, api, error):
    api.open.side_effect = error
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
    assert result['errors'] == {'base': 'cannot_connect'}
    assert not hass.config_entries.async_entries(DOMAIN)
    api.close.assert_awaited_once()
    await finish_recovered_flow(hass, api, result)

async def test_duplicate_host(hass):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=HOST, data={'host': HOST, 'port': 80})
    entry.add_to_hass(hass)
    with patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result['flow_id'], {'host': HOST, 'port': 80})
    assert result['type'] == FlowResultType.ABORT
    assert result['reason'] == 'already_configured'


from freebox_api.exceptions import AuthorizationError, InvalidTokenError, InsufficientPermissionsError
from homeassistant.config_entries import SOURCE_REAUTH


@pytest.mark.parametrize('error,expected,cleanup', [
    (AuthorizationError('denied'), 'invalid_token', True),
    (AuthorizationError('timed out'), 'register_failed', False),
    (InvalidTokenError('invalid'), 'invalid_token', True),
    (InsufficientPermissionsError('denied'), 'cannot_connect', False),
])
async def test_auth_failure_no_entry(hass, api, error, expected, cleanup):
    api.open.side_effect = error
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api), \
         patch('custom_components.freebox_homexa.config_flow.FreeboxFlowHandler._cleanup_invalid_token', new=AsyncMock()) as clean:
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
    assert result['errors'] == {'base': expected}
    assert clean.await_count == int(cleanup)
    assert not hass.config_entries.async_entries(DOMAIN)
    api.close.assert_awaited_once()
    await finish_recovered_flow(hass, api, result)

async def test_reauth_success_reloads_existing_entry(hass, api):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=HOST, data={'host': HOST, 'port': 80})
    entry.add_to_hass(hass)
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api), \
         patch('custom_components.freebox_homexa.config_flow.get_hosts_list_if_supported', new=AsyncMock()), \
         patch('custom_components.freebox_homexa.config_flow.Store.async_save', new=AsyncMock()), \
         patch.object(hass.config_entries, 'async_reload', new=AsyncMock(return_value=True)) as reload:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={
            'source': SOURCE_REAUTH, 'entry_id': entry.entry_id,
        }, data=entry.data)
        assert result['step_id'] == 'reauth_confirm'
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
        await hass.async_block_till_done()
        assert result['type'] == FlowResultType.ABORT
        assert result['reason'] == 'reauth_successful'
        reload.assert_awaited_once_with(entry.entry_id)
    assert entry.unique_id == MAC
    assert entry.data['host'] == HOST
    assert entry.data['port'] == 443
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    api.close.assert_awaited_once()


async def test_failed_probe_no_entry(hass, api):
    api.system.get_config.side_effect = TimeoutError()
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
    assert result['errors'] == {'base': 'cannot_connect'}
    assert not hass.config_entries.async_entries(DOMAIN)
    api.close.assert_awaited_once()
    await finish_recovered_flow(hass, api, result)

from types import SimpleNamespace
from homeassistant.config_entries import SOURCE_IGNORE, SOURCE_RECONFIGURE, SOURCE_ZEROCONF


def _discovery(host='192.0.2.10', domain='abcd.fbox.fr', https_port='443', uid='fbx-uid-1', announced=80):
    properties = {'api_domain': domain, 'https_port': https_port}
    if uid is not None:
        properties['uid'] = uid
    return SimpleNamespace(properties=properties, host=host, port=announced)


def _plant_token(hass, host):
    """Jeton synthétique complet : la sonde peut lire la MAC sans nouvel appairage."""
    from custom_components.freebox_homexa.router import resolve_token_file

    path = resolve_token_file(hass, host)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        'app_id': 'hass',
        'app_name': 'Home Assistant',
        'app_version': '28.8',
        'device_name': 'Home Assistant',
        'app_token': 'synthetic',
        'track_id': 1,
    }), encoding='utf-8')
    return path


def _entry_snapshot(entry):
    return (entry.entry_id, entry.unique_id, dict(entry.data), dict(entry.options))


def _progress_unique_id(hass, flow_id):
    return hass.config_entries.flow.async_get(flow_id)['context']['unique_id']


def _forget_token(hass, host):
    from custom_components.freebox_homexa.router import resolve_token_file

    resolve_token_file(hass, host).unlink(missing_ok=True)


def _clear_tokens(hass):
    """Le dossier de jetons de test est partagé entre les tests."""
    from custom_components.freebox_homexa.router import resolve_token_file

    folder = resolve_token_file(hass, "placeholder").parent
    if not folder.is_dir():
        return
    for path in folder.glob("*.conf"):
        path.unlink()


async def test_discovery_suggests_host_and_duplicate_aborts(hass, api):
    _clear_tokens(hass)
    info = SimpleNamespace(properties={'api_domain': 'freebox.test', 'https_port': '443'}, host='local.test', port=80)
    api.open.side_effect = TimeoutError()
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api) as get_api, \
         patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_ZEROCONF}, data=info)
    assert result['step_id'] == 'user'
    defaults = result['data_schema']({})
    assert defaults['host'] == 'freebox.test'
    assert defaults['port'] == 443
    assert _progress_unique_id(hass, result['flow_id']) == 'freebox.test'
    get_api.assert_not_called()
    hass.config_entries.flow.async_abort(result['flow_id'])
    entry = MockConfigEntry(domain=DOMAIN, unique_id='freebox.test', data={'host': 'freebox.test'},
                            options={'home_poll_interval': 15})
    entry.add_to_hass(hass)
    _plant_token(hass, 'freebox.test')
    api.open.side_effect = None
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_ZEROCONF}, data=info)
    assert result['type'] == FlowResultType.ABORT
    assert result['reason'] == 'already_configured'
    assert entry.unique_id == MAC
    assert entry.data['host'] == 'freebox.test'
    assert entry.options['home_poll_interval'] == 15
    _forget_token(hass, 'freebox.test')


async def test_discovery_updates_address_of_known_freebox(hass, api):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC,
        data={'host': 'old.test', 'port': 80, 'remote_code': 'synthetic'},
        options={'home_poll_interval': 15},
    )
    entry.add_to_hass(hass)
    _clear_tokens(hass)
    info = SimpleNamespace(properties={'api_domain': 'new.freebox.test', 'https_port': '80'}, host='192.0.2.10', port=80)
    _plant_token(hass, 'new.freebox.test')
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api), \
         patch('custom_components.freebox_homexa.async_setup_entry', return_value=True):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_ZEROCONF}, data=info)
        await hass.async_block_till_done()
    assert result['type'] == FlowResultType.ABORT
    assert result['reason'] == 'already_configured'
    assert entry.unique_id == MAC
    assert entry.data['host'] == 'new.freebox.test'
    assert entry.data['port'] == 80
    assert entry.data['remote_code'] == 'synthetic'
    assert entry.options['home_poll_interval'] == 15
    api.open.assert_awaited()
    assert api.open.await_args.args == ('new.freebox.test', '80')
    _forget_token(hass, 'new.freebox.test')


async def test_reauth_rejects_a_different_freebox(hass, api):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={'host': HOST, 'port': 80, 'remote_code': 'synthetic'})
    entry.add_to_hass(hass)
    api.system.get_config.return_value = {'mac': 'aa:bb:cc:dd:ee:ff'}
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={
            'source': SOURCE_REAUTH, 'entry_id': entry.entry_id,
        }, data=entry.data)
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
    assert result['type'] == FlowResultType.ABORT
    assert result['reason'] == 'wrong_account'
    assert entry.unique_id == MAC
    assert entry.data['remote_code'] == 'synthetic'
    assert entry.data['host'] == HOST


async def test_reconfigure_rejects_a_different_freebox(hass, api):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={'host': HOST, 'port': 80, 'remote_code': 'synthetic'})
    entry.add_to_hass(hass)
    api.system.get_config.return_value = {'mac': '00:00:00:00:00:02'}
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_RECONFIGURE, 'entry_id': entry.entry_id})
        assert result['step_id'] == 'reconfigure'
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {'host': 'new.test', 'port': 80})
    assert result['type'] == FlowResultType.ABORT
    assert result['reason'] == 'wrong_account'
    assert entry.data['host'] == HOST
    assert entry.data['remote_code'] == 'synthetic'
    assert entry.unique_id == MAC
    api.close.assert_awaited()


@pytest.mark.parametrize("cannot_unlink", [False, True])
async def test_invalid_token_cleanup_only_synthetic_file(hass, api, tmp_path, cannot_unlink):
    from unittest.mock import Mock
    token = tmp_path / "synthetic-token.json"
    token.write_text("synthetic test data, not a credential")
    path = Mock()
    path.unlink.side_effect = PermissionError("synthetic") if cannot_unlink else lambda **kw: token.unlink(**kw)
    api.open.side_effect = InvalidTokenError("synthetic invalid")
    with patch("custom_components.freebox_homexa.config_flow.get_api", return_value=api), \
         patch("custom_components.freebox_homexa.config_flow.resolve_token_file", return_value=path):
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["errors"] == {"base": "invalid_token"}
    assert token.exists() == cannot_unlink
    path.unlink.assert_called_once_with(missing_ok=True)
    api.close.assert_awaited_once()
    await finish_recovered_flow(hass, api, result)

async def test_optional_player_failure_and_unknown_probe_error(hass, api):
    api.player.get_players.side_effect = TimeoutError
    with patch("custom_components.freebox_homexa.config_flow.get_api", return_value=api), \
         patch("custom_components.freebox_homexa.config_flow.get_hosts_list_if_supported", new=AsyncMock()), \
         patch("custom_components.freebox_homexa.config_flow.Store.async_save", new=AsyncMock()):
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["step_id"] == "lan_options"
        hass.config_entries.flow.async_abort(result["flow_id"])
        api.system.get_config.side_effect = ValueError("synthetic invalid response")
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["errors"] == {"base": "unknown"}
    assert not hass.config_entries.async_entries(DOMAIN)
    assert api.close.await_count == 2
    await finish_recovered_flow(hass, api, result)

async def test_initial_codes_and_player_without_id(hass, api):
    api.player.get_players.return_value = [{"name": "Unavailable"}, {"id": 1, "name": "Test"}]
    with patch("custom_components.freebox_homexa.config_flow.get_api", return_value=api), \
         patch("custom_components.freebox_homexa.config_flow.get_hosts_list_if_supported", new=AsyncMock()), \
         patch("custom_components.freebox_homexa.config_flow.Store.async_save", new=AsyncMock()), \
         patch("custom_components.freebox_homexa.async_setup_entry", return_value=True):
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {
            "remote_code": " synthetic-shared "})
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == MAC
    assert result["data"]["remote_code"] == "synthetic-shared"
    assert result["options"]["remote_codes"] == {}
    assert "remote_code_1" not in result["options"]


async def test_reconfigure_same_freebox_updates_port_and_adopts_mac(hass, api):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=HOST, data={"host": HOST, "port": 80, "remote_code": "synthetic"},
                            options={"home_poll_interval": 20})
    entry.add_to_hass(hass)
    with patch("custom_components.freebox_homexa.config_flow.get_api", return_value=api), \
         patch.object(hass.config_entries, "async_reload", new=AsyncMock(return_value=True)) as reload:
        result = await hass.config_entries.flow.async_init(DOMAIN,
            context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": HOST, "port": 443})
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.unique_id == MAC
    assert entry.data["port"] == 443
    assert entry.data["host"] == HOST
    assert entry.data["remote_code"] == "synthetic"
    assert entry.options["home_poll_interval"] == 20
    reload.assert_awaited_once_with(entry.entry_id)


async def test_reconfigure_rejects_existing_duplicate_identity_without_mutation(hass):
    """Legacy/restored duplicate entries are a real manager input, not a mocked step."""
    first = MockConfigEntry(domain=DOMAIN, unique_id='freebox.test',
        data={'host': 'freebox.test', 'port': 80}, options={'home_poll_interval': 20})
    duplicate = MockConfigEntry(domain=DOMAIN, unique_id='freebox.test',
        data={'host': 'freebox.test', 'port': 81}, options={'home_poll_interval': 30})
    first.add_to_hass(hass)
    duplicate.add_to_hass(hass)
    before = [(entry.entry_id, entry.unique_id, dict(entry.data), dict(entry.options)) for entry in (first, duplicate)]
    with patch('custom_components.freebox_homexa.config_flow.get_api', new_callable=AsyncMock) as get_api, \
         patch.object(hass.config_entries, 'async_reload', new_callable=AsyncMock) as reload:
        result = await hass.config_entries.flow.async_init(DOMAIN,
            context={'source': 'reconfigure', 'entry_id': first.entry_id})
        result = await hass.config_entries.flow.async_configure(result['flow_id'],
            {'host': 'freebox.test', 'port': 80})
        assert result['type'] == FlowResultType.ABORT
        assert result['reason'] == 'already_configured'
        assert [(entry.entry_id, entry.unique_id, dict(entry.data), dict(entry.options)) for entry in (first, duplicate)] == before
        get_api.assert_not_called()
        reload.assert_not_called()


def test_normalize_api_port_maps_legacy_http_default():
    from custom_components.freebox_homexa.const import DEFAULT_PORT, normalize_api_port

    assert DEFAULT_PORT == 443
    assert normalize_api_port(None) == 443
    assert normalize_api_port(80) == 443
    assert normalize_api_port('80') == 443
    assert normalize_api_port(443) == 443
    assert normalize_api_port(47160) == 47160
    assert normalize_api_port(True) == 443


async def test_user_form_defaults_to_https_port(hass):
    with patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_USER})
    assert result['type'] == FlowResultType.FORM
    assert result['data_schema']({})['port'] == 443
    hass.config_entries.flow.async_abort(result['flow_id'])


@pytest.mark.parametrize('stored,expected', [(80, 443), (443, 443), (47160, 47160)])
async def test_user_form_normalizes_stored_port(hass, stored, expected):
    from custom_components.freebox_homexa.config_flow import STORAGE_KEY_CONFIG, Store

    original = Store.async_load

    async def load(store, *args, **kwargs):
        if getattr(store, 'key', None) == STORAGE_KEY_CONFIG:
            return {'host': HOST, 'port': stored}
        return await original(store, *args, **kwargs)

    with patch('custom_components.freebox_homexa.config_flow.Store.async_load', load):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_USER})
    assert result['data_schema']({})['host'] == HOST
    assert result['data_schema']({})['port'] == expected
    hass.config_entries.flow.async_abort(result['flow_id'])


async def test_submitted_port_80_opens_and_stores_443(hass, api):
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api), \
         patch('custom_components.freebox_homexa.config_flow.get_hosts_list_if_supported', new=AsyncMock()), \
         patch('custom_components.freebox_homexa.config_flow.Store.async_save', new=AsyncMock()), \
         patch('custom_components.freebox_homexa.async_setup_entry', return_value=True):
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
        assert result['step_id'] == 'lan_options'
        api.open.assert_awaited_with(HOST, '443')
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
        await hass.async_block_till_done()
    assert result['type'] == FlowResultType.CREATE_ENTRY
    assert result['data']['port'] == 443
    assert result['data']['host'] == HOST


async def test_ssl_wrong_version_is_a_translated_https_port_error(hass, api, caplog):
    api.open.side_effect = OSError(
        'Cannot connect to host freebox.test:80 ssl:default [SSL: WRONG_VERSION_NUMBER]'
    )
    with caplog.at_level('DEBUG'), \
         patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
    assert result['errors'] == {'base': 'wrong_https_port'}
    assert not hass.config_entries.async_entries(DOMAIN)
    api.close.assert_awaited_once()
    logged = [record.getMessage() for record in caplog.records if record.name.endswith('config_flow')]
    assert logged
    assert all('freebox.test' not in message for message in logged)
    await finish_recovered_flow(hass, api, result)


async def test_ssl_wrong_version_in_the_cause_uses_the_same_error(hass, api):
    failure = aiohttp.ClientError('connect failed')
    failure.__cause__ = OSError('[SSL: WRONG_VERSION_NUMBER]')
    api.open.side_effect = failure
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(result['flow_id'], {})
    assert result['errors'] == {'base': 'wrong_https_port'}
    assert not hass.config_entries.async_entries(DOMAIN)


@pytest.mark.parametrize('stored,expected', [(80, 443), (443, 443), (47160, 47160)])
async def test_reconfigure_form_normalizes_port_default(hass, stored, expected):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={'host': HOST, 'port': stored})
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={'source': SOURCE_RECONFIGURE, 'entry_id': entry.entry_id},
    )
    assert result['step_id'] == 'reconfigure'
    assert result['data_schema']({})['port'] == expected
    hass.config_entries.flow.async_abort(result['flow_id'])


async def test_reconfigure_port_80_is_saved_as_443(hass, api):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=HOST,
        data={'host': HOST, 'port': 80, 'remote_code': 'synthetic'},
        options={'home_poll_interval': 20},
    )
    entry.add_to_hass(hass)
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api), \
         patch.object(hass.config_entries, 'async_reload', new=AsyncMock(return_value=True)):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_RECONFIGURE, 'entry_id': entry.entry_id},
        )
        result = await hass.config_entries.flow.async_configure(
            result['flow_id'], {'host': HOST, 'port': 80},
        )
        await hass.async_block_till_done()
    assert result['type'] == FlowResultType.ABORT
    assert result['reason'] == 'reconfigure_successful'
    assert entry.data['port'] == 443
    assert entry.data['host'] == HOST
    assert entry.data['remote_code'] == 'synthetic'
    assert entry.options['home_poll_interval'] == 20
    assert entry.unique_id == MAC
    assert api.open.await_args.args == (HOST, '443')


async def test_reconfigure_ssl_wrong_version_is_translated(hass, api):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC,
        data={'host': HOST, 'port': 443, 'remote_code': 'synthetic'},
        options={'home_poll_interval': 20},
    )
    entry.add_to_hass(hass)
    api.open.side_effect = OSError('[SSL: WRONG_VERSION_NUMBER]')
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_RECONFIGURE, 'entry_id': entry.entry_id},
        )
        result = await hass.config_entries.flow.async_configure(
            result['flow_id'], {'host': HOST, 'port': 8080},
        )
    assert result['type'] == FlowResultType.FORM
    assert result['errors'] == {'base': 'wrong_https_port'}
    assert entry.data['port'] == 443
    assert entry.data['remote_code'] == 'synthetic'
    assert entry.options['home_poll_interval'] == 20
    assert entry.unique_id == MAC


async def test_reconfigure_timeout_stays_cannot_connect(hass, api):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={'host': HOST, 'port': 443})
    entry.add_to_hass(hass)
    api.open.side_effect = TimeoutError()
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_RECONFIGURE, 'entry_id': entry.entry_id},
        )
        result = await hass.config_entries.flow.async_configure(
            result['flow_id'], {'host': HOST, 'port': 443},
        )
    assert result['errors'] == {'base': 'cannot_connect'}
    assert entry.data['port'] == 443


async def test_zeroconf_keeps_advertised_https_port(hass, api):
    _clear_tokens(hass)
    info = SimpleNamespace(
        properties={'api_domain': 'freebox.test', 'https_port': '80'},
        host='local.test',
        port=80,
    )
    api.open.side_effect = TimeoutError()
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api) as get_api, \
         patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_ZEROCONF}, data=info,
        )
    assert result['step_id'] == 'user'
    defaults = result['data_schema']({})
    assert defaults['host'] == 'freebox.test'
    assert defaults['port'] == 80
    # Pas de jeton : la découverte ne doit pas appeler open (nouvel appairage).
    get_api.assert_not_called()
    api.open.assert_not_called()
    hass.config_entries.flow.async_abort(result['flow_id'])


async def test_user_step_title_depends_on_existing_entries(hass, api):
    from homeassistant.helpers.translation import async_get_translations

    with patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        first = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_USER})
    assert first['step_id'] == 'user'
    french = await async_get_translations(hass, 'fr', 'config', {DOMAIN})
    english = await async_get_translations(hass, 'en', 'config', {DOMAIN})
    assert french[f'component.{DOMAIN}.config.step.user.title'] == 'Ajouter une Freebox'
    assert english[f'component.{DOMAIN}.config.step.user.title'] == 'Add a Freebox'
    assert '<' not in french[f'component.{DOMAIN}.config.step.user.title']
    assert '<' not in english[f'component.{DOMAIN}.config.step.user.title']
    hass.config_entries.flow.async_abort(first['flow_id'])

    MockConfigEntry(domain=DOMAIN, data={'host': 'already.test', 'port': 443}).add_to_hass(hass)
    with patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None), \
         patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        second = await hass.config_entries.flow.async_init(DOMAIN, context={'source': SOURCE_USER})
        assert second['step_id'] == 'user_another'
        assert second['data_schema']({})['port'] == 443
        second = await hass.config_entries.flow.async_configure(
            second['flow_id'], {'host': HOST, 'port': 443},
        )
    assert second['step_id'] == 'link'
    assert french[f'component.{DOMAIN}.config.step.user_another.title'] == 'Ajouter une autre Freebox'
    assert english[f'component.{DOMAIN}.config.step.user_another.title'] == 'Add another Freebox'
    for title in (
        french[f'component.{DOMAIN}.config.step.user_another.title'],
        english[f'component.{DOMAIN}.config.step.user_another.title'],
    ):
        assert '<' not in title and '>' not in title
    hass.config_entries.flow.async_abort(second['flow_id'])


async def test_zeroconf_reauth_and_reconfigure_steps_stay_distinct(hass, api):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={'host': HOST, 'port': 443})
    entry.add_to_hass(hass)
    _clear_tokens(hass)
    info = SimpleNamespace(
        properties={'api_domain': 'new.freebox.test', 'https_port': '47160'},
        host='local.test',
        port=80,
    )
    before = _entry_snapshot(entry)
    api.open.side_effect = TimeoutError()
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api) as get_api, \
         patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        discovered = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_ZEROCONF}, data=info,
        )
    assert discovered['type'] == FlowResultType.ABORT
    assert discovered['reason'] == 'already_configured'
    assert _entry_snapshot(entry) == before
    get_api.assert_not_called()
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1

    reauth = await hass.config_entries.flow.async_init(DOMAIN, context={
        'source': SOURCE_REAUTH, 'entry_id': entry.entry_id,
    }, data=dict(entry.data))
    assert reauth['step_id'] == 'reauth_confirm'
    hass.config_entries.flow.async_abort(reauth['flow_id'])

    reconfigure = await hass.config_entries.flow.async_init(
        DOMAIN, context={'source': SOURCE_RECONFIGURE, 'entry_id': entry.entry_id},
    )
    assert reconfigure['step_id'] == 'reconfigure'
    assert reconfigure['data_schema']({})['port'] == 443
    hass.config_entries.flow.async_abort(reconfigure['flow_id'])


async def test_https_port_error_translations_avoid_markup(hass):
    from homeassistant.helpers.translation import async_get_translations

    for language, snippet in (
        ('fr', 'port 443'),
        ('en', 'port 443'),
    ):
        translated = await async_get_translations(hass, language, 'config', {DOMAIN})
        message = translated[f'component.{DOMAIN}.config.error.wrong_https_port']
        assert 'WRONG_VERSION_NUMBER' in message
        assert snippet in message
        assert 'https_port' in message
        assert '/api_version' in message
        assert '<' not in message and '>' not in message


async def test_duplicate_zeroconf_announcements_collapse_to_one_flow(hass, api):
    _clear_tokens(hass)
    ipv4 = _discovery(host='192.0.2.10')
    ipv6 = _discovery(host='2001:db8::10')
    other_box = _discovery(host='192.0.2.20', domain='autre.fbox.fr', uid='fbx-uid-2')
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api) as get_api, \
         patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        first = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_ZEROCONF}, data=ipv4,
        )
        second = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_ZEROCONF}, data=ipv6,
        )
        third = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_ZEROCONF}, data=other_box,
        )
    assert first['type'] == FlowResultType.FORM
    assert first['step_id'] == 'user'
    assert _progress_unique_id(hass, first['flow_id']) == 'fbx-uid-1'
    assert second['type'] == FlowResultType.ABORT
    assert second['reason'] == 'already_in_progress'
    assert third['type'] == FlowResultType.FORM
    assert _progress_unique_id(hass, third['flow_id']) == 'fbx-uid-2'
    progress = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(progress) == 2
    assert {item['context'].get('unique_id') for item in progress} == {'fbx-uid-1', 'fbx-uid-2'}
    get_api.assert_not_called()
    api.open.assert_not_called()
    for flow_id in (first['flow_id'], third['flow_id']):
        hass.config_entries.flow.async_abort(flow_id)


async def test_ignore_discovery_then_reannounce_aborts(hass, api):
    _clear_tokens(hass)
    info = _discovery(host='192.0.2.10')
    again_info = _discovery(host='2001:db8::20')
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api), \
         patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        discovered = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_ZEROCONF}, data=info,
        )
    assert discovered['type'] == FlowResultType.FORM
    assert _progress_unique_id(hass, discovered['flow_id']) == 'fbx-uid-1'
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC, version=1, minor_version=3,
        data={'host': 'mafreebox.freebox.fr', 'port': 443, 'remote_code': 'synthetic'},
        options={'home_poll_interval': 15},
    )
    entry.add_to_hass(hass)
    before = _entry_snapshot(entry)
    hass.config_entries.flow.async_abort(discovered['flow_id'])
    with patch('custom_components.freebox_homexa.async_setup_entry', return_value=True):
        ignored = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_IGNORE},
            data={'unique_id': 'fbx-uid-1', 'title': 'Freebox'},
        )
        assert ignored['type'] == FlowResultType.CREATE_ENTRY
        assert ignored['result'].source == SOURCE_IGNORE
        assert ignored['result'].unique_id == 'fbx-uid-1'
        assert ignored['result'].unique_id != entry.unique_id
        assert _entry_snapshot(entry) == before
        with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api) as get_api:
            again = await hass.config_entries.flow.async_init(
                DOMAIN, context={'source': SOURCE_ZEROCONF}, data=again_info,
            )
    assert again['type'] == FlowResultType.ABORT
    assert again['reason'] == 'already_configured'
    assert _entry_snapshot(entry) == before
    get_api.assert_not_called()
    visible = hass.config_entries.async_entries(DOMAIN, include_ignore=False)
    assert [item.entry_id for item in visible] == [entry.entry_id]
    stored = hass.config_entries.async_entries(DOMAIN, include_ignore=True)
    assert {(item.unique_id, item.source) for item in stored} == {
        (MAC, entry.source),
        ('fbx-uid-1', SOURCE_IGNORE),
    }


@pytest.mark.parametrize('token_body', [None, '{', '{"app_token": "synthetic"}'])
async def test_existing_entry_and_failed_probe_abort_untouched(hass, api, token_body, caplog):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC,
        data={'host': 'mafreebox.freebox.fr', 'port': 443, 'remote_code': 'synthetic'},
        options={'home_poll_interval': 15},
    )
    entry.add_to_hass(hass)
    before = _entry_snapshot(entry)
    _clear_tokens(hass)
    if token_body is not None:
        path = _plant_token(hass, 'abcd.fbox.fr')
        path.write_text(token_body, encoding='utf-8')
    info = _discovery()
    with caplog.at_level('DEBUG'), \
         patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api) as get_api:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_ZEROCONF}, data=info,
        )
    assert result['type'] == FlowResultType.ABORT
    assert result['reason'] == 'already_configured'
    assert _entry_snapshot(entry) == before
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    get_api.assert_not_called()
    api.open.assert_not_called()
    logged = [
        record.getMessage()
        for record in caplog.records
        if record.name.endswith('config_flow')
    ]
    assert all('abcd.fbox.fr' not in message and 'synthetic' not in message for message in logged)
    assert all('http://' not in message and 'https://' not in message for message in logged)
    _forget_token(hass, 'abcd.fbox.fr')


async def test_saved_token_probe_failure_does_not_touch_entry(hass, api):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC,
        data={'host': 'old.test', 'port': 443, 'remote_code': 'synthetic'},
        options={'home_poll_interval': 15},
    )
    entry.add_to_hass(hass)
    before = _entry_snapshot(entry)
    _clear_tokens(hass)
    _plant_token(hass, 'abcd.fbox.fr')
    api.open.side_effect = TimeoutError()
    info = _discovery(https_port='47160')
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_ZEROCONF}, data=info,
        )
    assert result['type'] == FlowResultType.ABORT
    assert result['reason'] == 'already_configured'
    assert _entry_snapshot(entry) == before
    api.open.assert_awaited()
    assert api.open.await_args.args == ('abcd.fbox.fr', '47160')
    _forget_token(hass, 'abcd.fbox.fr')


async def test_discovered_other_freebox_keeps_existing_entry(hass, api):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC,
        data={'host': 'old.test', 'port': 443, 'remote_code': 'synthetic'},
        options={'home_poll_interval': 15},
    )
    entry.add_to_hass(hass)
    before = _entry_snapshot(entry)
    _clear_tokens(hass)
    _plant_token(hass, 'autre.fbox.fr')
    api.system.get_config.return_value = {'mac': 'aa:bb:cc:dd:ee:ff'}
    info = _discovery(domain='autre.fbox.fr', uid='fbx-uid-2')
    with patch('custom_components.freebox_homexa.config_flow.get_api', return_value=api), \
         patch('custom_components.freebox_homexa.config_flow.Store.async_load', return_value=None):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_ZEROCONF}, data=info,
        )
    assert result['type'] == FlowResultType.FORM
    assert result['step_id'] == 'user_another'
    flow = hass.config_entries.flow.async_get(result['flow_id'])
    assert flow['context']['unique_id'] == 'aa:bb:cc:dd:ee:ff'
    assert flow['context']['unique_id'] != entry.unique_id
    assert _entry_snapshot(entry) == before
    hass.config_entries.flow.async_abort(result['flow_id'])
    _forget_token(hass, 'autre.fbox.fr')
