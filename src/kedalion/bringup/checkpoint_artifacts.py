"""Inventory local ACT loader inputs as bytes. Compare two inventories without loading a policy."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import stat
import sys
from pathlib import Path

from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)
from kedalion.evidence.sidecar_bus import MOTOR_NAMES

WEIGHTS = "model.safetensors"
POLICY = "config.json"
PROCESSORS = ("policy_preprocessor.json", "policy_postprocessor.json")
FEATURES = ("action", "observation.state")
JOINTS = {f"{side}_{name}.pos" for side in ("left", "right") for name in MOTOR_NAMES}


def _identity(status):
    return status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns


def _read(path, seen, *, document=False, allow_empty=False):
    """Record the identity of the open regular file whose original bytes are digested."""
    # Nonblocking also lets a mistakenly supplied FIFO refuse without waiting for a writer.
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as handle:
        start = os.fstat(handle.fileno())
        if not stat.S_ISREG(start.st_mode) or (not allow_empty and not start.st_size):
            raise ValueError(f"{path.name}: expected a nonempty regular file")
        value = None
        if document:
            data = handle.read()
            digest = sha256_hex(data)
            value = strict_json_loads(data.decode("utf-8"))
            if not isinstance(value, dict):
                raise ValueError(f"{path.name}: expected a JSON object")
        else:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        if _identity(os.fstat(handle.fileno())) != _identity(start):
            raise ValueError(f"{path.name}: file changed while reading")
    seen[path] = _identity(start)
    return {"sha256": digest, "bytes": start.st_size}, value


def _physical(path):
    path = Path(path).absolute()
    if any(component.is_symlink() for component in (path, *path.parents)):
        raise ValueError(f"redirected source: {path.name}")
    return path


def _refs(pipeline):
    steps = pipeline.get("steps")
    if not isinstance(pipeline.get("name"), str) or not isinstance(steps, list):
        raise ValueError("invalid processor pipeline")
    refs = []
    for i, step in enumerate(steps):
        if (
            not isinstance(step, dict)
            or not isinstance(step.get("config"), dict)
            or not any(isinstance(step.get(k), str) and step[k] for k in ("class", "registry_name"))
        ):
            raise ValueError(f"invalid processor step {i}")
        if "state_file" in step:
            name = step["state_file"]
            if (
                not isinstance(name, str)
                or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.safetensors", name)
                or name == WEIGHTS
            ):
                raise ValueError(f"step {i} needs a local processor state filename")
            refs.append({"step": i, "file": name})
    return refs


def _orders(info, pin, seen):
    result = {"info_sha256": None, **dict.fromkeys(FEATURES)}
    if info is None and pin is None:
        return result
    if info is None or pin is None:
        raise ValueError("supply the dataset info and its independent SHA-256 together")
    source, meta = _read(_physical(info), seen, document=True)
    if source["sha256"] != pin or meta.get("codebase_version") != "v3.0":
        raise ValueError("dataset info digest or LeRobot v3 layout differs")
    result["info_sha256"] = pin
    features = meta.get("features")
    if not isinstance(features, dict):
        raise ValueError("dataset info needs a features object")
    for key in FEATURES:
        if key not in features:
            continue
        f = features[key]
        if not isinstance(f, dict):
            raise ValueError(f"invalid {key} feature")
        names = f.get("names")
        if names is None:
            continue
        if not (
            f.get("dtype") == "float32"
            and f.get("shape") == [len(JOINTS)]
            and isinstance(names, list)
            and len(names) == len(JOINTS)
            and all(isinstance(n, str) for n in names)
            and set(names) == JOINTS
        ):
            raise ValueError(f"{key} must name all bimanual joints in vector order")
        result[key] = names
    return result


def inventory(checkpoint, info=None, info_sha256=None, *, expected=None):
    root = _physical(checkpoint)
    if not root.is_dir():
        raise ValueError("expected local pretrained_model directory")
    seen = {}
    files = {}
    files[POLICY], config = _read(root / POLICY, seen, document=True)
    if config.get("type") != "act":
        raise ValueError("expected a full ACT checkpoint")
    files[WEIGHTS], _ = _read(root / WEIGHTS, seen)
    state_files = {}
    for processor in PROCESSORS:
        files[processor], pipeline = _read(root / processor, seen, document=True)
        state_files[processor] = _refs(pipeline)
        for ref in state_files[processor]:
            name = ref["file"]
            if name not in files:
                files[name], _ = _read(root / name, seen)
    orders = _orders(info, info_sha256, seen)
    for path, original in seen.items():
        if _identity(_physical(path).lstat()) != original:
            raise ValueError(f"{path.name} changed during inventory")
    contents = {
        "schema_id": "kedalion.act-checkpoint-inventory.v1",
        "files": files,
        "state_files": state_files,
        "feature_orders": orders,
    }
    digest = canonical_digest(contents)
    if expected is not None and expected != digest:
        raise ValueError("inventory digest differs from the supplied pin")
    return contents | {
        "inventory_sha256": digest,
        "actual_loaded_bytes": "UNVERIFIED",
        "feature_order_status": {
            k: "UNVERIFIED" if orders[k] is None else "SUPPLIED" for k in FEATURES
        },
    }


def _difference(a, b):
    if a is None or b is None:
        return "UNVERIFIED"
    return "SAME" if a == b else "DIFFERENT"


def compare(a, b):
    files_a, files_b = a["files"], b["files"]
    orders_a, orders_b = a["feature_orders"], b["feature_orders"]
    other = {WEIGHTS, POLICY, *PROCESSORS}
    return {
        "weights_bytes": _difference(files_a[WEIGHTS], files_b[WEIGHTS]),
        "policy_config_bytes": _difference(files_a[POLICY], files_b[POLICY]),
        "processor_json_bytes": {k: _difference(files_a[k], files_b[k]) for k in PROCESSORS},
        "state_files": {
            "added": sorted(files_b.keys() - files_a.keys()),
            "removed": sorted(files_a.keys() - files_b.keys()),
            "changed": sorted(
                k for k in (files_a.keys() & files_b.keys()) - other if files_a[k] != files_b[k]
            ),
        },
        "info_bytes": _difference(orders_a["info_sha256"], orders_b["info_sha256"]),
        "feature_order": {k: _difference(orders_a[k], orders_b[k]) for k in FEATURES},
        "behavior": "UNVERIFIED",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--compare", type=Path)
    for prefix in ("", "compare-"):
        parser.add_argument("--" + prefix + "dataset-info", type=Path)
        parser.add_argument("--" + prefix + "info-sha256")
        parser.add_argument(
            "--" + prefix + "expect", help="independently retained inventory digest"
        )
    args = parser.parse_args(argv)
    try:
        if args.compare is None and any(
            value is not None
            for value in (args.compare_dataset_info, args.compare_info_sha256, args.compare_expect)
        ):
            raise ValueError("comparison options need a second checkpoint")
        first = inventory(
            args.checkpoint, args.dataset_info, args.info_sha256, expected=args.expect
        )
        result = first
        if args.compare is not None:
            second = inventory(
                args.compare,
                args.compare_dataset_info,
                args.compare_info_sha256,
                expected=args.compare_expect,
            )
            result = {
                "schema_id": "kedalion.act-checkpoint-comparison.v1",
                "first": first,
                "second": second,
                "comparison": compare(first, second),
            }
    except (OSError, ValueError, RecursionError) as error:
        print(f"checkpoint inventory refused: {error}", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(canonical_json_line(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
