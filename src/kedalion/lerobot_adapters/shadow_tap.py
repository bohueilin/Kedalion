"""SHADOW tap: the human teleop actuates; a policy infers on the streamed observations off the
control loop (a worker thread hands each observation to the record driver's predictor, which
waits for the policy process's chunk); no policy output can reach send_action (appendix Table 8c
SHADOW row).

ShadowTap wraps the guarded robot used by the teleop driver. get_observation hands the latest
observation to a single worker (dropped if the worker is still busy); send_action forwards the
teleop action unchanged and logs it. Predictions go only to the log. Each tick also logs
t_loop_start (entry of get_observation) and t_send_end (return of the inner send_action, i.e. of
the Goal_Position sync-write): appendix Table 7d L_loop, read by the promotion bundle producer.
No lerobot import here.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any


class ShadowTap:
    def __init__(
        self,
        inner: Any,
        predict_chunk: Callable[[dict], list[dict[str, float]]],
        clock: Callable[[], int] = time.perf_counter_ns,
    ) -> None:
        self.inner = inner
        self._predict = predict_chunk
        self._clock = clock
        self._tick = -1
        self._busy = threading.Lock()
        self._threads: list[threading.Thread] = []
        self.chunks: list[dict[str, Any]] = []  # {"tick", "t_start", "t_end", "chunk"}
        self.human: list[dict[str, float]] = []  # one teleop action per tick, as sent
        self.ticks: list[dict[str, int]] = []  # {"tick", "t_loop_start", "t_send_end"}
        self._t_loop_start = 0

    name = property(lambda self: self.inner.name)
    observation_features = property(lambda self: self.inner.observation_features)
    action_features = property(lambda self: self.inner.action_features)
    cameras = property(lambda self: getattr(self.inner, "cameras", {}))
    is_connected = property(lambda self: self.inner.is_connected)

    def connect(self, calibrate: bool = False) -> None:
        self.inner.connect(calibrate=calibrate)

    def disconnect(self) -> None:
        self.join()
        self.inner.disconnect()

    def _work(self, tick: int, obs: dict) -> None:
        try:
            start = self._clock()
            chunk = self._predict(obs)
            self.chunks.append(
                {
                    "tick": tick,
                    "t_start": start,
                    "t_end": self._clock(),
                    "chunk": [dict(a) for a in chunk],
                }
            )
        finally:
            self._busy.release()

    def get_observation(self) -> dict[str, Any]:
        self._t_loop_start = self._clock()
        obs = self.inner.get_observation()
        self._tick += 1
        if self._busy.acquire(blocking=False):
            thread = threading.Thread(target=self._work, args=(self._tick, dict(obs)), daemon=True)
            self._threads.append(thread)
            thread.start()
        return obs

    def send_action(self, action: dict[str, Any]) -> dict[str, Any]:
        sent = self.inner.send_action(action)
        self.ticks.append(
            {"tick": self._tick, "t_loop_start": self._t_loop_start, "t_send_end": self._clock()}
        )
        self.human.append({k: float(v) for k, v in sent.items()})
        return sent

    def join(self) -> None:
        for thread in self._threads:
            thread.join()
