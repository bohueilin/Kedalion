"""Join complete paired source/decoded observations and replay the held-out bytes."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from kedalion.sim.card_interventions import make_card
from kedalion.sim.spatial_cue import SpatialCueFit

ROOT = Path(__file__).resolve().parents[2]
XML = ROOT / "third_party/menagerie/robotstudio_so101/so101.xml"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def corpus_rows():
    rows, images = [], []
    for group in [12]:
        for direction in [-1, 1]:
            for task in [-1, 1]:
                for family in ["missing", "clean"]:
                    present = family != "missing"
                    idx = len(images) if present else -1
                    rows.append((group, direction, task, family, present, idx))
                    if present:
                        images.append(make_card(group, direction, task, family))
    decoded = np.stack(images)
    # Every observed glyph now has a blemish that the two-tone grammar will detect.
    for a in decoded:
        a[4, 5] = a[0, 0] ^ 1
    values = dict(
        zip(
            ("group", "direction", "task", "family", "present", "frame_index"),
            (np.array(x) for x in zip(*rows, strict=True)),
            strict=True,
        )
    )
    return values | {"source_gray": np.stack(images), "decoded_gray": decoded}


def test_static_multilevel_features_preserve_the_direct_frozen_forward_pass():
    from kedalion.sim.codec_card_study import FixedPictures

    c = corpus_rows()
    rng = np.random.default_rng(43)
    q = rng.normal(size=(4, 2, 6))
    m, _ = SpatialCueFit.fit(q, c["source_gray"], rng.normal(size=(4, 3)), updates=0)
    fixed = FixedPictures(m, c["decoded_gray"])
    for observed in (q, -q):
        np.testing.assert_array_equal(
            fixed.predict(observed, c["decoded_gray"]), m.predict(observed, c["decoded_gray"])
        )
    with pytest.raises(ValueError, match="bound"):
        fixed.predict(q, c["source_gray"])


@pytest.mark.parametrize(
    "error", ["duplicate", "swapped-source", "extra", "frame-reused", "fabricated-absence"]
)
def test_corpus_refuses_wrong_identity_even_when_arrays_have_plausible_shapes(error):
    from kedalion.sim.codec_card_study import JoinedCards

    rows = corpus_rows()
    if error == "duplicate":
        rows["task"][0] = rows["task"][2]
    elif error == "swapped-source":
        rows["source_gray"][[0, 1]] = rows["source_gray"][[1, 0]]
    elif error == "extra":
        rows["group"][-1] += 1
    elif error == "frame-reused":
        rows["frame_index"][3] = 0
    elif error == "fabricated-absence":
        rows["frame_index"][0] = 1
    with pytest.raises(ValueError):
        JoinedCards(rows, [12], ["clean", "missing"])


def test_real_paired_study_reports_held_decoded_glyph_and_exact_source_motion(
    tmp_path, monkeypatch
):
    from kedalion.sim import codec_card_study as study

    rows = corpus_rows()
    path = tmp_path / "paired.npz"
    np.savez(path, **rows)
    rng = np.random.default_rng(16)
    weights = tmp_path / "model.npz"
    np.savez(
        weights,
        kernels=rng.normal(size=(8, 3, 3)),
        bias=rng.normal(size=8),
        readout=rng.normal(size=8),
        offset=np.array(0.9),
        state_weights=rng.normal(size=(28, 3)),
        mean=np.zeros(6),
        scale=np.ones(6),
    )
    spec = {
        "weights_sha256": digest(weights),
        "groups": {"development": [12, 12]},
        "families": {"development": ["clean", "missing"]},
    }
    design = tmp_path / "study.json"
    design.write_text(json.dumps(spec))
    monkeypatch.setattr(study, "DESIGN_PIN", digest(design))
    out = tmp_path / "result"
    args = dict(
        design=design, split="development", corpus=path, checkpoint=weights, xml=XML, output=out
    )
    with pytest.raises(ValueError, match="corpus"):
        study.run_video_study(corpus_sha256="0" * 64, **args)
    assert not out.exists()
    report = study.run_video_study(corpus_sha256=digest(path), **args)
    cells = report["cells"]
    assert cells["source/guarded/clean"]["accepted_presentations"] == 4
    assert cells["decoded/guarded/clean"]["stationary_trajectories"] == 4
    assert cells["decoded/raw/clean"]["raw_nonzero_commands"] > 0
    assert cells["decoded/guarded/missing"]["raw_proposals"] == 0
    assert (
        cells["source/raw/clean"]["trajectory_mm"] == cells["source/guarded/clean"]["trajectory_mm"]
    )
    assert report["corpus_sha256"] == digest(path)
    assert len(report["trace_sha256"]) == 20
    trace = out / "traces/decoded-guarded-clean-1.npz"
    assert report["trace_sha256"][trace.name] == digest(trace)
    with np.load(trace) as tr:
        np.testing.assert_array_equal(tr["card"], rows["decoded_gray"][[1, 3]])
        np.testing.assert_array_equal(tr["executed_deg"], 0)
        assert np.any(tr["raw_deg"][:, 1:] != 0)
    with pytest.raises(FileExistsError):
        study.run_video_study(corpus_sha256=digest(path), **args)
