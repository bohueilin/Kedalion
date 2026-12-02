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


@pytest.mark.parametrize("mutation", ["wrong_device", "invalid_phase", "changed_weights"])
def test_rehashed_wrong_cell_evidence_is_rejected(tmp_path, monkeypatch, mutation):
    import hashlib
    import json

    from kedalion.lerobot_adapters import native_load_deadlines as bench

    def save(path, obj):
        path.write_text(json.dumps(obj))

    def seal():
        files = {
            p.relative_to(tmp_path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in tmp_path.rglob("*")
            if p.is_file() and p.name != "manifest.json"
        }
        save(tmp_path / "manifest.json", files)

    def digest(content):
        return hashlib.sha256(content).hexdigest()

    pins = {"model.safetensors": digest(b"fixture")}
    monkeypatch.setattr(bench, "CHECKPOINT_PINS", pins)
    checkpoint = tmp_path / "checkpoint"
    checkpoint.mkdir()
    model = checkpoint / "model.safetensors"
    model.write_bytes(b"fixture")
    plan = [("cpu", False), ("cpu", True), ("mps", True), ("mps", False)]
    plan += plan[::-1]
    env = dict(
        plan=plan,
        device_available={"cpu": True, "mps": True},
        checkpoint_sha256=pins,
        mps_fallback="0",
    )
    save(tmp_path / "environment.json", env)
    results = []
    for i, (device, recording) in enumerate(plan):
        name = f"{i:02d}-{device}-{'record' if recording else 'idle'}"
        row = dict(
            cell=name, device=device, recording=recording, status="failed", traceback="fixture"
        )
        if i == 0:
            folder = tmp_path / name
            folder.mkdir()
            ticks, _, deliveries = trace(False)
            monkeypatch.setattr(bench, "TICKS", len(ticks))
            ready = {
                "parameter_devices": ["cpu"],
                "n_action_steps": 25,
                "checkpoint_sha256": pins["model.safetensors"],
                "runtime_features": {
                    "action_names": list(bench.KEYS),
                    "state_shape": [12],
                    "cameras_chw": [
                        {"key": "observation.images." + c, "shape": [3, 480, 640]}
                        for c in bench.CAMERAS
                    ],
                },
            }
            last = ticks[-1]["done_ns"]
            phases = dict(
                spawn_start_ns=1,
                ready_ns=2,
                last_tick_return_ns=last,
                policy_drain_end_ns=last + 1,
                writer_drain_end_ns=last + 2,
            )
            s = measurement_summary(ticks, [], deliveries, recording=False)
            for artifact, payload in (
                ("ticks", ticks),
                ("writes", []),
                ("deliveries", deliveries),
                ("ready", ready),
                ("phases", phases),
                ("summary", s),
            ):
                save(folder / (artifact + ".json"), payload)
            row = dict(cell=name, device=device, recording=recording, status="observed", summary=s)
        save(tmp_path / (name + ".json"), row)
        results.append(row)
    save(tmp_path / "results.json", results)
    seal()
    assert bench.verify(tmp_path)["observed"] == 1

    if mutation == "wrong_device":
        ready["parameter_devices"] = ["mps:0"]
        save(folder / "ready.json", ready)
    elif mutation == "invalid_phase":
        phases["policy_drain_end_ns"] = last - 1
        save(folder / "phases.json", phases)
    else:
        model.write_bytes(b"substituted")
        env["checkpoint_sha256"] = {"model.safetensors": digest(b"substituted")}
        save(tmp_path / "environment.json", env)
    seal()
    with pytest.raises(ValueError):
        bench.verify(tmp_path)
