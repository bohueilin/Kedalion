from kedalion.bringup.measure import fed, rest_capture
from kedalion.hardware.bus import FakeBus
from kedalion.safety.registers import WritePolicy

MOTORS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
POLICY = WritePolicy(torque_enable_allowed=frozenset({0, 1, 2}), eeprom_registers=frozenset())


def test_every_capture_period_feeds_the_heartbeat_before_it_sleeps():
    events = []
    wait = fed(lambda: events.append("feed"), lambda s: events.append(("sleep", s)))
    bus = FakeBus({"Present_Position": dict.fromkeys(MOTORS, 2000)}, track_goal=True)
    capture = rest_capture(bus, POLICY, MOTORS, 2, 3, 0.25, sleep=wait)  # synthetic periods
    assert events == ["feed", ("sleep", 0.25)] * 5  # 2 periods torque off, then 3 held
    assert bus.writes("Torque_Enable") == [dict.fromkeys(MOTORS, 1), dict.fromkeys(MOTORS, 0)]
    assert (len(capture["off"]), len(capture["on"])) == (2, 3)
