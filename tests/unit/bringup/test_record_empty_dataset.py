"""The real recording CLI must persist its very first LeRobot v3 episode."""

import json
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from kedalion.evidence.canonical import sha256_hex
from tests.unit.bringup.test_gate1_records import DIGEST, LOCK, REPO, record_episode
from tests.unit.bringup.test_record_driver import driver as driver


class Writer:
    """LeRobot 0.6.1 __len__ counts persisted frames. add_frame only buffers them."""

    def __init__(self, root):
        self.root = root
        self.writer = SimpleNamespace(image_writer=None, close_writer=MagicMock())
        self.meta = SimpleNamespace(finalize=MagicMock())
        (root / "meta").mkdir(parents=True)
        self.frames = 0
        self.num_episodes = 0
        self.pending = []
        self.cleared = []
        self.finalized = False

    def __len__(self):
        return self.frames

    def add_frame(self, action):
        self.pending.append(action)

    def clear_episode_buffer(self):
        self.cleared.append(self.pending[:])
        self.pending.clear()

    def has_pending_frames(self):
        return bool(self.pending)

    def save_episode(self):
        if not self.has_pending_frames():
            raise ValueError("cannot save an empty episode")
        self.frames += len(self.pending)
        self.num_episodes += 1
        self.length = len(self.pending)
        self.pending.clear()
        (self.root / "meta/info.json").write_text(
            json.dumps({"total_episodes": self.num_episodes, "total_frames": self.frames})
        )

    def finalize(self):
        self.finalized = True


@pytest.fixture
def cli(driver, tmp_path, fake_bimanual, step_clock, monkeypatch):
    session = tmp_path / "session"
    session.mkdir()
    dataset_dir = tmp_path / "dataset"
    events = dict(stop_recording=False, exit_early=False, rerecord_episode=False)
    created, opened_video, loop_datasets = [], [], []
    monkeypatch.setattr(
        "kedalion.lerobot_adapters.recording_dataset._start_image_writer", lambda _: MagicMock()
    )
    _, side = record_episode(tmp_path, fake_bimanual, step_clock)
    # Reuse the real SidecarRobot's simulated Feetech replies and camera from the Gate 1 fixture.
    monkeypatch.setattr(driver, "SidecarRobot", lambda *_a, **_kw: side)
    fake = MagicMock(cameras=fake_bimanual.cameras, action_features=fake_bimanual.action_features)
    fake.is_connected = False
    guard = MagicMock(state=None, holding=False, is_connected=True)
    guard.episode_start_refusal.return_value = None
    monkeypatch.setattr(driver, "GuardedRobot", lambda *_a, **_kw: guard)
    cam = SimpleNamespace(name="wrist_left", fps=30)
    lock = SimpleNamespace(controls=LOCK, uvc_name="fixture", uvc_serial="fixture")
    marker = tmp_path / "readback"
    marker.touch()
    for name, value in {
        "require_energize": MagicMock(),
        "exit_record_path": lambda *_: marker,
        "load_exit_record": lambda *_: SimpleNamespace(outcome="PASS", run_id="s-1"),
        "preflight": MagicMock(),
        "load_recording_config": lambda *_: SimpleNamespace(
            fps=30, rgb_encoder=MagicMock(model_dump=lambda: {}), streaming_encoding=True
        ),
        "RigConfig": SimpleNamespace(from_yaml=lambda *_: SimpleNamespace(cameras=[cam])),
        "load_port_identities": MagicMock(),
        "list_ports": SimpleNamespace(comports=lambda: []),
        "bind_ports": MagicMock(),
        "PhotometricConfig": SimpleNamespace(
            from_yaml=lambda *_: SimpleNamespace(lock=lambda *_: lock)
        ),
        "build_configs": lambda *_: (None, None),
        "calibration_snapshot": lambda *_: {"kd_follower_left": DIGEST},
        "heartbeat": lambda *_: MagicMock(paused=nullcontext, monitor_closed=False, armed=False),
        "restore_registers": MagicMock(),
        "apply_timeouts": MagicMock(),
        "ready_guards": MagicMock(),
        "calibration_matches": MagicMock(),
        "start_supervisor": MagicMock(),
        "mode_writer": MagicMock(),
        "releaser": MagicMock(),
        "_align_leader": MagicMock(),
        "_thermal_baseline": MagicMock(),
        "_grey_card_step": lambda *_: {"wrist_left": (60.0, 118.0)},
        "_park_on_exit": lambda *_: nullcontext(),
        "episode_decode_counts": lambda ds: (ds.length, {"wrist_left": ds.length}),
        "_policy_predictor": lambda *_: (
            MagicMock(),
            MagicMock(info={"checkpoint_sha256": "c" * 64}),
        ),
        "validate_authorization": MagicMock(),
        "write_session_provenance": lambda *_a, **_kw: {"captured_at_utc": "fixture"},
        "ShadowTap": lambda *_: guard,
        "shadow_record": lambda *_a, **_kw: {"divergence": {}},
    }.items():
        monkeypatch.setattr(driver, name, value)
    monkeypatch.setattr("builtins.input", lambda *_: "100")
    first = True

    def record_loop(*, dataset=None, **_kw):
        nonlocal first
        loop_datasets.append(dataset)
        if stop_before_frame:
            events["stop_recording"] = True
            return
        action = dict(fake_bimanual.positions)
        side.get_observation()
        side.send_action(action)
        if side._phase == "reset":
            return
        if dataset is not None:
            dataset.add_frame(action)
        if first and discard_first:
            events["rerecord_episode"] = True
        if not (first and discard_first):
            events["stop_recording"] = True
        first = False

    def create(*_a, **kw):
        ds = Writer(Path(kw["root"]))
        ds.fps, ds.features = _a[1], kw["features"]
        created.append(ds)
        return ds

    class NativeDataset:
        pass

    NativeDataset.create = staticmethod(create)

    class Manager:
        def __init__(self, dataset):
            self.dataset = dataset

        def __enter__(self):
            opened_video.append(self.dataset)

        def __exit__(self, *_):
            self.dataset.finalize()  # idempotent, per VideoEncodingManager.__exit__

    for name, attrs in {
        "lerobot.configs.video": {"RGBEncoderConfig": MagicMock()},
        "lerobot.datasets": {
            "LeRobotDataset": NativeDataset,
            "VideoEncodingManager": Manager,
            "aggregate_pipeline_dataset_features": MagicMock(),
            "create_initial_features": MagicMock(),
        },
        "lerobot.processor": {"make_default_processors": lambda: (None, None, None)},
        "lerobot.robots": {"make_robot_from_config": lambda *_: fake},
        "lerobot.scripts.lerobot_record": {"record_loop": record_loop},
        "lerobot.teleoperators": {"make_teleoperator_from_config": lambda *_: fake},
        "lerobot.utils.constants": {"HF_LEROBOT_CALIBRATION": tmp_path},
        "lerobot.utils.feature_utils": {"combine_feature_dicts": MagicMock()},
        "lerobot.utils.keyboard_input": {"init_keyboard_listener": lambda: (None, events)},
        "lerobot.utils.utils": {"init_logging": MagicMock()},
        "kedalion.hardware.uvc_lock": {
            "lock_camera": lambda *_: LOCK,
            "read_camera": lambda *_: LOCK,
        },
    }.items():
        monkeypatch.setitem(sys.modules, name, SimpleNamespace(**attrs))
    discard_first = stop_before_frame = False

    def run(mode="record", *, discard=False, thermal=False, early=False):
        nonlocal discard_first, stop_before_frame
        discard_first, stop_before_frame = discard, early
        if thermal:
            monkeypatch.setattr(
                driver,
                "_thermal_baseline",
                MagicMock(side_effect=driver.ThermalBaselineRefusal("rising")),
            )
        auth = tmp_path / "auth.json"
        auth.write_text("{}")
        return driver.main(
            [
                mode,
                "--root",
                str(REPO),
                "--session-dir",
                str(session),
                "--session-id",
                "s-1",
                "--supervising-human",
                "fixture",
                "--repo-id",
                "fixture",
                "--dataset-root",
                str(dataset_dir),
                "--task",
                "towel_fold",
                "--episodes",
                "1",
                "--hw-session",
                str(auth),
            ]
        )

    return SimpleNamespace(
        run=run,
        created=created,
        managers=opened_video,
        datasets=loop_datasets,
        session=session,
        dataset_dir=dataset_dir,
    )


@pytest.mark.parametrize("discard", [False, True])
def test_first_buffered_episode_goes_through_save_decode_sidecar_and_admission(cli, discard):
    assert cli.run(discard=discard) == 0
    (ds,) = cli.created
    assert cli.managers == [ds] and ds.finalized
    assert ds.num_episodes == ds.frames == 1
    anchor = json.loads((cli.session / "capture_clock.json").read_bytes())
    assert anchor["session_id"] == "s-1"
    assert anchor["wall_time_ns"] > 0 and anchor["monotonic_ns"] > 0
    timing = [
        json.loads(line) for line in (cli.session / "capture_timing.jsonl").read_text().splitlines()
    ]
    assert [entry["boundary"] for entry in timing] == ["start", "end"] * (1 + int(discard))
    assert all({"user_idle_level", "seconds_since_input"} <= entry.keys() for entry in timing)
    assert timing[-1]["sidecar_write_flush"][0]["slot_index"] == 0
    assert json.loads((ds.root / "meta/info.json").read_bytes())["total_frames"] == 1
    assert len(ds.cleared) == int(discard)
    assert (ds.root / "meta/photometric_lock.json").read_bytes() == (
        cli.session / "photometric_lock.json"
    ).read_bytes()
    raw = (cli.session / "sidecar/episode_000000.jsonl").read_bytes()
    entry = json.loads((cli.session / "gate1_ledger.jsonl").read_bytes())
    assert entry["episode_index"] == 0 and entry["session_id"] == "s-1"
    assert entry["sidecar_sha256"] == sha256_hex(raw)
    meta = json.loads((cli.session / "gate1/episode_000000/meta.json").read_bytes())
    assert (meta["episode_index"], meta["recorded_frames"]) == (0, 1)
    discarded = cli.session / "sidecar/discarded/episode_000000.attempt1.jsonl"
    assert discarded.exists() == discard


def test_refusal_before_first_frame_finalizes_empty_dataset_without_opening_an_episode(cli, capsys):
    assert cli.run(thermal=True) == 0
    (ds,) = cli.created
    assert cli.managers == [ds] and ds.finalized and len(ds) == ds.num_episodes == 0
    assert not cli.datasets and not (cli.session / "gate1_ledger.jsonl").exists()
    assert "'recorded': 0" in capsys.readouterr().out


def test_shadow_records_its_sidecar_with_absent_dataset(cli):
    assert cli.run(mode="shadow") == 0
    assert not cli.created and not cli.managers and cli.datasets == [None]
    assert not cli.dataset_dir.exists() and not (cli.session / "gate1_ledger.jsonl").exists()
    assert (cli.session / "sidecar/episode_000000.jsonl").exists()
    assert (cli.session / "shadow.json").exists()


def test_empty_writer_finalizes_if_startup_refuses_before_video_context(cli, driver, monkeypatch):
    monkeypatch.setattr(driver, "restore_registers", MagicMock(side_effect=ValueError("readback")))
    with pytest.raises(ValueError, match="readback"):
        cli.run()
    (ds,) = cli.created
    assert not cli.managers and not cli.datasets
    assert len(ds) == 0 and ds.finalized


def test_keyboard_stop_before_the_first_frame_keeps_empty_attempt_separate(cli):
    assert cli.run(early=True) == 0
    (ds,) = cli.created
    assert cli.managers == [ds] and ds.finalized and len(ds) == ds.num_episodes == 0
    assert not (cli.session / "gate1_ledger.jsonl").exists()
    assert not (cli.session / "sidecar/episode_000000.jsonl").exists()
    assert (cli.session / "sidecar/discarded/episode_000000.attempt1.jsonl").read_bytes() == b""
