# Frozen RGB queue and horizon autopsy

Sim-only. Extend the twelve-policy closed-loop factor study on start groups 1024–1039, two signed episodes each, 32 logical ticks, full plant response and the same virtual views. The configured native FIFO executes two heads from a four-head decoder. Delivery has zero modeled waiting ticks. Head ages alternate zero and one tick. No wall-clock deadline is modeled.

Compare issue strides 1 (fresh), 2 (configured) and 4 (all heads). The four-head contract cannot supply the requested eight or twelve distinct heads. Blending off selects a fresh chunk whenever issued. For blending on commit its four heads, combining predictions for each overlapping absolute tick with weights 0.3 old and 0.7 new, recursively retaining the prior committed value. At stride four there is no overlap. Preserve per-episode, per-tick Euclidean next-position error in mm, report by executed head/age, and compare the unblended stride-two trajectory against the retained native FIFO. Reuse the frozen stationary and teacher trajectories. Inventory-check model members. Keep raw results private. No training or changes to the playback configuration.

## Sim-only results

All twelve checkpoint inventories passed the source loader checks. Each condition covers 12 policies × 16 start groups × 2 signed episodes × 32 ticks = 12,288 policy-ticks. The same starts repeat across conditions. Each value is the mean Euclidean next-position error in millimeters. The phase column groups ticks by the head selected from the most recent issue. A blended action may also include earlier forecasts.

| Issue stride | Blend | Mean (mm) | By head age, from zero (mm) |
|---|---|---:|---|
| 1 | off | 24.809 | 24.809 |
| 1 | on | 22.671 | 22.671 |
| 2 | off | 21.487 | 21.431, 21.543 |
| 2 | on | 20.990 | 20.953, 21.027 |
| 4 | off | 20.529 | 20.468, 20.854, 20.590, 20.206 |
| 4 | on | 20.529 | 20.468, 20.854, 20.590, 20.206 |

The stationary reference averaged 19.805 mm and the teacher averaged 4.320 mm, each over 1,024 frozen episode-ticks. The unblended two-head condition reproduced the archived native FIFO next-error vectors within 1 nanometer componentwise for every role. The four-head traces were identical across blend settings because successive issues did not overlap. Eight- and twelve-head runs require predictions beyond the frozen model output.

The retained report includes per-policy means, per-head means and descriptive means for four consecutive eight-tick intervals of the donor cycle. The simulated plant acts on three proximal receiver coordinates under full response. These errors describe tracking under the frozen starts and virtual views. They provide no physical placement, controller timing or commissioning evidence.

Raw report SHA-256: `93ff830cf281adf7b3c0a8fe1632f5c81e7cd8257b34e0042f51084700a4d853`.
