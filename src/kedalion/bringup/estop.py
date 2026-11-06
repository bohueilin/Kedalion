"""Analysis of an e-stop test trace (appendix Table 8a S1/S2, Table 8e row 1).

Trace events (JSON objects, perf_counter_ns clock):
  {"src": "monitor", "t": ns, "closed": bool}            monitoring contact (USB MCU)
  {"src": "bus", "bus": name, "t0": ns, "t1": ns, "ok": bool | None}  one bus observation
  {"src": "operator", "t": ns, "event": "released"}      mushroom released, ARM not pressed
  {"src": "relay", "t": ns, "state": s, "reason": s, "request": s | None}   D-08 relay (R line)

A bus observation is True only when every configured motor responds, False only when no
motor responds, and None for a partial or inconclusive read.

Table 8a S1: the D-08 relay sits in series in the self-holding relay's coil circuit and the
press latches it open, so the capture sends ARM after the release: relay_rearmed_after_release
needs the reply R,ARMED,ARM,ARM between the press and the release mark, and dark_after_release
then shows that the self-holding relay alone keeps the servo power off (S2).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from kedalion.stats import percentile_nearest_rank

CHECKS = (
    "monitor_closed_before_press",
    "monitor_opened",
    "buses_live_before_press",
    "buses_dark_within_limit",
    "no_revival",
    "dark_after_release",
    "relay_rearmed_after_release",
)


@dataclass(frozen=True)
class EstopResult:
    checks: dict[str, bool]
    latency_ms: float | None
    per_bus_latency_ms: dict[str, float]
    detection_completion_ms: dict[str, float]
    allowance_ms: dict[str, float]
    healthy_read_p999_ms: dict[str, float]

    @property
    def failed(self) -> list[str]:
        return [name for name in CHECKS if not self.checks[name]]


def analyze_estop_trace(events: Sequence[dict], buses: Sequence[str], max_ms: float) -> EstopResult:
    monitor = sorted((e for e in events if e["src"] == "monitor"), key=lambda e: e["t"])
    reads = {
        b: sorted((e for e in events if e["src"] == "bus" and e["bus"] == b), key=lambda e: e["t0"])
        for b in buses
    }
    first_closed = next((e["t"] for e in monitor if e["closed"]), None)
    press = next(
        (
            e["t"]
            for e in monitor
            if not e["closed"] and first_closed is not None and e["t"] > first_closed
        ),
        None,
    )
    release = next(
        (
            e["t"]
            for e in events
            if e["src"] == "operator"
            and e.get("event") == "released"
            and press is not None
            and e["t"] > press
        ),
        None,
    )
    checks = dict.fromkeys(CHECKS, False)
    checks["monitor_closed_before_press"] = first_closed is not None
    checks["monitor_opened"] = press is not None
    per_bus: dict[str, float] = {}
    completion: dict[str, float] = {}
    healthy = {b: [(r["t1"] - r["t0"]) / 1e6 for r in reads[b] if r["ok"] is True] for b in buses}
    allowances = {b: max(values) for b, values in healthy.items() if values}
    p999 = {b: percentile_nearest_rank(values, 0.999) for b, values in healthy.items() if values}
    if press is not None:
        checks["buses_live_before_press"] = all(
            any(r["ok"] is True and r["t1"] <= press for r in reads[b]) for b in buses
        )
        revived = False
        for b in buses:
            first_fail = next((r for r in reads[b] if r["ok"] is False and r["t0"] >= press), None)
            if first_fail is None:
                per_bus[b] = float("inf")
                continue
            revived |= any(r["ok"] is not False and r["t0"] > first_fail["t0"] for r in reads[b])
            # S2 bounds the silent request plus the longest observed healthy reply;
            # packet-timeout completion is informational, not a power-loss latency.
            allowance = allowances.get(b, float("inf"))
            per_bus[b] = (first_fail["t0"] - press) / 1e6 + allowance
            completion[b] = (first_fail["t1"] - press) / 1e6
        checks["no_revival"] = not revived and all(v != float("inf") for v in per_bus.values())
        checks["buses_dark_within_limit"] = all(v <= max_ms for v in per_bus.values())
        checks["dark_after_release"] = release is not None and all(
            any(r["t0"] > release for r in reads[b])
            and not any(r["ok"] is not False and r["t0"] > release for r in reads[b])
            for b in buses
        )
        checks["relay_rearmed_after_release"] = release is not None and any(
            e["src"] == "relay"
            and press < e["t"] < release
            and (e["state"], e.get("request")) == ("ARMED", "ARM")
            for e in events
        )
    defined = checks["buses_live_before_press"] and checks["no_revival"]
    latency = max(per_bus.values()) if defined and per_bus else None
    finite = {b: v for b, v in per_bus.items() if v != float("inf")}
    return EstopResult(
        checks=checks,
        latency_ms=latency,
        per_bus_latency_ms=finite,
        detection_completion_ms=completion,
        allowance_ms=allowances,
        healthy_read_p999_ms=p999,
    )
