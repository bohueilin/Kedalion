import pytest

from kedalion.safety.units import JointCalibration, RawCodec

CODEC = RawCodec(
    {
        "elbow_flex": JointCalibration(0, 4095, degrees=True),
        "gripper": JointCalibration(1000, 3000, degrees=False),
    }
)


def test_degrees_follow_the_lerobot_formula() -> None:
    assert CODEC.decode({"elbow_flex": 3071}) == {
        "elbow_flex": pytest.approx((3071 - 2047.5) * 360 / 4095)
    }


def test_gripper_is_zero_to_hundred_over_the_calibrated_range() -> None:
    assert CODEC.decode({"gripper": 1000}) == {"gripper": 0.0}
    assert CODEC.decode({"gripper": 2000}) == {"gripper": 50.0}
    assert CODEC.decode({"gripper": 3000}) == {"gripper": 100.0}


def test_gripper_decode_clamps_like_lerobot() -> None:
    assert CODEC.decode({"gripper": 900}) == {"gripper": 0.0}
    assert CODEC.decode({"gripper": 3100}) == {"gripper": 100.0}


def test_every_raw_step_round_trips() -> None:
    for raw in range(4096):
        assert CODEC.encode(CODEC.decode({"elbow_flex": raw})) == {"elbow_flex": raw}
    for raw in range(1000, 3001):
        assert CODEC.encode(CODEC.decode({"gripper": raw})) == {"gripper": raw}


def test_targets_a_servo_cannot_reach_are_refused() -> None:
    with pytest.raises(ValueError, match="outside 0-4095"):
        CODEC.encode({"elbow_flex": 181.0})
    with pytest.raises(ValueError, match="outside 0-100"):
        CODEC.encode({"gripper": 100.5})


def test_from_lerobot_calibration_marks_only_the_gripper_as_range() -> None:
    data = {
        "wrist_roll": {
            "id": 5,
            "drive_mode": 0,
            "homing_offset": 0,
            "range_min": 0,
            "range_max": 4095,
        },
        "gripper": {
            "id": 6,
            "drive_mode": 0,
            "homing_offset": 0,
            "range_min": 1200,
            "range_max": 2800,
        },
    }
    codec = RawCodec.from_lerobot_calibration(data)
    assert codec.joints["wrist_roll"].degrees is True
    assert codec.joints["gripper"].degrees is False


def test_drive_mode_one_is_refused() -> None:
    data = {
        "gripper": {
            "id": 6,
            "drive_mode": 1,
            "homing_offset": 0,
            "range_min": 1,
            "range_max": 9,
        }
    }
    with pytest.raises(ValueError, match="drive_mode 1"):
        RawCodec.from_lerobot_calibration(data)


def test_empty_or_inverted_range_is_refused() -> None:
    with pytest.raises(ValueError, match="range_min < range_max"):
        JointCalibration(2000, 2000, degrees=True)
