"""Shared class-B session-end PARK and guarded fallback (Table 8b/8c)."""

import time
from contextlib import contextmanager
from pathlib import Path

from kedalion.bringup.rt_clock import NS_PER_S, Pacer
from kedalion.bringup.supervision import TORQUE_OFF, Level
from kedalion.safety.states import State


def _park_at_end(robot, supervisor, period_s: float, *, notice=print) -> None:
    """Normal end is class B (Table 8b). SHADOW first enters HOLD, whose existing
    configured bound enters PARKING. A failed PARK stays in HOLD for the e-stop fallback.
    Release only after the guarded PARK has observed rest and stillness."""
    if supervisor is None:
        return
    robot.session_end_park_attempted = True
    robot.check_estop()
    if robot.bus_lost:
        return  # no PARK may write after bus loss; the caller proceeds to the e-stop prompt
    supervisor.react(Level.PARK, "SESSION_END", robot.ticks)
    robot.idle()
    parking = robot.state is State.PARKING
    if robot.state is State.HOLD:
        notice(
            "HOLD: PARK motion starts after the Table 8b HOLD bound; "
            "stay outside 0.55 m; e-stop to abort"
        )
    pacer = Pacer(round(period_s * NS_PER_S), clock=time.perf_counter_ns, sleep=time.sleep)
    while robot.state in {State.HOLD, State.PARKING}:
        pacer.wait()
        robot.get_observation()
        robot.hold_tick()
        if robot.bus_lost or (parking and robot.state is State.HOLD):
            break
        parking = parking or robot.state is State.PARKING
    if robot.state is State.PARKED:
        robot.hold_tick()  # AT_REST was observed in the preceding tick; now release once.


@contextmanager
def _park_on_exit(robot, sidecar, supervisor, path: Path, period_s: float, *, notice=print):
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
                _park_at_end(robot, supervisor, period_s, notice=notice)
            except Exception as error:  # noqa: BLE001 (failed PARK uses the e-stop fallback)
                print(f"session-end PARK failed: {type(error).__name__}: {error}")
            finally:
                try:
                    sidecar.close_sidecar()
                except Exception as error:  # noqa: BLE001 (cleanup must reach the e-stop fallback)
                    print(f"shutdown log close failed: {type(error).__name__}: {error}")


@contextmanager
def cleanup_steps(primary=None):
    """Attempt independent cleanup and retain the first error with all subsequent diagnostics."""
    errors = []

    @contextmanager
    def attempt():
        try:
            yield
        except BaseException as error:
            errors.append(error)

    yield attempt
    if errors:
        first = primary if primary is not None else errors.pop(0)
        for error in errors:
            first.add_note(f"Further cleanup failure: {type(error).__name__}: {error}")
            for note in getattr(error, "__notes__", ()):
                first.add_note(note)
        if primary is None:
            raise first


def shutdown_confirmed(robot, link):
    """Whether the release callback completed or an independent monitor reports a cut."""
    if (robot.state in TORQUE_OFF and robot.torque_released) or link.monitor_closed is False:
        return True
    relay = link.relay
    return relay is not None and relay[0] == "LATCHED"


def confirm_shutdown(robot, link, prompt):
    """Check completed release or an observed power cut before saving or closing the relay."""
    if robot.state in TORQUE_OFF and robot.torque_released:
        return
    while link.monitor_closed is not False and link.armed:
        prompt()  # no heartbeat pause while awaiting an operator or D-08 cut
    robot.check_estop()
    if not shutdown_confirmed(robot, link):
        raise RuntimeError("shutdown unconfirmed: no open monitoring contact or latched relay")


def close_partial_followers(inner):
    """Close open components after confirmed shutdown when BiSOFollower.disconnect refuses."""
    with cleanup_steps() as attempt:
        for arm in (inner.left_arm, inner.right_arm):
            with attempt():
                if arm.bus.is_connected:
                    arm.bus.disconnect(disable_torque=False)  # close the port without a motor write
            for camera in arm.cameras.values():
                with attempt():
                    if camera.is_connected:
                        camera.disconnect()
