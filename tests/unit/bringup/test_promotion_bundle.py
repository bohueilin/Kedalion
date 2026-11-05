from pathlib import Path

from kedalion.bringup.promotion_bundle import (
    ShadowChunk,
    ShadowRecord,
    ShadowTick,
    tick_rows,
)
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds

REPO = Path(__file__).resolve().parents[3]
THRESHOLDS = Gate2Thresholds.from_yaml(REPO / DEFAULT_THRESHOLDS_PATH)
CKPT = "c" * 64
ACTION = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}


def small_record():
    """Three tap ticks (tick 2 missing) and one two-step chunk predicted at tick 0."""
    return ShadowRecord(
        schema_version=1,
        checkpoint_sha256=CKPT,
        horizons=(0, 1),
        ticks=[ShadowTick(tick=t, t_loop_start=0, t_send_end=2_000_000) for t in (0, 1, 3)],
        chunks=[
            ShadowChunk(
                tick=0, t_start=0, t_end=1, chunk=[ACTION, ACTION | {"left_gripper.pos": 12.0}]
            )
        ],
        human=[ACTION, ACTION, ACTION],
        divergence={},
    )


def test_tick_rows_keep_the_tap_ticks_and_flag_divergence():
    rows = tick_rows(small_record(), None)
    assert [row["tick"] for row in rows] == [0, 1, 3]  # a gap stays visible to the gate
    assert {row["l_loop_ms"] for row in rows} == {2.0}  # Table 7d L_loop
    assert [row["shadow_divergence"] for row in rows] == [False, True, False]
    assert not any(row["shadow_divergence"] for row in tick_rows(small_record(), 5.0))
