import pytest

from kedalion.bringup.estop import analyze_estop_trace

MS = 1_000_000
BUSES = ["follower_left", "follower_right"]


def relay(t_ms, state="ARMED", reason="ARM", request="ARM"):
    return {"src": "relay", "t": t_ms * MS, "state": state, "reason": reason, "request": request}


def trace(dark_after_ms=(40, 60), revive=False, release=True, rearm=True):
    events = [{"src": "monitor", "t": 0, "closed": True}]
    for bus, dark in zip(BUSES, dark_after_ms, strict=True):
        t = 0
        while t < 2000 * MS:
            ok = t < 1000 * MS + dark * MS
            if revive and bus == "follower_right" and t > 1500 * MS:
                ok = True
            events.append({"src": "bus", "bus": bus, "t0": t, "t1": t + 1 * MS, "ok": ok})
            t += 2 * MS if ok else 50 * MS
    events.append({"src": "monitor", "t": 1000 * MS, "closed": False})
    events.append(relay(1000, "LATCHED", "CONTACT", None))  # the press latches the D-08 relay
    if rearm:  # the capture's ARM after the operator released the mushroom
        events.append(relay(1100))
    if release:
        events.append({"src": "operator", "t": 1200 * MS, "event": "released"})
    return events


def test_clean_press_passes_every_check():
    result = analyze_estop_trace(trace(), BUSES, 100.0)
    assert result.failed == []
    assert result.latency_ms == 61.0  # request start plus the longest healthy reply
    assert result.per_bus_latency_ms == {"follower_left": 41.0, "follower_right": 61.0}


def test_slow_bus_fails_the_limit():
    result = analyze_estop_trace(trace(dark_after_ms=(40, 180)), BUSES, 100.0)
    assert result.failed == ["buses_dark_within_limit"]
    assert result.latency_ms == 181.0


def test_revival_after_release_is_caught():
    result = analyze_estop_trace(trace(revive=True), BUSES, 100.0)
    assert result.failed == ["no_revival", "dark_after_release"]
    assert result.latency_ms is None


def test_missing_press_and_release():
    no_press = [e for e in trace() if not (e["src"] == "monitor" and not e["closed"])]
    assert analyze_estop_trace(no_press, BUSES, 100.0).failed[0] == "monitor_opened"
    assert analyze_estop_trace(trace(release=False), BUSES, 100.0).failed == [
        "dark_after_release",
        "relay_rearmed_after_release",
    ]


def test_dark_after_release_counts_only_with_the_d08_relay_closed_again():
    # Without the re-close the latched D-08 relay alone could keep the power off (Table 8a S1)
    assert analyze_estop_trace(trace(rearm=False), BUSES, 100.0).failed == [
        "relay_rearmed_after_release"
    ]
    refused = trace(rearm=False) + [relay(1100, "LATCHED", "CONTACT")]  # mushroom still down
    assert analyze_estop_trace(refused, BUSES, 100.0).failed == ["relay_rearmed_after_release"]


@pytest.mark.parametrize(
    "read_start_ms,read_end_ms,latency,failed",
    [(1500, 1501, 501.0, ["buses_dark_within_limit"]), (1040, 1500, 41.0, [])],
)
def test_latency_bounds_request_plus_reply_not_timeout(read_start_ms, read_end_ms, latency, failed):
    events = [e for e in trace() if e["src"] != "bus"]
    for bus in BUSES:
        events.extend(
            [
                {"src": "bus", "bus": bus, "t0": 998 * MS, "t1": 999 * MS, "ok": True},
                {
                    "src": "bus",
                    "bus": bus,
                    "t0": read_start_ms * MS,
                    "t1": read_end_ms * MS,
                    "ok": False,
                },
                {"src": "bus", "bus": bus, "t0": 1600 * MS, "t1": 1601 * MS, "ok": False},
            ]
        )
    result = analyze_estop_trace(events, BUSES, 100.0)
    assert result.failed == failed
    assert result.latency_ms == latency
    assert result.detection_completion_ms == dict.fromkeys(BUSES, read_end_ms - 1000)


@pytest.mark.parametrize("partial_after_ms", [1060, 1500])
def test_partial_bus_response_cannot_establish_all_servos_unreadable(partial_after_ms):
    events = trace()
    for event in events:
        if (
            event["src"] == "bus"
            and event["bus"] == "follower_right"
            and event["t0"] >= partial_after_ms * MS
        ):
            event["ok"] = None  # partial or inconclusive response, never proven all absent
    result = analyze_estop_trace(events, BUSES, 100.0)
    assert not result.checks["no_revival"]
    assert not result.checks["dark_after_release"]
    assert result.latency_ms is None
    if partial_after_ms == 1060:
        assert not result.checks["buses_dark_within_limit"]


def test_parallel_dark_at_15ms_with_packet_timeouts_uses_longest_healthy_reply():
    events = [e for e in trace() if e["src"] != "bus"]
    for bus in BUSES:
        events.extend(
            [
                {"src": "bus", "bus": bus, "t0": 990 * MS, "t1": 994 * MS, "ok": True},
                {"src": "bus", "bus": bus, "t0": 1000 * MS, "t1": 1001 * MS, "ok": True},
                {"src": "bus", "bus": bus, "t0": 1015 * MS, "t1": 1065.5 * MS, "ok": False},
                {"src": "bus", "bus": bus, "t0": 1250 * MS, "t1": 1300.5 * MS, "ok": False},
            ]
        )
    result = analyze_estop_trace(events, BUSES, 100.0)
    assert result.failed == []
    assert result.latency_ms == 19.0
    assert result.per_bus_latency_ms == dict.fromkeys(BUSES, 19.0)
    assert result.detection_completion_ms == dict.fromkeys(BUSES, 65.5)


def test_reply_allowance_is_maximum_while_p999_is_reported_separately():
    events = trace()
    for bus in BUSES:
        # One long successful read among >1000: the maximum, not p99.9, bounds replies.
        events.extend(
            {"src": "bus", "bus": bus, "t0": 0, "t1": MS, "ok": True} for _ in range(1000)
        )
        events.append({"src": "bus", "bus": bus, "t0": 0, "t1": 5 * MS, "ok": True})
    result = analyze_estop_trace(events, BUSES, 100)
    assert result.allowance_ms == dict.fromkeys(BUSES, 5.0)
    assert result.healthy_read_p999_ms == dict.fromkeys(BUSES, 1.0)
    assert result.per_bus_latency_ms == {"follower_left": 45.0, "follower_right": 65.0}
