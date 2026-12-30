# Kedalion website design brief · offline prototype v1

**What can two robots learn from watching a person handle an object?** Kedalion’s physical goal is to teach two SO-ARM101 follower arms to pass and dock a lightweight portafilter replica. A person demonstrates on two leader arms. The intended bench learner is an Action Chunking Transformer (ACT). Today’s two exhibits use a small learner trained on generated images and joint histories. The exhibit is local and read-only. [Approved lab design](../plans/2026-11-03-manipulation-lab-design.md) · [Research and owner decisions](../plans/CURRENT_STATE.md)

> Single-lab evidence from one supervised SO-ARM101 bench or its simulation, labeled by scope; it is not independently authenticated and grants no deployment permission.

## Lab · first screen

Use a newcomer-facing opening with a one-click **Inspect this claim** route. Draw both pairs and the marked replica in an original line drawing labelled **Design schematic**. The four cumulative physical criteria each carry their own status and an empty result cell. A physical success requires all four within the specified time limit. [Task 1 rubric](../protocols/task1-milestones.md)

| Task 1 criterion | Status | Physical result |
| --- | --- | --- |
| Grasp the replica | Planned — no bench result | No physical result recorded |
| Complete an accepted handover | Planned — no bench result | No physical result recorded |
| Seat within ±15° of the dock mark | Planned — no bench result | No physical result recorded |
| Rotate past the mark | Planned — no bench result | No physical result recorded |

**Study proxy bridge.** A generated 64 × 48 cue card lets us change exactly what the learner sees, keep the same starting joints and requested movement, then see whether encoding changed the issued action before asking a real camera policy to handle the object.

### Paired Coverage Panel · identical on Lab and Questions

Keep both count rows, the original-pixel comparator, and all three tracking costs inside the same panel. Wrap the panel as one vertical unit on phones. Label it **Cohort B · AV1 codec · 32 fresh starts**, with four presentations per family per original start. A single verdict on either row has no standalone success headline.

| Observation on the primary decoded frame | Presentations and descriptive 95% Wilson interval | Whole starts and 95% Wilson interval |
| --- | --- | --- |
| Clean instruction forwarded | **0 / 128 presentations** · 0–2.9% | **0 / 32 starts** forwarded any · 0–10.7% |
| Same clean input before AV1, gate enabled | **128 / 128 presentations** · 97.1–100% | **32 / 32 starts** forwarded all four · 89.3–100% |
| Four malformed families held exactly | **512 / 512 presentations** · 99.3–100% | **32 / 32 starts** held every malformed presentation · 89.3–100% |

| Mean clean trajectory error, 128 presentations / 32 paired starts | Units |
| --- | --- |
| Decoded + gate **19.57**, equal to unconditional hold | mm |
| Original + gate **5.95** | mm |
| Decoded, no gate **6.18** | mm |

**Takeaway for the two featured rows.** After AV1 the gate rejected every standard clean card and every malformed card. The learner still tracked from decoded pixels at 6.18 mm versus 5.95 mm with original pixels and the gate. With the decoded gate it scored 19.57 mm, the cost of holding unconditionally. With the gate enabled, the paired decoded-minus-original difference was +13.62 mm (95% whole-start bootstrap interval 11.37–16.00 mm, 32 starts). **Restyled is an exception** to any broader claim about *all* decoded inputs. In that condition the generator translates the card two pixels right and two up, swaps its horizontal/vertical orientation, and inverts both gray levels while preserving the sign. Six of 128 restyled presentations passed (95% descriptive Wilson 2.2–9.8%). At least one passed on 5/32 starts (6.9–31.8%); every one was refused on 27/32 (68.2–93.1%). [Codec report and pins](../protocols/codec-card-results.md) · [Treatment definitions](../../src/kedalion/sim/card_interventions.py)

**The 32 starting groups are reused across families; families are not independent samples.** Each family has two requested signs × two donor directions per start. Report both denominators beside each repeated count. Presentation-level Wilson intervals describe counts under a binomial calculation that ignores this clustering. Use whole-start intervals for inference and matched-start bootstrap differences for distances. The groups in Cohort A and Cohort B are disjoint. A single demonstration frame carries “1 presentation · 1 of 32 starts” with its cohort. Do not silently relabel that case a cohort average.

Navigate **Lab · Queue · Replay · Questions · Trace · Readiness** using ordinary anchors. Give visitors two distinct entries, **Cohort B · AV1 · start 27924** and **Cohort A · Lossless · start 27884**, alongside the open milestone. Questions opens the cohort comparison, Trace the source inspection. Keep *Why this study came next* collapsed by default, with four stops: train on equal-ink cues, inspect own-feedback motion, screen lossless defects, test the same rule through video.

## Queue · production dispatch on fake devices

Place the stopped-camera correction on Lab, before the earlier cue-card results. Queue compares seven fault conditions over the full onset matrix and follows one left shoulder pan target through the first HOLD. Count changes to actually issued targets across all joints. In the selected trace, keep the camera age consumed by the monitor, source horizons, proposed target and issued target in distinct columns or tables. Keep the static tables and both cohort replays readable on phones. Label the moving stub, immediate fake follower, deterministic ticks and the difference between continued component dispatch and a real slot ending at HOLD. The [retained results](../protocols/feed-fault-bench.md) document both timing versions.

## Replay · inspect one decision

Use the **Model: Small pixel+joint learner (not native ACT)** badge and name the cohort on every replay. Default to **Cohort A · Lossless · 32 starts**, start 27884, donor −, requested follow, scrambled, slot 1. The alternative is **Cohort B · AV1 Codec · 32 fresh starts**, start 27924. Show which pixels are displayed. Switch conditions on the same start. Include clean, scrambled, opposite valid, third gray level, blank and missing. Label **Human reading**, **Gate reading** and **Forwarded: Yes / No** separately. Whether a shape is well formed, whether it matches the operator’s instruction, and whether a controller issues it are three different observations.

**Tick 1 · Slot 1 of 0–31 (Slot 0 = opening hold, no action).** 1 start · Matched at slot 0; histories diverge after the first held action. The receiver holds in slot 0 while the donor advances. The scorer uses the **pre-slot-0 opening sites**. The 32-slot kinematic loop assigns **no wall-clock duration** to a slot. The video has one frame every 1/30 s. Those timestamps locate inputs in the container and do not time the simulated joints.

### Where 78.59 mm comes from

The fixture uses six model coordinates per arm, twelve in the pair. Three proximal coordinates on each arm vary. Only the receiver's shoulder pan, shoulder lift and elbow flex are controlled by this learner. The remaining coordinates stay at their model-range midpoints. At the opening the receiver pose for these three joints is [5.65966, 16.73137, 7.55734]°. The donor and receiver bases have the same yaw, with the right base translated [0, −0.4, 0] m. The simulator adds all three issued increments in radians, clips to the model’s joint ranges, then evaluates the named gripperframe site with MuJoCo forward kinematics. A standalone degrees-to-mm conversion of the lift joint cannot reproduce this measurement. [Pose and site implementation](../../src/kedalion/sim/relative_motion.py) · [Signed target and tick order](../../src/kedalion/sim/cue_feedback.py) · [Recorded fields](../../src/kedalion/sim/abstention_rollout.py)

| Start 27884 · lossless scrambled · 1 presentation / 1 of 32 starts · slot 1 | Units | Original learner | With pixel check |
| --- | --- | --- | --- |
| Raw proposal, pan / lift / elbow | ° | [+5.59, +12.37, −0.38] | [+5.59, +12.37, −0.38] |
| Issued | ° | [+5.59, +12.37, −0.38] | [0, 0, 0] |
| Executed after limits | ° | [+5.59, +12.37, −0.38] · no clipping | [0, 0, 0] · no clipping |
| Receiver XYZ change from opening | mm | [−12.9884, −33.6168, −69.8347] | [0, 0, 0] |
| Displacement, XYZ norm | mm | **78.58547** | **0.00** |
| Tracking error, XYZ norm to the signed target | mm | **88.33** | **10.00** |

The raw right site moved from [401.8062, −436.3690, 111.0364] to [388.8177, −469.9858, 41.2017] mm. The donor advanced [−0.2854, +3.0247, +9.5248] mm from its own opening. For task sign *s*, target gap = *s* × (donor now − donor opening) − (receiver now − receiver opening). **Displacement** is the norm of the receiver’s own change. **Tracking error** is the norm of the target gap, equivalently the distance to that signed target translated into the receiver's opening frame. Physical distance between the two current grippers is a different quantity. **Holding is not tracking.**

Show the two controllers side by side on the same equal-aspect XY axes with the donor trajectory, receiver trajectory and target-gap vector. Below 640 px overlay the paths on a single common scale. Separate pixel, joint and Cartesian measurements in the table with a **Units** column. Fold first-action joint error into a row labelled for slot 1. Expose controller-specific clipping. For an absent image, use **— · Observation absent · no model proposal**. A present lossless blank at 27884 reads **constant gray 20 — blank, not missing**. The AV1 start has a blank *source* at 20 and its selected decoded blank is 18.

Provide **Previous slot**, **Next slot**, a native slider, **Slot 0 · Hold**, **Slot 1 · Divergence**, **Slot 31 · End**, and **Read selected tick**. Label the static scrambled frame as lossless start 27884 and reserve the link to AV1 start 27924 for verified interactive mode. Use a hollow circle and solid line for the ungated receiver and a triangle and long dashes for the gated receiver. Keep animations and automatic playback out of v1. A one-start display and a 32-start summary must look distinct even when printed.

## Figure 3 · Same start, before and after AV1: the pixels barely changed; the gate's answer did.

**The pixel-gate rule.** On a 64 × 48 byte image the gate forwards only an interior, nonsquare, exactly two-tone glyph with identical cross-thickness scanlines forming either one even-length solid bar (follow) or two equal bars separated by one even-length gap (mirror). The top-left pixel defines the background. Blank and missing are separate refusals. There is no intensity tolerance. In the selected decoded clean raster there are five levels, although no single pixel changed by more than 3/255. [Exact classifier](../../src/kedalion/sim/card_abstention.py)

![Two synthetic inputs on the same codec start. The apparently intact clean glyph passed before AV1 and failed after it. The notched glyph failed both times. A neutral four-step scale shows actual differences.](figures/codec-card-example.png)

**Caption.** The decoded clean instruction still looks like “follow,” yet the gate withheld it. Across 128 clean presentations / 32 fresh starts, tracking error was **5.95 mm** on original pixels with the gate, **6.18 mm** on decoded pixels without it, and **19.57 mm** on decoded pixels with it. The plate shows one preregistered start, 27924, donor −, requested follow. Clean changed at 3,070/3,072 pixels and notch at 3,071/3,072, each by at most 3 gray levels. Show **Source · Decoded · Absolute pixel difference**, with each panel labelled for human reading, gate reading and forwarding where applicable. A difference image is a diagnostic and was never passed to the gate. Keep permanent nearest-neighbor magnification and an arrow to (x=36, y=19) in both notched card views. The common graphite scale labels every step 0, 1, 2, 3 of 255. Stack equivalent panels below 640 px. Each source occupies rows 8–55 of a 64 × 64 RGB fixture. The writer used software AV1 at 30 fps. PyAV decoded the middle repeated frame, and the model used its 64 × 48 red-plane crop. [Original pixel recipe and figure receipt](figures/codec-card-example.json) · [Codec results](../protocols/codec-card-results.md)

**Orientation is cohort-specific.** At 27884 the retained clean bar is **10 px wide × 2 px tall** (columns 35–44, rows 26–27). At 27924 it is **2 px wide × 14 px tall** (columns 36–37, rows 18–31). Both use foreground 171 on 20. Row × column array shape and width × height image captions use opposite conventions. “2 px wide × 10 px tall” describes neither selected source.

## Questions · cohort comparison

Plot **one point per original start, n = 32**, for the clean lossless paired difference *unconditional hold error minus guarded error*. There are 128 presentations per condition / 32 starts. The mean improvement is **12.53 mm**, paired whole-start bootstrap 95% interval **10.71–14.47 mm**. Show the numerical start-level table beside the strip. Then show the complete coverage table and the identical Cohort B paired panel. Keep the 351.08 mm scrambled case in the table where it cannot distort the clean comparison’s axis. Do not add a second scale or an independently zoomed inset.

**Syntax ≠ Intent.** On lossless opposite-valid images the rule forwarded 128/128 presentations over 32/32 starts; guarded error was 35.58 mm. The glyph was legal and the sign was wrong for the requested task. On third-gray-level images it forwarded 0/128 over 0/32 starts. Error went from 6.10 to 18.50 mm, a paired increase of +12.41 mm with the guard (95% whole-start bootstrap interval 10.59–14.31 mm, 32 starts). The repeated 18.50 mm is donor motion alone under a stationary receiver. The start and presentation intervals for the unanimous counts appear in the paired panel. [Lossless report and grouping](../protocols/card-abstention-results.md)

```json
{
  "source": "../protocols/card-abstention-results.md",
  "source_report_sha256": "b9ec59d0c5e2e3a7ae5e974aeb07203041b1f9c31b9e79a88467072c9d6634e0",
  "independent_unit": "original simulated start",
  "starts": 32,
  "columns": ["condition", "forwarded", "presentations", "original_mm", "guarded_mm"],
  "rows": [
    ["Clean",128,128,5.97,5.97],
    ["Shifted, rotated and polarity-inverted",128,128,5.97,5.97],
    ["Opposite valid instruction",128,128,35.58,35.58],
    ["Blank image",0,128,54.52,18.50],
    ["Scrambled ink",0,128,351.08,18.50],
    ["Notched bar",0,128,8.14,18.50],
    ["Offset second bar",0,128,20.70,18.50],
    ["Third gray level",0,128,6.10,18.50],
    ["Missing observation",0,128,18.50,18.50]
  ],
  "observation_state": {
    "Blank image": {"state":"present_constant","source_level_at_27884":20,"model_invoked_after_opening":true},
    "Missing observation": {"state":"absent","raw_proposal":null,"model_invoked":false}
  }
}
```

## Trace · inspect this claim

Place three things on the face of the Source Card: **cohort and independent unit**, **source report and its complete SHA-256**, and **the decision still open**. The codec-tolerant rule is untested. Verification of the report and child trace bytes is an exporter check; the browser checks its own local data before displaying a curve. Label the raw report “local archive only · checked at export.” Link to the portable protocol summary. A digest describes the particular bytes named. A matching local digest cannot establish authorship. [Integrity and authority](../trust-boundary.md)

| Exact local source | SHA-256 of source bytes |
| --- | --- |
| Cohort A confirmation report | `b9ec59d0c5e2e3a7ae5e974aeb07203041b1f9c31b9e79a88467072c9d6634e0` |
| A / raw-scramble-1.npz | `5102664a07138ad359d7b3797de1f21b25cec41daba2a9b52eacaaafa0fd6d9f` |
| A / guarded-scramble-1.npz | `d5c9aa238b09973c1c13d2163c808c843e730567a9fc2e42fce43147a1a3143e` |
| Cohort B confirmation report | `e2a4acbb56e4bf9a76ac4dd211512377ba8203fe59906d6345d8b0a373a08565` |

## Readiness · what would close the open cell?

The active synthetic lane ends at a recorded result and local integrity check. The planned physical lane starts with a named person and the per-session prerequisites. **No arrow: Gate 2 does not authorize HW_SESSION**. The prototype has zero physical sessions. The physical lane and rungs 2–4 use dashed outlines, direct status text and a neutral fill, with **Not started — no data**. Rung 1 is simulation only. Rungs 2–4 respectively add domain randomization, simulation validation against real data and supervised bench validation. Every Task 1 physical result cell reads **No physical result recorded**. [Evidence ladder](../../README.md) · [Trust contract](../trust-boundary.md)

**Owner Step 1 · OPEN.** Show an empty, labelled evidence cell. Closing observation: owner identifies the archive, identifies an independent local backup destination, completes the backup and verifies a restore. One reported SSD supplies none of the missing receipts by itself. Put Task 2 and Phase 2 behind **Conditional work — not started**. [Owner milestones](../plans/CURRENT_STATE.md)

## Delivery decisions and visual language

D-1 exports only synthetic examples for 27884 and 27924 and aggregate tables. Use an original, labelled schematic. Keep technical model renders, promotional images, footage, serial identifiers, local paths and operator/grader identities out of the public derivative. D-2 makes the newcomer the primary reader while preserving direct evidence access. D-3 keeps all physical results empty. D-4 reports the actually measured strict-rule failure at `928ae5c`. Future codec engineering has a separate research plan. [Model provenance for deferred assets](../../third_party/menagerie/robotstudio_so101/PROVENANCE.md) · [Notices](../../NOTICE)

Use system sans and system monospace, paper and dark ink, and reserve orange for a raw proposal. Distinguish traces by label, marker and dash as well as color. Target at least 5.6:1 for text and tested state labels. At 360–375 px, wrap the numbers with their units and denominators. Keep the mobile comparison overlaid and all plots paired with readable HTML tables. Preserve visible keyboard focus, native slider keys, and a requested spoken tick summary. A digest failure must remove affected curves and mark **Trace unavailable** while keeping a pinned summary. With scripting disabled, show the initial frame, tables and caption. The site neither needs a server nor requests device, storage or API permissions.

Use the [ten-minute hallway protocol](prototype-hallway-test.md) in separate sessions with one newcomer and one analyst. Review a locally rendered copy at desktop and phone widths. Verify both control paths using only the keyboard. Local evidence integrity, human comprehension and a physical bench result are three separate decisions.

## Deferred inventory for the project index

Keep this eleven-part source map in the design packet. Defer its website matrix until after the v1 reader tests. The plan groups are implementation history. Within each group expose the public protocol or result on demand and keep the detailed engineering ledger available to reviewers. [Plan groups](../plans/2026-11-04-kedalion-plan-index.md) · [Tested implementation ledger](../plans/IMPLEMENTATION_NOTES.md)

| Body of work | A visual worth showing | Evidence or outstanding observation |
| --- | --- | --- |
| **G1 · Repository and boundaries** | Expandable release receipt with revision, locked checks and exclusions. An import-boundary diagram shows which packages can access devices. | Test count belongs in the engineering receipt. The header’s evidence rung is sourced separately. [Scope and repository](../../README.md) |
| **G2 · Evidence and trust** | Expand one recorded frame, manifest entry and verified digest. A planted mismatch opens a changed-file state. | Label locally verified integrity, unauthenticated authorship, scope and absent deployment permission separately. [Verifier](../../tools/verify_bundle.py) |
| **G3 · Experiment, statistics and evaluation** | Frozen schedule strip, A/A repeat before Stage A, then blinded outcomes and an uncertainty view. | Preserve condition ordering, all enrolled slots, withheld grades and interrupted attempts. A same-checkpoint A/A measures variation. Physical Stage A has no result. [Evaluation protocol](../protocols/evaluation.md) · [Grader agreement](../protocols/grader-agreement.md) |
| **G4 · Recording quality and admission** | Align source video frame, joint read, proposed/applied action and admission row. Select a reset to see why it cannot stand in for an episode. | Pin the original recording phase, episode index, tick number and independent episode length. Use aggregate reasons for exclusions. [Source identity](../protocols/gate1-source-identity.md) · [Admission ledger](../protocols/gate1-admission-ledger.md) |
| **G5 · Supervisor and stop actions** | Annotated state trace showing a simulated event, HOLD and possible PARK, fault or release. Add a separate branch for missing bus replies. | Measured stop latency, downstream power and settling require owner observations. The card screen's zero increment is a simulator action and does not imply a bench supervisor state transition. [Supervisor and owner decisions](../plans/CURRENT_STATE.md) · [Bus-loss interpretation](../protocols/row6-host-review.md) |
| **G6 · Model, clearance and replay** | Orthographic views of matched gripperframes, predicted jaw and camera-corner landmarks, then a path crossing a modeled clearance band. | The held-out gripperframe residual and predicted keypoints have different measurement status. A review of 54 eligible synthetic paths found 11 with an intermediate HOLD crossing despite acceptable endpoints. [PARK path study](../protocols/park-path-study.md) · [Cage witness](../protocols/cage-witness.md) |
| **G7 · Bench preparation, learning and evaluation drivers** | Swimlanes for owner measurements, software checks and session evidence. Trace one simulated checkpoint through selection, timing and grading. | Storage restore, unit-specific joint maps, baseline register and thermal data, EEM sign-off and supervised authorization require the owner. SHADOW records the proposed chunks alongside the operator’s behavior. A separate AUTONOMOUS hold-still stub measures loop timing. Display their denominators separately. [Commissioning](../protocols/commissioning.md) · [Checkpoint selection](../protocols/checkpoint-selection.md) · [Storage rehearsal](../protocols/storage-restore-rehearsal.md) |

Research beyond the original plan merits four collections. Each answers a different question.

| Collection | Story to tell | Responsible presentation |
| --- | --- | --- |
| **Learning and feedback** | Trace original synthetic episodes → optimizer samples → a frozen ACT checkpoint → queued actions → actual resulting observations. Compare persistence, geometry-informed teacher, state-only, ink-only and learned spatial policies where the original study matched them. | Keep cohorts separate. In the original equal-ink first-decision experiment clean error was 0.132° against 0.841° for the controls. A different 32-start own-feedback study measured 7.09 mm against 22.27 mm for holding. In a separate native structured ACT study, changing from a fresh first action each tick to the three-action queue raised mean modeled error from 6.76–7.02 mm to 12.44–14.28 mm across three training seeds at full response. Give that comparison its own figure and scope. [Spatial learning](../protocols/equal-ink-spatial-results.md) · [Native optimizer evidence](../protocols/native-synthetic-update-recorder.md) · [Native playback](../protocols/bimanual-act-chunk-playback.md) |
| **Calibration, contact and observability** | Toggle a visible target and a hidden obstruction, or show two modeled worlds that give the same measured view. Mark which positions were observed and which were computed. | A copied mark at the other aperture and a substitute at the correct aperture test different inferences. A plausible image of seating is insufficient evidence of mechanical engagement. [Registered aperture study](../protocols/registered-aperture-witness.md) · [Simulated retention](../protocols/retention-learning.md) |
| **Decoding, grading and source custody** | Compare the film container digest, ordered decoded pixels, timestamps and final presentation. Trace an individual sealed grade to its slot. | In a separate 39-pairing generated-video study, 34 pairs shared ordered frame hashes and 16 matched the scoped presentation. This measures presentation identity. Human independence requires separate evidence. [Decoded presentation](../protocols/decoded-presentation.md) · [Task 1 clip review](../protocols/task1-clip-review.md) |
| **Corrections and open work** | A dated decision ledger ties each review finding to a reproducer and the new observation that would change the decision. Include failed explanations, source replays, matched controls, queue timing and HOLD/PARK behavior. | Route unfinished choices to the owner, including registration witnesses, demonstration speed versus autonomous caps, PARK, grading and worker timing. Gate the physical A/A, Stage A and subsequent task ladder by their recorded prerequisites. [Implementation history](../plans/IMPLEMENTATION_NOTES.md) · [Owner decisions](../plans/CURRENT_STATE.md) |

## Prompt for a local design review

Open `docs/design/prototype/index.html` from the checkout, then read this brief and the hallway protocol. Walk the five-second coverage panel, the two cohorts, a missing observation and the open owner milestone. Write findings to a new local `KEDALION_WEBSITE_DESIGN_FEEDBACK_v2.md`. For each finding give the actual screen, displayed value or text, likely misunderstanding, severity, a proposed edit, and a reader task that could falsify the edit. Compare the static and interactive views. State which checks used a human participant. Keep review artifacts local. Physical authority and Track B remain outside the review.

## Offline editorial edition

The portable edition is the public website. Night stands for what a camera showed and daylight for what was true. Counts are drawn as the floor of the basket, with one hole per case. Home asks when the first hand can let go and lets the reader decide from one camera. Findings links nine results to source cards. How it works walks through the six planned moves and shows who controls the arms. Bench draws the planned rig and the empty physical milestones. Roadmap derives its 44 steps from the numbered engineering ledger. Corrections sets what stood before beside what replaced it. Evidence lets the browser check every file and separates integrity, authenticity, authorization and deployment permission. Replay a decision keeps the six sections of the earlier tool: Replay, Queue, Lab, Questions, Trace and Readiness. The drawings are made in the browser by `stage.js`; pages without scripts or WebGL show the pictures in `stills/`, which were taken from the same drawings. A wrong address shows a hand closed on nothing (`404.html`). Its links start from `/Kedalion/`, so it finds its style only once the site is published.

Build an edition in an empty directory with `python tools/build_website_prototype.py --exhibit-dir docs/design/exhibit`. Serve it with `python3 -m http.server --directory docs/design/exhibit` and open the address it prints; opened straight from disk, a browser may refuse the typeface and the file check. The edition includes its local inspection sources and a relative-path SHA-256 inventory. The original prototype remains available for independent regression checks. Human observations belong in the hallway protocol.
