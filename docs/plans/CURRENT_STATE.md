# Kedalion implementation and owner decisions

Kedalion asks whether a policy trained from demonstrations can hand over and dock a lightweight object on a particular supervised bench, and whether a second analyst can reconstruct the conclusion. It uses two SO-ARM101 leader–follower pairs, ACT action chunks, a Mac mini M4 Pro and LeRobot 0.6.1. An operator collects demonstrations, reviewers admit episodes, a frozen rule selects the checkpoint, and the planned blinded grading procedure scores recorded slots against the preregistered rubric. The first comparison is a same-checkpoint A/A pilot followed by Stage A. [Design §§3.5–3.10](2026-11-03-manipulation-lab-design.md)

## December 10 · closing corrections and software freeze

Evaluation summaries now combine grader faults, launcher exit codes and HOLD flags before
unblinding, including the A/A block; incomplete launcher records are refused without writing
the unblinding record, and original grades remain unchanged. The recorder record and exhibit
now include the interrupted natural-idle attempt and shared-host exposure, while the placement
and refill notes distinguish inherited terminals and isolated replies from broader claims.
Discretionary software is frozen after this increment. Reopen only for a reproduced
evidence-integrity or evidence-loss defect, or a specific owner decision naming the blocked
item; any new study needs a registered scope and the owner's authorization before execution.
Stock remains selected, and Owner Step 1 and every physical authorization remain the owner's.
[Evaluation](../protocols/evaluation.md) · [Refill arithmetic](../protocols/chunk-refill-arithmetic.md)

## December 8 · decision after the native recorder study

Stock remains the default recorder. Four of four time-constraint cells in the registered
device-free LeRobot comparison met the clock, storage and sidecar criteria. They started
14,400 of 14,400 scheduled slots and performed zero PNG file operations between first and
last tick. The two stock cells assigned to natural idle level 128 used forced tier 2 and
missed 308 and 110 of 3,600 starts, respectively. The registered positive control required
two genuinely idle stock episodes. A level-0 stock run ended in LIVENESS_HOLD and an
ordinary-clock fallback retry expired before dispatch. The episode buffer reached about
10.2 GiB process high water and the longest selected time-constraint post-loop close took
116.41 seconds. These are fixed episodes on one host with blocking fake devices.
One time-constraint attempt ran under natural idle level 128 with 3,596/3,600 starts, was
interrupted before scoring and is absent from the selected cells. Other work shared the Mac,
with unrelated process trees at or above 580 CPU percentage points at one or both boundaries
of 8/12 selected cells after rounding to whole points (7/12 unrounded). The last
stock cell read 531.4 and 579.7 points. The 580-point cut was chosen after inspection.
[Registered comparison](../protocols/recorder-controlled-repeat.md)

Gate 1 v2 now checks consecutive slot identity, median period within 1 ms and first-to-last
span within one nominal period. Grading requires the returned launcher attempt. Interrupted
native recordings can recover their indexed prefix. An unconfirmed shutdown closes the
sidecar first, and failed native metadata finalization suppresses a destructor retry.
[Admission evidence](../protocols/gate1-admission-ledger.md) · [Shutdown evidence](../protocols/shutdown-confirmation.md) · [Grading custody](../protocols/slot-execution-custody.md)

The placement screen found acceptable dock branches at 5 of 27 model locations under the
120 g load model. The handover has not been searched: all 24 terminals inherited from the
November gauge study fail the simulated cage screen, with limiting classes of 17
gripper-to-gripper, 3 inter-arm, 3 table-to-link and 1 table-to-jaw clearances; the gripper
class uses the 40 mm inter-arm fallback because its real minimum is unmeasured. A full-task
placement recommendation remains open. Twelve frozen RGB ACT checkpoints reproduced their
original FIFO errors on the 16 held-out starts. Four-head replay averaged 20.529 mm versus 19.805
mm for a stationary receiver and 4.320 mm for the geometry teacher. The decoder has four
heads. Longer distinct-head comparisons require a different model.
[Placement](../protocols/task1-placement-study.md) · [Frozen queue study](../protocols/frozen-queue-autopsy.md)

The lift-then-fold PARK model finished 44 of 54 original starts and refused 10. The
expiry candidate tripped 25 of 25 nominal scenarios. The frozen-camera candidate tripped
25 of 25 visually static controls with changing commands. All are simulated candidates.
The existing stop policy remains selected. [PARK](../protocols/screened-park-comparison.md) · [Stop reactions](../protocols/stop-reaction-comparison.md) · [Refill reserve](../protocols/chunk-refill-arithmetic.md)

A separate ten-minute rollout bench retained 18,000 of 18,000 timed sidecar writes
and flushes on the qualified retry. Its maximum was 3.737 ms. In the recorder study
two writes in one stock attempt exceeded a nominal period, including a 630.143 ms
write. The two paths and conditions answer different questions. Each of six heartbeat
attempts crossed the registered external-load limit. Their observed gaps cannot set a
quiet-host bound or justify changing the relay timeout.
[Host timing protocol](../protocols/host-sidecar-heartbeat-windows.md)

Owner Step 1 remains open. The next owner evidence is the archive identity, independent
backup and verified restore. The offline exhibit gives the rig, findings, corrections and
owner roadmap their own pages. Physical milestone cells await observations.
[Open the exhibit](../design/exhibit/index.html) · [Owner procedures](IMPLEMENTATION_NOTES.md)

## December 4 · controlled recorder and interruption follow-up

The controlled recorder comparison completed 12 episodes with the declared timer
conditions observed. In the two forced stock runs, 788 and 787 of 900 starts arrived.
Both grid configurations started all 3,600 slots across four episodes each. The ordinary
grid exceeded the 40 ms p99 period limit in both forced runs (42.39 and 42.40 ms). The
time-constraint grid's worst episode p99 interval was 33.42 ms. Three image writes at
one natural-condition tick missed their deadlines, so neither configuration met the
preregistered component criteria. All saved frames decoded. The next software question is
where the coincident image-worker delay occurred and how to measure its effect on backlog
and acquisition separately. [Controlled recorder protocol](../protocols/recorder-controlled-repeat.md)

Device-free regressions with LeRobot 0.6.1 show that unconfirmed shutdown closes committed
Parquet data and metadata. A native test reopened every previously saved AV1 frame with
pending frames excluded. Interrupted replay now covers a successful observation followed
by release failure, and a terminal writer failure can retain the verified prefix with an
unknown disposition. Failed-read refills retain sender evidence. A consumed attempt with
invalid evidence pauses the frozen evaluation block and retains a diagnostic export path.
[Shutdown](../protocols/shutdown-confirmation.md) · [Portable execution evidence](../protocols/slot-execution-custody.md)

## December 1 · paired recorder pacing and interrupted replay

In the 30-second paired comparison, the fixed-grid arm started all 900 observations in each
of eight primary episodes. It submitted all 7,200 on time, and all 10,800 PNG writes in its
four writer episodes finished by their frame deadlines. Its per-episode p99 start intervals
were 33.42–38.47 ms. Stock collected 822–899 per episode. Two of eight stock episodes met
the preregistered lag rule, short of the six required to qualify a recorder change. A matched
repeat in host conditions that reproduce the earlier drift remains the decision point.
[Paired timing protocol](../protocols/recorder-pacing-comparison.md)

The portable reader now reconstructs the verified prefix of a rollout interrupted by a
failed read and release. It reports the terminal tick and observed write disposition
separately. The receipt binds the checked transition bytes to the executing supervisor
and bounds their observation time. Legacy evidence without a covering time retains the
prefix and labels the state coverage insufficient. Policy and MCU worker joins have finite deadlines. Rollout attempts to close the evidence
file even when shutdown remains unconfirmed.
[Execution custody](../protocols/slot-execution-custody.md) · [Shutdown](../protocols/shutdown-confirmation.md)

## December 1 · production queue and fault evidence

The next build direction is now the production control path. A retained 175-case matrix
(19,600 ticks) exercises the actual queue, guard, sidecar and supervisor with a moving stub,
logical time and immediate fake joint response. The matched correction checks current camera
timing before the queued goal is issued: stopped-camera HOLD moves from five to four ticks
after onset; an absent frame faults on the onset tick with zero changed targets. All 125
paired non-camera cases retain identical metrics. Policy loss can still drain 12–23 queued
commands. Fresh-stamped frozen content remains undetected; repeated sampled hashes are now
logged without changing the online reaction. [Protocol, results and limits](../protocols/feed-fault-bench.md)

Production rollouts now retain delivered chunks, source horizons, nested blends and issued
outcomes in a separate archive bound to the completed sidecar. A seeded, untrained CPU ACT
fixture produced two 25-action chunks through the real spawned link, and its reader rebuilt
all 14 logical ticks. The harness waits between ticks, so this is interface evidence rather
than timing qualification. [Native feed smoke](../protocols/native-feed-smoke.md)

The full fake-device lifecycle now reaches from a refused refill through slot exit, PARK,
release and launcher evidence. Shutdown distinguishes completed torque-register readback from
supervisor state, malformed or unknown MCU reports, partial connections and an observed cut.
Recording and SHADOW finalize their video context only after confirmation, and independent
cleanup preserves the original error. [Shutdown behavior and limits](../protocols/shutdown-confirmation.md)

A report-only execution group binds each attempt's available chunk, rollout, cleanup and
transition bytes into portable evaluation bundles. It replays commands without the original
session directory and explicitly labels legacy, missing, preexisting and interrupted evidence.
It changes no grading or launch authority. [Portable execution custody](../protocols/slot-execution-custody.md)

## December 1 · native timing and startup cleanup

On an M4 Pro, a spawned, untrained ACT fixture received three generated 640 × 480 images.
All 80 requested chunks returned within the 416.67 ms budget. With recording enabled, the
two CPU runs had p95 request-to-receipt times of 108.23 and 109.46 ms after the image-writer startup fix. The MPS runs recorded
72.79 and 75.07 ms. The absolute scheduler met all 960 caller deadlines, and all 1,440 PNG
writes returned by their frame deadlines. Saving four-second episodes took 3.62–3.79 s after
capture. These are short software workload measurements. [Measurement protocol](../protocols/native-load-deadlines.md)

A separate stock LeRobot teleoperation loop recorded 139 frames in each of two five-second
episodes (150 nominal slots each). All submitted frames decoded from each camera. The capture
body stayed within one period on all 278 iterations, while 258 submissions missed their original
absolute deadline. The discard controls also accumulated lag. Compare pacing strategies on
identical frames and duration before changing the recorder. Camera and serial acquisition,
physical shutdown, task performance and general deadline reliability require further evidence.

Startup exceptions now unwind acquired resources before follower connect. A failed read followed
by a failed torque-release callback retains the terminal error alongside the original read row.
Replay checks the transition journal through the terminal event. [Shutdown protocol](../protocols/shutdown-confirmation.md)

Owner Step 1 remains open. A future online content rule needs a named failure model and
static-scene controls. The card/AV1 studies below remain frozen proxy evidence.

## Decision facing the next reviewer

Owner step 1 is open. One SSD is owner-reported. The owner still needs the archive identity, an independent local destination, a completed backup and a verified restore. The physical task requires an admitted demonstration dataset and a named supervisor. All results in this section come from generated observations or local CPU programs.

| What changed in the software | What a reviewer can conclude |
| --- | --- |
| Original-frame custody now extends from synthetic dataset rows and optimizer draws to frozen checkpoints, issued action chunks and their later playback. A separate presentation receipt binds the actual graded stream and distinguishes visual, timing and source identity. | A second analyst can reconstruct what a run consumed or showed. Human independence, real-object contact and physical task completion still need observations. [Frame recorder](../protocols/native-synthetic-update-recorder.md) · [Presentation evidence](../protocols/decoded-presentation.md) |
| Trained RGB policies now run against their own observations across disjoint original starts. Stock, issue-posture residual, recent-motion and target-scale controls separate encoding from learning. An intervention swaps only the future video suffix while preserving raw opening observations. | On 16 holdout starts, all twelve matched native RGB policies lost to a stationary receiver in every group under the configured queue. Encoded opening bytes changed six policies’ predictions on 29/32 separate groups. Score action error in degrees, trajectory error in mm and physical trial success separately. [Opening intervention](../../src/kedalion/bringup/opening_crossover.py) |
| Observation-only fits use precisely recruited training postures. Separate experiments label states visited by the teacher or by a clone under native actuators. | All five eight-start fits reached full numerical rank but their ideal-plant errors ranged from 29 to 128 mm. On a different held-out set, native teacher-visited labels gave 5.68 mm ideal and 9.93 mm stock error, versus 5.78 and 20.36 mm for the prior. These results concern a two-arm relative-position fixture. [Original-start recruitment](../../src/kedalion/sim/training_coverage.py) · [Prior-anchored fitting](../../src/kedalion/sim/anchored_refit.py) |
| A calibrated model-geometry study retains every requested layout, actual sampled clearance and withheld trajectory. Retention studies deliberately hide obstructions from the learner. | At one registered uncertainty rank the wide-marker geometry retained 48 of 128 enrolled paths with zero sampled false clears. Clustered markers retained none. Hidden obstructions produced apparent retention; custody and seating require separately observed witnesses. [Registration screen](../protocols/registration-uncertainty-screen.md) · [Object-retention controls](../protocols/retention-learning.md) |

On 32 further generated starts, changing the model’s target anchor mattered more than encoder rounding. With both arms’ grid observations one slot old, the teacher-visited clone reached 10.47 mm on the ideal plant when the simulator applied an increment to its current state and 52.42 mm when the absolute target used the sensed state. On native position actuators the corresponding means were 15.76 and 19.52 mm. The emitter stores each arm’s source tick and the target the policy could actually specify. The numerical comparison independently reconstructs the complete prescribed donor path and both gripperframes, including the terminal tick. [Sensed action target](../../src/kedalion/sim/sampled_joint_target.py) · [Original-source geometry comparison](../../src/kedalion/sim/trajectory_comparison.py)

Keep evidence of mechanical engagement separate from aperture location. A registered camera witness identified a copied mark at the other aperture in all 24 matched cases. It abstained on all 24 moved-aperture cases. A substitute inside the selected aperture produced the same views and response in all 24 pairs. A prospective leverage study observed zero joint-box clips in 32 new starts, so detection sensitivity could not be estimated. A reported outlier still requires a separate decision about supervisor behavior. [Registered aperture witness](../protocols/registered-aperture-witness.md) · [Training leverage](../../src/kedalion/sim/training_leverage.py)

The paired visible-instruction fixture assigns opposing three-joint movements to identical arm histories. A first-decision experiment fits two regressions to the same examples and uses total pixel contrast as the visual feature. The equal-ink control preserves the visible choice while making that feature identical for opposite answers. On 32 fresh original starts, the state-only fit reached 0.8523 degrees per receiving joint. The pixel fit reached 0.1177 degrees with its familiar contrast-area cue and 0.9144 degrees when the two visible instructions had equal area. Blank and swapped cards are evaluated on the very same weights. The follow-up below tested a learned spatial representation on separate first-action and closed-loop starts. [Frozen first-decision comparison](../protocols/learned-visible-motion-study.json) · [State and pixel regression](../../src/kedalion/sim/cue_motion_regression.py) Preserve original-start splits, blank and swapped cues, state-only and geometry references, and a policy-driven held-out rollout. The owner's local disk procedure includes a content comparison after restoring the preparation files. [Cue dataset specification](../protocols/visible-motion-task-study.json) · [Storage restore rehearsal](../protocols/storage-restore-rehearsal.md)

On equal-ink cards the frozen spatial learner reached 0.132° first-action error against 0.841° for state alone. In a separate 32-start simulation, feeding it its own observations reduced trajectory error from 22.27 mm for holding to 7.09 mm. Scrambled cards raised it to 357.77 mm. The follow-up below measures an explicit hold decision. [Study results and artifact digests](../protocols/equal-ink-spatial-results.md) · [Spatial learner](../../src/kedalion/sim/spatial_cue.py) · [Own-observation rollout](../../src/kedalion/sim/cue_feedback.py)

The lossless glyph check preserved the frozen learner’s 0.119° first-action error and 5.97 mm whole-path error on 32 further clean starts. All 512 malformed-card trajectories held exactly. A swapped valid card still reversed the task, and some rejected defects left the original learner capable of useful tracking. The next transfer question is whether decoded video retains the cue and whether a previously queued action would move the receiver after a cue goes invalid. [Abstention results](../protocols/card-abstention-results.md) · [Study runner](../../src/kedalion/sim/card_abstention_study.py)

After a real local AV1 encode and decode, the lossless rule admitted 0/128 clean primary presentations, compared with 128/128 source presentations on the same 32 fresh simulated starts. It kept the receiver stationary on all 512 decoded malformed trials. Clean trajectory error was 6.18 mm for the ungated learner and 19.57 mm when the gate withheld movement. Keep this lossless baseline frozen. The production queue study above now takes priority; codec-tolerant admission is deferred. [Codec results and frame provenance](../protocols/codec-card-results.md) · [Matched simulator](../../src/kedalion/sim/codec_card_study.py)

For the next software study, freeze original start groups before selecting a policy, retain every signed trajectory, compare against holding and the current-Jacobian teacher, and report unusual groups and refusal counts alongside averages. For the first real session, follow the owner procedures and record the evidence against each numbered criterion. [Owner steps and tested progress](IMPLEMENTATION_NOTES.md)

## November 28 software-only evidence

The research fixture asks whether a receiving arm can follow a moving donor while preserving the initial vector between their two gripperframe sites. It uses disjoint generated training and evaluation groups, model-coordinate actions and observable numerical controls. The supervised target remains a human-demonstrated grasp, handover, seating and rotation of a light replica. Owner step 1 is open. One SSD is owner-reported; archive identification, independent backup and restore evidence remain outstanding.

| Review question | Current evidence and reproduction |
| --- | --- |
| Can a reviewer identify the original training examples? | Source-qualified session and episode IDs preserve collisions and withdrawals. Train-only moments account for different episode lengths. A native optimizer journal binds original samples to actual forward and optimizer calls, including interrupted and resumed segments. [Source map](../protocols/cohort-source-map.md) · [Frame weighting](../protocols/cohort-frame-moments.md) · [Optimizer journal](../protocols/synthetic-optimizer-journal.md) · [Native recorder](../protocols/native-synthetic-update-recorder.md) |
| Can the dataset survive a format conversion? | The compact generated native edition has 124 training and 62 held-out transitions in distinct roots. Independent Arrow readback compares 6,696 binary32 values against the original episode, tick and motor. A one-ULP target edit changes the result. [Original-row audit](../protocols/synthetic-relative-readback.md) |
| Does the controller track when its own actions change later observations? | A synthetic two-coordinate study separates fresh feedback from a three-step chunk. A portable two-arm benchmark generates 6,144 train frames and 2,048 held-out frames in the full profile. It reports each trajectory mean and endpoint. A stationary receiver averages 22.47 mm but returns exactly to the desired separation at the end of the cyclic input. [Two-coordinate feedback](../protocols/synthetic-imitation-feedback.md) · [Action chunks](../protocols/synthetic-imitation-chunks.md) · [Two-arm benchmark and independent verifier](../protocols/relative-motion-benchmark.md) |
| What does the learned model add? | Under full-response kinematics, a geometry-informed affine model reached 5.26 mm trajectory error, and ACT with the same geometry reached 6.76–7.02 mm across three training seeds. On the native position-actuator model the corresponding means were 4.72 mm and 5.17–5.43 mm. The analytical teacher reached 4.35 mm on the native plant. Other donor waveforms increased error at fixed excursion. These results use known model coordinates and describe free-space tracking. [Affine comparison](../protocols/relative-motion-affine.md) · [Native ACT](../protocols/native-relative-motion-imitation.md) · [Native actuator study](../protocols/relative-motion-actuators.md) · [Motion-shape transfer](../protocols/trajectory-shape-transfer.md) |
| Can a camera supply the needed geometry? | A detector operating on mesh-rendered images recovered both markers on 8 of 16 clean static poses. The asynchronous closed-loop study uses known virtual marker correspondences and records every abstention. Decoding two causal stereo estimates on exactly the same saved paths reveals how the controller's earlier choices change subsequent observation error. [Image-only study](../protocols/synthetic-marker-rasters.md) · [Closed-loop stereo](../protocols/stereo-relative-motion-control.md) · [Matched-path decomposition](../protocols/stereo-same-path.md) |
| Does changing PARK goal timing eliminate modeled crossings? | For 54 eligible starts, the stock route crossed an S9 HOLD at 11. Four hypothetical alternatives crossed at 7–8. Both serial routes timed out on the same draw; right-first introduced one crossing that stock avoided. The physical F-04 decision stays with the owner. [Matched route comparison](../protocols/park-coordinate-comparison.md) |

The locked CPU checkpoint at `bd39300` passed 2,835 tests, with 10 skipped and 2 deselected. Ruff, format and public-text checks passed, including a zero-problem history scan. See later implementation notes for subsequent verified checkpoints. The studies establish executable provenance and scoped model results. Contact, load support, measured joint maps, calibrated camera geometry and physical Task 1 success require their own evidence.

## Findings that change the next experiment

| Question | What the software measured |
| --- | --- |
| Does tracking generalize to fresh starts? | On 256 additional generated twin groups, geometry-informed affine feedback averaged 4.90 mm at full response. Geometry-informed ACT averaged 5.90–6.05 mm across three fitted initializations. Changing the reference datum or playing all three action heads changed the outcome. Adding genuine causal history improved the later action forecasts during teacher forcing, yet worsened full-response FIFO tracking for each seed. Retain affine, current-state persistence and closed-loop trajectory error as controls. [Fresh replication](../protocols/fresh-relative-motion-replication.md) · [Datum sensitivity](../protocols/gripperframe-datum-stress.md) · [Chunk execution](../protocols/bimanual-act-chunk-playback.md) · [Causal history](../protocols/bimanual-causal-history.md) |
| Did native ACT use the intended RGB and motion? | A second reader recovered all 558 original synthetic camera frames and the 192 input tensors from 32 native updates. The 62 decisions in the held-out native dataset come from only one twin group. Persistence had lower one-step proximal-joint errors on both arms. Correcting four constant channel means lowered training loss from 8.60 to 0.50 while barely changing held-out errors. Permuting the three equal-grid camera roles kept all 620 output comparisons within the declared floating-point tolerance. Image replacement changed outputs. [Codec readback](../protocols/synthetic-video-readback.md) · [Training partition](../protocols/synthetic-train-cohort.md) · [Native inputs](../protocols/synthetic-act-forward.md) · [Held-out forecasts](../protocols/synthetic-act-heldout.md) · [Numerical diagnosis](../protocols/synthetic-constant-stats.md) · [Paired intervention](../protocols/synthetic-stats-comparison.md) · [Camera roles](../protocols/synthetic-camera-roles.md) |
| Can the fixture establish a handover or docking score? | Contact can be brief even with both sides touching. The original paired withdrawal layouts all intersected. A follow-up found disjoint fixed jaws at all three tested tip origins on 82 of 256 held-out rotations. The largest sampled minimum separation was 33.6 mm versus the shipped 40 mm inter-arm guard. A top-down camera can track a marked angle yet produce identical images for different heights or a crossing between exposures. Whole-arm reachability, continuous custody and physical seating require additional observations. [Single support](../protocols/simulated-jaw-support.md) · [Paired withdrawal](../protocols/bimanual-object-support.md) · [Orientation survey](../protocols/paired-jaw-orientation-survey.md) · [Docking angle](../protocols/docking-angle-observability.md) |

The expanded native RGB evaluation preserves the original checkpoints and scores 32 held-out starting groups. Group 96 is the original replay case. Groups 97–127 provide the new comparison. Independent source replay found first-horizon persistence errors of 0.439° for the donor and 0.645° for the receiver on those 31 groups. A receiver predictor using privileged geometry and 96 training groups reached 0.280°. Its paired mean difference from persistence was −0.365° (95% group-bootstrap interval −0.509 to −0.237°). The RGB checkpoints were fitted on two training groups. Inspect both the per-group native scores and the independent comparison before interpreting learned error. [Native scoring contract](../protocols/synthetic-expanded-heldout.md) · [Independent group comparisons](../protocols/synthetic-forecast-groups.md)

The larger native training cohort, modeled approach studies and independent synthetic retention experiments have since been completed. The opening decision table gives the current results and the evidence each still needs.

## Reading the evidence

| Decision | Evidence and limit of the claim |
| --- | --- |
| Admit a demonstration | Gate 1 reads the episode sidecar under the recorded configuration. The session ledger and its latest verdict govern admission. The data card reports cell coverage and links the source records. [Collection SOP](../protocols/collection-sop.md) · [Data card](../protocols/data-card.md) |
| Promote a checkpoint for consideration | SHADOW supplies the envelope, divergence and every-chunk turnaround. The AUTONOMOUS hold-still stub supplies loop latency. Moving learned-policy timing is reported per class with sample counts. None of these issues a session authorization. [Evaluation protocol](../protocols/evaluation.md) |
| Execute a slot | A human issues HW_SESSION for the session, task, IC and checkpoint. The adapter checks commissioning records and current guards, reserves the slot, and executes through the supervisory state machine. The separate power circuit and supervising human govern physical intervention. [Commissioning](../protocols/commissioning.md) |
| Evaluate the result | The portable bundle carries schedule, grading proof, digests of available attempt records, timing observations and provenance. Inspect attempt contents in the original session archive. A portable bundle alone cannot establish how many physical attempts occurred. The verifier can rederive the grading and timing covered by those records. Legacy bundles require source session sidecars to check timing against original acquisition bytes. The new report-only execution group can retain the attempt-bound source bytes and independently replay them when available. A digest binds file bytes. Grader independence, timing on the rig and archive custody need separate evidence. [Evaluation protocol](../protocols/evaluation.md) |

## Verified software and present readiness

Owner handoff step 1 remains open. The original plan and subsequent corrections have reached through the learner, verifier and evaluation report. There is no admitted physical dataset, identified pair of units, demonstration-trained checkpoint or Stage A outcome in this checkout. The working evidence rung is simulation. The [implementation notes](IMPLEMENTATION_NOTES.md) retain the tested changes, original review items and owner procedures in dependency order.

The C1–C3 and N7–N14 commits fixed grading and timing source custody, attempt reservations, slot order, per-cell reports, engine provenance and host-loop diagnostics. `2c69d74` is the baseline for the subsequent native learning and simulation work. The immutable checkpoint `852b541` passed **2,418 tests with 4 skipped and 2 deselected** in the locked CPU suite. Later commits cover per-cell admission, dense source validation, normal training launch, checkpoint lineage, runtime layout receipts and modeled PARK. Use `git log --oneline 2c69d74..HEAD` and the final verification journal for the exact revision under review.

### From a demonstration to a named command

1. **Save a complete original episode.** The recorder handles a fresh LeRobot writer whose saved-frame count stays zero until its first save. Gate 1 binds each keyed observation, mandatory bus polls, per-motor replies and independent saved frame count. The label audit compares original Parquet action and state columns against proposed and applied goals in their respective declared motor orders. A match to both is separately identifiable. [Episode labels](../protocols/episode-labels.md) · [Episode source identity](../protocols/gate1-source-identity.md)
2. **Admit the same rows for sampling and normalization.** LeRobot 0.6.1 applies the episode list to its sampler and initializes fresh ACT processors from root-level statistics. The training-view producer retains original numbering, binds the matching dataset and session lock, selects latest PASS episodes and computes their native aggregate. Mixed ledgers get a private dataset copy. The Stage A coverage check joins that selection to the ten declared cells, the prospective plan and the owner’s observations for each saved episode. The paired Table 4c benchmark retains its own sample minimum. [Selected training view](../protocols/selected-training-view.md) · [Stage A coverage](../protocols/stage-a-cell-coverage.md)
3. **Distinguish trained bytes from the full inference behavior.** A fresh Table 4a trainer needs the locally retained and pinned ImageNet backbone. Loading an already complete ACT checkpoint restores every saved tensor without reinitializing it from an additional weight file. The file inventory covers model, configuration, processor state and motor order. A new runtime receipt compares the first packed observation and the child’s actual output mapping with the original training metadata. The authorization still uses the weights digest. [Local training](../protocols/offline-act-training.md) · [Checkpoint artifacts](../protocols/checkpoint-artifacts.md) · [Runtime features](../protocols/runtime-feature-order.md)

A generated, three-camera CPU learning experiment exercised real LeRobot decoding and ACT optimization. Two updates on the chosen synthetic episode changed all 384 trainable action-head weights. Reloaded inference exactly reproduced all 48 output coordinates in the saved four-action chunk. A parallel experiment changed only the normalization source: all 48 fixed-probe coordinates differed, including before training. Both results concern software behavior on generated inputs. Physical skill, sample efficiency and transfer remain open.

A second CPU experiment exercised the actual LeRobot 0.6.1 trainer with the generated three-camera dataset and a local random backbone. One optimizer update produced numeric checkpoint `000001`. The fixed-step selector verified its weights and the strict loader produced 24 finite action coordinates from one retained input. The run used a small synthetic configuration. The original run did not record its shuffled sample identities. A matched instrumented update observed original global rows 7 and 17 and independently verified their four-action padding masks; the two runs produced identical weights. Physical skill and the genuine ImageNet initializer remain unverified.

For a future Stage A training run, retain the view, measured cell worksheet, prospective plan and original command before launching. A second analyst can compare those inputs and the process result with the configuration and weights at the selected checkpoint. An interruption may leave a checkpoint and an unknown process outcome. The comparison discloses missing fields and leaves batch consumption unverified. [Training attempt](../protocols/stage-a-training-attempt.md) · [Checkpoint comparison](../protocols/stage-a-checkpoint-lineage.md)

A session interruption can restart local episode numbering. The progress report keeps saved IDs and actual placements separate by session, identifies finalized sidecars that lack a ledger entry and reports zero-PASS sessions. The motion-mean replay compares selected original float32 rows with their archived statistics. An 11-frame native control showed a nominal peak difference of 2.49e-7 and exposed a planted +0.5 error in one selected coordinate. [Collection progress](../protocols/session-cell-progress.md) · [Independent motion means](../protocols/motion-mean-replay.md)

A matched native trainer experiment separated batch-order recovery from numerical replay. The uninterrupted control and the restarted run had identical first-checkpoint bytes and observed global rows 16 and 15 at update two. With dropout disabled, both produced identical model weights. With ACT's default dropout of 0.1, their losses and weight digests differed. Archiving a new attempt and its settings matters whenever a training run is restarted. A private causal control localized the difference on the synthetic CPU fixture to random-state consumption during data-iterator construction. Physical skill and MPS determinism remain open. [Native training reproducibility](../protocols/native-training-reproducibility.md)

An independent learning pilot asked whether ACT could recover a known two-coordinate action rule across disjoint generated trajectories. Mean absolute error on eight held-out trajectories was 0.730° for the arm coordinate and 0.460 percentage points for the jaw with the true labels, versus 12.957° and 5.902 points after permuting the labels across whole training trajectories. The experiment measured open-loop imitation under one synthetic rule. The physical handover remains unevaluated. [Held-out imitation study](../protocols/synthetic-imitation-study.md)

The optional D-V study now runs end to end. The owner first chooses and freezes the session split, sample minima, ten joint thresholds and their bases. An analyst verifies the per-unit maps, source archives and clock order, then replays completed goals from the first observed pose of each eligible free-space segment. A second analyst can reproduce the report from the original bytes. Synthetic tests exercised a planted joint error, refusal of insufficient evidence and an edited result. Real free-space accuracy awaits prospectively selected sessions. [Replay preregistration](../protocols/replay-residual.md) · [Score and reproduce](../protocols/replay-scorer.md)

Both shipped unit maps still carry the identity assumption. Per-unit measurements and measured limit freezes remain owner inputs. No physical success rate, admitted hardware dataset or deployment permission follows from the software checks. The hardware procedures are **ready for the owner, not executed**. [Unit mapping](../../configs/sim/joint_mapping.yaml) · [Limits](../../configs/safety/limits.yaml) · [Trust contract](../trust-boundary.md)

## What the owner must decide

| Decision and milestone | Existing behavior | Evidence and decision still needed |
| --- | --- | --- |
| F-02 · before cage use at step 25 | D-P/D-Q validate the measured gripperframe at ≥8 fit and ≥8 held-out poses per unit. Jaw-tip and camera-corner predictions are reported. All measurements can share a biased base datum. | In a seeded model study, perturbing both roll marks crossed the descriptive 15 mm reference at moving jaws in 63 of 63 accepted maps while the reported gripperframe stayed inside it. Retain independent limiting-keypoint checks or document the accepted clearance margin. [Mark sensitivity](../protocols/map-mark-sensitivity.md) Keep fresh cage-acceptance poses separate from fitting. [Commissioning](../protocols/commissioning.md) |
| F-03 · before bus-loss trials | A latched bus loss suppresses goal writes and skips PARK. Motors 3–6 can remain energized through the servo-4 supply when the 2–3 data lead opens. Outside a deliberate pause, the existing heartbeat thread stops sending after stale loop feeding. A pause keeps it alive and clean close sends HB,STOP. | Choose the intended energy response, then retain a supervised trace of data loss, heartbeat, relay/contact, power and observed settling. The host review distinguishes completed writes, straddling intervals and missing observations. Voltage and settling require separate evidence. [Row-6 host review](../protocols/row6-host-review.md) [Row-6 ADR](../decisions/ADR-0004-row6-injection.md) · [MCU link](../../src/kedalion/hardware/mcu.py) |
| F-04 · before supervised autonomy | After the 60 s HOLD bound, PARK motion bypasses cage screening. In a seeded model study, 11 of 54 eligible commands-to-rest paths crossed a modeled HOLD between two acceptable endpoints. [PARK model study](../protocols/park-path-study.md) · [Archived PARK review](../protocols/park-diagnostic.md) | Review representative handover, obstructed and bimanual PARK paths with the zone clear. Record acceptance and residual exposure or approve a revised confirmation/screening policy. [Evaluation protocol](../protocols/evaluation.md) |
| F-07 · before the first rollout slot | The thread reports a denied Mach scheduling request after the slot. Authorization is checked before connect and again after baseline wait. | Decide denial handling and the minimum remaining session lifetime or mid-slot expiry behavior. The optional clock receipt records grant, slot and authorization observations for this review. [Slot clocks](../protocols/slot-clock.md) [Rollout driver](../../src/kedalion/lerobot_adapters/rollout_driver.py) |
| D-G · after the kept pilot, before the 100 episodes | Freeze caps and report the dry-run clamp result. The TELEOP pilot and AUTONOMOUS register profiles can have different tracking lag. | If capped, choose demonstrations inside the autonomous envelope or approve a change to autonomous caps/registers. Resolve Goal_Velocity or PARK-time refusals and the sampling of AUTONOMOUS-profile tracking error. Retain pilot read-backs and the dry run. [Handoff](IMPLEMENTATION_NOTES.md) |
| D-15 · before the spec freeze | The software records individual seals before unblinding, checks slot coverage and binds reconciled outcomes. Unsealed historical records have a distinct reporting path. | Freeze grader staffing, blind procedure, A/A extent and fallback disclosure. Decide adjudication, historical-evidence acceptance and disposition of an interrupted slot. Preserve the original attempt reservation. [Evaluation protocol](../protocols/evaluation.md) |

The owner also retains EEM sign-off, the four Table 2 settings (Protection_Current, Protective_Torque, Overload_Torque and gripper Protection_Time), the FMEA convention (D-17), and the response to the cage timing tail (D-T) and physical 1 Hz poll cost (D-U). Watch the real timing distribution and the scope of its source before changing schedules or policy.

## Next evidence milestones

1. Start at owner handoff step 1. Week-0 receipts, wiring and exclusion-zone observations precede unit mapping, EEM acceptance and the commissioned register records. The software records internal consistency. A supervising human observes the bench.
2. After per-unit acceptance, complete the pilot, register read-backs, measured freezes, D-G dry run and 100-episode admission. Retain episode sidecars, latest ledger verdicts and the reviewer selection.
3. Train the chosen checkpoint, collect final SHADOW and separate AUTONOMOUS stub timing, and evaluate promotion. Freeze plans, seeds, IC schedules and rubric before A/A. Seal grader rows before unblinding. Run Stage A under current session authority and retain the portable result and data cards. [Owner procedures 1–44](IMPLEMENTATION_NOTES.md)

## What a second analyst can report

| Question | Implemented source and limit |
| --- | --- |
| Where did the policy get in Task 1, and how consistently did people score it? | Four cumulative stages, reconciled against the frozen rubric and complete individual votes. Percent agreement and Cohen’s kappa retain their denominators. Solo and incomplete grading limit the claim. [Task 1 milestones](../protocols/task1-milestones.md) · [Grader agreement](../protocols/grader-agreement.md) |
| How did motion and operator interventions differ? | Measured body-joint speed supports per-bout SPARC and velocity-peak counts against a declared teleoperation comparison. Command derivatives at selected policy-chunk boundaries use a separate within-chunk baseline. The intervention report shows graded hard events and available soft events per 1,000 ticks by cause. [Trajectory smoothness](../protocols/trajectory-smoothness.md) · [Chunk seams](../protocols/chunk-seams.md) · [Interventions](../protocols/intervention-report.md) |
| Was the pilot complete before evaluation, and which timing did the archive measure? | Block ordering uses recorded launch intervals with explicit missing ends or ties. Latency reports distinguish host observation-return age when the identical camera array is still available, later snapshot age, loop completion, separate policy forwards and separate QR observations. Time at policy consumption and servo response still require new observations. [Block chronology](../protocols/block-chronology.md) · [Latency components](../protocols/latency-components.md) |
| Could a common base-datum error hide at step 25? | Fresh named observations can be compared with predictions at the gripperframe, jaw sphere centers and camera-box corners. A planted common displacement was visible through an independent reference. A real witness requires a documented correspondence and independent registration. The owner retains the clearance decision. [Landmark witness](../protocols/cage-witness.md) |

To reconstruct training selection, compare the retained per-cell attempts and reviewer labels, then check the numeric step and selected weights under an independently pinned fixed-step rule. Introductory experiment specs that carried only prose cannot establish that link. [Collection selection](../protocols/collection-selection.md) · [Checkpoint selection](../protocols/checkpoint-selection.md)

The secondary LDLJ expression in appendix Table 7d has units of time squared with the printed peak-speed normalization. The owner must settle the normalization and prospective filter cutoff before interpreting a secondary dimensionless result. Later learning methods, the optional twin under D-S and Phase-2 imaging remain separate milestones. [Design §3.7](2026-11-03-manipulation-lab-design.md)
