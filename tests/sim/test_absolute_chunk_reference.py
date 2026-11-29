"""A second analyst recomputes the plant trajectory from raw absolute targets."""

from pathlib import Path

import mujoco
import numpy as np
import pytest

from kedalion.sim.absolute_chunk_playback import AbsoluteChunkPlayback
from kedalion.sim.relative_motion import RelativeMotionPlant
from kedalion.sim.relative_motion_reference import SingleArmReference

XML = Path("third_party/menagerie/robotstudio_so101/so101.xml")


@pytest.fixture(scope="module")
def original():
    plant = RelativeMotionPlant.from_xml(XML)
    poses = []

    def predict(o):
        positions = o["paired"][:, :6].copy()
        poses.append(positions)
        # One modeled joint deliberately clips, with opposite commands across heads.
        chunk = np.zeros((len(positions), 4, 12), dtype=np.float32)
        chunk[:, 0, 6:9] = np.rad2deg(positions[:, 3:]) + [180, -3, 2]
        chunk[:, 1, 6:9] = [-175, 2.5, 6]
        return chunk

    controller = AbsoluteChunkPlayback(predict, actions_per_request=2)
    trace = plant.rollout([101], controller, response=0.5)
    trace["live_pose_at_issue"] = np.stack(poses)
    trace["raw_chunk_degrees"] = np.stack(controller.chunks)
    trace["issue_and_head"] = np.array([(e.issue_tick, e.horizon) for e in controller.steps])
    ref = SingleArmReference(mujoco.MjModel.from_xml_path(str(XML)))
    return trace, ref


def test_independent_pose_and_head_replay_matches_clipped_half_response(original):
    from kedalion.sim.absolute_chunk_reference import verify_absolute_trace

    trace, ref = original
    norms = verify_absolute_trace(trace, ref, [101], 0.5, 2)
    assert norms.shape == (2, 32) and trace["clipped"].any()
    np.testing.assert_allclose(norms, np.linalg.norm(trace["next_error_m"], axis=2) * 1000)


@pytest.mark.parametrize(
    "edit",
    [
        "head",
        "issue",
        "stale_pose",
        "wrong_sign",
        "wrong_group",
        "target",
        "step",
        "site",
        "missing_chunk",
    ],
)
def test_rehashed_simulated_trace_cannot_substitute_a_different_action_or_pose(original, edit):
    from kedalion.sim.absolute_chunk_reference import verify_absolute_trace

    trace, ref = original
    bad = {k: v.copy() for k, v in trace.items()}
    if edit == "head":
        bad["issue_and_head"][1, 1] = 0
    if edit == "issue":
        bad["issue_and_head"][2, 0] = 0
    if edit == "stale_pose":
        bad["live_pose_at_issue"][2] = bad["live_pose_at_issue"][0]
    if edit == "wrong_sign":
        bad["direction"] *= -1
    if edit == "wrong_group":
        bad["group"] += 1
    if edit == "target":
        bad["raw_chunk_degrees"][1, 0, 1, 6:9] = 25
    if edit == "step":
        bad["right_after"][0, 2, 0] += 0.01
    if edit == "site":
        bad["next_error_m"][0, 4, 0] += 0.01
    if edit == "missing_chunk":
        bad["raw_chunk_degrees"] = bad["raw_chunk_degrees"][:-1]
    with pytest.raises(ValueError):
        verify_absolute_trace(bad, ref, [101], 0.5, 2)
