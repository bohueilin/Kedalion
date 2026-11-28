"""Export generated relative-motion transitions into two local vector-only LeRobot datasets."""

from __future__ import annotations

import argparse
import io
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.training_view import _path, _publish, _read
from kedalion.evidence.canonical import canonical_json_bytes, canonical_json_line, sha256_hex
from kedalion.evidence.sidecar_bus import MOTOR_NAMES

NAMES = [f"{arm}_{motor}.pos" for arm in ("left", "right") for motor in MOTOR_NAMES]
VECTORS = ("observation.state", "action", "simulation.proposed_action")
IDS = ("source_episode", "source_frame", "group", "direction")
PARTS = ("train", "held_out")
SCHEMA = "kedalion.synthetic-relative-export.v1"


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _features():
    return {k: {"dtype": "float32", "shape": (12,), "names": list(NAMES)} for k in VECTORS} | {
        "simulation." + k: {"dtype": "int64", "shape": (1,), "names": [k]} for k in IDS
    }


def _new_dataset(root, repo_id, fps, features):
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    return LeRobotDataset.create(
        repo_id,
        fps,
        features,
        root=root,
        robot_type="synthetic_so101_relative_model",
        use_videos=False,
        video_backend="pyav",
        image_writer_processes=0,
        image_writer_threads=0,
    )


def _limits(xml, pin):
    blob = _read(xml)
    _need(sha256_hex(blob) == pin, "model XML differs from source model pin")
    try:
        model = ET.fromstring(blob)
    except ET.ParseError as error:
        raise ValueError("invalid model XML") from error
    compiler = model.find("compiler")
    _need(
        compiler is not None and compiler.get("angle") == "radian",
        "expected model hinge ranges in radians",
    )
    limits = []
    for name in MOTOR_NAMES:
        rows = model.findall(f".//worldbody//joint[@name='{name}']")
        _need(
            len(rows) == 1 and rows[0].get("type") == "hinge", f"missing named model hinge {name}"
        )
        ends = [float(n) for n in rows[0].get("range", "").split()]
        _need(
            len(ends) == 2 and np.isfinite(ends).all() and ends[0] < ends[1],
            f"invalid {name} range",
        )
        limits.append(ends)
    return np.asarray(limits, dtype=np.float64)


def _arrays(source_dir, receipt):
    raw = _read(source_dir / "generated.npz")
    _need(sha256_hex(raw) == receipt["archive_sha256"], "source archive differs from its pin")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        refs = receipt.get("fields")
        _need(
            isinstance(refs, dict) and set(archive.files) == refs.keys(),
            "source field inventory differs",
        )
        result = {}
        for key, ref in refs.items():
            a = archive[key]
            _need(
                isinstance(ref, dict)
                and str(a.dtype) == ref.get("dtype")
                and list(a.shape) == ref.get("shape")
                and sha256_hex(a.tobytes(order="C")) == ref.get("bytes_sha256"),
                f"source array changed: {key}",
            )
            result[key] = a
    return result


def _splits(plan, arrays, receipt):
    groups, dirs, train = arrays["group"], arrays["direction"], arrays["train_mask"]
    _need(
        groups.ndim == 1
        and groups.dtype.kind in "iu"
        and dirs.shape == train.shape == groups.shape
        and dirs.dtype.kind == "i"
        and np.isin(dirs, [-1, 1]).all()
        and train.dtype == bool,
        "invalid original group, direction or partition arrays",
    )
    _need(
        len(groups) == receipt.get("episodes") and len(np.unique(groups)) == receipt.get("groups"),
        "source population disagrees",
    )
    parts = plan.get("groups")
    _need(
        isinstance(parts, dict) and set(parts) == set(PARTS),
        "expected original train and held_out group lists",
    )
    chosen = {}
    seen = set()
    for part in PARTS:
        ids = parts[part]
        _need(
            isinstance(ids, list)
            and ids
            and all(type(g) is int and g >= 0 for g in ids)
            and len(set(ids)) == len(ids)
            and not set(ids) & seen,
            "expected nonoverlapping whole-group IDs",
        )
        seen.update(ids)
        for group in ids:
            rows = np.flatnonzero(groups == group)
            _need(
                len(rows) == 2
                and set(dirs[rows]) == {-1, 1}
                and (train[rows] == (part == "train")).all(),
                "each selected group needs both original twins in the declared partition",
            )
        chosen[part] = np.flatnonzero(np.isin(groups, ids)).tolist()
    return chosen


def _validate_motion(arrays, receipt, limits, selected):
    ticks = receipt.get("ticks_per_episode")
    _need(
        type(ticks) is int and ticks >= 2, "requires adjacent source frames with a final endpoint"
    )
    count = len(arrays["group"])
    for key in ("paired", "proposed", "applied", "right_after", "labels", "clipped"):
        a = arrays.get(key)
        width = 12 if key == "paired" else 3
        dtype = bool if key == "clipped" else np.float64
        _need(
            isinstance(a, np.ndarray)
            and a.shape == (count, ticks, width)
            and a.dtype == dtype
            and np.isfinite(a[selected]).all(),
            f"invalid original {key} shape, dtype or values",
        )
    packed = arrays["paired"][selected]
    current = packed[:, :, :6]
    bounds = np.tile(limits[:3], (2, 1))
    _need(
        ((current >= bounds[:, 0]) & (current <= bounds[:, 1])).all(),
        "original model angle outside joint range",
    )
    _need(
        (packed[:, :, 6:] == current[:, :1, :]).all(), "paired original start coordinates disagree"
    )
    q = current[:, :, 3:]
    target = q + arrays["proposed"][selected]
    bounded = np.clip(target, limits[:3, 0], limits[:3, 1])
    applied = arrays["applied"][selected]
    after = arrays["right_after"][selected]
    _need(
        np.array_equal(bounded - q, applied)
        and np.array_equal(target != bounded, arrays["clipped"][selected])
        and np.array_equal(arrays["labels"][selected], applied),
        "teacher proposal, joint range projection and applied increment disagree",
    )
    _need(
        np.array_equal(q + applied, after) and np.array_equal(after[:, :-1, :], q[:, 1:, :]),
        "full-response receiving state disagrees at the next recorded anchor",
    )


def study_inputs(plan, plan_sha256, source_dir, protocol, model_xml):
    p = _document(plan, plan_sha256)
    _need(
        p.get("schema_id") == SCHEMA and p.get("scope") == "SIMULATION_ONLY",
        "invalid generated export plan",
    )
    _need(
        isinstance(p.get("session_id"), str)
        and re.fullmatch("[a-z0-9][a-z0-9-]*", p["session_id"])
        and type(p.get("export_fps")) is int
        and p["export_fps"] > 0
        and isinstance(p.get("domain"), str)
        and p["domain"].strip(),
        "invalid generated session, clock or domain",
    )
    receipt = _document(source_dir / "source.json", p.get("source_receipt_sha256"))
    proto = _document(protocol, p.get("protocol_sha256"))
    _need(
        p["scope"] == receipt.get("scope") == proto.get("scope")
        and receipt.get("protocol_sha256") == p["protocol_sha256"]
        and receipt.get("archive_sha256") == p.get("source_npz_sha256")
        and isinstance(receipt.get("model_files"), dict)
        and receipt["model_files"].get("so101.xml") == p.get("model_xml_sha256"),
        "source/protocol/model pins disagree",
    )
    seed = p.get("seed_base")
    _need(
        type(seed) is int
        and seed >= 0
        and isinstance(proto.get("population"), str)
        and f"PCG64({seed}+g)" in proto["population"],
        "declared seed differs from generating protocol",
    )
    limits = _limits(model_xml, p["model_xml_sha256"])
    arrays = _arrays(source_dir, receipt)
    _need({"group", "direction", "train_mask"}.issubset(arrays), "missing source group mapping")
    chosen = _splits(p, arrays, receipt)
    _validate_motion(arrays, receipt, limits, [i for part in PARTS for i in chosen[part]])
    return p, receipt, arrays, limits, chosen


def _coordinates(donor, receiver, limits):
    # Distal joints were held at the MJCF range midpoint by RelativeMotionPlant.
    q = np.tile(limits.mean(axis=1), (2, 1))
    q[0, :3], q[1, :3] = donor, receiver
    q[:, :5] = np.rad2deg(q[:, :5])
    q[:, 5] = 100 * (q[:, 5] - limits[5, 0]) / (limits[5, 1] - limits[5, 0])
    value = q.astype(np.float32).reshape(12)
    _need(np.isfinite(value).all(), "model vector exceeds native float32")
    return value


def _write_partition(folder, part, ids, p, arrays, limits):
    repo_id = f"local-fixture/{p['session_id']}-{part.replace('_', '-')}"
    dataset = _new_dataset(folder, repo_id, p["export_fps"], _features())
    ticks = arrays["paired"].shape[1]
    total = 0
    episodes = []
    for native, ep in enumerate(ids):
        group = int(arrays["group"][ep])
        direction = int(arrays["direction"][ep])
        for tick in range(ticks - 1):
            now = arrays["paired"][ep, tick, :6]
            donor = arrays["paired"][ep, tick + 1, :3]
            right = now[3:]
            vectors = {
                "observation.state": _coordinates(now[:3], right, limits),
                "action": _coordinates(donor, right + arrays["applied"][ep, tick], limits),
                "simulation.proposed_action": _coordinates(
                    donor, right + arrays["proposed"][ep, tick], limits
                ),
            }
            lineage = {
                "source_episode": ep,
                "source_frame": tick,
                "group": group,
                "direction": direction,
            }
            frame = vectors | {
                "simulation." + k: np.array([v], np.int64) for k, v in lineage.items()
            }
            frame["task"] = (
                "Maintain the initial relative gripperframe displacement in the generated model."
            )
            dataset.add_frame(frame)
        dataset.save_episode()
        episodes.append(
            {
                "native_episode": native,
                "source_episode": ep,
                "group": group,
                "direction": direction,
                "group_seed": p["seed_base"] + group,
                "source_endpoint_frame": ticks - 1,
                "native_global_from": total,
                "native_global_to": total + ticks - 1,
            }
        )
        total += ticks - 1
    dataset.finalize()
    return {
        "repo_id": repo_id,
        "frames": total,
        "episodes": episodes,
        "files": {
            f.relative_to(folder).as_posix(): sha256_hex(_read(f))
            for f in sorted(folder.rglob("*"))
            if f.is_file()
        },
    }


def export_dataset(plan, plan_sha256, source_dir, protocol, model_xml, out):
    out = _path(out)
    _need(
        not out.is_relative_to(_path(source_dir)) and out.parent.is_dir(),
        "choose a fresh export outside the source",
    )
    if out.exists():
        raise FileExistsError(out)
    p, receipt, arrays, limits, selected = study_inputs(
        plan, plan_sha256, source_dir, protocol, model_xml
    )
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        stage = Path(work) / "study"
        stage.mkdir()
        partitions = {
            part: _write_partition(stage / part, part, selected[part], p, arrays, limits)
            for part in PARTS
        }
        report = {
            "schema_id": "kedalion.synthetic-relative-dataset.v1",
            "scope": p["scope"],
            "session_id": p["session_id"],
            "source_npz_sha256": p["source_npz_sha256"],
            "source_receipt_sha256": p["source_receipt_sha256"],
            "protocol_sha256": p["protocol_sha256"],
            "model_xml_sha256": p["model_xml_sha256"],
            "plan_sha256": plan_sha256,
            "export_fps": p["export_fps"],
            "domain": p["domain"],
            "source_mujoco_version": receipt["mujoco_version"],
            "source_numpy_version": receipt["numpy_version"],
            "motor_order": NAMES,
            "model_hinge_ranges_rad": dict(zip(MOTOR_NAMES, limits.tolist(), strict=True)),
            "source_ticks_per_episode": receipt["ticks_per_episode"],
            "partitions": partitions,
        }
        (stage / "export.json").write_bytes(canonical_json_line(report))
        _publish(stage, out)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("plan", "source-dir", "protocol", "model-xml", "out"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    try:
        # Native code writes only to the explicitly supplied local root.
        os.environ["HF_HUB_OFFLINE"] = "1"
        report = export_dataset(**vars(parser.parse_args(argv)))
        print(canonical_json_bytes(report).decode())
        return 0
    except (ValueError, OSError) as exc:
        print(f"generated dataset export refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
