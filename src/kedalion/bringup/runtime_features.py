"""Report observed ACT feature wiring against separately pinned LeRobot v3 training metadata."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from kedalion.bringup.checkpoint_artifacts import JOINTS, _physical, _read
from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_line,
    sha256_hex,
)

KEY = "runtime_feature_receipt"
SCHEMA = "kedalion.runtime-feature-layout.v1"
CHECKS = ("action", "observation.state", "payload_cameras", "policy_cameras", "policy_state_shape")


def _features(payload, info):
    return {"policy": info["runtime_features"], "payload": payload.first_frame}


def attach_shadow(record, payload, info):
    """Embed the policy mapper, the payload's first real sample, and the original trace digest."""
    if not isinstance(info.get("runtime_features"), dict):
        return
    record[KEY] = {
        "schema": SCHEMA,
        "mode": "SHADOW",
        "session_id": record["execution"]["session_id"],
        "checkpoint_sha256": info["checkpoint_sha256"],
        "features": _features(payload, info),
        "trace_sha256": canonical_digest(record),
    }


def _worker_path(sidecar):
    return sidecar.parent.parent / "runtime-features" / (sidecar.stem + ".json")


def persist_rollout(session, index, session_id, payload, info):
    sidecar = session / "sidecar" / f"rollout_{index:06d}.jsonl"
    source, _ = _read(_physical(sidecar), {}, allow_empty=True)
    digest = source["sha256"]
    result = {
        "schema": SCHEMA,
        "mode": "ROLLOUT",
        "session_id": session_id,
        "checkpoint_sha256": info["checkpoint_sha256"],
        "features": _features(payload, info),
        "sidecar": sidecar.name,
        "trace_sha256": digest,
    }
    path = _worker_path(sidecar)
    path.parent.mkdir(exist_ok=True)
    with path.open("xb") as f:
        f.write(canonical_json_line(result))


def read_worker_features(sidecar):
    """Keep the original worker-file digest. Archival issues remain diagnostic only."""
    path = _worker_path(Path(sidecar))
    try:
        source, obj = _read(_physical(path), {}, document=True)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        return {KEY: {"error": "UNREADABLE"}}
    digest = source["sha256"]
    if sha256_hex(canonical_json_line(obj)) != digest:
        return {KEY: {"error": "INVALID", "worker_sha256": digest}}
    return {KEY: obj, "runtime_feature_worker_sha256": digest}


def _document(path, pin):
    source, obj = _read(_physical(path), {}, document=True)
    if source["sha256"] != pin:
        raise ValueError(f"{Path(path).name} digest mismatch")
    return obj


def _names(value, *, training=False):
    if value is None:
        return None
    if (
        not isinstance(value, list)
        or not all(isinstance(k, str) for k in value)
        or len(value) != len(set(value))
        or (training and set(value) != JOINTS)
    ):
        raise ValueError("invalid bimanual feature names")
    return value


def _dims(value, n):
    return (
        isinstance(value, list) and len(value) == n and all(type(d) is int and d > 0 for d in value)
    )


def _training(info):
    if info.get("codebase_version") != "v3.0" or not isinstance(info.get("features"), dict):
        raise ValueError("expected v3 training features")
    fs = info["features"]
    expected = {}
    for k in ("action", "observation.state"):
        ft = fs.get(k, {})
        if ft and (ft.get("dtype") != "float32" or ft.get("shape") != [len(JOINTS)]):
            raise ValueError(f"invalid training {k}")
        expected[k] = _names(ft.get("names"), training=True)
    expected["policy_state_shape"] = fs.get("observation.state", {}).get("shape")
    cameras = []
    for k, ft in fs.items():
        if ft.get("dtype") in ("image", "video"):
            if not (k.startswith("observation.images.") and _dims(ft.get("shape"), 3)):
                raise ValueError("invalid training camera")
            # LeRobot v3 image/video dimensions are HWC when named accordingly. Without
            # the axis convention a shape comparison to an actual CHW policy is ambiguous.
            if ft.get("names") not in (
                ["height", "width", "channels"],
                ["height", "width", "channel"],
            ):
                return expected | {"payload_cameras": None, "policy_cameras": None}
            cameras.append({"key": k, "shape": ft["shape"]})
    expected["payload_cameras"] = cameras
    expected["policy_cameras"] = [
        {"key": c["key"], "shape": [c["shape"][2], *c["shape"][:2]]} for c in cameras
    ]
    return expected


def _binding(record, receipt, sidecar):
    if receipt.get("schema") != SCHEMA:
        raise ValueError("invalid runtime feature receipt schema")
    digest = receipt.get("checkpoint_sha256")
    if (
        not isinstance(digest, str)
        or not re.fullmatch("[0-9a-f]{64}", digest)
        or record.get("checkpoint_sha256") != digest
    ):
        raise ValueError("runtime feature checkpoint differs from trace")
    mode = receipt.get("mode")
    if mode == "SHADOW":
        sid = record.get("execution", {}).get("session_id")
        if canonical_digest({k: v for k, v in record.items() if k != KEY}) != receipt.get(
            "trace_sha256"
        ):
            raise ValueError("SHADOW trace differs from feature binding")
        binding = "SHADOW_RECORD"
    elif mode == "ROLLOUT":
        sid = record.get("session_id")
        if sha256_hex(canonical_json_line(receipt)) != record.get("runtime_feature_worker_sha256"):
            raise ValueError("worker receipt digest differs from launcher")
        name = record.get("sidecar")
        if (
            not isinstance(name, str)
            or not re.fullmatch(r"rollout_[0-9]{6,}\.jsonl", name)
            or receipt.get("sidecar") != name
            or record.get("sidecar_sha256") != receipt.get("trace_sha256")
        ):
            raise ValueError("rollout sidecar differs from launcher binding")
        if sidecar is None:
            raise ValueError("supply the original rollout sidecar to verify this receipt")
        source, _ = _read(_physical(sidecar), {}, allow_empty=True)
        if Path(sidecar).name != name or source["sha256"] != receipt["trace_sha256"]:
            raise ValueError("rollout sidecar bytes differ from launcher")
        binding = "ROLLOUT_SIDECAR"
    else:
        raise ValueError("unknown runtime feature mode")
    if not isinstance(sid, str) or not sid or sid != receipt.get("session_id"):
        raise ValueError("session differs from runtime feature receipt")
    return binding


def _compare(k, expected, observed):
    if observed is None or expected is None:
        return "UNVERIFIED"
    if k in ("payload_cameras", "policy_cameras"):
        if not isinstance(observed, list):
            raise ValueError("invalid observed camera list")
        known = {}
        for cam in observed:
            name = cam["key"]
            if not isinstance(name, str) or name in known:
                raise ValueError("ambiguous camera key")
            known[name] = cam["shape"]
            if cam["shape"] is None:
                return "UNVERIFIED"
            if not _dims(cam["shape"], 3):
                raise ValueError("invalid observed camera dimensions")
        # The payload is a name-keyed dictionary. ACT consumes cameras in policy config order.
        if k == "payload_cameras":
            return "SAME" if known == {c["key"]: c["shape"] for c in expected} else "DIFFERENT"
    return "SAME" if observed == expected else "DIFFERENT"


def analyze(record_path, record_pin, training_info, info_pin, *, sidecar=None):
    record = _document(record_path, record_pin)
    expected = _training(_document(training_info, info_pin))
    result = {
        "schema": "kedalion.runtime-feature-comparison.v1",
        "binding": "UNVERIFIED",
        "record_sha256": record_pin,
        "training_info_sha256": info_pin,
        "comparison": dict.fromkeys(CHECKS, "UNVERIFIED"),
    }
    if KEY not in record:
        return result
    receipt = record[KEY]
    binding = _binding(record, receipt, sidecar)
    features = receipt["features"]
    p = features["policy"]
    f = features["payload"] or {}
    obs = {
        "action": _names(p["action_names"]),
        "observation.state": _names(f.get("state_names")),
        "payload_cameras": f.get("cameras_hwc"),
        "policy_cameras": p["cameras_chw"],
        "policy_state_shape": p["state_shape"],
    }
    checks = {k: _compare(k, expected[k], obs[k]) for k in CHECKS}
    if f and f.get("state_shape") is None:
        checks["observation.state"] = "UNVERIFIED"
    elif f and f["state_shape"] != [len(JOINTS)]:
        checks["observation.state"] = "DIFFERENT"
    return result | {
        "binding": binding,
        "session_id": receipt["session_id"],
        "weights_source": "ACT_READY_MODEL_SAFETENSORS_FILE",
        "weights_sha256": receipt["checkpoint_sha256"],
        "features": features,
        "comparison": checks,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("record", "training-info", "sidecar"):
        p.add_argument("--" + k, type=Path, required=k != "sidecar")
    for k in ("record-sha256", "info-sha256"):
        p.add_argument("--" + k, required=True)
    a = p.parse_args(argv)
    try:
        report = analyze(
            a.record, a.record_sha256, a.training_info, a.info_sha256, sidecar=a.sidecar
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
        print(f"Feature report unavailable: {exc}", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(canonical_json_line(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
