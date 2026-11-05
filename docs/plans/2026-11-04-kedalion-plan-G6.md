## G6. Simulation: vendored model, cage checker, replay gate

Scope. This group vendors the Menagerie SO-101 model of record byte for byte (appendix Table 9 "Model of record"), loads it with `mujoco==3.17.0` at the pinned 1/300 s timestep with zero compiler warnings, composes two arms without the attach-conflict trap, maps LeRobot degrees to model radians per physical unit, implements the S9 software cage with `mj_geomDistance` (table plane and the other arm; graded OK / SLOW / HOLD, never an exception), and runs the deterministic Table 9 Deliverable 1 replay gate (`mj_forward` only) over recorded joint series, exposed as `kedalion cage hygiene` and `kedalion cage replay`. Everything this group produces is sim-only evidence (`scope = "SIMULATION_ONLY"` in every report) and never enters the Section 7 results table. No task in G6 moves hardware, opens a serial port, or imports `lerobot`, `serial` or `cv2`. Depends on G1 (repository, `pyproject.toml`, `src/kedalion/cli.py`); Task 6.9 also needs G2 (`canonical_digest`, `scope_payload`) and runs after G3, G4 and G5: its Step 4 edits the last `REGISTRARS` entry, `"kedalion.hardware.ports_cli:add_parser"` (G5 Task 5.14), and its Step 2 output lists the subcommands G2-G5 register. Every command below runs from the repository root (`cd Kedalion`).

**Interfaces added** (all new public names; the brief's names are used unchanged, two signatures are refined as noted):

- `src/kedalion/sim/model.py`: `TIMESTEP_S`, `MOTORS`, `TABLE_GEOM`, `TBD = "TBD-measure"`, `tbd_to_none(value)`, `TbdFloat` (pydantic type that reads `"TBD-measure"` as `None`), `load_config_section(path, section) -> dict` (checks `schema_version: 1`), `ModelCompileWarning`, `file_sha256(path) -> str`, `load_arm(xml_path) -> MjModel`, `bimanual_model(xml_path, base_offset_m, right_yaw_rad=0.0) -> MjModel` (refined: optional yaw of the right base, part of the measured base-to-base transform), `GRIPPER_FULL_SCALE`, `MappingNotIdentified`, `BodyJointMap`, `GripperMap`, `UnitMap`, `JointMapping` (`single`, `bimanual`, `model_joint_names`, `lerobot_keys`, `status`), `load_unit_maps(path) -> dict[str, UnitMap]`, `lerobot_to_model(q_deg, mapping: JointMapping) -> np.ndarray`.
- `src/kedalion/sim/hygiene.py`: `MassAuditSettings`, `ModelSettings.from_yaml(path)`, `MassAudit`, `mass_audit(model, unit, settings) -> MassAudit`, `provenance(model, settings) -> dict`, `hygiene_report(settings) -> dict`.
- `src/kedalion/sim/cage.py`: `CageConfig.from_yaml(path)`, `CageConfig.hold_m(cls)`, `CageConfig.slow_m(cls)`, `CageResult(min_distance_m, violations, response)`, `CageChecker(model, config)` (refined: the brief's `CageChecker(model)` gains the config argument, because thresholds come from `configs/sim/cage.yaml`) with `.check(qpos) -> CageResult`, `.model`, `.data`, `.config`, `.table_id`, `.geom_arm`, `.classes`, `.geom_label(g)`.
- `src/kedalion/sim/replay_gate.py`: `TICKS_PER_TURN`, `limits_from_calibration(calibration, prefix="") -> dict[str, tuple[float, float]]`, `ReplaySettings.from_yaml(path)`, `ReplayLimits` (the brief's `limits` argument: calibration ranges, joint mapping, torque limit, payload), `ReplayReport`, `replay_episode(joints_deg_series, checker, limits) -> ReplayReport`, `summarize(reports) -> dict[str, int]`, `claim_sentence(summary, provenance, mapping_status) -> str`.
- `src/kedalion/sim/cage_cli.py`: `register(subparsers)`, `run_hygiene(args) -> int`, `run_replay(args) -> int`, `UsageError`.
- `src/kedalion/sim/replay_setup.py` (Task 6.11, for G7): `ReplaySetup` (`settings`, `model`, `limits`, `checker`, `calibrations`, `placement`, `inputs`; `violations(frame)`, `cage_response(frame)`) and `build_replay(arms, calibrations, *, sim_config, mapping, base_offset_m=None, right_yaw_rad=None, payload_kg=None) -> ReplaySetup`; `cage_cli._build_replay` delegates to it.
- `tools/vendor_menagerie.py` (stdlib only): `parse_sums(text)`, `main(argv) -> int`.
- Config files: `configs/sim/cage.yaml` (sections `model`, `cage`, `replay`) and `configs/sim/joint_mapping.yaml` (per-unit map).
- Replay input format: JSONL, one JSON object per frame, keys are LeRobot action/observation keys (`shoulder_pan.pos` … for one arm, `left_shoulder_pan.pos` … `right_gripper.pos` for two), values in LeRobot units (degrees; gripper 0–100); other keys are ignored. Converting a LeRobot dataset or a sidecar into this format needs `lerobot` and therefore belongs in `src/kedalion/lerobot_adapters/` (G7), not here.

**Interfaces used from other groups:** G1 `kedalion.cli` (Task 1.2): `build_parser()` calls every `"<module>:<function>"` entry of `REGISTRARS` with the subparsers object, and `main(argv=None) -> int` returns `int(args.func(args))`; Task 6.9 adds the entry `"kedalion.sim.cage_cli:register"`. G2 `kedalion.evidence.canonical.canonical_digest(obj) -> str` and `kedalion.evidence.scope.scope_payload() -> dict`.

**Cross-group notes.** G1: list `MUJOCO_LOG.TXT` in `.gitignore` (MuJoCo writes this file into the working directory when it reports a runtime warning; one appeared in a working directory while the facts for this plan were gathered, computed); the claim-word and local-path boundary scans must skip binary files such as the vendored STL meshes (the vendored `LICENSE`, `README.md`, `CHANGELOG.md` and `so101.xml` contain none of the banned words, computed by grep); `NOTICE` credits Menagerie (Apache-2.0, design 4.6). G7: the Week-0 base-to-base measurement fills `model.right_base_offset_m` / `right_base_yaw_rad`, the kitchen-scale audit fills `model.mass_audit.scale_measured_kg`, Block-1 per-unit identification fills `configs/sim/joint_mapping.yaml` (and sets `status: identified` plus `evidence: <exit record path>`), and `kedalion cage hygiene` output can back an exit record.

**Not in G6** (named so nothing is silently dropped): the base collision primitive (Table 9 hygiene, S9 "own base primitive"; its dimensions are a caliper measurement on the built arm, TBD-measure, so until then the base is invisible to the cage); Deliverable 2 (stepped loop/cage bench, fault injection, 60 s energy hold at three poses); the hashed `mj_saveLastXML` hygiene item; the Phase-2 reachability map (Phase-2 block, D-13); FK-vs-measured kill criterion 1 (Block 1, G7). The S9 thresholds in `configs/sim/cage.yaml` are appendix values whose Table 8a label is experience; they are reviewed with the Table 8e "virtual cage" row at commissioning.

**Facts this section relies on** (labels as required):

| Fact | Label |
|---|---|
| Model of record `so101.xml` at Menagerie commit `3abca2e302625cec9429c49806121ea2855cef81`, SHA-256 `982c02c0…9805`, Apache-2.0, `<option integrator="implicitfast" timestep="0.005" cone="elliptic" impratio="10" iterations="10" ls_iterations="20"/>` | doc-stated: appendix Table 9 "Model of record" |
| Commit date 2026-09-28 and message "Fix SO101 wrist_roll joint range upper limit (#324)" | doc-stated: https://github.com/google-deepmind/mujoco_menagerie/commit/3abca2e302625cec9429c49806121ea2855cef81 |
| The 22 vendored files (17,439,808 bytes) download from `raw.githubusercontent.com` at that commit and match `SHA256SUMS`; `so101.xml` declares 18 meshes; `assets/wrist_roll_follower_so101_gripper_v1.stl` is not referenced | computed: dry run of Task 6.1 on 2026-11-04 |
| Timestep 1/300 s (10 substeps at 30 Hz); keep implicitfast | doc-stated: appendix Table 9 "Pins" |
| `MjSpec.compile()` raises compiler warnings as `UserWarning`, while `MjModel.from_xml_path` only prints them to stderr; the single-arm model compiles with zero warnings | computed: MuJoCo 3.17.0, 2026-11-04 |
| Attaching `so101.xml` into a fresh `MjSpec` keeps the parent's option defaults and warns; copying the child's `integrator, cone, impratio, iterations, ls_iterations` into the parent before each attach and setting the timestep on both gives zero warnings and timestep 1/300 s | computed: MuJoCo 3.17.0, 2026-11-04 |
| `mj_geomDistance(m, d, geom1, geom2, distmax, fromto)` returns `distmax` beyond `distmax`, a negative value when penetrating, and reads geom poses, so kinematics must be recomputed after writing `qpos` | doc-stated: mujoco 3.17.0 wheel `mujoco/include/mujoco/mujoco.h:654-657`; behaviour computed |
| Compiled single-arm mass 0.64545 kg (`mj_getTotalmass`); appendix states 0.644 kg; the 1.444 g difference is the `wrist_camera_pcb` box at default density | computed; appendix value doc-stated: Table 9 "Hygiene checks" |
| LeRobot DEGREES = (raw − mid) · 360 / 4095 with mid = (range_min + range_max) / 2, not clamped; gripper RANGE_0_100 | doc-stated: lerobot v0.6.1 `src/lerobot/motors/motors_bus.py:854-911`; 360°/4095 also appendix Table 1.11 |
| Identity assumption q_model = deg2rad(q_lerobot), b = 0; gripper is linear 0–100 in LeRobot and −10°…+100° in the model; mapping identified per physical unit | doc-stated: appendix Table 9 "Gripper and units" |
| S9 thresholds: links ≥ 15 mm above the table, jaw default z_table − 5 mm, inter-arm ≥ 40 mm, gripper-vs-gripper = (min observed in accepted demos) − 10 mm with a 5 mm floor, halve speed at 2× threshold, HOLD at threshold | doc-stated: appendix Table 8a S9 (thresholds labelled experience there) |
| Rated torque 0.98 N·m at 12 V for `shoulder_lift` / `elbow_flex`, with the task object at the grasp point | doc-stated: appendix Table 9 "Deliverable 1" |
| With both bases facing +x and the right base at y = −0.4 m, positive left pan and negative right pan swing the grippers together: 56 mm apart at ±0.45 rad (SLOW), interpenetrating at ±0.60 rad (HOLD) | computed: Task 6.6 dry run |
| Single-arm gravity torque at the model zero pose: `shoulder_lift` 0.573 N·m bare, 1.047 N·m with 0.150 kg at `gripperframe` | computed: Task 6.7 dry run |
| One bimanual cage check (956 geom pairs) costs about 0.37 ms on the owner's M4 Pro; whether that fits the Table 5 budget for "chunk pop + temporal blending + FK cage + slew clamp" (0.5 ms p50) when used live is unverified (settle with the Week-0/Block-1 per-tick timing benchmark) | computed (cost); unverified (live budget) |
| The table plane sits at z = 0 of the base frame and its rendering-only grid spacing is 0.05 m, both as Menagerie's floor `<geom name="floor" size="0 0 0.05" type="plane">`; the rig's table height under the base is unverified (settle with the Table 9 kill-criterion-1 FK-vs-measured poses) | doc-stated: https://github.com/google-deepmind/mujoco_menagerie/blob/3abca2e302625cec9429c49806121ea2855cef81/robotstudio_so101/scene.xml line 19; unverified for the rig |
| The test poses and margins below were computed on macOS arm64; MuJoCo reproducibility is exact only within one version on one architecture, so the Ubuntu CI result is unverified until the first CI run | doc-stated: appendix Table 9 "Determinism and evidence"; unverified for Ubuntu |

---

### Task 6.1: Vendor the Menagerie SO-101 model with SHA-256 checks

**Files:**
- Create: `tools/vendor_menagerie.py`
- Create: `third_party/menagerie/robotstudio_so101/SHA256SUMS`
- Create: `third_party/menagerie/robotstudio_so101/PROVENANCE.md`
- Create (fetched by the tool): `third_party/menagerie/robotstudio_so101/so101.xml`, `LICENSE`, `README.md`, `CHANGELOG.md`, `assets/*.stl` (18 files)
- Test: `tests/unit/test_vendor_menagerie.py`, `tests/sim/test_vendored_model.py`

**Step 1: Write the failing test for the fetch tool**

Create `tests/unit/test_vendor_menagerie.py`:

```python
"""tools/vendor_menagerie.py writes files only when every SHA-256 matches."""

import hashlib
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "tools" / "vendor_menagerie.py"


def _upstream(tmp_path: Path) -> Path:
    src = tmp_path / "upstream"
    (src / "assets").mkdir(parents=True)
    (src / "a.xml").write_bytes(b"<mujoco/>")
    (src / "assets" / "m.stl").write_bytes(b"solid m")
    return src


def _run(dest: Path, base_url: str) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(TOOL), "--dest", str(dest), "--base-url", base_url]
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def test_tool_writes_files_whose_digests_match(tmp_path):
    src, dest = _upstream(tmp_path), tmp_path / "dest"
    dest.mkdir()
    paths = ("a.xml", "assets/m.stl")
    sums = "".join(f"{hashlib.sha256((src / p).read_bytes()).hexdigest()}  {p}\n" for p in paths)
    (dest / "SHA256SUMS").write_text(sums, encoding="utf-8")
    result = _run(dest, src.as_uri())
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "verified and wrote 2 files"
    assert (dest / "assets" / "m.stl").read_bytes() == b"solid m"


def test_tool_refuses_a_mismatch_and_writes_nothing(tmp_path):
    src, dest = _upstream(tmp_path), tmp_path / "dest"
    dest.mkdir()
    good = hashlib.sha256(b"<mujoco/>").hexdigest()
    (dest / "SHA256SUMS").write_text(f"{good}  a.xml\n{'0' * 64}  assets/m.stl\n", encoding="utf-8")
    result = _run(dest, src.as_uri())
    assert result.returncode == 1
    assert "sha256 mismatch: assets/m.stl" in result.stderr
    assert not (dest / "a.xml").exists()
```

**Step 2: Run it to verify it fails**

Run: `uv run pytest tests/unit/test_vendor_menagerie.py -v`

Expected: FAIL, `2 failed`. The first test reports `assert 2 == 0` with `can't open file '.../tools/vendor_menagerie.py': [Errno 2] No such file or directory`; the second reports `assert 2 == 1`.

**Step 3: Write the tool**

Create `tools/vendor_menagerie.py`:

```python
"""Fetch the pinned Menagerie SO-101 files and verify each SHA-256 (stdlib only).

Run from the repository root:
    python tools/vendor_menagerie.py --dest third_party/menagerie/robotstudio_so101

Every file listed in <dest>/SHA256SUMS is fetched from <base-url>/<path> and its SHA-256 is
compared with the listed value. Nothing is written unless every file matches.
Exit codes: 0 = all files verified and written; 1 = a fetch failed or a digest differed.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

COMMIT = "3abca2e302625cec9429c49806121ea2855cef81"  # Table 9 "Model of record"
DEFAULT_BASE_URL = (
    f"https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/{COMMIT}/robotstudio_so101"
)


def parse_sums(text: str) -> list[tuple[str, str]]:
    """Parse GNU-format lines '<64 hex>  <relative path>'; reject absolute or '..' paths."""
    entries: list[tuple[str, str]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        digest, sep, path = line.partition("  ")
        pure = PurePosixPath(path)
        if not sep or len(digest) != 64 or pure.is_absolute() or ".." in pure.parts:
            raise ValueError(f"bad SHA256SUMS line: {line!r}")
        entries.append((digest, path))
    return entries


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch and verify the vendored Menagerie files.")
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    args = parser.parse_args(argv)
    entries = parse_sums((args.dest / "SHA256SUMS").read_text(encoding="utf-8"))
    fetched: dict[str, bytes] = {}
    for digest, path in entries:
        try:
            with urllib.request.urlopen(f"{args.base_url}/{path}") as response:
                payload = response.read()
        except OSError as exc:
            print(f"fetch failed: {path}: {exc}", file=sys.stderr)
            return 1
        actual = hashlib.sha256(payload).hexdigest()
        if actual != digest:
            print(f"sha256 mismatch: {path}: expected {digest}, got {actual}", file=sys.stderr)
            return 1
        fetched[path] = payload
    for path, payload in fetched.items():
        target = args.dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    print(f"verified and wrote {len(fetched)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

**Step 4: Run it to verify it passes**

Run: `uv run pytest tests/unit/test_vendor_menagerie.py -v`

Expected: PASS, `test_tool_writes_files_whose_digests_match PASSED`, `test_tool_refuses_a_mismatch_and_writes_nothing PASSED`, `2 passed`.

**Step 5: Write the failing test for the vendored tree**

Create `tests/sim/test_vendored_model.py`:

```python
"""The vendored Menagerie tree is byte-identical to the pinned commit (appendix Table 9)."""

import hashlib
import xml.etree.ElementTree as ET
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[2] / "third_party" / "menagerie" / "robotstudio_so101"
SO101_SHA256 = "982c02c027ec0c62d3459d0a6eb00dfb7dc13a451992e72ce99addc71f209805"  # Table 9


def _sums() -> list[tuple[str, str]]:
    lines = (MODEL_DIR / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    return [(digest, path) for digest, path in (line.split("  ", 1) for line in lines if line)]


def test_so101_xml_is_the_table9_model_of_record():
    assert hashlib.sha256((MODEL_DIR / "so101.xml").read_bytes()).hexdigest() == SO101_SHA256


def test_every_listed_file_matches_its_sha256():
    mismatched = [
        path
        for digest, path in _sums()
        if hashlib.sha256((MODEL_DIR / path).read_bytes()).hexdigest() != digest
    ]
    assert mismatched == []


def test_the_tree_holds_exactly_the_listed_files():
    listed = {path for _, path in _sums()} | {"SHA256SUMS", "PROVENANCE.md"}
    present = {
        p.relative_to(MODEL_DIR).as_posix()
        for p in MODEL_DIR.rglob("*")
        if p.is_file() and not p.name.startswith(".")
    }
    assert present == listed


def test_every_mesh_so101_xml_declares_is_vendored():
    root = ET.parse(MODEL_DIR / "so101.xml").getroot()
    meshes = {f"assets/{mesh.get('file')}" for mesh in root.iter("mesh") if mesh.get("file")}
    assert len(meshes) == 18
    assert meshes <= {path for _, path in _sums()}
```

**Step 6: Run it to verify it fails**

Run: `uv run pytest tests/sim/test_vendored_model.py -v`

Expected: FAIL, `4 failed`, each with `FileNotFoundError: [Errno 2] No such file or directory: '.../third_party/menagerie/robotstudio_so101/so101.xml'` (or `.../SHA256SUMS`).

**Step 7: Write the digest list and the provenance note**

Create `third_party/menagerie/robotstudio_so101/SHA256SUMS` (GNU format, two spaces; digests computed from the files at the pinned commit; the `so101.xml` line equals appendix Table 9):

```text
ac7f6205e40f0fb2bc08ff3ff4c5e5092dacf8d78cb03f024ae9aae33738acc4  CHANGELOG.md
c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4  LICENSE
e2344e7c14290bed85c7907247aecb8bf6cb4392e3de0d7c45680efe9bb9b5a9  README.md
8cd2f241037ea377af1191fffe0dd9d9006beea6dcc48543660ed41647072424  assets/base_motor_holder_so101_v1.stl
bb12b7026575e1f70ccc7240051f9d943553bf34e5128537de6cd86fae33924d  assets/base_so101_v2.stl
31242ae6fb59d8b15c66617b88ad8e9bded62d57c35d11c0c43a70d2f4caa95b  assets/motor_holder_so101_base_v1.stl
887f92e6013cb64ea3a1ab8675e92da1e0beacfd5e001f972523540545e08011  assets/motor_holder_so101_wrist_v1.stl
3a92e115d1934d4c45cff808c4eff2ea10361a137a7f89940033a1f8a821b88c  assets/moving_jaw_so101_gripper_part0_v1.stl
d10f6c671d26f62988ec95efee9370a0657b5833b3c5f8aad59fd69a87ef2aee  assets/moving_jaw_so101_gripper_part1_v1.stl
e8a5dc040b98e27453a5b74f9087d1dbca14589cf9a17c4de7868d5ab98413cd  assets/moving_jaw_so101_gripper_v1.stl
785a9dded2f474bc1d869e0d3dae398a3dcd9c0c345640040472210d2861fa9d  assets/moving_jaw_so101_v1.stl
9be900cc2a2bf718102841ef82ef8d2873842427648092c8ed2ca1e2ef4ffa34  assets/rotation_pitch_so101_v1.stl
75ef3781b752e4065891aea855e34dc161a38a549549cd0970cedd07eae6f887  assets/sts3215_03a_no_horn_v1.stl
a37c871fb502483ab96c256baf457d36f2e97afc9205313d9c5ab275ef941cd0  assets/sts3215_03a_v1.stl
d01d1f2de365651dcad9d6669e94ff87ff7652b5bb2d10752a66a456a86dbc71  assets/under_arm_so101_v1.stl
475056e03a17e71919b82fd88ab9a0b898ab50164f2a7943652a6b2941bb2d4f  assets/upper_arm_so101_v1.stl
e197e24005a07d01bbc06a8c42311664eaeda415bf859f68fa247884d0f1a6e9  assets/waveshare_mounting_plate_so101_v2.stl
58c457b33a26d9c9bb337aa351173e7123f84719a93f486541adef6eba57ae21  assets/wrist_roll_follower_so101_camera_mount.stl
370eb470a6ab48b08febcaeb5274d2bcc91246692532ce12c795fb82977def72  assets/wrist_roll_follower_so101_gripper_part0_v1.stl
4b17b410a12d64ec39554abc3e8054d8a97384b2dc4a8d95a5ecb2a93670f5f4  assets/wrist_roll_follower_so101_v1.stl
6c7ec5525b4d8b9e397a30ab4bb0037156a5d5f38a4adf2c7d943d6c56eda5ae  assets/wrist_roll_pitch_so101_v2.stl
982c02c027ec0c62d3459d0a6eb00dfb7dc13a451992e72ce99addc71f209805  so101.xml
```

Create `third_party/menagerie/robotstudio_so101/PROVENANCE.md`:

```markdown
# Provenance: MuJoCo Menagerie `robotstudio_so101` (vendored)

- Upstream: https://github.com/google-deepmind/mujoco_menagerie/tree/3abca2e302625cec9429c49806121ea2855cef81/robotstudio_so101
- Commit: `3abca2e302625cec9429c49806121ea2855cef81`, committed 2026-09-28, "Fix SO101 wrist_roll joint range upper limit (#324)".
- Model of record (appendix Table 9): `so101.xml`, SHA-256 `982c02c027ec0c62d3459d0a6eb00dfb7dc13a451992e72ce99addc71f209805`.
- License: Apache License 2.0, `LICENSE` copied unchanged; attribution in the repository `NOTICE`.
- Files: the 22 paths listed in `SHA256SUMS` (`so101.xml`, `LICENSE`, `README.md`, `CHANGELOG.md` and the 18 meshes that `so101.xml` declares), byte-identical to upstream. `python tools/vendor_menagerie.py --dest third_party/menagerie/robotstudio_so101` re-fetches them and writes nothing if any digest differs; `tests/sim/test_vendored_model.py` re-checks them on every test run.
- Not vendored: `so101.png` (so the image link in `README.md` does not resolve here), `scene.xml`, `scene_box.xml`, and `assets/wrist_roll_follower_so101_gripper_v1.stl` (not referenced by `so101.xml`).
- Modifications: none to any file. When Kedalion compiles the model it sets the timestep to 1/300 s (Table 9 "Pins") and adds a table plane, both in memory on the `MjSpec`.
- Changing the commit is a pin change: Table 9 "Determinism and evidence" requires re-running the whole sim battery, and every sim output records the SHA-256 it ran against.
- Everything computed with this model is sim-only evidence.
```

**Step 8: Fetch and verify the 22 files**

This step reads 22 files (17,439,808 bytes) from `raw.githubusercontent.com` at the pinned commit; it writes only under `third_party/menagerie/robotstudio_so101/`.

Run: `uv run python tools/vendor_menagerie.py --dest third_party/menagerie/robotstudio_so101`

Expected: exit 0 and the single line `verified and wrote 22 files`. Any other output (a `sha256 mismatch:` or `fetch failed:` line, exit 1) means nothing was written; stop and report it, never edit `SHA256SUMS` to match.

**Step 9: Run the tree test to verify it passes**

Run: `uv run pytest tests/sim/test_vendored_model.py -v`

Expected: PASS, the four tests `test_so101_xml_is_the_table9_model_of_record`, `test_every_listed_file_matches_its_sha256`, `test_the_tree_holds_exactly_the_listed_files`, `test_every_mesh_so101_xml_declares_is_vendored` all `PASSED`, `4 passed`.

**Step 10: Commit** (adds about 17.4 MB of binary STL)

```bash
git add tools/vendor_menagerie.py tests/unit/test_vendor_menagerie.py tests/sim/test_vendored_model.py third_party/menagerie/robotstudio_so101
git commit -m "feat(sim): vendor Menagerie robotstudio_so101 at 3abca2e3 with SHA-256 checks"
```

---

### Task 6.2: Load one arm at 1/300 s and fail on any compiler warning

**Files:**
- Create: `src/kedalion/sim/__init__.py`, `src/kedalion/sim/model.py`
- Test: `tests/sim/conftest.py`, `tests/sim/test_load_arm.py`

**Step 1: Write the shared fixtures and the failing test**

Create `tests/sim/conftest.py`:

```python
"""Shared fixtures for the sim tests (sim-only; no hardware, no network)."""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO


@pytest.fixture(scope="session")
def so101_xml() -> Path:
    return REPO / "third_party" / "menagerie" / "robotstudio_so101" / "so101.xml"


@pytest.fixture(scope="session")
def cage_yaml() -> Path:
    return REPO / "configs" / "sim" / "cage.yaml"


@pytest.fixture(scope="session")
def mapping_yaml() -> Path:
    return REPO / "configs" / "sim" / "joint_mapping.yaml"
```

Create `tests/sim/test_load_arm.py`:

```python
"""load_arm: zero compiler warnings, 1/300 s, LeRobot joint names (appendix Table 9). Sim-only."""

import mujoco
import pytest

from kedalion.sim.model import MOTORS, TIMESTEP_S, ModelCompileWarning, load_arm

# MuJoCo 3.17.0 compiles this with exactly one warning ("flex 'f' is not rigid ...").
FLEX_XML = (
    '<mujoco><worldbody><flexcomp name="f" type="grid" count="3 3 1" spacing=".05 .05 .05" '
    'radius=".01" dim="2"/></worldbody></mujoco>'
)


def test_vendored_arm_compiles_with_zero_warnings_at_1_300_s(so101_xml):
    model = load_arm(so101_xml)
    assert model.opt.timestep == pytest.approx(TIMESTEP_S)
    assert model.opt.integrator == mujoco.mjtIntegrator.mjINT_IMPLICITFAST


def test_any_compiler_warning_raises_instead_of_printing(tmp_path):
    xml = tmp_path / "flex.xml"
    xml.write_text(FLEX_XML, encoding="utf-8")
    with pytest.raises(ModelCompileWarning, match="not rigid"):
        load_arm(xml)


def test_joint_names_are_the_lerobot_motor_names_in_qpos_order(so101_xml):
    model = load_arm(so101_xml)
    assert [model.joint(i).name for i in range(model.njnt)] == list(MOTORS)
    assert [int(model.jnt_qposadr[i]) for i in range(model.njnt)] == list(range(len(MOTORS)))


def test_model_zero_pose_has_no_contacts(so101_xml):
    model = load_arm(so101_xml)
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    assert mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "table") >= 0
    assert data.ncon == 0
```

**Step 2: Run it to verify it fails**

Run: `uv run pytest tests/sim/test_load_arm.py -v`

Expected: FAIL at collection, `E   ModuleNotFoundError: No module named 'kedalion.sim'`, `1 error`.

**Step 3: Write the package and the loader**

Create `src/kedalion/sim/__init__.py`:

```python
"""Simulation package. Everything it produces is sim-only evidence (appendix Table 9)."""
```

Create `src/kedalion/sim/model.py`:

```python
"""SO-101 MuJoCo model loading, two-arm composition and the LeRobot-to-model joint map.

Sim-only (appendix Table 9). The vendored XML is never edited: the 1/300 s timestep and the
table plane are set in memory on the MjSpec before compiling.
"""

from __future__ import annotations

import hashlib
import warnings
from pathlib import Path
from typing import Annotated, Any

import mujoco
import yaml
from pydantic import BeforeValidator

TIMESTEP_S = 1.0 / 300.0  # Table 9 "Pins": 1/300 s = 10 substeps at 30 Hz
# LeRobot motor names in qpos order = so101.xml joint names (Table 9 "Model of record").
MOTORS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
TABLE_GEOM = "table"
TBD = "TBD-measure"
_PLANE_GRID_M = 0.05  # rendering-only grid spacing, copied from Menagerie scene.xml's floor plane


def tbd_to_none(value: object) -> object:
    """Config loaders read the literal "TBD-measure" as "not measured yet" (None)."""
    return None if value == TBD else value


TbdFloat = Annotated[float | None, BeforeValidator(tbd_to_none)]


def load_config_section(path: str | Path, section: str) -> dict[str, Any]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if raw.get("schema_version") != 1:
        raise ValueError(f"{path}: unsupported schema_version {raw.get('schema_version')!r}")
    return raw[section]


class ModelCompileWarning(RuntimeError):
    """MuJoCo emitted a compiler warning; Table 9 hygiene requires zero."""


def file_sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _compile(spec: mujoco.MjSpec) -> mujoco.MjModel:
    # MjSpec.compile raises compiler warnings as UserWarning; from_xml_path only prints them.
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        model = spec.compile()
    if caught:
        raise ModelCompileWarning("; ".join(str(w.message) for w in caught))
    return model


def _add_table(spec: mujoco.MjSpec) -> None:
    spec.worldbody.add_geom(
        name=TABLE_GEOM, type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0.0, 0.0, _PLANE_GRID_M]
    )


def load_arm(xml_path: str | Path) -> mujoco.MjModel:
    """One arm plus a table plane at z = 0 of its base frame; timestep 1/300 s."""
    spec = mujoco.MjSpec.from_file(str(Path(xml_path).resolve()))
    spec.option.timestep = TIMESTEP_S
    _add_table(spec)
    return _compile(spec)
```

**Step 4: Run it to verify it passes**

Run: `uv run pytest tests/sim/test_load_arm.py -v`

Expected: PASS, `test_vendored_arm_compiles_with_zero_warnings_at_1_300_s`, `test_any_compiler_warning_raises_instead_of_printing`, `test_joint_names_are_the_lerobot_motor_names_in_qpos_order`, `test_model_zero_pose_has_no_contacts` all `PASSED`, `4 passed`.

**Step 5: Commit**

```bash
git add src/kedalion/sim/__init__.py src/kedalion/sim/model.py tests/sim/conftest.py tests/sim/test_load_arm.py
git commit -m "feat(sim): load the pinned SO-101 at 1/300 s and fail on any compiler warning"
```

---

### Task 6.3: Sim config, mass audit and hygiene report

**Files:**
- Create: `configs/sim/cage.yaml`, `src/kedalion/sim/hygiene.py`
- Test: `tests/sim/test_model_hygiene.py`

**Step 1: Write the failing test**

Create `tests/sim/test_model_hygiene.py`:

```python
"""Mass audit and hygiene report (appendix Table 9 "Hygiene checks"). Sim-only."""

import pytest

from kedalion.sim.hygiene import ModelSettings, hygiene_report, mass_audit
from kedalion.sim.model import load_arm

# Computed on the vendored model: 0.632006 kg of <inertial> masses + camera_mount 0.013444 kg
# (mesh 0.012 + wrist_camera_pcb box 0.001444 at default density). Table 9 states 0.644 kg.
MODEL_TOTAL_KG = 0.64545


def test_tbd_measure_values_load_as_none(cage_yaml):
    settings = ModelSettings.from_yaml(cage_yaml)
    assert settings.right_base_offset_m is None
    assert settings.right_base_yaw_rad is None
    assert settings.mass_audit.scale_measured_kg == {"left": None, "right": None}


def test_mass_audit_reports_the_model_and_waits_for_the_scale(so101_xml, cage_yaml):
    settings = ModelSettings.from_yaml(cage_yaml).mass_audit
    audit = mass_audit(load_arm(so101_xml), "left", settings)
    assert audit.model_total_kg == pytest.approx(MODEL_TOTAL_KG, abs=1e-6)
    assert audit.appendix_model_total_kg == settings.appendix_model_total_kg
    assert audit.scale_measured_kg is None
    assert audit.rerun_gravity_numbers is None


def test_mass_audit_flags_a_deviation_over_the_table9_limit(so101_xml, cage_yaml):
    base = ModelSettings.from_yaml(cage_yaml).mass_audit
    limit = base.max_relative_deviation
    model = load_arm(so101_xml)
    near = base.model_copy(update={"scale_measured_kg": {"left": MODEL_TOTAL_KG / (1 + limit / 2)}})
    far = base.model_copy(update={"scale_measured_kg": {"left": MODEL_TOTAL_KG / (1 + 2 * limit)}})
    assert mass_audit(model, "left", near).rerun_gravity_numbers is False
    assert mass_audit(model, "left", far).rerun_gravity_numbers is True
    assert mass_audit(model, "left", far).relative_deviation == pytest.approx(2 * limit)


def test_hygiene_report_passes_on_the_vendored_model(cage_yaml, repo_root, monkeypatch):
    monkeypatch.chdir(repo_root)  # model.xml in the config is repo-relative
    report = hygiene_report(ModelSettings.from_yaml(cage_yaml))
    assert report["passed"] is True, report["checks"]
    assert report["scope"] == "SIMULATION_ONLY"
    assert report["zero_pose_ncon"] == 0
    assert report["provenance"]["mujoco_version"] == "3.17.0"
    assert report["provenance"]["integrator"] == "mjINT_IMPLICITFAST"
    assert [a["unit"] for a in report["mass_audit"]] == ["left", "right"]
```

**Step 2: Run it to verify it fails**

Run: `uv run pytest tests/sim/test_model_hygiene.py -v`

Expected: FAIL at collection, `E   ModuleNotFoundError: No module named 'kedalion.sim.hygiene'`, `1 error`.

**Step 3: Write the config file**

Create `configs/sim/cage.yaml`. All three sections are written now; Tasks 6.6 and 6.7 read `cage:` and `replay:`. Values marked `TBD-measure` load as `None` and the commands that need them refuse to run until they are measured.

```yaml
# Simulation settings for the replay gate and the software cage (plan section G6).
# Everything computed with this file is sim-only evidence (appendix Table 9).
# Each value cites its source; TBD-measure values come from a Week-0/Block-1 evidence file.
schema_version: 1
model:
  xml: third_party/menagerie/robotstudio_so101/so101.xml
  menagerie_commit: 3abca2e302625cec9429c49806121ea2855cef81  # Table 9 "Model of record"
  xml_sha256: 982c02c027ec0c62d3459d0a6eb00dfb7dc13a451992e72ce99addc71f209805  # Table 9
  right_base_offset_m: TBD-measure  # Table 9 "Deliverable 2": measured base-to-base transform
  right_base_yaw_rad: TBD-measure  # same Week-0 measurement as right_base_offset_m
  mass_audit:
    appendix_model_total_kg: 0.644  # Table 9 "Hygiene checks": model 0.644 kg
    max_relative_deviation: 0.10  # Table 9 "Hygiene checks": > 10 % re-runs every gravity number
    scale_measured_kg:
      left: TBD-measure  # kitchen-scale mass of the built left follower (Table 9; design 3.3)
      right: TBD-measure  # kitchen-scale mass of the built right follower
cage:
  table_geom: table
  link_bodies: [upper_arm, lower_arm, wrist, camera_mount]  # S9: arm, forearm, wrist, camera mount
  jaw_bodies: [gripper, moving_jaw_so101_v1]  # S9 jaw geoms, by so101.xml body name
  table_link_hold_m: 0.015  # Table 8a S9: >= 15 mm above the table
  table_jaw_hold_m: -0.005  # Table 8a S9: jaw default z_table - 5 mm (towel pinch)
  inter_arm_hold_m: 0.040  # Table 8a S9: inter-arm >= 40 mm
  gripper_gripper_floor_m: 0.005  # Table 8a S9: gripper-vs-gripper floor 5 mm
  gripper_gripper_demo_margin_m: 0.010  # Table 8a S9: (min observed in accepted demos) - 10 mm
  gripper_gripper_min_observed_m: TBD-measure  # min gripper_gripper distance, accepted demos
  slow_factor: 2.0  # Table 8a S9: halve speed at 2x threshold, HOLD at threshold
replay:
  rated_torque_nm: 0.98  # Table 9 "Deliverable 1": rated torque of the installed SKU at 12 V
  torque_joints: [shoulder_lift, elbow_flex]  # Table 9 "Deliverable 1"
  grasp_site: gripperframe  # so101.xml site taken as the grasp point (Table 9 "Deliverable 1")
  payload_kg: TBD-measure  # task object on the kitchen scale; S5 caps it at 0.120 / 0.150 kg
```

**Step 4: Write the hygiene module**

Create `src/kedalion/sim/hygiene.py`:

```python
"""Model hygiene report and mass audit (appendix Table 9 "Hygiene checks"). Sim-only."""

from __future__ import annotations

import platform
from pathlib import Path
from typing import Annotated, Any

import mujoco
from pydantic import BaseModel, BeforeValidator, ConfigDict

from kedalion.sim.model import (
    TIMESTEP_S,
    TbdFloat,
    file_sha256,
    load_arm,
    load_config_section,
    tbd_to_none,
)


class MassAuditSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    appendix_model_total_kg: float
    max_relative_deviation: float
    scale_measured_kg: dict[str, TbdFloat]


class ModelSettings(BaseModel):
    """The `model:` section of configs/sim/cage.yaml."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    xml: str
    menagerie_commit: str
    xml_sha256: str
    right_base_offset_m: Annotated[tuple[float, float, float] | None, BeforeValidator(tbd_to_none)]
    right_base_yaw_rad: TbdFloat
    mass_audit: MassAuditSettings

    @classmethod
    def from_yaml(cls, path: str | Path) -> ModelSettings:
        return cls.model_validate(load_config_section(path, "model"))


class MassAudit(BaseModel):
    model_config = ConfigDict(frozen=True)
    unit: str
    model_total_kg: float
    appendix_model_total_kg: float
    scale_measured_kg: float | None
    relative_deviation: float | None  # (model - scale) / scale
    rerun_gravity_numbers: bool | None  # |deviation| > max_relative_deviation (Table 9)


def mass_audit(model: mujoco.MjModel, unit: str, settings: MassAuditSettings) -> MassAudit:
    total = float(mujoco.mj_getTotalmass(model))
    scale = settings.scale_measured_kg.get(unit)
    deviation = None if scale is None else (total - scale) / scale
    return MassAudit(
        unit=unit,
        model_total_kg=total,
        appendix_model_total_kg=settings.appendix_model_total_kg,
        scale_measured_kg=scale,
        relative_deviation=deviation,
        rerun_gravity_numbers=None
        if deviation is None
        else abs(deviation) > settings.max_relative_deviation,
    )


def provenance(model: mujoco.MjModel, settings: ModelSettings) -> dict[str, Any]:
    """Fields Table 9 "Determinism and evidence" requires next to every sim output."""
    mac = platform.mac_ver()[0]
    system = f"macOS {mac}" if mac else f"{platform.system()} {platform.release()}"
    return {
        "mujoco_version": mujoco.__version__,
        "model_xml": settings.xml,
        "xml_sha256": file_sha256(settings.xml),
        "menagerie_commit": settings.menagerie_commit,
        "timestep_s": model.opt.timestep,
        "integrator": mujoco.mjtIntegrator(model.opt.integrator).name,
        "cone": mujoco.mjtCone(model.opt.cone).name,
        "disableflags": int(model.opt.disableflags),
        "enableflags": int(model.opt.enableflags),
        "platform": f"{system} {platform.machine()}",
    }


def hygiene_report(settings: ModelSettings) -> dict[str, Any]:
    """Software-checkable hygiene items for one arm; raises ModelCompileWarning on any warning.

    The kitchen-scale comparison stays None until scale_measured_kg is measured (TBD-measure).
    """
    model = load_arm(settings.xml)
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)  # model zero pose: so101.xml has no keyframes
    units = settings.mass_audit.scale_measured_kg
    audits = [mass_audit(model, unit, settings.mass_audit) for unit in units]
    checks = {
        "xml_sha256_matches": file_sha256(settings.xml) == settings.xml_sha256,
        "zero_compile_warnings": True,  # load_arm raised otherwise
        "timestep_is_pinned": model.opt.timestep == TIMESTEP_S,
        "zero_pose_has_no_contacts": data.ncon == 0,
        "no_mass_deviation_over_limit": not any(a.rerun_gravity_numbers for a in audits),
    }
    return {
        "scope": "SIMULATION_ONLY",
        "passed": all(checks.values()),
        "checks": checks,
        "zero_pose_ncon": int(data.ncon),
        "mass_audit": [a.model_dump(mode="json") for a in audits],
        "provenance": provenance(model, settings),
    }
```

**Step 5: Run it to verify it passes**

Run: `uv run pytest tests/sim/test_model_hygiene.py -v`

Expected: PASS, `test_tbd_measure_values_load_as_none`, `test_mass_audit_reports_the_model_and_waits_for_the_scale`, `test_mass_audit_flags_a_deviation_over_the_table9_limit`, `test_hygiene_report_passes_on_the_vendored_model` all `PASSED`, `4 passed`.

**Step 6: Commit**

```bash
git add configs/sim/cage.yaml src/kedalion/sim/hygiene.py tests/sim/test_model_hygiene.py
git commit -m "feat(sim): sim config, mass audit and model hygiene report"
```

---

### Task 6.4: Compose two arms without attach-conflict warnings

**Files:**
- Modify: `src/kedalion/sim/model.py`
- Test: `tests/sim/test_bimanual.py`

**Step 1: Write the failing test**

Create `tests/sim/test_bimanual.py`:

```python
"""Two-arm composition (appendix Table 9 Deliverable 2 geometry). Sim-only."""

import math

import mujoco
import numpy as np
import pytest

from kedalion.sim.model import MOTORS, TIMESTEP_S, bimanual_model

OFFSET = (0.0, -0.4, 0.0)  # test input only; the rig's base-to-base transform is TBD-measure


@pytest.fixture(scope="module")
def two_arms(so101_xml):
    return bimanual_model(so101_xml, OFFSET)


def test_composition_keeps_1_300_s_and_the_models_own_solver_options(two_arms):
    opt = two_arms.opt
    assert opt.timestep == pytest.approx(TIMESTEP_S)
    assert opt.integrator == mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    assert opt.cone == mujoco.mjtCone.mjCONE_ELLIPTIC
    # so101.xml <option> as quoted in Table 9 "Model of record"
    assert (opt.impratio, opt.iterations, opt.ls_iterations) == (10.0, 10, 20)


def test_joint_names_are_prefixed_left_then_right(two_arms):
    names = [two_arms.joint(i).name for i in range(two_arms.njnt)]
    assert names == [f"left_{m}" for m in MOTORS] + [f"right_{m}" for m in MOTORS]


def test_bases_sit_where_placed_and_the_zero_pose_has_no_contacts(two_arms):
    data = mujoco.MjData(two_arms)
    mujoco.mj_forward(two_arms, data)
    np.testing.assert_allclose(data.body("left_base").xpos, (0.0, 0.0, 0.0))
    np.testing.assert_allclose(data.body("right_base").xpos, OFFSET)
    assert data.ncon == 0
    assert mujoco.mj_getTotalmass(two_arms) == pytest.approx(2 * 0.64545, abs=1e-6)


def test_right_yaw_turns_the_right_base_about_z(so101_xml):
    model = bimanual_model(so101_xml, (0.0, -0.8, 0.0), right_yaw_rad=math.pi / 2)
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    x_axis = data.body("right_base").xmat.reshape(3, 3) @ np.array([1.0, 0.0, 0.0])
    np.testing.assert_allclose(x_axis, (0.0, 1.0, 0.0), atol=1e-12)


def test_offset_needs_three_values(so101_xml):
    with pytest.raises(ValueError, match="3 values"):
        bimanual_model(so101_xml, (0.0, -0.4))


def test_one_simulated_second_raises_no_runtime_warning(two_arms):
    data = mujoco.MjData(two_arms)
    for _ in range(round(1.0 / TIMESTEP_S)):
        mujoco.mj_step(two_arms, data)
    counts = {
        name: data.warning[int(value)].number
        for name, value in mujoco.mjtWarning.__members__.items()
        if name != "mjNWARNING"
    }
    assert set(counts.values()) == {0}, counts
```

**Step 2: Run it to verify it fails**

Run: `uv run pytest tests/sim/test_bimanual.py -v`

Expected: FAIL at collection, `E   ImportError: cannot import name 'bimanual_model' from 'kedalion.sim.model'`, `1 error`.

**Step 3: Implement**

In `src/kedalion/sim/model.py`, replace the import block (from `from __future__ import annotations` through `from pydantic import BeforeValidator`) with:

```python
from __future__ import annotations

import hashlib
import math
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

import mujoco
import yaml
from pydantic import BeforeValidator
```

Append to the end of `src/kedalion/sim/model.py`, after two blank lines:

```python
_ATTACH_OPTION_FIELDS = ("integrator", "cone", "impratio", "iterations", "ls_iterations")


def bimanual_model(
    xml_path: str | Path, base_offset_m: Sequence[float], right_yaw_rad: float = 0.0
) -> mujoco.MjModel:
    """Left arm at the world origin; right arm at base_offset_m, rotated right_yaw_rad about z.

    Names get the prefixes "left_" / "right_". An attach keeps the parent's option values, so
    the child's own solver options are copied into the parent before each attach: this emits no
    attach-conflict warning and keeps so101.xml's options with the 1/300 s timestep.
    """
    offset = [float(v) for v in base_offset_m]
    if len(offset) != 3:
        raise ValueError(f"base_offset_m needs 3 values, got {len(offset)}")
    path = str(Path(xml_path).resolve())
    parent = mujoco.MjSpec()
    _add_table(parent)
    placements = (("left_", [0.0, 0.0, 0.0], 0.0), ("right_", offset, float(right_yaw_rad)))
    for prefix, pos, yaw in placements:
        child = mujoco.MjSpec.from_file(path)  # a fresh child per arm: one spec cannot attach twice
        child.option.timestep = TIMESTEP_S
        for field in _ATTACH_OPTION_FIELDS:
            setattr(parent.option, field, getattr(child.option, field))
        parent.option.timestep = TIMESTEP_S
        quat = [math.cos(yaw / 2.0), 0.0, 0.0, math.sin(yaw / 2.0)]
        frame = parent.worldbody.add_frame(name=f"{prefix}mount", pos=pos, quat=quat)
        parent.attach(child, prefix=prefix, frame=frame)
    return _compile(parent)
```

**Step 4: Run it to verify it passes**

Run: `uv run pytest tests/sim/test_bimanual.py -v`

Expected: PASS, the six tests `test_composition_keeps_1_300_s_and_the_models_own_solver_options`, `test_joint_names_are_prefixed_left_then_right`, `test_bases_sit_where_placed_and_the_zero_pose_has_no_contacts`, `test_right_yaw_turns_the_right_base_about_z`, `test_offset_needs_three_values`, `test_one_simulated_second_raises_no_runtime_warning` all `PASSED`, `6 passed`.

**Step 5: Commit**

```bash
git add src/kedalion/sim/model.py tests/sim/test_bimanual.py
git commit -m "feat(sim): compose two arms without attach-conflict warnings"
```

---

### Task 6.5: Per-unit LeRobot-degrees to model joint map

**Files:**
- Modify: `src/kedalion/sim/model.py`
- Create: `configs/sim/joint_mapping.yaml`
- Test: `tests/sim/test_joint_mapping.py`

**Step 1: Write the failing test**

Create `tests/sim/test_joint_mapping.py`:

```python
"""LeRobot degrees -> model radians, per physical unit (appendix Table 9). Sim-only."""

import math

import numpy as np
import pytest

from kedalion.sim.model import (
    MOTORS,
    BodyJointMap,
    GripperMap,
    JointMapping,
    MappingNotIdentified,
    UnitMap,
    lerobot_to_model,
    load_arm,
    load_unit_maps,
)

IDENTITY = BodyJointMap(scale=1.0, offset_rad=0.0)
JAW = GripperMap(model_rad_at_0=-0.2, model_rad_at_100=1.8)  # test endpoints, not a measurement


def _unit(**joints) -> UnitMap:
    fields = dict.fromkeys(MOTORS[:-1], IDENTITY) | {"gripper": JAW} | joints
    return UnitMap(status="identity-assumption", **fields)


def _frame(prefix: str = "", **values: float) -> dict[str, float]:
    return {f"{prefix}{m}.pos": values.get(m, 0.0) for m in MOTORS}


def test_identity_assumption_is_deg2rad():
    frame = _frame(shoulder_pan=90.0, shoulder_lift=-45.0)
    q = lerobot_to_model(frame, JointMapping.single(_unit()))
    np.testing.assert_allclose(q, [math.pi / 2, -math.pi / 4, 0.0, 0.0, 0.0, -0.2])


def test_scale_and_offset_apply_per_joint():
    unit = _unit(elbow_flex=BodyJointMap(scale=-1.0, offset_rad=0.1))
    q = lerobot_to_model(_frame(elbow_flex=30.0), JointMapping.single(unit))
    assert q[2] == pytest.approx(-math.pi / 6 + 0.1)


def test_gripper_is_affine_between_its_two_endpoints():
    mapping = JointMapping.single(_unit())
    jaw = [lerobot_to_model(_frame(gripper=v), mapping)[5] for v in (0.0, 50.0, 100.0)]
    assert jaw == pytest.approx([-0.2, 0.8, 1.8])


def test_bimanual_order_is_left_then_right():
    mapping = JointMapping.bimanual(_unit(), _unit())
    frame = _frame("left_", shoulder_pan=10.0) | _frame("right_", shoulder_pan=-10.0)
    q = lerobot_to_model(frame, mapping)
    assert q.shape == (12,)
    assert (q[0], q[6]) == pytest.approx((math.radians(10.0), math.radians(-10.0)))
    assert mapping.lerobot_keys()[6] == "right_shoulder_pan.pos"
    assert mapping.status() == {"left": "identity-assumption", "right": "identity-assumption"}


def test_missing_key_is_an_error():
    with pytest.raises(KeyError, match="right_shoulder_pan.pos"):
        lerobot_to_model(_frame("left_"), JointMapping.bimanual(_unit(), _unit()))


def test_tbd_gripper_map_refuses_to_guess():
    unit = _unit(gripper=GripperMap(model_rad_at_0="TBD-measure", model_rad_at_100="TBD-measure"))
    with pytest.raises(MappingNotIdentified, match="gripper"):
        lerobot_to_model(_frame(), JointMapping.single(unit))


def test_committed_map_is_the_labelled_assumption_bounded_by_the_model(mapping_yaml, so101_xml):
    units = load_unit_maps(mapping_yaml)
    assert set(units) == {"left", "right"}
    assert {u.status for u in units.values()} == {"identity-assumption"}
    gripper_range = load_arm(so101_xml).jnt_range[MOTORS.index("gripper")]
    for unit in units.values():
        jaw = (unit.gripper.model_rad_at_0, unit.gripper.model_rad_at_100)
        assert jaw == pytest.approx(tuple(gripper_range), abs=1e-6)
```

**Step 2: Run it to verify it fails**

Run: `uv run pytest tests/sim/test_joint_mapping.py -v`

Expected: FAIL at collection, `E   ImportError: cannot import name 'BodyJointMap' from 'kedalion.sim.model'`, `1 error`.

**Step 3: Implement**

In `src/kedalion/sim/model.py`, replace the import block (from `from __future__ import annotations` through `from pydantic import BeforeValidator`) with:

```python
from __future__ import annotations

import hashlib
import math
import warnings
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Annotated, Any, Literal

import mujoco
import numpy as np
import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict
```

Append to the end of `src/kedalion/sim/model.py`, after two blank lines:

```python
GRIPPER_FULL_SCALE = 100.0  # Table 9 "Gripper and units": LeRobot's gripper is linear 0-100


class MappingNotIdentified(ValueError):
    """A joint-map value is still TBD-measure."""


class BodyJointMap(BaseModel):
    """q_model = scale * deg2rad(q_lerobot) + offset_rad (Table 9 "Gripper and units")."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    scale: float
    offset_rad: float


class GripperMap(BaseModel):
    """Affine jaw map: LeRobot 0 -> model_rad_at_0, LeRobot 100 -> model_rad_at_100."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    model_rad_at_0: TbdFloat
    model_rad_at_100: TbdFloat


class UnitMap(BaseModel):
    """Joint map of one physical follower; Table 9 requires it identified per unit."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    status: Literal["identity-assumption", "identified"]
    evidence: str | None = None
    shoulder_pan: BodyJointMap
    shoulder_lift: BodyJointMap
    elbow_flex: BodyJointMap
    wrist_flex: BodyJointMap
    wrist_roll: BodyJointMap
    gripper: GripperMap


class JointMapping(BaseModel):
    """Ordered (prefix, unit map) pairs; the order is the model's qpos order."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    arms: tuple[tuple[str, UnitMap], ...]

    @classmethod
    def single(cls, unit: UnitMap) -> JointMapping:
        return cls(arms=(("", unit),))

    @classmethod
    def bimanual(cls, left: UnitMap, right: UnitMap) -> JointMapping:
        return cls(arms=(("left_", left), ("right_", right)))

    def model_joint_names(self) -> list[str]:
        return [f"{prefix}{motor}" for prefix, _ in self.arms for motor in MOTORS]

    def lerobot_keys(self) -> list[str]:
        return [f"{name}.pos" for name in self.model_joint_names()]

    def status(self) -> dict[str, str]:
        return {(prefix.rstrip("_") or "single"): unit.status for prefix, unit in self.arms}


def load_unit_maps(path: str | Path) -> dict[str, UnitMap]:
    units = load_config_section(path, "units")
    return {name: UnitMap.model_validate(unit) for name, unit in units.items()}


def lerobot_to_model(q_deg: Mapping[str, float], mapping: JointMapping) -> np.ndarray:
    """LeRobot `.pos` values (degrees; gripper 0-100) -> model qpos (radians) in qpos order."""
    out: list[float] = []
    for prefix, unit in mapping.arms:
        for motor in MOTORS:
            key = f"{prefix}{motor}.pos"
            if key not in q_deg:
                raise KeyError(f"missing LeRobot key {key!r}")
            value = float(q_deg[key])
            joint_map = getattr(unit, motor)
            if isinstance(joint_map, GripperMap):
                lo, hi = joint_map.model_rad_at_0, joint_map.model_rad_at_100
                if lo is None or hi is None:
                    raise MappingNotIdentified(f"{prefix}gripper map is {TBD}")
                out.append(lo + (hi - lo) * value / GRIPPER_FULL_SCALE)
            else:
                out.append(joint_map.scale * math.radians(value) + joint_map.offset_rad)
    return np.asarray(out, dtype=np.float64)
```

**Step 4: Write the committed map**

Create `configs/sim/joint_mapping.yaml`. The gripper endpoints are `so101.xml`'s gripper joint range (`range="-0.174533 1.7453292"`, doc-stated in the vendored file); the test in Step 1 checks them against the compiled model.

```yaml
# Per-unit LeRobot -> so101.xml joint map (appendix Table 9 "Gripper and units"). Sim-only use.
# Body joints: q_model = scale * deg2rad(q_lerobot) + offset_rad.
# Gripper: affine, LeRobot 0 -> model_rad_at_0, LeRobot 100 -> model_rad_at_100.
# status identity-assumption: scale 1 / offset 0 is LeRobot's RobotKinematics assumption (Table 9);
# the gripper endpoints are so101.xml's gripper hinge range (Table 9: -10 deg .. +100 deg), assumed
# to coincide with the calibrated 0..100. Every value is TBD-measure per physical unit: replace it
# with the identified value, set status: identified and evidence: <exit record path>.
schema_version: 1
units:
  left:
    status: identity-assumption
    evidence: null
    shoulder_pan: {scale: 1.0, offset_rad: 0.0}
    shoulder_lift: {scale: 1.0, offset_rad: 0.0}
    elbow_flex: {scale: 1.0, offset_rad: 0.0}
    wrist_flex: {scale: 1.0, offset_rad: 0.0}
    wrist_roll: {scale: 1.0, offset_rad: 0.0}
    gripper: {model_rad_at_0: -0.174533, model_rad_at_100: 1.7453292}
  right:
    status: identity-assumption
    evidence: null
    shoulder_pan: {scale: 1.0, offset_rad: 0.0}
    shoulder_lift: {scale: 1.0, offset_rad: 0.0}
    elbow_flex: {scale: 1.0, offset_rad: 0.0}
    wrist_flex: {scale: 1.0, offset_rad: 0.0}
    wrist_roll: {scale: 1.0, offset_rad: 0.0}
    gripper: {model_rad_at_0: -0.174533, model_rad_at_100: 1.7453292}
```

**Step 5: Run it to verify it passes**

Run: `uv run pytest tests/sim/test_joint_mapping.py -v`

Expected: PASS, the seven tests `test_identity_assumption_is_deg2rad`, `test_scale_and_offset_apply_per_joint`, `test_gripper_is_affine_between_its_two_endpoints`, `test_bimanual_order_is_left_then_right`, `test_missing_key_is_an_error`, `test_tbd_gripper_map_refuses_to_guess`, `test_committed_map_is_the_labelled_assumption_bounded_by_the_model` all `PASSED`, `7 passed`.

**Step 6: Commit**

```bash
git add src/kedalion/sim/model.py configs/sim/joint_mapping.yaml tests/sim/test_joint_mapping.py
git commit -m "feat(sim): per-unit LeRobot-degrees to model joint map"
```

---

### Task 6.6: S9 cage checker with a graded OK / SLOW / HOLD response

The checker classifies every colliding geom by arm prefix and body: `link_bodies` are checked against the table at `table_link_hold_m`, `jaw_bodies` at `table_jaw_hold_m`, and every left-arm geom against every right-arm geom at `inter_arm_hold_m`, or at the gripper-vs-gripper threshold when both geoms are jaw geoms. Until `gripper_gripper_min_observed_m` is measured from accepted demos, the gripper-vs-gripper pairs use the inter-arm threshold, so the S9 exception never applies before its measurement exists. G7 Task 7.46 measures it: the minimum gripper-vs-gripper distance over the Gate 1 PASS episodes with `kedalion.sim.replay_setup.build_replay` (Task 6.11), sealed, recorded (`block1-14-gripper-gap`) and frozen through G7 Task 7.38 with a `config_version` bump of this file. Until that procedure has run, a Task 1 handover that brings the jaws within 40 mm (`inter_arm_hold_m`) is a cage HOLD on the rig, a refused chunk in G7 Task 7.33's screening and a violating frame in the promotion bundle's envelope check (`max_violating_frames: 0`), so such a handover cannot pass Stage A before it. HOLD is returned when any pair is below its threshold; SLOW when any pair is inside its slow band (S9 "halve speed at 2× threshold"; for the negative jaw threshold the band keeps width |threshold|, a design choice labelled experience).

**Files:**
- Create: `src/kedalion/sim/cage.py`
- Test: `tests/sim/test_cage.py`

**Step 1: Write the failing test**

Create `tests/sim/test_cage.py`:

```python
"""Software cage S9 via mj_geomDistance: graded OK / SLOW / HOLD (appendix Table 8a). Sim-only."""

import numpy as np
import pytest

from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.model import bimanual_model, load_arm

DIVE = np.array([0.0, 1.7, 0.0, 1.6, 0.0, 0.0])  # computed: fixed jaw 80 mm below the table plane


@pytest.fixture(scope="module")
def cage_config(cage_yaml):
    return CageConfig.from_yaml(cage_yaml)


@pytest.fixture(scope="module")
def one_arm(so101_xml, cage_config):
    return CageChecker(load_arm(so101_xml), cage_config)


@pytest.fixture(scope="module")
def two_arms(so101_xml, cage_config):
    return CageChecker(bimanual_model(so101_xml, (0.0, -0.4, 0.0)), cage_config)


def _pan(rad: float) -> np.ndarray:
    """+pan on the left arm and -pan on the right swing the grippers together (computed)."""
    q = np.zeros(12)
    q[0], q[6] = rad, -rad
    return q


def test_slow_band_is_twice_the_threshold_and_jaw_band_stays_open(cage_config):
    assert cage_config.slow_m("table_link") == pytest.approx(2 * cage_config.table_link_hold_m)
    assert cage_config.slow_m("table_jaw") > cage_config.hold_m("table_jaw")


def test_gripper_gripper_uses_inter_arm_rule_until_demos_are_measured(cage_config):
    assert cage_config.gripper_gripper_min_observed_m is None
    assert cage_config.hold_m("gripper_gripper") == cage_config.inter_arm_hold_m
    margin, floor = cage_config.gripper_gripper_demo_margin_m, cage_config.gripper_gripper_floor_m
    measured = cage_config.model_copy(update={"gripper_gripper_min_observed_m": 4 * margin})
    assert measured.hold_m("gripper_gripper") == pytest.approx(3 * margin)
    tight = cage_config.model_copy(update={"gripper_gripper_min_observed_m": margin + floor / 2})
    assert tight.hold_m("gripper_gripper") == floor


def test_model_zero_pose_is_ok(one_arm):
    result = one_arm.check(np.zeros(6))
    assert (result.response, result.violations) == ("OK", [])
    assert set(result.min_distance_m) == {"table_link", "table_jaw"}


def test_link_inside_the_slow_band_is_slow_not_hold(one_arm, cage_config):
    q = np.radians([0.0, 20.0, 60.0, -60.0, 0.0, 0.0])  # computed: link 24.5 mm, jaw 11.4 mm up
    result = one_arm.check(q)
    assert (result.response, result.violations) == ("SLOW", [])
    distance = result.min_distance_m["table_link"]
    assert cage_config.hold_m("table_link") <= distance < cage_config.slow_m("table_link")


def test_gripper_driven_into_the_table_is_hold(one_arm):
    result = one_arm.check(DIVE)
    assert result.response == "HOLD"
    assert "table_jaw:fixed_jaw_box1|table" in result.violations
    assert result.min_distance_m["table_jaw"] < 0


def test_every_check_recomputes_the_kinematics(one_arm):
    assert one_arm.check(DIVE).response == "HOLD"
    assert one_arm.check(np.zeros(6)).response == "OK"


def test_wrong_qpos_length_is_rejected(one_arm):
    with pytest.raises(ValueError, match="qpos shape"):
        one_arm.check(np.zeros(12))


def test_two_arms_add_the_inter_arm_classes(two_arms):
    assert two_arms.classes == ("table_link", "table_jaw", "inter_arm", "gripper_gripper")
    assert two_arms.check(np.zeros(12)).response == "OK"


def test_arms_swung_together_go_slow_then_hold(two_arms, cage_config):
    slow = two_arms.check(_pan(0.45))  # computed: 56 mm between the arms
    assert (slow.response, slow.violations) == ("SLOW", [])
    hold = two_arms.check(_pan(0.60))  # computed: the fixed jaws interpenetrate
    assert hold.response == "HOLD"
    assert any(v.startswith("gripper_gripper:") for v in hold.violations)
    assert hold.min_distance_m["gripper_gripper"] < cage_config.hold_m("gripper_gripper")
```

**Step 2: Run it to verify it fails**

Run: `uv run pytest tests/sim/test_cage.py -v`

Expected: FAIL at collection, `E   ModuleNotFoundError: No module named 'kedalion.sim.cage'`, `1 error`.

**Step 3: Implement**

Create `src/kedalion/sim/cage.py`:

```python
"""Software cage on the pinned MJCF via mj_geomDistance (appendix Table 8a S9).

Graded response, never an exception: HOLD below a class threshold, SLOW inside the slow band.
The checker is a kinematic computation; reports the replay gate writes with it are sim-only.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import mujoco
import numpy as np
from pydantic import BaseModel, ConfigDict

from kedalion.sim.model import TbdFloat, load_config_section

CageClass = Literal["table_link", "table_jaw", "inter_arm", "gripper_gripper"]
Response = Literal["OK", "SLOW", "HOLD"]


class CageConfig(BaseModel):
    """The `cage:` section of configs/sim/cage.yaml."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    table_geom: str
    link_bodies: tuple[str, ...]
    jaw_bodies: tuple[str, ...]
    table_link_hold_m: float
    table_jaw_hold_m: float
    inter_arm_hold_m: float
    gripper_gripper_floor_m: float
    gripper_gripper_demo_margin_m: float
    gripper_gripper_min_observed_m: TbdFloat
    slow_factor: float

    @classmethod
    def from_yaml(cls, path: str | Path) -> CageConfig:
        return cls.model_validate(load_config_section(path, "cage"))

    def hold_m(self, cls: CageClass) -> float:
        if cls == "gripper_gripper":
            if self.gripper_gripper_min_observed_m is None:
                # S9's gripper exception is not measured yet: the inter-arm rule applies
                return self.inter_arm_hold_m
            observed = self.gripper_gripper_min_observed_m - self.gripper_gripper_demo_margin_m
            return max(self.gripper_gripper_floor_m, observed)
        return {
            "table_link": self.table_link_hold_m,
            "table_jaw": self.table_jaw_hold_m,
            "inter_arm": self.inter_arm_hold_m,
        }[cls]

    def slow_m(self, cls: CageClass) -> float:
        """S9 "halve speed at 2x threshold"; a negative threshold keeps a band of width |h|."""
        hold = self.hold_m(cls)
        return hold + (self.slow_factor - 1.0) * abs(hold)


@dataclass(frozen=True)
class CageResult:
    """min_distance_m per class is capped at the widest slow-band edge (the distmax queried)."""

    min_distance_m: dict[str, float]
    violations: list[str]
    response: Response


def _arm_of(body_name: str) -> tuple[str, str]:
    for prefix in ("left_", "right_"):
        if body_name.startswith(prefix):
            return prefix[:-1], body_name[len(prefix) :]
    return "single", body_name


class CageChecker:
    """check(qpos) writes qpos, zeroes qvel, runs mj_forward, then queries every cage pair."""

    def __init__(self, model: mujoco.MjModel, config: CageConfig) -> None:
        self.model = model
        self.config = config
        self.data = mujoco.MjData(model)
        self.table_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, config.table_geom)
        if self.table_id < 0:
            raise ValueError(f"model has no geom named {config.table_geom!r}")
        self.geom_arm: dict[int, str] = {}
        links: dict[str, list[int]] = {}
        jaws: dict[str, list[int]] = {}
        for g in range(model.ngeom):
            if g == self.table_id or not (model.geom_contype[g] or model.geom_conaffinity[g]):
                continue
            arm, body = _arm_of(model.body(model.geom_bodyid[g]).name)
            self.geom_arm[g] = arm
            if body in config.link_bodies:
                links.setdefault(arm, []).append(g)
            if body in config.jaw_bodies:
                jaws.setdefault(arm, []).append(g)
        pairs: list[tuple[CageClass, int, int]] = []
        for arm in sorted(set(self.geom_arm.values())):
            pairs += [("table_link", g, self.table_id) for g in links.get(arm, [])]
            pairs += [("table_jaw", g, self.table_id) for g in jaws.get(arm, [])]
        left = [g for g, arm in self.geom_arm.items() if arm == "left"]
        right = [g for g, arm in self.geom_arm.items() if arm == "right"]
        jaw_ids = set(jaws.get("left", [])) | set(jaws.get("right", []))
        for a in left:
            for b in right:
                both = a in jaw_ids and b in jaw_ids
                pairs.append(("gripper_gripper" if both else "inter_arm", a, b))
        self._pairs = pairs
        self.classes: tuple[CageClass, ...] = tuple(dict.fromkeys(cls for cls, _, _ in pairs))
        self._hold = {cls: config.hold_m(cls) for cls in self.classes}
        self._slow = {cls: config.slow_m(cls) for cls in self.classes}
        self._distmax = max(self._slow.values())

    def geom_label(self, g: int) -> str:
        name = self.model.geom(g).name
        return name or f"{self.model.body(self.model.geom_bodyid[g]).name}#{g}"

    def check(self, qpos: np.ndarray) -> CageResult:
        q = np.asarray(qpos, dtype=np.float64)
        if q.shape != (self.model.nq,):
            raise ValueError(f"qpos shape {q.shape} != ({self.model.nq},)")
        m, d = self.model, self.data
        d.qpos[:] = q
        d.qvel[:] = 0.0
        mujoco.mj_forward(m, d)  # mj_geomDistance reads geom poses: stale without this
        mins = dict.fromkeys(self.classes, self._distmax)
        violations: list[str] = []
        slow = False
        for cls, a, b in self._pairs:
            dist = mujoco.mj_geomDistance(m, d, a, b, self._distmax, None)
            mins[cls] = min(mins[cls], dist)
            if dist < self._hold[cls]:
                violations.append(f"{cls}:{self.geom_label(a)}|{self.geom_label(b)}")
            elif dist < self._slow[cls]:
                slow = True
        response: Response = "HOLD" if violations else ("SLOW" if slow else "OK")
        return CageResult(min_distance_m=mins, violations=sorted(violations), response=response)
```

**Step 4: Run it to verify it passes**

Run: `uv run pytest tests/sim/test_cage.py -v`

Expected: PASS, the nine tests `test_slow_band_is_twice_the_threshold_and_jaw_band_stays_open`, `test_gripper_gripper_uses_inter_arm_rule_until_demos_are_measured`, `test_model_zero_pose_is_ok`, `test_link_inside_the_slow_band_is_slow_not_hold`, `test_gripper_driven_into_the_table_is_hold`, `test_every_check_recomputes_the_kinematics`, `test_wrong_qpos_length_is_rejected`, `test_two_arms_add_the_inter_arm_classes`, `test_arms_swung_together_go_slow_then_hold` all `PASSED`, `9 passed`.

**Step 5: Commit**

```bash
git add src/kedalion/sim/cage.py tests/sim/test_cage.py
git commit -m "feat(sim): S9 cage checker with graded OK/SLOW/HOLD response"
```

---

### Task 6.7: Deterministic replay gate over a recorded joint series

Per frame, in this order: LeRobot value inside the recorded calibration range (`calib_range:<key>`); mapped value inside the model joint range (`model_range:<joint>`); the cage (`cage:<class>`); MuJoCo contacts after `mj_forward`, classed `table`, `arm_arm` or `self` (`filterparent` stays on, so adjacent links are covered by the range checks, Table 9 Deliverable 1); gravity torque at qvel = 0 plus the payload held at each arm's `gripperframe` against the rated torque (`gravity_torque:<joint>`). A frame counts once per reason.

**Files:**
- Modify: `tests/sim/conftest.py`
- Create: `src/kedalion/sim/replay_gate.py`
- Test: `tests/sim/test_replay_gate.py`

**Step 1: Write the failing test for the calibration-derived limits and the replay settings**

Calibration degrees follow lerobot's normalization, an inverted range is rejected, the payload stays `TBD-measure` until the object is weighed, and the limits must cover exactly the mapping keys.

Append to the end of `tests/sim/conftest.py`, after two blank lines:

```python
@pytest.fixture
def full_turn_calibration() -> dict[str, dict[str, int]]:
    """Test calibration in LeRobot's JSON shape; every motor spans the whole encoder (0..4095)."""
    motors = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
    return {
        motor: {"id": i + 1, "drive_mode": 0, "homing_offset": 0, "range_min": 0, "range_max": 4095}
        for i, motor in enumerate(motors)
    }
```

Create `tests/sim/test_replay_gate.py`:

```python
"""Replay gate: k of N frames violating, per reason (appendix Table 9 Deliverable 1). Sim-only."""

import pytest

from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.model import MOTORS, JointMapping, load_arm, load_unit_maps
from kedalion.sim.replay_gate import (
    ReplayLimits,
    ReplaySettings,
    limits_from_calibration,
)

DIVE = {"shoulder_lift": 97.4, "wrist_flex": 91.67}  # = (1.7, 1.6) rad: jaw below the table


def _frame(**deg: float) -> dict[str, float]:
    return {f"{m}.pos": deg.get(m, 0.0) for m in MOTORS}


@pytest.fixture(scope="module")
def checker(so101_xml, cage_yaml):
    return CageChecker(load_arm(so101_xml), CageConfig.from_yaml(cage_yaml))


@pytest.fixture
def make_limits(mapping_yaml, cage_yaml, full_turn_calibration):
    unit = load_unit_maps(mapping_yaml)["left"]
    settings = ReplaySettings.from_yaml(cage_yaml)

    def make(payload_kg: float = 0.0, calibration=None, prefix: str = "") -> ReplayLimits:
        return ReplayLimits(
            joint_mapping=JointMapping.single(unit),
            calib_range=limits_from_calibration(calibration or full_turn_calibration, prefix),
            rated_torque_nm=settings.rated_torque_nm,
            torque_joints=settings.torque_joints,
            grasp_site=settings.grasp_site,
            payload_kg=payload_kg,
        )

    return make


def test_calibration_degrees_follow_lerobot_normalization(full_turn_calibration):
    calibration = full_turn_calibration | {"shoulder_pan": {"range_min": 1000, "range_max": 3000}}
    limits = limits_from_calibration(calibration, prefix="left_")
    half = 1000 * 360 / 4095  # (raw - mid) * 360 / 4095 at raw = range_max
    assert limits["left_shoulder_pan.pos"] == pytest.approx((-half, half))
    assert limits["left_wrist_roll.pos"] == pytest.approx((-180.0, 180.0))
    assert limits["left_gripper.pos"] == (0.0, 100.0)


def test_inverted_calibration_range_is_rejected(full_turn_calibration):
    calibration = full_turn_calibration | {"elbow_flex": {"range_min": 3000, "range_max": 1000}}
    with pytest.raises(ValueError, match="elbow_flex: range_max"):
        limits_from_calibration(calibration)


def test_payload_is_tbd_until_the_object_is_weighed(cage_yaml):
    assert ReplaySettings.from_yaml(cage_yaml).payload_kg is None


def test_limits_must_cover_exactly_the_mapping_keys(make_limits):
    with pytest.raises(ValueError, match="calib_range keys"):
        make_limits(prefix="left_")  # a single-arm mapping uses unprefixed keys
```

**Step 2: Run it to verify it fails**

```bash
uv run pytest tests/sim/test_replay_gate.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.sim.replay_gate'` and the summary line `1 error`.

**Step 3: Implement the calibration-derived limits and the replay settings**

Create `src/kedalion/sim/replay_gate.py`:

```python
"""Deterministic replay gate over a recorded joint series (appendix Table 9, Deliverable 1).

mj_forward only, no stochastic component, seeds not applicable; every report is sim-only.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, model_validator

from kedalion.sim.model import (
    GRIPPER_FULL_SCALE,
    MOTORS,
    JointMapping,
    TbdFloat,
    load_config_section,
)

# Table 1.11 "0.088 deg (360 deg/4095)"; LeRobot's DEGREES normalization divides by 4095.
TICKS_PER_TURN = 4095


def limits_from_calibration(
    calibration: Mapping[str, Mapping[str, int]], prefix: str = ""
) -> dict[str, tuple[float, float]]:
    """LeRobot calibration JSON -> per-key range in LeRobot units.

    Body joints: DEGREES = (raw - mid) * 360 / 4095, mid = (range_min + range_max) / 2
    (lerobot v0.6.1 motors_bus.py, _normalize). Gripper: linear 0-100 (Table 9).
    """
    limits: dict[str, tuple[float, float]] = {}
    for motor in MOTORS:
        lo, hi = int(calibration[motor]["range_min"]), int(calibration[motor]["range_max"])
        if hi <= lo:
            raise ValueError(f"{prefix}{motor}: range_max {hi} <= range_min {lo}")
        if motor == "gripper":
            limits[f"{prefix}{motor}.pos"] = (0.0, GRIPPER_FULL_SCALE)
        else:
            half = (hi - lo) / 2.0 * 360.0 / TICKS_PER_TURN
            limits[f"{prefix}{motor}.pos"] = (-half, half)
    return limits


class ReplaySettings(BaseModel):
    """The `replay:` section of configs/sim/cage.yaml."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    rated_torque_nm: float
    torque_joints: tuple[str, ...]
    grasp_site: str
    payload_kg: TbdFloat

    @classmethod
    def from_yaml(cls, path: str | Path) -> ReplaySettings:
        return cls.model_validate(load_config_section(path, "replay"))


class ReplayLimits(BaseModel):
    """Everything a frame is compared against, apart from the cage thresholds."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    joint_mapping: JointMapping
    calib_range: dict[str, tuple[float, float]]
    rated_torque_nm: float
    torque_joints: tuple[str, ...]
    grasp_site: str
    payload_kg: float

    @model_validator(mode="after")
    def _keys_match(self) -> ReplayLimits:
        expected = set(self.joint_mapping.lerobot_keys())
        if set(self.calib_range) != expected:
            raise ValueError(f"calib_range keys {sorted(self.calib_range)} != {sorted(expected)}")
        return self
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/sim/test_replay_gate.py -v
```

Expected: PASS, summary line `4 passed`.

```bash
uv run ruff check src/kedalion/sim/replay_gate.py tests/sim/conftest.py tests/sim/test_replay_gate.py
uv run ruff format --check src/kedalion/sim/replay_gate.py tests/sim/conftest.py tests/sim/test_replay_gate.py
```

Expected: `All checks passed!` and `3 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/sim/replay_gate.py tests/sim/conftest.py tests/sim/test_replay_gate.py
git commit -m "feat(sim): replay limits from the recorded calibration"
```

**Step 6: Write the failing test for the replay over a joint series**

k of N frames violating, per reason, with the first violating frame; every check in the order above, including the gravity torque of a weighed payload, and a deterministic report.

In `tests/sim/test_replay_gate.py`, replace these lines:

```python
from kedalion.sim.replay_gate import (
    ReplayLimits,
    ReplaySettings,
    limits_from_calibration,
)
```

with:

```python
from kedalion.sim.replay_gate import (
    ReplayLimits,
    ReplaySettings,
    limits_from_calibration,
    replay_episode,
)
```

Append to the end of `tests/sim/test_replay_gate.py`:

```python
def test_clean_episode_has_zero_violating_frames(checker, make_limits):
    frames = [_frame(), _frame(shoulder_pan=10.0), _frame(shoulder_pan=20.0)]
    report = replay_episode(frames, checker, make_limits())
    assert (report.n_frames, report.k_violating, report.first_violation_frame) == (3, 0, None)
    assert report.scope == "SIMULATION_ONLY"
    assert report.responses == {"OK": 3}
    assert report.mapping_status == {"single": "identity-assumption"}


def test_violations_count_per_reason_with_the_first_frame(checker, make_limits):
    frames = [_frame(), _frame(**DIVE), _frame(**DIVE), _frame()]
    report = replay_episode(frames, checker, make_limits())
    assert (report.k_violating, report.first_violation_frame) == (2, 1)
    assert report.by_reason["cage:table_jaw"] == 2
    assert report.by_reason["contact:table"] == 2
    assert report.frames_by_family["cage"] == 2
    assert report.responses == {"HOLD": 2, "OK": 2}


def test_frame_outside_the_recorded_calibration_range(checker, make_limits, full_turn_calibration):
    narrow = full_turn_calibration | {"shoulder_pan": {"range_min": 1500, "range_max": 2595}}
    report = replay_episode([_frame(shoulder_pan=60.0)], checker, make_limits(calibration=narrow))
    assert report.by_reason == {"calib_range:shoulder_pan.pos": 1}  # range is +/-48.1 deg


def test_frame_inside_calibration_but_outside_the_model_range(checker, make_limits):
    report = replay_episode([_frame(wrist_roll=170.0)], checker, make_limits())
    assert report.by_reason == {"model_range:wrist_roll": 1}  # so101.xml wrist_roll max 162.79 deg


def test_payload_at_the_grasp_point_adds_gravity_torque(checker, make_limits, cage_yaml):
    rated = ReplaySettings.from_yaml(cage_yaml).rated_torque_nm
    bare = replay_episode([_frame()], checker, make_limits(payload_kg=0.0))
    loaded = replay_episode([_frame()], checker, make_limits(payload_kg=0.150))  # S5 cap as input
    assert bare.by_reason == {}
    assert bare.max_abs_torque_nm["shoulder_lift"] < rated
    assert loaded.max_abs_torque_nm["shoulder_lift"] > rated
    assert loaded.by_reason == {"gravity_torque:shoulder_lift": 1}


def test_replay_is_deterministic(checker, make_limits):
    frames = [_frame(), _frame(**DIVE), _frame(shoulder_pan=20.0)]
    first = replay_episode(frames, checker, make_limits()).model_dump_json()
    assert replay_episode(frames, checker, make_limits()).model_dump_json() == first
```

**Step 7: Run it to verify it fails**

```bash
uv run pytest tests/sim/test_replay_gate.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'replay_episode' from 'kedalion.sim.replay_gate'` and the summary line `1 error`.

**Step 8: Implement the replay over a joint series**

In `src/kedalion/sim/replay_gate.py`, replace these lines:

```python
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, model_validator

from kedalion.sim.model import (
    GRIPPER_FULL_SCALE,
    MOTORS,
    JointMapping,
    TbdFloat,
    load_config_section,
)
```

with:

```python
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal

import mujoco
import numpy as np
from pydantic import BaseModel, ConfigDict, model_validator

from kedalion.sim.cage import CageChecker
from kedalion.sim.model import (
    GRIPPER_FULL_SCALE,
    MOTORS,
    JointMapping,
    TbdFloat,
    lerobot_to_model,
    load_config_section,
)
```

Append to the end of `src/kedalion/sim/replay_gate.py`:

```python
class ReplayReport(BaseModel):
    """k of N frames violating, per reason.

    Reasons: calib_range:<key>, model_range:<joint>, cage:<class>,
    contact:<self|arm_arm|table>, gravity_torque:<joint>. A frame counts once per reason and
    once per family (the part before the colon) in frames_by_family.
    """

    model_config = ConfigDict(frozen=True)
    scope: Literal["SIMULATION_ONLY"] = "SIMULATION_ONLY"
    n_frames: int
    k_violating: int
    first_violation_frame: int | None
    by_reason: dict[str, int]
    frames_by_family: dict[str, int]
    responses: dict[str, int]
    min_distance_m: dict[str, float]
    max_abs_torque_nm: dict[str, float]
    mapping_status: dict[str, str]


def _contact_kind(checker: CageChecker, g1: int, g2: int) -> str:
    if checker.table_id in (g1, g2):
        return "table"
    if checker.geom_arm.get(g1) != checker.geom_arm.get(g2):
        return "arm_arm"
    return "self"


class _EpisodeScan:
    """Per-episode accumulators; frame() returns the violation reasons of one frame."""

    def __init__(self, checker: CageChecker, limits: ReplayLimits) -> None:
        model = checker.model
        self.names = limits.joint_mapping.model_joint_names()
        model_names = [model.joint(i).name for i in range(model.njnt)]
        if model_names != self.names:
            raise ValueError(f"model joints {model_names} != mapping joints {self.names}")
        prefixes = [prefix for prefix, _ in limits.joint_mapping.arms]
        self.checker, self.limits = checker, limits
        self.torque_dofs = {
            f"{p}{j}": int(model.jnt_dofadr[model.joint(f"{p}{j}").id])
            for p in prefixes
            for j in limits.torque_joints
        }
        self.site_ids = [model.site(f"{p}{limits.grasp_site}").id for p in prefixes]
        self.payload_force = limits.payload_kg * -model.opt.gravity  # held at each grasp point
        self.jac = np.zeros((3, model.nv))
        self.responses: Counter[str] = Counter()
        self.min_dist: dict[str, float] = {}
        self.max_torque = dict.fromkeys(self.torque_dofs, 0.0)

    def frame(self, frame: Mapping[str, float]) -> set[str]:
        model, data, limits = self.checker.model, self.checker.data, self.limits
        reasons = {
            f"calib_range:{key}"
            for key, (lo, hi) in limits.calib_range.items()
            if not lo <= float(frame[key]) <= hi
        }
        qpos = lerobot_to_model(frame, limits.joint_mapping)
        for i, name in enumerate(self.names):
            if not model.jnt_range[i][0] <= qpos[i] <= model.jnt_range[i][1]:
                reasons.add(f"model_range:{name}")
        result = self.checker.check(qpos)  # qvel = 0 + mj_forward: qfrc_bias is gravity torque
        self.responses[result.response] += 1
        for cls, dist in result.min_distance_m.items():
            self.min_dist[cls] = min(self.min_dist.get(cls, dist), dist)
        reasons.update(f"cage:{v.split(':', 1)[0]}" for v in result.violations)
        for c in range(data.ncon):
            g1, g2 = int(data.contact.geom1[c]), int(data.contact.geom2[c])
            reasons.add(f"contact:{_contact_kind(self.checker, g1, g2)}")
        torque = data.qfrc_bias.copy()
        for site_id in self.site_ids:
            mujoco.mj_jacSite(model, data, self.jac, None, site_id)
            torque += self.jac.T @ self.payload_force
        for joint, dof in self.torque_dofs.items():
            self.max_torque[joint] = max(self.max_torque[joint], abs(float(torque[dof])))
            if abs(torque[dof]) > limits.rated_torque_nm:
                reasons.add(f"gravity_torque:{joint}")
        return reasons


def replay_episode(
    joints_deg_series: Sequence[Mapping[str, float]], checker: CageChecker, limits: ReplayLimits
) -> ReplayReport:
    scan = _EpisodeScan(checker, limits)
    by_reason: Counter[str] = Counter()
    families: Counter[str] = Counter()
    k_violating = 0
    first: int | None = None
    for index, frame in enumerate(joints_deg_series):
        reasons = scan.frame(frame)
        by_reason.update(reasons)
        families.update({reason.split(":", 1)[0] for reason in reasons})
        if reasons:
            k_violating += 1
            first = index if first is None else first
    return ReplayReport(
        n_frames=len(joints_deg_series),
        k_violating=k_violating,
        first_violation_frame=first,
        by_reason=dict(sorted(by_reason.items())),
        frames_by_family=dict(sorted(families.items())),
        responses=dict(sorted(scan.responses.items())),
        min_distance_m=scan.min_dist,
        max_abs_torque_nm=scan.max_torque,
        mapping_status=limits.joint_mapping.status(),
    )
```

**Step 9: Run the tests to verify they pass**

```bash
uv run pytest tests/sim/test_replay_gate.py -v
```

Expected: PASS, summary line `10 passed`.

```bash
uv run ruff check src/kedalion/sim/replay_gate.py tests/sim/test_replay_gate.py
uv run ruff format --check src/kedalion/sim/replay_gate.py tests/sim/test_replay_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 10: Commit**

```bash
git add src/kedalion/sim/replay_gate.py tests/sim/test_replay_gate.py
git commit -m "feat(sim): deterministic replay gate over recorded joint series"
```


---

### Task 6.8: Episode summary and the Table 9 claim sentence

The sentence follows appendix Table 9 "Claim language" for the replay gate and is filled only from measured fields; it ends with "Sim-only." and carries no transfer prediction.

**Files:**
- Modify: `src/kedalion/sim/replay_gate.py`
- Test: `tests/sim/test_replay_summary.py`

**Step 1: Write the failing test**

Create `tests/sim/test_replay_summary.py`:

```python
"""Episode summary and the Table 9 claim sentence. Sim-only."""

from kedalion.sim.replay_gate import ReplayReport, claim_sentence, summarize


def _report(n: int, k: int, families: dict[str, int]) -> ReplayReport:
    return ReplayReport(
        n_frames=n,
        k_violating=k,
        first_violation_frame=0 if k else None,
        by_reason={},
        frames_by_family=families,
        responses={},
        min_distance_m={},
        max_abs_torque_nm={},
        mapping_status={"left": "identity-assumption"},
    )


REPORTS = [
    _report(100, 0, {}),
    _report(50, 3, {"cage": 3}),
    _report(80, 5, {"contact": 2, "cage": 2, "gravity_torque": 4}),
]


def test_summary_counts_episodes_and_frames():
    assert summarize(REPORTS) == {
        "n_episodes": 3,
        "k_episodes_violating": 2,
        "n_frames": 230,
        "m_frames_violating": 8,
        "k_episodes_contact_or_range": 1,
        "frames_below_cage_threshold": 5,
        "frames_over_gravity_torque": 4,
    }


def test_claim_sentence_uses_only_measured_fields():
    provenance = {
        "xml_sha256": "982c02c0" + "0" * 56,
        "menagerie_commit": "3abca2e302625cec9429c49806121ea2855cef81",
        "mujoco_version": "3.17.0",
        "platform": "macOS 26.5.2 arm64",
        "mapping_digest": "ab" * 32,
    }
    sentence = claim_sentence(summarize(REPORTS), provenance, {"left": "identity-assumption"})
    assert sentence == (
        f"Under kinematic model so101.xml (SHA-256 {provenance['xml_sha256']}, "
        "Menagerie 3abca2e3, MuJoCo 3.17.0, macOS 26.5.2 arm64) with per-unit joint mapping "
        "(left: identity-assumption; digest abababababab), 1 of 3 recorded episodes "
        "(230 frames) produce contacts or exceed joint ranges; 5 frames fall below an S9 "
        "cage threshold; 4 frames exceed the gravity-torque limit. Sim-only."
    )
```

**Step 2: Run it to verify it fails**

Run: `uv run pytest tests/sim/test_replay_summary.py -v`

Expected: FAIL at collection, `E   ImportError: cannot import name 'claim_sentence' from 'kedalion.sim.replay_gate'`, `1 error`.

**Step 3: Implement**

In `src/kedalion/sim/replay_gate.py`, replace the import block (from `from __future__ import annotations` through the closing `)` of the `from kedalion.sim.model import (` block) with:

```python
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

import mujoco
import numpy as np
from pydantic import BaseModel, ConfigDict, model_validator

from kedalion.sim.cage import CageChecker
from kedalion.sim.model import (
    GRIPPER_FULL_SCALE,
    MOTORS,
    JointMapping,
    TbdFloat,
    lerobot_to_model,
    load_config_section,
)
```

Append to the end of `src/kedalion/sim/replay_gate.py`, after two blank lines:

```python
def summarize(reports: Sequence[ReplayReport]) -> dict[str, int]:
    """Table 9 Deliverable 1: "k of N episodes / M frames violate"."""

    def touches(report: ReplayReport, *families: str) -> bool:
        return any(report.frames_by_family.get(family, 0) for family in families)

    return {
        "n_episodes": len(reports),
        "k_episodes_violating": sum(r.k_violating > 0 for r in reports),
        "n_frames": sum(r.n_frames for r in reports),
        "m_frames_violating": sum(r.k_violating for r in reports),
        "k_episodes_contact_or_range": sum(
            touches(r, "contact", "calib_range", "model_range") for r in reports
        ),
        "frames_below_cage_threshold": sum(r.frames_by_family.get("cage", 0) for r in reports),
        "frames_over_gravity_torque": sum(
            r.frames_by_family.get("gravity_torque", 0) for r in reports
        ),
    }


def claim_sentence(
    summary: Mapping[str, int], provenance: Mapping[str, Any], mapping_status: Mapping[str, str]
) -> str:
    """Table 9 "Claim language" for the replay gate, filled only from measured fields."""
    status = ", ".join(f"{unit}: {state}" for unit, state in mapping_status.items())
    return (
        f"Under kinematic model so101.xml (SHA-256 {provenance['xml_sha256']}, Menagerie "
        f"{provenance['menagerie_commit'][:8]}, MuJoCo {provenance['mujoco_version']}, "
        f"{provenance['platform']}) with per-unit joint mapping ({status}; digest "
        f"{provenance['mapping_digest'][:12]}), {summary['k_episodes_contact_or_range']} of "
        f"{summary['n_episodes']} recorded episodes ({summary['n_frames']} frames) produce "
        f"contacts or exceed joint ranges; {summary['frames_below_cage_threshold']} frames fall "
        f"below an S9 cage threshold; {summary['frames_over_gravity_torque']} frames exceed the "
        "gravity-torque limit. Sim-only."
    )
```

**Step 4: Run it to verify it passes**

Run: `uv run pytest tests/sim/test_replay_summary.py -v`

Expected: PASS, `test_summary_counts_episodes_and_frames PASSED`, `test_claim_sentence_uses_only_measured_fields PASSED`, `2 passed`.

**Step 5: Commit**

```bash
git add src/kedalion/sim/replay_gate.py tests/sim/test_replay_summary.py
git commit -m "feat(sim): episode summary and Table 9 claim sentence"
```

---

### Task 6.9: `kedalion cage hygiene` and `kedalion cage replay`

`hygiene` prints the Task 6.3 report plus `evidence_scope`; exit 0 when every check passes, 1 when one fails or the model emits a compiler warning, 2 on an unreadable config. `replay` builds the model (one arm or two), the per-unit map, the calibration ranges and the cage from the configs, replays every JSONL episode, and prints one JSON document: `scope`, `evidence_scope`, `provenance` (Table 9 "Determinism and evidence" fields plus the placement, payload, digests of the map, limits and cage config, and the SHA-256 of each calibration file), `summary`, `claim` and the per-episode reports. Exit 0 when no frame violates, 1 when at least one does, 2 on any input error, including a `TBD-measure` value the run needs (base-to-base transform for two arms, payload mass) that is not passed on the command line.

Usage: `kedalion cage hygiene [--sim-config PATH]` and `kedalion cage replay EPISODE.jsonl [EPISODE.jsonl ...] --arms {bimanual,left,right} --calibration UNIT=PATH [--calibration UNIT=PATH] [--sim-config PATH] [--mapping PATH] [--base-offset-m X Y Z] [--right-yaw-rad R] [--payload-kg KG]`. `--calibration` takes the LeRobot calibration JSON of each follower unit (`left`, `right`); `--payload-kg 0` declares a run without an object. A replay result is quoted only with the report's `claim` field, which says sim-only and names the mapping status (`identity-assumption` until the per-unit identification exists).

**Files:**
- Create: `src/kedalion/sim/cage_cli.py`
- Modify: `src/kedalion/cli.py` (G1)
- Test: `tests/sim/test_cage_cli.py`

**Step 1: Write the failing test for `kedalion cage hygiene`**

The hygiene report passes on the vendored model and is labelled sim-only (`evidence_scope`).

Create `tests/sim/test_cage_cli.py`:

```python
"""`kedalion cage hygiene|replay` end to end. Sim-only; no hardware."""

import json

import pytest

from kedalion.cli import main
from kedalion.sim.model import MOTORS

BASE = ["--base-offset-m", "0", "-0.4", "0", "--right-yaw-rad", "0"]  # test placement only
NO_OBJECT = ["--payload-kg", "0"]


@pytest.fixture(autouse=True)
def _at_repo_root(repo_root, monkeypatch):
    monkeypatch.chdir(repo_root)  # default config paths are repo-relative


def _bimanual(**deg: float) -> dict[str, float]:
    keys = [f"{arm}_{m}" for arm in ("left", "right") for m in MOTORS]
    return {f"{key}.pos": deg.get(key, 0.0) for key in keys}


def _files(tmp_path, calibration, frames):
    calib = tmp_path / "calib.json"
    calib.write_text(json.dumps(calibration), encoding="utf-8")
    episode = tmp_path / "episode.jsonl"
    episode.write_text("".join(json.dumps(f) + "\n" for f in frames), encoding="utf-8")
    return ["--calibration", f"left={calib}", "--calibration", f"right={calib}"], str(episode)


def test_hygiene_passes_and_is_labelled_sim_only(capsys):
    assert main(["cage", "hygiene"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert (out["scope"], out["passed"]) == ("SIMULATION_ONLY", True)
    assert out["evidence_scope"]["schema_version"] == 1
```

**Step 2: Run it to verify it fails**

```bash
uv run pytest tests/sim/test_cage_cli.py -v
```

Expected: FAIL, summary line `1 failed`; `FAILED tests/sim/test_cage_cli.py::test_hygiene_passes_and_is_labelled_sim_only`, first error `SystemExit: 2` after `kedalion: error: argument <command>: invalid choice: 'cage' (choose from verify, prereg, gate, qa, ports)`.

**Step 3: Implement `kedalion cage hygiene`**

`register` adds `kedalion cage` to G1's dispatcher through one `REGISTRARS` entry; `hygiene` prints the Task 6.3 report plus `evidence_scope`.

Create `src/kedalion/sim/cage_cli.py`:

```python
"""`kedalion cage`: sim-only model hygiene and replay gate (appendix Table 9).

Run from the repository root; config paths are repo-relative. Replay input is JSONL, one object
per frame with LeRobot `.pos` keys (degrees; gripper 0-100); other keys are ignored.
Exit codes: 0 = hygiene passed / no violating frame; 1 = a hygiene check failed / at least one
violating frame; 2 = usage or input error, including a TBD-measure value the command needs.
Imports sit inside the handlers so that `kedalion --help` does not load MuJoCo.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

DEFAULT_SIM_CONFIG = "configs/sim/cage.yaml"
DEFAULT_MAPPING = "configs/sim/joint_mapping.yaml"


class UsageError(ValueError):
    """Input the command cannot run without."""


def register(subparsers: Any) -> None:
    """Add `cage` to the parser built by kedalion.cli.main (argparse sub-parsers object)."""
    parser = subparsers.add_parser("cage", help="sim-only model hygiene and replay gate")
    actions = parser.add_subparsers(dest="cage_command", required=True)
    hygiene = actions.add_parser("hygiene", help="hash, zero warnings, zero-pose contacts, mass")
    hygiene.add_argument("--sim-config", default=DEFAULT_SIM_CONFIG)
    hygiene.set_defaults(func=run_hygiene)


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def run_hygiene(args: argparse.Namespace) -> int:
    from kedalion.evidence.scope import scope_payload
    from kedalion.sim.hygiene import ModelSettings, hygiene_report
    from kedalion.sim.model import ModelCompileWarning

    try:
        report = hygiene_report(ModelSettings.from_yaml(args.sim_config))
    except ModelCompileWarning as exc:
        print(f"kedalion cage hygiene: compiler warning: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"kedalion cage hygiene: {exc}", file=sys.stderr)
        return 2
    _emit({**report, "evidence_scope": scope_payload()})
    return 0 if report["passed"] else 1
```

In `src/kedalion/cli.py`, replace:

```python
    "kedalion.hardware.ports_cli:add_parser",
)
```

with:

```python
    "kedalion.hardware.ports_cli:add_parser",
    "kedalion.sim.cage_cli:register",
)
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/sim/test_cage_cli.py -v
```

Expected: PASS, summary line `1 passed`.

```bash
uv run ruff check src/kedalion/cli.py src/kedalion/sim/cage_cli.py tests/sim/test_cage_cli.py
uv run ruff format --check src/kedalion/cli.py src/kedalion/sim/cage_cli.py tests/sim/test_cage_cli.py
```

Expected: `All checks passed!` and `3 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/cli.py src/kedalion/sim/cage_cli.py tests/sim/test_cage_cli.py
git commit -m "feat(cli): kedalion cage hygiene (sim-only)"
```

**Step 6: Write the failing test for `kedalion cage replay`**

A clean bimanual episode exits 0, arms swung together exit 1, and a `TBD-measure` base transform or payload is refused.

In `tests/sim/test_cage_cli.py`, replace these lines:

```python
import json
```

with:

```python
import json
import math
```

Append to the end of `tests/sim/test_cage_cli.py`:

```python
def test_clean_bimanual_episode_exits_0(tmp_path, capsys, full_turn_calibration):
    frames = [_bimanual(), _bimanual(left_shoulder_pan=10.0)]
    calib, episode = _files(tmp_path, full_turn_calibration, frames)
    code = main(["cage", "replay", episode, "--arms", "bimanual", *calib, *BASE, *NO_OBJECT])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert (out["summary"]["n_frames"], out["summary"]["m_frames_violating"]) == (2, 0)
    assert "0 of 1 recorded episodes (2 frames)" in out["claim"]
    assert out["claim"].endswith("Sim-only.")
    assert out["provenance"]["right_base_offset_m"] == [0.0, -0.4, 0.0]


def test_arms_swung_together_exit_1(tmp_path, capsys, full_turn_calibration):
    pan = math.degrees(0.6)  # computed: the fixed jaws interpenetrate
    frames = [_bimanual(left_shoulder_pan=pan, right_shoulder_pan=-pan)]
    calib, episode = _files(tmp_path, full_turn_calibration, frames)
    code = main(["cage", "replay", episode, "--arms", "bimanual", *calib, *BASE, *NO_OBJECT])
    report = json.loads(capsys.readouterr().out)["episodes"][0]["report"]
    assert code == 1
    assert report["by_reason"]["cage:gripper_gripper"] == 1
    assert report["by_reason"]["contact:arm_arm"] == 1


def test_tbd_base_transform_is_refused(tmp_path, capsys, full_turn_calibration):
    calib, episode = _files(tmp_path, full_turn_calibration, [_bimanual()])
    code = main(["cage", "replay", episode, "--arms", "bimanual", *calib, *NO_OBJECT])
    assert code == 2
    assert "right_base_offset_m / right_base_yaw_rad are TBD-measure" in capsys.readouterr().err


def test_tbd_payload_is_refused(tmp_path, capsys, full_turn_calibration):
    calib, episode = _files(tmp_path, full_turn_calibration, [{f"{m}.pos": 0.0 for m in MOTORS}])
    code = main(["cage", "replay", episode, "--arms", "left", *calib])
    assert code == 2
    assert "payload_kg is TBD-measure" in capsys.readouterr().err
```

**Step 7: Run it to verify it fails**

```bash
uv run pytest tests/sim/test_cage_cli.py -v
```

Expected: FAIL, summary line `4 failed, 1 passed`; `FAILED tests/sim/test_cage_cli.py::test_clean_bimanual_episode_exits_0` (4 tests fail), first error `SystemExit: 2` after `kedalion cage: error: argument cage_command: invalid choice: 'replay' (choose from hygiene)`.

**Step 8: Implement `kedalion cage replay`**

`replay` builds the model (one arm or the two-arm composition), the cage, the joint mapping and the calibration ranges, then runs Task 6.7's replay gate over each episode.

In `src/kedalion/sim/cage_cli.py`, replace these lines:

```python
from typing import Any
```

with:

```python
from pathlib import Path
from typing import Any
```

In `src/kedalion/sim/cage_cli.py`, replace these lines:

```python
    hygiene.set_defaults(func=run_hygiene)
```

with:

```python
    hygiene.set_defaults(func=run_hygiene)
    replay = actions.add_parser("replay", help="replay JSONL joint series through cage and limits")
    replay.add_argument("episodes", nargs="+", type=Path)
    replay.add_argument("--arms", choices=("bimanual", "left", "right"), required=True)
    replay.add_argument("--calibration", action="append", default=[], metavar="UNIT=PATH")
    replay.add_argument("--sim-config", default=DEFAULT_SIM_CONFIG)
    replay.add_argument("--mapping", default=DEFAULT_MAPPING)
    replay.add_argument("--base-offset-m", type=float, nargs=3, metavar=("X", "Y", "Z"))
    replay.add_argument("--right-yaw-rad", type=float)
    replay.add_argument("--payload-kg", type=float)
    replay.set_defaults(func=run_replay)
```

Append to the end of `src/kedalion/sim/cage_cli.py`:

```python
def _calibrations(pairs: list[str]) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for pair in pairs:
        unit, sep, path = pair.partition("=")
        if not (sep and unit and path):
            raise UsageError(f"--calibration expects UNIT=PATH, got {pair!r}")
        out[unit] = Path(path)
    return out


def _build_replay(args: argparse.Namespace) -> dict[str, Any]:
    from kedalion.sim.cage import CageChecker, CageConfig
    from kedalion.sim.hygiene import ModelSettings
    from kedalion.sim.model import (
        JointMapping,
        bimanual_model,
        load_arm,
        load_unit_maps,
    )
    from kedalion.sim.replay_gate import (
        ReplayLimits,
        ReplaySettings,
        limits_from_calibration,
    )

    settings = ModelSettings.from_yaml(args.sim_config)
    replay = ReplaySettings.from_yaml(args.sim_config)
    units = load_unit_maps(args.mapping)
    calibrations = _calibrations(args.calibration)
    payload = replay.payload_kg if args.payload_kg is None else args.payload_kg
    if payload is None:
        raise UsageError("replay.payload_kg is TBD-measure; pass --payload-kg (0 for no object)")
    placement: dict[str, Any] = {"arms": args.arms}
    if args.arms == "bimanual":
        offset = settings.right_base_offset_m if args.base_offset_m is None else args.base_offset_m
        yaw = settings.right_base_yaw_rad if args.right_yaw_rad is None else args.right_yaw_rad
        if offset is None or yaw is None:
            raise UsageError(
                "model.right_base_offset_m / right_base_yaw_rad are TBD-measure; "
                "pass --base-offset-m X Y Z and --right-yaw-rad R"
            )
        model = bimanual_model(settings.xml, offset, yaw)
        mapping = JointMapping.bimanual(units["left"], units["right"])
        prefixes = {"left": "left_", "right": "right_"}
        placement |= {"right_base_offset_m": list(offset), "right_base_yaw_rad": yaw}
    else:
        model = load_arm(settings.xml)
        mapping = JointMapping.single(units[args.arms])
        prefixes = {args.arms: ""}
    missing = sorted(set(prefixes) - set(calibrations))
    if missing:
        raise UsageError(f"--calibration UNIT=PATH needed for {missing}")
    calib_range: dict[str, tuple[float, float]] = {}
    for unit, prefix in prefixes.items():
        calibration = json.loads(calibrations[unit].read_text(encoding="utf-8"))
        calib_range |= limits_from_calibration(calibration, prefix)
    limits = ReplayLimits(
        joint_mapping=mapping,
        calib_range=calib_range,
        rated_torque_nm=replay.rated_torque_nm,
        torque_joints=replay.torque_joints,
        grasp_site=replay.grasp_site,
        payload_kg=payload,
    )
    return {
        "settings": settings,
        "model": model,
        "limits": limits,
        "checker": CageChecker(model, CageConfig.from_yaml(args.sim_config)),
        "calibrations": {unit: calibrations[unit] for unit in prefixes},
        "placement": placement | {"payload_kg": payload},
    }


def run_replay(args: argparse.Namespace) -> int:
    from kedalion.evidence.canonical import canonical_digest
    from kedalion.evidence.scope import scope_payload
    from kedalion.sim.hygiene import provenance
    from kedalion.sim.model import ModelCompileWarning, file_sha256
    from kedalion.sim.replay_gate import claim_sentence, replay_episode, summarize

    try:
        run = _build_replay(args)
        episodes = []
        for path in args.episodes:
            lines = path.read_text(encoding="utf-8").splitlines()
            frames = [json.loads(line) for line in lines if line.strip()]
            episodes.append((path, replay_episode(frames, run["checker"], run["limits"])))
    except (KeyError, OSError, ValueError, ModelCompileWarning) as exc:
        print(f"kedalion cage replay: {exc}", file=sys.stderr)
        return 2
    limits = run["limits"]
    summary = summarize([report for _, report in episodes])
    prov = {
        **provenance(run["model"], run["settings"]),
        **run["placement"],
        "mapping_digest": canonical_digest(limits.joint_mapping.model_dump(mode="json")),
        "replay_limits_digest": canonical_digest(limits.model_dump(mode="json")),
        "cage_config_digest": canonical_digest(run["checker"].config.model_dump(mode="json")),
        "calibration_sha256": {u: file_sha256(p) for u, p in run["calibrations"].items()},
    }
    _emit(
        {
            "scope": "SIMULATION_ONLY",
            "evidence_scope": scope_payload(),
            "provenance": prov,
            "summary": summary,
            "claim": claim_sentence(summary, prov, limits.joint_mapping.status()),
            "episodes": [
                {"episode": str(path), "report": report.model_dump(mode="json")}
                for path, report in episodes
            ],
        }
    )
    return 0 if summary["m_frames_violating"] == 0 else 1
```

**Step 9: Run the tests to verify they pass**

```bash
uv run pytest tests/sim/test_cage_cli.py -v
```

Expected: PASS, summary line `5 passed`.

```bash
uv run ruff check src/kedalion/sim/cage_cli.py tests/sim/test_cage_cli.py
uv run ruff format --check src/kedalion/sim/cage_cli.py tests/sim/test_cage_cli.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 10: Commit**

```bash
git add src/kedalion/sim/cage_cli.py tests/sim/test_cage_cli.py
git commit -m "feat(cli): kedalion cage replay (sim-only)"
```


---

### Task 6.10: Sim suite, lint and import-boundary check

**Files:** none (verification only; nothing to commit).

**Step 1: Run the whole G6 suite**

Run: `uv run pytest tests/sim tests/unit/test_vendor_menagerie.py -q`

Expected: `53 passed` (2 + 4 + 4 + 4 + 6 + 7 + 9 + 10 + 2 + 5).

**Step 2: Lint**

Run: `uv run ruff check src/kedalion/sim tools/vendor_menagerie.py tests/sim tests/unit/test_vendor_menagerie.py`

Expected: `All checks passed!` (G1's `[tool.ruff]` settings: line length 100, rules `B, E, F, I, UP, W`).

Run: `uv run ruff format --check src/kedalion/sim tools/vendor_menagerie.py tests/sim tests/unit/test_vendor_menagerie.py`

Expected: `18 files already formatted`

**Step 3: Confirm the sim modules pull in no hardware library**

Run: `uv run python -c "import sys, kedalion.sim.cage_cli, kedalion.sim.replay_gate, kedalion.sim.hygiene; bad = sorted(m for m in sys.modules if m.split('.')[0] in {'lerobot', 'serial', 'cv2'}); print('forbidden imports:', bad); raise SystemExit(1 if bad else 0)"`

Expected: `forbidden imports: []`, exit 0. (G1's boundary test enforces the same rule permanently.)

**Step 4: Run the hygiene command once by hand**

Run: `uv run kedalion cage hygiene`

Expected: exit 0 and JSON containing `"passed": true`, `"scope": "SIMULATION_ONLY"`, `"zero_pose_ncon": 0`, `"model_total_kg": 0.64545` with `"scale_measured_kg": null` for `left` and `right` (the kitchen-scale audit is still TBD-measure), and in `provenance` `"mujoco_version": "3.17.0"`, `"integrator": "mjINT_IMPLICITFAST"`, `"timestep_s": 0.0033333333333333335`, `"xml_sha256": "982c02c027ec0c62d3459d0a6eb00dfb7dc13a451992e72ce99addc71f209805"`.


---

### Task 6.11: Public replay setup for other groups (`build_replay`)

G7's promotion-bundle producer (Task 7.35) and its Table 8e row-3 log (Task 7.43) check frames against the same model, cage, joint mapping, calibration ranges and payload as `kedalion cage replay`. This task moves that setup out of the CLI's private `_build_replay` into a public `kedalion.sim.replay_setup.build_replay` with keyword arguments, and adds `ReplaySetup.inputs`: the SHA-256 of the sim config, of the joint mapping and of each calibration file, and the numbers of the placement (base offset, yaw, payload), so a bundle that runs the check can store what it ran on. `kedalion cage replay` keeps its behaviour and messages (its tests run unchanged). Sim-only; no hardware.

**Files:**
- Create: `src/kedalion/sim/replay_setup.py`
- Modify: `src/kedalion/sim/cage_cli.py`
- Test: `tests/sim/test_replay_setup.py`

**Step 1: Write the failing test**

The setup flags G6's planted gripper-gripper pose (Task 6.6), answers HOLD for it, names its inputs by SHA-256 and number, and refuses the two `TBD-measure` values it needs. The placement is the CLI test's test-only placement.

Create `tests/sim/test_replay_setup.py`:

```python
"""Public replay setup (G6): the check other groups run and the inputs they store. Sim-only."""

import hashlib
import json
import math
from pathlib import Path

import pytest

from kedalion.sim.model import MOTORS
from kedalion.sim.replay_setup import build_replay


@pytest.fixture(autouse=True)
def _at_repo_root(repo_root, monkeypatch):
    monkeypatch.chdir(repo_root)  # default config paths are repo-relative


def _sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _frame(**deg: float) -> dict[str, float]:
    keys = [f"{arm}_{m}" for arm in ("left", "right") for m in MOTORS]
    return {f"{key}.pos": deg.get(key, 0.0) for key in keys}


def test_build_replay_checks_frames_and_names_its_inputs(tmp_path, full_turn_calibration):
    calibration = tmp_path / "calib.json"
    calibration.write_text(json.dumps(full_turn_calibration), encoding="utf-8")
    setup = build_replay(
        "bimanual",
        {"left": calibration, "right": calibration},
        base_offset_m=[0.0, -0.4, 0.0],  # test placement only (as in the cage CLI test)
        right_yaw_rad=0.0,
        payload_kg=0.0,
    )
    assert setup.violations(_frame()) == []
    pan = math.degrees(0.6)  # computed (Task 6.6): the fixed jaws interpenetrate
    swung = _frame(left_shoulder_pan=pan, right_shoulder_pan=-pan)
    assert "cage:gripper_gripper" in setup.violations(swung)
    assert setup.cage_response(swung) == "HOLD"
    assert setup.inputs == {
        "sim_config_sha256": _sha("configs/sim/cage.yaml"),
        "joint_mapping_sha256": _sha("configs/sim/joint_mapping.yaml"),
        "calibration_sha256": {"left": _sha(calibration), "right": _sha(calibration)},
        "arms": "bimanual",
        "right_base_offset_m": [0.0, -0.4, 0.0],
        "right_base_yaw_rad": 0.0,
        "payload_kg": 0.0,
    }


def test_build_replay_refuses_tbd_values(tmp_path, full_turn_calibration):
    calibration = tmp_path / "calib.json"
    calibration.write_text(json.dumps(full_turn_calibration), encoding="utf-8")
    both = {"left": calibration, "right": calibration}
    with pytest.raises(ValueError, match="payload_kg is TBD-measure"):
        build_replay("bimanual", both, base_offset_m=[0.0, -0.4, 0.0], right_yaw_rad=0.0)
    with pytest.raises(ValueError, match="right_base_yaw_rad are TBD-measure"):
        build_replay("bimanual", both, payload_kg=0.0)
```

**Step 2: Run it to verify it fails**

Run: `uv run pytest tests/sim/test_replay_setup.py -v`

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.sim.replay_setup'` and the summary line `1 error`.

**Step 3: Implement the public setup**

Create `src/kedalion/sim/replay_setup.py`:

```python
"""Public setup of G6's replay gate for other groups (sim-only; appendix Table 9 Deliverable 1).

build_replay() builds what `kedalion cage replay` checks a frame against: the model (one arm or
both, at the measured base-to-base transform), the cage checker of configs/sim/cage.yaml, the
per-unit joint mapping and the calibrated joint ranges, and the payload. ReplaySetup.inputs
names every input by SHA-256 (the sim config, the joint mapping, each calibration file) and by
number (base offset, yaw, payload), so a bundle that uses the check can store what it ran on.
A TBD-measure value the check needs raises ValueError instead of a guess.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import (
    JointMapping,
    bimanual_model,
    file_sha256,
    lerobot_to_model,
    load_arm,
    load_unit_maps,
)
from kedalion.sim.replay_gate import (
    ReplayLimits,
    ReplaySettings,
    limits_from_calibration,
    replay_episode,
)


@dataclass(frozen=True)
class ReplaySetup:
    settings: ModelSettings
    model: Any
    limits: ReplayLimits
    checker: CageChecker
    calibrations: dict[str, Path]
    placement: dict[str, Any]
    inputs: dict[str, Any]

    def violations(self, frame: Mapping[str, float]) -> list[str]:
        """Violation reasons of one frame (joint range, contact, cage, gravity torque)."""
        return list(replay_episode([frame], self.checker, self.limits).by_reason)

    def cage_response(self, frame: Mapping[str, float]) -> str:
        """The S9 cage response (OK / SLOW / HOLD) to one frame of LeRobot `.pos` keys."""
        return self.checker.check(lerobot_to_model(frame, self.limits.joint_mapping)).response


def build_replay(
    arms: str,
    calibrations: Mapping[str, Path],
    *,
    sim_config: str | Path = "configs/sim/cage.yaml",
    mapping: str | Path = "configs/sim/joint_mapping.yaml",
    base_offset_m: Sequence[float] | None = None,
    right_yaw_rad: float | None = None,
    payload_kg: float | None = None,
) -> ReplaySetup:
    """`arms` is "bimanual", "left" or "right"; None takes the value from the sim config."""
    settings = ModelSettings.from_yaml(sim_config)
    replay = ReplaySettings.from_yaml(sim_config)
    units = load_unit_maps(mapping)
    payload = replay.payload_kg if payload_kg is None else payload_kg
    if payload is None:
        raise ValueError("replay.payload_kg is TBD-measure; pass --payload-kg (0 for no object)")
    placement: dict[str, Any] = {"arms": arms}
    if arms == "bimanual":
        offset = settings.right_base_offset_m if base_offset_m is None else base_offset_m
        yaw = settings.right_base_yaw_rad if right_yaw_rad is None else right_yaw_rad
        if offset is None or yaw is None:
            raise ValueError(
                "model.right_base_offset_m / right_base_yaw_rad are TBD-measure; "
                "pass --base-offset-m X Y Z and --right-yaw-rad R"
            )
        model = bimanual_model(settings.xml, offset, yaw)
        joint_mapping = JointMapping.bimanual(units["left"], units["right"])
        prefixes = {"left": "left_", "right": "right_"}
        placement |= {"right_base_offset_m": list(offset), "right_base_yaw_rad": yaw}
    else:
        model = load_arm(settings.xml)
        joint_mapping = JointMapping.single(units[arms])
        prefixes = {arms: ""}
    missing = sorted(set(prefixes) - set(calibrations))
    if missing:
        raise ValueError(f"--calibration UNIT=PATH needed for {missing}")
    calib_range: dict[str, tuple[float, float]] = {}
    for unit, prefix in prefixes.items():
        calibration = json.loads(Path(calibrations[unit]).read_text(encoding="utf-8"))
        calib_range |= limits_from_calibration(calibration, prefix)
    limits = ReplayLimits(
        joint_mapping=joint_mapping,
        calib_range=calib_range,
        rated_torque_nm=replay.rated_torque_nm,
        torque_joints=replay.torque_joints,
        grasp_site=replay.grasp_site,
        payload_kg=payload,
    )
    used = {unit: Path(calibrations[unit]) for unit in prefixes}
    placement |= {"payload_kg": payload}
    inputs = {
        "sim_config_sha256": file_sha256(Path(sim_config)),
        "joint_mapping_sha256": file_sha256(Path(mapping)),
        "calibration_sha256": {unit: file_sha256(path) for unit, path in used.items()},
        **placement,
    }
    checker = CageChecker(model, CageConfig.from_yaml(sim_config))
    return ReplaySetup(settings, model, limits, checker, used, placement, inputs)
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/sim/test_replay_setup.py -v`

Expected: PASS, summary line `2 passed`.

**Step 5: Route `kedalion cage replay` through it**

In `src/kedalion/sim/cage_cli.py`, replace these lines:

```python
def _build_replay(args: argparse.Namespace) -> dict[str, Any]:
    from kedalion.sim.cage import CageChecker, CageConfig
    from kedalion.sim.hygiene import ModelSettings
    from kedalion.sim.model import (
        JointMapping,
        bimanual_model,
        load_arm,
        load_unit_maps,
    )
    from kedalion.sim.replay_gate import (
        ReplayLimits,
        ReplaySettings,
        limits_from_calibration,
    )

    settings = ModelSettings.from_yaml(args.sim_config)
    replay = ReplaySettings.from_yaml(args.sim_config)
    units = load_unit_maps(args.mapping)
    calibrations = _calibrations(args.calibration)
    payload = replay.payload_kg if args.payload_kg is None else args.payload_kg
    if payload is None:
        raise UsageError("replay.payload_kg is TBD-measure; pass --payload-kg (0 for no object)")
    placement: dict[str, Any] = {"arms": args.arms}
    if args.arms == "bimanual":
        offset = settings.right_base_offset_m if args.base_offset_m is None else args.base_offset_m
        yaw = settings.right_base_yaw_rad if args.right_yaw_rad is None else args.right_yaw_rad
        if offset is None or yaw is None:
            raise UsageError(
                "model.right_base_offset_m / right_base_yaw_rad are TBD-measure; "
                "pass --base-offset-m X Y Z and --right-yaw-rad R"
            )
        model = bimanual_model(settings.xml, offset, yaw)
        mapping = JointMapping.bimanual(units["left"], units["right"])
        prefixes = {"left": "left_", "right": "right_"}
        placement |= {"right_base_offset_m": list(offset), "right_base_yaw_rad": yaw}
    else:
        model = load_arm(settings.xml)
        mapping = JointMapping.single(units[args.arms])
        prefixes = {args.arms: ""}
    missing = sorted(set(prefixes) - set(calibrations))
    if missing:
        raise UsageError(f"--calibration UNIT=PATH needed for {missing}")
    calib_range: dict[str, tuple[float, float]] = {}
    for unit, prefix in prefixes.items():
        calibration = json.loads(calibrations[unit].read_text(encoding="utf-8"))
        calib_range |= limits_from_calibration(calibration, prefix)
    limits = ReplayLimits(
        joint_mapping=mapping,
        calib_range=calib_range,
        rated_torque_nm=replay.rated_torque_nm,
        torque_joints=replay.torque_joints,
        grasp_site=replay.grasp_site,
        payload_kg=payload,
    )
    return {
        "settings": settings,
        "model": model,
        "limits": limits,
        "checker": CageChecker(model, CageConfig.from_yaml(args.sim_config)),
        "calibrations": {unit: calibrations[unit] for unit in prefixes},
        "placement": placement | {"payload_kg": payload},
    }
```

with:

```python
def _build_replay(args: argparse.Namespace) -> dict[str, Any]:
    from kedalion.sim.replay_setup import build_replay

    setup = build_replay(
        args.arms,
        _calibrations(args.calibration),
        sim_config=args.sim_config,
        mapping=args.mapping,
        base_offset_m=args.base_offset_m,
        right_yaw_rad=args.right_yaw_rad,
        payload_kg=args.payload_kg,
    )
    return {
        "settings": setup.settings,
        "model": setup.model,
        "limits": setup.limits,
        "checker": setup.checker,
        "calibrations": setup.calibrations,
        "placement": setup.placement,
    }
```

**Step 6: Run the CLI tests and lint**

Run: `uv run pytest tests/sim/test_replay_setup.py tests/sim/test_cage_cli.py -v`

Expected: PASS, summary line `7 passed` (the five CLI tests of Task 6.9 unchanged, including the two TBD-measure refusals and their messages).

```bash
uv run ruff check src/kedalion/sim/replay_setup.py src/kedalion/sim/cage_cli.py tests/sim/test_replay_setup.py
uv run ruff format --check src/kedalion/sim/replay_setup.py src/kedalion/sim/cage_cli.py tests/sim/test_replay_setup.py
```

Expected: `All checks passed!` and `3 files already formatted`.

**Step 7: Commit**

```bash
git add src/kedalion/sim/replay_setup.py src/kedalion/sim/cage_cli.py tests/sim/test_replay_setup.py
git commit -m "feat(sim): public replay setup with its input digests"
```
