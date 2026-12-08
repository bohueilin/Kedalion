"""Real-time host windows with a fake follower and an injected memory heartbeat transport."""

import argparse
import hashlib
import json
import multiprocessing
import os
import runpy
import subprocess
import sys
import threading
import time
from pathlib import Path

from analyze_host_windows import analyze

from kedalion.bringup.config import Block1Config
from kedalion.bringup.policy_link import PolicyLink
from kedalion.bringup.rt_clock import Pacer, clocked
from kedalion.hardware.mcu import HEARTBEAT, HEARTBEAT_STOP, McuLink
from kedalion.lerobot_adapters.capture_timing import declare_user_activity, host_activity
from kedalion.lerobot_adapters.policy_payload import observation_payload
from kedalion.lerobot_adapters.selftest import run_loop_bench
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.sim.feed_fault_bench import CAMERAS, CONFIG_PATHS, SOURCE_PATHS, make_session
from kedalion.sim.model import file_sha256

ROOT = Path(__file__).resolve().parents[1]
MEMBERS = (
    *SOURCE_PATHS,
    *CONFIG_PATHS,
    "tools/capture_host_windows.py",
    "tools/analyze_host_windows.py",
    "docs/protocols/host-sidecar-heartbeat-windows.md",
    "hardware/mcu/board_config.py",
    "src/kedalion/hardware/mcu.py",
    "src/kedalion/bringup/rt_clock.py",
    "src/kedalion/lerobot_adapters/selftest.py",
    "src/kedalion/lerobot_adapters/capture_timing.py",
    "src/kedalion/lerobot_adapters/policy_payload.py",
)


def write(path, value):
    with path.open("x") as f:
        json.dump(value, f, separators=(",", ":"), allow_nan=False)
        f.write("\n")


def freeze():
    return {name: file_sha256(ROOT / name) for name in MEMBERS}


def stamp():
    return dict(ns=time.perf_counter_ns(), wall_ns=time.time_ns(), **host_activity())


def snapshot(folder, name):
    with (folder / f"processes-{name}.txt").open("x") as f:
        subprocess.run(["/bin/ps", "-axo", "pid,ppid,%cpu,comm"], stdout=f, check=True)
    return {"time": stamp(), "load": os.getloadavg()}


class TimedFile:
    def __init__(self, file):
        self.file = file
        self.records = []
        self.begin = None

    def __getattr__(self, name):
        return getattr(self.file, name)

    def write(self, payload):
        if self.begin is not None:
            raise ValueError("write without paired flush")
        self.begin = time.perf_counter_ns()
        return self.file.write(payload)

    def flush(self):
        self.file.flush()
        end = time.perf_counter_ns()
        if self.begin is None:
            raise ValueError("flush without paired write")
        self.records.append((self.begin, end))
        self.begin = None


def sidecar_window(folder, ticks, hz):
    s = make_session(ROOT, "control", 1, capture_clock=time.perf_counter_ns)
    s.robot._clock = time.perf_counter_ns
    s.follower.observation_features.update(dict.fromkeys(CAMERAS, (8, 8, 3)))
    s.feed.payload = observation_payload(s.robot)
    s.feed.link = PolicyLink(
        "kedalion.bringup.policy_link:hold_still",
        {"target": dict(s.follower.positions), "n_action_steps": s.feed.link.n_actions},
    )
    try:
        s.feed.link.wait_ready()
        s.side.open_sidecar(folder / "sidecar.jsonl", "rollout", None)
        writer = TimedFile(s.side._file)
        s.side._file = writer
        rt = Block1Config.from_yaml(ROOT / "configs/bringup/block1.yaml").policy_feed

        def body(stop):
            pacer = Pacer(1_000_000_000 // hz)

            def wait():
                if stop.is_set():
                    raise KeyboardInterrupt
                s.clock.advance()
                pacer.wait()

            start = time.perf_counter_ns()
            rows = run_loop_bench(s.robot, s.supervisor, s.feed, ticks, wait=wait)
            end = time.perf_counter_ns()
            return start, end, len(rows)

        (start, end, count), granted = clocked(
            body,
            period_s=1 / hz,
            computation_s=rt.computation_s,
            constraint_s=rt.constraint_s,
            switch_interval_s=rt.switch_interval_s,
        )
    finally:
        try:
            s.side.close_sidecar()
        finally:
            s.feed.link.close()
    return dict(
        start_ns=start,
        end_ns=end,
        ticks=count,
        mach_granted=granted,
        writes=writer.records,
        sidecar_sha256=file_sha256(folder / "sidecar.jsonl"),
    )


class MemoryTransport:
    timeout = 0.05

    def __init__(self):
        self.beats = []
        self.closed = threading.Event()

    def readline(self):
        self.closed.wait(self.timeout)
        return b""

    def write(self, payload):
        if payload == HEARTBEAT:
            self.beats.append(time.perf_counter_ns())
        elif payload != HEARTBEAT_STOP:
            raise ValueError("unexpected fake transport frame")
        return len(payload)


def burn(started, stop, iterations):
    buf = b"K" * 1_048_576
    n = 0
    started.set()
    while not stop.is_set():
        hashlib.sha256(buf).digest()
        n += 1
    iterations.value = n


def heartbeat_window(phase, seconds, hz):
    link_io = MemoryTransport()
    limits = LimitsConfig.from_yaml(ROOT / "configs/safety/limits.yaml")
    timeout_ms = runpy.run_path(str(ROOT / "hardware/mcu/board_config.py"))["HB_TIMEOUT_MS"]
    loads = {}
    ctx = multiprocessing.get_context("spawn")
    ready, stop = ctx.Event(), ctx.Event()
    iterations = ctx.Value("Q", 0)
    proc = None
    declared = False
    if phase == "level0" and host_activity()["user_idle_level"] != 0:
        declare_user_activity()
        declared = True
    if phase == "load":
        proc = ctx.Process(target=burn, args=(ready, stop, iterations))
        proc.start()
        if not ready.wait(20):
            proc.terminate()
            proc.join()
            raise RuntimeError("load worker failed to start")
    try:
        link = McuLink("", 1 / hz, limits.hold.max_s, serial=link_io)
        try:
            activity = [stamp()]
            start = activity[0]["ns"]
            deadline = start + round(seconds * 1e9)
            next_sample = start + 1_000_000_000
            feeds = []
            while (now := time.perf_counter_ns()) < deadline:
                link.feed()
                feeds.append(now)
                if now >= next_sample:
                    activity.append(stamp())
                    next_sample = now + 1_000_000_000
                time.sleep(min(1 / hz, max(0.0, (deadline - time.perf_counter_ns()) / 1e9)))
            end = time.perf_counter_ns()
            activity.append(stamp())
        finally:
            link.close()
            link_io.closed.set()
    finally:
        if proc is not None:
            stop.set()
            proc.join(5)
            if proc.is_alive():
                proc.terminate()
                proc.join()
                raise RuntimeError("load worker did not stop")
            if proc.exitcode != 0 or not iterations.value:
                raise RuntimeError("load did not complete")
            loads = dict(pid=proc.pid, iterations=iterations.value)
    return dict(
        start_ns=start,
        end_ns=end,
        beats_ns=link_io.beats,
        feeds_ns=feeds,
        activity=activity,
        loads=loads,
        activity_declared=declared,
        timeout_ms=timeout_ms,
    )


def capture(folder, pins, phase, smoke):
    expected = json.loads(pins.read_bytes())
    if expected != freeze():
        raise ValueError("frozen source differs at entry")
    folder.mkdir(parents=True, exist_ok=False)
    before = snapshot(folder, "before")
    finished = threading.Event()
    inspections = []
    inspection_errors = []

    def inspect_load():
        while not finished.wait(60):
            try:
                inspections.append(snapshot(folder, f"minute-{len(inspections) + 1:02}"))
            except OSError as exc:
                inspection_errors.append(str(exc))
                return

    sampler = threading.Thread(target=inspect_load)
    sampler.start()
    try:
        profile = (
            "(version 1)(allow default)(deny network-outbound network-inbound)"
            '(deny file-read* file-write* (regex #"^/dev/(cu|tty)[.]"))'
        )
        cmd = [
            "/usr/bin/sandbox-exec",
            "-p",
            profile,
            sys.executable,
            __file__,
            phase,
            str(folder),
            "--pins",
            str(pins),
            "--worker",
        ]
        if smoke:
            cmd.append("--smoke")
        env = dict(
            os.environ,
            HF_HUB_OFFLINE="1",
            HF_DATASETS_OFFLINE="1",
            TRANSFORMERS_OFFLINE="1",
            HF_HUB_DISABLE_TELEMETRY="1",
        )
        subprocess.run(cmd, check=True, env=env)
    finally:
        finished.set()
        sampler.join()
        after = snapshot(folder, "after")
        write(
            folder / "host.json",
            dict(
                before=before, during=inspections, after=after, inspection_errors=inspection_errors
            ),
        )
    if inspection_errors:
        raise RuntimeError("host-monitor observations incomplete")
    if expected != freeze():
        raise ValueError("frozen source differs at exit")
    write(folder / "analysis.json", analyze(folder))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase", choices=["freeze", "sidecar", "natural", "level0", "load"])
    cli.add_argument("destination", type=Path)
    cli.add_argument("--pins", type=Path)
    cli.add_argument("--smoke", action="store_true")
    cli.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = cli.parse_args()
    if args.phase == "freeze":
        write(args.destination, freeze())
    else:
        if args.pins is None:
            cli.error("capture requires the pre-existing freeze file")
        if args.worker:
            if json.loads(args.pins.read_bytes()) != freeze():
                raise ValueError("worker source differs from enrollment")
            hz = LivenessConfig.from_yaml(ROOT / "configs/safety/liveness.yaml").loop_hz
            data = (
                sidecar_window(args.destination, 30 if args.smoke else hz * 600, hz)
                if args.phase == "sidecar"
                else heartbeat_window(args.phase, 2 if args.smoke else 600, hz)
            )
            write(
                args.destination / "window.json",
                dict(
                    **data,
                    phase=args.phase,
                    hz=hz,
                    measured=not args.smoke,
                    freeze_sha256=file_sha256(args.pins),
                    worker_pid=os.getpid(),
                ),
            )
        else:
            capture(args.destination, args.pins, args.phase, args.smoke)
