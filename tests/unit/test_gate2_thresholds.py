import re
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from kedalion.gates.gate2_thresholds import Gate2Thresholds

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"


def test_values_carry_their_appendix_numbers() -> None:
    t = Gate2Thresholds.from_yaml(CONFIG)
    assert (
        t.gate_thresholds_version == 3
    )  # D-N chunk turnaround budget added; digest version bumped
    assert (t.promotion.latency.p50_max_ms, t.promotion.latency.p99_max_ms) == (
        8.0,
        20.0,
    )
    assert t.promotion.latency.min_ticks == 10000
    assert t.promotion.envelope.max_violating_frames == 0
    assert t.promotion.injections.min_per_class == 20
    assert t.promotion.injections.required == ("camera_freeze", "inference_stall")
    assert t.promotion.injections.classes["camera_freeze"].max_latency_ticks == 2
    assert t.promotion.injections.classes["servo_bus_loss"].max_latency_ticks == 5
    assert t.promotion.shadow.max_divergence_tick_fraction is None
    assert t.post_session.min_n_claim == 30
    assert t.post_session.aa_quantile == 0.95
    assert (
        t.post_session.hard_intervention_episodes_max,
        t.post_session.hard_intervention_per_rollouts,
    ) == (2, 20)
    assert t.post_session.motor_temp_max_c == 60.0


def test_every_value_line_cites_a_table_or_tbd_measure() -> None:
    for number, line in enumerate(CONFIG.read_text(encoding="utf-8").splitlines(), start=1):
        body = line.split("#", 1)[0].strip()
        if not body or body.endswith(":"):
            continue
        assert re.search(r"#.*(Table \d|TBD-measure)", line), (
            f"line {number} has no citation: {line}"
        )


def test_digest_is_stable_and_tracks_values(tmp_path: Path) -> None:
    t = Gate2Thresholds.from_yaml(CONFIG)
    assert re.fullmatch(r"[0-9a-f]{64}", t.digest())
    assert Gate2Thresholds.from_yaml(CONFIG).digest() == t.digest()
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    data["post_session"]["min_n_claim"] = 29
    edited = tmp_path / "edited.yaml"
    edited.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert Gate2Thresholds.from_yaml(edited).digest() != t.digest()


def test_required_class_without_thresholds_is_rejected(tmp_path: Path) -> None:
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    del data["promotion"]["injections"]["classes"]["camera_freeze"]
    broken = tmp_path / "broken.yaml"
    broken.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValidationError, match="required injection classes"):
        Gate2Thresholds.from_yaml(broken)
