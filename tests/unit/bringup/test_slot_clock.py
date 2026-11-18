"""F-07 uses the observed scheduler return, two local clocks and distinct attempt inputs."""

# ruff: noqa: F811 -- imported pytest fixtures are also function parameter names

import json
import shutil
import sys
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from kedalion.bringup import eval_cli, rt_clock
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_eval_bundle import (
    CKPT,
    CKPT_PATH,
    REPO,
    fake_rollout,
    schedule,
    slot_args,
)
from tests.unit.bringup.test_eval_bundle import (
    root as evaluation_root,  # noqa: F401
)
from tests.unit.bringup.test_rollout_driver import driver  # noqa: F401


def digest(path):
    return sha256_hex(path.read_bytes())


def archived(root):
    evidence, _ = schedule(root, "stage-clock", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions/sess-1"
    return evidence, session, slot_args(root, evidence, 0, session)


def report(evidence, *, include_rollout=True):
    from kedalion.bringup.slot_clock import slot_report

    attempt = evidence / "logs/slot_000.attempt.json"
    armed = evidence / "logs/slot_000.armed.json"
    launcher = evidence / "rollouts/slot_000.json"
    return slot_report(
        evidence,
        0,
        attempt_sha256=digest(attempt),
        armed_sha256=digest(armed),
        rollout_sha256=digest(launcher) if include_rollout else None,
    )


def patch_driver(driver, monkeypatch, root, session, granted, interrupted):
    """Real driver and clocked worker, with fake device surfaces and OS call."""
    calls = []
    recording = root / "configs/data/sidecar.yaml"
    recording.parent.mkdir(exist_ok=True)
    shutil.copy(REPO / "configs/data/sidecar.yaml", recording)
    monkeypatch.setitem(
        sys.modules, "lerobot.utils.utils", SimpleNamespace(init_logging=lambda: None)
    )
    monkeypatch.setitem(
        sys.modules,
        "kedalion.lerobot_adapters.policy_payload",
        SimpleNamespace(observation_payload=lambda _: None),
    )
    monkeypatch.setitem(
        sys.modules,
        "kedalion.lerobot_adapters.provenance",
        SimpleNamespace(write_session_provenance=lambda *args: None),
    )
    monkeypatch.setattr(driver, "KedalionGuardedConfig", lambda **kw: kw)
    robot = SimpleNamespace(
        inner=SimpleNamespace(inner=SimpleNamespace(name="fake")),
        link=SimpleNamespace(paused=nullcontext),
        supervisor=SimpleNamespace(
            liveness=SimpleNamespace(loop_hz=30), cfg=SimpleNamespace(policy_grace_s=1.0)
        ),
        connect=lambda: calls.append("connect"),
    )
    monkeypatch.setattr(driver, "KedalionGuarded", lambda _: robot)
    monkeypatch.setattr(
        driver, "_dataset", lambda *_: SimpleNamespace(features={"action": {"names": []}})
    )
    monkeypatch.setattr(driver, "load_recording_config", lambda _: None)
    n = driver.Block1Config.from_yaml(
        root / "configs/bringup/block1.yaml"
    ).policy_feed.n_action_steps
    monkeypatch.setattr(
        driver,
        "PolicyLink",
        lambda *_: SimpleNamespace(
            wait_ready=lambda: {"checkpoint_sha256": CKPT, "n_action_steps": n}
        ),
    )
    monkeypatch.setattr(driver, "_prepare_episode", lambda *_: None)
    monkeypatch.setattr(driver, "follower_ranges", lambda _: None)
    monkeypatch.setattr(driver, "PolicyFeed", lambda *a, **kw: None)
    monkeypatch.setattr(rt_clock, "time_constraint", lambda *_: calls.append("policy") or granted)

    def work(stop):
        calls.append("slot")
        if interrupted:
            raise RuntimeError("interrupted fixture")
        fake_rollout(session)(None, None)

    monkeypatch.setattr(driver, "_slot", lambda *_: work)
    monkeypatch.setattr(driver, "_finish", lambda *_: calls.append("finished"))
    return calls


@pytest.mark.parametrize("granted,code", [(True, 0), (False, 3)])
def test_driver_and_launcher_record_the_actual_grant_and_exit(
    evaluation_root, driver, monkeypatch, granted, code
):
    evidence, session, args = archived(evaluation_root)
    args.observe_clock = True
    calls = patch_driver(driver, monkeypatch, evaluation_root, session, granted, False)

    def launch(cmd, log):
        assert "--observe-clock" in cmd
        return driver.main(cmd[3:])

    assert eval_cli.run_slot(args, launch) == code
    assert calls == ["connect", "policy", "slot", "finished"]
    assert eval_cli.run_slot(args, launch) == 2
    result = report(evidence)
    assert result["attempt"]["status"] == "RETURNED" and result["attempt"]["exit_code"] == code
    assert result["launcher"]["exit_code"] == code
    clock = result["clock"]
    assert clock["granted"] is granted and clock["callback_outcome"] == "RETURNED"
    assert clock["scheduler_result"] == (
        "GRANTED"
        if granted
        else "DENIED"
        if sys.platform == "darwin"
        else "UNAVAILABLE_ON_PLATFORM"
    )
    assert clock["elapsed_perf_counter_ns"] >= 0
    assert clock["authorization"]["expiry"] == "AFTER_END"
    assert result["launcher"]["authorization"]["expiry"] == "AFTER_END"
    path = evidence / "logs/slot_000.clock.json"
    assert result["sources"]["clock_sha256"] == digest(path)
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="digest"):
        report(evidence)


def test_raised_worker_is_observed_and_keeps_its_reserved_slot(
    evaluation_root, driver, monkeypatch
):
    evidence, session, args = archived(evaluation_root)
    args.observe_clock = True
    calls = patch_driver(driver, monkeypatch, evaluation_root, session, False, True)
    with pytest.raises(RuntimeError, match="interrupted fixture"):
        eval_cli.run_slot(args, lambda cmd, log: driver.main(cmd[3:]))
    assert calls == ["connect", "policy", "slot", "finished"]
    assert not (evidence / "rollouts/slot_000.json").exists()
    assert eval_cli.run_slot(args, lambda *_: pytest.fail("replayed")) == 2
    out = report(evidence, include_rollout=False)
    assert out["attempt"]["status"] == "INTERRUPTED" and out["attempt"]["exit_code"] is None
    assert out["clock"]["granted"] is False and out["clock"]["callback_outcome"] == "RAISED"
    assert out["launcher"] is None


def test_legacy_exit_three_does_not_infer_policy_grant_and_uses_outer_window(evaluation_root):
    evidence, session, args = archived(evaluation_root)

    def legacy(cmd, log):
        assert "--observe-clock" not in cmd
        fake_rollout(session)(cmd, log)
        return 3

    assert eval_cli.run_slot(args, legacy) == 3
    out = report(evidence)
    assert out["clock"] is None and out["observation_status"] == "UNSPECIFIED_LEGACY"
    assert out["launcher"]["exit_code"] == 3
    armed = evidence / "logs/slot_000.armed.json"
    raw = json.loads(armed.read_bytes())
    raw["slot"] = 1
    armed.write_bytes(canonical_json_line(raw))
    with pytest.raises(ValueError, match="slot"):
        report(evidence)


@pytest.mark.parametrize(
    "start,end,expected",
    [
        ("2026-01-01T01:00:00Z", "2026-01-01T02:00:00Z", "AT_OR_BEFORE_START"),
        ("2026-01-01T00:00:10Z", "2026-01-01T01:00:00Z", "DURING_OR_AT_END"),
        ("2026-01-01T00:00:10Z", "2026-01-01T00:59:59Z", "AFTER_END"),
        ("2026-01-01T00:00:10Z", None, "END_UNKNOWN"),
        ("2026-01-01T00:59:00Z", "2026-01-01T00:10:00Z", "UTC_REVERSED"),
    ],
)
def test_hw_session_expiry_is_classified_on_utc_only(start, end, expected):
    from kedalion.bringup.slot_clock import authorization_window

    assert (
        authorization_window("2026-01-01T00:00:00Z", "2026-01-01T01:00:00Z", start, end)["expiry"]
        == expected
    )


def test_missing_source_keeps_exit_and_previous_receipt_never_reused(evaluation_root):
    evidence, session, args = archived(evaluation_root)
    args.observe_clock = True
    stale = evidence / "logs/slot_000.clock.json"
    stale.parent.mkdir()
    stale.write_bytes(canonical_json_line({"clock_observation_id": "different-attempt"}))
    assert eval_cli.run_slot(args, lambda cmd, log: fake_rollout(session)(cmd, log) or 3) == 3
    attempt = json.loads((evidence / "logs/slot_000.attempt.json").read_bytes())
    armed = json.loads((evidence / "logs/slot_000.armed.json").read_bytes())
    assert attempt["clock_observation_id"] == armed["clock_observation_id"]
    assert attempt["clock_observation_sha256"] is None
    result = report(evidence)
    assert (
        result["clock"] is None
        and result["observation_status"] == "REQUESTED_WITHOUT_BOUND_RECEIPT"
    )
    assert result["launcher"]["exit_code"] == 3


def test_unclosed_reservation_can_be_inspected_without_an_armed_receipt(evaluation_root):
    from kedalion.bringup.slot_clock import slot_report

    evidence, _, args = archived(evaluation_root)
    args.observe_clock = True
    slot = json.loads((evidence / "schedule.json").read_bytes())[0]
    path = eval_cli._reserve_attempt(evidence, slot, args)
    assert not (evidence / "logs/slot_000.armed.json").exists()
    result = slot_report(evidence, 0, attempt_sha256=digest(path), armed_sha256=None)
    assert result["attempt"]["status"] == "RESERVED" and result["attempt"]["exit_code"] is None
    assert result["observation_status"] == "ARMED_SOURCE_NOT_SUPPLIED"
    assert result["clock"] is None and result["launcher"] is None


def test_legacy_armed_file_still_runs_when_observation_was_requested_directly(
    evaluation_root, driver, monkeypatch
):
    evidence, session, args = archived(evaluation_root)
    calls = patch_driver(driver, monkeypatch, evaluation_root, session, False, False)
    assert eval_cli.run_slot(args, lambda cmd, log: driver.main([*cmd[3:], "--observe-clock"])) == 3
    assert calls == ["connect", "policy", "slot", "finished"]
    assert not (evidence / "logs/slot_000.clock.json").exists()


def test_read_only_cli_uses_supplied_independent_pins_and_refuses_a_wrong_digest(
    evaluation_root, capsys
):
    from kedalion.bringup.slot_clock import main

    evidence, session, args = archived(evaluation_root)
    assert eval_cli.run_slot(args, fake_rollout(session)) == 0
    capsys.readouterr()
    argv = [
        "--evidence-dir",
        str(evidence),
        "--slot",
        "0",
        "--attempt-sha256",
        digest(evidence / "logs/slot_000.attempt.json"),
        "--armed-sha256",
        digest(evidence / "logs/slot_000.armed.json"),
        "--rollout-sha256",
        digest(evidence / "rollouts/slot_000.json"),
    ]
    assert main(argv) == 0
    assert json.loads(capsys.readouterr().out) == report(evidence)
    assert main([*argv[:-1], "0" * 64]) == 2
    assert "digest mismatch" in capsys.readouterr().err
