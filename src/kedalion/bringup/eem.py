"""Table 10b EEM payload acceptance from the two held captures."""

import math

FOLLOWERS = {"follower_left", "follower_right"}
LOAD_UNITS_PER_PERCENT = 10  # Table 2 addr 60 Present_Load is in 0.1 % duty units


def payload_report(captures, rules, loop_hz):
    if set(captures) != FOLLOWERS:
        raise ValueError("payload acceptance needs both followers")
    failures = []
    peaks = {}
    for arm, capture in captures.items():
        elapsed = capture["hold_elapsed_s"]
        loads = [abs(float(s["shoulder_lift"])) / LOAD_UNITS_PER_PERCENT for s in capture["load"]]
        if not math.isfinite(elapsed) or not loads or any(not math.isfinite(v) for v in loads):
            raise ValueError("payload capture needs finite elapsed time and shoulder samples")
        if elapsed < rules["payload_hold_s"]:
            failures.append(f"{arm}: held interval too short")
        if len(loads) < math.ceil(rules["payload_hold_s"] * loop_hz):
            failures.append(f"{arm}: too few held samples")
        peaks[arm] = max(loads)
        if peaks[arm] > rules["payload_shoulder_load_percent"]:
            failures.append(f"{arm}: shoulder load above Table 10b bound")
    return {
        "failed_checks": len(failures),
        "failures": failures,
        "peak_shoulder_load_percent": max(peaks.values()),
        "per_arm_peak_percent": peaks,
        "hold_elapsed_s": {arm: c["hold_elapsed_s"] for arm, c in captures.items()},
    }
