import pytest

from kedalion.lerobot_adapters.native_load_deadlines import measurement_summary, schedule_ns


def trace(recording=True):
    origin = 10**9
    ticks = []
    writes = []
    for i in range(25):
        due = schedule_ns(origin, i + 1)
        ticks.append(
            dict(
                tick=i,
                scheduled_ns=schedule_ns(origin, i),
                deadline_ns=due,
                start_ns=schedule_ns(origin, i),
                read_ns=due - 2,
                done_ns=due + (i == 1),
                request_ns=due - 1 if i % 12 == 0 else None,
                submitted=i != 12 if i % 12 == 0 else None,
            )
        )
        if recording:
            for cam in ("wrist_left", "wrist_right", "overhead"):
                writes.append(
                    dict(
                        tick=i,
                        camera=cam,
                        start_ns=due - 1,
                        end_ns=due + (i == 2 and cam == "overhead"),
                    )
                )
    src = ticks[0]["request_ns"]
    return (
        ticks,
        writes,
        [
            dict(
                source=0,
                start_ns=src + 1,
                end_ns=src + 2,
                received_ns=src + 416666667,
                drained=False,
                count=25,
            )
        ],
    )


def test_denominators_and_absolute_deadlines():
    ticks, writes, deliveries = trace()
    report = measurement_summary(ticks, writes, deliveries, recording=True)
    assert report["tick_misses"] == report["three_png_misses"] == 1
    assert report["png_misses"] == 1
    assert report["expected_requests"] == 3
    assert report["refused"] == report["unanswered"] == 1
    assert report["turnaround_misses_observed"] == 1
    assert report["first_child_ms"] == 0.000001
    assert report["subsequent_child_ms"] is None


def test_missing_camera_cannot_be_counted_as_timely():
    ticks, writes, deliveries = trace()
    with pytest.raises(ValueError):
        measurement_summary(ticks, writes[:-1], deliveries, recording=True)


def test_receipt_must_match_an_accepted_request():
    ticks, writes, deliveries = trace(False)
    deliveries[0]["source"] = 12
    with pytest.raises(ValueError):
        measurement_summary(ticks, writes, deliveries, recording=False)
