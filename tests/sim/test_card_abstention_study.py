"""Publish one complete and traceable simulated abstention study or leave no result."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "docs/protocols/card-abstention-study.json"
XML = ROOT / "third_party/menagerie/robotstudio_so101/so101.xml"


def pin(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_cli_refuses_unregistered_design_and_checkpoint_before_publication(tmp_path):
    from kedalion.sim.card_abstention_study import main

    output = tmp_path / "result"
    changed = tmp_path / "design.json"
    changed.write_bytes(DESIGN.read_bytes() + b" ")
    weights = tmp_path / "weights.npz"
    weights.write_bytes(b"unregistered")
    for design in (changed, DESIGN):
        assert (
            main(
                [
                    "--split",
                    "development",
                    "--design",
                    str(design),
                    "--checkpoint",
                    str(weights),
                    "--xml",
                    str(XML),
                    "--output",
                    str(output),
                ]
            )
            == 2
        )
        assert not output.exists()


def small_inputs(tmp_path, monkeypatch):
    from kedalion.sim import card_abstention_study as study

    weights = tmp_path / "weights.npz"
    np.savez(
        weights,
        kernels=np.ones((8, 3, 3)),
        bias=np.zeros(8),
        readout=np.ones(8),
        offset=1.0,
        state_weights=np.ones((28, 3)),
        mean=np.zeros(6),
        scale=np.ones(6),
    )
    spec = json.loads(DESIGN.read_bytes())
    spec.update(
        weights_sha256=pin(weights),
        groups={"development": [11, 11]},
        families={"development": ["clean", "missing"]},
    )
    design = tmp_path / "small.json"
    design.write_text(json.dumps(spec))
    monkeypatch.setattr(study, "DESIGN_PIN", pin(design))
    return dict(
        split="development", checkpoint=weights, design=design, xml=XML, output=tmp_path / "result"
    )


def test_complete_study_binds_individual_traces_and_refuses_a_repeat(tmp_path, monkeypatch):
    from kedalion.sim.card_abstention_study import run_study

    args = small_inputs(tmp_path, monkeypatch)
    run_study(**args)
    out = args["output"]
    report = json.loads((out / "report.json").read_bytes())
    assert report["weights_sha256"] == pin(args["checkpoint"])
    assert report["groups"] == [11]
    assert report["xml_sha256"] == pin(XML)
    assert report["design_sha256"] == pin(args["design"])
    policies = ("raw", "guarded", "component", "hold")
    families = ("clean", "missing")
    assert set(report["cells"]) == {
        f"{policy}/{family}" for policy in policies for family in families
    }
    assert len(report["contrasts"]) == 4
    assert len(report["trace_sha256"]) == 16
    for name, digest in report["trace_sha256"].items():
        trace = out / "traces" / name
        assert pin(trace) == digest
        with np.load(trace, allow_pickle=False) as arrays:
            np.testing.assert_array_equal(arrays["group"], [11, 11])
    original = pin(out / "report.json")
    with pytest.raises(FileExistsError):
        run_study(**args)
    assert pin(out / "report.json") == original


def test_failure_partway_keeps_the_requested_output_unpublished(tmp_path, monkeypatch):
    from kedalion.sim import card_abstention_study as study

    args = small_inputs(tmp_path, monkeypatch)
    # An exception on the second sign leaves one real trace in the staging directory.
    original = study.abstention_rollout

    def interrupted(plant, model, groups, task, family, policy):
        if task == -1:
            raise ValueError("interrupted cell")
        return original(plant, model, groups, task, family, policy)

    monkeypatch.setattr(study, "abstention_rollout", interrupted)
    with pytest.raises(ValueError, match="interrupted cell"):
        study.run_study(**args)
    assert not args["output"].exists()
    assert {p.name for p in tmp_path.iterdir()} == {"small.json", "weights.npz"}
