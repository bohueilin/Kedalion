# Table 7d intervention report

Use this offline analysis after an evaluation block has a sealed EVAL_ROLLOUT bundle, the original evaluation launcher directory and the original session archives. It covers the graded evaluation episodes. The A/A block has its own schedule and remains outside these denominators.

```sh
uv run --offline --locked python -m kedalion.bringup.intervention_report \
  --bundle "$EVAL_BUNDLE" --evaluation-dir "$EVAL_LAUNCH" --sessions-dir "$ARCHIVE/sessions"
```

The command prints JSON. It verifies the bundle, the retained grading proof, the original launcher record for each scheduled slot, and the named rollout sidecar and transition bytes against the recorded digests. Each slot carries its session ID, checkpoint digest, IC, counts, coverage and input hashes. Digests support local consistency checks. The source archive and independent custody remain necessary. This is a descriptive report for design §3.7 and appendix Table 7d. Existing gate verdicts and thresholds still apply separately.

## Numerators and denominators

The hard intervention numerator is the number of episodes whose reconciled grade has `intervened=true`. Its denominator is every graded episode of the condition. The result includes the two-sided 95% Wilson interval. Inspect the slot’s observed hard causes alongside the grade. An accepted supervisor transition from autonomous streaming or soft warning into HOLD establishes an observed SUPERVISOR_HOLD. An accepted hardware ESTOP_PRESSED edge within the observed episode time establishes an observed ESTOP_PRESS. A grade can also come from video. The archive has no distinct PHYSICAL_STOP channel and no per-tick intervention Boolean. Their cause-specific count and intervention step ratio are unavailable.

| Soft cause | Numerator from the observed rollout |
| --- | --- |
| SLEW_CLAMP | One per rollout tick carrying SLEW_CLAMP, irrespective of the number of joints. |
| CAGE_REJECT | One accepted supervisor HOLD edge with the CAGE_HIT reason, including a screened chunk. Persisting HOLD flags add no further rejects. |
| WATCHDOG_HOLD | One accepted supervisor HOLD edge with a DEADLINE_MISS, FRAME_STALE, HEARTBEAT_LOST, LIVENESS_HOLD or LIVENESS_FAULT reason. A later escalation to FAULT_LATCHED adds no HOLD. |
| PINCH_TRIP | One observed PINCH_RELEASE tick. This measures a reported release tick. Two jaws releasing on that tick contribute one. |
| THERMAL_PARK | One accepted CLASS_B_FAULT edge from autonomous streaming or soft warning into PARKING with TEMP_HI among its causes. A normal session-end PARK and repeated hot telemetry add no thermal PARKs. |

Every soft rate uses 1,000 times the event count divided by the number of rollout ticks, including suppressed or failed ticks that were recorded. The command requires consecutive tick indices within the rollout. PARK and shutdown sidecars have separate phases. The observation window runs from the first rollout loop start through the last completed send, or through the last read when the final tick has no send. The connection’s transition log covers a longer interval. A relevant active-state reaction after the last tick can be ambiguous, for example when a failed read is logged before the supervisor reacts. In that case the report leaves the affected soft rate unavailable.

An empty sidecar, an explicitly absent source, missing flag coverage or an incomplete transition window leaves a reason in the slot. The condition rate stays null unless every graded slot supports that cause. The covered count, tick denominator and number of covered episodes remain visible. A wrong digest, wrong slot, broken chain or mismatched grade refuses the report. Legacy unsealed grades retain the LEGACY_UNSEALED label. Independent human grading and physical behavior need their own evidence.
