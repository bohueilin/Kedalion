"""Row 2 needs natural motion and bounded synthetic probes under both cap profiles."""

import json

import pytest

from kedalion.bringup.supervision import Level
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.states import State
from tests.unit.bringup.test_guarded_supervision import GUARDS, KEYS, SLOT, session
from tests.unit.bringup.test_injection_logs import THRESHOLDS


def test_commissioning_profile_survives_ticks_but_park_keeps_park_caps(tmp_path, fake_bimanual):
    modes = []
    robot, machine, _ = session(
        tmp_path, fake_bimanual, on_mode=modes.append, commissioning_profile="AUTONOMOUS"
    )
    for _ in range(2):
        before = robot.last_applied or fake_bimanual.positions
        robot.get_observation()
        robot.send_action(dict(zip(KEYS, (30.0, 10.0), strict=True)))
        assert robot.last_applied[KEYS[0]] - before[KEYS[0]] <= 3.0
        assert robot.caps[KEYS[0]] == 3.0
    assert machine.state is State.TELEOP_RECORD
    robot.supervisor.react(Level.PARK, "END_SESSION", robot.ticks)
    robot.send_action(robot.last_applied)
    assert modes == ["PARK"]
    assert robot.caps[KEYS[0]] == 1.0


@pytest.mark.parametrize("profile", ["TELEOP", "AUTONOMOUS"])
def test_twenty_seeded_slew_trials_keep_saturation_enabled(tmp_path, fake_bimanual, profile):
    from kedalion.bringup.policy_link import slew_stub
    from kedalion.lerobot_adapters.selftest import run_slew

    side = SidecarRobot(fake_bimanual, 5, 30, ["Present_Temperature", "Present_Voltage"])
    side.open_sidecar(tmp_path / "sidecar.jsonl", "selftest", None)
    robot, machine, clock = session(tmp_path, side, commissioning_profile=profile)
    robot.ready_registers_match = lambda: True
    policy = slew_stub({KEYS[0]: (-90.0, 90.0), KEYS[1]: (0.0, 100.0)})

    def wait():
        fake_bimanual.positions.update(robot.last_applied)
        clock.now += SLOT

    def delayed_policy(payload):
        clock.now += 20 * SLOT  # a deliberate wait on the stub while the old goal holds
        return policy(payload)

    trials = run_slew(
        robot,
        robot.supervisor,
        GUARDS,
        delayed_policy,
        range(20),
        wait=wait,
        max_latency=1,
        profile=profile,
    )
    assert len(trials) == 20 and not any(t["missed"] for t in trials)
    assert {t["cap_profile"] for t in trials} == {profile}
    assert {t["supervisor_state"] for t in trials} == {"TELEOP_RECORD"}
    assert all(t["reaction_tick"] == t["deadline_tick"] for t in trials)
    assert machine.state is State.TELEOP_RECORD
    assert "CLAMP_SATURATED" not in (tmp_path / "transitions.jsonl").read_text()
    assert len({json.dumps(t["probe"], sort_keys=True) for t in trials}) > 1


def test_row2_requires_natural_and_each_synthetic_profile():
    from kedalion.bringup.injection_logs import row2_missed

    good = dict(
        injection_class="slew_limiter",
        seed=0,
        deadline_tick=1,
        reaction_tick=1,
        reaction="SLEW_CLAMP",
    )
    natural = [good] * 20
    synthetic = [
        good
        | {
            "row": 2,
            "cap_profile": p,
            "missed": False,
            "fk_reduced": False,
            "slew_only_bounded": True,
        }
        for p in ("TELEOP", "AUTONOMOUS")
        for _ in range(20)
    ]
    assert row2_missed(natural, synthetic, THRESHOLDS) == 0
    assert row2_missed([], synthetic, THRESHOLDS) == 20
    assert row2_missed(natural, synthetic[:20], THRESHOLDS) == 20
    assert row2_missed(natural, [], THRESHOLDS) == 40
    synthetic[0] = synthetic[0] | {"missed": True}
    assert row2_missed(natural, synthetic, THRESHOLDS) == 1


def test_slew_stub_round_trip_is_seeded_and_over_cap():
    from kedalion.bringup.policy_link import PolicyLink

    with_profile = dict(last={KEYS[0]: 0.0}, caps={KEYS[0]: 3.0}, seed=7)
    policy = PolicyLink("kedalion.bringup.policy_link:slew_stub", {"ranges": {KEYS[0]: [-90, 90]}})
    try:
        assert policy.wait_ready()["policy"] == "slew_stub"
        first = policy.call(with_profile)
        assert first == policy.call(with_profile)
        assert abs(first[0][KEYS[0]]) > with_profile["caps"][KEYS[0]]
    finally:
        policy.close()


def test_row2_record_seals_both_profiles_and_keeps_failed_trial(tmp_path):
    import shutil

    from kedalion.bringup.injection_logs import main
    from tests.unit.bringup.test_injection_logs import REPO, tick

    for rel in (
        "configs/gates/promotion.yaml",
        "configs/safety/limits.yaml",
        "tools/verify_bundle.py",
    ):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    natural = tmp_path / "natural.jsonl"
    rows = [
        t for k in range(20) for t in (tick(2 * k, 0, 0), tick(2 * k + 1, 9, 5, ["SLEW_CLAMP"]))
    ]
    natural.write_text("".join(json.dumps(t) + "\n" for t in rows))
    args = [
        "--root",
        str(tmp_path),
        "--row",
        "2",
        "--sidecar",
        str(natural),
        "--session-dir",
        str(tmp_path / "s1"),
        "--session-id",
        "s1",
        "--run-id",
        "row2",
        "--supervising-human",
        "R. Roe",
    ]
    with pytest.raises(SystemExit):
        main(args + ["--evidence-dir", str(tmp_path / "absent")])
    for profile in ("TELEOP", "AUTONOMOUS"):
        work = tmp_path / profile
        work.mkdir()
        shutil.copy(REPO / "configs/safety/limits.yaml", work / "limits.yaml")
        trial = dict(
            row=2,
            cap_profile=profile,
            missed=False,
            fk_reduced=False,
            slew_only_bounded=True,
            injection_class="slew_limiter",
            seed=0,
            deadline_tick=1,
            reaction_tick=1,
            reaction="SLEW_CLAMP",
        )
        trials = [trial | {"seed": k, "missed": profile == "TELEOP" and k == 0} for k in range(20)]
        (work / "trials.jsonl").write_text("".join(json.dumps(t) + "\n" for t in trials))
        args += ["--slew-work-dir", str(work)]
    assert main(args + ["--evidence-dir", str(tmp_path / "evidence")]) == 1
    summary = json.loads((tmp_path / "evidence/summary.json").read_bytes())
    assert summary == dict(row=2, natural_trials=20, synthetic_trials=40, trials=60, missed=1)
    injections = [
        json.loads(s) for s in (tmp_path / "evidence/injections.jsonl").read_text().splitlines()
    ]
    assert len(injections) == 60 and injections[20]["reaction_tick"] is None


@pytest.mark.parametrize("snapshot", ["changed", "missing"])
def test_slew_refuses_stale_work_before_connect(tmp_path, monkeypatch, snapshot):
    import sys
    from types import SimpleNamespace

    from kedalion.lerobot_adapters import selftest
    from tests.unit.bringup.test_injection_logs import REPO

    (tmp_path / "trials.jsonl").write_text('{"row":2,"cap_profile":"AUTONOMOUS"}\n')
    if snapshot == "changed":
        (tmp_path / "limits.yaml").write_text("old limits")

    def forbidden(*args, **kwargs):
        pytest.fail("must refuse stale trials before connecting")

    monkeypatch.setitem(
        sys.modules,
        "kedalion.lerobot_adapters.kedalion_guarded",
        SimpleNamespace(follower_ranges=forbidden),
    )
    monkeypatch.setattr(selftest, "_open", forbidden)
    args = SimpleNamespace(root=REPO, work_dir=tmp_path, profile="TELEOP")
    with pytest.raises(ValueError, match="new slew work directory"):
        selftest.slew(args)


@pytest.mark.parametrize("honor_choices", [True, False])
def test_synthetic_slew_needs_nominal_cap_without_fk_reduction(
    tmp_path, fake_bimanual, honor_choices
):
    from kedalion.bringup.policy_link import slew_stub
    from kedalion.lerobot_adapters.selftest import run_slew
    from kedalion.safety.limiter import clamp_step

    def fk(last, proposed, caps):
        target, clamped = clamp_step(last, proposed, caps)
        # At this pose the arm's cap step exceeds the FK bound; the jaw's does not.
        target[KEYS[0]] = last[KEYS[0]] + (target[KEYS[0]] - last[KEYS[0]]) / 2
        return target, clamped

    side = SidecarRobot(fake_bimanual, 30, 30, ["Present_Voltage"])
    robot, _, clock = session(tmp_path, side, clamp=fk)
    robot.ready_registers_match = lambda: True
    stub = slew_stub({KEYS[0]: (-90, 90), KEYS[1]: (0, 100)})
    seen = []

    def policy(payload):
        seen.append(payload)
        return stub(payload) if honor_choices else [dict(payload["last"]) | {KEYS[0]: 90.0}]

    def wait():
        fake_bimanual.positions.update(robot.last_applied)
        clock.now += SLOT

    trials = run_slew(
        robot, robot.supervisor, GUARDS, policy, [5], wait=wait, max_latency=1, profile="TELEOP"
    )
    assert all(key != KEYS[0] for key, _ in seen[0]["eligible_directions"])
    assert trials[0]["fk_reduced"] is not honor_choices
    assert trials[0]["slew_only_bounded"] is honor_choices
    assert trials[0]["missed"] is not honor_choices


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"fk_reduced": True, "slew_only_bounded": True},
        {"fk_reduced": False, "slew_only_bounded": False},
    ],
)
def test_offline_row2_cannot_count_an_unattributed_or_fk_reduced_trial(fields):
    from kedalion.bringup.injection_logs import slew_trial_rows

    trial = (
        dict(
            row=2,
            cap_profile="TELEOP",
            missed=False,
            injection_class="slew_limiter",
            seed=0,
            deadline_tick=1,
            reaction_tick=1,
            reaction="SLEW_CLAMP",
        )
        | fields
    )
    rows = slew_trial_rows([trial])
    assert rows[0]["reaction_tick"] is None
    assert rows[0]["reaction"] is None
