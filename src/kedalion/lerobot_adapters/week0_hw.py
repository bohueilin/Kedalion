"""Week-0 hardware captures: e-stop trace, firmware census, bus benchmark, 10-minute soak and
the velocity-unit check.

Run as `uv run python -m kedalion.lerobot_adapters.week0_hw <command> ...` from Terminal.app.
None of these commands enables servo torque: buses are opened with open_feetech_bus (handshake
only) and read Present_Position, Present_Velocity or EPROM registers; robot.connect() is never
called. `estop` produces the e-stop evidence; `firmware`, `bench`, `soak` and `velocity` refuse
to apply servo power until both Week-0 e-stop rows pass and a supervising human is named (plan
rule 4). `bench` also keeps each follower bus's healthy p99.9 as a record that the Block-1
drivers turn into the Table 5 serial timeout with G5's configs/safety/liveness.yaml.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from serial import Serial
from serial.tools import list_ports

from kedalion.bringup.checks import (
    bus_bench_report,
    firmware_census,
    p999_criterion,
    serial_timeouts_s,
    soak_checks,
    velocity_unit_report,
)
from kedalion.bringup.config import Week0Config
from kedalion.bringup.estop import analyze_estop_trace
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.gate import require_energize
from kedalion.bringup.rig import RigConfig, bind_ports, load_port_identities
from kedalion.bringup.timing import loop_report
from kedalion.exit_criteria import exit_record_path
from kedalion.lerobot_adapters.feetech_bus import (
    SO101_MOTORS,
    apply_serial_timeout,
    open_feetech_bus,
)
from kedalion.safety.liveness import LivenessConfig

FOLLOWERS = ("follower_left", "follower_right")
ALL_BUSES = ("follower_left", "follower_right", "leader_left", "leader_right")


def _confirm(prompt: str) -> None:
    if input(f"{prompt} [type yes] ").strip() != "yes":
        sys.exit("aborted by operator")


def _ports(root: Path, names) -> dict[str, str]:
    ids = load_port_identities(root / "configs/robots/ports.yaml")
    return bind_ports({n: ids[n] for n in names}, list_ports.comports())


def _record(root, evidence, write_to=None, **fields) -> str:
    record, path = record_measurement(root, evidence, write_to=write_to, **fields)
    print(f"{record.outcome} {path.as_posix()}")
    return record.outcome


def _estop_bus_read(bus) -> dict:
    """S2: distinguish a silent group timeout from partial or inconclusive responses.

    In lerobot 0.6.1 / feetech-servo-sdk 1.0.0, GroupSyncRead stops at the first
    missing ID and readRx discards replies for other IDs. Count all received bytes
    around one non-retried group read; its zero placeholder values prove nothing.
    Only a receive timeout with no bytes establishes that every requested ID was
    unreadable. Serial exceptions abort the capture without producing evidence.
    """
    from scservo_sdk import COMM_RX_TIMEOUT, COMM_SUCCESS

    ids = [motor.id for motor in bus.motors.values()]
    addr, length = bus.model_ctrl_table["sts3215"]["Present_Position"]
    original_read = bus.port_handler.readPort
    received_bytes = 0

    def read_port(size):
        nonlocal received_bytes
        data = original_read(size)
        received_bytes += len(data)
        return data

    bus.port_handler.readPort = read_port
    try:
        _, comm = bus._sync_read(addr, length, ids, num_retry=0, raise_on_error=False)
    finally:
        bus.port_handler.readPort = original_read
    ok = None
    if comm == COMM_SUCCESS:
        ok = True
    elif comm == COMM_RX_TIMEOUT and received_bytes == 0:
        ok = False
    return {"ok": ok, "requested_ids": ids, "comm": comm, "received_bytes": received_bytes}


def _capture_estop_buses(
    buses: dict,
    events: list[dict],
    released: threading.Event,
    release_time: Callable[[], int | None],
) -> None:
    """Poll independently; a timeout on one follower never delays the other's request."""
    stop = threading.Event()
    errors: list[Exception] = []

    def poll(name, bus):
        after_release = 0
        try:
            while after_release < 2 and not stop.is_set():
                t0 = time.perf_counter_ns()
                observation = _estop_bus_read(bus)
                events.append(
                    {
                        "src": "bus",
                        "bus": name,
                        "t0": t0,
                        "t1": time.perf_counter_ns(),
                        **observation,
                    }
                )
                if released.is_set() and t0 > release_time():
                    after_release += 1
        except Exception as exc:
            errors.append(exc)
            stop.set()

    threads = [threading.Thread(target=poll, args=(name, bus)) for name, bus in buses.items()]
    for thread in threads:
        thread.start()
    try:
        for thread in threads:
            thread.join()
    finally:
        stop.set()
        for thread in threads:
            thread.join()
    if errors:
        raise errors[0]


def estop(args) -> int:
    """S2: bound each silent request start plus its longest healthy reply against 100 ms.

    Independent follower polls retain packet-timeout completion separately as
    detection_completion_ms. Partial responses never establish an unreadable bus.
    Table 5's 10 ms floor applies before row 15; its per-bus derived timeout applies
    afterward. Partial replies consume that timeout before the next silent request.
    """
    root, cfg = (
        Path(args.root),
        Week0Config.from_yaml(Path(args.root) / "configs/bringup/week0.yaml"),
    )
    if not args.supervising_human.strip():  # S11, also for the first power-up of Week 0
        sys.exit("no supervising human named (S11)")
    if args.session_dir:  # a session test comes after the Week-0 e-stop rows (plan rule 4)
        require_energize(root, args.supervising_human)
    _confirm(
        f"Supervising human {args.supervising_human!r} holds the e-stop; both arms rest on "
        "the pad; nobody inside 0.55 m of either base (S4, S11); ARM pressed"
    )
    ports = _ports(root, FOLLOWERS)
    mcu_id = load_port_identities(root / "configs/robots/ports.yaml", section="monitor")
    mcu_port = bind_ports(mcu_id, list_ports.comports())["estop_mcu"]
    liveness = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
    timeouts = {}
    for name in ports:
        if exit_record_path(root, p999_criterion(name)).exists():
            # An invalid existing record refuses; only an absent pre-row-15 record
            # uses the Week-0 floor (D-J, appendix Table 5).
            timeouts[name] = serial_timeouts_s(root, liveness, [name])[name]
        else:
            timeouts[name] = liveness.serial_timeout_floor_s
    buses = {name: open_feetech_bus(port) for name, port in ports.items()}
    for name, bus in buses.items():
        apply_serial_timeout(bus, timeouts[name])
    mcu = Serial(mcu_port)  # monitor() reads it; operator() writes the D-08 re-ARM to it
    events: list[dict] = []
    released = threading.Event()
    released_at: int | None = None

    def monitor() -> None:  # MCU lines M,<m>,EN,<e> and R,... (docs/protocols/week0-gate.md)
        while True:  # blocking reads; the daemon thread ends with the process
            fields = mcu.readline().decode("ascii", "replace").strip().split(",")
            t = time.perf_counter_ns()
            if fields[0] == "M" and len(fields) == 4:
                events.append({"src": "monitor", "t": t, "closed": fields[1] == "1"})
            elif fields[0] == "R" and len(fields) in (3, 4):
                state, reason, request = fields[1], fields[2], (fields[3:] or [None])[0]
                events.append(
                    {"src": "relay", "t": t, "state": state, "reason": reason, "request": request}
                )

    def operator() -> None:
        nonlocal released_at
        input(
            "Press the e-stop now. After pressing, RELEASE the mushroom WITHOUT pressing ARM, "
            "then press Enter here: "
        )
        # Table 8a S1: the MCU latched the D-08 relay open when the contact opened. Re-close it, so
        # that only the self-holding relay keeps the servo power off; only the ARM button restarts.
        mcu.write(b"ARM\n")
        input("D-08 relay closed again; the servo power must stay off. Press Enter: ")
        released_at = time.perf_counter_ns()
        events.append({"src": "operator", "t": released_at, "event": "released"})
        released.set()

    threading.Thread(target=monitor, daemon=True).start()
    threading.Thread(target=operator, daemon=True).start()
    _capture_estop_buses(buses, events, released, lambda: released_at)
    result = analyze_estop_trace(events, list(buses), cfg.estop.max_unreadable_ms)
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "trace.json": {"events": events},
            "estop_result.json": {
                "checks": result.checks,
                "latency_ms": result.latency_ms,
                "per_bus_latency_ms": result.per_bus_latency_ms,
                "detection_completion_ms": result.detection_completion_ms,
                "allowance_ms": result.allowance_ms,
                "healthy_read_p999_ms": result.healthy_read_p999_ms,
                "serial_timeout_ms": {name: value * 1000 for name, value in timeouts.items()},
            },
        },
    )
    print(json.dumps({"failed": result.failed, "latency_ms": result.latency_ms}))
    common = {"run_id": args.run_id, "supervising_human": args.supervising_human}
    if args.session_dir:  # per-session S2 test, written into the session bundle
        return (
            0
            if _record(
                root,
                evidence,
                Path(args.session_dir),
                criterion="S2-01-estop-session",
                threshold=0.0,
                unit="failed checks",
                comparator="==",
                label="computed appendix Table 8a S2",
                measured_value=float(len(result.failed)),
                **common,
            )
            == "PASS"
            else 1
        )
    _record(
        root,
        evidence,
        criterion="week0-12-estop-checks",
        threshold=0.0,
        unit="failed checks",
        label="computed appendix Table 8a S1/S2",
        measured_value=float(len(result.failed)),
        comparator="==",
        **common,
    )
    if result.latency_ms is not None:
        _record(
            root,
            evidence,
            criterion="week0-13-estop-latency",
            threshold=cfg.estop.max_unreadable_ms,
            unit="ms",
            label="computed appendix Table 8a S2",
            measured_value=result.latency_ms,
            comparator="<=",
            **common,
        )
    return 0 if not result.failed else 1


def firmware(args) -> int:
    root = Path(args.root)
    require_energize(root, args.supervising_human)
    readings = {}
    for name, port in _ports(root, ALL_BUSES).items():
        # no handshake: it raises on mixed firmware within one bus (lerobot
        # motors/feetech/feetech.py:145-157), and the census must record that case
        bus = open_feetech_bus(port, handshake=False)
        major = bus.sync_read("Firmware_Major_Version", normalize=False)
        minor = bus.sync_read("Firmware_Minor_Version", normalize=False)
        readings[name] = {m: (int(major[m]), int(minor[m])) for m in SO101_MOTORS}
        bus.disconnect(disable_torque=False)
    census = firmware_census(readings)
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "firmware.json": {
                "readings": {b: {m: list(v) for m, v in r.items()} for b, r in readings.items()},
                "census": census,
            }
        },
    )
    print(json.dumps(census))
    outcome = _record(
        root,
        evidence,
        criterion="week0-14-firmware-census",
        threshold=1.0,
        unit="distinct versions",
        comparator="==",
        run_id=args.run_id,
        label="doc-stated appendix Table 1.24 (homogeneous firmware)",
        measured_value=float(census["distinct"]),
    )
    return 0 if outcome == "PASS" else 1


def bench(args) -> int:
    root, cfg = (
        Path(args.root),
        Week0Config.from_yaml(Path(args.root) / "configs/bringup/week0.yaml"),
    )
    require_energize(root, args.supervising_human)
    buses = {name: open_feetech_bus(port) for name, port in _ports(root, FOLLOWERS).items()}
    cycles = []
    for _ in range(cfg.bus.bench_cycles):
        cycle = {}
        for name, bus in buses.items():
            t0 = time.perf_counter_ns()
            try:
                bus.sync_read("Present_Position", normalize=False)
                cycle[name] = time.perf_counter_ns() - t0
            except ConnectionError:
                cycle[name] = None
        cycles.append(cycle)
    liveness = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
    report = bus_bench_report(cycles, FOLLOWERS, cfg.bus, liveness)
    evidence = Path(args.evidence_dir)
    seal_measurement(evidence, {"bus_bench.json": {"cycles": cycles, "report": report}})
    print(json.dumps(report["per_bus"], indent=1))
    if any(report["failures"].values()):
        print(f"read failures {report['failures']}: fix the bus, re-run; no exit record written")
        return 1
    for name in FOLLOWERS:  # the serial timeout input of the Block-1 drivers (Table 5)
        _record(
            root,
            evidence,
            criterion=p999_criterion(name),
            threshold="TBD-measure",
            comparator="record",
            unit="ms",
            label="TBD-measure appendix Table 5 healthy sync_read p99.9 (serial timeout input)",
            measured_value=report["per_bus"][name]["p999"],
            run_id=args.run_id,
        )
    outcome = _record(
        root,
        evidence,
        criterion="week0-15-bus-timing",
        threshold=cfg.bus.two_bus_read_p99_ms_max,
        unit="ms",
        comparator="<=",
        label="computed appendix Table 5 (2 follower sync_reads, p99)",
        measured_value=report["pair_ms"]["p99"],
        run_id=args.run_id,
    )
    return 0 if outcome == "PASS" else 1


def soak(args) -> int:
    from lerobot.cameras.opencv import OpenCVCamera, OpenCVCameraConfig

    root, cfg = (
        Path(args.root),
        Week0Config.from_yaml(Path(args.root) / "configs/bringup/week0.yaml"),
    )
    require_energize(root, args.supervising_human)
    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml")
    buses = {name: open_feetech_bus(port) for name, port in _ports(root, ALL_BUSES).items()}
    cams = {
        c.name: OpenCVCamera(
            OpenCVCameraConfig(
                index_or_path=c.index_or_path, fps=c.fps, width=c.width, height=c.height
            )
        )
        for c in rig.cameras
    }
    for cam in cams.values():
        cam.connect()
    period_ns = round(1e9 / cfg.soak.fps)
    n_ticks = round(cfg.soak.duration_s * cfg.soak.fps)
    ticks, crashed = [], None
    t_zero = time.perf_counter_ns() + period_ns
    try:
        for k in range(n_ticks):
            scheduled = t_zero + k * period_ns
            delay = (scheduled - time.perf_counter_ns()) / 1e9
            if delay > 0:
                time.sleep(delay)
            start = time.perf_counter_ns()
            for bus in buses.values():
                bus.sync_read("Present_Position", normalize=False)
            tick = {"t_scheduled": scheduled, "t_loop_start": start}
            for name, cam in cams.items():
                with cam.frame_lock:
                    stamp = cam.latest_timestamp
                tick[f"t_cam_{name}"] = None if stamp is None else int(stamp * 1e9)
            tick["t_work_end"] = time.perf_counter_ns()
            ticks.append(tick)
    except Exception as error:  # noqa: BLE001 (any crash is recorded; the soak then fails)
        crashed = f"{type(error).__name__}: {error}"
    finally:
        for cam in cams.values():
            cam.disconnect()
    report = loop_report(ticks, period_ns, list(cams))
    camera_fps = rig.cameras[0].fps
    checks = soak_checks(report, cfg.soak, camera_fps, crashed is not None)
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "soak_ticks.json": {"ticks": ticks},
            "soak_report.json": {
                "checks": checks,
                "crashed": crashed,
                "period_ms": report.period_ms.__dict__,
                "lateness_ms": report.lateness_ms.__dict__,
                "overrun_fraction": report.overrun_fraction,
                "camera_age_ms": {k: v.__dict__ for k, v in report.camera_age_ms.items()},
            },
        },
    )
    failed = [name for name, ok in checks.items() if not ok]
    print(json.dumps({"failed": failed, "period_p99_ms": report.period_ms.p99}))
    outcome = _record(
        root,
        evidence,
        criterion="week0-16-soak-checks",
        threshold=0.0,
        unit="failed checks",
        comparator="==",
        run_id=args.run_id,
        label="computed appendix Table 6 loop and camera-age rows",
        measured_value=float(len(failed)),
    )
    return 0 if outcome == "PASS" else 1


def velocity(args) -> int:
    """Table 2 addr 46 unit check, torque off: Present_Velocity against the speed measured from
    Present_Position while the operator turns one joint by hand; Phase bits 2 (speed unit) and
    3 (meaning of speed 0) are recorded for every motor of the bus (Table 2 addr 18)."""
    root = Path(args.root)
    cfg = Week0Config.from_yaml(root / "configs/bringup/week0.yaml").velocity_unit
    require_energize(root, args.supervising_human)
    bus = open_feetech_bus(_ports(root, [cfg.bus])[cfg.bus])
    if any(bus.sync_read("Torque_Enable", normalize=False).values()):
        sys.exit(f"torque is on somewhere on {cfg.bus}; this check runs with torque off only")
    phase = {m: int(v) for m, v in bus.sync_read("Phase", normalize=False).items()}
    _confirm(
        f"Supervising human {args.supervising_human!r} holds the e-stop; torque is off on "
        f"{cfg.bus}; only {cfg.motor} is turned by hand, steadily in one direction (S11)"
    )
    stop = threading.Event()

    def operator() -> None:
        input(f"Turn {cfg.motor} steadily now; press Enter to stop the capture: ")
        stop.set()

    threading.Thread(target=operator, daemon=True).start()
    samples = []
    while not stop.is_set():
        position = bus.sync_read("Present_Position", [cfg.motor], normalize=False)[cfg.motor]
        speed = bus.sync_read("Present_Velocity", [cfg.motor], normalize=False)[cfg.motor]
        samples.append((time.perf_counter_ns(), int(position), int(speed)))
    bus.disconnect(disable_torque=False)
    report = velocity_unit_report(samples)
    bits = {
        m: {"speed_unit_bit2": v >> 2 & 1, "speed_zero_bit3": v >> 3 & 1} for m, v in phase.items()
    }
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "velocity_unit.json": {
                "bus": cfg.bus,
                "motor": cfg.motor,
                "phase": phase,
                "phase_bits": bits,
                "samples": samples,
                "report": report,
            }
        },
    )
    print(json.dumps({"ratio": report["ratio"], "phase_bits": bits[cfg.motor]}))
    _record(
        root,
        evidence,
        criterion="week0-17-velocity-unit",
        threshold="TBD-measure",
        comparator="record",
        unit="ratio",
        label="TBD-measure appendix Table 2 addr 46 unit check (Present_Velocity / measured speed)",
        measured_value=report["ratio"],
        run_id=args.run_id,
    )
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="week0_hw")
    sub = parser.add_subparsers(dest="cmd", required=True)
    commands = (
        ("estop", estop),
        ("firmware", firmware),
        ("bench", bench),
        ("soak", soak),
        ("velocity", velocity),
    )
    for name, fn in commands:
        p = sub.add_parser(name)
        p.add_argument("--evidence-dir", required=True)
        p.add_argument("--run-id", required=True)
        p.add_argument("--root", default=".")
        p.add_argument("--supervising-human", required=True)
        p.set_defaults(func=fn)
        if name == "estop":
            p.add_argument("--session-dir")
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
