"""One durable timeout read and its sparse HOLD write in the recorded rollout reports."""

import json
import shutil
from itertools import count
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.bringup.eval_bundle import (
    rollout_record,
    rollout_timing,
    timing_failures,
    timing_observations,
)
from kedalion.bringup.intervention_report import intervention_report
from kedalion.bringup.latency_components import latency_report
from kedalion.bringup.supervision import Supervisor, open_session
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.trace import CHAIN_FIELDS, write_chain
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import Event, Owner, State
from kedalion.sim.replay_segments import JOINTS, TELEMETRY
from tests.unit.bringup.test_eval_bundle import root as evaluation_root  # noqa: F401
from tests.unit.bringup.test_guarded_supervision import CFG, GUARDS, LIMITS, LIVENESS
from tests.unit.bringup.test_intervention_report import fixture


def capture(tmp_path):
    bundle, launch, sessions = fixture(tmp_path)
    session = sessions / "s-one"
    side = session / "sidecar/rollout_000000.jsonl"
    log = session / "transitions" / side.name
    side.unlink()
    log.unlink()
    now = count(10000).__next__
    machine = SupervisorMachine(log_path=log, mono_ns=now)
    open_session(machine, State.AUTONOMOUS_SUPERVISED, GUARDS)
    names = [k[5:-4] for k in sorted(JOINTS) if k.startswith("left_")]

    class Bus:
        def __init__(self):
            self.motors = {n: SimpleNamespace(id=i) for i, n in enumerate(names, 1)}
            self.packet_handler = SimpleNamespace(readRx=lambda *_: ([0], 0, 0))

        def sync_read(self, register, **kw):
            for motor in self.motors.values():
                self.packet_handler.readRx(None, motor.id, 1)
            return dict.fromkeys(
                names, {"Present_Voltage": 120, "Present_Temperature": 25}.get(register, 0)
            )

    class Robot:
        left_arm = SimpleNamespace(bus=Bus())
        right_arm = SimpleNamespace(bus=Bus())
        fail = False

        def get_observation(self):
            for a in [self.left_arm, self.right_arm]:
                a.bus.sync_read("Present_Position")
            if self.fail:
                raise TimeoutError("fixture camera timeout")
            return dict.fromkeys(JOINTS, 0.0)

        def send_action(self, a):
            return dict(a)

    physical = Robot()
    inner = SidecarRobot(physical, 30, 30, sorted(TELEMETRY), clock=now)
    guarded = GuardedRobot(
        inner,
        dict.fromkeys(JOINTS, 1.0),
        supervisor=Supervisor(machine, CFG, LIMITS, LIVENESS),
        clock=now,
    )
    inner.open_sidecar(side, "rollout", 0)
    for failed in (False, True, False):
        physical.fail = failed
        q = guarded.get_observation()
        guarded.send_action(q)
    inner.close_sidecar()
    machine.fire(Event.ESTOP_PRESSED, Owner.HARDWARE)
    raw = [json.loads(x) for x in side.read_bytes().splitlines()]
    assert [r.get("tick") for r in raw] == [0, 1, None, 3]
    return bundle, launch, sessions, side, log, raw


def bind(bundle, launch, side, log):
    path = launch / "rollouts/slot_000.json"
    record = json.loads(path.read_bytes())
    record.update(
        sidecar_sha256=sha256_hex(side.read_bytes()),
        transitions_sha256=sha256_hex(log.read_bytes()),
    )
    path.write_bytes(canonical_json_line(record))
    steps = bundle / "steps.jsonl"
    rows = [
        {k: v for k, v in json.loads(x).items() if k not in CHAIN_FIELDS}
        for x in steps.read_bytes().splitlines()
    ]
    for s in rows:
        if s.get("file") == "rollouts/slot_000.json":
            s["sha256"] = sha256_hex(path.read_bytes())
        if s.get("file") == "transitions/" + side.name:
            s["sha256"] = record["transitions_sha256"]
    steps.unlink()
    write_chain(steps, rows)
    write_manifest(bundle)
    write_sha256sums(bundle)


def test_original_reports_agree_on_observation_and_resend_counts(tmp_path):
    bundle, launch, sessions, side, log, raw = capture(tmp_path)
    bind(bundle, launch, side, log)
    inter = intervention_report(bundle, launch, sessions)["slots"][0]
    lat = latency_report(bundle, launch, sessions, slot=0, session="s-one", checkpoint="1" * 64)
    assert inter["ticks"] == lat["L_loop"]["ticks"] == 3
    assert inter["rollout_journal"] == lat["rollout_journal"]
    assert inter["rollout_journal"]["verified_hold_resends"] == 1
    assert "SUPERVISOR_HOLD" in inter["observed_hard_causes"]
    assert inter["soft_counts"]["WATCHDOG_HOLD"] == 1 and lat["L_loop"]["n"] == 3
    assert lat["sources"]["transitions_sha256"] == sha256_hex(log.read_bytes())


def launched(root, side):
    cfg = "configs/gates/episode_qa.yaml"
    (root / cfg).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(__file__).resolve().parents[3] / cfg, root / cfg)
    (root / "calibration").mkdir(exist_ok=True)
    (root / "calibration/manifest.json").write_text("{}")
    log = side.parent.parent / "transitions" / side.name
    capture = (
        {
            "status": "observed",
            "path": f"transitions/{side.name}",
            "sha256": sha256_hex(log.read_bytes()),
        }
        if log.exists()
        else None
    )
    return rollout_record(
        root,
        {"order": 0, "ic_id": "ic", "bundle": 0, "alias": "a"},
        "1" * 64,
        "s-one",
        "2030-01-01T00:00:00Z",
        0,
        side,
        transition_capture=capture,
    )


def test_launcher_and_bundle_projection_keep_historical_reproduction(tmp_path):
    from kedalion.bringup.eval_bundle import _timing_provenance, verify_bundle_timing

    _, _, _, side, log, raw = capture(tmp_path)
    record = launched(tmp_path, side)
    assert record["timing_source"] == "OBSERVED_HOLD_JOURNAL_V1" and record["timing"]["ticks"] == 3
    assert record["timing"]["rollout_journal"]["verified_hold_resends"] == 1
    assert not timing_failures(record, side.read_bytes(), log.read_bytes())
    oldobs = timing_observations(raw)
    old = record | {
        "timing_source": "OBSERVED",
        "timing_observations": oldobs,
        "timing": rollout_timing(oldobs),
    }
    assert old["timing"]["ticks"] == 4 and not timing_failures(old, side.read_bytes())
    tdir = tmp_path / "portable"
    tdir.mkdir()
    (tdir / "rollout_timing.jsonl").write_bytes(
        canonical_json_line(
            {
                "block": "evaluation",
                "order": 0,
                "timing": record["timing"],
                **_timing_provenance(record),
            }
        )
    )
    assert verify_bundle_timing(tdir)["rederived"] == 1
    rows = record["timing_observations"]
    rows[1]["hold_resend"] = "no_transition_source"
    assert timing_failures(record, side.read_bytes(), log.read_bytes())


def test_missing_transition_or_prior_goal_is_visible(tmp_path):
    _, _, _, side, log, raw = capture(tmp_path)
    log.unlink()
    record = launched(tmp_path, side)
    journal = record["timing"]["rollout_journal"]
    assert record["timing"]["ticks"] == 3 and journal["unverified"] == {"no_transition_source": 1}
    assert journal["verified_hold_resends"] == 0


@pytest.mark.parametrize("change", ["different_goal", "outside_hold", "bad_retry", "orphan"])
def test_conflicting_sparse_source_is_refused_in_analytical_reports(tmp_path, change):
    bundle, launch, sessions, side, log, raw = capture(tmp_path)
    if change == "different_goal":
        raw[2]["a_clamped"][next(iter(JOINTS))] += 3.0
    if change == "bad_retry":
        raw[2]["read_retry_count"] = {}
    if change == "outside_hold":
        raw[2]["t_send_start"] = raw[1]["t_bus_read_end"]
    if change == "orphan":
        del raw[1]
    side.write_bytes(b"".join(canonical_json_line(x) for x in raw))
    bind(bundle, launch, side, log)
    with pytest.raises(ValueError):
        intervention_report(bundle, launch, sessions)
    with pytest.raises(ValueError):
        latency_report(bundle, launch, sessions, slot=0, session="s-one", checkpoint="1" * 64)


def test_first_timeout_without_earlier_goal_retains_gap_and_lacks_loop_duration(tmp_path):
    _, _, _, side, log, raw = capture(tmp_path)
    _, failed, companion, next_tick = raw
    failed["tick"] = 0
    next_tick["tick"] = 2
    side.write_bytes(b"".join(canonical_json_line(x) for x in (failed, companion, next_tick)))
    record = launched(tmp_path, side)
    assert record["timing"]["ticks"] == 2
    assert record["timing"]["rollout_journal"]["unverified"] == {"no_previous_goal": 1}
    assert record["timing_observations"][0]["t_send_end"] is None
    assert not timing_failures(record, side.read_bytes(), log.read_bytes())


def test_portable_normalized_source_binds_recomputed_archive_transition_receipt(tmp_path):
    from kedalion.bringup.eval_bundle import _timing_provenance

    _, _, _, side, log, _ = capture(tmp_path)
    record = launched(tmp_path, side)
    portable = _timing_provenance(record)
    assert portable["transitions_sha256"] == sha256_hex(log.read_bytes())
    assert timing_failures(record | {"transitions_sha256": None})
    assert timing_failures(record, side.read_bytes(), log.read_bytes() + b"\n")


@pytest.mark.parametrize("kind", ["foreign_episode", "all_anonymous", "backwards_read"])
def test_launcher_refuses_unkeyed_or_foreign_timing_data(tmp_path, kind):
    _, _, _, side, _, rows = capture(tmp_path)
    if kind == "foreign_episode":
        for row in rows:
            if "tick" in row:
                row["episode_index"] = 999
    elif kind == "all_anonymous":
        rows = [rows[2] | {"flags": []}]
    else:
        rows[1]["t_bus_read_start"] = rows[1]["t_bus_read_end"] + 1
    side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    with pytest.raises(ValueError):
        launched(tmp_path, side)


def test_unpinned_resend_source_in_bundle_stays_unverified(evaluation_root):  # noqa: F811
    from kedalion.bringup.eval_bundle import verify_bundle_timing, write_eval_bundle
    from tests.unit.bringup.test_eval_bundle import THRESHOLDS, evaluated_blocks, owner_spec

    root = evaluation_root
    spec = owner_spec(root)
    blocks, _ = evaluated_blocks(root, spec=spec)
    _, _, _, actual_side, actual_log, _ = capture(root / "captured")
    side = root / "sessions/sess-1/sidecar/rollout_000000.jsonl"
    log = side.parent.parent / "transitions" / side.name
    log.parent.mkdir(exist_ok=True)
    shutil.copyfile(actual_side, side)
    shutil.copyfile(actual_log, log)
    original = blocks["aa_evidence_dir"] / "rollouts/slot_000.json"
    old = json.loads(original.read_bytes())
    record = rollout_record(
        root,
        old,
        old["checkpoint_sha256"],
        old["session_id"],
        old["started_at_utc"],
        old["exit_code"],
        side,
    )
    original.write_bytes(canonical_json_line(record))
    kwargs = dict(session_id="combined", spec_path=spec, thresholds=THRESHOLDS, **blocks)
    write_eval_bundle(root / "sealed", **kwargs)
    report = verify_bundle_timing(root / "sealed")
    assert report == {"rederived": 70, "legacy_cached": 0, "absent": 0, "failures": []}
    rows = [
        json.loads(line)
        for line in (root / "sealed/rollout_timing.jsonl").read_bytes().splitlines()
    ]
    normalized = [row for row in rows if row["timing_source"] == "OBSERVED_HOLD_JOURNAL_V1"]
    assert len(normalized) == 1 and normalized[0]["timing"]["ticks"] == 3
    assert normalized[0]["transitions_sha256"] is None
    assert normalized[0]["execution_receipt_sha256"] is None
    assert normalized[0]["timing"]["rollout_journal"]["unverified"] == {"no_transition_source": 1}
    from kedalion.bringup.execution_bundle import verify_execution_bundle

    assert verify_execution_bundle(root / "sealed")["status"] == "partial"
