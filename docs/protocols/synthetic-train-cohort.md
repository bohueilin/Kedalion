# Choosing the generated image-training cohort

A local native training run can use the completed video readback to select every episode in the original training partition. The cohort checks the full file inventories of both partitions, joins each decoded observation to its original frame, checks both directions per twin group, and rejects overlapping original episodes or groups. The train dataset supplies the motion statistics and model inputs. The separately indexed held-out dataset supplies the later evaluation frames.

```sh
uv run --offline --locked python -m kedalion.bringup.synthetic_train_cohort \
  --video "$NATIVE_VIDEO" --video-sha256 "$VIDEO_SHA256" \
  --readback "$READBACK" --readback-sha256 "$READBACK_SHA256" --out "$FRESH_COHORT"
```

This synthetic cohort has its own schema and scope. It preserves the dual-arm model-coordinate ordering and explicitly named virtual cameras. The video slice contains no measured manipulation episode and grants no recording or rollout authority.
