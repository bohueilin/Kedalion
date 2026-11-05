"""Commissioning keypoint steps on the pinned SO101 model, without hardware."""

import math

import mujoco
import numpy as np

from kedalion.sim.model import JointMapping, lerobot_to_model, load_arm, load_unit_maps


def test_pinned_model_keypoints_remain_within_commissioning_step():
    from kedalion.safety.limiter import commissioning_step
    from kedalion.sim.commissioning import keypoints

    model = load_arm("third_party/menagerie/robotstudio_so101/so101.xml")
    mapping = JointMapping.single(load_unit_maps("configs/sim/joint_mapping.yaml")["left"])
    data = mujoco.MjData(model)
    start = dict.fromkeys(mapping.lerobot_keys(), 0.0)
    goal = dict.fromkeys(start, 70.0)

    def fk(frame):
        data.qpos[:] = lerobot_to_model(frame, mapping)
        mujoco.mj_forward(model, data)
        return keypoints(model, data)

    bound = 0.25 / 30  # Table 8a S6; Table 5
    sent, clamped = commissioning_step(start, goal, dict.fromkeys(goal, 70.0), fk, bound)
    assert clamped == set(goal) and sent != start
    assert max(math.dist(a, b) for a, b in zip(fk(start), fk(sent), strict=True)) <= bound
    # Very small proposals pass unchanged and no keypoint aliases the mutable MjData.
    small = {k: sent[k] / 100 for k in sent}
    assert commissioning_step(start, small, dict.fromkeys(goal, 70.0), fk, bound) == (small, set())
    assert len(fk(start)) >= model.nbody - 1 + model.nsite
    assert np.isfinite(fk(sent)).all()
