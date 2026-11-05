from pathlib import Path

from kedalion.bringup.config import Block1Config
from kedalion.bringup.policy_feed import ChunkQueue
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig

REPO = Path(__file__).resolve().parents[3]
LIMITS = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
LIVENESS = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
SLOT = 1_000_000_000 // LIVENESS.loop_hz
HOLD_STILL = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}  # the fake's pose
RANGES = {"left_shoulder_pan.pos": (-90.0, 90.0), "left_gripper.pos": (0.0, 100.0)}
CAPS = {"left_shoulder_pan.pos": 5.0, "left_gripper.pos": 5.0}  # TELEOP caps (Table 8a S6)


def test_shipped_policy_feed_settings():
    cfg = Block1Config.from_yaml(REPO / "configs/bringup/block1.yaml")
    feed = cfg.policy_feed
    assert feed.n_action_steps == 25  # Table 4a lab value
    assert (feed.computation_s, feed.constraint_s, feed.switch_interval_s) == (0.002, 0.005, 5e-4)
    assert int(cfg.chunk_inference.budget_factor * feed.n_action_steps) == 12  # refill at 12


def test_queue_commits_by_tick_and_a_newer_chunk_replaces_the_rest():
    queue = ChunkQueue()
    assert queue.commit(10, [{"a": float(j)} for j in range(25)], now=13) == 22
    assert queue.pop(12) is None and queue.pop(13) == {"a": 3.0}
    assert queue.remaining(13) == 21
    queue.commit(20, [{"a": 100.0 + j} for j in range(5)], now=21)
    assert queue.pop(21) == {"a": 101.0} and queue.remaining(21) == 3
    assert queue.pop(30) is None and queue.remaining(30) == 0
