# Does the lossless card gate survive local video encoding?

**The strict gate failed to admit clean AV1-decoded cards on the confirmation cohort.** It accepted all 128 original clean cards and zero of the paired decoded cards. It held on all 512 malformed presentations, both before and after encoding. The ungated frozen learner still tracked on the clean decoded images. The loss of clean coverage therefore has an identifiable source in the pixel rule. [Frozen experiment](codec-card-study.json) · [Original lossless study](card-abstention-results.md)

## The paired result

Each confirmation condition used the same 32 fresh original starts (27924–27955), two donor directions and two requested tasks per start. Each image was first evaluated from its original pixels, then from an actual encoded stream. The middle of three repeated frames supplied a fixed observation throughout each 32-slot kinematic simulation. The learner acted on its own preceding and current joint positions. Trajectory error is the mean distance from the requested signed gripper displacement. Actual receiver displacement separately tests whether it held still.

| Condition | Source forwarded / 128 | Decoded forwarded / 128 | Source guarded trajectory error (mm) | Decoded ungated error (mm) | Decoded guarded error (mm) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Clean | 128 | 0 | 5.95 | 6.18 | 19.57 |
| Restyled, valid | 128 | 6 | 5.95 | 7.08 | 18.87 |
| Swapped, valid opposite instruction | 128 | 0 | 38.21 | 37.75 | 19.57 |
| Blank observed image | 0 | 0 | 19.57 | 58.57 | 19.57 |
| Scrambled ink | 0 | 0 | 19.57 | 369.51 | 19.57 |
| Notched bar | 0 | 0 | 19.57 | 7.48 | 19.57 |
| Offset second bar | 0 | 0 | 19.57 | 21.28 | 19.57 |
| Third gray level | 0 | 0 | 19.57 | 6.02 | 19.57 |
| Missing observation | 0 | 0 | 19.57 | 19.57 | 19.57 |

All 128 clean decoded trajectories were stationary. On source clean pixels the guarded learner's first-action error was 0.109° per receiver joint. On decoded pixels it was 0.124° ungated and 0.716° guarded over all enrolled presentations. Conditional clean accuracy for forwarded decoded commands is undefined because none were forwarded. Clean guarded trajectory error increased by 13.62 mm after decoding (95% paired whole-start bootstrap interval 11.37–16.00 mm). The always-hold controller scored 19.57 mm because the donor moved while the receiver stayed still.

The decoded gate issued no movement on all four malformed families. Each of the 512 receivers retained its opening joints and site through all 31 post-opening command opportunities. Thus 32/32 original starts held on all their malformed presentations, with a 95% Wilson interval of 89.3–100% for that group-level condition. Zero of 32 starts forwarded any clean primary presentation (0–10.7% by the corresponding group-level interval). The six forwarded restyled examples all matched the displayed sign. Blank images were present and scored. The 128 missing observations bypassed the codec and the network inference, with no raw neural proposal.

## Where the evidence comes from

The engineering split used eight other starts (27916–27923) and admitted 2/32 clean primary images after decoding. The gate and weights were held fixed. For confirmation the experiment produced 32 local MP4s and 3,072 decoded frames. Each present source image was 64 × 48 grayscale with identical RGB channels, centered vertically in a 64 × 64 frame. At 30 fps, LeRobot 0.6.1 encoded software AV1 with `libsvtav1`, YUV420p, GOP 2, CRF 30, one encoder thread and effective preset 12. The explicit PyAV training-data reader returned uint8 CHW pixels. A direct container decode cross-checked the RGB and PTS for each ordinal. The registered model input is the unfiltered red-plane center crop. The production recording configuration still awaits owner measurements.

All 128 clean primary crops acquired between three and 17 distinct gray levels. Median changed pixels per clean crop were 3,064 of 3,072. Across all three repeat positions the gate refused 384/384 clean frames and all 1,536 malformed frames. It accepted 17/384 valid restyled frames. Seven restyled triplets changed decision across their repeated copies. Two valid swapped frames were accepted outside the primary position. A repeat-frame diagnostic describes the video itself; the simulated trajectory uses the single preregistered central frame.

The [source-backed design figure](../design/figures/codec-card-example.png) shows the prospectively named original start, direction and task. In that clean example a maximum change of three gray levels turned a follow decision into a refusal. The [figure receipt](../design/figures/codec-card-example.json) includes the two recoverable decoded crops and actual source digests.

## Reading the confirmation evidence · 2026-12-01

The decoded gate forwarded 0/128 clean center frames and 0/512 malformed center frames. Only six of the 384 well-formed center frames passed, all restyled. The four malformed families therefore establish how often the receiver held in this fixture, while clean coverage measures the cost of doing so. The 32 original starts are the sampling units for the intervals above.

The strict grammar accepts any two distinct gray levels arranged in the required shape. In all 128 blank center crops, every pixel shifted by −2 and each crop stayed uniform. In the clean center crops, 6–173 of 3,072 pixels per image departed from that −2 shift (median 43). These departures affected glyph pixels and, in some images, background pixels. The resulting three to 17 levels violate the two-tone rule. The changed-pixel count includes the shared shift. The experiment has no conversion-only or lossless-codec control to isolate the contribution of each stage.

The simulated trajectories used the middle copy of each three-frame presentation. The maximum absolute pixel difference was at most 10 gray levels on every middle copy. Among 512 first copies at odd zero-based clip indices, the per-frame maximum had a median of 57 and reached 210. On 277 of those copies it exceeded 50. Across all three positions the 19 admitted frames matched their source decision. A gate that tolerates more distortion would need a separate test of wrong-sign admission at card changes.

The protocol commit and local artifacts record the order of this study. A separate implementation replayed the primary decode with the same PyAV/FFmpeg wheel. A system FFmpeg decode differed by up to two gray levels on center crops and reproduced all 1,024 confirmation center-frame decisions. This was a local cross-check. The score report identifies the frozen protocol by digest. That protocol specifies 5,000 paired whole-start bootstrap draws with seed 1198.

## Reproduction and decision

All numerical work used an immutable export of `b3686a966635a6c7810e532a69af773cdf97414f`. The local evidence archive contains original and decoded bytes, ordered frame IDs, presentation timestamps, actual raw/issued/post-limit actions, and the one-step and full-trajectory scores. A second encode of group 27924 reproduced the first MP4, all 96 decoded RGB frames and the timestamp sequence byte-for-byte.

| Artifact | SHA-256 |
| --- | --- |
| Frozen protocol | `13bed21574da049a915b528a15c146ba94baf3790ece204bd9a0b9da6c385fe5` |
| Spatial weights | `e032406d677df8fe23e4f9aa58a69d725ac7d075addb095cf9a8c6ea2c46b4b7` |
| Development media receipt | `0a8717213a788372f66838b8e1c4e59ab42b86a12d52ed22c9f6c7bfeee496bc` |
| Development trajectory report | `bcdb0b27d1c01d1ed4b5b013ff1c8ec53d4365cd935863d65a88f3da8ed84714` |
| Confirmation media receipt | `69c2ad63cef69d175a030fed29cdb93fb2165a2fc09bf58d0f05f4fbd29b493c` |
| Confirmation trajectory report | `e2a4acbb56e4bf9a76ac4dd211512377ba8203fe59906d6345d8b0a373a08565` |

Keep the strict rule as a lossless reference. If a future physical observation question calls for a codec-tolerant gate, preregister its rule and measure coverage and false acceptance by repeat position on fresh groups. Changing observations and queued actions require their own timing experiment. This study used generated instructions, a single codec configuration, immediate simulated joint response and no physical contact. Owner step 1 remains open.
