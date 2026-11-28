"""A runnable local reference for causal paired trajectories, controls and independent replay."""

import json
import shutil

import numpy as np
import pytest

from kedalion.evidence.bundle import write_manifest, write_sha256sums


def test_candidate_only_small_cli_generates_and_read_only_verifies(tmp_path, capsys):
    from kedalion.sim.relative_motion_benchmark import main

    out = tmp_path / "run"
    assert main(["generate", "--profile", "small", "--out", str(out)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["scope"] == "SIMULATION_ONLY_REFERENCE"
    assert report["train_groups"] == [0] and report["held_out_groups"] == [96]
    assert report["teacher_source_transitions"] == 128
    assert set(report["controls"]) == {
        "teacher-half",
        "teacher-instant",
        "hold-half",
        "hold-instant",
    }
    assert all(c["steps"] == 64 for c in report["controls"].values())
    before = {f.name: (f.stat().st_mtime_ns, f.read_bytes()) for f in out.iterdir()}
    assert main(["verify", "--run", str(out)]) == 0
    verified = json.loads(capsys.readouterr().out)
    assert verified["independent_transitions"] == 384
    assert verified["report"] == report
    assert before == {f.name: (f.stat().st_mtime_ns, f.read_bytes()) for f in out.iterdir()}
    assert main(["generate", "--profile", "small", "--out", str(out)]) == 2
    assert before == {f.name: (f.stat().st_mtime_ns, f.read_bytes()) for f in out.iterdir()}


@pytest.fixture(scope="module")
def saved(tmp_path_factory):
    from kedalion.sim.relative_motion_benchmark import generate

    dest = tmp_path_factory.mktemp("benchmark") / "small"
    generate("small", dest)
    return dest


@pytest.mark.parametrize(
    "case", ["change_one_ulp", "delete_tick", "swap_ticks", "missing_source", "summary"]
)
def test_locally_rehashed_change_refuses(tmp_path, saved, capsys, case):
    from kedalion.sim.relative_motion_benchmark import main

    out = tmp_path / "edited"
    shutil.copytree(saved, out)
    if case == "summary":
        p = out / "report.json"
        doc = json.loads(p.read_bytes())
        doc["controls"]["teacher-half"]["steps"] += 1
        p.write_text(json.dumps(doc))
    elif case == "missing_source":
        (out / "source.npz").unlink()
    else:
        path = out / "hold-half.npz"
        with np.load(path, allow_pickle=False) as archive:
            cols = {k: archive[k] for k in archive.files}
        if case == "change_one_ulp":
            arr = cols["right_after"]
            arr[1, 4, 2] = np.nextafter(arr[1, 4, 2], np.inf)
        elif case == "delete_tick":
            for k, v in list(cols.items()):
                if v.ndim == 3:
                    cols[k] = v[:, :-1, :]
        else:
            for v in cols.values():
                if v.ndim == 3:
                    v[:, [4, 5], :] = v[:, [5, 4], :]
        np.savez_compressed(path, **cols)
    write_manifest(out)
    write_sha256sums(out)
    assert main(["verify", "--run", str(out)]) == 2
    refusal = capsys.readouterr()
    assert refusal.out == "" and "refused" in refusal.err


def test_interrupted_generation_never_publishes_or_leaves_scratch(tmp_path, monkeypatch):
    from kedalion.sim import relative_motion_benchmark as bench

    def interrupted(*_args, **_kwargs):
        raise ValueError("deliberately interrupted")

    with monkeypatch.context() as m:
        m.setattr(bench.RelativeMotionPlant, "rollout", interrupted)
        with pytest.raises(ValueError, match="interrupted"):
            bench.generate("small", tmp_path / "out")
    assert list(tmp_path.iterdir()) == []


def test_fixed_reference_split_uses_all_original_train_and_heldout_groups():
    from kedalion.sim.relative_motion_benchmark import split

    assert split("full") == (list(range(96)), list(range(96, 128)))
    with pytest.raises(ValueError, match="profile"):
        split("other")


def test_independent_fk_catches_a_reproducible_producer_error(tmp_path, monkeypatch):
    from kedalion.sim import relative_motion_benchmark as bench

    original = bench.RelativeMotionPlant.rollout

    def reproducibly_wrong(self, *args, **kwargs):
        trace = original(self, *args, **kwargs)
        trace["current_error_m"][0, 12, 2] += 0.01
        trace["structured"][0, 12, 5] += 0.01
        return trace

    monkeypatch.setattr(bench.RelativeMotionPlant, "rollout", reproducibly_wrong)
    dest = tmp_path / "corrupt"
    with pytest.raises(ValueError, match="independent"):
        bench.generate("small", dest)
        bench.verify(dest)


def test_corrupt_rehashed_numpy_zip_is_a_cli_refusal(saved, tmp_path, capsys):
    from kedalion.sim.relative_motion_benchmark import main

    target = tmp_path / "damaged"
    shutil.copytree(saved, target)
    (target / "source.npz").write_bytes(b"PK\x03\x04broken zip")
    write_manifest(target)
    write_sha256sums(target)
    assert main(["verify", "--run", str(target)]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "refused" in captured.err
