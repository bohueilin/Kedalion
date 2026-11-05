"""Shared class-B session-end PARK and guarded fallback (Table 8b/8c)."""

import time
from contextlib import contextmanager
from pathlib import Path

from kedalion.bringup.supervision import Level
from kedalion.safety.states import State


def _park_at_end(robot, supervisor, period_s: float) -> None:
    """Normal end is class B (Table 8b). SHADOW first enters HOLD, whose existing
    configured bound enters PARKING. A failed PARK stays in HOLD for the e-stop fallback.
    Release only after the guarded PARK has observed rest and stillness."""
    if supervisor is None:
        return
    robot.check_estop()
    if robot.bus_lost:
        return  # no PARK may write after bus loss; the caller proceeds to the e-stop prompt
    supervisor.react(Level.PARK, "SESSION_END", robot.ticks)
    robot.idle()
    parking = robot.state is State.PARKING
    while robot.state in {State.HOLD, State.PARKING}:
        robot.get_observation()
        robot.hold_tick()
        if robot.bus_lost or (parking and robot.state is State.HOLD):
            break
        parking = parking or robot.state is State.PARKING
        time.sleep(period_s)
    if robot.state is State.PARKED:
        robot.hold_tick()  # AT_REST was observed in the preceding tick; now release once.


@contextmanager
def _park_on_exit(robot, sidecar, supervisor, path: Path, period_s: float):
    """Run the existing PARK even if dataset finalization or shutdown logging fails.
    Preserve any finalization exception; PARK failures still reach the e-stop fallback."""
    try:
        yield
    finally:
        if supervisor is not None:
            try:
                try:
                    sidecar.open_sidecar(path, "shutdown", None)
                except Exception as error:  # noqa: BLE001 (logging must not bypass PARK)
                    print(f"shutdown log unavailable: {type(error).__name__}: {error}")
                _park_at_end(robot, supervisor, period_s)
            except Exception as error:  # noqa: BLE001 (failed PARK uses the e-stop fallback)
                print(f"session-end PARK failed: {type(error).__name__}: {error}")
            finally:
                try:
                    sidecar.close_sidecar()
                except Exception as error:  # noqa: BLE001 (cleanup must reach the e-stop fallback)
                    print(f"shutdown log close failed: {type(error).__name__}: {error}")
