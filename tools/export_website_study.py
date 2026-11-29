"""Export two public synthetic replays from hash-pinned confirmation reports and child traces.

From the repository root, pass the local continuation-review directory and a fresh JSON
destination. The exhibit selects one original start per study, donor direction -1,
task +1 (follow) and each observed family. All nine family summaries retain the full
confirmation population. No input paths or source metadata are copied into the output.
"""

import argparse
import hashlib
import io
import itertools
import json
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from kedalion.sim.card_abstention import classify_card
from kedalion.stats import wilson_interval

STUDIES = {
    "A": (
        "card-abstention/confirmation",
        27884,
        "b9ec59d0c5e2e3a7ae5e974aeb07203041b1f9c31b9e79a88467072c9d6634e0",
    ),
    "B": (
        "codec-card-study/confirmation-scores",
        27924,
        "e2a4acbb56e4bf9a76ac4dd211512377ba8203fe59906d6345d8b0a373a08565",
    ),
}
HUMAN = {
    "clean": "One intact bar · follow",
    "style": "One intact restyled bar · follow",
    "swap": "Two intact bars · mirror; the request was follow",
    "blank": "Empty field",
    "scramble": "Scattered ink",
    "notch": "One bar with a one-pixel notch",
    "off_axis": "Two bars with a one-pixel offset",
    "multitone": "One bar containing a third gray level",
    "missing": "Observation absent",
}


def read_verified(path, digest):
    """Verify and return the same bytes consumed by the parser."""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"source digest mismatch: {path.name}")
    return data


def pixel_runs(image):
    if image is None:
        return None
    if image.shape != (48, 64) or image.dtype != np.uint8:
        raise ValueError("unexpected card layout")
    runs = [[int(value), sum(1 for _ in row)] for value, row in itertools.groupby(image.flat)]
    return {"width": 64, "height": 48, "runs": runs}


def choose_row(trace, start):
    rows = np.flatnonzero((trace["group"] == start) & (trace["direction"] == -1))
    if len(rows) != 1:
        raise ValueError("selected start and donor direction must identify one row")
    return int(rows[0])


def slot_rows(trace, row):
    """Both displayed studies request follow, so donor offset = receiver offset + target gap."""
    proposed, issued, executed = (
        trace[key][row] for key in ("raw_deg", "issued_deg", "executed_deg")
    )
    receiver = trace["receiver_offset_m"][row] * 1000
    gap = trace["next_error_m"][row] * 1000
    clipped = trace["clipped"][row]
    teacher = trace["target_deg"][row]
    if len(receiver) != 32:
        raise ValueError("expected 32 simulated slots")
    slots = []
    for i in range(len(receiver)):
        raw = proposed[i]
        if not (np.isfinite(raw).all() or np.isnan(raw).all()):
            raise ValueError("incomplete raw proposal")
        slots.append(
            {
                "proposed": raw.tolist() if np.isfinite(raw).all() else None,
                "issued": issued[i].tolist(),
                "executed": executed[i].tolist(),
                "clipped": clipped[i].tolist(),
                "receiver": receiver[i].tolist(),
                "donor": (gap[i] + receiver[i]).tolist(),
                "gap": gap[i].tolist(),
                "first_mae_deg": float(np.abs(issued[i] - teacher).mean()) if i == 1 else None,
            }
        )
    return slots


def held_starts(traces, groups):
    """Check movement and Cartesian displacement at every slot, for all four presentations."""
    both = np.ones(len(groups), dtype=bool)
    for trace in traces:
        if not (
            np.array_equal(trace["group"], np.repeat(groups, 2))
            and np.array_equal(trace["direction"], np.tile([-1, 1], len(groups)))
        ):
            raise ValueError("unexpected cohort join")
        stationary = (trace["executed_deg"] == 0).all(axis=(1, 2))
        stationary &= (trace["receiver_offset_m"] == 0).all(axis=(1, 2))
        both &= stationary.reshape(len(groups), 2).all(axis=1)
    return int(both.sum())


def acceptance_row(family, original, guarded, held):
    starts = len(guarded["groups"])
    any_forwarded = starts - guarded["all_declined_groups"]
    k, n = guarded["accepted_presentations"], guarded["presentations"]
    return {
        "family": family,
        "forwarded": k,
        "presentations": n,
        "starts": starts,
        "any_forwarded_starts": any_forwarded,
        "all_held_starts": held,
        "presentation_wilson95": list(wilson_interval(k, n)),
        "any_start_wilson95": list(wilson_interval(any_forwarded, starts)),
        "raw_mm": original["trajectory_mm"],
        "guarded_mm": guarded["trajectory_mm"],
        "raw_first_deg": original["first_mae_deg"],
        "guarded_first_deg": guarded["first_mae_deg"],
    }


def family_data(folder, report, cohort, start, family):
    prefix = "decoded-" if cohort == "B" else ""
    hashes = report["trace_sha256"]
    conditions = {}
    pins = {}
    with ExitStack() as stack:

        def verified_trace(policy, task):
            name = f"{prefix}{policy}-{family}-{task}.npz"
            data = read_verified(folder / "traces" / name, hashes[name])
            trace = stack.enter_context(np.load(io.BytesIO(data), allow_pickle=False))
            return trace, hashes[name]

        for policy in ("raw", "guarded"):
            trace, pins[policy] = verified_trace(policy, 1)
            row = choose_row(trace, start)
            image = trace["card"][row] if trace["present"][row] else None
            decision = classify_card(image)
            if decision != trace["decision"][row]:
                raise ValueError("recorded decision differs from observed pixels")
            pixels = pixel_runs(image)
            if policy == "raw":
                raw_pixels = pixels
            elif raw_pixels != pixels:
                raise ValueError("policies did not see the same input")
            conditions[policy] = slot_rows(trace, row)
        other_task, _ = verified_trace("guarded", -1)
        held = held_starts((trace, other_task), report["groups"])

    status = decision if decision in ("blank", "missing") else "present"
    condition = {
        "observation_state": status,
        "human_reading": HUMAN[family],
        "gate_reading": decision,
        "forwarded": decision in ("follow", "mirror"),
        "pixels": pixels,
        "source_sha256": pins,
        "policies": conditions,
    }
    cell = "decoded/" if cohort == "B" else ""
    raw = report["cells"][f"{cell}raw/{family}"]
    guarded = report["cells"][f"{cell}guarded/{family}"]
    return condition, acceptance_row(family, raw, guarded, held)


def build(archive):
    result = {"schema": 1, "cohorts": {}}
    for cohort, (subdir, start, sha) in STUDIES.items():
        folder = archive / subdir
        report = json.loads(read_verified(folder / "report.json", sha))
        if report["split"] != "confirmation" or report["groups"] != list(range(start, start + 32)):
            raise ValueError("unexpected confirmation population")
        conditions, table = {}, []
        for family in HUMAN:
            conditions[family], row = family_data(folder, report, cohort, start, family)
            table.append(row)
        result["cohorts"][cohort] = {
            "start": start,
            "source_sha256": sha,
            "conditions": conditions,
            "acceptance": table,
        }
        if cohort == "A":
            contrast = report["contrasts"]["guarded/clean minus hold/clean"]["trajectory_mm"]
            # Display benefit of forwarding in the positive direction: hold minus guarded.
            result["paired"] = {
                "values": [-d for d in contrast["per_group"]],
                "mean": -contrast["mean"],
                "interval": [-v for v in reversed(contrast["interval"])],
            }
        else:
            result["clean_costs_mm"] = {
                key: report["cells"][cell]["trajectory_mm"]
                for key, cell in (
                    ("source_guarded", "source/guarded/clean"),
                    ("decoded_raw", "decoded/raw/clean"),
                    ("decoded_guarded", "decoded/guarded/clean"),
                )
            }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = (
        json.dumps(
            build(args.archive),
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    )
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(data)
