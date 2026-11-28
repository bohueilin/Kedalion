"""Source-bound train-only fits and independently checked causal feedback."""

import json
import shutil
from hashlib import sha256

import numpy as np
import pytest

from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.sim import relative_motion_benchmark as bench


@pytest.fixture(scope="module")
def source(tmp_path_factory):
    path = tmp_path_factory.mktemp("reference") / "small"
    bench.generate("small", path)
    return path, sha256((path / "SHA256SUMS").read_bytes()).hexdigest()


def read_arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {k: archive[k] for k in archive.files}


def cli(name, source, dest):
    from kedalion.sim.relative_motion_affine import main

    path, pin = source
    output_option = "--out" if name == "compare" else "--run"
    return main([name, "--source", str(path), "--source-sha256", pin, output_option, str(dest)])


@pytest.fixture(scope="module")
def saved(tmp_path_factory, source):
    from kedalion.sim.relative_motion_affine import compare

    dest = tmp_path_factory.mktemp("comparison") / "small"
    compare(*source, dest)
    return dest


def test_complete_comparison_compact_cli_readonly_verification(tmp_path, source, capsys):
    dest = tmp_path / "run"
    assert cli("compare", source, dest) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema_id"] == "kedalion.relative-motion-affine.v1"
    assert report["parent"]["sha256sums_sha256"] == source[1]
    assert (
        report["parent"]["source_npz_sha256"]
        == sha256((source[0] / "source.npz").read_bytes()).hexdigest()
    )
    assert report["train_groups"] == [0] and report["held_out_groups"] == [96]
    assert set(report["closed_loop"]) == {
        f"{p}-{r}"
        for p in ("paired", "receiver", "structured", "swapped_donor", "reversed_teacher")
        for r in ("instant", "half")
    }
    for v in report["closed_loop"].values():
        assert (v["steps"], v["groups"], v["episodes"]) == (64, 1, 2)
    assert {
        k: (v["train_rows"], v["heldout_rows"]) for k, v in report["open_loop"].items()
    } == dict.fromkeys(("paired", "structured", "receiver"), (64, 64))
    before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in dest.iterdir()}
    assert cli("verify", source, dest) == 0
    verified = json.loads(capsys.readouterr().out)
    assert verified["report"] == report
    assert verified["independent_affine_transitions"] == 640
    assert verified["independent_parent_transitions"] == 384
    assert verified["independent_fits"] == 3
    assert cli("compare", source, dest) == 2
    assert before == {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in dest.iterdir()}


def test_changed_heldout_targets_cannot_change_training_coefficients(source):
    from kedalion.sim.relative_motion_affine import fit

    rows = read_arrays(source[0] / "source.npz")
    before, before_mae = fit(rows)
    rows["labels"][~rows["train_mask"]] += 1.0
    after, after_mae = fit(rows)
    assert before_mae != after_mae
    for k in ("paired", "structured", "receiver"):
        assert np.array_equal(before[k], after[k])


def test_wrong_source_pin_or_destination_inside_source_writes_nothing(source, tmp_path):
    path, pin = source
    out = tmp_path / "wrong"
    assert cli("compare", (path, "0" * len(pin)), out) == 2
    assert not out.exists()
    nested = path / "forbidden"
    assert cli("compare", source, nested) == 2
    assert not nested.exists()


@pytest.mark.parametrize(
    "case",
    [
        "different_source",
        "coefficient",
        "wrong_group",
        "reordered_twins",
        "one_ulp",
        "removed_trace",
        "reported_score",
    ],
)
def test_locally_rehashed_comparison_still_refuses(tmp_path, source, saved, case, capsys):
    out = tmp_path / "edited"
    shutil.copytree(saved, out)
    if case in {"different_source", "reported_score"}:
        path = out / "report.json"
        report = json.loads(path.read_bytes())
        if case == "different_source":
            report["parent"]["sha256sums_sha256"] = "0" * 64
        else:
            report["closed_loop"]["structured-half"]["next_mean_mm"] = 0
        path.write_text(json.dumps(report))
    elif case == "removed_trace":
        (out / "receiver-half.npz").unlink()
    else:
        path = out / ("coefficients.npz" if case == "coefficient" else "paired-instant.npz")
        a = read_arrays(path)
        if case == "coefficient":
            a["receiver"][0, 0] += 0.01
        elif case == "wrong_group":
            a["group"][:] = 0  # A real training group with the same two directions.
        elif case == "reordered_twins":
            a = {k: v[::-1] for k, v in a.items()}
        else:
            row = a["applied"]
            row[0, 0, 0] = np.nextafter(row[0, 0, 0], np.inf)
        np.savez_compressed(path, **a)
    write_manifest(out)
    write_sha256sums(out)
    assert cli("verify", source, out) == 2
    captured = capsys.readouterr()
    assert not captured.out and "refused" in captured.err


def test_independent_fit_catches_reproducible_wrong_coefficients(tmp_path, source, monkeypatch):
    from kedalion.sim import relative_motion_affine as affine

    original = affine.fit

    def wrong(*args):
        coefs, scores = original(*args)
        coefs["receiver"][0, 0] += 0.01
        return coefs, scores

    monkeypatch.setattr(affine, "fit", wrong)
    out = tmp_path / "wrong"
    affine.compare(*source, out)
    with pytest.raises(ValueError, match="independent"):
        affine.verify(*source, out)


def test_independent_replay_catches_reproducible_wrong_twin(tmp_path, source, monkeypatch):
    from kedalion.sim import relative_motion_affine as affine

    original = affine.policy_callback

    def wrong(plant, coefs, name):
        return original(plant, coefs, "paired" if name == "swapped_donor" else name)

    monkeypatch.setattr(affine, "policy_callback", wrong)
    out = tmp_path / "wrong"
    affine.compare(*source, out)
    with pytest.raises(ValueError, match="independent"):
        affine.verify(*source, out)


def test_interrupted_comparison_never_publishes(tmp_path, source, monkeypatch):
    from kedalion.sim import relative_motion_affine as affine

    def interrupted(*args):
        raise ValueError("deliberately interrupted")

    monkeypatch.setattr(affine, "policy_callback", interrupted)
    with pytest.raises(ValueError, match="interrupted"):
        affine.compare(*source, tmp_path / "interrupted")
    assert list(tmp_path.iterdir()) == []


def test_valid_reference_with_same_ids_and_values_but_different_bytes_refuses(
    tmp_path, source, saved, capsys
):
    another = tmp_path / "another-reference"
    shutil.copytree(source[0], another)
    path = another / "source.npz"
    arrays = read_arrays(path)
    np.savez(path, **arrays)  # Identical ID membership and array values, alternate ZIP encoding.
    write_manifest(another)
    write_sha256sums(another)
    another_pin = sha256((another / "SHA256SUMS").read_bytes()).hexdigest()
    assert another_pin != source[1]
    assert bench.verify(another)["independent_transitions"] == 384
    assert cli("verify", (another, another_pin), saved) == 2
    assert "bound to a different source" in capsys.readouterr().err
