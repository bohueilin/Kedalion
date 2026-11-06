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
    released = threading.Event()
    released.set()
    capture._capture_estop_buses({"left": "left", "right": "right"}, events, released, lambda: 0)
    assert calls == {"left": 2, "right": 2}
    reads = [e for e in events if e["src"] == "bus"]
    assert len(reads) == 4
    assert all(e["t1"] >= e["t0"] > 0 and e["ok"] is False for e in reads)


def test_poll_thread_exception_aborts_capture(capture, monkeypatch):
    def read(bus):
        raise OSError("serial failure")

    monkeypatch.setattr(capture, "_estop_bus_read", read)
    with pytest.raises(OSError, match="serial failure"):
        capture._capture_estop_buses(
            {"left": "left", "right": "right"}, [], capture.threading.Event(), lambda: None
        )


@pytest.mark.parametrize("row15", [False, True])
def test_capture_uses_table5_timeout_before_polling(capture, monkeypatch, tmp_path, row15):
    from kedalion.bringup.checks import p999_criterion
    from kedalion.exit_criteria import exit_record_path
    from tests.unit.bringup.test_bringup_estop import trace

    applied, sealed = {}, {}
    names = capture.FOLLOWERS
    if row15:
        for name in names:
            path = exit_record_path(tmp_path, p999_criterion(name))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture marker")
    expected = dict(zip(names, (0.012, 0.015) if row15 else (0.010, 0.010), strict=True))
    derived = []

    def timeouts(root, cfg, buses):
        derived.extend(buses)
        return {name: expected[name] for name in buses}

    monkeypatch.setattr(capture, "serial_timeouts_s", timeouts, raising=False)
    monkeypatch.setattr(
        capture,
        "apply_serial_timeout",
        lambda bus, value: applied.update({bus: value}),
        raising=False,
    )
    monkeypatch.setattr(capture, "_ports", lambda *args: dict.fromkeys(names, "port"))
    opened = iter(names)
    monkeypatch.setattr(capture, "open_feetech_bus", lambda *args: next(opened))
    monkeypatch.setattr(capture, "_confirm", lambda *args: None)
    monkeypatch.setattr(capture, "load_port_identities", lambda *args, **kwargs: {})
    monkeypatch.setattr(capture, "bind_ports", lambda *args: {"estop_mcu": "monitor"})
    monkeypatch.setattr(capture, "list_ports", SimpleNamespace(comports=lambda: []))
    monkeypatch.setattr(capture, "Serial", lambda *args: object())
    monkeypatch.setattr(
        capture.threading, "Thread", lambda **kwargs: SimpleNamespace(start=lambda: None)
    )
    monkeypatch.setattr(capture, "seal_measurement", lambda path, data: sealed.update(data))
    monkeypatch.setattr(capture, "_record", lambda *args, **kwargs: "PASS")
    monkeypatch.setattr(
        capture.Week0Config,
        "from_yaml",
        lambda path: SimpleNamespace(estop=SimpleNamespace(max_unreadable_ms=100)),
    )
    from kedalion.safety.liveness import LivenessConfig

    cfg = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
    monkeypatch.setattr(capture.LivenessConfig, "from_yaml", lambda path: cfg)

    def poll(buses, events, *args):
        assert applied == expected
        events.extend(trace())

    monkeypatch.setattr(capture, "_capture_estop_buses", poll)
    args = SimpleNamespace(
        root=tmp_path,
        supervising_human="Operator",
        session_dir=None,
        evidence_dir=tmp_path / "evidence",
        run_id="estop",
    )
    assert capture.estop(args) == 0
    assert sorted(derived) == (sorted(names) if row15 else [])
    result = sealed["estop_result.json"]
    assert result["serial_timeout_ms"] == {name: value * 1000 for name, value in expected.items()}
    assert result["allowance_ms"] == dict.fromkeys(names, 1.0)
    assert result["healthy_read_p999_ms"] == dict.fromkeys(names, 1.0)


def test_release_signal_does_not_scan_events_per_poll(capture, monkeypatch):
    import threading

    class AppendOnlyEvents(list):
        def __iter__(self):
            raise AssertionError("poll loop scanned the growing event trace")

    release = threading.Event()
    release.set()
    events = AppendOnlyEvents()
    monkeypatch.setattr(capture, "_estop_bus_read", lambda bus: {"ok": False})
    capture._capture_estop_buses({"left": object(), "right": object()}, events, release, lambda: 0)
    assert len(events) == 4


@pytest.mark.parametrize("dark_ms,passed", [(10, True), (95, False)])
def test_partial_reply_waits_packet_timeout_before_silent_request(capture, dark_ms, passed):
    from kedalion.bringup.estop import analyze_estop_trace
    from tests.unit.bringup.test_bringup_estop import BUSES, MS, relay

    class TimedBus(Bus):
        def __init__(self):
            super().__init__(COMM_RX_TIMEOUT, b"partial reply")
            self.now = (1000 + dark_ms - 1) * MS
            self.timeout_ns = 10 * MS  # Table 5 Week-0 floor, applied by the capture

        def _sync_read(self, *args, **kwargs):
            result = super()._sync_read(*args, **kwargs)
            self.now += self.timeout_ns  # partial sync reads wait out the packet timeout
            return result

    events = [
        {"src": "monitor", "t": 0, "closed": True},
        {"src": "monitor", "t": 1000 * MS, "closed": False},
        relay(1100),
        {"src": "operator", "t": 1200 * MS, "event": "released"},
    ]
    for name in BUSES:
        bus = TimedBus()
        events.append({"src": "bus", "bus": name, "t0": 990 * MS, "t1": 992 * MS, "ok": True})
        for received in (b"partial reply", b""):
            bus.port_handler.readPort = lambda size, received=received: received
            start = bus.now
            observation = capture._estop_bus_read(bus)
            events.append({"src": "bus", "bus": name, "t0": start, "t1": bus.now, **observation})
        events.append({"src": "bus", "bus": name, "t0": 1250 * MS, "t1": 1260 * MS, "ok": False})
    result = analyze_estop_trace(events, BUSES, 100)
    assert result.failed == ([] if passed else ["buses_dark_within_limit"])
    assert result.latency_ms == dark_ms - 1 + 10 + 2
    assert result.allowance_ms == dict.fromkeys(BUSES, 2.0)
    assert result.healthy_read_p999_ms == dict.fromkeys(BUSES, 2.0)
