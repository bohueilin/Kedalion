"""D-I: independent, sealed AUTONOMOUS-profile stub latency evidence."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.bringup.evidence import seal_measurement
from kedalion.evidence.canonical import canonical_json_line, sha256_hex


def fixture_bench(tmp_path, packet):
    packet["captured_at_utc"] = "2026-01-01T12:00:00Z"
    raw = canonical_json_line(packet)
    rows = [
        dict(
            tick=i,
            t_loop_start=i * 10000000,
            t_send_end=i * 10000000 + 2000000,
            flags=[],
            read_error=None,
        )
        for i in range(3)
    ]
    side = b"".join(canonical_json_line(t) for t in rows)
    record = dict(
        schema_version=1,
        profile="AUTONOMOUS",
        supervisor_state="TELEOP_RECORD",
        policy="kedalion.bringup.policy_link:hold_still",
        time_constraint=True,
        sidecar_sha256=sha256_hex(side),
        execution=dict(
            session_id=packet["session_id"],
            task=packet["authorization"]["task"],
            captured_at_utc=packet["captured_at_utc"],
            provenance_sha256=sha256_hex(raw),
        ),
        ticks=[
            dict(tick=i, l_loop_ms=2.0, source="AUTONOMOUS_LOOP_BENCH", shadow_divergence=False)
            for i in range(3)
        ],
    )
    path = tmp_path / "source.jsonl"
    path.write_bytes(side)
    return record, packet, path


def test_bench_load_rederives_ticks_and_binds_execution(tmp_path, hw_packet):
    from kedalion.bringup.loop_bench import load_bench

    record, packet, side = fixture_bench(tmp_path, hw_packet)
    evidence = tmp_path / "bench"
    seal_measurement(
        evidence, {"loop_bench.json": record, "provenance.json": packet}, {"sidecar.jsonl": side}
    )
    assert load_bench(evidence) == (record, packet)
    (evidence / "sidecar.jsonl").write_bytes(b"")
    with pytest.raises(ValueError, match="verify"):
        load_bench(evidence)


@pytest.mark.parametrize(
    "change",
    [
        "profile",
        "policy",
        "clock",
        "ticks",
        "execution",
        "sidecar",
        "permission",
        "state",
        "gap",
        "negative",
        "read_fail",
        "hold",
    ],
)
def test_bench_refuses_resealed_inconsistent_inputs(tmp_path, hw_packet, change):
    from kedalion.bringup.loop_bench import load_bench

    record, packet, side = fixture_bench(tmp_path, hw_packet)
    if change == "profile":
        record["profile"] = "TELEOP"
    elif change == "policy":
        record["policy"] = "learned"
    elif change == "clock":
        record["time_constraint"] = False
    elif change == "ticks":
        record["ticks"][0]["l_loop_ms"] = 0.0
    elif change == "execution":
        record["execution"]["session_id"] = "other"
    elif change == "sidecar":
        record["sidecar_sha256"] = "0" * 64
    elif change == "permission":
        packet["authorization"]["expires_at"] = packet["captured_at_utc"]
        record["execution"]["provenance_sha256"] = sha256_hex(canonical_json_line(packet))
    elif change == "state":
        record["supervisor_state"] = "SHADOW"
    else:
        rows = [json.loads(line) for line in side.read_bytes().splitlines()]
        if change == "gap":
            rows[1]["tick"] = 9
        elif change == "negative":
            rows[0]["t_send_end"] = -1
        elif change == "read_fail":
            rows[0]["read_error"] = "timeout"
        elif change == "hold":
            rows[0]["flags"] = ["HOLD_FRAME_STALE"]
        side.write_bytes(b"".join(canonical_json_line(t) for t in rows))
        record["sidecar_sha256"] = sha256_hex(side.read_bytes())
    evidence = tmp_path / "bench"
    seal_measurement(
        evidence, {"loop_bench.json": record, "provenance.json": packet}, {"sidecar.jsonl": side}
    )
    with pytest.raises(ValueError):
        load_bench(evidence)


def test_loop_bench_reads_followers_on_policy_feed_without_leaders(
    tmp_path, fake_bimanual, step_clock, policy_fakes
):
    from kedalion.lerobot_adapters.selftest import run_loop_bench
    from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
    from tests.unit.bringup.test_selftest import guarded

    side = SidecarRobot(fake_bimanual, 30, 30, ["Present_Temperature"], clock=step_clock)
    robot, supervisor, new_feed, clock = guarded(
        tmp_path, side, policy_fakes, commissioning_profile="AUTONOMOUS"
    )
    feed = new_feed()
    rows = run_loop_bench(robot, supervisor, feed, 100, wait=clock.tick)
    assert len(rows) == 100 == len(fake_bimanual.sent)
    assert [r["tick"] for r in rows] == list(range(100))
    assert all(r["t_send_end"] >= r["t_loop_start"] for r in rows)
    assert feed.queue.commits > 1
    assert robot.caps["left_shoulder_pan.pos"] == 3.0
    assert all(s == fake_bimanual.positions for s in fake_bimanual.sent)
    assert len({id(r) for r in rows}) == 100


def test_loop_bench_refuses_hold_without_resuming_or_discarding_ticks():
    from kedalion.lerobot_adapters.selftest import run_loop_bench
    from kedalion.safety.states import State

    supervisor = SimpleNamespace(state=State.TELEOP_RECORD)
    robot = SimpleNamespace(inner=SimpleNamespace(last_tick={}))

    def step(robot):
        supervisor.state = State.HOLD

    feed = SimpleNamespace(step=step)
    with pytest.raises(ValueError, match="HOLD"):
        run_loop_bench(robot, supervisor, feed, 100, wait=lambda: None)


def test_loop_bench_cli_has_no_seed_or_leader_options(monkeypatch, tmp_path):
    from kedalion.lerobot_adapters import selftest

    calls = []
    monkeypatch.setattr(selftest, "loop_bench", lambda args: calls.append(args) or 0, raising=False)
    assert (
        selftest.main(
            [
                "loop-bench",
                "--session-dir",
                str(tmp_path),
                "--session-id",
                "s",
                "--supervising-human",
                "R. Roe",
                "--work-dir",
                str(tmp_path / "work"),
                "--evidence-dir",
                str(tmp_path / "evidence"),
                "--hw-session",
                str(tmp_path / "auth.json"),
            ]
        )
        == 0
    )
    assert calls[0].cmd == "loop-bench"
    assert not hasattr(calls[0], "teleop")


def test_loop_bench_does_not_overwrite_shadow_execution_packet(tmp_path, hw_packet, monkeypatch):
    from kedalion.lerobot_adapters import selftest

    authorization = tmp_path / "auth.json"
    authorization.write_bytes(canonical_json_line(hw_packet["authorization"]))
    original = canonical_json_line(hw_packet)
    (tmp_path / "provenance.json").write_bytes(original)
    args = SimpleNamespace(
        root=str(Path(__file__).resolve().parents[3]),
        session_dir=str(tmp_path),
        work_dir=str(tmp_path / "work"),
        evidence_dir=str(tmp_path / "evidence"),
        session_id="bench-1",
        supervising_human="R. Roe",
        hw_session=str(authorization),
    )
    monkeypatch.setattr(selftest, "_open", lambda *a, **k: pytest.fail("opened hardware"))
    with pytest.raises(ValueError, match="new session"):
        selftest.loop_bench(args)
    assert (tmp_path / "provenance.json").read_bytes() == original


@pytest.mark.parametrize("refusal", [None, "thermal", "clock", "permission", "policy-close"])
def test_loop_bench_orchestration_always_closes_and_only_seals_complete_capture(
    tmp_path, hw_packet, monkeypatch, refusal
):
    import sys
    from contextlib import nullcontext

    from kedalion.bringup.loop_bench import load_bench
    from kedalion.lerobot_adapters import provenance, selftest

    record_driver = SimpleNamespace(_thermal_baseline=lambda *args: None)
    monkeypatch.setitem(sys.modules, "kedalion.lerobot_adapters.record_driver", record_driver)
    from kedalion.safety.states import State

    root = Path(__file__).resolve().parents[3]
    session, work, evidence = tmp_path / "session", tmp_path / "work", tmp_path / "evidence"
    session.mkdir()
    authorization = tmp_path / "auth.json"
    authorization.write_bytes(canonical_json_line(hw_packet["authorization"]))
    args = SimpleNamespace(
        root=str(root),
        session_dir=str(session),
        work_dir=str(work),
        evidence_dir=str(evidence),
        session_id="sess-1",
        supervising_human="R. Roe",
        hw_session=str(authorization),
    )
    calls = []
    robot = SimpleNamespace(inner=object(), idle=lambda: calls.append("idle"))
    supervisor = SimpleNamespace(state=State.TELEOP_RECORD, liveness=SimpleNamespace(loop_hz=30))
    link = SimpleNamespace(paused=lambda: nullcontext())

    def opened(args, **kwargs):
        assert kwargs == {"autonomous_bench": True}
        calls.append("open")
        return robot, supervisor, {}, link, None, None

    def thermal(*args):
        if refusal == "thermal":
            raise ValueError("thermal refusal")

    def capture(*args):
        hw_packet["captured_at_utc"] = "2026-11-05T12:00:00Z"
        (session / "provenance.json").write_bytes(canonical_json_line(hw_packet))
        return hw_packet

    def validate(*args):
        if refusal == "permission" and "idle" in calls:
            raise ValueError("permission expired")

    def run(robot, supervisor, feed, ticks, *, wait):
        assert ticks == 10000  # promotion.yaml Table 5 p99.9 sample floor
        calls.append("run")
        return [
            dict(
                tick=i,
                t_loop_start=i * 10000000,
                t_send_end=i * 10000000 + 2000000,
                flags=[],
                read_error=None,
            )
            for i in range(ticks)
        ]

    monkeypatch.setattr(selftest, "_open", opened)
    monkeypatch.setattr(record_driver, "_thermal_baseline", thermal)
    monkeypatch.setattr(provenance, "write_session_provenance", capture)
    monkeypatch.setattr(provenance, "validate_authorization", validate)
    monkeypatch.setattr(selftest, "_still", lambda robot: {})

    def policy_close():
        calls.append("policy-close")
        if refusal == "policy-close":
            raise ValueError("policy cleanup failed")

    monkeypatch.setattr(
        selftest,
        "_stub_feed",
        lambda *a: SimpleNamespace(link=SimpleNamespace(close=policy_close)),
    )
    monkeypatch.setattr(selftest, "run_loop_bench", run)
    monkeypatch.setattr(
        selftest,
        "clocked",
        lambda body, **kw: (body(SimpleNamespace(is_set=lambda: False)), refusal != "clock"),
    )
    monkeypatch.setattr(selftest, "_close", lambda *a: calls.append("close"))
    if refusal:
        with pytest.raises(ValueError):
            selftest.loop_bench(args)
        assert not evidence.exists()
    else:
        assert selftest.loop_bench(args) == 0
        report, packet = load_bench(evidence)
        assert len(report["ticks"]) == 10000
        assert packet == hw_packet
        assert (
            json.loads((session / "exit/block1-19-autonomous-loop-bench.json").read_bytes())[
                "run_id"
            ]
            == "sess-1"
        )
    assert calls[-1] == "close"


def test_register_setup_failure_after_connect_keeps_estop_fallback_and_closes_links():
    from kedalion.lerobot_adapters.selftest import _opening

    calls = []
    link = SimpleNamespace(
        monitor_closed=True, armed=True, close=lambda: calls.append("heartbeat-close")
    )
    side = SimpleNamespace(disconnect=lambda: calls.append("disconnect"))
    leader = SimpleNamespace(disconnect=lambda: calls.append("leader-close"))

    def prompt(message):
        calls.append(message)
        link.monitor_closed = False

    with pytest.raises(ValueError, match="register read-back"):
        with _opening(side, link, leader, prompt=prompt):
            calls.append("connected")
            raise ValueError("register read-back mismatch")
    assert calls[0] == "connected"
    assert "e-stop" in calls[1]
    assert calls[2:] == ["disconnect", "heartbeat-close", "leader-close"]
