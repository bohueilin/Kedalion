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
