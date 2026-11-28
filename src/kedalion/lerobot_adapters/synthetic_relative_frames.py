"""Render virtual RGB observations for the original anchors of a synthetic vector edition."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import mujoco
import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.training_view import _path, _publish, _read
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.lerobot_adapters.synthetic_relative_dataset import PARTS, study_inputs
from kedalion.sim import marker_raster
from kedalion.sim.engine import engine_record
from kedalion.sim.model import MOTORS, bimanual_model
from kedalion.sim.virtual_stereo import VirtualCamera

VIEWS = ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def virtual_views(archive, scale):
    """Reuse the two archived world-to-camera frames at a pixel-centred integer scale."""
    wide = archive.get("camera_pairs", {}).get("wide")
    _need(
        archive.get("scope") == "SIMULATION_ONLY_PERFECT_POINT_CORRESPONDENCES"
        and isinstance(wide, list)
        and len(wide) == 2,
        "expected two archived synthetic wide views",
    )
    _need(type(scale) is int and scale >= 1, "expected a positive integer image scale")
    views = {}
    for name, c in zip(VIEWS[:2], wide, strict=True):
        size = c["size_px"]
        _need(
            len(size) == 2 and all(type(v) is int and v > 0 and v % scale == 0 for v in size),
            "archived image size is indivisible by the requested scale",
        )
        rot = np.asarray(c["world_to_camera"], float)
        center = np.asarray(c["center_m"], float)
        principal = np.asarray(c["principal_px"], float)
        focal = np.asarray(c["focal_px"], float)
        _need(
            center.shape == (3,)
            and np.isfinite(center).all()
            and principal.shape == (2,)
            and np.isfinite(principal).all()
            and focal.shape == (2,)
            and np.isfinite(focal).all()
            and (focal > 0).all()
            and rot.shape == (3, 3)
            and np.isfinite(rot).all()
            and np.allclose(rot @ rot.T, np.eye(3), rtol=0, atol=8 * np.finfo(float).eps)
            and np.linalg.det(rot) > 0,
            "invalid archived pinhole orientation or intrinsics",
        )
        views[name] = VirtualCamera(
            center,
            rot,
            tuple(v // scale for v in size),
            focal / scale,
            (principal + 0.5) / scale - 0.5,
        )
    first, second = views.values()
    _need(
        first.size == second.size and not np.array_equal(first.center, second.center),
        "identical wide centers or different raster sizes",
    )
    target = np.asarray(archive["camera_focus_m"], float)
    _need(target.shape == (3,) and np.isfinite(target).all(), "invalid camera archive focus")
    height = np.linalg.norm(first.center - target)
    views[VIEWS[2]] = VirtualCamera.look_at(
        target + [0, 0, height], target, [0, 1, 0], first.size, first.focal, first.principal
    )
    return views


def verify_model_members(xml, pins):
    folder = xml.parent
    actual = {f.relative_to(folder).as_posix(): f for f in folder.rglob("*") if f.is_file()}
    _need(set(actual) == set(pins) and xml.name in pins, "model member inventory differs")
    for name, path in actual.items():
        _need(sha256_hex(_read(path)) == pins[name], f"model member differs: {name}")


def source_keys(partitions, selected, arrays, ticks):
    keys = []
    for part in PARTS:
        ids = selected[part]
        rec = partitions[part]
        episodes = rec["episodes"]
        _need(
            len(episodes) == len(ids) and rec["frames"] == len(ids) * (ticks - 1),
            "invalid edition lineage count",
        )
        for i, (ep, row) in enumerate(zip(ids, episodes, strict=True)):
            group, direction = int(arrays["group"][ep]), int(arrays["direction"][ep])
            expected = {
                "native_episode": i,
                "source_episode": ep,
                "group": group,
                "direction": direction,
                "source_endpoint_frame": ticks - 1,
                "native_global_from": i * (ticks - 1),
                "native_global_to": (i + 1) * (ticks - 1),
            }
            _need(
                all(type(row.get(k)) is int and row[k] == v for k, v in expected.items()),
                "native vector episode lineage disagrees with original source",
            )
            keys.extend((part, i, ep, t, group, direction) for t in range(ticks - 1))
    return keys


def rasterize(stage, model, keys, arrays, views, palette, radius):
    """Use model-double observations at the frame's original time, before its action."""
    data = mujoco.MjData(model)
    joints = [model.joint(side + "_" + m) for side in ("left", "right") for m in MOTORS]
    addresses = [int(joint.qposadr[0]) for joint in joints]
    mid = np.array([np.mean(joint.range) for joint in joints]).reshape(2, 6)
    choice = tuple(views.values())
    width, height = choice[0].size
    rgb = np.lib.format.open_memmap(
        stage / "rgb.npy",
        mode="w+",
        dtype=np.uint8,
        shape=(len(keys), len(choice), height, width, 3),
    )
    with (stage / "frames.jsonl").open("xb") as rows:
        for idx, (part, native, ep, tick, group, direction) in enumerate(keys):
            q = mid.copy()
            q[:, :3] = arrays["paired"][ep, tick, :6].reshape(2, 3)
            data.qpos[addresses] = q.ravel()
            mujoco.mj_forward(model, data)
            left, right = (data.site(s + "_gripperframe").xpos.copy() for s in ("left", "right"))
            if tick == 0:
                left0, right0 = left, right
            # Match the source generator's expression and evaluation order at its pinned engine.
            error = (left - left0) - (right - right0)
            _need(
                np.array_equal(error, arrays["current_error_m"][ep, tick]),
                f"source site displacement differs at original episode {ep} frame {tick}",
            )
            spheres = [(left, radius, palette["donor"]), (right, radius, palette["receiver"])]
            digests = {}
            for j, (name, cam) in enumerate(views.items()):
                image = marker_raster.render_cpu(model, data, cam, spheres, palette["background"])
                rgb[idx, j] = image
                digests[name] = sha256_hex(image.tobytes())
            rows.write(
                canonical_json_line(
                    {
                        "raster_index": idx,
                        "partition": part,
                        "native_episode": native,
                        "source_episode": ep,
                        "source_frame": tick,
                        "group": group,
                        "direction": direction,
                        "qpos_model_rad": q.ravel().tolist(),
                        "gripperframes_m": [left.tolist(), right.tolist()],
                        "rgb_sha256": digests,
                    }
                )
            )
    rgb.flush()
    del rgb


def render_edition(
    design,
    design_sha256,
    vector_plan,
    source_dir,
    protocol,
    model_xml,
    edition_receipt,
    cameras,
    marker_design,
    out,
):
    spec = _document(design, design_sha256)
    _need(
        spec.get("schema_id") == "kedalion.synthetic-relative-raster-plan.v1"
        and spec.get("scope") == "SIMULATION_ONLY"
        and spec.get("virtual_names") == list(VIEWS),
        "wrong raster study or named virtual views",
    )
    renderer_pin = sha256_hex(_read(Path(marker_raster.__file__)))
    _need(renderer_pin == spec["renderer_sha256"], "pinned CPU renderer differs")
    out = _path(out)
    if out.exists():
        raise FileExistsError(out)
    _need(
        out.parent.is_dir()
        and all(not out.is_relative_to(_path(folder)) for folder in (source_dir, model_xml.parent)),
        "choose a fresh output outside source and model directories",
    )
    p, source, arrays, _, selected = study_inputs(
        vector_plan, spec["vector_plan_sha256"], source_dir, protocol, model_xml
    )
    edition = _document(edition_receipt, spec["edition_sha256"])
    _need(
        edition.get("schema_id") == "kedalion.synthetic-relative-dataset.v1"
        and edition.get("scope") == spec["scope"]
        and edition["plan_sha256"] == spec["vector_plan_sha256"]
        and all(
            edition.get(k) == p[k]
            for k in (
                "source_npz_sha256",
                "source_receipt_sha256",
                "protocol_sha256",
                "model_xml_sha256",
                "session_id",
            )
        ),
        "pinned vector edition source differs",
    )
    verify_model_members(model_xml, source["model_files"])
    archive = _document(cameras, spec["camera_archive_sha256"])
    marker = _document(marker_design, spec["marker_design_sha256"])
    _need(
        marker.get("scope") == "SIMULATION_ONLY_SYNTHETIC_MARKER_RASTERS_CPU"
        and archive["xml_sha256"] == marker["model"]["xml_sha256"] == p["model_xml_sha256"],
        "camera, marker and source model differ",
    )
    views = virtual_views(archive, spec["integer_downscale"])
    model = bimanual_model(
        model_xml, marker["model"]["base_offset_m"], marker["model"]["right_yaw_rad"]
    )
    engine = engine_record()
    _need(
        engine["mujoco_version"] == source["mujoco_version"],
        "render engine differs from generating model",
    )
    keys = source_keys(edition["partitions"], selected, arrays, source["ticks_per_episode"])
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        stage = Path(work) / "raster"
        stage.mkdir()
        rasterize(stage, model, keys, arrays, views, marker["palette"], marker["marker_radius_m"])
        report = {
            "schema_id": "kedalion.synthetic-relative-rasters.v1",
            "scope": spec["scope"],
            "design_sha256": design_sha256,
            "vector_edition_sha256": spec["edition_sha256"],
            "source_npz_sha256": p["source_npz_sha256"],
            "model_xml_sha256": p["model_xml_sha256"],
            "camera_archive_sha256": spec["camera_archive_sha256"],
            "marker_design_sha256": spec["marker_design_sha256"],
            "renderer_sha256": renderer_pin,
            "engine": engine,
            "source_anchors": len(keys),
            "image_count": len(keys) * len(views),
            "view_order": list(views),
            "views": {
                name: {
                    "center_m": v.center.tolist(),
                    "world_to_camera": v.world_to_camera.tolist(),
                    "size_px": list(v.size),
                    "focal_px": v.focal.tolist(),
                    "principal_px": v.principal.tolist(),
                }
                for name, v in views.items()
            },
            "files": {
                name: sha256_hex(_read(stage / name)) for name in ("frames.jsonl", "rgb.npy")
            },
        }
        (stage / "raster.json").write_bytes(canonical_json_line(report))
        _publish(stage, out)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "design",
        "vector-plan",
        "source-dir",
        "protocol",
        "model-xml",
        "edition-receipt",
        "cameras",
        "marker-design",
        "out",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--design-sha256", required=True)
    try:
        result = render_edition(**vars(parser.parse_args(argv)))
        print(
            f"{result['image_count']} RGB observations from "
            f"{result['source_anchors']} generated anchors"
        )
        return 0
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"synthetic raster refused: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
