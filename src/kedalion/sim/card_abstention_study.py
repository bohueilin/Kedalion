"""Run the registered simulated card-abstention study into a new local directory."""

import argparse
import io
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from kedalion.bringup.training_view import _publish
from kedalion.evidence.canonical import sha256_hex
from kedalion.sim.abstention_metrics import compare_cells, summarize_cell
from kedalion.sim.abstention_rollout import abstention_rollout
from kedalion.sim.model import file_sha256
from kedalion.sim.relative_motion import RelativeMotionPlant
from kedalion.sim.spatial_cue import SpatialCueFit

DESIGN_PIN = "043e263cf0306cb226730f7d13295dc28cc157e3e4e6091eb6d8695ca574d1f4"
XML_PIN = "982c02c027ec0c62d3459d0a6eb00dfb7dc13a451992e72ce99addc71f209805"


def run_study(*, split, checkpoint, output, design, xml):
    """Run every registered sign, family and control on the same enrolled start groups."""
    if output.exists() or output.is_symlink():
        raise FileExistsError("choose a fresh study output directory")
    registered = design.read_bytes()
    if sha256_hex(registered) != DESIGN_PIN:
        raise ValueError("unregistered card-abstention design")
    spec = json.loads(registered)
    if split not in spec["groups"]:
        raise ValueError("unknown study split")
    weights = checkpoint.read_bytes()
    if sha256_hex(weights) != spec["weights_sha256"]:
        raise ValueError("unregistered spatial checkpoint")
    if file_sha256(xml) != XML_PIN:
        raise ValueError("unregistered arm model")
    with np.load(io.BytesIO(weights), allow_pickle=False) as arrays:
        model = SpatialCueFit(**dict(arrays))
    plant = RelativeMotionPlant.from_xml(xml)
    if file_sha256(xml) != XML_PIN:
        raise ValueError("arm model changed during loading")
    first, last = spec["groups"][split]
    groups = list(range(first, last + 1))
    cells, contrasts, digests = {}, {}, {}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as scratch:
        stage = Path(scratch) / "study"
        traces = stage / "traces"
        traces.mkdir(parents=True)
        for family in spec["families"][split]:
            for policy in spec["policies"]:
                signed = []
                for task in (1, -1):
                    trace = abstention_rollout(plant, model, groups, task, family, policy)
                    archive = traces / f"{policy}-{family}-{task}.npz"
                    np.savez_compressed(archive, **trace)
                    digests[archive.name] = file_sha256(archive)
                    signed.append(trace)
                cells[f"{policy}/{family}"] = summarize_cell(*signed)
            for reference in ("raw", "hold"):
                tag = f"guarded/{family} minus {reference}/{family}"
                contrasts[tag] = compare_cells(
                    cells[f"guarded/{family}"], cells[f"{reference}/{family}"]
                )
        report = {
            "scope": spec["scope"],
            "groups": groups,
            "split": split,
            "design_sha256": DESIGN_PIN,
            "weights_sha256": spec["weights_sha256"],
            "xml_sha256": XML_PIN,
            "cells": cells,
            "contrasts": contrasts,
            "trace_sha256": digests,
        }
        (stage / "report.json").write_text(
            json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )
        _publish(stage, output)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("development", "confirmation"), required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument(
        "--design", type=Path, default=Path("docs/protocols/card-abstention-study.json")
    )
    parser.add_argument(
        "--xml", type=Path, default=Path("third_party/menagerie/robotstudio_so101/so101.xml")
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = run_study(**vars(args))
    except (ValueError, OSError) as err:
        print(err, file=sys.stderr)
        return 2
    print(
        f"{args.split}: {len(report['groups'])} original starts, "
        f"{len(report['trace_sha256'])} trace archives"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
