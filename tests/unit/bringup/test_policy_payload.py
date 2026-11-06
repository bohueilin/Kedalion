"""The stub feed carries the same observation payload surface as rollout refill ticks."""

import sys
from types import SimpleNamespace


def test_observation_payload_builds_observation_keys_with_rollout_features(monkeypatch):
    from kedalion.lerobot_adapters import policy_payload

    features = {
        "observation.state": {"names": ["left_shoulder_pan.pos"]},
        "observation.images.wrist_left": {"names": ["height", "width", "channels"]},
    }
    monkeypatch.setattr(policy_payload, "dataset_features", lambda robot: features)

    def build(actual, obs, *, prefix):
        assert actual is features and prefix == "observation"
        return {
            "observation.state": [obs["left_shoulder_pan.pos"]],
            "observation.images.wrist_left": obs["wrist_left"],
        }

    monkeypatch.setitem(
        sys.modules, "lerobot.utils.constants", SimpleNamespace(OBS_STR="observation")
    )
    monkeypatch.setitem(
        sys.modules, "lerobot.utils.feature_utils", SimpleNamespace(build_dataset_frame=build)
    )
    obs = {"left_shoulder_pan.pos": 1.5, "wrist_left": b"frame bytes"}
    assert policy_payload.observation_payload(object())(obs) == {
        "observation.state": [1.5],
        "observation.images.wrist_left": b"frame bytes",
    }


def test_stub_policy_request_carries_observation_bytes(
    tmp_path, fake_bimanual, policy_fakes, monkeypatch
):
    from pathlib import Path

    from kedalion.bringup import policy_link
    from kedalion.bringup.config import Block1Config
    from kedalion.lerobot_adapters import policy_payload, selftest
    from tests.unit.bringup.test_selftest import RANGES, guarded

    robot, supervisor, _, clock = guarded(tmp_path, fake_bimanual, policy_fakes)
    _, link_class = policy_fakes
    seen = []

    class Link(link_class):
        def __init__(self, factory, kwargs):
            super().__init__(clock, kwargs["target"], kwargs["n_action_steps"])

        def wait_ready(self):
            return {"policy": "hold_still"}

        def request(self, tick, payload, stall_s=0.0, probe=None):
            seen.append(payload)
            return super().request(tick, payload, stall_s, probe)

    monkeypatch.setattr(policy_link, "PolicyLink", Link)
    monkeypatch.setitem(
        sys.modules,
        "kedalion.lerobot_adapters.kedalion_guarded",
        SimpleNamespace(follower_ranges=lambda root: RANGES),
    )
    monkeypatch.setattr(
        policy_payload,
        "observation_payload",
        lambda actual: lambda obs: {"observation.state": list(obs.values())},
    )
    root = Path(__file__).resolve().parents[3]
    block1 = Block1Config.from_yaml(root / "configs/bringup/block1.yaml")
    feed = selftest._stub_feed(root, supervisor, fake_bimanual.positions, block1, robot)
    feed.step(robot)
    assert seen == [{"observation.state": [0.0, 10.0]}]
