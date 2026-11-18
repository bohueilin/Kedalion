# Fresh ACT training from cached weights

Appendix Table 4a selects TorchVision’s ResNet18 ImageNet initialization. Its URL loader is separate from the Hugging Face Hub. A missing checkpoint-cache file can trigger a network request even when `HF_HUB_OFFLINE=1`.

In the locked training environment, run the check from the repository root. It resolves the filename through the installed TorchVision enum, verifies the published hash prefix, and prints the complete SHA-256. Preserve that value with the study inputs. The prefix identifies the expected distribution. The complete digest identifies the bytes used for this experiment. If the cache entry is missing or differs, stop before fresh training and obtain the approved weight artifact from an existing trusted local source. Local custody and the supplier’s authenticity need independent evidence.

```sh
uv run --offline --locked python -m kedalion.lerobot_adapters.local_act_train check
```

The step 38 Stage A launcher invokes `local_act_train train --expect "$BACKBONE_SHA" --` with the verified original episodes and normal native flags. [Training attempt](stage-a-training-attempt.md) The Table 4c runner uses the same entry for both jobs. Each trainer reads a local snapshot, checks its complete digest and supplies that exact snapshot to the TorchVision weight initializer. The snapshot remains valid if another process later replaces the cache path. A request for a different TorchVision weight URL refuses. The wrapper calls the installed LeRobot trainer with the study’s arguments, preserves its optimizer and sampling behavior, and restores the URL loader when the call exits. Keep the Hub offline and retain the explicit episode list, normalization-view receipt and original session archive.

A generated CPU ACT experiment can exercise the checkpoint, dataset and learning APIs with random initial weights. That experiment supplies no evidence about Table 4a training with the named ImageNet artifact on the Mac. Fresh training and evaluation of a demonstration-trained model await the admitted episodes.
