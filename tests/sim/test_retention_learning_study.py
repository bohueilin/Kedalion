import hashlib
import io

import numpy as np
import pytest

from kedalion.sim import retention_learning_study as study


def source_view(root):
    sr = root / "signals"
    sr.mkdir()
    records = []
    for turn in (-90, 0, 90):
        for level in (0, 2, 4):
            angle = np.zeros(800)
            angle[200:400] = np.linspace(0, np.deg2rad(turn), 200)
            angle[400:] = angle[399]
            height = np.arange(800, dtype=int)
            height[799] += level
            packet = dict(
                time_ticks=np.arange(1, 801),
                angle_rad=angle,
                load=np.r_[np.zeros(400), np.full(400, level)],
                ruler_px=height,
                reaction=np.full(800, level / 2),
            )
            buf = io.BytesIO()
            np.savez_compressed(buf, **packet)
            b = buf.getvalue()
            h = hashlib.sha256(b).hexdigest()
            (sr / (h + ".npz")).write_bytes(b)
            records.append(
                dict(
                    trial=f"{turn}/{level}",
                    block="case",
                    turn=turn,
                    load=level,
                    initial_deg=0,
                    applied_load=level,
                    signal=h,
                )
            )
    return records, sr


def test_public_features_have_explicit_time_and_program_boundaries(tmp_path):
    rows, signals = source_view(tmp_path)
    cases, bank = study.public_features(rows, signals)
    assert cases[0]["case"] == "case" and len(cases[0]["signals"]) == 9
    assert set(cases[0]) == {"case", "signals", "trials", "signature"}
    assert bank["passive_height"].shape == (1, 200) and bank["passive_height_reaction"].shape == (
        1,
        400,
    )
    assert list(bank["passive_height"][0]) == list(range(200))
    assert bank["active_travel"][0].tolist() == [400, 402, 404] * 3
    assert bank["active_travel_reaction"][0].tolist() == [400, 0, 0, 402, 2, 1, 404, 4, 2] * 3


def test_extractor_refuses_mixed_or_missing_source_program(tmp_path):
    rows, signals = source_view(tmp_path)
    with pytest.raises(ValueError, match="schedule"):
        study.public_features(rows[:-1], signals)
    shuffled = [dict(r) for r in rows]
    shuffled[0]["signal"], shuffled[1]["signal"] = shuffled[1]["signal"], shuffled[0]["signal"]
    with pytest.raises(ValueError, match="program"):
        study.public_features(shuffled, signals)
    p = next(signals.glob("*.npz"))
    p.write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest"):
        study.public_features(rows, signals)


def test_parent_identity_refuses_rehashed_unrelated_source(tmp_path):
    root = tmp_path / "parent"
    root.mkdir()
    (root / "report.json").write_text("{}")
    (root / "manifest.json").write_text("{}")
    dest = tmp_path / "run"
    with pytest.raises(ValueError, match="parent"):
        study.generate(root, dest)
    assert not dest.exists()


def test_per_class_selective_coverage_keeps_nuisance_in_the_roster():
    a = [
        dict(mechanism="keeper", truth=1, forced=1),
        dict(mechanism="coindexed_obstacle", truth=0, forced=1),
    ]
    r = study.score_policy(a, [None, None])
    assert r["per_class"]["coindexed_obstacle"]["cases"] == 1
    assert r["per_class"]["coindexed_obstacle"]["selective_error"] is None
    p = study.score_policy(a, [1, 1])
    assert p["per_class"]["keeper"]["confusion"]["tp"] == 1
    assert p["per_class"]["coindexed_obstacle"]["confusion"]["fp"] == 1


def test_packaging_binds_the_original_design_and_its_unchanged_scientific_fields(tmp_path):
    import json

    protocol, bindings = study.read_protocol(study.DESIGN)
    assert bindings["protocol"] == study.PIN
    assert bindings["packaged_protocol"] != study.PIN
    changed = tmp_path / "study.json"
    changed.write_text(json.dumps(protocol | {"unit": "split sibling trials across folds"}))
    with pytest.raises(ValueError, match="protocol"):
        study.read_protocol(changed)
