import numpy as np
import pytest

from kedalion.sim import custody_seating_observer as obs
from kedalion.sim import custody_seating_study as study
from kedalion.sim.dock_pixels import png_bytes


def test_native_same_height_false_support_and_raised_support():
    seat = study.native_support("seat")
    coincident = study.native_support("coincident_stand")
    raised = study.native_support("raised_stand")
    assert np.array_equal(seat["bottom_m"], coincident["bottom_m"])
    assert np.all(np.asarray(raised["bottom_m"]) - seat["bottom_m"] > 0)
    assert all(v > 0 for v in seat["seat_force_N"])
    for alternative in (coincident, raised):
        assert not any(alternative["seat_force_N"])
        assert all(v > 0 for v in alternative["stand_force_N"])
    for r in (seat, coincident, raised):
        assert len(r["time_ns"]) == len(r["contacts"]) == 5
        assert len(set(r["time_ns"])) == 5


def test_side_view_camera_keeps_ambiguous_and_missing_cases_visible():
    ms = study.native_support("seat")
    z = ms["bottom_m"][0]
    for control, status in [
        ("complete", "COMPATIBLE"),
        ("side_missing", "MISSING"),
        ("side_ambiguous", "AMBIGUOUS"),
    ]:
        img = study.side_view(z, 0.25, control)
        assert obs.side_receipt(png_bytes(img))["status"] == status


def test_native_height_twins_and_wrong_switch_are_visible_in_denominators():
    packet = study.dock_population(groups=[96])
    rows = packet["rows"]
    assert len(rows) == 3 * 4 * 4 * 5

    def get(support, hist, clock, mode):
        return next(
            r
            for r in rows
            if (r["support"], r["history"], r["clock"], r["control"])
            == (support, hist, clock, mode)
        )

    a = get("seat", "excursion", "full", "complete")
    b = get("coincident_stand", "excursion", "full", "complete")
    assert a["top"] == b["top"] and a["side"] == b["side"]
    assert a["raw"][2:] == [obs.WITNESSED, obs.WITNESSED]
    assert b["raw"][2:] == [obs.NO_WITNESS, obs.NO_WITNESS]
    assert get("coincident_stand", "excursion", "full", "wrong_interface_key")["raw"][2:] == [
        obs.WITNESSED,
        obs.WITNESSED,
    ]
    sparse = get("seat", "excursion", "endpoints", "complete")
    assert sparse["top"] == get("seat", "stationary", "endpoints", "complete")["top"]
    assert sparse["raw"][3] == obs.NO_WITNESS


def test_refuses_wrong_source_before_publication(tmp_path):
    src = tmp_path / "parent"
    src.mkdir()
    (src / "report.json").write_text("{}")
    out = tmp_path / "run"
    with pytest.raises(ValueError, match="parent"):
        study.generate(src, out)
    assert not out.exists()


def test_packaged_protocol_matches_prospective_semantics_and_rejects_an_edit(tmp_path):
    import json

    design, bindings = study.read_protocol(study.DESIGN)
    assert bindings["protocol_sha256"] == study.PIN
    assert bindings["packaged_protocol_sha256"] != study.PIN
    assert bindings["protocol_semantic_sha256"] != study.PIN
    changed = tmp_path / "design.json"
    changed.write_text(json.dumps(design | {"dock_subject": "changed after scoring"}))
    with pytest.raises(ValueError, match="protocol"):
        study.read_protocol(changed)
