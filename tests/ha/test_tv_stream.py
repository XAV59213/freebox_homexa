"""TV playback in Home Assistant: playlist parsing, opt-in, mocked stream."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freebox_homexa.tv_stream import (
    CONF_TV_HA_PLAYBACK,
    async_start_tv_stream,
    async_stop_tv_stream,
    is_allowed_tv_source,
    match_playlist_channel,
    parse_playlist,
    playback_available,
    sanitize_freebox_host,
    tv_ha_playback_enabled,
)

HOST = "freebox.test"
PLAYLIST = """#EXTM3U
#EXTINF:0,1 - TF1 HD
rtsp://mafreebox.freebox.fr/fbxtv_pub/stream?namespace=1&service=201&flavour=hd
#EXTINF:0,1 - TF1
rtsp://mafreebox.freebox.fr/fbxtv_pub/stream?namespace=1&service=201&flavour=sd
#EXTINF:0,2 - France 2
rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=202&flavour=sd
#EXTINF:0,10001 - Europe 1
#EXTVLCOPT:no-video
rtsp://mafreebox.freebox.fr/fbxtv_pub/stream?namespace=1&service=100001
#EXTINF:0,Bad
rtsp://evil.test/fbxtv_pub/stream?namespace=1&service=201&flavour=sd
#EXTINF:0,Also bad
http://freebox.test/freeboxtv/playlist.m3u
"""


def test_option_is_opt_in_and_host_is_sanitized():
    assert tv_ha_playback_enabled({}) is False
    assert tv_ha_playback_enabled({CONF_TV_HA_PLAYBACK: False}) is False
    assert tv_ha_playback_enabled({CONF_TV_HA_PLAYBACK: True}) is True
    assert sanitize_freebox_host("freebox.test") == "freebox.test"
    assert sanitize_freebox_host("http://freebox.test") is None
    assert sanitize_freebox_host("freebox.test/path") is None
    assert sanitize_freebox_host("") is None


def test_playlist_keeps_official_tv_sources_and_prefers_sd():
    channels = parse_playlist(PLAYLIST, HOST)
    assert [item.flavour for item in channels] == ["hd", "sd", "sd"]
    tf1 = match_playlist_channel(channels, "TF1.fr")
    assert tf1 is not None
    assert tf1.flavour == "sd"
    france2 = match_playlist_channel(channels, "France2.fr")
    assert france2 is not None
    assert france2.number == 2
    assert match_playlist_channel(channels, "Unknown.fr") is None
    assert is_allowed_tv_source(
        "rtsp://mafreebox.freebox.fr/fbxtv_pub/stream?namespace=1&service=201&flavour=sd",
        HOST,
    )
    assert not is_allowed_tv_source(
        "rtsp://evil.test/fbxtv_pub/stream?namespace=1&service=201&flavour=sd",
        HOST,
    )


async def test_info_and_start_require_opt_in(hass, hass_ws_client):
    from custom_components.freebox_homexa.tv_stream import async_register_tv_stream_websocket

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={},
    )
    entry.add_to_hass(hass)
    async_register_tv_stream_websocket(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "freebox_homexa/tv_stream_info"})
    response = await client.receive_json()
    assert response["result"] == {"enabled": False}
    await client.send_json_auto_id(
        {"type": "freebox_homexa/tv_stream_start", "channel_id": "TF1.fr"}
    )
    refused = await client.receive_json()
    assert refused["success"] is False
    assert refused["error"]["code"] == "not_allowed"
    assert playback_available(hass) is False


async def test_start_uses_mocked_playlist_and_stream(hass, hass_ws_client, caplog):
    from custom_components.freebox_homexa.tv_stream import async_register_tv_stream_websocket

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    async_register_tv_stream_websocket(hass)

    stream = MagicMock()
    stream.start = AsyncMock()
    stream.stop = AsyncMock()
    stream.endpoint_url.return_value = "/api/hls/synthetic-token/master_playlist.m3u8"
    provider = MagicMock()
    provider.recv = AsyncMock(return_value=True)
    stream.add_provider.return_value = provider

    with (
        patch(
            "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
            new=AsyncMock(return_value=PLAYLIST),
        ),
        patch(
            "custom_components.freebox_homexa.tv_stream._async_ensure_stream_component",
            new=AsyncMock(),
        ),
        patch(
            "homeassistant.components.stream.create_stream",
            return_value=stream,
        ) as create_stream,
    ):
        client = await hass_ws_client(hass)
        await client.send_json_auto_id({"type": "freebox_homexa/tv_stream_info"})
        info = await client.receive_json()
        assert info["result"]["enabled"] is True
        await client.send_json_auto_id(
            {"type": "freebox_homexa/tv_stream_start", "channel_id": "TF1.fr"}
        )
        started = await client.receive_json()
        assert started["success"] is True
        assert started["result"]["channel_id"] == "TF1.fr"
        assert started["result"]["url"].startswith("/api/hls/")
        create_stream.assert_called_once()
        source = create_stream.call_args.args[1]
        assert "flavour=sd" in source
        await client.send_json_auto_id({"type": "freebox_homexa/tv_stream_stop"})
        stopped = await client.receive_json()
        assert stopped["result"] == {"stopped": True}
        stream.stop.assert_awaited()

    joined = " ".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components.freebox_homexa")
    )
    assert "rtsp://" not in joined
    assert "mafreebox" not in joined
    assert "/api/hls/" not in joined


async def test_start_unknown_channel_and_fetch_errors(hass):
    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    with pytest.raises(ValueError):
        await async_start_tv_stream(hass, "Nope.fr")
    with patch(
        "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
        new=AsyncMock(return_value=PLAYLIST),
    ):
        with pytest.raises(LookupError):
            await async_start_tv_stream(hass, "M6.fr")
    await async_stop_tv_stream(hass)


async def test_tnt_options_store_opt_in_flag(hass):
    from homeassistant.data_entry_flow import FlowResultType

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={"tnt_channels": ["TF1.fr"], "home_poll_interval": 20},
    )
    entry.add_to_hass(hass)
    with patch.object(hass.config_entries, "async_reload", new=AsyncMock(return_value=True)):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": "tnt"}
        )
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {
                "tnt_channels_france": ["TF1.fr"],
                "tnt_channels_belgique": [],
                "tv_ha_playback": True,
            },
        )
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options["tv_ha_playback"] is True
    assert entry.options["home_poll_interval"] == 20


def test_playlist_parser_edge_cases_and_source_guards():
    from custom_components.freebox_homexa.tv_stream import playlist_http_url

    assert playlist_http_url(HOST).endswith("/freeboxtv/playlist.m3u")
    messy = (
        "#EXTM3U\n"
        "\n"
        "#EXTINF:0\n"
        "rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=203&flavour=ld\n"
        "#EXTINF:0,4 - Canal+\n"
        "#EXTVLCOPT:no-video\n"
        "rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=204&flavour=sd\n"
        "#EXTINF:0,Name only HD\n"
        "rtsp://user:pass@freebox.test/fbxtv_pub/stream?namespace=1&service=205&flavour=sd\n"
        "rtsp://freebox.test/other?service=1\n"
        "rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=abc&flavour=sd\n"
        "rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=206&flavour=xx\n"
        "#EXTINF:0,M6 (bas débit)\n"
        "rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=207\n"
    )
    channels = parse_playlist(messy, HOST)
    assert any(item.flavour == "ld" for item in channels)
    assert match_playlist_channel(channels, "M6.fr") is not None
    assert not is_allowed_tv_source("rtsp://freebox.test/fbxtv_pub/stream", HOST)
    assert sanitize_freebox_host("bad host") is None


async def test_playback_unavailable_when_host_invalid(hass):
    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": "bad host"},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    assert playback_available(hass) is False


async def test_fetch_playlist_and_stream_setup_paths(hass):
    from custom_components.freebox_homexa import tv_stream

    class _Resp:
        def __init__(self, status, text):
            self.status = status
            self._text = text

        async def text(self):
            return self._text

        def release(self):
            return None

    class _Session:
        def __init__(self, response):
            self._response = response

        async def get(self, url, allow_redirects=True):
            assert url.startswith("http://")
            assert allow_redirects is True
            return self._response

    with patch.object(tv_stream, "async_get_clientsession", return_value=_Session(_Resp(200, PLAYLIST))):
        assert "#EXTM3U" in await tv_stream.async_fetch_playlist(hass, HOST)
    with patch.object(tv_stream, "async_get_clientsession", return_value=_Session(_Resp(404, ""))):
        with pytest.raises(tv_stream.TvStreamError):
            await tv_stream.async_fetch_playlist(hass, HOST)
    with patch.object(tv_stream, "async_get_clientsession", return_value=_Session(_Resp(200, "nope"))):
        with pytest.raises(tv_stream.TvStreamError):
            await tv_stream.async_fetch_playlist(hass, HOST)

    hass.config.components.add("stream")
    await tv_stream._async_ensure_stream_component(hass)
    hass.config.components.remove("stream")
    with patch.object(tv_stream, "async_setup_component", new=AsyncMock(return_value=False)):
        with pytest.raises(tv_stream.TvStreamError):
            await tv_stream._async_ensure_stream_component(hass)
    with patch.object(tv_stream, "async_setup_component", new=AsyncMock(return_value=True)):
        await tv_stream._async_ensure_stream_component(hass)


async def test_playlist_fallback_success_does_not_warn(hass, caplog):
    import logging

    from custom_components.freebox_homexa import tv_stream

    class _Resp:
        def __init__(self, status, text):
            self.status = status
            self._text = text

        async def text(self):
            return self._text

        def release(self):
            return None

    class _Session:
        async def get(self, url, allow_redirects=True):
            if "freebox.test" in url:
                return _Resp(404, "")
            return _Resp(200, PLAYLIST)

    caplog.set_level(logging.DEBUG)
    with patch.object(tv_stream, "async_get_clientsession", return_value=_Session()):
        text = await tv_stream.async_fetch_playlist(hass, HOST)
    assert "#EXTM3U" in text
    warnings = [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.WARNING
        and record.name.startswith("custom_components.freebox_homexa")
    ]
    assert warnings == []
    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "HTTP 404" in joined
    assert HOST not in joined
    assert "http://" not in joined


async def test_playlist_failure_logs_http_status_without_host(hass, caplog):
    from custom_components.freebox_homexa import tv_stream

    class _Resp:
        status = 404

        async def text(self):
            return ""

        def release(self):
            return None

    class _Session:
        async def get(self, url, allow_redirects=True):
            return _Resp()

    with patch.object(tv_stream, "async_get_clientsession", return_value=_Session()):
        with pytest.raises(tv_stream.TvStreamError):
            await tv_stream.async_fetch_playlist(hass, HOST)
    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "HTTP 404" in joined
    assert "PlaylistFetchError" in joined
    assert HOST not in joined
    assert "http://" not in joined


async def test_hls_failure_returns_a_specific_french_message(hass, hass_ws_client):
    from custom_components.freebox_homexa.tv_stream import async_register_tv_stream_websocket

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    async_register_tv_stream_websocket(hass)
    stream = MagicMock()
    stream.start = AsyncMock()
    stream.stop = AsyncMock()
    provider = MagicMock()
    provider.recv = AsyncMock(return_value=False)
    stream.add_provider.return_value = provider
    with (
        patch(
            "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
            new=AsyncMock(return_value=PLAYLIST),
        ),
        patch(
            "custom_components.freebox_homexa.tv_stream._async_ensure_stream_component",
            new=AsyncMock(),
        ),
        patch("homeassistant.components.stream.create_stream", return_value=stream),
    ):
        client = await hass_ws_client(hass)
        await client.send_json_auto_id(
            {"type": "freebox_homexa/tv_stream_start", "channel_id": "France2.fr"}
        )
        failed = await client.receive_json()
    assert failed["success"] is False
    assert "convertir ce flux TV en HLS" in failed["error"]["message"]
    assert "Flux HLS indisponible" not in failed["error"]["message"]


async def test_go2rtc_playback_uses_udp_rtsp_and_skips_hls(hass):
    from types import SimpleNamespace

    from custom_components.freebox_homexa.tv_stream import (
        go2rtc_ffmpeg_source,
        register_tv_playback_camera,
    )

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    hass.config.components.add("go2rtc")

    class _Camera:
        entity_id = "camera.freebox_tv_home_assistant"

        def __init__(self) -> None:
            self.source = None
            self.camera_capabilities = SimpleNamespace(frontend_stream_types={"web_rtc"})

        def set_stream_source(self, source):
            self.source = source

        async def async_refresh_providers(self):
            return None

    camera = _Camera()
    register_tv_playback_camera(hass, entry.entry_id, camera)
    with (
        patch(
            "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
            new=AsyncMock(return_value=PLAYLIST),
        ),
        patch("homeassistant.components.stream.create_stream") as create_stream,
        patch(
            "custom_components.freebox_homexa.tv_stream.async_probe_tv_codecs",
            new=AsyncMock(return_value=("h264", ("aac",))),
        ),
    ):
        result = await async_start_tv_stream(hass, "France2.fr")
    assert result["mode"] == "webrtc"
    assert result["entity_id"] == "camera.freebox_tv_home_assistant"
    assert camera.source == go2rtc_ffmpeg_source(
        "rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=202&flavour=sd",
        "h264",
    )
    assert camera.source.startswith("ffmpeg:rtsp://")
    assert camera.source.endswith("#input=rtsp/udp#video=copy#audio=opus#async")
    assert " " not in camera.source
    assert "{input}" not in camera.source
    assert "tcp" not in camera.source
    create_stream.assert_not_called()
    await async_stop_tv_stream(hass)
    assert camera.source is None
    hass.config.components.remove("go2rtc")


async def test_go2rtc_does_not_fall_back_to_hls_when_webrtc_is_unavailable(hass):
    from types import SimpleNamespace

    from custom_components.freebox_homexa.tv_stream import (
        TvStreamError,
        register_tv_playback_camera,
    )

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    hass.config.components.add("go2rtc")

    class _Camera:
        entity_id = "camera.freebox_tv_home_assistant"

        def __init__(self) -> None:
            self.source = None
            self.camera_capabilities = SimpleNamespace(frontend_stream_types={"hls"})

        def set_stream_source(self, source):
            self.source = source

        async def async_refresh_providers(self):
            return None

    camera = _Camera()
    register_tv_playback_camera(hass, entry.entry_id, camera)
    stream = MagicMock()
    stream.start = AsyncMock()
    stream.stop = AsyncMock()
    stream.endpoint_url.return_value = "/api/hls/token/master_playlist.m3u8"
    provider = MagicMock()
    provider.recv = AsyncMock(return_value=True)
    stream.add_provider.return_value = provider
    with (
        patch(
            "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
            new=AsyncMock(return_value=PLAYLIST),
        ),
        patch(
            "custom_components.freebox_homexa.tv_stream._async_ensure_stream_component",
            new=AsyncMock(),
        ),
        patch("homeassistant.components.stream.create_stream", return_value=stream),
        patch(
            "custom_components.freebox_homexa.tv_stream.async_probe_tv_codecs",
            new=AsyncMock(return_value=("h264", ("aac",))),
        ),
    ):
        with pytest.raises(TvStreamError, match="go2rtc"):
            await async_start_tv_stream(hass, "France2.fr")
    assert camera.source is None
    await async_stop_tv_stream(hass)
    hass.config.components.remove("go2rtc")


async def test_tv_playback_camera_is_hidden_and_keeps_a_stable_unique_id(hass):
    from custom_components.freebox_homexa.camera import FreeboxTvPlaybackCamera

    camera = FreeboxTvPlaybackCamera(hass, "entry-tv")
    assert camera.unique_id == "entry-tv_tv_ha_playback"
    assert camera.entity_registry_visible_default is False
    camera.set_stream_source("ffmpeg:rtsp://freebox.test/fbxtv_pub/stream#video=copy#audio=aac")
    assert await camera.stream_source() == (
        "ffmpeg:rtsp://freebox.test/fbxtv_pub/stream#video=copy#audio=aac"
    )
    camera.set_stream_source(None)
    assert await camera.stream_source() is None
    from homeassistant.helpers.entity_platform import EntityPlatform
    from datetime import timedelta
    import logging

    platform = EntityPlatform(
        hass=hass,
        logger=logging.getLogger(__name__),
        domain="camera",
        platform_name="freebox_homexa",
        platform=None,
        scan_interval=timedelta(seconds=30),
        entity_namespace=None,
    )
    try:
        await platform.async_add_entities([camera])
        from custom_components.freebox_homexa.tv_stream import _tv_playback_camera

        assert _tv_playback_camera(hass, "entry-tv") is camera
    finally:
        await platform.async_reset()
    from custom_components.freebox_homexa.tv_stream import _tv_playback_camera

    assert _tv_playback_camera(hass, "entry-tv") is None


async def test_vlc_source_is_fbxtv_pub_and_is_not_logged(hass, hass_ws_client, caplog):
    from pathlib import Path

    from custom_components.freebox_homexa.tv_stream import async_register_tv_stream_websocket

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    async_register_tv_stream_websocket(hass)
    with patch(
        "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
        new=AsyncMock(return_value=PLAYLIST),
    ):
        client = await hass_ws_client(hass)
        await client.send_json_auto_id(
            {"type": "freebox_homexa/tv_stream_vlc", "channel_id": "France2.fr"}
        )
        reply = await client.receive_json()
    assert reply["success"] is True
    playlist = reply["result"]["playlist"]
    assert playlist.startswith("/api/freebox_homexa/tv_vlc/")
    assert "rtsp://" not in playlist
    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "rtsp://" not in joined
    assert "fbxtv_pub" not in joined

    playlist = (Path(__file__).resolve().parents[1] / "fixtures" / "freebox_playlist.m3u").read_text()
    with patch(
        "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
        new=AsyncMock(return_value=playlist),
    ):
        await client.send_json_auto_id(
            {"type": "freebox_homexa/tv_stream_vlc", "channel_id": "TF1.fr"}
        )
        refused = await client.receive_json()
    assert refused["success"] is False
    assert "antenne TNT" in refused["error"]["message"]
    assert "fbxdvb" not in refused["error"]["message"]


async def test_vlc_playlist_view_serves_m3u_without_logging_the_stream(
    hass, hass_ws_client, hass_client_no_auth, caplog
):
    from custom_components.freebox_homexa.tv_stream import async_register_tv_stream_websocket

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "http", {})
    async_register_tv_stream_websocket(hass)
    with patch(
        "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
        new=AsyncMock(return_value=PLAYLIST),
    ):
        ws = await hass_ws_client(hass)
        await ws.send_json_auto_id(
            {"type": "freebox_homexa/tv_stream_vlc", "channel_id": "France2.fr"}
        )
        reply = await ws.receive_json()
    client = await hass_client_no_auth()
    response = await client.get(reply["result"]["playlist"])
    body = await response.text()
    assert response.status == 200
    assert body.startswith("#EXTM3U")
    assert "/fbxtv_pub/" in body
    missing = await client.get("/api/freebox_homexa/tv_vlc/not-a-real-token-value")
    assert missing.status == 404
    joined = " ".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components.freebox_homexa")
    )
    assert "rtsp://" not in joined


async def test_tnt_only_channel_asks_for_an_antenna_without_opening_fbxdvb(hass, hass_ws_client):
    from pathlib import Path

    from custom_components.freebox_homexa.tv_stream import async_register_tv_stream_websocket

    playlist = (Path(__file__).resolve().parents[1] / "fixtures" / "freebox_playlist.m3u").read_text()
    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": "mafreebox.freebox.fr"},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    async_register_tv_stream_websocket(hass)
    with (
        patch(
            "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
            new=AsyncMock(return_value=playlist),
        ),
        patch("homeassistant.components.stream.create_stream") as create_stream,
    ):
        client = await hass_ws_client(hass)
        await client.send_json_auto_id(
            {"type": "freebox_homexa/tv_stream_start", "channel_id": "TF1.fr"}
        )
        failed = await client.receive_json()
    assert failed["success"] is False
    assert "antenne TNT" in failed["error"]["message"]
    assert "Flux HLS indisponible" not in failed["error"]["message"]
    create_stream.assert_not_called()


async def test_websocket_start_error_paths(hass, hass_ws_client):
    from custom_components.freebox_homexa.tv_stream import async_register_tv_stream_websocket

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    async_register_tv_stream_websocket(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "freebox_homexa/tv_stream_start", "channel_id": ""})
    empty = await client.receive_json()
    assert empty["success"] is False
    await client.send_json_auto_id(
        {"type": "freebox_homexa/tv_stream_start", "channel_id": "Nope.fr"}
    )
    missing = await client.receive_json()
    assert missing["error"]["code"] == "not_found"
    with patch(
        "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
        new=AsyncMock(side_effect=RuntimeError("playlist_unavailable")),
    ):
        await client.send_json_auto_id(
            {"type": "freebox_homexa/tv_stream_start", "channel_id": "TF1.fr"}
        )
        failed = await client.receive_json()
        assert failed["error"]["code"] == "home_assistant_error"
        assert "Playlist TV Freebox indisponible" in failed["error"]["message"]
    await async_stop_tv_stream(hass)


def test_ffprobe_codecs_and_go2rtc_source_follow_the_video_codec():
    from custom_components.freebox_homexa.tv_stream import (
        go2rtc_ffmpeg_source,
        parse_ffprobe_codecs,
    )

    video, audio = parse_ffprobe_codecs(
        {
            "streams": [
                {"codec_type": "video", "codec_name": "h264"},
                {"codec_type": "audio", "codec_name": "aac"},
                {"codec_type": "audio", "codec_name": "aac"},
                {"codec_type": "subtitle", "codec_name": "dvb_teletext"},
            ]
        }
    )
    assert video == "h264"
    assert audio == ("aac",)
    source = go2rtc_ffmpeg_source("rtsp://freebox.test/fbxtv_pub/stream", "mpeg2video")
    assert source == "ffmpeg:rtsp://freebox.test/fbxtv_pub/stream#input=rtsp/udp#video=h264#audio=opus#async"
    assert " " not in source
    assert "{input}" not in source


def test_realistic_playlist_maps_france2_sd_and_tf1_tnt():
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "fixtures" / "freebox_playlist.m3u").read_text()
    channels = parse_playlist(text, "mafreebox.freebox.fr")
    france2 = match_playlist_channel(channels, "France2.fr")
    assert france2 is not None
    assert france2.flavour == "sd"
    assert "service=201" in france2.source
    assert "/fbxtv_pub/" in france2.source
    tf1 = match_playlist_channel(channels, "TF1.fr")
    assert tf1 is not None
    assert "/fbxdvb/" in tf1.source
    mixed = parse_playlist(
        text
        + "\n#EXTINF:0,1 - TF1\n"
        + "rtsp://mafreebox.freebox.fr/fbxtv_pub/stream?namespace=1&service=118&flavour=sd\n",
        "mafreebox.freebox.fr",
    )
    tf1_iptv = match_playlist_channel(mixed, "TF1.fr")
    assert tf1_iptv is not None
    assert "/fbxtv_pub/" in tf1_iptv.source
    assert is_allowed_tv_source(
        "rtsp://192.168.1.10/fbxtv_pub/stream?namespace=1&service=201&flavour=sd",
        "mafreebox.freebox.fr",
    )
    assert is_allowed_tv_source(tf1.source, "mafreebox.freebox.fr")
    assert not is_allowed_tv_source(
        "rtsp://evil.test/fbxdvb/stream?sid=1537",
        "mafreebox.freebox.fr",
    )


def test_go2rtc_source_form_matches_builtin_server_rules():
    from custom_components.freebox_homexa.tv_stream import (
        describe_go2rtc_source,
        go2rtc_ffmpeg_source,
        go2rtc_rejects_source,
        redact_go2rtc_text,
    )

    old = (
        "ffmpeg:rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=201&flavour=sd"
        "#input=-rtsp_transport udp -i {input}#video=copy#audio=opus"
    )
    assert go2rtc_rejects_source(old) == "streams: source with spaces may be insecure"
    accepted = go2rtc_ffmpeg_source(
        "rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=201&flavour=sd",
        "h264",
    )
    assert go2rtc_rejects_source(accepted) is None
    assert describe_go2rtc_source(accepted) == "scheme=ffmpeg params=input=rtsp/udp,video=copy,audio=opus,async"
    assert "freebox.test" not in describe_go2rtc_source(accepted)
    from custom_components.freebox_homexa.tv_stream import redact_go2rtc_source

    redacted_source = redact_go2rtc_source(accepted)
    assert "freebox.test" not in redacted_source
    assert "[host]" in redacted_source
    assert "#input=rtsp/udp#video=copy#audio=opus#async" in redacted_source
    redacted = redact_go2rtc_text(
        "streams: source with spaces may be insecure rtsp://192.168.1.10/fbxtv_pub/stream?token=abc"
    )
    assert "192.168.1.10" not in redacted
    assert "rtsp://" not in redacted
    assert "token=abc" not in redacted
    assert "source with spaces" in redacted


async def test_france2_iptv_never_uses_fbxdvb_or_tnt_step(hass):
    from pathlib import Path

    from custom_components.freebox_homexa.tv_stream import (
        TvStreamError,
        async_resolve_tv_iptv_candidates,
    )

    playlist = (Path(__file__).resolve().parents[1] / "fixtures" / "freebox_playlist.m3u").read_text()
    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": "mafreebox.freebox.fr"},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
        new=AsyncMock(return_value=playlist),
    ):
        _entry_id, candidates = await async_resolve_tv_iptv_candidates(hass, "France2.fr")
        assert candidates
        assert all("/fbxtv_pub/" in item.source for item in candidates)
        assert all("/fbxdvb/" not in item.source for item in candidates)
        with pytest.raises(TvStreamError) as raised:
            await async_resolve_tv_iptv_candidates(hass, "TF1.fr")
    assert raised.value.step == "iptv"
    assert "fbxdvb" not in str(raised.value)


async def test_go2rtc_add_accept_and_reject_are_logged_without_secrets(hass, caplog):
    from types import SimpleNamespace

    from custom_components.freebox_homexa.tv_stream import (
        TvStreamError,
        async_start_tv_stream,
        async_stop_tv_stream,
        register_tv_playback_camera,
    )

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    hass.config.components.add("go2rtc")

    class _Camera:
        entity_id = "camera.freebox_tv_home_assistant"
        unique_id = f"{entry.entry_id}_tv_ha_playback"
        platform = SimpleNamespace(platform_name="freebox_homexa")

        def __init__(self) -> None:
            self.source = None
            self.camera_capabilities = SimpleNamespace(frontend_stream_types={"web_rtc"})

        def set_stream_source(self, source):
            self.source = source

        async def async_refresh_providers(self):
            return None

    class _Reject(Exception):
        def __init__(self) -> None:
            super().__init__("go2rtc request failed")
            self.status = 400
            self.body = (
                "streams: source with spaces may be insecure "
                "rtsp://192.168.1.44/fbxtv_pub/stream?token=secret-token"
            )

    class _Streams:
        def __init__(self) -> None:
            self.calls: list[tuple[str, list[str]]] = []
            self.error: Exception | None = None

        async def add(self, name: str, sources: list[str]) -> None:
            self.calls.append((name, list(sources)))
            if self.error is not None:
                raise self.error
            self.listed = {
                name: {
                    "producers": [
                        {"url": sources[0], "medias": None},
                        {"url": sources[1], "medias": None},
                    ]
                }
            }

        async def list(self) -> dict[str, object]:
            return getattr(self, "listed", {})

    streams = _Streams()
    go2rtc_entry = MockConfigEntry(domain="go2rtc", data={})
    go2rtc_entry.add_to_hass(hass)
    go2rtc_entry.runtime_data = SimpleNamespace(_rest_client=SimpleNamespace(streams=streams))

    camera = _Camera()
    register_tv_playback_camera(hass, entry.entry_id, camera)
    caplog.set_level("DEBUG")
    with (
        patch(
            "custom_components.freebox_homexa.tv_stream.async_fetch_playlist",
            new=AsyncMock(return_value=PLAYLIST),
        ),
        patch(
            "custom_components.freebox_homexa.tv_stream.async_probe_tv_codecs",
            new=AsyncMock(return_value=("h264", ("aac",))),
        ),
        patch("homeassistant.components.stream.create_stream") as create_stream,
    ):
        result = await async_start_tv_stream(hass, "France2.fr")
        assert result["mode"] == "webrtc"
        assert streams.calls
        name, sources = streams.calls[0]
        assert name == f"freebox_homexa_{entry.entry_id}_tv_ha_playback"
        assert sources[0].startswith("ffmpeg:rtsp://")
        assert sources[0].endswith("#input=rtsp/udp#video=copy#audio=opus#async")
        assert " " not in sources[0]
        assert sources[1] == f"ffmpeg:{name}#audio=opus#query=log_level=debug"
        create_stream.assert_not_called()

        streams.calls.clear()
        streams.error = _Reject()
        with pytest.raises(TvStreamError, match="go2rtc"):
            await async_start_tv_stream(hass, "France2.fr")
    assert camera.source is None
    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "scheme=ffmpeg params=input=rtsp/udp,video=copy,audio=opus,async" in joined
    assert "rtsp://[host]" in joined
    assert "HTTP 400" in joined
    assert "source with spaces may be insecure" in joined
    assert "192.168.1.44" not in joined
    assert "freebox.test" not in joined
    assert "secret-token" not in joined
    assert "producteurs=2" in joined
    await async_stop_tv_stream(hass)
    hass.config.components.remove("go2rtc")


async def test_probe_failure_is_logged_at_warning_without_url(hass, caplog):
    from custom_components.freebox_homexa.tv_stream import async_probe_tv_codecs

    caplog.set_level("WARNING")
    with patch(
        "custom_components.freebox_homexa.tv_stream._ffprobe_binary",
        return_value=None,
    ):
        video, audio = await async_probe_tv_codecs(
            hass, "rtsp://freebox.test/fbxtv_pub/stream?namespace=1&service=202"
        )
    assert video == "unknown"
    assert audio == ()
    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "ffprobe indisponible" in joined
    assert "rtsp://" not in joined
    assert "freebox.test" not in joined


async def test_client_playback_error_is_logged_redacted(hass, hass_ws_client, caplog):
    from custom_components.freebox_homexa.tv_stream import async_register_tv_stream_websocket

    entry = MockConfigEntry(
        domain="freebox_homexa",
        data={"host": HOST},
        options={CONF_TV_HA_PLAYBACK: True},
    )
    entry.add_to_hass(hass)
    async_register_tv_stream_websocket(hass)
    caplog.set_level("WARNING")
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {
            "type": "freebox_homexa/tv_stream_client_error",
            "detail": (
                "webrtc DESCRIBE failed rtsp://127.0.0.1:18554/"
                "freebox_homexa_entry?audio&source=ffmpeg:freebox_homexa_entry"
            ),
        }
    )
    reply = await client.receive_json()
    assert reply["success"] is True
    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "échec" in joined
    assert "127.0.0.1" not in joined
    assert "rtsp://" not in joined
    assert "18554" not in joined
