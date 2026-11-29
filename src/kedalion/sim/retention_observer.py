"""Blind readout of anonymous time, angle, axial input, vertical ruler and generic reaction."""

import argparse
import json
import math
from hashlib import sha256
from pathlib import Path

import numpy as np

SENSORS = {"time_ticks", "angle_rad", "load", "ruler_px", "reaction"}
CONTROL = ("complete", "unknown_time", "missing_ruler", "missing_reaction")


WITHHELD = {
    "complete": None,
    "unknown_time": "time_ticks",
    "missing_ruler": "ruler_px",
    "missing_reaction": "reaction",
}


def readout(signals, control):
    if control not in WITHHELD:
        raise ValueError("unknown observation control")
    withheld = WITHHELD[control]
    signals = {k: v for k, v in signals.items() if k != withheld}
    if set(signals) != SENSORS - {withheld}:
        raise ValueError("unexpected observation channel or control")
    if any(a.shape != (800,) or not np.isfinite(a).all() for a in signals.values()):
        raise ValueError("incomplete observation channel")
    clock = "time_ticks" in signals and np.array_equal(signals["time_ticks"], np.arange(1, 801))
    z = signals.get("ruler_px")
    load = signals["load"]
    ang = np.unwrap(signals["angle_rad"])
    if (
        (z is not None and not np.issubdtype(z.dtype, np.integer))
        or np.any(load[:400] != 0)
        or not np.all(load[400:] == load[-1])
    ):
        raise ValueError("invalid ruler or variable axial program")
    measured = float(np.degrees(ang[399] - ang[199]))
    g = {
        "clock_present": bool(clock),
        "start_deg": float(np.degrees(ang[199])),
        "turn_deg": measured,
        "load": float(load[-1]),
        "sample_ticks": 1 if clock else None,
        "signed_reaction_impulse": None,
        "peak_abs_reaction": None,
        "excursion_px_interval": None,
    }
    if not clock:
        return g | {"motion": "TIMING_UNAVAILABLE"}
    if control != "missing_reaction":
        f = signals["reaction"][400:]
        g["signed_reaction_impulse"] = float(np.sum(f) / 200)
        g["peak_abs_reaction"] = float(np.max(abs(f)))
    if control == "missing_ruler":
        return g | {"motion": "RULER_UNAVAILABLE"}
    d = int(z[-1]) - int(z[399])
    lo, hi = d - 1, d + 1
    g["excursion_px_interval"] = [lo, hi]
    return g | {"motion": "UP" if lo > 0 else "DOWN" if hi < 0 else "OVERLAPS_ZERO"}


def contrast(baseline, other, axis):
    ba, a = baseline
    bb, b = other
    if ba != bb:
        raise ValueError("contrast crosses initial subject block")
    if not math.isclose(a["start_deg"], b["start_deg"], rel_tol=0, abs_tol=1e-12):
        raise ValueError("contrast changes initial index")
    if a["sample_ticks"] != b["sample_ticks"]:
        raise ValueError("mismatched sampling clock")
    if axis == "index":
        if a["load"] != b["load"]:
            raise ValueError("index contrast changes axial load")
        if not math.isclose(a["turn_deg"], 0.0, abs_tol=1e-12) or not math.isclose(
            abs(b["turn_deg"]), 90.0, abs_tol=1e-12
        ):
            raise ValueError("index contrast requires observed hold and signed quarter turn")
    elif axis == "load":
        if not math.isclose(a["turn_deg"], b["turn_deg"], abs_tol=1e-12):
            raise ValueError("load contrast changes relative index")
        if not (0 < a["load"] < b["load"]):
            raise ValueError("load contrast requires increasing positive applied force")
    else:
        raise ValueError("unknown response contrast")
    x, y = a["excursion_px_interval"], b["excursion_px_interval"]
    if x is None or y is None:
        return {"status": "UNAVAILABLE", "delta_px_interval": None}
    lo, hi = y[0] - x[1], y[1] - x[0]
    return {
        "status": "GREATER" if lo > 0 else "LESS" if hi < 0 else "OVERLAP",
        "delta_px_interval": [lo, hi],
    }


def blind_read(source):
    root = Path(source)
    result = {}
    for p in sorted(root.glob("*.npz")):
        if sha256(p.read_bytes()).hexdigest() != p.stem:
            raise ValueError("anonymous sensor identity differs")
        with np.load(p, allow_pickle=False) as archive:
            if len(archive.files) != len(set(archive.files)):
                raise ValueError("duplicate anonymous sensor channel")
            signals = {k: archive[k] for k in archive.files}
        result[p.stem] = {c: readout(signals, c) for c in CONTROL}
    if not result:
        raise ValueError("no anonymous observations")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(blind_read(args.source), sort_keys=True, separators=(",", ":"), allow_nan=False)
    )
