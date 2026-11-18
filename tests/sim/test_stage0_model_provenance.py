"""Stage 0 measurements bind the compiled model and the exact setup they evaluated."""

import json
import shutil
from pathlib import Path

import mujoco
import pytest

from kedalion.sim import cage_chunk_bench, cage_pose_bench, cpu_loop_bench, joint_map_sensitivity
from kedalion.sim.model import file_sha256
from tests.sim.test_joint_map_sensitivity import arguments

ROOT = Path(__file__).resolve().parents[2]
MODEL = Path("third_party/menagerie/robotstudio_so101")
RIG = "configs/robots/rig.yaml"
RULES = "configs/bringup/joint_map.yaml"


@pytest.fixture
def study_root(tmp_path):
    root = tmp_path / "study"
    shutil.copytree(ROOT / "configs", root / "configs")
    shutil.copytree(ROOT / MODEL, root / MODEL)
    return root


def run(kind, root):
    if kind == "cpu":
        out = root / "timing.json"
        assert (
            cpu_loop_bench.main(["--root", str(root), "--smoke-ticks", "1", "--out", str(out)]) == 0
        )
        return json.loads(out.read_bytes())
    if kind == "map":
        return joint_map_sensitivity.run_study(root, **arguments())["model"]
    if kind == "pose":
        return cage_pose_bench.benchmark(root, 1)
    return cage_chunk_bench.benchmark(root, 1)


@pytest.mark.parametrize("kind", ["cpu", "map"])
@pytest.mark.parametrize("alter", ["xml_and_pin", "mesh", "manifest"])
def test_tampered_compilable_asset_refuses_before_running(study_root, monkeypatch, kind, alter):
    folder = study_root / MODEL
    if alter == "xml_and_pin":
        path = folder / "so101.xml"
        before = file_sha256(path)
        path.write_bytes(path.read_bytes().replace(b"</mujoco>", b"<!-- changed -->\n</mujoco>"))
        cfg = study_root / "configs/sim/cage.yaml"
        cfg.write_text(cfg.read_text().replace(before, file_sha256(path)))
    elif alter == "mesh":
        mesh = folder / "assets/base_so101_v2.stl"
        contents = bytearray(mesh.read_bytes())
        contents[0] ^= 1  # First byte in the STL comment header; mesh remains valid.
        mesh.write_bytes(contents)
    else:
        sums = folder / "SHA256SUMS"
        sums.write_bytes(b"".join(reversed(sums.read_bytes().splitlines(keepends=True))))
    monkeypatch.setattr(cpu_loop_bench, "_run", lambda *_: pytest.fail("timing began"))
    monkeypatch.setattr(joint_map_sensitivity, "_trial", lambda *_: pytest.fail("trial began"))
    with pytest.raises(ValueError, match="model|pin|manifest|asset"):
        run(kind, study_root)
    assert not (study_root / "timing.json").exists()


@pytest.mark.parametrize("kind", ["cpu", "map", "pose", "chunk"])
@pytest.mark.parametrize("field", ["bindings", "native"])
def test_adr0005_engine_mismatch_refuses_before_sampling(study_root, monkeypatch, kind, field):
    if field == "bindings":
        monkeypatch.setattr(mujoco, "__version__", "changed wrapper")
    else:
        monkeypatch.setattr(mujoco, "mj_versionString", lambda: "changed runtime")
    for module, func in (
        (cpu_loop_bench, "_run"),
        (joint_map_sensitivity, "_trial"),
        (cage_pose_bench, "time_poses"),
        (cage_chunk_bench, "sample_chunks"),
    ):
        monkeypatch.setattr(module, func, lambda *_: pytest.fail("sampling began"))
    with pytest.raises(ValueError, match="engine|ADR-0005"):
        run(kind, study_root)


@pytest.mark.parametrize("kind", ["cpu", "map"])
def test_report_names_effective_inputs_and_manifest(study_root, monkeypatch, kind):
    monkeypatch.setattr(cpu_loop_bench, "_run", lambda *_: {"simulated_test_timing": True})
    result = run(kind, study_root)
    assert result["model_files_sha256sums_digest"] == file_sha256(study_root / MODEL / "SHA256SUMS")
    assert result["xml_sha256" if kind == "cpu" else "mjcf_sha256"] == file_sha256(
        study_root / MODEL / "so101.xml"
    )
    assert result["engine"]["mujoco_version"] == result["engine"]["mj_version_string"] == "3.17.0"
    config_paths = (
        (
            RIG,
            "configs/data/sidecar.yaml",
            "configs/sim/cage.yaml",
            "configs/sim/joint_mapping.yaml",
            "configs/bringup/block1.yaml",
            "configs/safety/supervisor.yaml",
            "configs/safety/limits.yaml",
            "configs/safety/liveness.yaml",
        )
        if kind == "cpu"
        else ("configs/sim/cage.yaml", RULES)
    )
    assert result["config_sha256"] == {p: file_sha256(study_root / p) for p in config_paths}
    module = cpu_loop_bench if kind == "cpu" else joint_map_sensitivity
    assert result["source_sha256"][module.__name__] == file_sha256(module.__file__)


@pytest.mark.parametrize("kind", ["cpu", "map"])
@pytest.mark.parametrize("restore", [True, False])
def test_measurement_uses_private_exact_yaml_and_refuses_persistent_source_change(
    study_root, monkeypatch, kind, restore
):
    name = RIG if kind == "cpu" else RULES
    file = study_root / name
    before = file.read_bytes()
    observed = []

    def observe(root, *_):
        file.write_bytes(before + b"\n# concurrent edit\n")
        observed.append((root / name).read_bytes())
        if restore:
            file.write_bytes(before)
        return {"eligible": False, "reason": "fixture", "acceptance": "refused"}

    monkeypatch.setattr(cpu_loop_bench, "_run", observe)
    monkeypatch.setattr(joint_map_sensitivity, "_trial", observe)
    if restore:
        report = run(kind, study_root)
        assert all(data == before for data in observed)
        assert report["config_sha256"][name] == file_sha256(file)
    else:
        with pytest.raises(ValueError, match="changed"):
            run(kind, study_root)
        assert observed and all(data == before for data in observed)
        assert not (study_root / "timing.json").exists()


@pytest.mark.parametrize("kind", ["pose", "chunk"])
def test_paired_cage_sweep_detects_a_manifest_change_during_sampling(study_root, monkeypatch, kind):
    path = study_root / MODEL / "SHA256SUMS"

    def change(*_):
        path.write_bytes(path.read_bytes() + b"\n")
        return {}

    if kind == "pose":
        monkeypatch.setattr(cage_pose_bench, "time_poses", change)
    else:
        monkeypatch.setattr(cage_chunk_bench, "sample_chunks", change)
    with pytest.raises(ValueError, match="changed"):
        run(kind, study_root)
