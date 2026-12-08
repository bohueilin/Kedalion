"""Sim-only stop candidates on an in-memory production feed fixture."""

import argparse
import hashlib
from collections import Counter
from pathlib import Path

import numpy as np

from kedalion.bringup.policy_feed import ChunkQueue
from kedalion.bringup.supervision import Level
from kedalion.evidence.canonical import canonical_json_line
from kedalion.sim.feed_fault_bench import CAMERAS, CONFIG_PATHS, SOURCE_PATHS, make_session
from kedalion.sim.model import file_sha256
from kedalion.sim.replay_index import publish_new

DESIGN = "docs/protocols/stop-reaction-comparison.md"
CASES = {
    "exit": ("policy_death", "control"),
    "expiry": ("policy_stall", "control"),
    "freeze": ("all_frozen", "stationary", "one_frozen", "control", "static_scene_moving"),
}


def fixture(root, scene, onset):
    condition = scene if scene in ("policy_death", "policy_stall") else "control"
    if scene in ("all_frozen", "stationary", "static_scene_moving"):
        condition = "frozen_content"
    s = make_session(root, condition, onset)
    if scene == "one_frozen":
        observe = s.follower.get_observation
        camera = s.follower.cameras[CAMERAS[0]]

        def one_frozen():
            obs = observe()
            if s.clock.tick >= onset:
                with camera.frame_lock:
                    camera.latest_frame = np.full((8, 8, 3), (onset - 1) % 256, np.uint8)
                    obs[CAMERAS[0]] = camera.latest_frame
            return obs

        s.follower.get_observation = one_frozen
    return s


class DiagnosticGate:
    """The fixture routes this tick's selected proposal here before fake bus dispatch."""

    def __init__(self, session, rule):
        self.s = session
        self.rule = rule
        self.latch = None
        self.age = None
        self.runs = []
        self.motion = None
        self.dispatch = session.robot.send_action

    def hold(self, reason, *, before_pop=False):
        s = self.s
        tick = s.clock.tick
        discarded = s.feed.queue.remaining(tick - 1 if before_pop else tick)
        s.feed.queue = ChunkQueue(s.feed.queue.blend)
        s.supervisor.react(Level.HOLD, reason, tick)
        self.latch = {"tick": tick, "reason": reason, "discarded": discarded}
        return s.robot.hold_tick()

    def send(self, proposal):
        s = self.s
        tick = s.clock.tick
        self.age = max(tick - source.source_tick for source in s.feed.queue.last_sources)
        pending = s.side.pending_tick
        self.runs = [pending[f"cam_{name}_identical_hash_run"] for name in CAMERAS]
        previous = s.robot.last_applied or s.follower.positions
        self.motion = max(abs(proposal[k] - previous[k]) for k in previous if "gripper" not in k)
        if self.rule == "expiry" and self.age > 20:
            return self.hold("SIM_ACTION_EXPIRED")
        if self.rule == "freeze" and min(self.runs) >= 4 and self.motion >= 0.01:
            return self.hold("SIM_ALL_VIEWS_UNCHANGED")
        return self.dispatch(proposal)


def case(root, rule, scene, onset, candidate, ticks=112):
    s = fixture(root, scene, onset)
    gate = DiagnosticGate(s, rule if candidate else None)
    s.robot.send_action = gate.send
    probe = None
    if scene == "stationary":
        probe = [dict(s.follower.positions) for _ in range(s.feed.link.n_actions)]
    rows = []
    for tick in range(ticks):
        before = dict(s.follower.positions)
        gate.age, gate.runs, gate.motion = None, [], None
        issue = "fixture_latched_no_dispatch"
        if gate.latch is None:
            if gate.rule == "exit" and not s.feed.link.alive:
                s.robot.get_observation()
                gate.hold("SIM_POLICY_EXIT", before_pop=True)
                issue = "candidate_hold"
            else:
                issue = s.feed.step(s.robot, probe=probe).issue_outcome
        rows.append(
            dict(
                tick=tick,
                state=str(s.supervisor.state),
                issue=issue,
                age=gate.age,
                runs=gate.runs,
                motion_deg=gate.motion,
                pending=s.feed.queue.remaining(tick),
                changed=before != s.follower.positions,
                target=dict(s.follower.positions),
            )
        )
        s.clock.advance()
    k = gate.latch["tick"] if gate.latch else None
    return dict(
        rule=rule,
        scene=scene,
        onset=onset,
        candidate=candidate,
        latch=gate.latch,
        first_hold=next((r["tick"] for r in rows if r["state"] == "HOLD"), None),
        changed_after_onset=sum(r["changed"] for r in rows[onset:]),
        changed_from_latch=None if k is None else sum(r["changed"] for r in rows[k:]),
        rows=rows,
    )


def run(root, output):
    output.mkdir(parents=True, exist_ok=False)
    members = [*CONFIG_PATHS, *SOURCE_PATHS, DESIGN, "src/kedalion/sim/stop_reaction_study.py"]
    pins = {name: file_sha256(root / name) for name in members}
    results = []
    summary = {}
    for rule, scenes in CASES.items():
        for scene in scenes:
            for candidate in (False, True):
                counts = Counter()
                label = f"{rule}-{scene}-{'candidate' if candidate else 'stock'}"
                for onset in range(24, 49):
                    report = case(root, rule, scene, onset, candidate)
                    rows = report.pop("rows")
                    trace = b"".join(canonical_json_line(r) for r in rows)
                    name = f"{label}-{onset}.jsonl"
                    publish_new(output / name, trace)
                    results.append(
                        dict(**report, trace=name, sha256=hashlib.sha256(trace).hexdigest())
                    )
                    latch = report["latch"]
                    counts["cases"] += 1
                    counts["holds"] += report["first_hold"] is not None
                    counts["latches"] += latch is not None
                    counts["before_onset"] += latch is not None and latch["tick"] < onset
                    counts["post_latch_changed"] += report["changed_from_latch"] or 0
                    counts["after_onset_changed"] += report["changed_after_onset"]
                summary[label] = counts
    if any(file_sha256(root / name) != digest for name, digest in pins.items()):
        raise ValueError("source changed during matrix")
    publish_new(
        output / "result.json",
        canonical_json_line(
            dict(
                scope="SIMULATION_ONLY",
                deployment_permission="NONE",
                summary=summary,
                cases=results,
                sources=pins,
            )
        ),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    run(Path.cwd(), cli.parse_args().output)
