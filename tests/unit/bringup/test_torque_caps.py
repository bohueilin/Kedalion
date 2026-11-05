from kedalion.bringup.measure import ceil_times, grip_capture, lift_capture
from kedalion.hardware.bus import FakeBus
from kedalion.safety.registers import WritePolicy
from kedalion.safety.units import RawCodec

MOTORS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
POLICY = WritePolicy(torque_enable_allowed=frozenset({0, 1, 2}), eeprom_registers=frozenset())
CALIBRATION = {
    m: {"id": i + 1, "drive_mode": 0, "homing_offset": 0, "range_min": 1000, "range_max": 3000}
    for i, m in enumerate(MOTORS)
}


def test_lift_and_grip_captures_on_fakebus():
    present = dict.fromkeys(MOTORS, 2000)
    bus = FakeBus(
        {
            "Present_Position": present,
            "Present_Load": dict.fromkeys(MOTORS, -120),
            "Present_Current": dict.fromkeys(MOTORS, 90),
            "Status": dict.fromkeys(MOTORS, 0),
        },
        track_goal=True,
    )
    assert ceil_times(1.3, 500) == 650  # decimal arithmetic: not 651
    codec = RawCodec.from_lerobot_calibration(CALIBRATION)
    capture = lift_capture(
        bus, POLICY, codec, MOTORS, {"shoulder_lift": 2.5}, 1.0, 3, 0.0, sleep=lambda s: None
    )
    assert bus.writes("Torque_Enable") == [dict.fromkeys(MOTORS, 1), dict.fromkeys(MOTORS, 0)]
    goals = [g["shoulder_lift"] for g in bus.writes("Goal_Position")]
    lifted = 2000 + round(2.5 * 4095 / 360)  # Table 1.11: 4095 steps per turn
    assert goals[0] == 2000 and max(goals) == lifted and goals[-1] == 2000
    assert capture["load"] == [dict.fromkeys(MOTORS, -120)] * 3
    samples = grip_capture(bus, POLICY, 2900, 400, 4, 0.0, sleep=lambda s: None)
    assert bus.writes("Torque_Limit") == [{"gripper": 400}]
    assert bus.writes("Torque_Enable")[-2:] == [{"gripper": 1}, {"gripper": 0}]
    assert bus.writes("Goal_Position")[-4:] == [{"gripper": 2900}] * 4
    assert samples[0] == {
        "Present_Current": {"gripper": 90},
        "Present_Load": {"gripper": -120},
        "Status": {"gripper": 0},
    }
