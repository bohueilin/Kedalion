"""Replay the same simulated starts with original cards and their actual decoded crops."""

import argparse
import io
import json
import sys
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from kedalion.bringup.training_view import _publish
from kedalion.evidence.canonical import sha256_hex
from kedalion.sim.abstention_metrics import compare_cells, summarize_cell
from kedalion.sim.abstention_rollout import abstention_rollout
from kedalion.sim.card_interventions import make_card
from kedalion.sim.model import file_sha256
from kedalion.sim.relative_motion import RelativeMotionPlant
from kedalion.sim.spatial_cue import SpatialCueFit, _histories, _patch_counts, _state_matrix

DESIGN_PIN = "13bed21574da049a915b528a15c146ba94baf3790ece204bd9a0b9da6c385fe5"
XML_PIN = "982c02c027ec0c62d3459d0a6eb00dfb7dc13a451992e72ce99addc71f209805"


class FixedPictures:
    """Evaluate the frozen model's spatial convolution once for its fixed observed cards."""

    def __init__(self, model, pictures):
        self.model = model
        self.pictures = np.stack(pictures)
        patterns, counts = _patch_counts(self.pictures, len(self.pictures))
        pooled, _ = model._pooled(patterns, counts)
        self.scale = np.einsum("nk,k->n", pooled, model.readout) + model.offset

    def predict(self, history, pictures):
        if not np.array_equal(self.pictures, pictures):
            raise ValueError("prediction input differs from the bound pictures")
        q = _histories(history)
        if len(q) != len(self.scale):
            raise ValueError("history count differs from the bound pictures")
        state = _state_matrix(q, self.model.mean, self.model.scale)
        output = np.einsum("ni,im->nm", state, self.model.state_weights) * self.scale[:, None]
        if not np.isfinite(output).all():
            raise ValueError("nonfinite spatial action prediction")
        return output


class JoinedCards:
    """Bind every declared row to a real frame ordinal or explicit observation absence."""

    def __init__(self, rows, groups, families):
        columns = ("group", "direction", "task", "family", "present", "frame_index")
        if not set((*columns, "source_gray", "decoded_gray")).issubset(rows):
            raise ValueError("incomplete paired corpus")
        keys = [rows[name] for name in columns]
        size = len(groups) * 4 * len(families)
        if any(c.shape != (size,) for c in keys):
            raise ValueError("incomplete paired corpus roster")
        if any(c.dtype.kind not in "iu" for c in (keys[0], keys[1], keys[2], keys[5])):
            raise ValueError("expected integer frame and posture references")
        if keys[3].dtype.kind != "U" or keys[4].dtype != np.bool_:
            raise ValueError("expected unicode family names and boolean presence")
        present, frame = keys[-2:]
        n = int(present.sum())
        if not np.array_equal(frame[present], np.arange(n)) or not np.all(frame[~present] == -1):
            raise ValueError("frame ordinals must cover the present pictures exactly once")
        self.pictures = {label: rows[label + "_gray"] for label in ("source", "decoded")}
        if any(a.shape != (n, 48, 64) or a.dtype != np.uint8 for a in self.pictures.values()):
            raise ValueError("expected aligned original and decoded uint8 48 by 64 crops")
        self.rows = {}
        for group, direction, task, family, exists, index in zip(*keys, strict=True):
            key = int(group), int(direction), int(task), str(family)
            if key in self.rows:
                raise ValueError("duplicate signed original start and family")
            self.rows[key] = int(index)
            if bool(exists) != (family != "missing"):
                raise ValueError("requested absence differs from the observed presence mask")
        if set(self.rows) != set(product(groups, (-1, 1), (1, -1), families)):
            raise ValueError("enrolled rows differ from the declared cohort")
        for key, index in self.rows.items():
            if index != -1 and not np.array_equal(self.pictures["source"][index], make_card(*key)):
                raise ValueError("source crop differs from its enrolled original card")

    def observations(self, which, groups, task, family):
        indices = np.array([self.rows[g, d, task, family] for g in groups for d in (-1, 1)])
        return indices, [None if i == -1 else self.pictures[which][i] for i in indices]


def _cell(plant, model, cards, groups, family, which, policy, folder, digests):
    traces = []
    for task in (1, -1):
        indices, images = cards.observations(which, groups, task, family)
        fixed = None
        if policy != "hold" and images[0] is not None:
            fixed = FixedPictures(model, images)
        tr = abstention_rollout(plant, fixed, groups, task, family, policy, images=images)
        tr["frame_index"] = indices
        file = folder / f"{which}-{policy}-{family}-{task}.npz"
        np.savez_compressed(file, **tr)
        digests[file.name] = file_sha256(file)
        traces.append(tr)
    cell = summarize_cell(*traces)
    signed = [tr["decision"] for tr in traces]
    cell["matches_requested_sign"] = int(
        (signed[0] == "follow").sum() + (signed[1] == "mirror").sum()
    )
    valid = family in ("clean", "style", "swap")
    matches = (
        int((signed[0] == "mirror").sum() + (signed[1] == "follow").sum())
        if family == "swap"
        else cell["matches_requested_sign"]
    )
    cell["matches_displayed_sign"] = matches if valid else None
    return cell


def run_video_study(*, split, design, corpus, corpus_sha256, checkpoint, xml, output):
    """Load the committed enrollment and preserve all traces from both pixel conditions."""
    if output.exists() or output.is_symlink():
        raise FileExistsError("choose a fresh output directory")
    spec_bytes = design.read_bytes()
    if sha256_hex(spec_bytes) != DESIGN_PIN:
        raise ValueError("unregistered study design")
    spec = json.loads(spec_bytes)
    if split not in spec["groups"]:
        raise ValueError("unknown study split")
    lo, hi = spec["groups"][split]
    groups = list(range(lo, hi + 1))
    families = spec["families"][split]
    corpus_bytes = corpus.read_bytes()
    if sha256_hex(corpus_bytes) != corpus_sha256:
        raise ValueError("paired corpus bytes differ from the expected digest")
    with np.load(io.BytesIO(corpus_bytes), allow_pickle=False) as raw:
        cards = JoinedCards(raw, groups, families)
    w = checkpoint.read_bytes()
    if sha256_hex(w) != spec["weights_sha256"]:
        raise ValueError("unregistered spatial checkpoint")
    with np.load(io.BytesIO(w), allow_pickle=False) as archive:
        model = SpatialCueFit(**dict(archive))
    if file_sha256(xml) != XML_PIN:
        raise ValueError("unregistered arm model")
    plant = RelativeMotionPlant.from_xml(xml)
    if file_sha256(xml) != XML_PIN:
        raise ValueError("arm model changed during loading")
    cells, contrasts, digests = {}, {}, {}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as scratch:
        staged = Path(scratch) / "study"
        traces = staged / "traces"
        traces.mkdir(parents=True)
        for family in families:
            for which, policy in (
                ("source", "raw"),
                ("source", "guarded"),
                ("source", "hold"),
                ("decoded", "raw"),
                ("decoded", "guarded"),
            ):
                name = f"{which}/{policy}/{family}"
                cells[name] = _cell(
                    plant, model, cards, groups, family, which, policy, traces, digests
                )
            for a, b in (
                ("decoded/guarded", "source/guarded"),
                ("decoded/raw", "source/raw"),
                ("decoded/guarded", "decoded/raw"),
                ("decoded/guarded", "source/hold"),
            ):
                name_a, name_b = f"{a}/{family}", f"{b}/{family}"
                contrasts[f"{name_a} minus {name_b}"] = compare_cells(cells[name_a], cells[name_b])
        report = {
            "scope": "SIMULATED_FIXED_CARD_VIDEO_TRANSFER",
            "split": split,
            "groups": groups,
            "design_sha256": DESIGN_PIN,
            "weights_sha256": spec["weights_sha256"],
            "xml_sha256": XML_PIN,
            "corpus_sha256": corpus_sha256,
            "cells": cells,
            "contrasts": contrasts,
            "trace_sha256": digests,
        }
        (staged / "report.json").write_text(
            json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n"
        )
        _publish(staged, output)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["development", "confirmation"], required=True)
    parser.add_argument("--design", type=Path, default=Path("docs/protocols/codec-card-study.json"))
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--corpus-sha256", required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument(
        "--xml", type=Path, default=Path("third_party/menagerie/robotstudio_so101/so101.xml")
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = run_video_study(**vars(args))
    except (ValueError, OSError) as err:
        print(err, file=sys.stderr)
        return 2
    print(
        f"{args.split}: {len(report['groups'])} original starts, "
        f"{len(report['trace_sha256'])} traces"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
