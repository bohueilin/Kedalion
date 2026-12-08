# Auditing a Gate 1 admission

For each saved episode the recording driver runs Gate 1 and appends its decision to the session’s `gate1_ledger.jsonl`. Use the latest entry for that episode index. Replaying a review requires the retained source bytes as well as their digests.

* `sidecar_sha256` hashes the exact raw bytes received by the admission reader, including whitespace and line endings. The parser and Gate 1 receive that same snapshot. A subsequent edit of the file changes its digest when rechecked.
* `qa_config_binding: PARSED_FROM_SESSION_SNAPSHOT` identifies the recording driver’s configuration. At startup it reads and validates `configs/gates/episode_qa.yaml`. Each admission parses those retained bytes and records their `qa_config_sha256`. A config edit during the session takes effect at the next startup. Keep the matching configuration bytes for independent replay.
* `CALLER_SUPPLIED_CONFIG` identifies code that supplies its own evaluator settings and a separately named configuration file. The digest identifies the file read at the start of the call. Establishing that the caller used those exact thresholds requires separate evidence. Older entries lack the binding field. Their digests can be compared to a retained file, but the old implementation reopened both paths after evaluating. A match alone cannot establish which bytes it evaluated.
* Every raw line must be a UTF-8 JSON object. A malformed line, duplicate key, nonfinite number, blank row or empty file yields a critical `sidecar.parse` finding with the digest of the entire retained input. A decoded row that fails conversion can yield `sidecar.convert`. When either occurs the new ledger entry is `INVALID_EVIDENCE`, including when an earlier entry for the episode was `PASS`. The original recording remains available for inspection.

The active `configs/gates/episode_qa.yaml` uses Gate 1 v2. Kept episodes require zero
skipped slots. Each source slot must match its row ordinal, and its scheduled time must
follow the nominal grid within 1 ns for integer rounding. Actual tick starts must increase.
The first-to-last span must be within one nominal period of (N − 1) / fps, and the median
period must be within 1 ms of 1 / fps, inclusive in both directions. Missing or inconsistent
clock evidence yields INVALID_EVIDENCE. A span or median outside tolerance yields HOLD
when evidence is otherwise valid. Frame indices identify recorded rows.

For historical v0.1.0 episodes, select `--config configs/gates/episode_qa_v1.yaml` when
replaying `kedalion qa`. Match the retained configuration digest for any later pilot freeze.

The ledger contains application-computed hashes. Authenticating an archive, independently verifying the source of the observations, and preserving an external digest of the ledger are separate evidence tasks.

The recorder includes its session ID in each new ledger entry. Both the admitted
episode list and the session totals read the complete ledger with strict JSON.
Only nonnegative integer episode indices and Gate 1 verdicts are accepted. A
conflicting explicit session ID or ambiguous JSON anywhere in the file prevents
the Table 4c launcher from starting training. Valid amendments still use the latest
verdict per episode. Older rows may lack the session ID; verify their folder, data
card and sidecars when comparing them with the checkpoint's declared training data.
