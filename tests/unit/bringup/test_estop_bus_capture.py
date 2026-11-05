"""S2 capture evidence with a fake SDK: no serial library or device access."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[3]
COMM_SUCCESS, COMM_RX_TIMEOUT, COMM_TX_FAIL, COMM_RX_CORRUPT = 0, -3001, -1001, -3002


@pytest.fixture
def capture(monkeypatch):
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    monkeypatch.setitem(
        sys.modules,
        "scservo_sdk",
        SimpleNamespace(COMM_SUCCESS=COMM_SUCCESS, COMM_RX_TIMEOUT=COMM_RX_TIMEOUT),
    )
    spec = importlib.util.spec_from_file_location(
        "estop_capture_under_test", REPO / "src/kedalion/lerobot_adapters/week0_hw.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Bus:
    def __init__(self, comm, received):
        self.comm, self.received = comm, received
        self.motors = {f"motor_{i}": SimpleNamespace(id=i) for i in range(1, 7)}
        self.model_ctrl_table = {"sts3215": {"Present_Position": (56, 2)}}
        self.port_handler = SimpleNamespace(readPort=lambda size: received)
        self.original_read = self.port_handler.readPort

    def _sync_read(self, addr, length, ids, *, num_retry, raise_on_error):
        assert (addr, length, ids, num_retry, raise_on_error) == (
            56,
            2,
            list(range(1, 7)),
            0,
            False,
        )
        self.port_handler.readPort(48)
        if isinstance(self.comm, Exception):
            raise self.comm
        return {}, self.comm


@pytest.mark.parametrize(
    ("comm", "received", "expected"),
    [
        (COMM_SUCCESS, b"all six replies", True),
        (COMM_RX_TIMEOUT, b"", False),
        (COMM_RX_TIMEOUT, b"later motor replies discarded by SDK", None),
        (COMM_TX_FAIL, b"", None),
        (COMM_RX_CORRUPT, b"noise", None),
    ],
)
def test_only_a_zero_byte_receive_timeout_proves_all_motors_absent(
    capture, comm, received, expected
):
    bus = Bus(comm, received)
    event = capture._estop_bus_read(bus)
    assert event == {
        "ok": expected,
        "requested_ids": list(range(1, 7)),
        "comm": comm,
        "received_bytes": len(received),
    }
    assert bus.port_handler.readPort is bus.original_read


def test_serial_exception_aborts_and_restores_the_reader(capture):
    bus = Bus(OSError("serial failure"), b"")
    with pytest.raises(OSError, match="serial failure"):
        capture._estop_bus_read(bus)
    assert bus.port_handler.readPort is bus.original_read


def test_each_bus_polls_independently_and_retains_two_post_release_reads(capture, monkeypatch):
    import threading

    barrier = threading.Barrier(2, timeout=2)
    calls = {"left": 0, "right": 0}
    events = [{"src": "operator", "t": 0, "event": "released"}]

    def read(bus):
        barrier.wait()  # a serial loop cannot let both buses reach this point
        calls[bus] += 1
        return {"ok": False, "requested_ids": [1, 2], "comm": COMM_RX_TIMEOUT, "received_bytes": 0}

    monkeypatch.setattr(capture, "_estop_bus_read", read)
    capture._capture_estop_buses({"left": "left", "right": "right"}, events)
    assert calls == {"left": 2, "right": 2}
    reads = [e for e in events if e["src"] == "bus"]
    assert len(reads) == 4
    assert all(e["t1"] >= e["t0"] > 0 and e["ok"] is False for e in reads)


def test_poll_thread_exception_aborts_capture(capture, monkeypatch):
    def read(bus):
        raise OSError("serial failure")

    monkeypatch.setattr(capture, "_estop_bus_read", read)
    with pytest.raises(OSError, match="serial failure"):
        capture._capture_estop_buses({"left": "left", "right": "right"}, [])
