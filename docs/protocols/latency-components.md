# Four latency components for one evaluation rollout

Table 7d asks how long each part of the observation and action path takes. Pick an original **evaluation** slot, its hardware session ID and its checkpoint's full weights SHA-256. The following local command reads a sealed EVAL_ROLLOUT bundle, the original evaluation launcher directory and the session archive. Each optional reference takes its original exit-record file and sealed measurement directory in that order.

```sh
uv run --offline --locked python -m kedalion.bringup.latency_components \
  --bundle "$EVAL_BUNDLE" --evaluation-dir "$EVAL_BLOCK" --sessions-dir "$ARCHIVE/sessions" \
  --slot "$SLOT" --session-id "$SESSION" --checkpoint-sha256 "$CHECKPOINT_SHA256" \
  --inference exit/block1-05-act-chunk-inference.json "$INFERENCE_EVIDENCE" \
  --qr exit/block1-20-camera-latency.json "$QR_EVIDENCE"
```

Omit an entire reference option when evidence is unavailable. To check the exact bytes of the QR render-delay observation, add `--render-observer "$OBSERVER_FILE"`. Repeat this flag for additional distinct observer files. The command writes JSON to stdout. Retain stdout under a fresh name in the local archive when needed. It verifies the evaluation packet and the selected launcher's binding to the session sidecar, checkpoint, start time, initial condition and alias. A swapped reference, changed source or incompatible scope refuses the report.

| Component | Population and interpretation |
| --- | --- |
| `L_loop` | Selected rollout's sidecar ticks with a timed, completed goal write and a returned action. From host observation-read start to return of the full follower send. Suppressed writes and incomplete legacy traces have explicit exclusion counts. A servo's motion can continue after the return. |
| `L_frame_age` | For each stream, report both age at the end of the host's wrapped observation read and age at the later sidecar snapshot. The returned-observation population requires `returned_frame_matches_snapshot` to link the exact returned array to its arrival stamp. The snapshot population can include a newer publication. Each has its own denominator and exclusions. Older sidecars supply snapshot ages only. |
| `L_infer` | A separate ACT checkpoint timing run with dataset frames, cameras and encoder idle, fp32 and batch one. The window covers the synchronized MPS forward call, excluding preprocessing and queuing. A v2 source binds the selected weights, at least 100 warm-ups, and all durations for at least 1,000 measured calls. A legacy packet retains an explicitly unattributed summary. |
| `L_cam` | Separate rolling-QR measurements for each camera under its stated USB serial, model, firmware and driver. Receive time minus displayed QR time minus owner-measured render delay. The statistic includes up to one capture iteration of display dwell. The report verifies the exit record, image digests, decoded timestamp arithmetic and retained summary. The producer performed QR decoding. The optional observer digest confirms the source bytes supplied by the owner. Its measurement accuracy requires independent review. |

On the pinned OpenCV path, LeRobot 0.6.1 publishes the processed array and its post-decode host stamp together under `frame_lock` (`OpenCVCamera._read_loop`). Its `read_latest` method returns that array. The follower and bimanual wrapper forward its reference unchanged. The sidecar compares that reference to the array in its existing snapshot. A newer publication, even with identical pixel values, yields no matched return stamp. A missing array or stamp also leaves the return age unavailable. The end of the full bimanual observation read is a host-side measurement. The policy feed can use queued actions and submits observations asynchronously only on refills. The table carries no child-process consumption timestamp or camera-exposure clock. The camera inventory covers names observed in this slot.

Each summary includes its own sample count, nearest-rank p50 and p99, and maximum in milliseconds. For the in-slot components, compare `n`, total ticks and each exclusion reason. Per-camera QR constants remain associated with their stated physical identities. The rollout sidecar records stream names without a per-frame USB serial, so it cannot prove that a slot used a particular QR unit. The off-loop MPS timing and the QR capture describe their respective test conditions. The software has no simultaneous measured sensor-to-servo trace to report a total or a servo response latency. Existing promotion, rollout and supervision decisions retain their own evidence. [Evaluation protocol](evaluation.md)

Timing percentiles use the decimal nearest rank. At 1,000 calls, p99.9 is sample 999 in ascending order. One earlier unversioned v2 producer used binary floating-point division and could select sample 1,000. The reader recognizes that exact historical computation, labels it and reports current statistics from the original durations. Return to the archived revision to reproduce its original summary or verdict.
