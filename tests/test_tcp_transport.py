# tests/test_tcp_transport.py
import asyncio
import base64
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from custom_components.pecron_local.transport.tcp import TcpTransport
from custom_components.pecron_local.protocol import _build_packet, parse_packet
from custom_components.pecron_local.transport.base import TransportError


@pytest.fixture
def auth_key_b64():
    return base64.b64encode(b"0123456789abcdef").decode()


@pytest.fixture
def transport(auth_key_b64):
    return TcpTransport(host="192.168.1.100", auth_key_b64=auth_key_b64)


def test_transport_not_connected_initially(transport):
    assert not transport.connected


async def test_read_raises_transport_error_when_not_connected(transport):
    with pytest.raises(TransportError):
        await transport.read()


async def test_write_raises_transport_error_when_not_connected(transport):
    with pytest.raises(TransportError):
        await transport.write(data_point_id=40, value=True, ctrl_type="BOOL")


async def test_connect_failure_raises_transport_error(transport):
    with patch("asyncio.open_connection", side_effect=OSError("refused")):
        with pytest.raises(TransportError):
            await transport.connect()


async def test_disconnect_when_not_connected_is_safe(transport):
    await transport.disconnect()  # Should not raise


async def test_receive_escaped_packet_without_consuming_next_packet(transport):
    payload = b"\x11\xaa\x55\x22\xaa\xaa\x33\xaa"
    frame = _build_packet(1, 0x0014, payload)
    next_frame = _build_packet(2, 0x0014, b"next")
    transport._reader = asyncio.StreamReader()
    transport._reader.feed_data(frame + next_frame)
    transport._reader.feed_eof()

    assert parse_packet(await transport._recv_packet())["payload"] == payload
    assert await transport._recv_packet() == next_frame
