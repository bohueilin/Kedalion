## G3. Experiments, statistics and Gate 2

This section builds the hardware-free evaluation core: the Table 7b statistics (Wilson and Clopper-Pearson intervals, exact McNemar, the exact A/A band, a named percentile method), the preregistered `ExperimentSpec` with an append-only freeze and a byte-exact check, the A/A noise-floor record, the two Gate 2 verdicts as pure functions of stored bytes (the promotion verdict that ARMED guard 1 of Table 8d consumes, and the post-session verdict over an EVAL_ROLLOUT bundle that moves the evidence-ladder rung), the `DecisionRecord` with `deployment_permission` fixed to `NONE`, planted-regression fixtures that MUST flip each gate's clean control, and the `kedalion prereg` and `kedalion gate` subcommands. All code is standard library plus pydantic and PyYAML; it imports no lerobot, serial or cv2, and no task here moves hardware or opens a serial port. Nothing in this section produces evidence about the rig: the clean controls and planted regressions are fixture data, and real promotion and EVAL_ROLLOUT bundles come from G7. Execute it after G1 and G2. All commands run from the repository root (`cd Kedalion`) in the uv environment G1 creates (`uv sync`; `dev` is a dependency group).

**Depends on.** G1: `pyproject.toml` (pydantic>=2, PyYAML; `dev` dependency group with pytest and ruff), the `tests/unit/` folder, `src/kedalion/cli.py`. G2: `kedalion.evidence.canonical` (`canonical_json_bytes`, `sha256_hex`, `canonical_digest`), `kedalion.evidence.bundle` (`MANIFEST`, `write_manifest`, `write_sha256sums`, `verify_bundle`, `seal_bundle`), `kedalion.evidence.scope.EVIDENCE_BOUNDARY`.

**Assumed contracts** (each is unverified until the owning section is final; the check is given):

1. G1's `src/kedalion/cli.py` (Task 1.2) imports every `"<module>:<function>"` entry of `REGISTRARS` in `build_parser()`; each function receives the subparsers object, adds one subcommand and sets a `func` default; `main(argv=None) -> int` returns `int(args.func(args))`. Tasks 3.17 and 3.18 each add one `REGISTRARS` entry.
2. G2's `write_manifest(bundle_dir)` followed by `write_sha256sums(bundle_dir)` makes `verify_bundle(bundle_dir) == []` (G2 reports `missing:SHA256SUMS` when only the manifest exists); editing a sealed file makes `verify_bundle` report `changed:<path>`; `seal_bundle(bundle_dir, gate)` calls `gate(bundle_dir) -> dict`, stores the dict as `verdict.json`, re-manifests, verifies and requires the re-evaluated dict to equal the stored one. Check: Tasks 3.11, 3.12 and 3.14 exercise exactly this and fail loudly otherwise.
3. Ruff: every file here passes `ruff check` and `ruff format --check` under G1's `[tool.ruff]` settings (line length 100; rules `B, E, F, I, UP, W`, so E501 applies), ruff 0.17.3.
4. `src/kedalion/gates/__init__.py` and `src/kedalion/gates/verdicts.py` are created in Task 3.1; G4 imports them and does not re-create them.

**Interfaces added** (beyond the brief's shared skeleton):

| Module or file | Names |
|---|---|
| `kedalion.stats` | `Z95`; `percentile_nearest_rank(values, q) -> float` |
| `kedalion.gates.verdicts` | `Severity(StrEnum)` INFO / WARNING / ERROR / CRITICAL; `Finding` is a frozen pydantic model with a dotted lowercase `id` |
| `kedalion.gates.gate2_thresholds` | `Gate2Thresholds.from_yaml(path)`, `.digest()`; `PromotionThresholds`, `PostSessionThresholds`, `LatencyThresholds`, `EnvelopeThresholds`, `InjectionThresholds`, `InjectionClass`, `ShadowThresholds`; `DEFAULT_THRESHOLDS_PATH` |
| `kedalion.gates.gate2_common` | `Gate2Result(gate, verdict, driving_finding, findings, measurements)` with `.to_json_dict()`; `InvalidEvidence`; `assemble()`; `read_json()`; `read_jsonl()`; `run_gate()`; `VERDICT_FILE`; `ALL_PASSED` |
| `kedalion.gates.promotion` | `PROMOTION_FILES`; record models `PromotionHeader`, `TickRecord`, `EnvelopeFrame`, `InjectionRecord` |
| `kedalion.gates.post_session` | `evaluate_post_session(bundle_dir, thresholds) -> Gate2Result`; `POST_SESSION_FILES`; record models `SessionHeader`, `RolloutRecord`, `AARecord` |
| `kedalion.gates.planted_gate2` | `Planted`; `build_promotion_bundle()`, `build_post_session_bundle()`; `PROMOTION_PLANTED`, `POST_SESSION_PLANTED`; `promotion_content()`, `post_session_content()`, `fixture_spec()`, `fixture_rollouts()`, `fixture_aa_rows()`, `write_promotion()`, `write_post_session()`, `forge_proven_verdict()` |
| `kedalion.experiments.spec` | `REQUIRED_LABELS`; `ConditionPlan`; `SeedPlan`; type aliases `Sha256`, `UtcTimestamp`, `Identifier`, `IcId`, `ConditionName`; `spec_file_bytes(spec)`; `load_spec(path)`; `ExperimentSpec.digest()`, `.timeout_s`, `.n_training_seeds`, `.condition(name)`; `check_frozen` also returns the digest |
| `kedalion.experiments.aa` | `AAFloor`; `compute_aa_floor(aa_floor_id, outcomes, quantile)` |
| `kedalion.experiments.decision` | `DecisionRecord`; `ConditionResult`; `build_decision_record(spec, result, bundle_manifest_sha256)`; `claim_sentence(record)`; `SAMPLING_NOISE_LIMITATION`; `SINGLE_SEED_LIMITATION` |
| `kedalion.experiments.prereg_cli`, `kedalion.gates.gate2_cli` | `register(subparsers)`; `kedalion prereg freeze <draft> <frozen>`, `kedalion prereg check <spec> <frozen>`, `kedalion gate promotion\|post-session <bundle> [--thresholds PATH]` (the `gate` subcommand is not in the brief's list) |
| `configs/gates/promotion.yaml` | Gate 2 thresholds, `gate_thresholds_version: 1` |

**Bundle file contracts** (what G6 and G7 write so that Gate 2 can read it). Every JSON file is G2's canonical JSON plus LF; JSONL holds one canonical object per line. Every record model is strict: no type coercion, no extra keys, no NaN or infinity.

Promotion bundle (ARMED guard 1, Table 8d; written from the SHADOW run, the loop bench, the replay gate and the watchdog self-test):

| File | One record per | Fields |
|---|---|---|
| `promotion.json` | bundle | `kind` = `"PROMOTION"`, `checkpoint_digest`, `gate_thresholds_digest` |
| `ticks.jsonl` | supervisor tick, `tick` = 0..n-1 | `tick`, `l_loop_ms` (Table 7d L_loop: tick start to the return of the Goal_Position sync-write), `shadow_divergence` (bool, set per tick from G7's SHADOW record, Task 7.35) |
| `envelope.jsonl` | replayed frame (G6 replay gate, projected) | `episode_ix`, `frame`, `violations` (list of reason strings; empty means inside the envelope) |
| `injections.jsonl` | injected fault (Table 8e) | `injection_class` (a key of `promotion.injections.classes`), `seed`, `deadline_tick`, `reaction_tick` (null if no reaction), `reaction` (for example `HOLD`, `SLEW_CLAMP`, `CAGE_REJECT`; null if none) |

EVAL_ROLLOUT bundle (post-session verdict; written by G7's blinded evaluation launcher):

| File | One record per | Fields |
|---|---|---|
| `session.json` | bundle | `kind` = `"EVAL_ROLLOUT"`, `session_id`, `spec_digest`, `gate_thresholds_digest` |
| `eval_spec.json` | bundle | exactly `spec_file_bytes(spec)` of the frozen spec |
| `rollouts.jsonl` | evaluation episode, `episode_ix` = 0..n-1 | `episode_ix`, `seed`, `success` (the lerobot `eval_info.json` per-episode keys; `success` = graded rubric outcome), `condition`, `ic_id`, `alias`, `checkpoint_digest`, `started_at_utc`, `duration_s`, `hard_intervention`, `fault_terminated`, `max_motor_temp_c`, `calibration_hash` |
| `aa_block.jsonl` | A/A rollout | `alias` (`AA_1` or `AA_2`), `ic_id`, `checkpoint_digest`, `started_at_utc`, `success` |

**Gate 2 decision tables.** Severity CRITICAL gives INVALID_EVIDENCE, ERROR gives NOT_PROVEN, WARNING gives CONDITIONAL; the first finding of the highest class is the driving finding; no findings gives PROVEN / `all_criteria_passed`. Soft findings never compensate a hard one.

| Gate | Finding id | Severity | Condition | Source |
|---|---|---|---|---|
| both | `evidence.integrity` | CRITICAL | `verify_bundle` reports any mismatch | Table 8f ("any digest mismatch") |
| both | `evidence.topology` | CRITICAL | a required file is absent | Hephaestus@73b3111 src/hephaestus/gate.py:79-151 (topology before semantics) |
| both | `evidence.parse` | CRITICAL | a record is not valid strict JSON for its model | design 3.9 canonical JSON |
| both | `thresholds.version` | CRITICAL | bundle (and spec) bind another thresholds digest | master prompt section 6 item 9 |
| both | `bundle.verdict` | CRITICAL | stored `verdict.json` differs from the fresh evaluation | Hephaestus@73b3111 src/hephaestus/gate.py:136-151 |
| promotion | `ticks.sequence` | CRITICAL | tick indices are not 0..n-1 | master prompt section 6 item 9 (sidecar mismatch) |
| promotion | `injections.unknown_class`, `injections.sequence` | CRITICAL | class without thresholds; reaction before deadline | this section (experience) |
| promotion | `latency.sample_size`, `latency.p50`, `latency.p99` | ERROR | fewer than `min_ticks`; nearest-rank p50 / p99 of `l_loop_ms` above budget | Table 5, Table 9 Deliverable 2 |
| promotion | `envelope.sample_size`, `envelope.violations` | ERROR | no frames; more violating frames than allowed (0) | Table 8d guard 1, Table 9 Deliverable 1 |
| promotion | `injections.<class>.count`, `injections.<class>.reaction` | ERROR | fewer than 20 per class; any injection without the expected reaction within its tick limit | Table 8d guard 5, Table 8e |
| promotion | `shadow.divergence` | WARNING | any divergence tick while the cap is TBD-measure, or the fraction above the cap | master prompt section 6 item 9 ("divergence caps at CONDITIONAL") |
| post-session | `spec.digest` | CRITICAL | `eval_spec.json` is not the canonical frozen bytes, or its digest differs from `session.spec_digest` | Table 7c, Table 8d guard 8 |
| post-session | `spec.after_rollout` | CRITICAL | any rollout started at or before `frozen_at_utc` | master prompt section 7 item 8 (spec before rollout) |
| post-session | `rollouts.sequence`, `rollouts.checkpoint`, `rollouts.schedule` | CRITICAL | episode indices not 0..n-1; a checkpoint other than the spec's; rollouts differ from the frozen schedule | Table 7c |
| post-session | `aa.block_shape`, `aa.setup_drift` | CRITICAL | A/A block not one run per IC per alias; observed gap beyond the exact band | Table 7b |
| post-session | `guardrail.hard_interventions`, `guardrail.motor_temperature`, `guardrail.calibration_hash` | ERROR | hard x 20 > 2 x n in any condition; any `max_motor_temp_c` >= 60; any other calibration hash | Table 7c guardrails |
| post-session | `claim.sample_size` | ERROR | primary n < 30: pilot, not a success-rate claim | Table 7a |
| post-session | `primary.success_rule` | ERROR | counted successes < `success_k_min` (counted = graded success without hard intervention, fault termination or timeout) | Table 7c, Table 7d |

**Facts used, with labels.**

- doc-stated: Table 7b Wilson rows, Clopper-Pearson 8/10 and 10/10, the one-sided LCB rules, McNemar 6-0 and 8-1, the A/A percentiles at p = 0.8 and P(|D|) statements (appendix Table 7b); n rules (Table 7a); ExperimentSpec fields, guardrails, timeout 3-5 x median demo, checkpoint rule, blinding statement (Table 7c); counting rule and L_loop definition (Table 7d); Stage C entry 21/30 used as the fixture decision rule (Table 7e); tick-total budget 8 ms p50 / 20 ms p99 and the 10,000-tick rule (Table 5); guards 1, 5 and 8 (Table 8d); injection rows and "20 injections per transition" (Table 8e); claim sentence template (design 3.8); labels (design 4.8 item 5); Gate 2 verdict words (Hephaestus@73b3111 DESIGN.md:104-107); Gate 1 words and Severity values (Hermes@5c44823 src/hermes/domain/enums.py:6-12, 57-71); ExperimentSpec and DecisionRecord mechanism (Hermes@5c44823 src/hermes/fleet/contracts.py:148-276); rollout keys `episode_ix`, `seed`, `success` (lerobot@v0.6.1 src/lerobot/scripts/lerobot_eval.py:653-659).
- computed (in the verification run of this plan text, CPython 3.12.12, pydantic and PyYAML from PyPI, ruff 0.17.3): every vector asserted in Tasks 3.2-3.6; the 45/50 Wilson width is 17.0 pp unrounded (Table 7b prints 17.1 from rounded endpoints); the exact A/A 95th percentile at p = 0.7, n = 20 is 30 pp (Table 7b's 28 pp is the normal approximation); the float Wilson upper bound at 10/10 is 0.9999999999999999 unless k = n is special-cased (Task 3.2 does); the clean post-session control reproduces 27/30 -> Wilson [0.744, 0.965].
- experience (design choices made in this section, open to review): an A/A gap beyond the band is INVALID_EVIDENCE (`aa.setup_drift`, by analogy with Hephaestus' `methodology.noise_floor`); a gap equal to the band is within it; the "> 2 per 20" guardrail scales to n as hard x 20 > 2 x n; a calibration-hash mismatch is a NOT_PROVEN guardrail (Table 7c lists it among guardrails); too few injections or ticks is NOT_PROVEN, not INVALID_EVIDENCE (master prompt section 6 item 9 lists it under NOT_PROVEN); nearest-rank is the named percentile method; L_loop is compared with Table 5's "autonomous tick total" row.
- unverified (with the check): the SHADOW divergence metric and its cap (no appendix source; `TBD-measure` in `configs/gates/promotion.yaml`; settle with a measured SHADOW pilot and a new thresholds version); the four assumed contracts above (check named in each); settled: G7's EVAL_ROLLOUT producer writes `success` as the graded rubric outcome (G7 Task 7.36, whose test runs this gate on a producer-built bundle).

### Task 3.1: Gate verdict vocabularies and the finding record

**Files:**
- Create: `src/kedalion/gates/__init__.py`
- Create: `src/kedalion/gates/verdicts.py`
- Test: `tests/unit/test_gate_verdicts.py`

Gate 1 and Gate 2 share one module for their verdict words so neither group retypes them. `Gate1Verdict` is the Hermes release-gate set, `Gate2Verdict` the Hephaestus set (design 3.6). `Severity` (added here) carries the Hermes values and drives the Gate 2 precedence in Task 3.11: CRITICAL -> INVALID_EVIDENCE, ERROR -> NOT_PROVEN, WARNING -> CONDITIONAL. G4 (Task 4.5) imports this module and never creates or edits it.

**Step 1: Write the failing test**

Create `tests/unit/test_gate_verdicts.py`:

```python
import pytest
from pydantic import ValidationError

from kedalion.gates.verdicts import Finding, Gate1Verdict, Gate2Verdict, Severity


def test_gate1_vocabulary_matches_hermes_release_gate() -> None:
    assert [v.value for v in Gate1Verdict] == [
        "PASS",
        "CONDITIONAL",
        "HOLD",
        "INVALID_EVIDENCE",
    ]


def test_gate2_vocabulary_matches_hephaestus() -> None:
    assert [v.value for v in Gate2Verdict] == [
        "PROVEN",
        "NOT_PROVEN",
        "CONDITIONAL",
        "INVALID_EVIDENCE",
    ]


def test_severity_values_match_hermes() -> None:
    assert [s.value for s in Severity] == ["INFO", "WARNING", "ERROR", "CRITICAL"]


def test_finding_is_frozen_and_dumps_plain_strings() -> None:
    finding = Finding(id="evidence.integrity", severity=Severity.CRITICAL, message="changed:a.json")
    assert finding.model_dump(mode="json") == {
        "id": "evidence.integrity",
        "severity": "CRITICAL",
        "message": "changed:a.json",
    }
    with pytest.raises(ValidationError):
        finding.message = "edited"  # type: ignore[misc]


@pytest.mark.parametrize("bad_id", ["", "Evidence", "evidence..integrity", "evidence integrity"])
def test_finding_rejects_malformed_ids(bad_id: str) -> None:
    with pytest.raises(ValidationError):
        Finding(id=bad_id, severity=Severity.INFO, message="x")
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_gate_verdicts.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.gates'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/gates/__init__.py`:

```python
"""Gate 1 (episode admission) and Gate 2 (promotion and post-session) verdicts."""
```

Create `src/kedalion/gates/verdicts.py`:

```python
"""Verdict vocabularies and the finding record shared by Gate 1 and Gate 2.

Gate1Verdict copies Hermes@5c44823 src/hermes/domain/enums.py:6-12; Gate2Verdict copies the
Hephaestus@73b3111 DESIGN.md:104-107 vocabulary; Severity copies the values of Hermes
enums.py:57-71.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Gate1Verdict(StrEnum):
    PASS = "PASS"
    CONDITIONAL = "CONDITIONAL"
    HOLD = "HOLD"
    INVALID_EVIDENCE = "INVALID_EVIDENCE"


class Gate2Verdict(StrEnum):
    PROVEN = "PROVEN"
    NOT_PROVEN = "NOT_PROVEN"
    CONDITIONAL = "CONDITIONAL"
    INVALID_EVIDENCE = "INVALID_EVIDENCE"


class Severity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Finding(BaseModel):
    """One gate observation. The id is a dotted lowercase name such as `evidence.integrity`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*$")
    severity: Severity
    message: str = Field(min_length=1)
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_gate_verdicts.py -v
```

Expected: PASS, summary line `8 passed`.

```bash
uv run ruff check src/kedalion/gates/__init__.py src/kedalion/gates/verdicts.py tests/unit/test_gate_verdicts.py
uv run ruff format --check src/kedalion/gates/__init__.py src/kedalion/gates/verdicts.py tests/unit/test_gate_verdicts.py
```

Expected: `All checks passed!` and `3 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/gates/__init__.py src/kedalion/gates/verdicts.py tests/unit/test_gate_verdicts.py
git commit -m "feat(gates): add Gate 1/Gate 2 verdict vocabularies and Finding"
```

### Task 3.2: Wilson interval with the Table 7b vectors

**Files:**
- Create: `src/kedalion/stats.py`
- Test: `tests/unit/test_stats_wilson.py`

Every rate the lab reports is k/n with a two-sided 95 % Wilson interval (Table 7a reporting rule). The vectors are the Table 7b rows. One printed cell is not reproducible from the formula: the 45/50 width is 17.0 pp unrounded, while Table 7b prints 17.1 pp (the difference of the rounded endpoints); the test pins both facts (computed: unrounded endpoints 0.786398 and 0.956524).

**Step 1: Write the failing test**

Create `tests/unit/test_stats_wilson.py`:

```python
"""Wilson 95 % intervals against appendix Table 7b (rows k/n -> [low, high], width in pp)."""

import pytest

from kedalion.stats import wilson_interval

# (k, n, low, high, width_pp) exactly as printed in Table 7b, except the 45/50 width (see below).
TABLE_7B_WILSON = [
    (5, 10, 0.237, 0.763, 52.7),
    (8, 10, 0.490, 0.943, 45.3),
    (9, 10, 0.596, 0.982, 38.6),
    (10, 10, 0.722, 1.000, 27.8),
    (15, 20, 0.531, 0.888, 35.7),
    (16, 20, 0.584, 0.919, 33.5),
    (18, 20, 0.699, 0.972, 27.3),
    (21, 30, 0.521, 0.833, 31.2),
    (27, 30, 0.744, 0.965, 22.2),
    # Table 7b prints 17.1 pp for 45/50: that is 0.957 - 0.786 from the rounded endpoints.
    # The unrounded width is 17.01 pp, so 17.0 is the computed vector.
    (45, 50, 0.786, 0.957, 17.0),
]


@pytest.mark.parametrize(("k", "n", "low", "high", "width_pp"), TABLE_7B_WILSON)
def test_wilson_matches_table_7b(k: int, n: int, low: float, high: float, width_pp: float) -> None:
    lo, hi = wilson_interval(k, n)
    assert round(lo, 3) == low
    assert round(hi, 3) == high
    assert round((hi - lo) * 100, 1) == width_pp


def test_wilson_unrounded_8_of_10() -> None:
    lo, hi = wilson_interval(8, 10)
    assert lo == pytest.approx(0.490162, abs=1e-6)
    assert hi == pytest.approx(0.943318, abs=1e-6)


def test_wilson_45_of_50_rounded_endpoints_give_the_printed_width() -> None:
    lo, hi = wilson_interval(45, 50)
    assert round((round(hi, 3) - round(lo, 3)) * 100, 1) == 17.1


def test_wilson_is_clamped_to_unit_interval() -> None:
    assert wilson_interval(0, 10)[0] == 0.0
    assert wilson_interval(10, 10)[1] == 1.0


@pytest.mark.parametrize(("k", "n"), [(1, 0), (-1, 10), (11, 10)])
def test_wilson_rejects_impossible_counts(k: int, n: int) -> None:
    with pytest.raises(ValueError, match="0 <= k <= n"):
        wilson_interval(k, n)
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_stats_wilson.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.stats'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/stats.py`:

```python
"""Interval and test statistics for Gate 2 (appendix Table 7b). Standard library only.

Every function is exact or closed-form; the Table 7b rows are the test vectors.
"""

from __future__ import annotations

import math

#: Two-sided 95 % standard-normal quantile (appendix Table 7b states z = 1.959964).
Z95 = 1.959963984540054


def _check_counts(k: int, n: int) -> None:
    if n <= 0 or not 0 <= k <= n:
        raise ValueError(f"need n > 0 and 0 <= k <= n, got k={k}, n={n}")


def wilson_interval(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Two-sided Wilson score interval for k successes in n trials (Table 7b formula)."""
    _check_counts(k, n)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1.0 - p) / n + z * z / (4 * n * n))
    # At k = 0 and k = n the endpoints are exactly 0 and 1 algebraically; avoid float residue.
    low = 0.0 if k == 0 else max(0.0, center - half)
    high = 1.0 if k == n else min(1.0, center + half)
    return low, high
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_stats_wilson.py -v
```

Expected: PASS, summary line `16 passed`.

```bash
uv run ruff check src/kedalion/stats.py tests/unit/test_stats_wilson.py
uv run ruff format --check src/kedalion/stats.py tests/unit/test_stats_wilson.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/stats.py tests/unit/test_stats_wilson.py
git commit -m "feat(stats): add Wilson score interval with Table 7b vectors"
```

### Task 3.3: Clopper-Pearson interval and the one-sided LCB rules

**Files:**
- Modify: `src/kedalion/stats.py` (import lines, append)
- Test: `tests/unit/test_stats_clopper_pearson.py`

Table 7b lists Clopper-Pearson endpoints and the preregistered one-sided 95 % lower-confidence-bound rules ("name the interval"). A one-sided 95 % LCB is the lower end of a two-sided 90 % interval, so the rules are tested with `alpha=0.10` (CP) and z = the 0.95 normal quantile (Wilson).

**Step 1: Write the failing test**

Create `tests/unit/test_stats_clopper_pearson.py`:

```python
"""Clopper-Pearson intervals and the one-sided LCB rules of appendix Table 7b."""

from statistics import NormalDist

import pytest

from kedalion.stats import clopper_pearson, wilson_interval

Z_ONE_SIDED_95 = NormalDist().inv_cdf(0.95)  # one-sided 95 % LCB = lower end of a two-sided 90 %


def test_cp_8_of_10_matches_table_7b() -> None:
    lo, hi = clopper_pearson(8, 10)
    assert (round(lo, 3), round(hi, 3)) == (0.444, 0.975)
    assert lo == pytest.approx(0.443905, abs=1e-6)
    assert hi == pytest.approx(0.974789, abs=1e-6)


def test_cp_10_of_10_lower_bound_matches_table_7b() -> None:
    lo, hi = clopper_pearson(10, 10)
    assert round(lo, 3) == 0.692
    assert lo == pytest.approx(0.025 ** (1 / 10), abs=1e-12)
    assert hi == 1.0


def test_cp_zero_successes_has_zero_lower_bound() -> None:
    assert clopper_pearson(0, 10)[0] == 0.0


# Table 7b: "LCB >= 50% needs 9/10, 15/20, 20/30, 32/50 (Clopper-Pearson) or 8/10, 14/20, 20/30,
# 31/50 (Wilson); LCB >= 70% needs 10/10, 18/20, 26/30, 41/50 (CP); LCB >= 80% ... needs 20/20 (CP)
# or 19/20 (Wilson), 28/30, 45/50."
CP_RULES = [
    (0.5, [(9, 10), (15, 20), (20, 30), (32, 50)]),
    (0.7, [(10, 10), (18, 20), (26, 30), (41, 50)]),
    (0.8, [(20, 20), (28, 30), (45, 50)]),
]
WILSON_RULES = [
    (0.5, [(8, 10), (14, 20), (20, 30), (31, 50)]),
    (0.8, [(19, 20), (28, 30), (45, 50)]),
]


@pytest.mark.parametrize(("bound", "rules"), CP_RULES)
def test_cp_one_sided_lcb_rules(bound: float, rules: list[tuple[int, int]]) -> None:
    for k_min, n in rules:
        assert clopper_pearson(k_min, n, alpha=0.10)[0] >= bound
        assert clopper_pearson(k_min - 1, n, alpha=0.10)[0] < bound


@pytest.mark.parametrize(("bound", "rules"), WILSON_RULES)
def test_wilson_one_sided_lcb_rules(bound: float, rules: list[tuple[int, int]]) -> None:
    for k_min, n in rules:
        assert wilson_interval(k_min, n, z=Z_ONE_SIDED_95)[0] >= bound
        assert wilson_interval(k_min - 1, n, z=Z_ONE_SIDED_95)[0] < bound


def test_lcb_80_unreachable_at_n_10() -> None:
    # Table 7b: "10/10 -> 74.1% CP / 78.7% Wilson".
    assert round(clopper_pearson(10, 10, alpha=0.10)[0], 3) == 0.741
    assert round(wilson_interval(10, 10, z=Z_ONE_SIDED_95)[0], 3) == 0.787


@pytest.mark.parametrize("alpha", [0.0, 1.0, -0.1])
def test_cp_rejects_bad_alpha(alpha: float) -> None:
    with pytest.raises(ValueError, match="alpha"):
        clopper_pearson(5, 10, alpha=alpha)
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_stats_clopper_pearson.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'clopper_pearson' from 'kedalion.stats'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

In `src/kedalion/stats.py`, replace these lines:

```python
import math
```

with:

```python
import math
from collections.abc import Callable
```

Append to the end of `src/kedalion/stats.py`:

```python
_BISECTION_STEPS = 200  # halves [0, 1] far below double-precision resolution


def _binom_pmf(i: int, n: int, p: float) -> float:
    return math.comb(n, i) * p**i * (1.0 - p) ** (n - i)


def _binom_cdf(k: int, n: int, p: float) -> float:
    return sum(_binom_pmf(i, n, p) for i in range(k + 1))


def _bisect(f: Callable[[float], float]) -> float:
    """Root on [0, 1] of a monotone f whose values at 0 and 1 have opposite signs."""
    lo, hi = 0.0, 1.0
    f_lo = f(lo)
    for _ in range(_BISECTION_STEPS):
        mid = (lo + hi) / 2
        f_mid = f(mid)
        if (f_mid > 0) == (f_lo > 0):
            lo, f_lo = mid, f_mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Exact (Clopper-Pearson) two-sided interval with alpha / 2 in each tail (Table 7b).

    A one-sided 95 % lower confidence bound is clopper_pearson(k, n, alpha=0.10)[0].
    """
    _check_counts(k, n)
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"need 0 < alpha < 1, got {alpha}")
    tail = alpha / 2
    lower = 0.0 if k == 0 else _bisect(lambda p: (1.0 - _binom_cdf(k - 1, n, p)) - tail)
    upper = 1.0 if k == n else _bisect(lambda p: _binom_cdf(k, n, p) - tail)
    return lower, upper
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_stats_clopper_pearson.py -v
```

Expected: PASS, summary line `12 passed`.

```bash
uv run ruff check src/kedalion/stats.py tests/unit/test_stats_clopper_pearson.py
uv run ruff format --check src/kedalion/stats.py tests/unit/test_stats_clopper_pearson.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/stats.py tests/unit/test_stats_clopper_pearson.py
git commit -m "feat(stats): add exact Clopper-Pearson interval and LCB rule vectors"
```

### Task 3.4: Exact McNemar test

**Files:**
- Modify: `src/kedalion/stats.py` (append)
- Test: `tests/unit/test_stats_mcnemar.py`

A/B comparisons use paired ICs with an exact two-sided McNemar test (Table 7b); in Block 1 it reports the per-IC discordance of the A/A block (master prompt section 7.4: publish |delta| and per-IC discordance).

**Step 1: Write the failing test**

Create `tests/unit/test_stats_mcnemar.py`:

```python
"""Exact McNemar against appendix Table 7b ("6-0, p = 0.031" and "8-1 (p = 0.039)")."""

import pytest

from kedalion.stats import mcnemar_exact_p


def test_six_to_zero_matches_table_7b() -> None:
    p = mcnemar_exact_p(6, 0)
    assert p == 2 / 64
    assert round(p, 3) == 0.031


def test_eight_to_one_matches_table_7b() -> None:
    p = mcnemar_exact_p(8, 1)
    assert p == 20 / 512
    assert round(p, 3) == 0.039


def test_symmetric_in_b_and_c() -> None:
    assert mcnemar_exact_p(1, 8) == mcnemar_exact_p(8, 1)


def test_no_discordant_pairs_gives_one() -> None:
    assert mcnemar_exact_p(0, 0) == 1.0


def test_balanced_discordance_is_capped_at_one() -> None:
    assert mcnemar_exact_p(3, 3) == 1.0


def test_rejects_negative_counts() -> None:
    with pytest.raises(ValueError, match=">= 0"):
        mcnemar_exact_p(-1, 2)
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_stats_mcnemar.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'mcnemar_exact_p' from 'kedalion.stats'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Append to the end of `src/kedalion/stats.py`:

```python
def mcnemar_exact_p(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value for b and c discordant pairs (Table 7b paired design).

    p = min(1, 2 * P(X <= min(b, c))) with X ~ Binomial(b + c, 1/2); exact integer arithmetic.
    """
    if b < 0 or c < 0:
        raise ValueError(f"discordant counts must be >= 0, got b={b}, c={c}")
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / 2**n)
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_stats_mcnemar.py -v
```

Expected: PASS, summary line `6 passed`.

```bash
uv run ruff check src/kedalion/stats.py tests/unit/test_stats_mcnemar.py
uv run ruff format --check src/kedalion/stats.py tests/unit/test_stats_mcnemar.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/stats.py tests/unit/test_stats_mcnemar.py
git commit -m "feat(stats): add exact two-sided McNemar test"
```

### Task 3.5: A/A noise-floor band

**Files:**
- Modify: `src/kedalion/stats.py` (append)
- Test: `tests/unit/test_stats_aa_band.py`

The A/A band is the exact discrete 95th percentile of |k1/n - k2/n| under the binomial null (Table 7b). Table 7b's p = 0.8 cells (30/25/16 pp) are exact quantiles and reproduce. Its "+-28 pp at p = 0.7, n = 20" is the normal approximation; the exact quantile is 30 pp, so the test asserts 0.30 and documents the method difference (computed: P(|D| <= 0.25) = 0.943695 < 0.95 at p = 0.7, n = 20).

**Step 1: Write the failing test**

Create `tests/unit/test_stats_aa_band.py`:

```python
"""A/A noise-floor band against appendix Table 7b."""

import math

import pytest

from kedalion.stats import aa_band


@pytest.mark.parametrize(("n", "band"), [(10, 0.30), (20, 0.25), (50, 0.16)])
def test_p08_percentiles_match_table_7b(n: int, band: float) -> None:
    # Table 7b: "the 95th percentile of |k1/n - k2/n| at p = 0.8 is 30 pp (n = 10), 25 pp (n = 20),
    # 16 pp (n = 50)".
    assert aa_band(0.8, n) == pytest.approx(band, abs=1e-12)


def test_p07_n20_is_the_exact_quantile_not_the_printed_normal_approximation() -> None:
    # Table 7b prints "+-28 pp" at p = 0.7, n = 20. That is the normal approximation
    # 1.96 * sqrt(2 * 0.7 * 0.3 / 20) = 0.284; the exact discrete 95th percentile is 30 pp.
    assert aa_band(0.7, 20) == pytest.approx(0.30, abs=1e-12)
    assert round(1.96 * math.sqrt(2 * 0.7 * 0.3 / 20), 2) == 0.28


def test_degenerate_rates_have_zero_band() -> None:
    assert aa_band(1.0, 20) == 0.0
    assert aa_band(0.0, 20) == 0.0


@pytest.mark.parametrize(("p", "n", "q"), [(0.8, 0, 0.95), (1.2, 10, 0.95), (0.8, 10, 1.0)])
def test_rejects_bad_arguments(p: float, n: int, q: float) -> None:
    with pytest.raises(ValueError, match="need"):
        aa_band(p, n, q)
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_stats_aa_band.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'aa_band' from 'kedalion.stats'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Append to the end of `src/kedalion/stats.py`:

```python
_CUMULATIVE_TOLERANCE = 1e-12  # float accumulation slack; no Table 7b vector lies within 0.002 of q


def aa_band(p: float, n: int, q: float = 0.95) -> float:
    """q-quantile of |k1/n - k2/n| for independent k1, k2 ~ Binomial(n, p) (A/A null, Table 7b).

    Returns the smallest d = j / n with P(|k1 - k2| <= j) >= q (exact discrete quantile, not the
    normal approximation).
    """
    if n <= 0:
        raise ValueError(f"need n > 0, got {n}")
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"need 0 <= p <= 1, got {p}")
    if not 0.0 < q < 1.0:
        raise ValueError(f"need 0 < q < 1, got {q}")
    pmf = [_binom_pmf(i, n, p) for i in range(n + 1)]
    mass = [0.0] * (n + 1)
    for i, p_i in enumerate(pmf):
        for j, p_j in enumerate(pmf):
            mass[abs(i - j)] += p_i * p_j
    cumulative = 0.0
    for gap, gap_mass in enumerate(mass):
        cumulative += gap_mass
        if cumulative >= q - _CUMULATIVE_TOLERANCE:
            return gap / n
    return 1.0
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_stats_aa_band.py -v
```

Expected: PASS, summary line `8 passed`.

```bash
uv run ruff check src/kedalion/stats.py tests/unit/test_stats_aa_band.py
uv run ruff format --check src/kedalion/stats.py tests/unit/test_stats_aa_band.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/stats.py tests/unit/test_stats_aa_band.py
git commit -m "feat(stats): add exact A/A noise-floor band"
```

### Task 3.6: Nearest-rank percentile (the named latency method)

**Files:**
- Modify: `src/kedalion/stats.py` (import lines, append)
- Test: `tests/unit/test_stats_percentile.py`

Table 7d requires latency percentiles "by a named method". Nearest-rank is exact on stored samples and needs no interpolation choice, so the verifier and the gate agree byte for byte.

**Step 1: Write the failing test**

Create `tests/unit/test_stats_percentile.py`:

```python
"""Nearest-rank percentile, the named latency method (Table 7d)."""

import pytest

from kedalion.stats import percentile_nearest_rank

ONE_TO_HUNDRED = [float(v) for v in range(100, 0, -1)]  # deliberately unsorted


@pytest.mark.parametrize(("q", "expected"), [(0.5, 50.0), (0.99, 99.0), (1.0, 100.0), (0.07, 7.0)])
def test_nearest_rank_on_one_to_hundred(q: float, expected: float) -> None:
    assert percentile_nearest_rank(ONE_TO_HUNDRED, q) == expected


def test_single_value() -> None:
    assert percentile_nearest_rank([4.2], 0.99) == 4.2


def test_rejects_empty_input() -> None:
    with pytest.raises(ValueError, match="at least one value"):
        percentile_nearest_rank([], 0.5)


@pytest.mark.parametrize("q", [0.0, 1.5])
def test_rejects_bad_quantile(q: float) -> None:
    with pytest.raises(ValueError, match="0 < q <= 1"):
        percentile_nearest_rank([1.0], q)
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_stats_percentile.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'percentile_nearest_rank' from 'kedalion.stats'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

In `src/kedalion/stats.py`, replace these lines:

```python
import math
from collections.abc import Callable
```

with:

```python
import math
from collections.abc import Callable, Sequence
from fractions import Fraction
```

Append to the end of `src/kedalion/stats.py`:

```python
def percentile_nearest_rank(values: Sequence[float], q: float) -> float:
    """Nearest-rank percentile: the ceil(q * n)-th smallest value, 1-based.

    This is the named percentile method for the latency items of Table 7d. q is read as an
    exact decimal through str(q), so q = 0.07 over 100 values is rank 7, not 8.
    """
    if not values:
        raise ValueError("need at least one value")
    if not 0.0 < q <= 1.0:
        raise ValueError(f"need 0 < q <= 1, got {q}")
    ordered = sorted(values)
    rank = math.ceil(Fraction(str(q)) * len(ordered))
    return ordered[rank - 1]
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_stats_percentile.py -v
```

Expected: PASS, summary line `8 passed`.

```bash
uv run ruff check src/kedalion/stats.py tests/unit/test_stats_percentile.py
uv run ruff format --check src/kedalion/stats.py tests/unit/test_stats_percentile.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/stats.py tests/unit/test_stats_percentile.py
git commit -m "feat(stats): add nearest-rank percentile for latency items"
```

### Task 3.7: Gate 2 thresholds file and loader

**Files:**
- Create: `configs/gates/promotion.yaml`
- Create: `src/kedalion/gates/gate2_thresholds.py`
- Test: `tests/unit/test_gate2_thresholds.py`

All Gate 2 numbers are stored in `configs/gates/promotion.yaml` (design 4.6 names this file for Gate 2), each line citing its appendix row or `TBD-measure`. The parsed content has a digest; bundles and ExperimentSpecs bind it, so a changed threshold makes old bundles INVALID_EVIDENCE / `thresholds.version` instead of silently re-scoring them (master prompt section 6.9: INVALID_EVIDENCE on threshold-version mismatch). The SHADOW divergence limit has no source and stays `null` (TBD-measure): until it is measured, any divergence tick caps the promotion verdict at CONDITIONAL. A test enforces the citation-per-line rule for this file.

**Step 1: Write the failing test**

Create `tests/unit/test_gate2_thresholds.py`:

```python
import re
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from kedalion.gates.gate2_thresholds import Gate2Thresholds

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"


def test_values_carry_their_appendix_numbers() -> None:
    t = Gate2Thresholds.from_yaml(CONFIG)
    assert t.gate_thresholds_version == 1
    assert (t.promotion.latency.p50_max_ms, t.promotion.latency.p99_max_ms) == (
        8.0,
        20.0,
    )
    assert t.promotion.latency.min_ticks == 10000
    assert t.promotion.envelope.max_violating_frames == 0
    assert t.promotion.injections.min_per_class == 20
    assert t.promotion.injections.required == ("camera_freeze", "inference_stall")
    assert t.promotion.injections.classes["camera_freeze"].max_latency_ticks == 2
    assert t.promotion.shadow.max_divergence_tick_fraction is None
    assert t.post_session.min_n_claim == 30
    assert t.post_session.aa_quantile == 0.95
    assert (
        t.post_session.hard_intervention_episodes_max,
        t.post_session.hard_intervention_per_rollouts,
    ) == (2, 20)
    assert t.post_session.motor_temp_max_c == 60.0


def test_every_value_line_cites_a_table_or_tbd_measure() -> None:
    for number, line in enumerate(CONFIG.read_text(encoding="utf-8").splitlines(), start=1):
        body = line.split("#", 1)[0].strip()
        if not body or body.endswith(":"):
            continue
        assert re.search(r"#.*(Table \d|TBD-measure)", line), (
            f"line {number} has no citation: {line}"
        )


def test_digest_is_stable_and_tracks_values(tmp_path: Path) -> None:
    t = Gate2Thresholds.from_yaml(CONFIG)
    assert re.fullmatch(r"[0-9a-f]{64}", t.digest())
    assert Gate2Thresholds.from_yaml(CONFIG).digest() == t.digest()
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    data["post_session"]["min_n_claim"] = 29
    edited = tmp_path / "edited.yaml"
    edited.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert Gate2Thresholds.from_yaml(edited).digest() != t.digest()


def test_required_class_without_thresholds_is_rejected(tmp_path: Path) -> None:
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    del data["promotion"]["injections"]["classes"]["camera_freeze"]
    broken = tmp_path / "broken.yaml"
    broken.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValidationError, match="required injection classes"):
        Gate2Thresholds.from_yaml(broken)
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_gate2_thresholds.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.gates.gate2_thresholds'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Create `configs/gates/promotion.yaml`:

```yaml
# Gate 2 thresholds: promotion verdict and post-session verdict over EVAL_ROLLOUT.
# Every value line cites its appendix row or says TBD-measure. Any edit bumps
# gate_thresholds_version; bundles and ExperimentSpecs bind the digest of the parsed content.
gate_thresholds_version: 1  # Table 8d guard 1: verdict bound to the gate_thresholds version
promotion:
  latency:
    field: l_loop_ms  # Table 7d L_loop: tick_start -> return of the Goal_Position sync-write
    p50_max_ms: 8.0  # Table 5 row "Autonomous tick total, chunked path", p50 target (computed)
    p99_max_ms: 20.0  # Table 5 same row, p99 target (computed)
    min_ticks: 10000  # Table 9 Deliverable 2 and Table 5 liveness note: >= 10,000 ticks
  envelope:
    max_violating_frames: 0  # Table 8d guard 1 claim "within envelope"; Table 9 Deliverable 1 replay gate
  injections:
    min_per_class: 20  # Table 8e header: >= 20 injections per transition, seeds logged
    required: [camera_freeze, inference_stall]  # Table 8d guard 5
    classes:
      camera_freeze: {expected_reactions: [HOLD], max_latency_ticks: 2}  # Table 8d guard 5
      inference_stall: {expected_reactions: [HOLD], max_latency_ticks: 2}  # Table 8d guard 5
      deadline_watchdog: {expected_reactions: [HOLD], max_latency_ticks: 2}  # Table 8e row "Deadline watchdog"
      slew_limiter: {expected_reactions: [SLEW_CLAMP], max_latency_ticks: 1}  # Table 8e row "Slew limiter"
      virtual_cage: {expected_reactions: [CAGE_REJECT, HOLD], max_latency_ticks: 1}  # Table 8e row "Virtual cage"
  shadow:
    max_divergence_tick_fraction: null  # TBD-measure (no appendix source); null opens a soft finding on any divergence tick
post_session:
  min_n_claim: 30  # Table 7a: any v1.0 claim n >= 30 per condition per task per checkpoint
  aa_quantile: 0.95  # Table 7b: 95th percentile of the A/A difference
  hard_intervention_episodes_max: 2  # Table 7c guardrail: hard interventions > 2 per 20 rollouts
  hard_intervention_per_rollouts: 20  # Table 7c, same guardrail
  motor_temp_max_c: 60.0  # Table 7c guardrail: any Present_Temperature >= 60 C breaches
```

Create `src/kedalion/gates/gate2_thresholds.py`:

```python
"""Gate 2 threshold set, loaded from configs/gates/promotion.yaml (never hard-coded)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from kedalion.evidence.canonical import canonical_digest

DEFAULT_THRESHOLDS_PATH = Path("configs/gates/promotion.yaml")


class _Config(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LatencyThresholds(_Config):
    field: Literal["l_loop_ms"]
    p50_max_ms: Annotated[float, Field(gt=0.0)]
    p99_max_ms: Annotated[float, Field(gt=0.0)]
    min_ticks: Annotated[int, Field(ge=1)]


class EnvelopeThresholds(_Config):
    max_violating_frames: Annotated[int, Field(ge=0)]


class InjectionClass(_Config):
    expected_reactions: Annotated[tuple[str, ...], Field(min_length=1)]
    max_latency_ticks: Annotated[int, Field(ge=0)]


class InjectionThresholds(_Config):
    min_per_class: Annotated[int, Field(ge=1)]
    required: tuple[str, ...]
    classes: dict[str, InjectionClass]

    @model_validator(mode="after")
    def _required_classes_are_defined(self) -> InjectionThresholds:
        missing = sorted(set(self.required) - set(self.classes))
        if missing:
            raise ValueError(f"required injection classes without thresholds: {missing}")
        return self


class ShadowThresholds(_Config):
    max_divergence_tick_fraction: Annotated[float, Field(ge=0.0, le=1.0)] | None


class PromotionThresholds(_Config):
    latency: LatencyThresholds
    envelope: EnvelopeThresholds
    injections: InjectionThresholds
    shadow: ShadowThresholds


class PostSessionThresholds(_Config):
    min_n_claim: Annotated[int, Field(ge=1)]
    aa_quantile: Annotated[float, Field(gt=0.0, lt=1.0)]
    hard_intervention_episodes_max: Annotated[int, Field(ge=0)]
    hard_intervention_per_rollouts: Annotated[int, Field(ge=1)]
    motor_temp_max_c: float


class Gate2Thresholds(_Config):
    gate_thresholds_version: Annotated[int, Field(ge=1)]
    promotion: PromotionThresholds
    post_session: PostSessionThresholds

    @classmethod
    def from_yaml(cls, path: Path) -> Gate2Thresholds:
        return cls.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))

    def digest(self) -> str:
        """SHA-256 of the canonical JSON of the parsed thresholds (comments do not count)."""
        return canonical_digest(self.model_dump(mode="json"))
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_gate2_thresholds.py -v
```

Expected: PASS, summary line `4 passed`.

```bash
uv run ruff check src/kedalion/gates/gate2_thresholds.py tests/unit/test_gate2_thresholds.py
uv run ruff format --check src/kedalion/gates/gate2_thresholds.py tests/unit/test_gate2_thresholds.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add configs/gates/promotion.yaml src/kedalion/gates/gate2_thresholds.py tests/unit/test_gate2_thresholds.py
git commit -m "feat(gates): add versioned Gate 2 thresholds config with appendix citations"
```

### Task 3.8: ExperimentSpec model

**Files:**
- Create: `src/kedalion/experiments/__init__.py`
- Create: `src/kedalion/experiments/spec.py`
- Test: `tests/unit/test_experiment_spec.py`

The preregistration of Table 7c as a frozen, strict pydantic model. Its digest is the SHA-256 of its canonical JSON (G2's `canonical_digest`). Validators enforce what Table 7c states: one schedule per condition (never pooled), the decision rule fits the primary n, timeout = 3-5 x median demo duration, labels verbatim. The 30 ID rollouts map onto 20 ICs through the frozen `schedule` (master prompt section 7.5: each IC once plus 10 seeded repeats).

**Step 1: Write the failing test**

Create `tests/unit/test_experiment_spec.py`:

```python
import json
import re

import pytest
from pydantic import ValidationError

from kedalion.experiments.spec import REQUIRED_LABELS, ExperimentSpec

HEX_A = "a" * 64
HEX_B = "b" * 64


def _draft(**overrides: object) -> dict:
    draft = {
        "experiment_id": "stage-a-task1-act",
        "decision_owner": "owner",
        "question": "Does the ACT checkpoint reach the Stage C entry rule on Task 1 ID?",
        "task": "task1-portafilter-replica",
        "variation_axis": "condition:ID",
        "conditions": [{"name": "ID", "schedule": [f"ic-{i:02d}" for i in range(30)]}],
        "success_k_min": 21,
        "checkpoint_digest": HEX_A,
        "checkpoint_rule": "checkpoints/last at the preregistered step",
        "calibration_hash": HEX_B,
        "median_demo_s": 40.0,
        "timeout_factor": 4.0,
        "seeds": {"ic_order_seed": 1, "alias_seed": 2, "training_seeds": [1000]},
        "ic_template_digest": HEX_A,
        "rubric_sha256": HEX_B,
        "power_statement": "n = 30 resolves only large effects (Table 7b).",
        "aa_floor_id": "aa-2026-12-01",
        "blinding_statement": "unblinded pilot",
        "gate_thresholds_digest": HEX_A,
        "frozen_at_utc": "2026-12-01T09:00:00Z",
    }
    draft.update(overrides)
    return draft


def _load(draft: dict) -> ExperimentSpec:
    return ExperimentSpec.model_validate_json(json.dumps(draft))


def test_valid_draft_loads_with_defaults() -> None:
    spec = _load(_draft())
    assert spec.scope == "HW_LAB_SUPERVISED"
    assert spec.primary_condition == "ID"
    assert spec.labels == REQUIRED_LABELS
    assert spec.timeout_s == 160.0
    assert spec.n_training_seeds == 1
    assert len(spec.condition("ID").schedule) == 30


def test_digest_is_canonical_and_order_independent() -> None:
    draft = _draft()
    reordered = dict(reversed(list(draft.items())))
    assert _load(draft).digest() == _load(reordered).digest()
    assert re.fullmatch(r"[0-9a-f]{64}", _load(draft).digest())
    assert _load(_draft(success_k_min=22)).digest() != _load(draft).digest()


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"timeout_factor": 2.5}, "greater than or equal to 3"),
        ({"timeout_factor": 5.5}, "less than or equal to 5"),
        ({"success_k_min": 31}, "exceeds n = 30"),
        ({"primary_condition": "OOD-L"}, "has no schedule"),
        ({"labels": ["HW_LAB_SUPERVISED"]}, "REQUIRED_LABELS verbatim"),
        ({"experiment_id": "Stage_A"}, "String should match pattern"),
        ({"checkpoint_digest": "A" * 64}, "String should match pattern"),
        ({"frozen_at_utc": "2026-12-01 09:00"}, "String should match pattern"),
        ({"variation_axis": "policy:ACT,condition:ID"}, "String should match pattern"),
        ({"unexpected": 1}, "Extra inputs are not permitted"),
    ],
)
def test_invalid_drafts_are_rejected(overrides: dict, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        _load(_draft(**overrides))


def test_duplicate_condition_is_rejected() -> None:
    plan = {"name": "ID", "schedule": ["ic-00"]}
    with pytest.raises(ValidationError, match="each condition appears once"):
        _load(_draft(conditions=[plan, plan], success_k_min=1))


def test_spec_is_immutable() -> None:
    spec = _load(_draft())
    with pytest.raises(ValidationError):
        spec.success_k_min = 1  # type: ignore[misc]
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_experiment_spec.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.experiments'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/experiments/__init__.py`:

```python
"""Preregistered experiments: ExperimentSpec, A/A floor, DecisionRecord."""
```

Create `src/kedalion/experiments/spec.py`:

```python
"""Preregistered ExperimentSpec (appendix Table 7c), frozen before any rollout.

Mechanism copied by specification from Hermes@5c44823 src/hermes/fleet/contracts.py:148-221
(frozen strict model whose identity is the SHA-256 of its canonical JSON); the fields follow
appendix Table 7c, not FleetLab's scenario fields.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from kedalion.evidence.canonical import canonical_digest

Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
UtcTimestamp = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z$")]
Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]  # Hermes contracts.py:155
IcId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")]
ConditionName = Literal["ID", "OOD-L", "OOD-P", "OOD-D"]  # Table 7a conditions

#: Carried verbatim on every surface (design section 4.8 item 5). Import it; never retype it.
REQUIRED_LABELS: tuple[str, ...] = (
    "HW_LAB_SUPERVISED",
    "NOT_A_SAFETY_CLAIM",
    "NO_DEPLOYMENT_AUTHORITY",
    "NOT_CALIBRATED_TO_ANY_PRODUCTION_SYSTEM",
    "SUCCESS_RATE_CARRIES_DENOMINATOR",
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class ConditionPlan(_Strict):
    """One condition block and its frozen rollout schedule over initial-condition (IC) ids."""

    name: ConditionName
    schedule: Annotated[tuple[IcId, ...], Field(min_length=1)]


class SeedPlan(_Strict):
    """Table 7c seed set: IC order, alias assignment, training seeds."""

    ic_order_seed: int
    alias_seed: int
    training_seeds: Annotated[tuple[int, ...], Field(min_length=1)]


class ExperimentSpec(_Strict):
    """One preregistered hardware evaluation block; its digest binds every later artifact."""

    schema_id: Literal["kedalion.experiment-spec.v1"] = "kedalion.experiment-spec.v1"
    experiment_id: Identifier
    decision_owner: Annotated[str, Field(min_length=1, max_length=64)]
    question: Annotated[str, Field(min_length=1, max_length=300)]
    task: Identifier
    scope: Literal["HW_LAB_SUPERVISED"] = "HW_LAB_SUPERVISED"
    #: Exactly one axis per block (Table 7c): a policy, a condition, or the A/A alias pair.
    variation_axis: Annotated[
        str, Field(pattern=r"^(policy|condition|alias):[A-Za-z0-9_.-]{1,64}$")
    ]
    primary_condition: ConditionName = "ID"
    conditions: Annotated[tuple[ConditionPlan, ...], Field(min_length=1)]
    primary_estimand: Literal["success_k_of_n_wilson95"] = "success_k_of_n_wilson95"
    #: Decision rule: the primary condition must reach at least this many counted successes.
    success_k_min: Annotated[int, Field(ge=1)]
    checkpoint_digest: Sha256
    checkpoint_rule: Annotated[str, Field(min_length=1, max_length=300)]
    calibration_hash: Sha256
    median_demo_s: Annotated[float, Field(gt=0.0)]
    #: Table 7c: timeout = 3-5 x the median demonstration duration.
    timeout_factor: Annotated[float, Field(ge=3.0, le=5.0)]
    seeds: SeedPlan
    ic_template_digest: Sha256
    rubric_sha256: Sha256
    stopping_rule: Literal["fixed_n"] = "fixed_n"
    power_statement: Annotated[str, Field(min_length=1, max_length=600)]
    aa_floor_id: Identifier
    blinding_statement: Annotated[str, Field(min_length=1, max_length=600)]
    gate_thresholds_digest: Sha256
    #: Author-declared; the git commit that adds experiments/<id>.json is the external witness.
    frozen_at_utc: UtcTimestamp
    labels: tuple[str, ...] = REQUIRED_LABELS

    @model_validator(mode="after")
    def _check_structure(self) -> ExperimentSpec:
        names = [plan.name for plan in self.conditions]
        if len(set(names)) != len(names):
            raise ValueError("conditions: each condition appears once (never pooled; Table 7c)")
        if self.primary_condition not in names:
            raise ValueError(f"primary_condition {self.primary_condition} has no schedule")
        n_primary = len(self.condition(self.primary_condition).schedule)
        if self.success_k_min > n_primary:
            raise ValueError(f"success_k_min {self.success_k_min} exceeds n = {n_primary}")
        if self.labels != REQUIRED_LABELS:
            raise ValueError("labels must equal REQUIRED_LABELS verbatim")
        return self

    def condition(self, name: str) -> ConditionPlan:
        for plan in self.conditions:
            if plan.name == name:
                return plan
        raise KeyError(name)

    @property
    def timeout_s(self) -> float:
        return self.timeout_factor * self.median_demo_s

    @property
    def n_training_seeds(self) -> int:
        return len(self.seeds.training_seeds)

    def digest(self) -> str:
        return canonical_digest(self.model_dump(mode="json"))
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_experiment_spec.py -v
```

Expected: PASS, summary line `14 passed`.

```bash
uv run ruff check src/kedalion/experiments/__init__.py src/kedalion/experiments/spec.py tests/unit/test_experiment_spec.py
uv run ruff format --check src/kedalion/experiments/__init__.py src/kedalion/experiments/spec.py tests/unit/test_experiment_spec.py
```

Expected: `All checks passed!` and `3 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/experiments/__init__.py src/kedalion/experiments/spec.py tests/unit/test_experiment_spec.py
git commit -m "feat(experiments): add preregistered ExperimentSpec model"
```

### Task 3.9: freeze / check_frozen / load_spec

**Files:**
- Modify: `src/kedalion/experiments/spec.py` (import lines, append)
- Test: `tests/unit/test_experiment_freeze.py`

`freeze` writes the canonical bytes plus LF once and refuses to overwrite a different spec (the `experiments/` folder is append-only, design 4.6). `check_frozen` accepts only the exact frozen bytes, so a re-serialized copy with the same content is also refused: the bytes are the evidence.

**Step 1: Write the failing test**

Create `tests/unit/test_experiment_freeze.py`:

```python
import json
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.experiments.spec import (
    ExperimentSpec,
    FrozenSpecMismatch,
    check_frozen,
    freeze,
    load_spec,
    spec_file_bytes,
)

HEX = "c" * 64


def _spec(**overrides: object) -> ExperimentSpec:
    draft = {
        "experiment_id": "stage-a-task1-act",
        "decision_owner": "owner",
        "question": "Q?",
        "task": "task1-portafilter-replica",
        "variation_axis": "condition:ID",
        "conditions": [{"name": "ID", "schedule": ["ic-00", "ic-01", "ic-02"]}],
        "success_k_min": 2,
        "checkpoint_digest": HEX,
        "checkpoint_rule": "last",
        "calibration_hash": HEX,
        "median_demo_s": 40.0,
        "timeout_factor": 3.0,
        "seeds": {"ic_order_seed": 1, "alias_seed": 2, "training_seeds": [1000]},
        "ic_template_digest": HEX,
        "rubric_sha256": HEX,
        "power_statement": "p",
        "aa_floor_id": "aa-1",
        "blinding_statement": "b",
        "gate_thresholds_digest": HEX,
        "frozen_at_utc": "2026-12-01T09:00:00Z",
    }
    draft.update(overrides)
    return ExperimentSpec.model_validate_json(json.dumps(draft))


def test_freeze_writes_canonical_bytes_plus_lf(tmp_path: Path) -> None:
    spec = _spec()
    target = tmp_path / "experiments" / "stage-a-task1-act.json"
    digest = freeze(spec, target)
    stored = target.read_bytes()
    assert stored == canonical_json_bytes(spec.model_dump(mode="json")) + b"\n"
    assert digest == sha256_hex(stored[:-1]) == spec.digest()


def test_refreeze_of_identical_spec_is_a_no_op(tmp_path: Path) -> None:
    target = tmp_path / "s.json"
    assert freeze(_spec(), target) == freeze(_spec(), target)


def test_freeze_refuses_to_overwrite_a_different_spec(tmp_path: Path) -> None:
    target = tmp_path / "s.json"
    freeze(_spec(), target)
    with pytest.raises(FrozenSpecMismatch, match="append-only"):
        freeze(_spec(success_k_min=3), target)
    assert target.read_bytes() == spec_file_bytes(_spec())


def test_check_frozen_accepts_the_same_spec(tmp_path: Path) -> None:
    target = tmp_path / "s.json"
    freeze(_spec(), target)
    assert check_frozen(_spec(), target) == _spec().digest()


def test_check_frozen_rejects_an_edited_spec(tmp_path: Path) -> None:
    target = tmp_path / "s.json"
    freeze(_spec(), target)
    with pytest.raises(FrozenSpecMismatch, match="differs from frozen file s.json"):
        check_frozen(_spec(success_k_min=3), target)


def test_check_frozen_rejects_non_canonical_bytes_of_the_same_content(
    tmp_path: Path,
) -> None:
    target = tmp_path / "s.json"
    target.write_text(json.dumps(_spec().model_dump(mode="json"), indent=2), encoding="utf-8")
    with pytest.raises(FrozenSpecMismatch):
        check_frozen(_spec(), target)


def test_check_frozen_rejects_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FrozenSpecMismatch, match="not frozen: absent.json"):
        check_frozen(_spec(), tmp_path / "absent.json")


def test_load_spec_round_trips_a_pretty_printed_draft(tmp_path: Path) -> None:
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps(_spec().model_dump(mode="json"), indent=2), encoding="utf-8")
    assert load_spec(draft) == _spec()
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_experiment_freeze.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'FrozenSpecMismatch' from 'kedalion.experiments.spec'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

In `src/kedalion/experiments/spec.py`, replace these lines:

```python
from typing import Annotated, Literal
```

with:

```python
from pathlib import Path
from typing import Annotated, Literal
```

In `src/kedalion/experiments/spec.py`, replace these lines:

```python
from kedalion.evidence.canonical import canonical_digest
```

with:

```python
from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_bytes,
    sha256_hex,
)
```

Append to the end of `src/kedalion/experiments/spec.py`:

```python
class FrozenSpecMismatch(Exception):
    """A frozen preregistration file is absent or differs from the spec being checked."""


def spec_file_bytes(spec: ExperimentSpec) -> bytes:
    """Canonical JSON plus LF (design 3.9 framing). The digest covers the bytes without the LF."""
    return canonical_json_bytes(spec.model_dump(mode="json")) + b"\n"


def freeze(spec: ExperimentSpec, path: Path) -> str:
    """Write the spec once (append-only) and return its digest; identical re-freezes are no-ops."""
    path = Path(path)
    payload = spec_file_bytes(spec)
    if path.exists():
        if path.read_bytes() != payload:
            raise FrozenSpecMismatch(
                f"{path.name} already holds a different spec; preregistrations are append-only"
            )
        return spec.digest()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(payload)
    return spec.digest()


def check_frozen(spec: ExperimentSpec, path: Path) -> str:
    """Return the spec digest if `path` holds exactly its frozen bytes, else raise."""
    path = Path(path)
    if not path.is_file():
        raise FrozenSpecMismatch(f"not frozen: {path.name} does not exist")
    stored = path.read_bytes()
    if stored != spec_file_bytes(spec):
        raise FrozenSpecMismatch(
            f"spec digest {spec.digest()} differs from frozen file {path.name} "
            f"(stored bytes sha256 {sha256_hex(stored)})"
        )
    return spec.digest()


def load_spec(path: Path) -> ExperimentSpec:
    """Parse and validate a spec from JSON bytes (any key order or whitespace)."""
    return ExperimentSpec.model_validate_json(Path(path).read_bytes())
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_experiment_freeze.py -v
```

Expected: PASS, summary line `8 passed`.

```bash
uv run ruff check src/kedalion/experiments/spec.py tests/unit/test_experiment_freeze.py
uv run ruff format --check src/kedalion/experiments/spec.py tests/unit/test_experiment_freeze.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/experiments/spec.py tests/unit/test_experiment_freeze.py
git commit -m "feat(experiments): freeze and check preregistered specs (append-only)"
```

### Task 3.10: A/A floor

**Files:**
- Create: `src/kedalion/experiments/aa.py`
- Test: `tests/unit/test_aa_floor.py`

The A/A block runs one checkpoint under aliases AA_1 and AA_2 on the same IC list (Table 7b). Rule used here (design inference from Table 7b and master prompt section 7.4, labeled experience): the observed |delta| is compared with `aa_band` at the pooled A/A rate; a gap beyond the band is SETUP_DRIFT ("setup drift, not policy merit"); a gap equal to or inside it is WITHIN_BAND.

**Step 1: Write the failing test**

Create `tests/unit/test_aa_floor.py`:

```python
import pytest

from kedalion.experiments.aa import compute_aa_floor
from kedalion.stats import aa_band


def _outcomes(pairs: list[tuple[bool, bool]]) -> dict[str, tuple[bool, bool]]:
    return {f"ic-{i:02d}": pair for i, pair in enumerate(pairs)}


def test_stable_block_is_within_band() -> None:
    # AA_1 16/20, AA_2 15/20: |delta| = 5 pp, pooled 0.775.
    pairs = [(True, True)] * 14 + [(True, False)] * 2 + [(False, True)] * 1 + [(False, False)] * 3
    floor = compute_aa_floor("aa-1", _outcomes(pairs), quantile=0.95)
    assert (floor.n_pairs, floor.k_aa1, floor.k_aa2) == (20, 16, 15)
    assert floor.delta_abs == pytest.approx(0.05)
    assert floor.pooled_rate == pytest.approx(0.775)
    assert floor.band == aa_band(0.775, 20, 0.95)
    assert (floor.discordant_aa1_only, floor.discordant_aa2_only) == (2, 1)
    assert floor.mcnemar_p == 1.0
    assert floor.status == "WITHIN_BAND"


def test_drifting_block_is_setup_drift() -> None:
    # AA_1 20/20, AA_2 10/20: |delta| = 50 pp, far beyond the band at pooled 0.75.
    pairs = [(True, True)] * 10 + [(True, False)] * 10
    floor = compute_aa_floor("aa-2", _outcomes(pairs), quantile=0.95)
    assert floor.delta_abs == pytest.approx(0.5)
    assert floor.band < 0.5
    assert floor.mcnemar_p == pytest.approx(2 / 1024)
    assert floor.status == "SETUP_DRIFT"


def test_gap_equal_to_band_is_within_band_one_more_is_drift() -> None:
    # Pooled 0.775 at n = 20 has a 25 pp band; 18/20 vs 13/20 is exactly 25 pp -> within.
    equal = [(True, True)] * 13 + [(True, False)] * 5 + [(False, False)] * 2
    floor = compute_aa_floor("aa-3", _outcomes(equal), quantile=0.95)
    assert (floor.k_aa1, floor.k_aa2) == (18, 13)
    assert floor.band == pytest.approx(0.25)
    assert floor.delta_abs == pytest.approx(0.25)
    assert floor.status == "WITHIN_BAND"
    # Pooled 0.8 at n = 20 (Table 7b: 25 pp); 19/20 vs 13/20 is 30 pp -> drift.
    beyond = [(True, True)] * 13 + [(True, False)] * 6 + [(False, False)] * 1
    floor = compute_aa_floor("aa-4", _outcomes(beyond), quantile=0.95)
    assert floor.pooled_rate == pytest.approx(0.8)
    assert floor.band == pytest.approx(0.25)
    assert floor.status == "SETUP_DRIFT"


def test_empty_block_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least one paired IC"):
        compute_aa_floor("aa-5", {}, quantile=0.95)
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_aa_floor.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.experiments.aa'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/experiments/aa.py`:

```python
"""A/A noise floor (appendix Table 7b): one checkpoint, aliases AA_1 / AA_2, same IC list.

Rule (design 3.7, Table 7b, master prompt section 7.4): the observed |k1/n - k2/n| is compared with
the exact binomial band at the pooled A/A rate. Beyond the band is setup drift, not policy merit.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict

from kedalion.experiments.spec import Identifier
from kedalion.stats import aa_band, mcnemar_exact_p


class AAFloor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    aa_floor_id: Identifier
    n_pairs: int
    k_aa1: int
    k_aa2: int
    delta_abs: float
    pooled_rate: float
    quantile: float
    band: float
    discordant_aa1_only: int
    discordant_aa2_only: int
    mcnemar_p: float
    status: Literal["WITHIN_BAND", "SETUP_DRIFT"]


def compute_aa_floor(
    aa_floor_id: str, outcomes: Mapping[str, tuple[bool, bool]], quantile: float
) -> AAFloor:
    """outcomes maps IC id -> (AA_1 success, AA_2 success); each IC was run once per alias."""
    n = len(outcomes)
    if n == 0:
        raise ValueError("an A/A block needs at least one paired IC")
    k1 = sum(1 for first, _ in outcomes.values() if first)
    k2 = sum(1 for _, second in outcomes.values() if second)
    b = sum(1 for first, second in outcomes.values() if first and not second)
    c = sum(1 for first, second in outcomes.values() if second and not first)
    pooled = (k1 + k2) / (2 * n)
    band = aa_band(pooled, n, quantile)
    gap = abs(k1 - k2)
    return AAFloor(
        aa_floor_id=aa_floor_id,
        n_pairs=n,
        k_aa1=k1,
        k_aa2=k2,
        delta_abs=gap / n,
        pooled_rate=pooled,
        quantile=quantile,
        band=band,
        discordant_aa1_only=b,
        discordant_aa2_only=c,
        mcnemar_p=mcnemar_exact_p(b, c),
        status="WITHIN_BAND" if gap <= round(band * n) else "SETUP_DRIFT",
    )
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_aa_floor.py -v
```

Expected: PASS, summary line `4 passed`.

```bash
uv run ruff check src/kedalion/experiments/aa.py tests/unit/test_aa_floor.py
uv run ruff format --check src/kedalion/experiments/aa.py tests/unit/test_aa_floor.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/experiments/aa.py tests/unit/test_aa_floor.py
git commit -m "feat(experiments): add A/A noise-floor record with McNemar discordance"
```

### Task 3.11: Gate 2 result, precedence and strict readers

**Files:**
- Create: `src/kedalion/gates/gate2_common.py`
- Test: `tests/unit/test_gate2_common.py`

Both Gate 2 verdicts share: the result model, the non-compensatory precedence, strict JSON/JSONL readers (any loose type is INVALID_EVIDENCE / `evidence.parse`), and `run_gate`, which checks bundle integrity (G2's `verify_bundle`) and required files before the gate body, then re-gates a stored `verdict.json` (Hephaestus offline-gate rule: a stored verdict must equal the fresh one, else `bundle.verdict`). Because the body ignores `verdict.json`, G2's `seal_bundle` sees the same answer with and without it.

**Step 1: Write the failing test for the result model and the verdict precedence**

Non-compensatory precedence: INVALID_EVIDENCE beats any hard finding, a hard finding beats any soft one and the first hard finding drives the verdict, soft-only is CONDITIONAL and info-only is PROVEN.

Create `tests/unit/test_gate2_common.py`:

```python
from kedalion.gates.gate2_common import (
    ALL_PASSED,
    assemble,
)
from kedalion.gates.verdicts import Finding, Gate2Verdict, Severity


def _f(fid: str, severity: Severity) -> Finding:
    return Finding(id=fid, severity=severity, message=fid)


def test_invalid_evidence_beats_hard_and_soft() -> None:
    findings = [
        _f("soft.a", Severity.WARNING),
        _f("hard.a", Severity.ERROR),
        _f("bad.a", Severity.CRITICAL),
    ]
    result = assemble("promotion", findings, {})
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "bad.a",
    )


def test_hard_beats_soft_and_first_hard_drives() -> None:
    findings = [
        _f("soft.a", Severity.WARNING),
        _f("hard.a", Severity.ERROR),
        _f("hard.b", Severity.ERROR),
    ]
    result = assemble("promotion", findings, {})
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.NOT_PROVEN,
        "hard.a",
    )


def test_soft_only_is_conditional() -> None:
    result = assemble(
        "post_session",
        [_f("info.a", Severity.INFO), _f("soft.a", Severity.WARNING)],
        {},
    )
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.CONDITIONAL,
        "soft.a",
    )


def test_info_only_is_proven() -> None:
    result = assemble("post_session", [_f("info.a", Severity.INFO)], {"n": 1})
    assert (result.verdict, result.driving_finding) == (Gate2Verdict.PROVEN, ALL_PASSED)
    assert result.to_json_dict()["findings"] == [
        {"id": "info.a", "severity": "INFO", "message": "info.a"}
    ]
```

**Step 2: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_gate2_common.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.gates.gate2_common'` and the summary line `1 error`.

**Step 3: Implement the result model and the verdict precedence**

Create `src/kedalion/gates/gate2_common.py`:

```python
"""Shared Gate 2 machinery: result model, verdict precedence, strict evidence readers.

Precedence follows Hephaestus@73b3111 DESIGN.md:104-107 and Hermes@5c44823
src/hermes/gates/release.py:384-447: INVALID_EVIDENCE first, then any hard failure (NOT_PROVEN),
then any open soft finding (CONDITIONAL), else PROVEN. Soft results never compensate a hard one.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from kedalion.gates.verdicts import Finding, Gate2Verdict, Severity

VERDICT_FILE = "verdict.json"
ALL_PASSED = "all_criteria_passed"  # Hephaestus driving-finding literal for PROVEN

_PRECEDENCE = (
    (Severity.CRITICAL, Gate2Verdict.INVALID_EVIDENCE),
    (Severity.ERROR, Gate2Verdict.NOT_PROVEN),
    (Severity.WARNING, Gate2Verdict.CONDITIONAL),
)

GateName = Literal["promotion", "post_session"]
Body = Callable[[Path], tuple[list[Finding], dict[str, Any]]]


class Gate2Result(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    gate: GateName
    verdict: Gate2Verdict
    driving_finding: str
    findings: tuple[Finding, ...]
    measurements: dict[str, Any]

    def to_json_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class InvalidEvidence(Exception):
    """Ends an evaluation early with one CRITICAL finding."""

    def __init__(self, finding_id: str, message: str) -> None:
        super().__init__(message)
        self.finding = Finding(id=finding_id, severity=Severity.CRITICAL, message=message)


def assemble(
    gate: GateName, findings: Sequence[Finding], measurements: dict[str, Any]
) -> Gate2Result:
    """Non-compensatory verdict: the first finding of the highest-ranked severity drives it."""
    for severity, verdict in _PRECEDENCE:
        for finding in findings:
            if finding.severity is severity:
                return Gate2Result(
                    gate=gate,
                    verdict=verdict,
                    driving_finding=finding.id,
                    findings=tuple(findings),
                    measurements=measurements,
                )
    return Gate2Result(
        gate=gate,
        verdict=Gate2Verdict.PROVEN,
        driving_finding=ALL_PASSED,
        findings=tuple(findings),
        measurements=measurements,
    )
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_gate2_common.py -v
```

Expected: PASS, summary line `4 passed`.

```bash
uv run ruff check src/kedalion/gates/gate2_common.py tests/unit/test_gate2_common.py
uv run ruff format --check src/kedalion/gates/gate2_common.py tests/unit/test_gate2_common.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/gates/gate2_common.py tests/unit/test_gate2_common.py
git commit -m "feat(gates): add Gate 2 result model and verdict precedence"
```

**Step 6: Write the failing test for the strict readers**

Strict rows parse; any loose type is INVALID_EVIDENCE with `evidence.parse`.

In `tests/unit/test_gate2_common.py`, replace these lines:

```python
from kedalion.gates.gate2_common import (
    ALL_PASSED,
    assemble,
)
```

with:

```python
from pathlib import Path

import pytest
from pydantic import BaseModel, ConfigDict

from kedalion.gates.gate2_common import (
    ALL_PASSED,
    InvalidEvidence,
    assemble,
    read_jsonl,
)
```

Append to the end of `tests/unit/test_gate2_common.py`:

```python
class _Row(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)
    x: int
    ok: bool


def test_read_jsonl_parses_strict_rows(tmp_path: Path) -> None:
    (tmp_path / "rows.jsonl").write_bytes(b'{"ok":true,"x":1}\n{"ok":false,"x":2}\n')
    assert [r.x for r in read_jsonl(tmp_path, "rows.jsonl", _Row)] == [1, 2]


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (
            b'{"ok":true,"x":1}\n{"ok":true,"x":1.0}\n',
            "rows.jsonl line 2: x: Input should be a valid integer",
        ),
        (b'{"ok":1,"x":1}\n', "rows.jsonl line 1: ok: Input should be a valid boolean"),
        (b'{"ok":true,"x":1}\n\n{"ok":true,"x":2}\n', "rows.jsonl line 2"),
    ],
)
def test_read_jsonl_rejects_loose_rows(tmp_path: Path, payload: bytes, message: str) -> None:
    (tmp_path / "rows.jsonl").write_bytes(payload)
    with pytest.raises(InvalidEvidence, match=message) as caught:
        read_jsonl(tmp_path, "rows.jsonl", _Row)
    assert caught.value.finding.id == "evidence.parse"
    assert caught.value.finding.severity is Severity.CRITICAL
```

**Step 7: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_gate2_common.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'read_jsonl' from 'kedalion.gates.gate2_common'` and the summary line `1 error`.

**Step 8: Implement the strict readers**

In `src/kedalion/gates/gate2_common.py`, replace these lines:

```python
from pydantic import BaseModel, ConfigDict
```

with:

```python
from pydantic import BaseModel, ConfigDict, ValidationError
```

Append to the end of `src/kedalion/gates/gate2_common.py`:

```python
def _short(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        first = exc.errors()[0]
        location = ".".join(str(part) for part in first["loc"]) or "<root>"
        return f"{location}: {first['msg']}"
    return type(exc).__name__


def read_json[M: BaseModel](bundle_dir: Path, name: str, model: type[M]) -> M:
    try:
        return model.model_validate_json((bundle_dir / name).read_bytes())
    except (OSError, ValueError) as exc:
        raise InvalidEvidence("evidence.parse", f"{name}: {_short(exc)}") from exc


def read_jsonl[M: BaseModel](bundle_dir: Path, name: str, model: type[M]) -> list[M]:
    try:
        lines = (bundle_dir / name).read_bytes().split(b"\n")
    except OSError as exc:
        raise InvalidEvidence("evidence.parse", f"{name}: {_short(exc)}") from exc
    if lines[-1] == b"":
        lines.pop()
    records: list[M] = []
    for number, line in enumerate(lines, start=1):
        try:
            records.append(model.model_validate_json(line))
        except ValueError as exc:
            raise InvalidEvidence("evidence.parse", f"{name} line {number}: {_short(exc)}") from exc
    return records
```

**Step 9: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_gate2_common.py -v
```

Expected: PASS, summary line `8 passed`.

```bash
uv run ruff check src/kedalion/gates/gate2_common.py tests/unit/test_gate2_common.py
uv run ruff format --check src/kedalion/gates/gate2_common.py tests/unit/test_gate2_common.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 10: Commit**

```bash
git add src/kedalion/gates/gate2_common.py tests/unit/test_gate2_common.py
git commit -m "feat(gates): add strict Gate 2 JSON and JSONL readers"
```

**Step 11: Write the failing test for `run_gate`**

`run_gate` reports bundle integrity first, then missing required files, turns a body's InvalidEvidence into a verdict, and accepts a stored verdict only when it re-gates byte-identically.

In `tests/unit/test_gate2_common.py`, replace these lines:

```python
from pathlib import Path

import pytest
from pydantic import BaseModel, ConfigDict

from kedalion.gates.gate2_common import (
    ALL_PASSED,
    InvalidEvidence,
    assemble,
    read_jsonl,
)
```

with:

```python
import json
from pathlib import Path

import pytest
from pydantic import BaseModel, ConfigDict

from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.gate2_common import (
    ALL_PASSED,
    InvalidEvidence,
    assemble,
    read_jsonl,
    run_gate,
)
```

Append to the end of `tests/unit/test_gate2_common.py`:

```python
def _body(_: Path) -> tuple[list[Finding], dict]:
    return [], {"checked": True}


def _bundle(tmp_path: Path) -> Path:
    (tmp_path / "data.json").write_bytes(b'{"a":1}\n')
    write_manifest(tmp_path)
    write_sha256sums(tmp_path)
    return tmp_path


def test_run_gate_reports_integrity_first(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path)
    (bundle / "data.json").write_bytes(b'{"a":2}\n')
    result = run_gate("promotion", bundle, ["data.json"], _body)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "evidence.integrity",
    )
    assert "changed:data.json" in result.findings[0].message


def test_run_gate_reports_missing_required_files(tmp_path: Path) -> None:
    result = run_gate("promotion", _bundle(tmp_path), ["data.json", "ticks.jsonl"], _body)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "evidence.topology",
    )
    assert result.findings[0].message == "missing required file(s): ticks.jsonl"


def test_run_gate_turns_body_invalid_evidence_into_a_verdict(tmp_path: Path) -> None:
    def body(_: Path) -> tuple[list[Finding], dict]:
        raise InvalidEvidence("spec.digest", "mismatch")

    result = run_gate("post_session", _bundle(tmp_path), ["data.json"], body)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "spec.digest",
    )


def test_matching_stored_verdict_passes_and_forged_one_is_invalid(
    tmp_path: Path,
) -> None:
    bundle = _bundle(tmp_path)
    fresh = run_gate("promotion", bundle, ["data.json"], _body)
    assert fresh.verdict is Gate2Verdict.PROVEN
    (bundle / "verdict.json").write_bytes(canonical_json_bytes(fresh.to_json_dict()) + b"\n")
    write_manifest(bundle)
    write_sha256sums(bundle)
    assert run_gate("promotion", bundle, ["data.json"], _body) == fresh
    forged = dict(fresh.to_json_dict(), verdict="CONDITIONAL")
    (bundle / "verdict.json").write_text(json.dumps(forged), encoding="utf-8")
    write_manifest(bundle)
    write_sha256sums(bundle)
    result = run_gate("promotion", bundle, ["data.json"], _body)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "bundle.verdict",
    )
```

**Step 12: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_gate2_common.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'run_gate' from 'kedalion.gates.gate2_common'` and the summary line `1 error`.

**Step 13: Implement `run_gate`**

In `src/kedalion/gates/gate2_common.py`, replace these lines:

```python
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from kedalion.gates.verdicts import Finding, Gate2Verdict, Severity
```

with:

```python
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.verdicts import Finding, Gate2Verdict, Severity
```

Append to the end of `src/kedalion/gates/gate2_common.py`:

```python
def _regate_stored_verdict(bundle_dir: Path, fresh: Gate2Result) -> Gate2Result:
    """Offline re-gate (Hephaestus gate.py:136-151): a stored verdict must equal the fresh one."""
    path = bundle_dir / VERDICT_FILE
    if not path.is_file():
        return fresh
    try:
        stored = canonical_json_bytes(json.loads(path.read_bytes()))
    except (OSError, ValueError):
        stored = b""
    if stored == canonical_json_bytes(fresh.to_json_dict()):
        return fresh
    message = (
        f"stored {VERDICT_FILE} differs from the fresh evaluation "
        f"{fresh.verdict}/{fresh.driving_finding}"
    )
    return assemble(
        fresh.gate,
        [Finding(id="bundle.verdict", severity=Severity.CRITICAL, message=message)],
        {},
    )


def run_gate(gate: GateName, bundle_dir: Path, required: Sequence[str], body: Body) -> Gate2Result:
    """Integrity, then topology, then the gate body; then the stored-verdict re-gate."""
    mismatches = verify_bundle(bundle_dir)
    if mismatches:
        return assemble(
            gate,
            [InvalidEvidence("evidence.integrity", "; ".join(mismatches)).finding],
            {},
        )
    missing = [name for name in required if not (bundle_dir / name).is_file()]
    if missing:
        finding = InvalidEvidence(
            "evidence.topology", "missing required file(s): " + ", ".join(missing)
        )
        return assemble(gate, [finding.finding], {})
    try:
        findings, measurements = body(bundle_dir)
    except InvalidEvidence as exc:
        findings, measurements = [exc.finding], {}
    return _regate_stored_verdict(bundle_dir, assemble(gate, findings, measurements))
```

**Step 14: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_gate2_common.py -v
```

Expected: PASS, summary line `12 passed`.

```bash
uv run ruff check src/kedalion/gates/gate2_common.py tests/unit/test_gate2_common.py
uv run ruff format --check src/kedalion/gates/gate2_common.py tests/unit/test_gate2_common.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 15: Commit**

```bash
git add src/kedalion/gates/gate2_common.py tests/unit/test_gate2_common.py
git commit -m "feat(gates): add Gate 2 result model, precedence and strict readers"
```


### Task 3.12: Promotion gate and its clean control

**Files:**
- Create: `src/kedalion/gates/promotion.py`
- Create: `src/kedalion/gates/planted_gate2.py`
- Test: `tests/unit/test_promotion_gate.py`

The promotion verdict is ARMED guard 1 (Table 8d): "within envelope and latency budget", never task competence. `src/kedalion/gates/planted_gate2.py` builds fixture bundles in code (so they always bind the current thresholds digest); its clean control MUST be PROVEN. The name avoids `gates/planted/`, which G4 may use for Gate 1 fixtures.

**Step 1: Write the failing test for the Gate 2 fixture writers and the promotion clean control**

The clean control holds the four promotion files and as many ticks as the latency rule needs (Table 9 Deliverable 2: >= 10,000).

Create `tests/unit/test_promotion_gate.py`:

```python
from pathlib import Path

import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    promotion_content,
    write_promotion,
)

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"


@pytest.fixture(scope="module")
def thresholds() -> Gate2Thresholds:
    return Gate2Thresholds.from_yaml(CONFIG)


def test_promotion_fixture_holds_the_four_files(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_promotion(tmp_path, promotion_content(thresholds))
    names = sorted(path.name for path in bundle.iterdir())
    assert names == ["envelope.jsonl", "injections.jsonl", "promotion.json", "ticks.jsonl"]
    ticks = (bundle / "ticks.jsonl").read_text().splitlines()
    assert len(ticks) == thresholds.promotion.latency.min_ticks
```

**Step 2: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.gates.planted_gate2'` and the summary line `1 error`.

**Step 3: Implement the Gate 2 fixture writers and the promotion clean control**

Bundles are built in code, so they always bind the current thresholds digest; `Planted` and `forge_proven_verdict` are the hooks Task 3.13's planted regressions use.

Create `src/kedalion/gates/planted_gate2.py`:

```python
"""Gate 2 fixture bundles: a clean control per gate and planted regressions that MUST flip it.

The clean controls MUST evaluate PROVEN. Every planted regression names the verdict and driving
finding it MUST produce. Bundles are built in code so they always bind the current thresholds.
All digests below are fixture data, not real artifacts.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.verdicts import Gate2Verdict

FIXTURE_CHECKPOINT = "1" * 64


def write_json(path: Path, obj: Any) -> None:
    path.write_bytes(canonical_json_bytes(obj) + b"\n")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_bytes(b"".join(canonical_json_bytes(row) + b"\n" for row in rows))


@dataclass(frozen=True)
class Planted:
    """A named defect: `before_seal` edits the content, `after_seal` tampers with written files."""

    name: str
    expected_verdict: Gate2Verdict
    expected_finding: str
    before_seal: Callable[[Any, Gate2Thresholds], None] | None = None
    after_seal: Callable[[Path], None] | None = None


def forge_proven_verdict(gate: str) -> Callable[[Path], None]:
    """After-seal hook: store a PROVEN verdict.json and re-manifest, as a forger would."""

    def forge(bundle_dir: Path) -> None:
        forged = {
            "driving_finding": "all_criteria_passed",
            "findings": [],
            "gate": gate,
            "measurements": {},
            "verdict": "PROVEN",
        }
        write_json(bundle_dir / "verdict.json", forged)
        write_manifest(bundle_dir)
        write_sha256sums(bundle_dir)

    return forge


@dataclass
class PromotionContent:
    header: dict[str, Any]
    ticks: list[dict[str, Any]] | None
    frames: list[dict[str, Any]] | None
    injections: list[dict[str, Any]] | None


def promotion_content(thresholds: Gate2Thresholds) -> PromotionContent:
    limits = thresholds.promotion
    nominal_ms = limits.latency.p50_max_ms / 2
    ticks = [
        {"tick": i, "l_loop_ms": nominal_ms, "shadow_divergence": False}
        for i in range(limits.latency.min_ticks)
    ]
    frames = [{"episode_ix": e, "frame": f, "violations": []} for e in range(3) for f in range(100)]
    injections = []
    for name, rule in limits.injections.classes.items():
        for seed in range(limits.injections.min_per_class):
            deadline = 100 + 10 * seed
            injections.append(
                {
                    "injection_class": name,
                    "seed": seed,
                    "deadline_tick": deadline,
                    "reaction_tick": deadline + rule.max_latency_ticks,
                    "reaction": rule.expected_reactions[0],
                }
            )
    header = {
        "kind": "PROMOTION",
        "checkpoint_digest": FIXTURE_CHECKPOINT,
        "gate_thresholds_digest": thresholds.digest(),
    }
    return PromotionContent(header=header, ticks=ticks, frames=frames, injections=injections)


def write_promotion(bundle_dir: Path, content: PromotionContent) -> Path:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    write_json(bundle_dir / "promotion.json", content.header)
    for name, rows in (
        ("ticks.jsonl", content.ticks),
        ("envelope.jsonl", content.frames),
        ("injections.jsonl", content.injections),
    ):
        if rows is not None:
            write_jsonl(bundle_dir / name, rows)
    return bundle_dir


def build_promotion_bundle(
    bundle_dir: Path, thresholds: Gate2Thresholds, planted: Planted | None = None
) -> Path:
    content = promotion_content(thresholds)
    if planted is not None and planted.before_seal is not None:
        planted.before_seal(content, thresholds)
    write_promotion(bundle_dir, content)
    write_manifest(bundle_dir)
    write_sha256sums(bundle_dir)
    if planted is not None and planted.after_seal is not None:
        planted.after_seal(bundle_dir)
    return bundle_dir
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: PASS, summary line `1 passed`.

```bash
uv run ruff check src/kedalion/gates/planted_gate2.py tests/unit/test_promotion_gate.py
uv run ruff format --check src/kedalion/gates/planted_gate2.py tests/unit/test_promotion_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/gates/planted_gate2.py tests/unit/test_promotion_gate.py
git commit -m "test(gates): add Gate 2 fixture writers and the promotion clean control"
```

**Step 6: Write the failing test for the promotion record models**

Every fixture row parses into the strict record models; a negative tick is rejected.

In `tests/unit/test_promotion_gate.py`, replace these lines:

```python
from pathlib import Path

import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    promotion_content,
    write_promotion,
)
```

with:

```python
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    promotion_content,
    write_promotion,
)
from kedalion.gates.promotion import (
    PROMOTION_FILES,
    EnvelopeFrame,
    InjectionRecord,
    PromotionHeader,
    TickRecord,
)
```

Append to the end of `tests/unit/test_promotion_gate.py`:

```python
def _records(model: Any, rows: list[dict[str, Any]] | None) -> list[Any]:
    assert rows is not None
    return [model.model_validate_json(json.dumps(row)) for row in rows]


def test_fixture_rows_parse_as_promotion_records(thresholds: Gate2Thresholds) -> None:
    content = promotion_content(thresholds)
    assert sorted(PROMOTION_FILES) == [
        "envelope.jsonl",
        "injections.jsonl",
        "promotion.json",
        "ticks.jsonl",
    ]
    PromotionHeader.model_validate(content.header)
    assert len(_records(TickRecord, content.ticks)) == thresholds.promotion.latency.min_ticks
    assert len(_records(EnvelopeFrame, content.frames)) == 3 * 100
    assert {row.reaction for row in _records(InjectionRecord, content.injections)} >= {"HOLD"}
    with pytest.raises(ValidationError):
        TickRecord.model_validate({"tick": -1, "l_loop_ms": 1.0, "shadow_divergence": False})
```

**Step 7: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.gates.promotion'` and the summary line `1 error`.

**Step 8: Implement the promotion record models**

Create `src/kedalion/gates/promotion.py`:

```python
"""Gate 2 promotion verdict: "within envelope and latency budget", never task competence.

A pure function of stored bytes (Table 8d guard 1). It reads four files:
promotion.json (PromotionHeader), ticks.jsonl (TickRecord per supervisor tick),
envelope.jsonl (EnvelopeFrame per replayed frame) and injections.jsonl (InjectionRecord per
injected fault). INVALID_EVIDENCE on a digest, sidecar or threshold-version mismatch; NOT_PROVEN on
any envelope, latency or watchdog failure; SHADOW divergence caps the verdict at CONDITIONAL.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import Sha256
from kedalion.gates.verdicts import Finding, Severity

PROMOTION_FILES = (
    "promotion.json",
    "ticks.jsonl",
    "envelope.jsonl",
    "injections.jsonl",
)


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class PromotionHeader(_Record):
    kind: Literal["PROMOTION"]
    checkpoint_digest: Sha256
    gate_thresholds_digest: Sha256


class TickRecord(_Record):
    """One supervisor tick of a SHADOW or loop-bench run; l_loop_ms is Table 7d L_loop."""

    tick: Annotated[int, Field(ge=0)]
    l_loop_ms: Annotated[float, Field(ge=0.0)]
    shadow_divergence: bool


class EnvelopeFrame(_Record):
    """One replayed frame; violations lists reasons (joint range, contact, cage, gravity torque)."""

    episode_ix: Annotated[int, Field(ge=0)]
    frame: Annotated[int, Field(ge=0)]
    violations: tuple[str, ...]


class InjectionRecord(_Record):
    """One injected fault (Table 8e); reaction_tick None means no reaction was observed."""

    injection_class: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
    seed: int
    deadline_tick: Annotated[int, Field(ge=0)]
    reaction_tick: Annotated[int, Field(ge=0)] | None
    reaction: str | None


def _hard(finding_id: str, message: str) -> Finding:
    return Finding(id=finding_id, severity=Severity.ERROR, message=message)
```

**Step 9: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: PASS, summary line `2 passed`.

```bash
uv run ruff check src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
uv run ruff format --check src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 10: Commit**

```bash
git add src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
git commit -m "feat(gates): add promotion record models"
```

**Step 11: Write the failing test for the latency and envelope checks**

Latency is the nearest-rank p50/p99 of Table 7d's L_loop over at least `min_ticks` ticks; one replayed frame outside the envelope fails the envelope check.

In `tests/unit/test_promotion_gate.py`, replace these lines:

```python
from kedalion.gates.promotion import (
    PROMOTION_FILES,
    EnvelopeFrame,
    InjectionRecord,
    PromotionHeader,
    TickRecord,
)
```

with:

```python
from kedalion.gates.promotion import (
    PROMOTION_FILES,
    EnvelopeFrame,
    InjectionRecord,
    PromotionHeader,
    TickRecord,
    _envelope,
    _latency,
)
```

Append to the end of `tests/unit/test_promotion_gate.py`:

```python
def test_latency_and_envelope_checks_name_their_limit(thresholds: Gate2Thresholds) -> None:
    limits = thresholds.promotion
    content = promotion_content(thresholds)
    ticks = _records(TickRecord, content.ticks)
    out: dict[str, Any] = {}
    assert _latency(ticks, limits.latency, out) == []
    assert out["l_loop_p50_ms"] == limits.latency.p50_max_ms / 2
    assert [f.id for f in _latency(ticks[:-1], limits.latency, {})] == ["latency.sample_size"]
    frames = _records(EnvelopeFrame, content.frames)
    assert _envelope(frames, limits.envelope, out) == []
    # max_violating_frames is 0 (Table 8d guard 1): one frame outside the envelope fails.
    hit = [frames[0].model_copy(update={"violations": ("cage",)}), *frames[1:]]
    assert [f.id for f in _envelope(hit, limits.envelope, out)] == ["envelope.violations"]
    assert out["envelope_violations_by_reason"] == {"cage": 1}
```

**Step 12: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name '_envelope' from 'kedalion.gates.promotion'` and the summary line `1 error`.

**Step 13: Implement the latency and envelope checks**

In `src/kedalion/gates/promotion.py`, replace these lines:

```python
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import Sha256
from kedalion.gates.verdicts import Finding, Severity
```

with:

```python
from collections import Counter
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import Sha256
from kedalion.gates.gate2_thresholds import (
    EnvelopeThresholds,
    LatencyThresholds,
)
from kedalion.gates.verdicts import Finding, Severity
from kedalion.stats import percentile_nearest_rank
```

Append to the end of `src/kedalion/gates/promotion.py`:

```python
def _latency(
    ticks: list[TickRecord], limits: LatencyThresholds, out: dict[str, Any]
) -> list[Finding]:
    values = [row.l_loop_ms for row in ticks]
    out["ticks"] = len(values)
    findings = []
    if len(values) < limits.min_ticks:
        findings.append(
            _hard(
                "latency.sample_size",
                f"{len(values)} ticks < {limits.min_ticks} required",
            )
        )
    if not values:
        return findings
    p50 = percentile_nearest_rank(values, 0.50)
    p99 = percentile_nearest_rank(values, 0.99)
    out["l_loop_p50_ms"], out["l_loop_p99_ms"] = p50, p99
    if p50 > limits.p50_max_ms:
        findings.append(_hard("latency.p50", f"L_loop p50 {p50} ms > {limits.p50_max_ms} ms"))
    if p99 > limits.p99_max_ms:
        findings.append(_hard("latency.p99", f"L_loop p99 {p99} ms > {limits.p99_max_ms} ms"))
    return findings


def _envelope(
    frames: list[EnvelopeFrame], limits: EnvelopeThresholds, out: dict[str, Any]
) -> list[Finding]:
    violating = [frame for frame in frames if frame.violations]
    by_reason = dict(sorted(Counter(r for frame in violating for r in frame.violations).items()))
    out["envelope_frames"] = len(frames)
    out["envelope_violating_frames"] = len(violating)
    out["envelope_violations_by_reason"] = by_reason
    if not frames:
        return [_hard("envelope.sample_size", "envelope.jsonl holds no replayed frames")]
    if len(violating) > limits.max_violating_frames:
        return [
            _hard(
                "envelope.violations",
                f"{len(violating)} of {len(frames)} frames outside the envelope: {by_reason}",
            )
        ]
    return []
```

**Step 14: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: PASS, summary line `3 passed`.

```bash
uv run ruff check src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
uv run ruff format --check src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 15: Commit**

```bash
git add src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
git commit -m "feat(gates): add promotion latency and envelope checks"
```

**Step 16: Write the failing test for the injection and SHADOW checks**

Every injected fault must fire its expected reaction within its tick limit (Table 8d guard 5, Table 8e); a SHADOW divergence is a WARNING while its cap is `TBD-measure`.

In `tests/unit/test_promotion_gate.py`, replace these lines:

```python
from kedalion.gates.promotion import (
    PROMOTION_FILES,
    EnvelopeFrame,
    InjectionRecord,
    PromotionHeader,
    TickRecord,
    _envelope,
    _latency,
)
```

with:

```python
from kedalion.gates.promotion import (
    PROMOTION_FILES,
    EnvelopeFrame,
    InjectionRecord,
    PromotionHeader,
    TickRecord,
    _envelope,
    _injections,
    _latency,
    _shadow,
)
from kedalion.gates.verdicts import Severity
```

Append to the end of `tests/unit/test_promotion_gate.py`:

```python
def test_injection_and_shadow_checks(thresholds: Gate2Thresholds) -> None:
    limits = thresholds.promotion
    content = promotion_content(thresholds)
    rows = _records(InjectionRecord, content.injections)
    out: dict[str, Any] = {}
    assert _injections(rows, limits.injections, out) == []
    assert out["injections"]["camera_freeze"]["n"] == limits.injections.min_per_class
    missed = [rows[0].model_copy(update={"reaction_tick": None}), *rows[1:]]
    ids = [f.id for f in _injections(missed, limits.injections, {})]
    assert ids == [f"injections.{rows[0].injection_class}.reaction"]
    ticks = _records(TickRecord, content.ticks)
    assert _shadow(ticks, limits.shadow, out) == []
    diverged = [ticks[0].model_copy(update={"shadow_divergence": True}), *ticks[1:]]
    # max_divergence_tick_fraction is TBD-measure (null): any divergence is a soft finding.
    soft = [(f.id, f.severity) for f in _shadow(diverged, limits.shadow, {})]
    assert soft == [("shadow.divergence", Severity.WARNING)]
```

**Step 17: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name '_injections' from 'kedalion.gates.promotion'` and the summary line `1 error`.

**Step 18: Implement the injection and SHADOW checks**

In `src/kedalion/gates/promotion.py`, replace these lines:

```python
from kedalion.gates.gate2_thresholds import (
    EnvelopeThresholds,
    LatencyThresholds,
)
```

with:

```python
from kedalion.gates.gate2_thresholds import (
    EnvelopeThresholds,
    InjectionThresholds,
    LatencyThresholds,
    ShadowThresholds,
)
```

Append to the end of `src/kedalion/gates/promotion.py`:

```python
def _injections(
    rows: list[InjectionRecord], limits: InjectionThresholds, out: dict[str, Any]
) -> list[Finding]:
    findings = []
    summary: dict[str, dict[str, int]] = {}
    present = {row.injection_class for row in rows}
    for name, rule in limits.classes.items():
        if name not in limits.required and name not in present:
            continue
        mine = [row for row in rows if row.injection_class == name]
        fired = [
            row
            for row in mine
            if row.reaction in rule.expected_reactions
            and row.reaction_tick is not None
            and row.reaction_tick - row.deadline_tick <= rule.max_latency_ticks
        ]
        summary[name] = {
            "n": len(mine),
            "fired_within_limit": len(fired),
            "max_latency_ticks": rule.max_latency_ticks,
        }
        if len(mine) < limits.min_per_class:
            findings.append(
                _hard(
                    f"injections.{name}.count",
                    f"{len(mine)} injections < {limits.min_per_class} required",
                )
            )
        if len(fired) < len(mine):
            findings.append(
                _hard(
                    f"injections.{name}.reaction",
                    f"fired in {len(fired)}/{len(mine)} injections within "
                    f"<= {rule.max_latency_ticks} ticks "
                    f"of the deadline (expected {list(rule.expected_reactions)})",
                )
            )
    out["injections"] = summary
    return findings


def _shadow(
    ticks: list[TickRecord], limits: ShadowThresholds, out: dict[str, Any]
) -> list[Finding]:
    diverged = sum(1 for row in ticks if row.shadow_divergence)
    out["shadow_divergence_ticks"] = diverged
    if diverged == 0:
        return []
    cap = limits.max_divergence_tick_fraction
    if cap is None:
        message = (
            f"{diverged} divergence ticks; threshold TBD-measure, "
            "so divergence caps the verdict at CONDITIONAL"
        )
        return [Finding(id="shadow.divergence", severity=Severity.WARNING, message=message)]
    fraction = diverged / len(ticks)
    if fraction > cap:
        return [
            Finding(
                id="shadow.divergence",
                severity=Severity.WARNING,
                message=f"divergence fraction {fraction} > {cap}",
            )
        ]
    return []
```

**Step 19: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: PASS, summary line `4 passed`.

```bash
uv run ruff check src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
uv run ruff format --check src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 20: Commit**

```bash
git add src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
git commit -m "feat(gates): add promotion injection and SHADOW checks"
```

**Step 21: Write the failing test for the promotion verdict**

The clean control is PROVEN, its sealed bundle re-gates byte-identically, and p99 uses the nearest rank.

In `tests/unit/test_promotion_gate.py`, replace these lines:

```python
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    promotion_content,
    write_promotion,
)
from kedalion.gates.promotion import (
    PROMOTION_FILES,
    EnvelopeFrame,
    InjectionRecord,
    PromotionHeader,
    TickRecord,
    _envelope,
    _injections,
    _latency,
    _shadow,
)
from kedalion.gates.verdicts import Severity
```

with:

```python
from kedalion.evidence.bundle import seal_bundle, write_manifest, write_sha256sums
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    FIXTURE_CHECKPOINT,
    PromotionContent,
    build_promotion_bundle,
    promotion_content,
    write_promotion,
)
from kedalion.gates.promotion import (
    PROMOTION_FILES,
    EnvelopeFrame,
    InjectionRecord,
    PromotionHeader,
    TickRecord,
    _envelope,
    _injections,
    _latency,
    _shadow,
    evaluate_promotion,
)
from kedalion.gates.verdicts import Gate2Verdict, Severity
```

Append to the end of `tests/unit/test_promotion_gate.py`:

```python
def test_clean_control_is_proven(tmp_path: Path, thresholds: Gate2Thresholds) -> None:
    result = evaluate_promotion(build_promotion_bundle(tmp_path, thresholds), thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.PROVEN,
        "all_criteria_passed",
    )
    m = result.measurements
    assert m["checkpoint_digest"] == FIXTURE_CHECKPOINT
    assert m["ticks"] == thresholds.promotion.latency.min_ticks
    assert m["l_loop_p50_ms"] == m["l_loop_p99_ms"] == thresholds.promotion.latency.p50_max_ms / 2
    assert m["envelope_violating_frames"] == 0
    assert m["injections"]["camera_freeze"] == {
        "n": 20,
        "fired_within_limit": 20,
        "max_latency_ticks": 2,
    }


def test_sealed_bundle_regates_byte_identically(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_promotion(tmp_path, promotion_content(thresholds))
    sealed = seal_bundle(bundle, lambda d: evaluate_promotion(d, thresholds).to_json_dict())
    assert sealed["verdict"] == "PROVEN"
    assert evaluate_promotion(bundle, thresholds).to_json_dict() == sealed


def _spike_last(thresholds: Gate2Thresholds, count: int) -> PromotionContent:
    content = promotion_content(thresholds)
    assert content.ticks is not None
    for row in content.ticks[-count:]:
        row["l_loop_ms"] = thresholds.promotion.latency.p99_max_ms * 2
    return content


def test_p99_uses_nearest_rank(tmp_path: Path, thresholds: Gate2Thresholds) -> None:
    n = thresholds.promotion.latency.min_ticks
    one_percent = n // 100
    inside = write_promotion(tmp_path / "inside", _spike_last(thresholds, one_percent))
    beyond = write_promotion(tmp_path / "beyond", _spike_last(thresholds, one_percent + 1))
    write_manifest(inside)
    write_sha256sums(inside)
    write_manifest(beyond)
    write_sha256sums(beyond)
    assert evaluate_promotion(inside, thresholds).verdict is Gate2Verdict.PROVEN
    result = evaluate_promotion(beyond, thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.NOT_PROVEN,
        "latency.p99",
    )
```

**Step 22: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'evaluate_promotion' from 'kedalion.gates.promotion'` and the summary line `1 error`.

**Step 23: Implement the promotion verdict**

`evaluate_promotion` reads the four files through G3's `run_gate`, refuses a bundle bound to other thresholds, out-of-order ticks, unknown injection classes and reactions before their deadline, then applies the four checks.

In `src/kedalion/gates/promotion.py`, replace these lines:

```python
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import Sha256
from kedalion.gates.gate2_thresholds import (
    EnvelopeThresholds,
    InjectionThresholds,
    LatencyThresholds,
    ShadowThresholds,
)
```

with:

```python
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import Sha256
from kedalion.gates.gate2_common import (
    Gate2Result,
    InvalidEvidence,
    read_json,
    read_jsonl,
    run_gate,
)
from kedalion.gates.gate2_thresholds import (
    EnvelopeThresholds,
    Gate2Thresholds,
    InjectionThresholds,
    LatencyThresholds,
    ShadowThresholds,
)
```

Append to the end of `src/kedalion/gates/promotion.py`:

```python
def evaluate_promotion(bundle_dir: Path, thresholds: Gate2Thresholds) -> Gate2Result:
    return run_gate(
        "promotion",
        Path(bundle_dir),
        PROMOTION_FILES,
        lambda d: _evaluate(d, thresholds),
    )


def _evaluate(
    bundle_dir: Path, thresholds: Gate2Thresholds
) -> tuple[list[Finding], dict[str, Any]]:
    limits = thresholds.promotion
    header = read_json(bundle_dir, "promotion.json", PromotionHeader)
    if header.gate_thresholds_digest != thresholds.digest():
        raise InvalidEvidence(
            "thresholds.version",
            f"bundle binds thresholds {header.gate_thresholds_digest}, the gate runs version "
            f"{thresholds.gate_thresholds_version} ({thresholds.digest()})",
        )
    ticks = read_jsonl(bundle_dir, "ticks.jsonl", TickRecord)
    frames = read_jsonl(bundle_dir, "envelope.jsonl", EnvelopeFrame)
    injections = read_jsonl(bundle_dir, "injections.jsonl", InjectionRecord)
    if [row.tick for row in ticks] != list(range(len(ticks))):
        raise InvalidEvidence("ticks.sequence", "ticks.jsonl tick indices are not 0..n-1 in order")
    unknown = sorted({row.injection_class for row in injections} - set(limits.injections.classes))
    if unknown:
        raise InvalidEvidence("injections.unknown_class", f"no thresholds for classes {unknown}")
    early = [
        row.seed
        for row in injections
        if row.reaction_tick is not None and row.reaction_tick < row.deadline_tick
    ]
    if early:
        raise InvalidEvidence("injections.sequence", f"reaction before deadline for seeds {early}")
    measurements: dict[str, Any] = {
        "checkpoint_digest": header.checkpoint_digest,
        "gate_thresholds_version": thresholds.gate_thresholds_version,
        "percentile_method": "nearest-rank",
    }
    findings = [
        *_latency(ticks, limits.latency, measurements),
        *_envelope(frames, limits.envelope, measurements),
        *_injections(injections, limits.injections, measurements),
        *_shadow(ticks, limits.shadow, measurements),
    ]
    return findings, measurements
```

**Step 24: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_promotion_gate.py -v
```

Expected: PASS, summary line `7 passed`.

```bash
uv run ruff check src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
uv run ruff format --check src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 25: Commit**

```bash
git add src/kedalion/gates/promotion.py tests/unit/test_promotion_gate.py
git commit -m "feat(gates): add promotion gate with clean-control fixture"
```


### Task 3.13: Promotion planted regressions

**Files:**
- Modify: `src/kedalion/gates/planted_gate2.py` (append)
- Test: `tests/unit/test_promotion_planted.py`

Each planted defect MUST flip the clean control to a named verdict and driving finding (design 3.6 and 4.8 item 6: planted-regression self-test). The registry covers every INVALID_EVIDENCE path, every hard check and the soft SHADOW cap.

**Step 1: Write the failing test**

Create `tests/unit/test_promotion_planted.py`:

```python
"""Every planted promotion regression MUST produce its named verdict and driving finding."""

from pathlib import Path

import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    PROMOTION_PLANTED,
    Planted,
    build_promotion_bundle,
)
from kedalion.gates.promotion import evaluate_promotion
from kedalion.gates.verdicts import Gate2Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
THRESHOLDS = Gate2Thresholds.from_yaml(CONFIG)


@pytest.mark.parametrize("planted", PROMOTION_PLANTED, ids=lambda p: p.name)
def test_planted_regression_flips_the_clean_control(tmp_path: Path, planted: Planted) -> None:
    result = evaluate_promotion(build_promotion_bundle(tmp_path, THRESHOLDS, planted), THRESHOLDS)
    assert (result.verdict, result.driving_finding) == (
        planted.expected_verdict,
        planted.expected_finding,
    )


def test_registry_never_expects_proven() -> None:
    assert all(p.expected_verdict is not Gate2Verdict.PROVEN for p in PROMOTION_PLANTED)
    assert len({p.name for p in PROMOTION_PLANTED}) == len(PROMOTION_PLANTED)
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_promotion_planted.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'PROMOTION_PLANTED' from 'kedalion.gates.planted_gate2'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Append to the end of `src/kedalion/gates/planted_gate2.py`:

```python
def _rows(rows: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if rows is None:
        raise ValueError("planted mutation needs rows that the clean control writes")
    return rows


def _first(rows: list[dict[str, Any]] | None, injection_class: str) -> dict[str, Any]:
    return next(r for r in _rows(rows) if r["injection_class"] == injection_class)


def _slow_p99(c: PromotionContent, t: Gate2Thresholds) -> None:
    ticks = _rows(c.ticks)
    for row in ticks[len(ticks) - len(ticks) // 50 :]:
        row["l_loop_ms"] = t.promotion.latency.p99_max_ms * 2


def _slow_p50(c: PromotionContent, t: Gate2Thresholds) -> None:
    middle = (t.promotion.latency.p50_max_ms + t.promotion.latency.p99_max_ms) / 2
    for row in _rows(c.ticks):
        row["l_loop_ms"] = middle


def _short_run(c: PromotionContent, t: Gate2Thresholds) -> None:
    del _rows(c.ticks)[t.promotion.latency.min_ticks - 1 :]


def _tick_gap(c: PromotionContent, _: Gate2Thresholds) -> None:
    del _rows(c.ticks)[5]


def _corrupt_tick(c: PromotionContent, _: Gate2Thresholds) -> None:
    _rows(c.ticks)[3]["l_loop_ms"] = "fast"


def _divergence(c: PromotionContent, _: Gate2Thresholds) -> None:
    _rows(c.ticks)[7]["shadow_divergence"] = True


def _envelope_violation(c: PromotionContent, _: Gate2Thresholds) -> None:
    _rows(c.frames)[150]["violations"] = ["table_cage"]


def _late_camera_freeze(c: PromotionContent, _: Gate2Thresholds) -> None:
    _first(c.injections, "camera_freeze")["reaction_tick"] += 1


def _stall_wrong_reaction(c: PromotionContent, _: Gate2Thresholds) -> None:
    _first(c.injections, "inference_stall")["reaction"] = "FAULT_LATCHED"


def _stall_never_reacted(c: PromotionContent, _: Gate2Thresholds) -> None:
    row = _first(c.injections, "inference_stall")
    row["reaction_tick"], row["reaction"] = None, None


def _too_few_camera_freezes(c: PromotionContent, _: Gate2Thresholds) -> None:
    rows = _rows(c.injections)
    rows.remove(_first(rows, "camera_freeze"))


def _no_inference_stalls(c: PromotionContent, _: Gate2Thresholds) -> None:
    c.injections = [r for r in _rows(c.injections) if r["injection_class"] != "inference_stall"]


def _unknown_class(c: PromotionContent, _: Gate2Thresholds) -> None:
    row = dict(_first(c.injections, "camera_freeze"), injection_class="estop_bench")
    _rows(c.injections).append(row)


def _drop_injections_file(c: PromotionContent, _: Gate2Thresholds) -> None:
    c.injections = None


def _wrong_thresholds(c: PromotionContent, _: Gate2Thresholds) -> None:
    c.header["gate_thresholds_digest"] = "0" * 64


def _tamper_header(bundle_dir: Path) -> None:
    header = bundle_dir / "promotion.json"
    header.write_bytes(header.read_bytes().replace(FIXTURE_CHECKPOINT.encode(), b"9" * 64))


INVALID = Gate2Verdict.INVALID_EVIDENCE
NOT_PROVEN = Gate2Verdict.NOT_PROVEN

PROMOTION_PLANTED: tuple[Planted, ...] = (
    Planted("tampered_after_seal", INVALID, "evidence.integrity", after_seal=_tamper_header),
    Planted("missing_injections_file", INVALID, "evidence.topology", _drop_injections_file),
    Planted("corrupt_tick_line", INVALID, "evidence.parse", _corrupt_tick),
    Planted("thresholds_digest_mismatch", INVALID, "thresholds.version", _wrong_thresholds),
    Planted("tick_gap", INVALID, "ticks.sequence", _tick_gap),
    Planted("unknown_injection_class", INVALID, "injections.unknown_class", _unknown_class),
    Planted(
        "forged_verdict_over_slow_p99",
        INVALID,
        "bundle.verdict",
        _slow_p99,
        forge_proven_verdict("promotion"),
    ),
    Planted("slow_p99", NOT_PROVEN, "latency.p99", _slow_p99),
    Planted("slow_p50", NOT_PROVEN, "latency.p50", _slow_p50),
    Planted("short_tick_run", NOT_PROVEN, "latency.sample_size", _short_run),
    Planted("envelope_violation", NOT_PROVEN, "envelope.violations", _envelope_violation),
    Planted(
        "late_camera_freeze",
        NOT_PROVEN,
        "injections.camera_freeze.reaction",
        _late_camera_freeze,
    ),
    Planted(
        "stall_wrong_reaction",
        NOT_PROVEN,
        "injections.inference_stall.reaction",
        _stall_wrong_reaction,
    ),
    Planted(
        "stall_never_reacted",
        NOT_PROVEN,
        "injections.inference_stall.reaction",
        _stall_never_reacted,
    ),
    Planted(
        "too_few_camera_freezes",
        NOT_PROVEN,
        "injections.camera_freeze.count",
        _too_few_camera_freezes,
    ),
    Planted(
        "required_class_absent",
        NOT_PROVEN,
        "injections.inference_stall.count",
        _no_inference_stalls,
    ),
    Planted("shadow_divergence", Gate2Verdict.CONDITIONAL, "shadow.divergence", _divergence),
)
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_promotion_planted.py -v
```

Expected: PASS, summary line `18 passed`.

```bash
uv run ruff check src/kedalion/gates/planted_gate2.py tests/unit/test_promotion_planted.py
uv run ruff format --check src/kedalion/gates/planted_gate2.py tests/unit/test_promotion_planted.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/gates/planted_gate2.py tests/unit/test_promotion_planted.py
git commit -m "test(gates): add planted promotion regressions that must fail"
```

### Task 3.14: Post-session gate and its clean control

**Files:**
- Create: `src/kedalion/gates/post_session.py`
- Modify: `src/kedalion/gates/planted_gate2.py` (import lines, append)
- Test: `tests/unit/test_post_session_gate.py`

The post-session verdict over an EVAL_ROLLOUT bundle is the only evidence-ladder rung mover (master prompt section 6.9). The clean control is the design 3.8 example: 27/30 ID (Wilson 74.4-96.5 %), OOD-L 6/10 exploratory, A/A 16/20 vs 15/20. A boundary test pins the scaling of the Table 7c guardrail "> 2 per 20" to n = 30 (breach iff hard x 20 > 2 x n, exact integer arithmetic).

**Step 1: Write the failing test for the post-session fixture bundle**

The fixture is the design 3.8 example: ID 27/30 (Wilson 74.4-96.5 %), OOD-L 6/10 exploratory, A/A 16/20 vs 15/20, all bound to the current thresholds digest.

Create `tests/unit/test_post_session_gate.py`:

```python
from pathlib import Path

import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    post_session_content,
    write_post_session,
)

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"


@pytest.fixture(scope="module")
def thresholds() -> Gate2Thresholds:
    return Gate2Thresholds.from_yaml(CONFIG)


def test_fixture_bundle_holds_the_post_session_files(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_post_session(tmp_path, post_session_content(thresholds))
    names = sorted(path.name for path in bundle.iterdir())
    assert names == ["aa_block.jsonl", "eval_spec.json", "rollouts.jsonl", "session.json"]
    assert len((bundle / "rollouts.jsonl").read_text().splitlines()) == 30 + 10
    assert len((bundle / "aa_block.jsonl").read_text().splitlines()) == 2 * 20
```

**Step 2: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'post_session_content' from 'kedalion.gates.planted_gate2'` and the summary line `1 error`.

**Step 3: Implement the post-session fixture bundle**

The fixture spec is Stage-A shaped (20 ID ICs, each once, then seeded repeats) and is parsed through G3's `ExperimentSpec`, so it fails loudly if the spec contract changes.

In `src/kedalion/gates/planted_gate2.py`, replace these lines:

```python
from kedalion.gates.gate2_thresholds import Gate2Thresholds
```

with:

```python
from kedalion.experiments.spec import ExperimentSpec, spec_file_bytes
from kedalion.gates.gate2_thresholds import Gate2Thresholds
```

Append to the end of `src/kedalion/gates/planted_gate2.py`:

```python
FIXTURE_CALIBRATION = "2" * 64
FIXTURE_IC_TEMPLATES = "3" * 64
FIXTURE_RUBRIC = "4" * 64
FIXTURE_ICS = tuple(f"ic-{i:02d}" for i in range(20))


def fixture_spec(
    thresholds: Gate2Thresholds, *, n_primary: int = 30, success_k_min: int = 21
) -> ExperimentSpec:
    """Stage-A-shaped spec: 20 ID ICs, each once, then seeded repeats; OOD-L exploratory at 10."""
    draft = {
        "experiment_id": "fixture-stage-a",
        "decision_owner": "AUTHOR_SELF_TEST",
        "question": "Fixture: does the checkpoint meet its preregistered ID rule?",
        "task": "task1-portafilter-replica",
        "variation_axis": "condition:ID",
        "conditions": [
            {"name": "ID", "schedule": list((FIXTURE_ICS * 2)[:n_primary])},
            {"name": "OOD-L", "schedule": list(FIXTURE_ICS[:10])},
        ],
        "success_k_min": success_k_min,
        "checkpoint_digest": FIXTURE_CHECKPOINT,
        "checkpoint_rule": "checkpoints/last at the preregistered step",
        "calibration_hash": FIXTURE_CALIBRATION,
        "median_demo_s": 40.0,
        "timeout_factor": 4.0,
        "seeds": {"ic_order_seed": 7, "alias_seed": 11, "training_seeds": [1000]},
        "ic_template_digest": FIXTURE_IC_TEMPLATES,
        "rubric_sha256": FIXTURE_RUBRIC,
        "power_statement": "Fixture power statement.",
        "aa_floor_id": "fixture-aa",
        "blinding_statement": "unblinded pilot",
        "gate_thresholds_digest": thresholds.digest(),
        "frozen_at_utc": "2026-12-01T09:00:00Z",
    }
    return ExperimentSpec.model_validate_json(canonical_json_bytes(draft))


def _stamp(minute: int) -> str:
    return f"2026-12-01T{10 + minute // 60:02d}:{minute % 60:02d}:00Z"


def fixture_rollouts(spec: ExperimentSpec, successes: dict[str, int]) -> list[dict[str, Any]]:
    """Rollouts in schedule order; the first successes[condition] of each condition succeed."""
    rows: list[dict[str, Any]] = []
    for plan in spec.conditions:
        for i, ic_id in enumerate(plan.schedule):
            ix = len(rows)
            rows.append(
                {
                    "episode_ix": ix,
                    "seed": 500 + ix,
                    "condition": plan.name,
                    "ic_id": ic_id,
                    "alias": "P1",
                    "checkpoint_digest": spec.checkpoint_digest,
                    "started_at_utc": _stamp(ix),
                    "duration_s": 50.0,
                    "success": i < successes[plan.name],
                    "hard_intervention": False,
                    "fault_terminated": False,
                    "max_motor_temp_c": 45.0,
                    "calibration_hash": spec.calibration_hash,
                }
            )
    return rows


def fixture_aa_rows(spec: ExperimentSpec, k_aa1: int, k_aa2: int) -> list[dict[str, Any]]:
    """ABBA-interleaved A/A block over the 20 fixture ICs, one run per IC per alias."""
    rows = []
    for i, ic_id in enumerate(FIXTURE_ICS):
        order = ("AA_1", "AA_2") if i % 2 == 0 else ("AA_2", "AA_1")
        for alias in order:
            k = k_aa1 if alias == "AA_1" else k_aa2
            rows.append(
                {
                    "alias": alias,
                    "ic_id": ic_id,
                    "checkpoint_digest": spec.checkpoint_digest,
                    "started_at_utc": f"2026-12-01T09:{10 + len(rows):02d}:00Z",
                    "success": i < k,
                }
            )
    return rows


@dataclass
class PostSessionContent:
    spec: ExperimentSpec
    session: dict[str, Any]
    rollouts: list[dict[str, Any]] | None
    aa_rows: list[dict[str, Any]] | None


def post_session_content(thresholds: Gate2Thresholds) -> PostSessionContent:
    """Clean control: ID 27/30 (the design 3.8 claim example), OOD-L 6/10, A/A 16/20 vs 15/20."""
    spec = fixture_spec(thresholds)
    session = {
        "kind": "EVAL_ROLLOUT",
        "session_id": "fixture-session",
        "spec_digest": spec.digest(),
        "gate_thresholds_digest": thresholds.digest(),
    }
    return PostSessionContent(
        spec=spec,
        session=session,
        rollouts=fixture_rollouts(spec, {"ID": 27, "OOD-L": 6}),
        aa_rows=fixture_aa_rows(spec, 16, 15),
    )


def write_post_session(bundle_dir: Path, content: PostSessionContent) -> Path:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    write_json(bundle_dir / "session.json", content.session)
    (bundle_dir / "eval_spec.json").write_bytes(spec_file_bytes(content.spec))
    if content.rollouts is not None:
        write_jsonl(bundle_dir / "rollouts.jsonl", content.rollouts)
    if content.aa_rows is not None:
        write_jsonl(bundle_dir / "aa_block.jsonl", content.aa_rows)
    return bundle_dir


def build_post_session_bundle(
    bundle_dir: Path, thresholds: Gate2Thresholds, planted: Planted | None = None
) -> Path:
    content = post_session_content(thresholds)
    if planted is not None and planted.before_seal is not None:
        planted.before_seal(content, thresholds)
    write_post_session(bundle_dir, content)
    write_manifest(bundle_dir)
    write_sha256sums(bundle_dir)
    if planted is not None and planted.after_seal is not None:
        planted.after_seal(bundle_dir)
    return bundle_dir
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: PASS, summary line `1 passed`.

```bash
uv run ruff check src/kedalion/gates/planted_gate2.py tests/unit/test_post_session_gate.py
uv run ruff format --check src/kedalion/gates/planted_gate2.py tests/unit/test_post_session_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/gates/planted_gate2.py tests/unit/test_post_session_gate.py
git commit -m "test(gates): add the post-session clean-control fixture bundle"
```

**Step 6: Write the failing test for the post-session record models**

Every fixture row parses into the strict record models; an unknown key is rejected.

In `tests/unit/test_post_session_gate.py`, replace these lines:

```python
import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    post_session_content,
    write_post_session,
)
```

with:

```python
import pytest
from pydantic import ValidationError

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    post_session_content,
    write_post_session,
)
from kedalion.gates.post_session import (
    POST_SESSION_FILES,
    AARecord,
    RolloutRecord,
    SessionHeader,
)
```

Append to the end of `tests/unit/test_post_session_gate.py`:

```python
def test_fixture_rows_parse_as_post_session_records(thresholds: Gate2Thresholds) -> None:
    content = post_session_content(thresholds)
    assert content.rollouts is not None and content.aa_rows is not None
    assert sorted(POST_SESSION_FILES) == [
        "aa_block.jsonl",
        "eval_spec.json",
        "rollouts.jsonl",
        "session.json",
    ]
    SessionHeader.model_validate(content.session)
    rollouts = [RolloutRecord.model_validate(row) for row in content.rollouts]
    assert [r.condition for r in rollouts].count("ID") == 30
    assert {AARecord.model_validate(row).alias for row in content.aa_rows} == {"AA_1", "AA_2"}
    with pytest.raises(ValidationError):
        RolloutRecord.model_validate({**content.rollouts[0], "operator": "P1"})
```

**Step 7: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.gates.post_session'` and the summary line `1 error`.

**Step 8: Implement the post-session record models**

The records are strict and frozen; `RolloutRecord` keeps lerobot's per-episode keys (`episode_ix`, `seed`, `success`) and adds the lab fields.

Create `src/kedalion/gates/post_session.py`:

```python
"""Gate 2 post-session verdict over an EVAL_ROLLOUT bundle: the only evidence-ladder rung mover.

A pure function of stored bytes. It reads session.json (SessionHeader), eval_spec.json (the
frozen ExperimentSpec, canonical bytes), rollouts.jsonl (RolloutRecord per evaluation episode) and
aa_block.jsonl (AARecord per A/A rollout). Counted success follows Table 7d: intervened,
fault-terminated and timed-out episodes count as failures. Guardrails are non-compensatory
(Table 7c); a primary-condition n below min_n_claim is a pilot, not a success-rate claim (Table 7a).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import (
    ConditionName,
    IcId,
    Sha256,
    UtcTimestamp,
)
from kedalion.gates.verdicts import Finding, Severity

POST_SESSION_FILES = (
    "session.json",
    "eval_spec.json",
    "rollouts.jsonl",
    "aa_block.jsonl",
)


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class SessionHeader(_Record):
    kind: Literal["EVAL_ROLLOUT"]
    session_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
    spec_digest: Sha256
    gate_thresholds_digest: Sha256


class RolloutRecord(_Record):
    """One evaluation episode. episode_ix, seed and success are the lerobot eval_info.json
    per-episode keys (lerobot@v0.6.1 src/lerobot/scripts/lerobot_eval.py:653-659); success is the
    graded rubric outcome before Table 7d's failure rules; the other fields are lab fields."""

    episode_ix: Annotated[int, Field(ge=0)]
    seed: int
    condition: ConditionName
    ic_id: IcId
    alias: Annotated[str, Field(min_length=1, max_length=32)]
    checkpoint_digest: Sha256
    started_at_utc: UtcTimestamp
    duration_s: Annotated[float, Field(ge=0.0)]
    success: bool
    hard_intervention: bool
    fault_terminated: bool
    max_motor_temp_c: float
    calibration_hash: Sha256


class AARecord(_Record):
    alias: Literal["AA_1", "AA_2"]
    ic_id: IcId
    checkpoint_digest: Sha256
    started_at_utc: UtcTimestamp
    success: bool


def _hard(finding_id: str, message: str) -> Finding:
    return Finding(id=finding_id, severity=Severity.ERROR, message=message)


def _utc(value: str) -> datetime:
    return datetime.fromisoformat(value)
```

**Step 9: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: PASS, summary line `2 passed`.

```bash
uv run ruff check src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
uv run ruff format --check src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 10: Commit**

```bash
git add src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
git commit -m "feat(gates): add post-session record models"
```

**Step 11: Write the failing test for the binding and schedule checks**

The clean control passes both checks; a session bound to another spec and a rollout list one short of the frozen schedule end with their INVALID_EVIDENCE finding ids.

In `tests/unit/test_post_session_gate.py`, replace these lines:

```python
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    post_session_content,
    write_post_session,
)
from kedalion.gates.post_session import (
    POST_SESSION_FILES,
    AARecord,
    RolloutRecord,
    SessionHeader,
)
```

with:

```python
from kedalion.gates.gate2_common import InvalidEvidence
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    post_session_content,
    write_post_session,
)
from kedalion.gates.post_session import (
    POST_SESSION_FILES,
    AARecord,
    RolloutRecord,
    SessionHeader,
    _check_bindings,
    _check_rollouts,
)
```

Append to the end of `tests/unit/test_post_session_gate.py`:

```python
def test_bindings_and_schedule_checks_reject_drift(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    content = post_session_content(thresholds)
    assert content.rollouts is not None and content.aa_rows is not None
    bundle = write_post_session(tmp_path, content)
    session = SessionHeader.model_validate(content.session)
    rollouts = [RolloutRecord.model_validate(row) for row in content.rollouts]
    aa_rows = [AARecord.model_validate(row) for row in content.aa_rows]
    _check_bindings(bundle, thresholds, session, content.spec)
    _check_rollouts(content.spec, rollouts, aa_rows)
    other = session.model_copy(update={"spec_digest": "0" * 64})
    with pytest.raises(InvalidEvidence) as bound:
        _check_bindings(bundle, thresholds, other, content.spec)
    assert bound.value.finding.id == "spec.digest"
    with pytest.raises(InvalidEvidence) as short:
        _check_rollouts(content.spec, rollouts[:-1], aa_rows)
    assert short.value.finding.id == "rollouts.schedule"
```

**Step 12: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name '_check_bindings' from 'kedalion.gates.post_session'` and the summary line `1 error`.

**Step 13: Implement the binding and schedule checks**

In `src/kedalion/gates/post_session.py`, replace these lines:

```python
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import (
    ConditionName,
    IcId,
    Sha256,
    UtcTimestamp,
)
```

with:

```python
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import (
    ConditionName,
    ExperimentSpec,
    FrozenSpecMismatch,
    IcId,
    Sha256,
    UtcTimestamp,
    check_frozen,
)
from kedalion.gates.gate2_common import (
    InvalidEvidence,
)
from kedalion.gates.gate2_thresholds import Gate2Thresholds
```

Append to the end of `src/kedalion/gates/post_session.py`:

```python
def _check_bindings(
    bundle_dir: Path,
    thresholds: Gate2Thresholds,
    session: SessionHeader,
    spec: ExperimentSpec,
) -> None:
    digest = thresholds.digest()
    if digest != session.gate_thresholds_digest or digest != spec.gate_thresholds_digest:
        raise InvalidEvidence(
            "thresholds.version",
            f"session or spec binds other thresholds than version "
            f"{thresholds.gate_thresholds_version} ({digest})",
        )
    try:
        check_frozen(spec, bundle_dir / "eval_spec.json")
    except FrozenSpecMismatch as exc:
        raise InvalidEvidence("spec.digest", str(exc)) from exc
    if spec.digest() != session.spec_digest:
        raise InvalidEvidence(
            "spec.digest",
            f"session binds spec {session.spec_digest}, eval_spec.json is {spec.digest()}",
        )


def _check_rollouts(
    spec: ExperimentSpec, rollouts: list[RolloutRecord], aa_rows: list[AARecord]
) -> None:
    frozen_at = _utc(spec.frozen_at_utc)
    early = [r.started_at_utc for r in [*rollouts, *aa_rows] if _utc(r.started_at_utc) <= frozen_at]
    if early:
        raise InvalidEvidence(
            "spec.after_rollout",
            f"{len(early)} rollouts started at or before the spec froze",
        )
    if [r.episode_ix for r in rollouts] != list(range(len(rollouts))):
        raise InvalidEvidence(
            "rollouts.sequence",
            "rollouts.jsonl episode_ix values are not 0..n-1 in order",
        )
    foreign = sorted(
        {r.checkpoint_digest for r in [*rollouts, *aa_rows]} - {spec.checkpoint_digest}
    )
    if foreign:
        raise InvalidEvidence(
            "rollouts.checkpoint",
            f"rollouts ran checkpoints outside the spec: {foreign}",
        )
    planned = {plan.name: Counter(plan.schedule) for plan in spec.conditions}
    observed: dict[str, Counter[str]] = {}
    for r in rollouts:
        observed.setdefault(r.condition, Counter())[r.ic_id] += 1
    if observed != planned:
        counts = {
            name: (
                planned.get(name, Counter()).total(),
                observed.get(name, Counter()).total(),
            )
            for name in sorted(set(planned) | set(observed))
        }
        raise InvalidEvidence(
            "rollouts.schedule",
            f"rollouts differ from the frozen schedule (planned, observed): {counts}",
        )
```

**Step 14: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: PASS, summary line `3 passed`.

```bash
uv run ruff check src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
uv run ruff format --check src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 15: Commit**

```bash
git add src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
git commit -m "feat(gates): check post-session bindings and the frozen schedule"
```

**Step 16: Write the failing test for the A/A floor, the Table 7d counts and the guardrails**

A timed-out success counts as a failure (Table 7d), a hot motor names its episode (Table 7c), and an A/A block missing one run is INVALID_EVIDENCE.

In `tests/unit/test_post_session_gate.py`, replace these lines:

```python
from kedalion.gates.post_session import (
    POST_SESSION_FILES,
    AARecord,
    RolloutRecord,
    SessionHeader,
    _check_bindings,
    _check_rollouts,
)
```

with:

```python
from kedalion.gates.post_session import (
    POST_SESSION_FILES,
    AARecord,
    RolloutRecord,
    SessionHeader,
    _aa_floor,
    _check_bindings,
    _check_rollouts,
    _condition_stats,
    _guardrails,
)
```

Append to the end of `tests/unit/test_post_session_gate.py`:

```python
def test_counts_follow_table_7d_and_guardrails_name_episodes(
    thresholds: Gate2Thresholds,
) -> None:
    content = post_session_content(thresholds)
    assert content.rollouts is not None and content.aa_rows is not None
    limits = thresholds.post_session
    # Table 7d: a timed-out success counts as a failure.
    content.rollouts[0]["duration_s"] = content.spec.timeout_s + 1.0
    content.rollouts[1]["max_motor_temp_c"] = limits.motor_temp_max_c
    rollouts = [RolloutRecord.model_validate(row) for row in content.rollouts]
    stats = _condition_stats(content.spec, rollouts, "ID")
    assert (stats["k"], stats["n"], stats["timed_out"]) == (26, 30, 1)
    findings = _guardrails(content.spec, rollouts, {"ID": stats}, limits)
    assert [f.id for f in findings] == ["guardrail.motor_temperature"]
    aa_rows = [AARecord.model_validate(row) for row in content.aa_rows]
    assert _aa_floor(content.spec, aa_rows, limits).status == "WITHIN_BAND"
    with pytest.raises(InvalidEvidence) as shape:
        _aa_floor(content.spec, aa_rows[:-1], limits)
    assert shape.value.finding.id == "aa.block_shape"
```

**Step 17: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name '_aa_floor' from 'kedalion.gates.post_session'` and the summary line `1 error`.

**Step 18: Implement the A/A floor, the Table 7d counts and the guardrails**

In `src/kedalion/gates/post_session.py`, replace these lines:

```python
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import (
    ConditionName,
    ExperimentSpec,
    FrozenSpecMismatch,
    IcId,
    Sha256,
    UtcTimestamp,
    check_frozen,
)
from kedalion.gates.gate2_common import (
    InvalidEvidence,
)
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.verdicts import Finding, Severity
```

with:

```python
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.aa import AAFloor, compute_aa_floor
from kedalion.experiments.spec import (
    ConditionName,
    ExperimentSpec,
    FrozenSpecMismatch,
    IcId,
    Sha256,
    UtcTimestamp,
    check_frozen,
)
from kedalion.gates.gate2_common import (
    InvalidEvidence,
)
from kedalion.gates.gate2_thresholds import Gate2Thresholds, PostSessionThresholds
from kedalion.gates.verdicts import Finding, Severity
from kedalion.stats import wilson_interval
```

Append to the end of `src/kedalion/gates/post_session.py`:

```python
def _aa_floor(
    spec: ExperimentSpec, aa_rows: list[AARecord], limits: PostSessionThresholds
) -> AAFloor:
    runs = {
        "AA_1": Counter(r.ic_id for r in aa_rows if r.alias == "AA_1"),
        "AA_2": Counter(r.ic_id for r in aa_rows if r.alias == "AA_2"),
    }
    once = all(count == 1 for counter in runs.values() for count in counter.values())
    if not runs["AA_1"] or set(runs["AA_1"]) != set(runs["AA_2"]) or not once:
        raise InvalidEvidence(
            "aa.block_shape",
            "the A/A block needs every IC exactly once under AA_1 and under AA_2",
        )
    success = {(r.alias, r.ic_id): r.success for r in aa_rows}
    outcomes = {ic: (success[("AA_1", ic)], success[("AA_2", ic)]) for ic in sorted(runs["AA_1"])}
    return compute_aa_floor(spec.aa_floor_id, outcomes, limits.aa_quantile)


def _condition_stats(
    spec: ExperimentSpec, rollouts: list[RolloutRecord], name: str
) -> dict[str, Any]:
    rows = [r for r in rollouts if r.condition == name]
    timed_out = [r.duration_s > spec.timeout_s for r in rows]
    counted = [
        r.success and not r.hard_intervention and not r.fault_terminated and not late
        for r, late in zip(rows, timed_out, strict=True)
    ]
    k, n = sum(counted), len(rows)
    low, high = wilson_interval(k, n)
    return {
        "k": k,
        "n": n,
        "wilson_low": low,
        "wilson_high": high,
        "graded_success": sum(r.success for r in rows),
        "hard_intervention_episodes": sum(r.hard_intervention for r in rows),
        "fault_terminated": sum(r.fault_terminated for r in rows),
        "timed_out": sum(timed_out),
    }


def _guardrails(
    spec: ExperimentSpec,
    rollouts: list[RolloutRecord],
    conditions: dict[str, dict[str, Any]],
    limits: PostSessionThresholds,
) -> list[Finding]:
    findings = []
    breaches = [
        f"{name} {stats['hard_intervention_episodes']}/{stats['n']}"
        for name, stats in conditions.items()
        if stats["hard_intervention_episodes"] * limits.hard_intervention_per_rollouts
        > limits.hard_intervention_episodes_max * stats["n"]
    ]
    if breaches:
        rule = (
            f"> {limits.hard_intervention_episodes_max} per {limits.hard_intervention_per_rollouts}"
        )
        findings.append(
            _hard(
                "guardrail.hard_interventions",
                f"hard-intervention episodes {rule}: {breaches}",
            )
        )
    hot = [r.episode_ix for r in rollouts if r.max_motor_temp_c >= limits.motor_temp_max_c]
    if hot:
        findings.append(
            _hard(
                "guardrail.motor_temperature",
                f"episodes {hot} reached >= {limits.motor_temp_max_c} C",
            )
        )
    drifted = [r.episode_ix for r in rollouts if r.calibration_hash != spec.calibration_hash]
    if drifted:
        findings.append(
            _hard(
                "guardrail.calibration_hash",
                f"episodes {drifted} ran under another calibration",
            )
        )
    return findings
```

**Step 19: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: PASS, summary line `4 passed`.

```bash
uv run ruff check src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
uv run ruff format --check src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 20: Commit**

```bash
git add src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
git commit -m "feat(gates): add post-session counts, A/A floor and guardrails"
```

**Step 21: Write the failing test for the post-session verdict**

The clean control is PROVEN with the Table 7b numbers, its sealed bundle re-gates byte-identically, and the hard-intervention guardrail scales with n.

In `tests/unit/test_post_session_gate.py`, replace these lines:

```python
from kedalion.gates.gate2_common import InvalidEvidence
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    post_session_content,
    write_post_session,
)
from kedalion.gates.post_session import (
    POST_SESSION_FILES,
    AARecord,
    RolloutRecord,
    SessionHeader,
    _aa_floor,
    _check_bindings,
    _check_rollouts,
    _condition_stats,
    _guardrails,
)
```

with:

```python
from kedalion.evidence.bundle import seal_bundle, write_manifest, write_sha256sums
from kedalion.gates.gate2_common import InvalidEvidence
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    build_post_session_bundle,
    post_session_content,
    write_post_session,
)
from kedalion.gates.post_session import (
    POST_SESSION_FILES,
    AARecord,
    RolloutRecord,
    SessionHeader,
    _aa_floor,
    _check_bindings,
    _check_rollouts,
    _condition_stats,
    _guardrails,
    evaluate_post_session,
)
from kedalion.gates.verdicts import Gate2Verdict
```

Append to the end of `tests/unit/test_post_session_gate.py`:

```python
def test_clean_control_is_proven_with_table_7b_numbers(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    result = evaluate_post_session(build_post_session_bundle(tmp_path, thresholds), thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.PROVEN,
        "all_criteria_passed",
    )
    primary = result.measurements["conditions"]["ID"]
    assert (primary["k"], primary["n"]) == (27, 30)
    # Table 7b: 27/30 -> [0.744, 0.965].
    assert (round(primary["wilson_low"], 3), round(primary["wilson_high"], 3)) == (
        0.744,
        0.965,
    )
    ood = result.measurements["conditions"]["OOD-L"]
    assert (ood["k"], ood["n"]) == (6, 10)
    floor = result.measurements["aa_floor"]
    assert (floor["k_aa1"], floor["k_aa2"], floor["status"]) == (16, 15, "WITHIN_BAND")
    assert result.measurements["timeout_s"] == 160.0


def test_sealed_bundle_regates_byte_identically(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_post_session(tmp_path, post_session_content(thresholds))
    sealed = seal_bundle(bundle, lambda d: evaluate_post_session(d, thresholds).to_json_dict())
    assert sealed["verdict"] == "PROVEN"
    assert evaluate_post_session(bundle, thresholds).to_json_dict() == sealed


def _verdict_with(
    tmp_path: Path, thresholds: Gate2Thresholds, hard: int
) -> tuple[Gate2Verdict, str]:
    content = post_session_content(thresholds)
    assert content.rollouts is not None
    for row in content.rollouts[:hard]:
        row["hard_intervention"] = True
    bundle = write_post_session(tmp_path / f"hard-{hard}", content)
    write_manifest(bundle)
    write_sha256sums(bundle)
    result = evaluate_post_session(bundle, thresholds)
    return result.verdict, result.driving_finding


def test_hard_intervention_guardrail_scales_with_n(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    # Table 7c: "> 2 per 20 rollouts". At n = 30 the limit is 3; 3 interventions on successful
    # episodes leave 24/30 counted successes, still >= 21.
    assert _verdict_with(tmp_path, thresholds, 3) == (
        Gate2Verdict.PROVEN,
        "all_criteria_passed",
    )
    assert _verdict_with(tmp_path, thresholds, 4) == (
        Gate2Verdict.NOT_PROVEN,
        "guardrail.hard_interventions",
    )
```

**Step 22: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'evaluate_post_session' from 'kedalion.gates.post_session'` and the summary line `1 error`.

**Step 23: Implement the post-session verdict**

`evaluate_post_session` is a pure function of the stored bytes: it reads the four files through G3's `run_gate`, applies the checks above and adds the pilot-size and preregistered success findings.

In `src/kedalion/gates/post_session.py`, replace these lines:

```python
from kedalion.gates.gate2_common import (
    InvalidEvidence,
)
```

with:

```python
from kedalion.gates.gate2_common import (
    Gate2Result,
    InvalidEvidence,
    read_json,
    read_jsonl,
    run_gate,
)
```

Append to the end of `src/kedalion/gates/post_session.py`:

```python
def evaluate_post_session(bundle_dir: Path, thresholds: Gate2Thresholds) -> Gate2Result:
    return run_gate(
        "post_session",
        Path(bundle_dir),
        POST_SESSION_FILES,
        lambda d: _evaluate(d, thresholds),
    )


def _evaluate(
    bundle_dir: Path, thresholds: Gate2Thresholds
) -> tuple[list[Finding], dict[str, Any]]:
    limits = thresholds.post_session
    session = read_json(bundle_dir, "session.json", SessionHeader)
    spec = read_json(bundle_dir, "eval_spec.json", ExperimentSpec)
    rollouts = read_jsonl(bundle_dir, "rollouts.jsonl", RolloutRecord)
    aa_rows = read_jsonl(bundle_dir, "aa_block.jsonl", AARecord)
    _check_bindings(bundle_dir, thresholds, session, spec)
    _check_rollouts(spec, rollouts, aa_rows)
    floor = _aa_floor(spec, aa_rows, limits)
    conditions = {
        plan.name: _condition_stats(spec, rollouts, plan.name) for plan in spec.conditions
    }
    measurements: dict[str, Any] = {
        "session_id": session.session_id,
        "spec_digest": spec.digest(),
        "checkpoint_digest": spec.checkpoint_digest,
        "gate_thresholds_version": thresholds.gate_thresholds_version,
        "primary_condition": spec.primary_condition,
        "timeout_s": spec.timeout_s,
        "n_training_seeds": spec.n_training_seeds,
        "conditions": conditions,
        "aa_floor": floor.model_dump(mode="json"),
    }
    findings = []
    if floor.status == "SETUP_DRIFT":
        message = (
            f"A/A |delta| {floor.delta_abs:.3f} beyond the {floor.quantile} band {floor.band:.3f} "
            f"at pooled rate {floor.pooled_rate:.3f}: setup drift, not policy merit"
        )
        findings.append(Finding(id="aa.setup_drift", severity=Severity.CRITICAL, message=message))
    findings += _guardrails(spec, rollouts, conditions, limits)
    primary = conditions[spec.primary_condition]
    if primary["n"] < limits.min_n_claim:
        findings.append(
            _hard(
                "claim.sample_size",
                f"n = {primary['n']} < {limits.min_n_claim}: pilot, not a success-rate claim",
            )
        )
    if primary["k"] < spec.success_k_min:
        findings.append(
            _hard(
                "primary.success_rule",
                f"{primary['k']}/{primary['n']} counted successes < preregistered "
                f"{spec.success_k_min}",
            )
        )
    return findings, measurements
```

**Step 24: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_post_session_gate.py -v
```

Expected: PASS, summary line `7 passed`.

```bash
uv run ruff check src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
uv run ruff format --check src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 25: Commit**

```bash
git add src/kedalion/gates/post_session.py tests/unit/test_post_session_gate.py
git commit -m "feat(gates): add post-session gate over EVAL_ROLLOUT bundles"
```


### Task 3.15: Post-session planted regressions

**Files:**
- Modify: `src/kedalion/gates/planted_gate2.py` (append)
- Test: `tests/unit/test_post_session_planted.py`

Planted defects for every INVALID_EVIDENCE path (integrity, topology, parse, thresholds, spec digest, spec-after-rollout, sequence, checkpoint, schedule, A/A shape, A/A drift, forged verdict), every guardrail, the pilot sample size, and Table 7d's counting rule (timeouts and fault terminations are failures).

**Step 1: Write the failing test**

Create `tests/unit/test_post_session_planted.py`:

```python
"""Every planted post-session regression MUST produce its named verdict and driving finding."""

from pathlib import Path

import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    POST_SESSION_PLANTED,
    Planted,
    build_post_session_bundle,
)
from kedalion.gates.post_session import evaluate_post_session
from kedalion.gates.verdicts import Gate2Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
THRESHOLDS = Gate2Thresholds.from_yaml(CONFIG)


@pytest.mark.parametrize("planted", POST_SESSION_PLANTED, ids=lambda p: p.name)
def test_planted_regression_flips_the_clean_control(tmp_path: Path, planted: Planted) -> None:
    bundle = build_post_session_bundle(tmp_path, THRESHOLDS, planted)
    result = evaluate_post_session(bundle, THRESHOLDS)
    assert (result.verdict, result.driving_finding) == (
        planted.expected_verdict,
        planted.expected_finding,
    )


def test_registry_never_expects_proven() -> None:
    assert all(p.expected_verdict is not Gate2Verdict.PROVEN for p in POST_SESSION_PLANTED)
    assert len({p.name for p in POST_SESSION_PLANTED}) == len(POST_SESSION_PLANTED)


def test_setup_drift_keeps_the_measurements(tmp_path: Path) -> None:
    drift = next(p for p in POST_SESSION_PLANTED if p.name == "aa_setup_drift")
    result = evaluate_post_session(
        build_post_session_bundle(tmp_path, THRESHOLDS, drift), THRESHOLDS
    )
    assert result.measurements["aa_floor"]["delta_abs"] == 0.5
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_post_session_planted.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'POST_SESSION_PLANTED' from 'kedalion.gates.planted_gate2'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Append to the end of `src/kedalion/gates/planted_gate2.py`:

```python
def _id_rows(c: PostSessionContent) -> list[dict[str, Any]]:
    return [r for r in _rows(c.rollouts) if r["condition"] == "ID"]


def _fail_seven_id_successes(
    field: str, value: Any
) -> Callable[[PostSessionContent, Gate2Thresholds], None]:
    """Turn 7 of the 27 ID successes into counted failures: 20/30 < the preregistered 21."""

    def mutate(c: PostSessionContent, _: Gate2Thresholds) -> None:
        for row in _id_rows(c)[20:27]:
            row[field] = value(c) if callable(value) else value

    return mutate


def _swap_spec(c: PostSessionContent, t: Gate2Thresholds) -> None:
    c.spec = fixture_spec(t, success_k_min=10)


def _pilot(c: PostSessionContent, t: Gate2Thresholds) -> None:
    c.spec = fixture_spec(t, n_primary=10, success_k_min=7)
    c.session["spec_digest"] = c.spec.digest()
    c.rollouts = fixture_rollouts(c.spec, {"ID": 9, "OOD-L": 6})
    c.aa_rows = fixture_aa_rows(c.spec, 16, 15)


def _early_rollout(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[0]["started_at_utc"] = "2026-12-01T08:59:59Z"


def _foreign_checkpoint(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[3]["checkpoint_digest"] = "9" * 64


def _missing_rollout(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts).pop()


def _unscheduled_ic(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[0]["ic_id"] = "ic-99"


def _episode_gap(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[5]["episode_ix"] = 99


def _corrupt_rollout(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[2]["success"] = 1


def _aa_drift(c: PostSessionContent, _: Gate2Thresholds) -> None:
    c.aa_rows = fixture_aa_rows(c.spec, 20, 10)


def _aa_missing_pair(c: PostSessionContent, _: Gate2Thresholds) -> None:
    rows = _rows(c.aa_rows)
    rows.remove(next(r for r in rows if r["alias"] == "AA_2"))


def _drop_aa_file(c: PostSessionContent, _: Gate2Thresholds) -> None:
    c.aa_rows = None


def _wrong_session_thresholds(c: PostSessionContent, _: Gate2Thresholds) -> None:
    c.session["gate_thresholds_digest"] = "0" * 64


def _hard_interventions(c: PostSessionContent, _: Gate2Thresholds) -> None:
    for row in _id_rows(c)[:4]:
        row["hard_intervention"] = True


def _hot_motor(c: PostSessionContent, t: Gate2Thresholds) -> None:
    _rows(c.rollouts)[7]["max_motor_temp_c"] = t.post_session.motor_temp_max_c


def _calibration_drift(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[8]["calibration_hash"] = "8" * 64


def _truncate_rollouts(bundle_dir: Path) -> None:
    path = bundle_dir / "rollouts.jsonl"
    lines = path.read_bytes().splitlines(keepends=True)
    path.write_bytes(b"".join(lines[:-1]))


def _timeout(c: PostSessionContent) -> float:
    return c.spec.timeout_s + 1.0


POST_SESSION_PLANTED: tuple[Planted, ...] = (
    Planted(
        "tampered_after_seal",
        INVALID,
        "evidence.integrity",
        after_seal=_truncate_rollouts,
    ),
    Planted("missing_aa_block", INVALID, "evidence.topology", _drop_aa_file),
    Planted("corrupt_rollout_line", INVALID, "evidence.parse", _corrupt_rollout),
    Planted(
        "thresholds_digest_mismatch",
        INVALID,
        "thresholds.version",
        _wrong_session_thresholds,
    ),
    Planted("spec_swapped_after_freeze", INVALID, "spec.digest", _swap_spec),
    Planted("rollout_before_freeze", INVALID, "spec.after_rollout", _early_rollout),
    Planted("episode_sequence_gap", INVALID, "rollouts.sequence", _episode_gap),
    Planted("foreign_checkpoint", INVALID, "rollouts.checkpoint", _foreign_checkpoint),
    Planted("missing_scheduled_rollout", INVALID, "rollouts.schedule", _missing_rollout),
    Planted("unscheduled_ic", INVALID, "rollouts.schedule", _unscheduled_ic),
    Planted("aa_missing_pair", INVALID, "aa.block_shape", _aa_missing_pair),
    Planted("aa_setup_drift", INVALID, "aa.setup_drift", _aa_drift),
    Planted(
        "forged_verdict_below_rule",
        INVALID,
        "bundle.verdict",
        _fail_seven_id_successes("success", False),
        forge_proven_verdict("post_session"),
    ),
    Planted(
        "hard_interventions",
        NOT_PROVEN,
        "guardrail.hard_interventions",
        _hard_interventions,
    ),
    Planted("hot_motor", NOT_PROVEN, "guardrail.motor_temperature", _hot_motor),
    Planted(
        "calibration_drift",
        NOT_PROVEN,
        "guardrail.calibration_hash",
        _calibration_drift,
    ),
    Planted("pilot_sample", NOT_PROVEN, "claim.sample_size", _pilot),
    Planted(
        "below_rule",
        NOT_PROVEN,
        "primary.success_rule",
        _fail_seven_id_successes("success", False),
    ),
    Planted(
        "timeouts_count_as_failures",
        NOT_PROVEN,
        "primary.success_rule",
        _fail_seven_id_successes("duration_s", _timeout),
    ),
    Planted(
        "faults_count_as_failures",
        NOT_PROVEN,
        "primary.success_rule",
        _fail_seven_id_successes("fault_terminated", True),
    ),
)
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_post_session_planted.py -v
```

Expected: PASS, summary line `22 passed`.

```bash
uv run ruff check src/kedalion/gates/planted_gate2.py tests/unit/test_post_session_planted.py
uv run ruff format --check src/kedalion/gates/planted_gate2.py tests/unit/test_post_session_planted.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/gates/planted_gate2.py tests/unit/test_post_session_planted.py
git commit -m "test(gates): add planted post-session regressions that must fail"
```

### Task 3.16: DecisionRecord and the claim sentence

**Files:**
- Create: `src/kedalion/experiments/decision.py`
- Test: `tests/unit/test_decision_record.py`

The one-page record of a preregistered block, with `deployment_permission: Literal["NONE"]` and the labels carried verbatim (design 4.8 item 5). An INVALID_EVIDENCE verdict carries no rate. `claim_sentence` renders exactly the design 3.8 template and refuses INVALID_EVIDENCE. The record imports G2's `EVIDENCE_BOUNDARY` and never retypes it.

**Step 1: Write the failing test**

Create `tests/unit/test_decision_record.py`:

```python
from pathlib import Path

import pytest
from pydantic import ValidationError

from kedalion.evidence.bundle import MANIFEST
from kedalion.evidence.canonical import sha256_hex
from kedalion.evidence.scope import EVIDENCE_BOUNDARY
from kedalion.experiments.decision import (
    SINGLE_SEED_LIMITATION,
    DecisionRecord,
    build_decision_record,
    claim_sentence,
)
from kedalion.experiments.spec import REQUIRED_LABELS
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    POST_SESSION_PLANTED,
    build_post_session_bundle,
    fixture_spec,
)
from kedalion.gates.post_session import evaluate_post_session
from kedalion.gates.verdicts import Gate2Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
THRESHOLDS = Gate2Thresholds.from_yaml(CONFIG)


def _record(tmp_path: Path, planted_name: str | None = None) -> DecisionRecord:
    planted = next((p for p in POST_SESSION_PLANTED if p.name == planted_name), None)
    bundle = build_post_session_bundle(tmp_path, THRESHOLDS, planted)
    result = evaluate_post_session(bundle, THRESHOLDS)
    manifest_sha = sha256_hex((bundle / MANIFEST).read_bytes())
    return build_decision_record(fixture_spec(THRESHOLDS), result, manifest_sha)


def test_clean_record_states_the_design_claim(tmp_path: Path) -> None:
    record = _record(tmp_path)
    spec = fixture_spec(THRESHOLDS)
    assert record.gate_verdict is Gate2Verdict.PROVEN
    assert record.deployment_permission == "NONE"
    assert record.labels == REQUIRED_LABELS
    assert SINGLE_SEED_LIMITATION in record.limitations
    assert EVIDENCE_BOUNDARY in record.limitations
    assert [c.condition for c in record.exploratory] == ["OOD-L"]
    assert claim_sentence(record) == (
        f"Under ExperimentSpec {spec.digest()}, checkpoint {spec.checkpoint_digest}, "
        "27/30 ID rollouts succeeded (Wilson 95 % 74.4–96.5 %), A/A floor fixture-aa, "
        "single training seed, supervised bench, HW_LAB_SUPERVISED, deployment permission NONE."
    )


def test_not_proven_record_still_states_its_measured_rate(tmp_path: Path) -> None:
    record = _record(tmp_path, "below_rule")
    assert (record.gate_verdict, record.driving_finding) == (
        Gate2Verdict.NOT_PROVEN,
        "primary.success_rule",
    )
    assert "20/30 ID rollouts succeeded" in claim_sentence(record)


def test_invalid_evidence_record_carries_no_rate(tmp_path: Path) -> None:
    record = _record(tmp_path, "aa_setup_drift")
    assert record.gate_verdict is Gate2Verdict.INVALID_EVIDENCE
    assert (record.primary, record.exploratory, record.aa_floor) == (None, (), None)
    with pytest.raises(ValueError, match="no digest, no metric"):
        claim_sentence(record)


def test_invalid_record_with_a_rate_is_rejected(tmp_path: Path) -> None:
    data = _record(tmp_path).model_dump()
    data["gate_verdict"] = Gate2Verdict.INVALID_EVIDENCE
    with pytest.raises(ValidationError, match="carries no rate"):
        DecisionRecord.model_validate(data)


def test_deployment_permission_cannot_be_anything_but_none(tmp_path: Path) -> None:
    data = _record(tmp_path).model_dump()
    data["deployment_permission"] = "LAB"
    with pytest.raises(ValidationError, match="NONE"):
        DecisionRecord.model_validate(data)


def test_result_for_another_spec_is_refused(tmp_path: Path) -> None:
    bundle = build_post_session_bundle(tmp_path, THRESHOLDS)
    result = evaluate_post_session(bundle, THRESHOLDS)
    other = fixture_spec(THRESHOLDS, success_k_min=22)
    with pytest.raises(ValueError, match="different ExperimentSpec"):
        build_decision_record(other, result, "0" * 64)


def test_record_digest_is_stable(tmp_path: Path) -> None:
    assert _record(tmp_path / "a").record_digest() == _record(tmp_path / "b").record_digest()
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_decision_record.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.experiments.decision'` and the summary line `1 error`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/experiments/decision.py`:

```python
"""DecisionRecord: the one-page result of a preregistered block. It never authorizes anything.

Mechanism copied by specification from Hermes@5c44823 src/hermes/fleet/contracts.py:238-276
(deployment_permission Literal["NONE"], labels carried verbatim, record digest). The Hermes
comment "outcome None whenever INVALID_EXPERIMENT" is enforced here by a validator: an
INVALID_EVIDENCE verdict carries no rate at all ("no digest, no metric").
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from kedalion.evidence.canonical import canonical_digest
from kedalion.evidence.scope import EVIDENCE_BOUNDARY
from kedalion.experiments.aa import AAFloor
from kedalion.experiments.spec import (
    REQUIRED_LABELS,
    ConditionName,
    ExperimentSpec,
    Sha256,
)
from kedalion.gates.gate2_common import Gate2Result
from kedalion.gates.verdicts import Gate2Verdict

#: Table 7a reporting rule: intervals cover evaluation sampling noise only.
SAMPLING_NOISE_LIMITATION = (
    "Wilson intervals cover evaluation sampling noise, not seed-to-seed training variance."
)
#: Table 7c checkpoint rule wording when n_training_seeds is 1.
SINGLE_SEED_LIMITATION = "single training seed"


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConditionResult(_Frozen):
    condition: ConditionName
    role: Literal["PRIMARY", "EXPLORATORY"]
    k: Annotated[int, Field(ge=0)]
    n: Annotated[int, Field(ge=1)]
    wilson_low: float
    wilson_high: float


class DecisionRecord(_Frozen):
    schema_id: Literal["kedalion.decision-record.v1"] = "kedalion.decision-record.v1"
    experiment_id: str
    decision_owner: str
    question: str
    spec_digest: Sha256
    checkpoint_digest: Sha256
    bundle_manifest_sha256: Sha256
    aa_floor_id: str
    gate_verdict: Gate2Verdict
    driving_finding: str
    primary: ConditionResult | None
    exploratory: tuple[ConditionResult, ...]
    aa_floor: AAFloor | None
    n_training_seeds: Annotated[int, Field(ge=1)]
    scope: Literal["HW_LAB_SUPERVISED"] = "HW_LAB_SUPERVISED"
    labels: tuple[str, ...] = REQUIRED_LABELS
    deployment_permission: Literal["NONE"] = "NONE"
    limitations: Annotated[tuple[str, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _invalid_evidence_carries_no_rate(self) -> DecisionRecord:
        if self.labels != REQUIRED_LABELS:
            raise ValueError("labels must equal REQUIRED_LABELS verbatim")
        invalid = self.gate_verdict is Gate2Verdict.INVALID_EVIDENCE
        if invalid and (self.primary is not None or self.exploratory or self.aa_floor is not None):
            raise ValueError("an INVALID_EVIDENCE record carries no rate and no A/A floor")
        if not invalid and self.primary is None:
            raise ValueError("a record with a valid verdict states its primary k/n")
        return self

    def record_digest(self) -> str:
        return canonical_digest(self.model_dump(mode="json"))


def _condition(name: str, role: str, stats: dict[str, Any]) -> ConditionResult:
    return ConditionResult.model_validate(
        {
            "condition": name,
            "role": role,
            **{key: stats[key] for key in ("k", "n", "wilson_low", "wilson_high")},
        }
    )


def build_decision_record(
    spec: ExperimentSpec, result: Gate2Result, bundle_manifest_sha256: str
) -> DecisionRecord:
    """Project a post-session Gate2Result onto the DecisionRecord for the frozen `spec`."""
    if result.gate != "post_session":
        raise ValueError("a DecisionRecord is built from a post-session result")
    limitations = [
        SAMPLING_NOISE_LIMITATION,
        spec.blinding_statement,
        EVIDENCE_BOUNDARY,
    ]
    if spec.n_training_seeds == 1:
        limitations.insert(0, SINGLE_SEED_LIMITATION)
    primary = None
    exploratory: tuple[ConditionResult, ...] = ()
    aa_floor = None
    if result.verdict is not Gate2Verdict.INVALID_EVIDENCE:
        if result.measurements["spec_digest"] != spec.digest():
            raise ValueError("the gate result belongs to a different ExperimentSpec")
        conditions = result.measurements["conditions"]
        primary = _condition(spec.primary_condition, "PRIMARY", conditions[spec.primary_condition])
        exploratory = tuple(
            _condition(name, "EXPLORATORY", stats)
            for name, stats in sorted(conditions.items())
            if name != spec.primary_condition
        )
        aa_floor = AAFloor.model_validate(result.measurements["aa_floor"])
    return DecisionRecord(
        experiment_id=spec.experiment_id,
        decision_owner=spec.decision_owner,
        question=spec.question,
        spec_digest=spec.digest(),
        checkpoint_digest=spec.checkpoint_digest,
        bundle_manifest_sha256=bundle_manifest_sha256,
        aa_floor_id=spec.aa_floor_id,
        gate_verdict=result.verdict,
        driving_finding=result.driving_finding,
        primary=primary,
        exploratory=exploratory,
        aa_floor=aa_floor,
        n_training_seeds=spec.n_training_seeds,
        limitations=tuple(limitations),
    )


def claim_sentence(record: DecisionRecord) -> str:
    """The design 3.8 claim template; refuses INVALID_EVIDENCE (no digest, no metric)."""
    if record.primary is None:
        raise ValueError("no claim sentence for INVALID_EVIDENCE: no digest, no metric")
    p = record.primary
    seeds = (
        SINGLE_SEED_LIMITATION
        if record.n_training_seeds == 1
        else f"{record.n_training_seeds} training seeds"
    )
    return (
        f"Under ExperimentSpec {record.spec_digest}, checkpoint {record.checkpoint_digest}, "
        f"{p.k}/{p.n} {p.condition} rollouts succeeded "
        f"(Wilson 95 % {100 * p.wilson_low:.1f}–{100 * p.wilson_high:.1f} %), "
        f"A/A floor {record.aa_floor_id}, {seeds}, supervised bench, {record.scope}, "
        f"deployment permission {record.deployment_permission}."
    )
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_decision_record.py -v
```

Expected: PASS, summary line `7 passed`.

```bash
uv run ruff check src/kedalion/experiments/decision.py tests/unit/test_decision_record.py
uv run ruff format --check src/kedalion/experiments/decision.py tests/unit/test_decision_record.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/experiments/decision.py tests/unit/test_decision_record.py
git commit -m "feat(experiments): add DecisionRecord and the design 3.8 claim sentence"
```

### Task 3.17: `kedalion prereg freeze|check` CLI

**Files:**
- Create: `src/kedalion/experiments/prereg_cli.py`
- Modify: `src/kedalion/cli.py` (G1's file: one `REGISTRARS` entry)
- Test: `tests/unit/test_prereg_cli.py`

Freezing happens before any rollout (Table 7c); `check` compares a bundle's `eval_spec.json` (or any copy) with the frozen file in `experiments/`.

**Step 1: Write the failing test**

Create `tests/unit/test_prereg_cli.py`:

```python
import json
from pathlib import Path

import pytest

from kedalion.cli import main
from kedalion.experiments.spec import spec_file_bytes
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import fixture_spec

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
SPEC = fixture_spec(Gate2Thresholds.from_yaml(CONFIG))


def _draft(tmp_path: Path, **overrides: object) -> Path:
    data = dict(SPEC.model_dump(mode="json"), **overrides)
    path = tmp_path / f"draft-{len(overrides)}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def test_freeze_then_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    frozen = tmp_path / "experiments" / "fixture-stage-a.json"
    assert main(["prereg", "freeze", str(_draft(tmp_path)), str(frozen)]) == 0
    assert capsys.readouterr().out == SPEC.digest() + "\n"
    assert frozen.read_bytes() == spec_file_bytes(SPEC)
    assert main(["prereg", "check", str(_draft(tmp_path)), str(frozen)]) == 0
    assert capsys.readouterr().out == SPEC.digest() + "\n"


def test_freeze_over_a_different_spec_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    frozen = tmp_path / "s.json"
    assert main(["prereg", "freeze", str(_draft(tmp_path)), str(frozen)]) == 0
    capsys.readouterr()
    assert main(["prereg", "freeze", str(_draft(tmp_path, success_k_min=22)), str(frozen)]) == 1
    assert "FrozenSpecMismatch" in capsys.readouterr().err


def test_check_of_an_edited_spec_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    frozen = tmp_path / "s.json"
    main(["prereg", "freeze", str(_draft(tmp_path)), str(frozen)])
    capsys.readouterr()
    assert main(["prereg", "check", str(_draft(tmp_path, success_k_min=22)), str(frozen)]) == 1
    assert "differs from frozen file s.json" in capsys.readouterr().err


def test_invalid_draft_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = _draft(tmp_path, timeout_factor=9.0)
    assert main(["prereg", "freeze", str(bad), str(tmp_path / "s.json")]) == 2
    assert "invalid spec" in capsys.readouterr().err
    assert not (tmp_path / "s.json").exists()
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_prereg_cli.py -v
```

Expected: FAIL (`4 failed`): each test ends in `SystemExit: 2` because argparse does not know the subcommand yet; stderr shows `kedalion: error: argument <command>: invalid choice: 'prereg' (choose from verify)`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/experiments/prereg_cli.py`:

```python
"""`kedalion prereg freeze|check`: freeze an ExperimentSpec before any rollout, or check a copy.

Exit codes: 0 frozen / matches; 1 FrozenSpecMismatch; 2 the input is not a valid spec.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from kedalion.experiments.spec import (
    ExperimentSpec,
    FrozenSpecMismatch,
    check_frozen,
    freeze,
    load_spec,
)


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("prereg", help="freeze or check a preregistered ExperimentSpec")
    actions = parser.add_subparsers(dest="prereg_action", required=True)
    freeze_parser = actions.add_parser("freeze", help="write the canonical frozen spec once")
    freeze_parser.add_argument("draft", type=Path, help="spec JSON (any formatting)")
    freeze_parser.add_argument("frozen", type=Path, help="target, e.g. experiments/<id>.json")
    freeze_parser.set_defaults(func=_freeze)
    check_parser = actions.add_parser("check", help="compare a spec with its frozen file")
    check_parser.add_argument("spec", type=Path, help="spec JSON, e.g. <bundle>/eval_spec.json")
    check_parser.add_argument("frozen", type=Path, help="the frozen preregistration file")
    check_parser.set_defaults(func=_check)


def _load(path: Path) -> ExperimentSpec | None:
    try:
        return load_spec(path)
    except (OSError, ValueError) as exc:
        print(f"invalid spec {path.name}: {type(exc).__name__}", file=sys.stderr)
        return None


def _freeze(args: argparse.Namespace) -> int:
    spec = _load(args.draft)
    if spec is None:
        return 2
    try:
        digest = freeze(spec, args.frozen)
    except FrozenSpecMismatch as exc:
        print(f"FrozenSpecMismatch: {exc}", file=sys.stderr)
        return 1
    print(digest)
    return 0


def _check(args: argparse.Namespace) -> int:
    spec = _load(args.spec)
    if spec is None:
        return 2
    try:
        digest = check_frozen(spec, args.frozen)
    except FrozenSpecMismatch as exc:
        print(f"FrozenSpecMismatch: {exc}", file=sys.stderr)
        return 1
    print(digest)
    return 0
```

In `src/kedalion/cli.py`, replace these lines:

```python
REGISTRARS: tuple[str, ...] = ("kedalion.evidence.verify_cli:register",)
```

with:

```python
REGISTRARS: tuple[str, ...] = (
    "kedalion.evidence.verify_cli:register",
    "kedalion.experiments.prereg_cli:register",
)
```

(`prereg_cli.register` adds the subparser and sets `func`; `main` returns `int(args.func(args))`.)

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_prereg_cli.py -v
```

Expected: PASS, summary line `4 passed`.

```bash
uv run ruff check src/kedalion/cli.py src/kedalion/experiments/prereg_cli.py tests/unit/test_prereg_cli.py
uv run ruff format --check src/kedalion/cli.py src/kedalion/experiments/prereg_cli.py tests/unit/test_prereg_cli.py
```

Expected: `All checks passed!` and `3 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/cli.py src/kedalion/experiments/prereg_cli.py tests/unit/test_prereg_cli.py
git commit -m "feat(cli): add kedalion prereg freeze|check"
```

### Task 3.18: `kedalion gate promotion|post-session` CLI

**Files:**
- Create: `src/kedalion/gates/gate2_cli.py`
- Modify: `src/kedalion/cli.py` (G1's file: one `REGISTRARS` entry)
- Test: `tests/unit/test_gate2_cli.py`

Table 8d guard 1 calls for an offline CLI over stored bytes. The exit code says whether the verdict admits the next step: promotion admits PROVEN or CONDITIONAL (guard 1); post-session admits PROVEN only (D-13). This subcommand is not in the brief's list of CLI names; it is an interface added by this section.

**Step 1: Write the failing test**

Create `tests/unit/test_gate2_cli.py`:

```python
import json
from pathlib import Path

import pytest

from kedalion.cli import main
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    POST_SESSION_PLANTED,
    PROMOTION_PLANTED,
    build_post_session_bundle,
    build_promotion_bundle,
)

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
THRESHOLDS = Gate2Thresholds.from_yaml(CONFIG)


def _planted(registry: tuple, name: str) -> object:
    return next(p for p in registry if p.name == name)


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict]:
    code = main(["gate", *argv, "--thresholds", str(CONFIG)])
    return code, json.loads(capsys.readouterr().out)


def test_promotion_proven_exits_0(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, verdict = _run(capsys, "promotion", str(build_promotion_bundle(tmp_path, THRESHOLDS)))
    assert (code, verdict["verdict"]) == (0, "PROVEN")


def test_promotion_conditional_still_admits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = build_promotion_bundle(
        tmp_path, THRESHOLDS, _planted(PROMOTION_PLANTED, "shadow_divergence")
    )
    code, verdict = _run(capsys, "promotion", str(bundle))
    assert (code, verdict["verdict"]) == (0, "CONDITIONAL")


def test_promotion_not_proven_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bundle = build_promotion_bundle(tmp_path, THRESHOLDS, _planted(PROMOTION_PLANTED, "slow_p99"))
    code, verdict = _run(capsys, "promotion", str(bundle))
    assert (code, verdict["driving_finding"]) == (1, "latency.p99")


def test_post_session_proven_exits_0(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, verdict = _run(
        capsys, "post-session", str(build_post_session_bundle(tmp_path, THRESHOLDS))
    )
    assert (code, verdict["verdict"]) == (0, "PROVEN")


def test_post_session_invalid_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bundle = build_post_session_bundle(
        tmp_path, THRESHOLDS, _planted(POST_SESSION_PLANTED, "aa_setup_drift")
    )
    code, verdict = _run(capsys, "post-session", str(bundle))
    assert (code, verdict["verdict"]) == (1, "INVALID_EVIDENCE")


def test_unreadable_thresholds_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "gate",
            "promotion",
            str(tmp_path),
            "--thresholds",
            str(tmp_path / "absent.yaml"),
        ]
    )
    assert code == 2
    assert "unreadable thresholds absent.yaml" in capsys.readouterr().err
```

**Step 2: Run the test to verify it fails**

```bash
uv run pytest tests/unit/test_gate2_cli.py -v
```

Expected: FAIL (`6 failed`): each test ends in `SystemExit: 2` because argparse does not know the subcommand yet; stderr shows `kedalion: error: argument <command>: invalid choice: 'gate' (choose from verify, prereg)`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/gates/gate2_cli.py`:

```python
"""`kedalion gate promotion|post-session <bundle>`: offline Gate 2 over stored bytes.

Prints the verdict JSON. Exit 0 only when the verdict admits the next step: promotion admits
PROVEN or CONDITIONAL (Table 8d guard 1); post-session admits PROVEN only (design D-13: the rung
moves on PROVEN). Exit 1 otherwise; 2 when the thresholds file is unreadable.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds
from kedalion.gates.post_session import evaluate_post_session
from kedalion.gates.promotion import evaluate_promotion
from kedalion.gates.verdicts import Gate2Verdict

ADMITS = {
    "promotion": (evaluate_promotion, {Gate2Verdict.PROVEN, Gate2Verdict.CONDITIONAL}),
    "post-session": (evaluate_post_session, {Gate2Verdict.PROVEN}),
}


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("gate", help="evaluate a Gate 2 bundle offline")
    kinds = parser.add_subparsers(dest="gate_kind", required=True)
    for kind in ADMITS:
        kind_parser = kinds.add_parser(kind, help=f"{kind} verdict over a sealed bundle")
        kind_parser.add_argument("bundle", type=Path)
        kind_parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS_PATH)
        kind_parser.set_defaults(func=_run)


def _run(args: argparse.Namespace) -> int:
    try:
        thresholds = Gate2Thresholds.from_yaml(args.thresholds)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(
            f"unreadable thresholds {args.thresholds.name}: {type(exc).__name__}",
            file=sys.stderr,
        )
        return 2
    evaluate, admitted = ADMITS[args.gate_kind]
    result = evaluate(args.bundle, thresholds)
    print(canonical_json_bytes(result.to_json_dict()).decode("utf-8"))
    return 0 if result.verdict in admitted else 1
```

In `src/kedalion/cli.py`, replace these lines:

```python
    "kedalion.experiments.prereg_cli:register",
)
```

with:

```python
    "kedalion.experiments.prereg_cli:register",
    "kedalion.gates.gate2_cli:register",
)
```

(`gate2_cli.register` adds the subparser and sets `func`; `main` returns `int(args.func(args))`.)

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_gate2_cli.py -v
```

Expected: PASS, summary line `6 passed`.

```bash
uv run ruff check src/kedalion/cli.py src/kedalion/gates/gate2_cli.py tests/unit/test_gate2_cli.py
uv run ruff format --check src/kedalion/cli.py src/kedalion/gates/gate2_cli.py tests/unit/test_gate2_cli.py
```

Expected: `All checks passed!` and `3 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/cli.py src/kedalion/gates/gate2_cli.py tests/unit/test_gate2_cli.py
git commit -m "feat(cli): add kedalion gate promotion|post-session"
```

### Task 3.19: G3 verification sweep

**Files:** none (read-only check; nothing to commit).

Run the whole G3 test set, lint and format check together, then G1's boundary tests, which now also scan the G3 modules (core never imports lerobot, serial or cv2; no banned claim words or local paths in tracked text).

**Step 1: Run every G3 test**

```bash
uv run pytest \
  tests/unit/test_gate_verdicts.py \
  tests/unit/test_stats_wilson.py \
  tests/unit/test_stats_clopper_pearson.py \
  tests/unit/test_stats_mcnemar.py \
  tests/unit/test_stats_aa_band.py \
  tests/unit/test_stats_percentile.py \
  tests/unit/test_gate2_thresholds.py \
  tests/unit/test_experiment_spec.py \
  tests/unit/test_experiment_freeze.py \
  tests/unit/test_aa_floor.py \
  tests/unit/test_gate2_common.py \
  tests/unit/test_promotion_gate.py \
  tests/unit/test_promotion_planted.py \
  tests/unit/test_post_session_gate.py \
  tests/unit/test_post_session_planted.py \
  tests/unit/test_decision_record.py \
  tests/unit/test_prereg_cli.py \
  tests/unit/test_gate2_cli.py -v
```

Expected: PASS, summary line `171 passed`.

**Step 2: Lint and format check**

```bash
uv run ruff check \
  src/kedalion/cli.py \
  src/kedalion/experiments/__init__.py \
  src/kedalion/experiments/aa.py \
  src/kedalion/experiments/decision.py \
  src/kedalion/experiments/prereg_cli.py \
  src/kedalion/experiments/spec.py \
  src/kedalion/gates/__init__.py \
  src/kedalion/gates/gate2_cli.py \
  src/kedalion/gates/gate2_common.py \
  src/kedalion/gates/gate2_thresholds.py \
  src/kedalion/gates/planted_gate2.py \
  src/kedalion/gates/post_session.py \
  src/kedalion/gates/promotion.py \
  src/kedalion/gates/verdicts.py \
  src/kedalion/stats.py \
  tests/unit/test_aa_floor.py \
  tests/unit/test_decision_record.py \
  tests/unit/test_experiment_freeze.py \
  tests/unit/test_experiment_spec.py \
  tests/unit/test_gate2_cli.py \
  tests/unit/test_gate2_common.py \
  tests/unit/test_gate2_thresholds.py \
  tests/unit/test_gate_verdicts.py \
  tests/unit/test_post_session_gate.py \
  tests/unit/test_post_session_planted.py \
  tests/unit/test_prereg_cli.py \
  tests/unit/test_promotion_gate.py \
  tests/unit/test_promotion_planted.py \
  tests/unit/test_stats_aa_band.py \
  tests/unit/test_stats_clopper_pearson.py \
  tests/unit/test_stats_mcnemar.py \
  tests/unit/test_stats_percentile.py \
  tests/unit/test_stats_wilson.py
uv run ruff format --check \
  src/kedalion/cli.py \
  src/kedalion/experiments/__init__.py \
  src/kedalion/experiments/aa.py \
  src/kedalion/experiments/decision.py \
  src/kedalion/experiments/prereg_cli.py \
  src/kedalion/experiments/spec.py \
  src/kedalion/gates/__init__.py \
  src/kedalion/gates/gate2_cli.py \
  src/kedalion/gates/gate2_common.py \
  src/kedalion/gates/gate2_thresholds.py \
  src/kedalion/gates/planted_gate2.py \
  src/kedalion/gates/post_session.py \
  src/kedalion/gates/promotion.py \
  src/kedalion/gates/verdicts.py \
  src/kedalion/stats.py \
  tests/unit/test_aa_floor.py \
  tests/unit/test_decision_record.py \
  tests/unit/test_experiment_freeze.py \
  tests/unit/test_experiment_spec.py \
  tests/unit/test_gate2_cli.py \
  tests/unit/test_gate2_common.py \
  tests/unit/test_gate2_thresholds.py \
  tests/unit/test_gate_verdicts.py \
  tests/unit/test_post_session_gate.py \
  tests/unit/test_post_session_planted.py \
  tests/unit/test_prereg_cli.py \
  tests/unit/test_promotion_gate.py \
  tests/unit/test_promotion_planted.py \
  tests/unit/test_stats_aa_band.py \
  tests/unit/test_stats_clopper_pearson.py \
  tests/unit/test_stats_mcnemar.py \
  tests/unit/test_stats_percentile.py \
  tests/unit/test_stats_wilson.py
```

Expected: `All checks passed!` and `33 files already formatted`.

**Step 3: Boundary tests (G1)**

```bash
uv run pytest tests/boundary -v
```

Expected: `22 passed` (G1's 21 boundary tests plus G2's `tests/boundary/test_verifier_stdlib_only.py`). A failure that names a G3 file is a G3 defect: fix the file, re-run Steps 1-3, and commit only the named paths with `fix(<scope>): ...`.
