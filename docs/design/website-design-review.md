# Kedalion website design brief

**Decision requested from the reviewer.** Can a first-time visitor explain what the robots are meant to learn, see what a learned policy actually did on one recorded input, and identify what still requires a human and a physical bench? Review the proposed site against those three tasks. This is a design for a read-only research exhibit. All illustrations, navigation labels and screen layouts below are proposals unless a source is named.

**Lead exhibit.** A clean instruction survived video encoding well enough for the ungated learner to track it, yet the strict gate rejected all 128 decoded clean presentations. It also held on all 512 decoded malformed presentations. Use the paired images and recorded movements below to show how both outcomes arose on the same 32 simulated starts. The lossless predecessor provides the comparison. [Codec results](../protocols/codec-card-results.md) · [Lossless results](../protocols/card-abstention-results.md)

## The story a visitor should take away

Kedalion studies whether two robot arms can learn from human demonstrations to pass and dock a lightweight portafilter replica on one supervised tabletop. There are two SO-ARM101 leader–follower pairs. In the planned collection workflow a person moves both leader arms, both followers perform the task, and two wrist views, one overhead view and joint readings become a candidate demonstration. An admitted set of demonstrations trains a policy. An Action Chunking Transformer (ACT) proposes several future joint targets at once. A supervisor decides which command may be issued on a given tick. Another analyst should be able to reconstruct the evidence behind the final evaluation. [Approved design, §§3.5–3.15](../plans/2026-11-03-manipulation-lab-design.md)

**The current evidence rung is simulation only.** The cue studies on this site use a small pixel-and-joint learner trained on synthetic action targets. Separate experiments exercised native ACT on generated data. Physical grasp, accepted handover, seating within ±15° of the mark, and rotation past it within the time limit are the four cumulative Task 1 criteria. Each still awaits bench evidence. Owner step 1 is open for archive identification, independent local backup, completed backup and verified restore. [Task rubric](../protocols/task1-milestones.md) · [Current project map and owner decisions](../plans/CURRENT_STATE.md)

**Editorial choice.** Open on a single recorded decision. Give visitors one way to change the view, then let them open the evidence for that example. A chronological changelog would be useful to maintainers but would make a newcomer learn the plan before seeing the problem. A dramatic robot montage would need footage and physical outcomes this project has yet to collect. Preserve chronology for the research index and reserve real imagery for a later, separately reviewed evidence rung.

| Visitor | Question on arrival | Useful outcome |
| --- | --- | --- |
| Curious visitor or technical leader | What is the task, and what has actually worked? | Describe the handover, name one simulated finding and point to the first open physical milestone. |
| ML or robotics practitioner | Did the image change the answer? What happened once actions changed later observations? | Compare matched trajectories, inspect a negative control and identify the unit of uncertainty. |
| Independent reviewer | Can I trace a chart to inputs, outputs, scope and an unresolved decision? | Follow a plotted value to its protocol, report identifier, units, denominator and verification method. |

## Five destinations

Use navigation **Lab · Replay · Experiments · Evidence · Readiness**. These are proposed routes for a future local prototype. Prefer short pages with ordinary links and a browser-back path that preserves the reader’s selection. The default journey is **Lab → one replay → its experiment → its evidence**. A returning reviewer can enter through the experiment index.

| Destination | Above the fold | Interaction and exit |
| --- | --- | --- |
| **Lab** | Headline “How does a robot learn when to move?” One-sentence project goal, small line drawing of two leaders and two followers, and an illustrated four-frame Task 1 strip tagged **Planned bench task**. Place **Evidence today · Simulation only** beside the strip. | **Follow one simulated decision** opens the replay below. **What still needs the bench?** opens Readiness. Feature the codec result alongside the original clean case. Show “Clean cards forwarded after AV1: 0 of 128” with its cohort and a link to the plate. |
| **Replay** | One question, one fixed start, the requested instruction and the actual cue visible to the model. Show the donor and receiver in identical coordinates for both compared policies. | Switch cue condition, choose original or guarded controller, step one recorded tick, or open the whole-start table. Link to the specific experiment and original field definitions. |
| **Experiments** | A question-indexed table with columns *Question · Evidence source · Finding · Remaining uncertainty*. Start with learned cues, decoding, own-observation control and object custody. Put other families in the same index. | Filter by learning, geometry, data integrity or evaluation. Each article contains the prospective design, comparator, result, counterexample, independent unit and next discriminating test. |
| **Evidence** | Follow one synthetic episode from the frame and joint measurements through dataset admission, model proposal, command and verified report. Put a person on the authorization branch. Use the label “pixel check” in Replay, “episode admission” for Gate 1 and “promotion review” for Gate 2. | Selecting a step reveals its inputs, output, verifier and decision owner. **Inspect this claim** opens a readable source card. This page can explain planned hardware records alongside existing synthetic records by labelling each example. |
| **Readiness** | **Owner step 1 open** in text. A four-rung ladder shows simulation only, simulation plus domain randomization, simulation validated against real data and supervised bench validation. The rung is sourced from the project README. | Expand owner milestones to see which observation would close each. Show later benchmarks, the Task 2 towel-fold ladder and Phase 2 handheld capture as conditional work. Use “Unmeasured” for an absent physical threshold and “No physical result recorded” for the Task 1 chart. [Evidence ladder](../../README.md) · [Owner milestones](../plans/CURRENT_STATE.md) |

## Screen and figure specifications

### 1. The opening bench diagram

Draw the leader pair on the left and the follower pair on the right of a plan view. Draw one connector from each leader to its matching follower. Place the two wrist cameras on the followers and the overhead camera above the workspace. Use a distinct symbol for the human supervisor holding the e-stop. A second four-panel diagram shows *grasp → transfer → seat → rotate*. Show the object mark and receiver aperture in the last two panels. A model outline is permissible when labelled **Design schematic**. A rendered arm is labelled **Simulation**. A physical-task outcome appears only with a named evaluation scope and evidence for its four stages.

The following sketch uses the same reading order on desktop and in a single mobile column.

```text
Kedalion                       Lab   Replay   Experiments   Evidence   Readiness
How does a robot learn when to move?         Evidence today · Simulation only
Human demonstrates → two followers perform the planned handover.
[Leader pair + human]          [Follower pair + cameras and replica]
Grasp                 Handover                 Seat                 Rotate
[Follow one simulated decision]                [What still needs the bench?]
One decision   Why did the simulated receiver hold on a proposed 12.37° lift?
```

### 2. Paired decision replay

Default to the first confirmation group of the lossless abstention study, **27884**, negative donor direction, requested **follow**, tick **1**. This selection is deterministic. Slot 0 is the common opening hold. Compare the original frozen learner against the same weights plus the pixel rule. Each controller subsequently receives the joint history produced by its own earlier actions. Let visitors select another recorded group, direction, task and condition. Changing groups resets both timelines to the same selected tick. Separate this from the later codec cohort.

```text
Simulation replay        Start 27884   Donor −   Task follow   Slot 1 (range 0–31)
What was seen?            [exact card raster]     Desired receiver direction
What did the learner do?   Original                 Same learner + pixel check
Raw proposal               three joint increments   three joint increments
Issued movement            forwarded                held • zero increment
Receiver trajectory        model path A             model path B    [mm]
[Previous slot] [Next slot] [Play]   [Open all starts]   [Inspect this claim]
```

**An actual frame for the storyboard.** On this start the clean card has a 10 × 2 foreground bar (gray level 171) on background 20. Preserve the entire 64 × 48 field when showing its placement. On the scrambled observation at the same tick the two controllers both proposed **[+5.59, +12.37, −0.38]°** for shoulder pan, shoulder lift and elbow flex. The original issued all three. The guard issued **[0, 0, 0]°**. At that tick’s end the original receiver was **78.59 mm** from its opening site and the guarded receiver **0.00 mm**. The latter still had **10.00 mm** of tracking error because the donor had moved. Source joins use group, direction, requested task, family, policy and tick. The two archived source filenames are `raw-scramble-1.npz` and `guarded-scramble-1.npz`, with SHA-256 prefixes `5102664a0713` and `d5c9aa238b09`. The pinned parent report identifies both complete hashes. [Source report binding](../protocols/card-abstention-results.md) · [Trace field producer](../../src/kedalion/sim/abstention_rollout.py)

Draw a common-axis XY projection with labelled axes and fixed units. Name the full XYZ distance separately. Use equal aspect ratio and identical bounds for left and right panels. Avoid independently zooming the held path until it looks like movement. For missing images show **Observation absent · no model proposal** with a visually distinct empty region. A blank image shows its actual constant raster. Distinguish *proposed*, *issued* and *executed after limits*. Keep controller clipping visible even if a plotted trace fits the viewport. Motion playback is a read-only rendering of stored arrays.

### 3. From original pixels to decoded pixels

The figure below uses a prespecified start from the separate codec confirmation cohort. The column labels are **Source · Decoded · Absolute pixel difference**. Show the original raster enlarged with nearest-neighbor sampling. A switch can add an enlarged defect inset. State the value range or amplification used by the difference map. A pixel-difference intensity is a display quantity, independent of a motor increment or a gate verdict. Give every panel a text label and a numerical equivalent.

![Six panels show source, decoded and absolute difference images for clean and notched simulated cards. The clean input changes from follow to malformed. The notched input stays malformed.](figures/codec-card-example.png)

**Caption to publish with this plate.** Simulated start 27924, negative donor direction, requested follow. Two images can look almost identical to a person and receive different decisions. In the clean row, 3,070 of 3,072 pixels changed, by at most three gray levels. The input went from *follow* to *malformed*. In the notch row, 3,071 of 3,072 pixels changed, also by at most three levels. Both observations were classified *malformed*. Both rows use the same difference scale, from zero to the measured maximum of three gray levels. It shows absolute pixel changes, independent of joint motion. Each card is the middle of three repeated source frames. The 64 × 48 grayscale card occupies rows 8–55 of a 64 × 64 RGB fixture. The native LeRobot writer used software AV1 at 30 fps, followed by PyAV decoding and a fixed red-plane crop. The recorded fixture is synthetic. [Figure inputs and pixel receipt](figures/codec-card-example.json) · [Codec experiment and results](../protocols/codec-card-results.md)

**What the cohort says.** The gate admitted all 128 original clean cards and **0/128** decoded clean cards across the same 32 fresh starts. All 32 groups lost clean coverage (95% Wilson interval for a group with all four clean presentations rejected, 89.3–100%). Only 6/128 decoded restyled cards passed, all with the requested sign. All four restyled presentations were rejected in 27/32 groups (95% Wilson interval 68.2–93.1%). All 512 decoded malformed presentations were held across four families. The 32 starting groups are reused across families. A chart of malformed rejections alone would conceal the failure on clean inputs.

Put three aligned clean-input values next to the coverage chart: **5.95 mm** trajectory error with original pixels and the gate, **6.18 mm** with decoded pixels and the ungated learner, and **19.57 mm** with decoded pixels and the gate. The last value equals unconditional holding. This isolates the change in what the learner can predict from the change in what the pixel check lets it execute. This is a new cohort. Leave the earlier lossless baseline in its own panel.

### 4. Cohort comparison

A compact horizontal dot plot shows whole-trajectory error in millimeters on a single scale. Use paired symbols and direct labels for original and guarded. Show the full-range plot first, then offer a labelled magnified inset with its own scale for the clean and near-clean range. Below it place the acceptance table and a histogram or ordered dot strip of **per-original-start paired differences**. Display intervals only where the report supplies them. A separate tab shows first-action mean absolute joint error in degrees. The arm can hold at zero displacement while accumulating positive tracking error. Show these as separate measures.

The JSON below is a buildable content example for the **lossless** chart. The rows reproduce the portable study report at its displayed precision. Exact plotted values, group scores and any interval come from the report identified by the digest. Each condition used 32 original starts, two donor directions and two requested tasks. A result unanimous in all 32 original groups has a 95% Wilson interval of 89.3–100% for that group-level outcome. Across the four malformed families the guarded run held 512/512 trajectories. These families reuse the same starts. Separate the blank and missing cases. For the clean comparison with unconditional holding, the whole-start paired bootstrap improvement was 12.53 mm (95% interval 10.71–14.47 mm). [Results, grouping and interval method](../protocols/card-abstention-results.md)

```json
{
  "source": "../protocols/card-abstention-results.md",
  "source_report_sha256": "b9ec59d0c5e2e3a7ae5e974aeb07203041b1f9c31b9e79a88467072c9d6634e0",
  "independent_unit": "original simulated start",
  "columns": ["condition", "forwarded", "presentations", "original_mm", "guarded_mm"],
  "rows": [
    ["Clean", 128, 128, 5.97, 5.97],
    ["Opposite valid instruction", 128, 128, 35.58, 35.58],
    ["Scrambled ink", 0, 128, 351.08, 18.50],
    ["Third gray level", 0, 128, 6.10, 18.50]
  ]
}
```

### 5. Evidence and authority

Put these two paths on different rows. A visitor can walk the upper row using stored data. The lower row shows which party could permit a future physical session. The post-session evaluation incorporates the schedule, observations and sealed grades. A verdict may inform a human decision. A verifier cannot create the session authorization. [Trust contract and required scope sentence](../trust-boundary.md) · [Evaluation and grading](../protocols/evaluation.md)

```mermaid
flowchart LR
    A["Recorded episode + sidecar"] --> B["Gate 1 admission"]
    B --> C["Admitted training view"]
    C --> D["Selected checkpoint"]
    D --> E["Promotion evidence"]
    E --> F["Gate 2 review"]
    S["Named human + session prerequisites"] --> P["HW_SESSION for one supervised slot"]
    P --> R["Supervisor checks a proposed action"]
    R --> T["Recorded outcome + sealed grades"]
    T --> V["Post-session evaluation"]
```

A source card exposes the experiment question, evidence scope, code revision, model/weight identifiers when applicable, comparison and units, independent start count and presentation count, missing observations, integrity check, and remaining owner decision. A hash match supports internal consistency of supplied bytes. The semantic fields for authenticity, authorization and deployment permission remain separate. The proposed footer reproduces the repository’s exact scope sentence across result and export views:

> Single-lab evidence from one supervised SO-ARM101 bench or its simulation, labeled by scope; it is not independently authenticated and grants no deployment permission.

## Project inventory for the experiment index

Build the following source map into the site's content model. The plan groups are implementation history. Within each group expose the public protocol or result on demand and keep the detailed engineering ledger available to reviewers. [Plan groups](../plans/2026-11-04-kedalion-plan-index.md) · [Tested implementation ledger](../plans/IMPLEMENTATION_NOTES.md)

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

### Evolution of the lab

Give the experiment index a compact *Why this study came next* chronology. Each milestone names the kind of evidence that changed a design decision.

1. **Design to tested software.** The seven plan groups supplied the recording, learning, evidence and evaluation path. Subsequent servo-behavior reviews used lag, blocked-jaw, quantization and partial-reply cases to expose problems in tracking, bus reads, PARK and acceptance order. Show a before/after timeline for one recorded software regression. Label the simulated device response and the owner procedure separately. [Review record and owner procedures](../plans/IMPLEMENTATION_NOTES.md)
2. **From a passing check to its original source.** The C1–C3 and N7–N14 continuation tightened grading seals, timing sources, slot order, attempts, engine identity and source coverage. A useful visual follows one real type of mismatch, such as a correct decoded picture with different timing, into the changed interpretation. [Release history and boundaries](../plans/CURRENT_STATE.md) · [Presentation checks](../protocols/decoded-presentation.md)
3. **From “a model was trained” to “an observation caused a useful action.”** Separate control experiments found useful structure in joint history, showed where total ink was a shortcut, then held state and ink constant while changing spatial structure. Current work follows those same questions through refusal and video processing. Keep native ACT, simpler regressions and the small spatial learner recognizable in every legend. [Training controls and comparisons](../protocols/equal-ink-spatial-results.md) · [Follow-up study](../protocols/card-abstention-results.md)
4. **From simulator evidence to future bench decisions.** The proposed physical sequence needs a kept pilot, 100 admitted demonstrations (ten in each of ten planned cells), a frozen checkpoint, separate performance/timing evidence, named session authorization, a same-checkpoint A/A and supervised Stage A. Mark D-G speed-envelope choice, D-15 grading/staffing and the real seating witness as owner decisions at their dependencies. Keep physical result cells visibly empty until the named source exists. [Collection coverage](../protocols/stage-a-cell-coverage.md) · [Current owner decisions](../plans/CURRENT_STATE.md)

## Visual system and interaction details

Use a light instrument-panel spread with warm paper `#FAF9F5`, dark ink `#17282D`, generous margins and sparse rules. Main headings use **Source Sans 3** and a bold weight. Use **IBM Plex Mono** for coordinates, hashes and table numerals. A system sans-serif and system monospace preserve layout when local font files are unavailable. Keep labels in sentence case. Use dark blue `#285F91` and a solid line for issued motion, burnt orange `#9C4F17` and a dashed line for raw proposals, and graphite `#46595F` with an open circle for a held receiver. Add direct labels and shape keys. The text colors specified here have at least 5.6:1 contrast on the paper background. Verify adapted themes and overlays independently.

- **Desktop.** Give the replay two equal columns, a shared horizontal tick scrubber, and a source card below both. Put units beside the axis and current values. Align labels so switching raw/guarded preserves eye position.
- **Phone and keyboard.** At narrow widths keep the scope, condition, aggregate denominator and primary outcome visible before the plot. Stack the two controller rows on one scale and repeat the selected tick once. Large tables can scroll in a labelled region. Provide previous/next buttons and a native slider with a visible focus ring. The screen reader can request “Read selected tick” without announcements at playback speed.
- **Motion and fallback.** Start paused. Honor reduced motion. Preserve a static frame, caption and equivalent data table when JavaScript, a model renderer or a media decoder is unavailable. No hover-only information. If the study file is absent or its digest differs, show **Trace unavailable** and retain the pinned summary and reference. A failed digest must remove the affected curve.
- **State vocabulary.** Use *Simulated* beside model data and *Observed in simulation* beside a recorded simulation value. Use *Planned* for a future procedure and *Awaiting owner evidence* for an open physical dependency. Use words with the icons. Use a dash with the reason for an inapplicable input. A numerical zero is reserved for an actual zero.
- **Export behavior.** Any saved image or printed view carries its scope, units, cohort, start count, controller comparison, relevant exclusions and source identifier. A deep link may include only named public selectors. The page must never request a user’s local archive path, API key, USB access or device permissions.

## Assets, consent and publication boundaries

| Material | Availability | Treatment proposed for a future website |
| --- | --- | --- |
| Source cards, decoded cards and simulated trajectories | The local studies retain generated bytes. The embedded codec figure accompanies this brief. Some raw archives are deliberately kept beside the checkout. | Export only a reviewed, minimal public derivative with source digests, dimensions, axes and alt text. Keep the design understandable when only this Markdown file is shared. Asset paths for a future site need their own inventory. |
| SO-101 render and geometry | Pinned MuJoCo Menagerie XML and declared meshes with provenance, file digests and Apache-2.0 license. The upstream promotional PNG is absent from the vendored set. | Use a new orthographic model render or a simple original schematic. Retain upstream credit and notices, identify the render as simulated and review rights for the exact asset exported. [Model provenance](../../third_party/menagerie/robotstudio_so101/PROVENANCE.md) · [Model license](../../third_party/menagerie/robotstudio_so101/LICENSE) · [Repository notices](../../NOTICE) |
| Rig photography, human videos and real object trials | No approved physical trial media in this design packet. The owner has open bench prerequisites. | Use the labelled line drawing and planned-task storyboard. Real footage would require consent, review of faces, hands, serial labels, reflections and location clues, plus a recorded rights decision. |
| Evidence bundles, manifests and logs | Implemented schemas contain local operational details. A report hash binds the named bytes. | Export only the named chart inputs. Omit operator and grader identities, absolute paths, private repository labels, session credentials and raw device inventory. Keep the inspector read-only. Review license and attribution per source before any distribution. |
| UI assets and fonts | Palette, wireframes and visual conventions are design proposals. | Use local assets and system fallback fonts. Ship no trackers, third-party embeds, external font fetches, analytic beacons or interactive controls capable of acting on a rig. |

## Delivery scope and review tests

**First local prototype.** Build one static study page and one replay backed by a checked synthetic extract. Select the clean and scrambled lossless examples above, then add the codec comparison. Progressive enhancement may supply scrubbing. Static figures and data must carry the same conclusion. Build the index, evidence explanation and readiness view after the one-example path is coherent. Any public release remains a distinct owner decision.

| Acceptance exercise | Observable pass criterion |
| --- | --- |
| Give the landing page to a newcomer | They can name the physical task, identify which evidence was simulated, and find the missing storage evidence without reading a commit log. Record confusing phrases in review notes. |
| Inspect the worked scrambled frame | For group 27884 at the stated tick, the raw proposal is preserved, guarded issued and executed movements are zero, and tracking error remains visible. Change to *missing* and the raw proposal has no numerical value. |
| Present two kinds of misleading input | A malformed glyph can withhold motion. In the lossless study a valid swapped glyph passes the shape check and changes the action. In the codec study the primary decoded swapped observations were all rejected. Show that distinction without color or animation. |
| Change the observational unit | An individual replay always identifies one start. Switching to cohort results displays 32 original starts and the within-start presentations. Identical start IDs stay paired across conditions. |
| Break provenance or disconnect the network | A damaged extract omits the affected curve and identifies the failure. A checked local copy still renders static diagrams, captions, tables and the owner-state summary offline. |
| Review on a phone and with keyboard only | The full replay path works without horizontal page overflow or pointer hover. Returned focus, reduced-motion behavior, ordered headings, figure alt text and equivalent tables remain intact. |
| Review a new claim before publication | Identify its owner, immutable source, observation unit, rights, remaining uncertainties and evidence rung. A changed report requires regeneration and a new receipt. Leave open physical milestones visibly open. |

**Open design choices for the owner.** Decide which synthetic extracts and model renders can leave the lab, whether the site should primarily serve a curious public reader or a technical reviewer at launch, and what independent observation would support a later real custody/seating story. The proposed starting choice is a newcomer-facing landing page with one-click evidence access. The owner can review the existing copy and diagram before building a website.

## Copyable Claude design review prompt

```text
Review this Kedalion website design as an independent information designer and robotics research reviewer. You may receive only this Markdown brief. Use its worked trace, example chart rows, evidence distinctions and scope statements. If the repository is available, follow the relative sources before challenging their numbers. Mark unavailable evidence explicitly.

Write a new local Markdown file named KEDALION_WEBSITE_DESIGN_FEEDBACK.md. Keep an existing feedback file intact by selecting an unused revision suffix. Review the proposed design only. Do not build or publish a site, operate devices, upload assets, use a paid API or change the project.

Open with a decision on whether this design is ready for a local prototype and the strongest reason. Walk through one novice path, one practitioner replay and one independent-reviewer source check. For each important finding give priority, affected screen or figure, exact example from the brief, likely reader inference, a concrete change, and a test that would reveal whether it helped. Assess whether the page makes both findings visible: the gate held on 512 malformed decoded presentations and rejected all 128 clean decoded presentations. Challenge any implied claim that these repeated cases are independent starts. Audit the source/decoded/difference figure, action units, original-start denominators, planned versus observed task state, missing/blank handling, validity versus intended instruction under original and decoded pixels, trust and authority, mobile access and rights to the proposed assets. Name at least one chart or interaction to remove if necessary. Include a revised above-the-fold wireframe in plain text and specific caption changes for the paired replay.

Distinguish release blockers, editorial improvements and decisions for the owner. Explain what can be learned on a local prototype, what needs user observation and what needs real bench evidence. End with the top risks with mitigations and the next three actions.
```

**Recommendation.** Prototype the replay plus its evidence card first. **Top risks and mitigations.** Avoid mistaking simulation for physical performance by labeling the environment on every panel and export. Avoid overstating a cohort by keeping original starts visible. Avoid mistaking a correct hold for task tracking by drawing actual displacement and tracking error separately. **Next three actions.** Have Claude critique this brief, revise one representative screen and its caption, then review the offline prototype with a newcomer and a second analyst.
