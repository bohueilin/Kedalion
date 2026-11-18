# Auditing an owner's fixed-step checkpoint rule

Table 7c asks how the one checkpoint used for evaluation was selected. At handoff step 38 the owner trains on the chosen dataset and seed. Step 39 times the selected weights, and step 40 uses them in SHADOW. This optional report connects the owner's structured fixed-step rule, a numeric checkpoint inside the original training run and the weight digest in the subsequently frozen ExperimentSpec. It reads only local files. The archive can be inspected on a machine without a training stack.

## Retain the rule before looking at candidate outcomes

If the owner chooses the Table 7c fixed-training-step rule, record its parameters and retain the rule's raw SHA-256 in an independently kept decision record. For a prospective selection, do this before comparing candidate outcomes. Handoff steps 35–38 are a convenient time to establish the rule. The audit tool never chooses a training step or seed. A retrospective reconstruction should be disclosed as such.

Set these shell variables to the owner's actual choices: `RULE_FILE` (a new local file), `EXPERIMENT_ID`, `TRAIN_JOB`, `POLICY_TYPE`, `TRAIN_REPO_ID`, `TRAINING_SEED` and `FIXED_STEP`. This macOS-compatible command writes the rule once and prints its raw SHA-256.

```sh
export RULE_FILE EXPERIMENT_ID TRAIN_JOB POLICY_TYPE TRAIN_REPO_ID TRAINING_SEED FIXED_STEP
/usr/bin/python3 -B - <<'PY'
import hashlib, json, os
from pathlib import Path

env = os.environ
rule = {
    "schema_id": "kedalion.checkpoint-selection.v1",
    "kind": "fixed_training_step",
    "experiment_id": env["EXPERIMENT_ID"],
    "job_name": env["TRAIN_JOB"],
    "policy_type": env["POLICY_TYPE"],
    "dataset_repo_id": env["TRAIN_REPO_ID"],
    "training_seed": int(env["TRAINING_SEED"]),
    "step": int(env["FIXED_STEP"]),
}
raw = (json.dumps(rule, sort_keys=True, separators=(",", ":")) + "\n").encode()
with Path(env["RULE_FILE"]).open("xb") as output:
    output.write(raw)
print(hashlib.sha256(raw).hexdigest())
PY
```

After the run, preserve its ordinary `checkpoints/<numeric step>/` tree. At step 39, use that actual numeric checkpoint for the existing timing procedure. When preparing the ExperimentSpec, copy the selected weight hash into `checkpoint_digest` and put the following exact one-line reference into its existing `checkpoint_rule` field. Substitute the independently retained 64 lowercase hex digits.

```text
fixed_training_step sha256:<raw rule file digest>
```

Freeze the ExperimentSpec with the existing `kedalion prereg freeze` and keep the canonical digest it prints. A previously frozen spec stays as recorded. A free-text selection field, even one that names a number or says “last”, cannot establish an exact rule-document link.

## Compare the retained artifacts

Run from the candidate root with its existing offline Python environment. Set `PINNED_RULE_SHA256` and `FROZEN_SPEC_DIGEST` from the independently retained records, `TRAIN_RUN` to the original run directory containing `checkpoints`, `FROZEN_SPEC` to the canonical frozen file, and `CHECKPOINT_REPORT` to a new report filename. The rule pin covers all bytes, including line endings. The spec pin is Kedalion’s canonical digest **without** the trailing LF, as printed when freezing it.

```sh
( set -C; uv run --offline --locked --no-sync python -m kedalion.bringup.checkpoint_selection \
    --rule "$RULE_FILE" --expected-rule-sha256 "$PINNED_RULE_SHA256" \
    --run-dir "$TRAIN_RUN" --spec "$FROZEN_SPEC" --expected-spec-digest "$FROZEN_SPEC_DIGEST" \
    > "$CHECKPOINT_REPORT" )
```

LeRobot 0.6.1’s `common/train_utils.py` pads a checkpoint name to the greater of six digits and the length of the configured total step count. It saves periodic checkpoints when enabled and always schedules the final step when checkpoint saving is active. The regular offline trainer records:

| File under the numeric directory | Evidence checked |
| --- | --- |
| `training_state/training_step.json` | Stored step equals the selected step. If recorded, world size is positive and per-process batch size agrees with the train config. |
| `pretrained_model/train_config.json` | Job, policy type, dataset ID and seed agree with the rule. The selected step is consistent with total steps, save flag and frequency. The report carries the declared episode list and resume setting. |
| `pretrained_model/config.json` | Separately saved policy type agrees with the train config and rule. |
| `pretrained_model/model.safetensors` | Hash of the full weight file, using the same Kedalion helper as launch and promotion, equals the frozen spec’s checkpoint digest. |

The writer updates a separate symlink named `last`. This audit ignores that pointer and checks only one unambiguous numeric directory for the chosen step. It refuses redirected checkpoint components, an inconsistent step, a mismatched explicit rule digest, and adapter-only or held-out-loss selection. Validation-loss ranking, later amendments to a criterion and best-of-run selection would require different evidence and a separately specified audit.

`FIXED_STEP_AND_WEIGHTS_LINKED` means the supplied rule and frozen spec hashes, numeric checkpoint, saved metadata, weights and explicit rule citation agree. `WEIGHTS_MATCH_RULE_UNLINKED` means the weights agree but the existing spec has no exact citation to that rule. A missing or contradictory input yields status 2 and a diagnostic on stderr.

Chronology and independent custody remain unverified in both cases. These unsigned files could have been created or copied later. Their job, seed and dataset identifiers do not identify a unique historical training run or attest to the underlying dataset bytes. The training state does not bind the weights cryptographically to its step. The audit does not run a forward pass, inspect processor behavior, reconstruct a resumed lineage or establish the training software version; 0.6.1 identifies the inspected writer layout. A matching report changes no gate or authorization.

When a Stage A attempt journal exists, compare its pinned inputs and invocation with
the settings saved at this numeric checkpoint. [Training attempt and checkpoint comparison](stage-a-checkpoint-lineage.md)
