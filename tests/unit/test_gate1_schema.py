"""Gate 1 sidecar schema: strict records, canonical LF lines, path-free errors."""

import json

import pytest

from kedalion.gates.episode_qa import (
    BusRead,
    CameraTick,
    EpisodeMeta,
    PhotometricLock,
    SidecarError,
    SidecarTick,
    load_sidecar,
    sidecar_line,
    write_sidecar,
)


def _tick(index: int) -> SidecarTick:
    return SidecarTick(
        frame_index=index,
        t_loop_start_s=100.0 + index,
        slot_overrun=False,
        buses={
            "follower": BusRead(
                t_read_start_s=100.0 + index,
                t_read_end_s=100.5 + index,
                retry_count=0,
                read_failed=False,
                status={"gripper": 0},
            )
        },
        cameras={
            "top": CameraTick(
                t_frame_s=99.5 + index,
                seq=index,
                frame_hash=f"h{index}",
                arrivals_s=[99.5 + index],
            )
        },
        q_follower_deg={"gripper": 10.0},
        a_raw={"gripper": 10.0},
        a_clamped={"gripper": 10.0},
        clamped=False,
        cage_flag=False,
        watchdog_flag=False,
    )


def _meta() -> EpisodeMeta:
    digest = "0" * 64
    return EpisodeMeta(
        episode_index=3,
        session_id="s1",
        task="t",
        fps=30,
        cameras={"top": 30},
        t_start_s=99.0,
        t_end_s=102.0,
        temperature_start_c={"gripper": 30.0},
        temperature_end_c={"gripper": 31.0},
        temperature_rise_60s_c={"gripper": 0.0},
        calibration_sha256={"follower": digest},
        dataset_calibration_sha256={"follower": digest},
        photometric_locks={
            "top": PhotometricLock(
                written={"gain": 0},
                readback={"gain": 0},
                illuminance_step_ratio=2.0,
                image_step_ratio=2.0,
            )
        },
        encoder_dropped_frames={"top": 0},
    )


def test_sidecar_round_trip_preserves_every_record(tmp_path):
    ticks = [_tick(0), _tick(1)]
    write_sidecar(tmp_path / "ep", ticks, _meta())
    assert load_sidecar(tmp_path / "ep") == (ticks, _meta())


def test_sidecar_line_is_canonical_json_with_one_lf():
    line = sidecar_line(_tick(0))
    assert line.endswith(b"}\n")
    assert line.count(b"\n") == 1
    canonical = json.dumps(json.loads(line), sort_keys=True, separators=(",", ":"))
    assert line[:-1] == canonical.encode("utf-8")


def test_unknown_field_is_rejected():
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        SidecarTick.model_validate({**_tick(0).model_dump(), "extra": 1})


def test_bool_is_not_accepted_as_a_retry_count():
    with pytest.raises(ValueError, match="valid integer"):
        BusRead(t_read_start_s=0.0, t_read_end_s=0.0, retry_count=True, read_failed=False)


def test_non_finite_stamp_is_rejected():
    line = sidecar_line(_tick(0)).replace(b'"t_loop_start_s":100.0', b'"t_loop_start_s":NaN')
    with pytest.raises(ValueError, match="finite number"):
        SidecarTick.model_validate_json(line)


def test_invalid_tick_line_names_file_line_and_field(tmp_path):
    write_sidecar(tmp_path / "ep", [_tick(0)], _meta())
    with (tmp_path / "ep" / "ticks.jsonl").open("ab") as handle:
        handle.write(b'{"frame_index": -1}\n')
    with pytest.raises(SidecarError, match=r"^ticks\.jsonl:2: frame_index: "):
        load_sidecar(tmp_path / "ep")


def test_missing_sidecar_error_carries_no_local_path(tmp_path):
    with pytest.raises(SidecarError) as error:
        load_sidecar(tmp_path / "absent")
    assert str(error.value) == "cannot read meta.json: No such file or directory"
