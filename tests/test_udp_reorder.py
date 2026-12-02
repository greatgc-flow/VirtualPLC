"""Bounded UDP reply reordering on loopback (#106)."""

import socket
import time

import pytest

from test_m3_m4_raw import packet
from test_udp_fault_plan import plan, recv_udp
from virtual_plc import Server
from virtual_plc.codec import decode_request, encode_response


def read(serial):
    frame = packet("4E", "binary", serial=serial)
    return frame, encode_response(decode_request(frame), data=b"\x00\x00")


@pytest.fixture
def client():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.settimeout(2)
        yield sock


def test_reorder_defaults():
    faults = plan([{"action": {"type": "reorder"}}])
    assert faults.select(0x0401, peer="127.0.0.1") == {
        "type": "reorder", "hold_seconds": 1.0,
    }


@pytest.mark.parametrize("value", [
    0, -1, 61, True, "1", float("nan"), float("inf"), pytest.param(10**400, id="huge-int"),
])
def test_reorder_rejects_invalid_hold_seconds(value):
    with pytest.raises(ValueError, match=r"^hold_seconds must be in \(0, 60\]$"):
        plan([{"action": {"type": "reorder", "hold_seconds": value}}])


def test_reorder_rejects_extra_fields():
    with pytest.raises(ValueError, match="invalid UDP action fields for reorder"):
        plan([{"action": {"type": "reorder", "extra": 1}}])


@pytest.mark.parametrize("later_action", [None, "reorder", "duplicate"])
def test_reorder_releases_after_later_sends(client, later_action):
    steps = [{"action": {"type": "reorder", "hold_seconds": 10}}]
    if later_action is not None:
        steps.append({"match": {"nth": 2}, "action": {"type": later_action}})
    first, held = read(0x1234)
    second, later = read(0x2345)
    expected = [later + b"hook"] * (2 if later_action == "duplicate" else 1) + [held + b"hook"]
    with Server(listeners=[("udp", 0)], udp_fault_plan=plan(steps), udp_metrics=True,
                response_hook=lambda response: response + b"hook") as server:
        client.sendto(first, server.address)
        client.sendto(second, server.address)
        assert [client.recvfrom(8192)[0] for _ in expected] == expected
    metrics = server.get_udp_metrics()
    assert (metrics["received"], metrics["sent"]) == (2, len(expected))


@pytest.mark.parametrize("drop_later", [False, True])
def test_reorder_expires(client, drop_later):
    hold_seconds = 0.2
    client.settimeout(2)
    steps = [{"action": {"type": "reorder", "hold_seconds": hold_seconds}}]
    if drop_later:
        steps.append({"action": {"type": "drop"}})
    first, held = read(0x1234)
    second, _ = read(0x2345)
    with Server(listeners=[("udp", 0)], udp_fault_plan=plan(steps), udp_metrics=True) as server:
        started = time.monotonic()
        client.sendto(first, server.address)
        if drop_later:
            client.sendto(second, server.address)
        assert client.recvfrom(8192)[0] == held
        assert time.monotonic() - started >= hold_seconds
    metrics = server.get_udp_metrics()
    assert (metrics["sent"], metrics["fault_dropped"]) == (1, int(drop_later))


def test_reorder_holds_independently_by_peer_port(client):
    faults = plan([{"match": {"peer": "127.0.0.1"}, "times": 2,
                    "action": {"type": "reorder", "hold_seconds": 10}}])
    first, held = read(0x1234)
    other_first, other_held = read(0x2345)
    second, later = read(0x3456)
    with Server(listeners=[("udp", 0)], udp_fault_plan=faults) as server:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
            client.sendto(first, server.address)
            other.sendto(other_first, server.address)
            assert recv_udp(client, second, server.address) == later
            assert client.recvfrom(8192)[0] == held
            other.settimeout(0.05)
            with pytest.raises(socket.timeout):
                other.recvfrom(8192)
            other.settimeout(2)
            assert recv_udp(other, second, server.address) == later
            assert other.recvfrom(8192)[0] == other_held


def test_reorder_stop_discards_held_reply(client):
    faults = plan([{"action": {"type": "reorder", "hold_seconds": 10}}])
    frame, expected = read(0x1234)
    with Server(listeners=[("udp", 0)], udp_fault_plan=faults, udp_metrics=True) as server:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
            other.settimeout(2)
            client.sendto(frame, server.address)
            # A later reply to another port confirms the worker processed the hold.
            assert recv_udp(other, frame, server.address) == expected
        server.stop()
        assert server.get_udp_metrics()["sent"] == 1
        client.settimeout(0.15)
        with pytest.raises(socket.timeout):
            client.recvfrom(8192)
        server.start()
        client.settimeout(2)
        assert recv_udp(client, frame, server.address) == expected
    assert server.get_udp_metrics()["sent"] == 2
