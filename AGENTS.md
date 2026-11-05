# Agent instructions for this repository

This repository is public. Kedalion is a personal, supervised, tabletop lab for bimanual
imitation learning on SO-ARM101 arms; README line 2 states its current evidence-ladder rung.

- Permission: never push, open or edit a pull request, merge, upload, publish or change
  repository visibility without the owner's own message naming the exact branch and commit.
- Staging: stage named paths only, never `git add -A`. Private material never enters this
  repository, and committed files carry no local paths (`tests/boundary/` fails otherwise).
- Record only checks you ran, with their output. Never raise a byte bound or pin.
- Hardware boundary: software talks only to the serial devices listed in
  `configs/robots/ports.yaml`, bound by USB serial number; no network control path;
  no language model in the control loop.
- Hard stops: no powered run without the Week-0 e-stop evidence file and a passing per-session
  e-stop test (S2), the exclusion zone in place (S4), a named supervising human holding the
  e-stop (S11), and a register read-back that matches `configs/safety/registers.yaml`.
  A plan step that moves hardware says so in bold and lists these preconditions.
- Rates: no success rate without its denominator k/n, its condition and its interval.
- Claims: the banned claim words in `src/kedalion/public_text.py` never appear in public text
  outside fenced code or a line carrying the `claims-policy:allow` marker. Write "soft
  real-time" for this loop; label simulation results sim-only.
- Protected paths: `pyproject.toml`, `uv.lock`, `.github/`, `tests/boundary/`,
  `src/kedalion/public_text.py`, `configs/safety/` and `third_party/` change only through an
  owner-approved, reviewed change.
- `sandbox/` is gitignored and NOT EVIDENCE.
