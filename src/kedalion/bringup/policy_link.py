"""The policy process: a child process that turns observations into action chunks (design 3.5).

PolicyLink starts the child with multiprocessing's spawn start method (a fresh interpreter, so no
torch or MPS state crosses a fork) and two one-way pipes. The child builds its policy from a
"module:function" factory and its keyword arguments, sends ("ready", policy.info) and then
answers each request (tick, payload, stall_s, probe) with (tick, actions, t_start_ns,
t_end_ns) after time.sleep(stall_s) and one policy call; stall_s is the injection point of the
Table 8e row 4 self-test (time.sleep in the policy wrapper, here in the policy process). probe is
the probe mode of the Table 8e row 3 self-test: a chunk the supervisor sends with one request,
which the child returns in place of its policy's output, so that a seeded out-of-cage chunk
reaches the supervisor through the same pipe and screening as a policy's. The child owns no port
and no transition. The supervisor never waits on it in the control loop: request() hands the
payload to a short sender thread and refuses while a request is in flight or the child is gone,
and take() returns a reply only if one has arrived. A child that dies or hangs only stops the
replies; the committed chunk then drains (kedalion.bringup.policy_feed). call() is the blocking
round trip of SHADOW, where no policy output reaches the followers. hold_still is the stub policy
of the self-tests and the tests. No lerobot import here.
"""

from __future__ import annotations

import importlib
import math
import multiprocessing
import random
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from kedalion.cleanup import WORKER_JOIN_GRACE_S, cleanup_steps


@dataclass(frozen=True)
class Delivery:
    tick: int  # the tick of the observation the chunk was predicted from
    actions: list[dict[str, float]]
    t_start_ns: int
    t_end_ns: int


def hold_still(target: Mapping[str, float], n_action_steps: int) -> Callable[[Any], list]:
    """Stub policy: n_action_steps copies of a fixed target, whatever the observation."""

    def policy(payload: Any) -> list[dict[str, float]]:
        return [dict(target) for _ in range(n_action_steps)]

    policy.info = {"policy": "hold_still", "n_action_steps": n_action_steps}
    return policy


def slew_stub(ranges: Mapping[str, tuple[float, float]]) -> Callable[[Any], list]:
    """Row 2: a seeded single-motor endpoint beyond one cap step, within calibration.

    This is a synthetic request, never a bypass of the actuation limiter. One probe
    tick followed by a full quiet window avoids sustained saturation during the test.
    """

    def policy(payload):
        last, caps = payload["last"], payload["caps"]
        choices = [
            (k, end)
            for k in sorted(last)
            for end in ranges[k]
            if abs(end - last[k]) > caps[k]
            and (
                "eligible_directions" not in payload
                or [k, 1 if end > last[k] else -1]
                in [list(pair) for pair in payload["eligible_directions"]]
            )
        ]
        if not choices:
            raise ValueError("no calibrated endpoint exceeds one cap step")
        key, end = random.Random(payload["seed"]).choice(choices)
        return [dict(last) | {key: float(end)}]

    policy.info = {"policy": "slew_stub", "n_action_steps": 1}
    return policy


def serve(requests: Any, replies: Any, factory: str, kwargs: dict[str, Any]) -> None:
    """The policy process: build the policy, report ready, answer requests until EOF or None."""
    module, _, name = factory.partition(":")
    policy = getattr(importlib.import_module(module), name)(**kwargs)
    replies.send(("ready", dict(getattr(policy, "info", {}))))
    while True:
        try:
            message = requests.recv()
        except EOFError:
            return
        if message is None:
            return
        tick, payload, stall_s, probe = message
        start = time.perf_counter_ns()
        time.sleep(stall_s)  # appendix Table 8e row 4: the stall injected in the policy wrapper
        chunk = policy(payload) if probe is None else probe  # Table 8e row 3: the probe chunk
        actions = [dict(action) for action in chunk]
        replies.send((tick, actions, start, time.perf_counter_ns()))


class PolicyLink:
    def __init__(self, factory: str, kwargs: Mapping[str, Any]) -> None:
        ctx = multiprocessing.get_context("spawn")
        request_reader, self._requests = ctx.Pipe(duplex=False)
        self._replies, reply_writer = ctx.Pipe(duplex=False)
        self._process = ctx.Process(
            target=serve, args=(request_reader, reply_writer, factory, dict(kwargs)), daemon=True
        )
        self._process.start()
        request_reader.close()  # only the child holds these ends, so its death reads as EOF
        reply_writer.close()
        self._in_flight: int | None = None
        self._gone = False
        self.info: dict[str, Any] = {}

    @property
    def alive(self) -> bool:
        return not self._gone and self._process.is_alive()

    @property
    def in_flight(self) -> bool:
        return self._in_flight is not None

    def wait_ready(self, timeout_s: float = 120.0) -> dict[str, Any]:
        """Wait for checkpoint loading, using the native-load harness startup budget by default."""
        if not self._replies.poll(timeout_s):
            raise TimeoutError("the policy process did not report ready")
        try:
            _, self.info = self._replies.recv()
        except EOFError as error:
            self._gone = True
            raise RuntimeError("the policy process exited before it was ready") from error
        return self.info

    def _send(self, message: tuple) -> None:
        try:
            self._requests.send(message)
        except (OSError, ValueError):  # the child is gone (broken pipe)
            self._gone = True

    def request(
        self,
        tick: int,
        payload: Any,
        stall_s: float = 0.0,
        probe: list | None = None,
    ) -> bool:
        """Hand one observation to the child; False while one is in flight or the child is gone.
        A probe chunk is returned in place of the policy's output (Table 8e row 3 self-test)."""
        if self._in_flight is not None or not self.alive:
            return False
        self._in_flight = tick
        sender = threading.Thread(target=self._send, args=((tick, payload, stall_s, probe),))
        sender.daemon = True
        sender.start()
        return True

    def reply_ready(self, timeout_s: float) -> bool:
        """Wait off the control clock for the pending pipe to become readable, without taking it."""
        if type(timeout_s) not in (int, float) or not math.isfinite(timeout_s) or timeout_s < 0:
            raise ValueError("reply timeout must be finite and nonnegative")
        if self._in_flight is None:
            return False
        try:
            return self._replies.poll(timeout_s)
        except OSError:
            return False

    def take(self) -> Delivery | None:
        """The reply to the request in flight, if it has arrived; never blocks."""
        if self._in_flight is None:
            return None
        try:
            if not self._replies.poll():
                return None
            tick, actions, start, end = self._replies.recv()
        except (EOFError, OSError):
            self._gone = True
            return None
        self._in_flight = None
        return Delivery(tick, actions, start, end)

    def call(self, payload: Any) -> list[dict[str, float]] | None:
        """Blocking round trip (SHADOW); None once the child is gone."""
        if not self.request(0, payload):
            return None
        try:
            self._replies.poll(None)  # a reply or EOF
        except OSError:
            self._gone = True
        delivery = self.take()
        return None if delivery is None else delivery.actions

    def kill(self) -> None:
        """SIGKILL the child (appendix Table 8e row 7: kill -9 the policy process mid-chunk)."""
        self._process.kill()
        self._process.join(WORKER_JOIN_GRACE_S)
        if self._process.is_alive():
            raise TimeoutError("policy process still alive after SIGKILL")

    def close(self) -> None:
        with cleanup_steps() as attempt:
            with attempt():
                self.kill()  # the child holds no port and no state worth a clean exit
            with attempt():
                self._requests.close()
            with attempt():
                self._replies.close()
