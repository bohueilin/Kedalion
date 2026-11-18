"""Bind prospective D-V replay inputs to records from the recording and rollout drivers."""

import json
from pathlib import Path

import pytest

from kedalion.bringup.supervision import open_session
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.safety.machine import ARMED_GUARDS, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import Event, Owner, State
from kedalion.sim.model import MOTORS


def put(path, row):
    path.parent.mkdir(exist_ok=True, parents=True)
    data = canonical_json_line(row)
    path.write_bytes(data)
    return sha256_hex(data)


class Fixture:
    def __init__(self, base, draft, mode):
        self.directory = base / "sessions"
        self.receipt = base / "receipt.json"
        self.manifest = base / "manifest.json"
        self.mode = mode
        self.prefix = "rollout" if mode == "AUTONOMOUS_SUPERVISED" else "episode"
        self.stem = "rollout_000000" if self.prefix == "rollout" else "20300102T123456"
        self.profile = "AUTONOMOUS" if self.prefix == "rollout" else "TELEOP"
        self.spec = {
            **draft,
            "alignment_rule": "host-end-causal-grid-300hz-v1",
            "segment_rule": "maximal-contiguous-eligible-v1",
            "source_rule": "session-archive-owner-free-space-v1",
            "recording_mode": mode,
            "register_profile": self.profile,
        }
        self.row = {
            "schema_id": "kedalion.replay-residual-freeze.v1",
            "source_commit": "a" * 40,
            "frozen_at_utc": "2030-01-01T00:00:00Z",
            "spec": self.spec,
        }
        self.digest = put(self.receipt, self.row)
        self.index = {"schema_id": "kedalion.replay-study-inputs.v1", "sessions": {}}
        for offset, name in enumerate(("s-dev", "s-held")):
            session = self.directory / name
            start = offset * 1000
            meta = {
                "session_id": name,
                "commissioning": False,
                "started_at_utc": "2030-01-02T10:10:10Z",
                "calibration_hash": "d" * 64,
            }
            meta_hash = put(session / "session_metadata.json", meta)
            buses = {}
            for arm in ("follower_left", "follower_right"):
                buses[arm] = {
                    "rewritten": {},
                    "mismatches": [],
                    "readback": {
                        reg: dict.fromkeys(MOTORS, v)
                        for reg, v in [
                            ("Acceleration", 254),
                            ("Goal_Velocity", 99),
                            ("Torque_Limit", 500),
                        ]
                    },
                }
            reg = f"{self.stem}.json"
            registers = put(session / "registers" / reg, {"mode": self.profile, "buses": buses})
            log = session / "transitions" / f"{self.stem}.jsonl"
            log.parent.mkdir()
            counter = iter(start + v for v in range(0, 100, 10))
            machine = SupervisorMachine(
                log_path=log,
                mono_ns=counter.__next__,
                wall=lambda: "2030-01-02T12:34:56.123456+00:00",
            )
            guards = dict.fromkeys(READY_GUARDS | ARMED_GUARDS, True)
            open_session(machine, State(mode), guards)
            transition_tick = 30 if self.prefix == "rollout" else 20
            machine.fire(Event.ESTOP_PRESSED, Owner.HARDWARE)
            machine.fire(Event.PHYSICAL_RELEASE, Owner.OPERATOR)
            stamps = [transition_tick - 4, transition_tick - 1, transition_tick + 2]
            episode = session / "sidecar" / f"{self.prefix}_000000.jsonl"
            episode.parent.mkdir()
            phase = "rollout" if self.prefix == "rollout" else "record"
            ticks = [
                dict(
                    tick=i,
                    episode_index=0,
                    phase=phase,
                    t_bus_read_start=start + t,
                    t_bus_read_end=start + t + 1,
                    t_send_end=start + t + 2,
                )
                for i, t in enumerate(stamps)
            ]
            episode.write_bytes(b"".join(canonical_json_line(x) for x in ticks))
            self.index["sessions"][name] = {
                "metadata_sha256": meta_hash,
                "registers_sha256": {reg: registers},
                "transitions_sha256": {log.name: sha256_hex(log.read_bytes())},
                "episodes": [
                    {
                        "episode_index": 0,
                        "sidecar_sha256": sha256_hex(episode.read_bytes()),
                        "free_space_ticks": [[0, 2]],
                    }
                ],
            }

    def load(self):
        from kedalion.sim.replay_study_inputs import load_study

        put(self.manifest, self.index)
        return load_study(self.receipt, self.digest, self.manifest, self.directory)

    def update(self, name, file, mutate):
        path = self.directory / name / file
        obj = json.loads(path.read_bytes())
        mutate(obj)
        digest = put(path, obj)
        session = self.index["sessions"][name]
        if file == "session_metadata.json":
            session["metadata_sha256"] = digest
        else:
            session["registers_sha256"][path.name] = digest


@pytest.fixture
def snapshot(tmp_path, residual_draft):
    return Fixture(tmp_path, residual_draft, "TELEOP_RECORD")


@pytest.mark.parametrize("mode", ["TELEOP_RECORD", "SHADOW", "AUTONOMOUS_SUPERVISED"])
def test_reads_real_machine_logs_and_distinguishes_mode_and_transition_ticks(
    tmp_path, residual_draft, mode
):
    fixture = Fixture(tmp_path, residual_draft, mode)
    study = fixture.load()
    assert [s.split for s in study.sessions] == ["development", "held_out"]
    assert [s.session_id for s in study.sessions] == ["s-dev", "s-held"]
    session = study.sessions[1]
    assert session.calibration_hash == "d" * 64
    assert session.started_at_utc == "2030-01-02T10:10:10Z"
    assert session.register_profile["follower_left"]["Goal_Velocity"]["gripper"] == 99
    ep = session.episodes[0]
    assert ep.episode_index == 0
    assert [row["replay_state"] for row in ep.rows] == [mode, "TRANSITION", "E_STOP_ACTIVE"]
    assert ep.free_space_ticks == [[0, 2]]
    assert (
        ep.sidecar_sha256
        == fixture.index["sessions"][session.session_id]["episodes"][0]["sidecar_sha256"]
    )
    assert study.manifest_sha256 == sha256_hex(fixture.manifest.read_bytes())
    assert study.spec.spec_id == fixture.spec["spec_id"]
    assert study.receipt["frozen_at_utc"] == fixture.row["frozen_at_utc"]


@pytest.mark.parametrize(
    ("mutation", "error"),
    [
        ("wrong_digest", "SHA-256"),
        ("spec_rule", "alignment_rule"),
        ("missing_development", "sessions"),
        ("unknown_session", "sessions"),
        ("identity", "session_id"),
        ("pre_freeze_development", "after the freeze"),
        ("missing_start", "started_at_utc"),
        ("late_start", "first ARM"),
        ("unknown_metadata", "digest"),
        ("register_digest", "digest"),
        ("bad_calibration", "calibration_hash"),
        ("profile", "profile"),
        ("register_mismatch", "mismatch"),
        ("missing_motor", "Goal_Velocity"),
        ("boolean_register", "Goal_Velocity"),
        ("profile_drift", "register"),
        ("wrong_mode", "recording mode"),
        ("damaged_log", "transition"),
        ("unlisted_sidecar", "sidecar"),
        ("extra_register", "register"),
        ("no_local_transition", "transition"),
        ("episode_id", "episode_index"),
        ("duplicate_data", "reused"),
        ("sidecar_link", "symlink"),
        ("cross_session_folder", "symlink"),
        ("path_traversal", "register"),
        ("range_bool", "free_space_ticks"),
        ("range_miss", "free_space_ticks"),
        ("duplicate_episode", "episode"),
        ("impossible_time", "transition"),
    ],
)
def test_binding_refusals(snapshot, mutation, error):
    held = snapshot.index["sessions"]["s-held"]
    folder = snapshot.directory / "s-held"
    reg = f"registers/{snapshot.stem}.json"
    side = folder / "sidecar/episode_000000.jsonl"
    tr = folder / "transitions" / f"{snapshot.stem}.jsonl"
    ep = held["episodes"][0]

    def registers(rec):
        return rec["buses"]["follower_left"]["readback"]["Goal_Velocity"]

    if mutation == "wrong_digest":
        snapshot.digest = "0" * 64
    elif mutation in ("spec_rule", "wrong_mode"):
        if mutation == "spec_rule":
            snapshot.spec["alignment_rule"] = "custom timing"
        else:
            snapshot.spec["recording_mode"] = "SHADOW"
        snapshot.digest = put(snapshot.receipt, snapshot.row)
    elif mutation == "missing_development":
        del snapshot.index["sessions"]["s-dev"]
    elif mutation == "unknown_session":
        snapshot.index["sessions"]["other"] = held
    elif mutation == "identity":
        snapshot.update("s-held", "session_metadata.json", lambda m: m.update(session_id="s-dev"))
    elif mutation == "pre_freeze_development":
        snapshot.update(
            "s-dev",
            "session_metadata.json",
            lambda m: m.update(started_at_utc=snapshot.row["frozen_at_utc"]),
        )
    elif mutation == "missing_start":
        snapshot.update("s-held", "session_metadata.json", lambda m: m.pop("started_at_utc"))
    elif mutation == "late_start":
        snapshot.update(
            "s-held",
            "session_metadata.json",
            lambda m: m.update(started_at_utc="2030-01-03T01:00:00Z"),
        )
    elif mutation == "unknown_metadata":
        held["metadata_sha256"] = "0" * 64
    elif mutation == "register_digest":
        held["registers_sha256"][Path(reg).name] = "0" * 64
    elif mutation == "bad_calibration":
        snapshot.update(
            "s-held", "session_metadata.json", lambda m: m.update(calibration_hash=None)
        )
    elif mutation == "profile":
        snapshot.update("s-held", reg, lambda m: m.update(mode="AUTONOMOUS"))
    elif mutation == "register_mismatch":
        snapshot.update(
            "s-held", reg, lambda m: m["buses"]["follower_left"].update(mismatches=["bad"])
        )
    elif mutation == "missing_motor":
        snapshot.update("s-held", reg, lambda m: registers(m).pop("gripper"))
    elif mutation == "boolean_register":
        snapshot.update("s-held", reg, lambda m: registers(m).update(gripper=True))
    elif mutation == "profile_drift":
        snapshot.update("s-held", reg, lambda m: registers(m).update(gripper=98))
    elif mutation == "damaged_log":
        tr.write_bytes(tr.read_bytes().replace(b'"owner":"operator"', b'"owner":"hardware"'))
        held["transitions_sha256"][tr.name] = sha256_hex(tr.read_bytes())
    elif mutation == "unlisted_sidecar":
        side.with_name("episode_000001.jsonl").write_bytes(side.read_bytes())
    elif mutation == "extra_register":
        (folder / reg).with_name("20300103T000001.json").write_bytes((folder / reg).read_bytes())
    elif mutation == "no_local_transition":
        tr.unlink()
    elif mutation == "episode_id" or mutation == "impossible_time":
        rows = [json.loads(line) for line in side.read_bytes().splitlines()]
        if mutation == "episode_id":
            rows[0]["episode_index"] = 1
        else:
            rows[0].update(t_bus_read_start=1, t_bus_read_end=2, t_send_end=3)
        side.write_bytes(b"".join(canonical_json_line(row) for row in rows))
        ep["sidecar_sha256"] = sha256_hex(side.read_bytes())
    elif mutation == "duplicate_data":
        dev = snapshot.directory / "s-dev" / "sidecar" / side.name
        side.write_bytes(dev.read_bytes())
        ep["sidecar_sha256"] = sha256_hex(side.read_bytes())
    elif mutation == "sidecar_link":
        side.unlink()
        side.symlink_to(snapshot.directory / "s-dev" / "sidecar" / side.name)
    elif mutation == "cross_session_folder":
        folder.rename(folder.with_name("elsewhere"))
        folder.symlink_to(folder.with_name("elsewhere"), target_is_directory=True)
    elif mutation == "path_traversal":
        held["registers_sha256"]["../other.json"] = "0" * 64
    elif mutation == "range_bool":
        ep["free_space_ticks"] = [[False, 2]]
    elif mutation == "range_miss":
        ep["free_space_ticks"] = [[0, 5]]
    elif mutation == "duplicate_episode":
        held["episodes"].append(ep)
    with pytest.raises(ValueError, match=error):
        snapshot.load()


def test_accepted_pause_between_two_streaming_reads_breaks_replay(snapshot):
    folder = snapshot.directory / "s-held"
    log = folder / "transitions" / f"{snapshot.stem}.jsonl"
    log.unlink()
    stamps = iter([1000, 1010, 1020, 1030, 1040, 1080])
    machine = SupervisorMachine(
        log_path=log, mono_ns=stamps.__next__, wall=lambda: "2030-01-02T12:34:56+00:00"
    )
    guards = dict.fromkeys(READY_GUARDS, True)
    open_session(machine, State.TELEOP_RECORD, guards)
    machine.fire(Event.CLASS_A_FAULT, Owner.SUPERVISOR)
    machine.fire(Event.ACK, Owner.OPERATOR, guards)
    machine.fire(Event.START_TELEOP, Owner.OPERATOR)
    machine.fire(Event.ESTOP_PRESSED, Owner.HARDWARE)
    session = snapshot.index["sessions"]["s-held"]
    session["transitions_sha256"][log.name] = sha256_hex(log.read_bytes())
    path = folder / "sidecar/episode_000000.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    for row, start in zip(rows, (1011, 1041, 1051), strict=True):
        row.update(t_bus_read_start=start, t_bus_read_end=start + 1, t_send_end=start + 2)
    path.write_bytes(b"".join(canonical_json_line(row) for row in rows))
    session["episodes"][0]["sidecar_sha256"] = sha256_hex(path.read_bytes())
    derived = snapshot.load().sessions[1].episodes[0].rows
    assert [row["replay_state"] for row in derived] == ["TELEOP_RECORD"] * 3
    assert [row.get("replay_restart", False) for row in derived] == [False, True, False]


def test_relabelled_overlapping_episode_cannot_count_twice(snapshot):
    folder = snapshot.directory / "s-held" / "sidecar"
    rows = [
        json.loads(line) for line in (folder / "episode_000000.jsonl").read_bytes().splitlines()
    ]
    data = b"".join(canonical_json_line(row | {"episode_index": 1}) for row in rows)
    (folder / "episode_000001.jsonl").write_bytes(data)
    episodes = snapshot.index["sessions"]["s-held"]["episodes"]
    episodes.append(episodes[0] | {"episode_index": 1, "sidecar_sha256": sha256_hex(data)})
    with pytest.raises(ValueError, match="overlap"):
        snapshot.load()


def test_reusing_a_connection_log_across_session_splits_refuses(snapshot):
    reg = snapshot.stem + ".jsonl"
    folder = snapshot.directory / "s-held"
    data = (snapshot.directory / "s-dev" / "transitions" / reg).read_bytes()
    (folder / "transitions" / reg).write_bytes(data)
    snapshot.index["sessions"]["s-held"]["transitions_sha256"][reg] = sha256_hex(data)
    sidecar = folder / "sidecar/episode_000000.jsonl"
    rows = [json.loads(line) for line in sidecar.read_bytes().splitlines()]
    for row in rows:
        for key in ("t_bus_read_start", "t_bus_read_end", "t_send_end"):
            row[key] -= 1000
        row.update(flags=["EXAMPLE"])
    data = b"".join(canonical_json_line(row) for row in rows)
    sidecar.write_bytes(data)
    snapshot.index["sessions"]["s-held"]["episodes"][0]["sidecar_sha256"] = sha256_hex(data)
    with pytest.raises(ValueError, match="reused.*transition"):
        snapshot.load()


@pytest.mark.parametrize("setting", [None, 0, True, "false"])
def test_free_space_study_requires_owner_declared_noncommissioning_session(snapshot, setting):
    def update(record):
        if setting is None:
            del record["commissioning"]
        else:
            record["commissioning"] = setting

    snapshot.update("s-held", "session_metadata.json", update)
    with pytest.raises(ValueError, match="commissioning"):
        snapshot.load()


def test_discovery_shares_session_inventory_with_annotation_index(snapshot):
    from kedalion.sim.replay_study_inputs import archive_files

    files = archive_files(snapshot.directory, "s-held", "TELEOP_RECORD")
    assert files.metadata == snapshot.directory / "s-held/session_metadata.json"
    assert list(files.registers) == [snapshot.stem + ".json"]
    assert list(files.transitions) == [snapshot.stem + ".jsonl"]
    assert files.sidecars == {0: snapshot.directory / "s-held/sidecar/episode_000000.jsonl"}


@pytest.mark.parametrize(
    ("subdir", "name", "kind"),
    [
        ("sidecar", "episode_0000000.jsonl", "regular"),
        ("sidecar", "episode_00.jsonl", "regular"),
        ("sidecar", "episode_000001.jsonl", "directory"),
        ("registers", "20300102T123455.json", "symlink"),
    ],
)
def test_archive_discovery_refuses_aliases_and_nonregular_entries(snapshot, subdir, name, kind):
    from kedalion.sim.replay_study_inputs import archive_files

    path = snapshot.directory / "s-held" / subdir / name
    if kind == "regular":
        path.touch()
    elif kind == "directory":
        path.mkdir()
    else:
        path.symlink_to(snapshot.directory / "s-dev/registers" / (snapshot.stem + ".json"))
    with pytest.raises(ValueError, match="canonical|regular|symlink"):
        archive_files(snapshot.directory, "s-held", "TELEOP_RECORD")
