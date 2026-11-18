# Grader agreement for a scheduled block

Design §3.7 calls for percent agreement and Cohen’s κ on video grades before reconciliation. After each grader has sealed a complete block and the launcher has recorded unblinding, run the report on that block. The inputs are the original grader seals in `grades/`, their schedule and the unblinding record. When the unblinding record binds reconciled grades, provide those bytes for verification. The agreement calculation reads each grader’s own first votes.

From the repository root, with `BLOCK` set to the local A/A or evaluation evidence directory, run:

```sh
uv run --offline --locked python -m kedalion.bringup.grader_agreement --evidence-dir "$BLOCK"
```

The default reconciliation input is `$BLOCK/grades.jsonl` when present. If the launcher read an external file, supply its retained copy:

```sh
uv run --offline --locked python -m kedalion.bringup.grader_agreement \
  --evidence-dir "$BLOCK" --grades "$RECONCILED_GRADES"
```

The command prints JSON for one block and includes the SHA-256 of every input used. Save stdout to a fresh local file if a retained report is needed. For a portable rollout bundle, run the existing bundle verifier first. Then run the agreement command separately on its `grading/aa` and `grading/evaluation` directories. Compare source digests when checking a later copy.

## Reading the report

Each named grader pair has results for all scheduled slots and for each alias separately. Grades join by slot order, with the alias checked against the schedule. The four binary fields are `success`, `intervened`, `fault` and `timed_out`. Each field shows the four joint vote counts. For example, `true_false` means the first named grader voted true and the second voted false. The four counts sum to that field’s denominator. Duration is continuous and has no binary agreement statistic here.

Agreement percent is 100 times the number of matching votes divided by the number of paired slots. The Wilson 95% interval is on the proportion scale from zero to one, as in Table 7b. Cohen’s κ uses the positive and negative vote frequencies of the two individual graders to compute expected chance agreement. A value of zero means agreement equals that marginal expectation. Opposite systematic judgments can yield negative κ. If both graders always give the same constant label, raw agreement is 100% and κ is undefined. Zero slots produces no estimate. Alias-level and all-slot estimates each use their own counts. Repeated initial conditions can correlate slots, so the nominal Wilson interval has a limited interpretation.

One valid grader seal produces `SOLO_FALLBACK` with an empty pair list. Historical blocks without individual seals produce `LEGACY_UNSEALED`. A broken seal, an inconsistent reconciliation or a row explicitly attributed to someone other than its seal owner refuses the report. The software checks local file contents and recorded timing. Grader independence, who saw the assignments and how disagreements were adjudicated remain human evidence. D-15 staffing and the evaluation verdict retain their own procedures. [Evaluation protocol](evaluation.md)
