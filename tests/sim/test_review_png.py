"""Future plan §2.3 synthetic evidence and Mac offscreen rendering."""

import base64
import shutil
import struct
import subprocess
import sys
from xml.etree import ElementTree as ET

import pytest

from kedalion.bringup.evidence import seal_measurement


def joint_report():
    poses = []
    for name, shift, held in [("reach", 0, False), ("wrist <90> & far", 0.13, True)]:
        pred = [0.04 + shift, -0.01 + shift, 0.08 + shift]
        row = {
            "name": name,
            "validation": held,
            "predicted_gripper_position_m": pred,
            "measured_gripper_position_m": [pred[0] + 0.003, pred[1] + 0.004, pred[2]],
            "residual_mm": 5.0,
        }
        if held:
            tips = {
                f"{jaw}_jaw_sph_tip{k}": [pred[0] + k / 90, pred[1] + d, pred[2] + k / 300]
                for jaw, d in [("fixed", 0.01), ("moving", -0.01)]
                for k in range(1, 4)
            }
            corners = {
                f"camera_box{box}_corner{k}": [
                    pred[0] + 0.04 + (k % 2) / 100,
                    pred[1] + ((k // 2) % 2) / 100,
                    pred[2] + box / 100 + (k // 4) / 100,
                ]
                for box in (1, 2)
                for k in range(8)
            }
            row.update(
                cage_keypoints_m={"gripperframe": pred, **tips, **corners},
                cage_keypoints_report_only=True,
            )
        poses.append(row)
    return {"binding": {"arm_id": "fixture-left"}, "pose_reports": poses}


def replay_report():
    frames = {"cage": 2, "contact": 2, "model_range": 1}
    return {
        "scope": "SIMULATION_ONLY",
        "summary": {
            "n_episodes": 1,
            "k_episodes_violating": 1,
            "n_frames": 4,
            "m_frames_violating": 2,
            "k_episodes_contact_or_range": 1,
            "frames_below_cage_threshold": 2,
            "frames_over_gravity_torque": 0,
        },
        "episodes": [
            {
                "episode": "../../absent/external-source.jsonl",
                "report": {
                    "scope": "SIMULATION_ONLY",
                    "n_frames": 4,
                    "k_violating": 2,
                    "frames_by_family": frames,
                    "by_reason": {"cage:TABLE": 2, "contact:self": 2, "model_range:joint": 1},
                },
            }
        ],
    }


def inputs(tmp_path, kind, report=None):
    bundle = tmp_path / "sealed"
    filename, default = {
        "joint-map": ("joint_map.json", joint_report),
        "cage-replay": ("cage_replay.json", replay_report),
    }[kind]
    sha = seal_measurement(
        bundle, {filename: default() if report is None else report, "another.json": {"x": 1}}
    )
    return bundle, sha


def test_joint_review_locations_roles_and_escape(tmp_path):
    from kedalion.sim.review_png import review_svg

    bundle, sha = inputs(tmp_path, "joint-map")
    svg = review_svg("joint-map", bundle, sha, pose="wrist <90> & far")
    dom = ET.fromstring(svg)
    text = " ".join(dom.itertext())
    assert "NOT EVIDENCE" in text and sha in text and "wrist <90> & far" in text
    assert "held-out" in text and "5.0 mm" in text and "predicted only" in text
    assert {e.get("data-role") for e in dom.iter()} >= {
        "measured",
        "predicted",
        "fixed jaw",
        "moving jaw",
        "camera mount",
    }
    assert sum(e.get("data-role") == "camera mount" for e in dom.iter()) == 16 * 3
    assert sum(e.get("data-role") == "fixed jaw" for e in dom.iter()) == 3 * 3
    with pytest.raises(ValueError, match="pose"):
        review_svg("joint-map", bundle, sha, pose="absent")


def test_replay_uses_unique_frame_family_counts_and_no_episode_path(tmp_path):
    from kedalion.sim.review_png import review_svg

    bundle, sha = inputs(tmp_path, "cage-replay")
    svg = review_svg("cage-replay", bundle, sha)
    text = " ".join(ET.fromstring(svg).itertext())
    assert "NOT EVIDENCE" in text and "SIMULATION ONLY" in text and sha in text
    assert "2 / 4 frames" in text and "1 / 1 episodes" in text and "overlap" in text
    counts = {
        node.get("data-family"): node.get("data-frames")
        for node in ET.fromstring(svg).iter()
        if node.get("data-family")
    }
    assert counts == {
        "cage": "2",
        "contact": "2",
        "model_range": "1",
        "gravity_torque": "0",
        "calib_range": "0",
    }
    assert "external-source" not in text


@pytest.mark.parametrize(
    "case", ["unsealed", "wrong-pin", "tamper-other", "tamper-json", "inconsistent-counts", "scope"]
)
def test_refuses_bad_source_without_rendering(tmp_path, case):
    from kedalion.sim.review_png import review_svg

    report = replay_report()
    if case == "scope":
        report["scope"] = "HW_LAB_SUPERVISED"
    if case == "inconsistent-counts":
        report["summary"]["m_frames_violating"] = 3
    bundle, sha = inputs(tmp_path, "cage-replay", report)
    if case == "unsealed":
        bundle = bundle / "cage_replay.json"
    if case == "wrong-pin":
        sha = "a" * 64
    if case.startswith("tamper-"):
        (bundle / ("another.json" if case == "tamper-other" else "cage_replay.json")).write_text(
            "{}"
        )
    with pytest.raises((ValueError, OSError)):
        review_svg("cage-replay", bundle, sha)


def test_refuses_output_outside_sandbox_or_in_evidence_and_existing_files(tmp_path):
    from kedalion.sim.review_png import write_review

    bundle, sha = inputs(tmp_path, "cage-replay")
    repo = tmp_path / "repo"
    repo.mkdir()
    sandbox = repo / "sandbox"
    sandbox.mkdir()
    for name in ("../oops.png", str(tmp_path / "out.png"), "nested/out.png", "picture.svg"):
        with pytest.raises(ValueError):
            write_review("cage-replay", bundle, sha, repo, name)
    existing = sandbox / "view.png"
    existing.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        write_review("cage-replay", bundle, sha, repo, "view.png")
    assert existing.read_bytes() == b"keep"
    with pytest.raises(ValueError):
        write_review("cage-replay", bundle, sha, bundle, "view.png")
    existing.unlink()
    sandbox.rmdir()
    sandbox.symlink_to(bundle, target_is_directory=True)
    with pytest.raises(ValueError):
        write_review("cage-replay", bundle, sha, repo, "view.png")
    assert not (bundle / "view.png").exists()


@pytest.mark.skipif(
    sys.platform != "darwin" or not shutil.which("sips"), reason="macOS image backend"
)
@pytest.mark.parametrize("kind", ["joint-map", "cage-replay"])
def test_mac_outputs_png_without_changing_archive(tmp_path, kind):
    from kedalion.sim.review_png import write_review

    probe = tmp_path / "probe.svg"
    probe.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8">'
        '<rect width="8" height="8"/></svg>'
    )
    capability = subprocess.run(
        ["/usr/bin/sips", "-s", "format", "png", str(probe), "--out", str(tmp_path / "probe.png")],
        capture_output=True,
    )
    if capability.returncode:
        pytest.skip(
            f"Apple SVG rasterization unavailable in this runtime: sips {capability.returncode}"
        )
    bundle, sha = inputs(tmp_path, kind)
    before = {p.name: p.read_bytes() for p in bundle.iterdir()}
    repo = tmp_path / "repo"
    repo.mkdir()
    path = write_review(kind, bundle, sha, repo, "view.png")
    data = path.read_bytes()
    assert path == repo / "sandbox/view.png"
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR"
    width, height = struct.unpack(">II", data[16:24])
    assert width >= 900 and height >= 450
    assert {p.name: p.read_bytes() for p in bundle.iterdir()} == before
    assert list(path.parent.iterdir()) == [path]


def test_publication_injected_backend_bound_to_fixed_args(tmp_path, monkeypatch):
    from kedalion.sim import review_png

    # Valid 1x1 transparent PNG. The independent on-host test also checks native canvas dimensions.
    encoded = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAA"
        "C0lEQVR42mP8/x8AAusB9Y9Zl1sAAAAASUVORK5CYII="
    )
    png = base64.b64decode(encoded)
    bundle, sha = inputs(tmp_path, "joint-map")
    repo = tmp_path / "repo"
    repo.mkdir()

    def raster(source, target):
        assert source.parent == target.parent and source.parent.parent == repo / "sandbox"
        assert "NOT EVIDENCE" in " ".join(ET.parse(source).getroot().itertext())
        target.write_bytes(png)

    monkeypatch.setattr(review_png, "_rasterize", raster)
    output = review_png.write_review("joint-map", bundle, sha, repo, "test.png")
    assert output.read_bytes() == png and list(output.parent.iterdir()) == [output]
