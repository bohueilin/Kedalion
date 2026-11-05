# Bimanual manipulation learning lab — design proposal v0.2

> Public copy of design proposal v0.2, redacted under the rules of its section 7 before its first commit: repository-relative names replace local paths and the umbrella folder name, and measured workstation state, agent and session references and details of private repositories, folders and documents are removed. The owner approved this proposal with all recommended defaults on 2026-11-04. The companion technical appendix, the Master PRD prompt and the `evaluation/` folder are not published in this repository; citations such as "Table 6", "1.26", "S11" or "F27" refer to them.

Date: 2026-11-03 · Version: v0.2 (revised after an adversarial review: three critics; 40 serious issues confirmed and 0 refuted by paired skeptics; 16 further serious issues and 47 of 48 minor issues applied after checking each against the sources (the 48th assumed the superseded D-09 default and was not applied)) · Status: **proposal awaiting owner approval** · Scope: evaluation of the Master PRD prompt v1.0, the enhanced design, and the repository placement decision.

Nothing has been scaffolded, created on GitHub, ordered, or powered. This document and its companions are the only outputs. Every factual number carries a label from the closed set `doc-stated` (source named), `computed` (arithmetic shown in the appendix), `experience` (practice, no document), `unverified` (with the check that would settle it). The label is given inline, by a section-level statement (as in 4.2 and 4.5), or by the appendix table cited beside the number. Design thresholds, targets and task parameters (the D-05, D-06 and D-13 acceptance values, the 58 mm replica form, the ±15° mark) are proposals, not measurements. Rates are written k/n. Simulation results are labeled sim-only. Nothing here is a hardware-trial authorization and nothing is a safety claim.

Portfolio invariant that the lab inherits: **Model proposes. Environment verifies. Gate decides. Trace proves. Capability is not permission.**

---

## 0. How to read this document

| Word | Meaning here |
|---|---|
| MUST / MUST NOT | binding on the design; a PRD or implementation that violates it is wrong |
| SHOULD | the default; deviation needs a written reason |
| MAY | optional |
| never / only (inside a requirement) | same force as MUST NOT / MUST |
| D-nn | an owner decision; the recommended default is stated, the owner may override (section 5) |
| H-n | an honesty boundary: something this proposal does not claim (section 6) |
| Table n, n.m, na | a table, a numbered row (1.26) or a lettered sub-table (8f) of the companion technical appendix; rows of Table 8a are cited by safeguard id (S1–S14) |

Companion files in the unpublished proposal folder (not in this repository):

| File | What it is |
|---|---|
| `2026-11-03-manipulation-lab-technical-appendix.md` | Tables 1–11: corrected hardware facts, servo register plan, stack pins, policy defaults and training wall-clock, 30 Hz latency budget, episode QA gate, evaluation protocol and statistics, safeguards and state machine, trust-state table, simulation plan, Phase-2 parity and retargeting, source list (web sources fetched 2026-11-03 unless a dossier states otherwise) |
| `2026-11-03-manipulation-lab-master-prompt-v1.1.md` | the revised Master PRD prompt: the v1.0 skeleton and voice, every verified fix, the D-01..D-19 defaults, a wording-and-claims policy and an output contract that forces "numbers I could not source" instead of estimates (status in section 7) |
| `evaluation/findings-corrected-fixes.md` | the 36 verified findings F01–F36 with the exact corrected fix for each |
| `evaluation/findings-verified-full.md` | the same, with the adversarial verification reasoning |
| `evaluation/gaps-and-strengths.json` | the 12 completeness gaps, the 4 carried-unverified findings F37–F40, and what each critique lens found right |
| `evaluation/placement-panel.json` | three independent placement judgments and the adversarial refutation |
| `evaluation/dossiers/` | research dossiers R1–R7 and gap-1..4 (primary sources, with read-only measurements on the lab's Mac mini) |
| `evaluation/calc/` | the scripts behind every `computed` label (`python3 -I`, run on the lab's Mac mini) |

How the evaluation was produced (so its weight can be judged): seven research dossiers from primary sources plus read-only measurements on the owner's Mac mini; five independent critique lenses (systems and real-time, imitation learning, functional safety, product and portfolio, evidence and statistics) producing 75 raw findings, merged to 40; 36 of them adversarially verified by paired skeptics, all 36 CONFIRMED, two downgraded from P0 to P1 (F02, F06) and one from P1 to P2 (F32); 4 low-severity findings carried without verification; placement judged by three independent judges and then attacked by a refuter; a completeness critic found 12 gaps, four of which were researched. claims the panel could not source are listed under `unsourced_claims` in `evaluation/gaps-and-strengths.json`. Proposal v0.1 was then reviewed by three further critics (technical fidelity, honesty rails and writing, decision quality), whose serious issues were each checked by a skeptic against the same sources; this v0.2 applies them. The pre-panel drafts are kept in the unpublished `evaluation/` folder for comparison; where the panel's sourced work contradicted them (the name, on the refuter's collision research), the panel's work wins.

---

## 1. Verdict in one page

**The v1.0 prompt has the right skeleton and must not be run as written.** Its structure (two gates, EEPROM plus software guardrails, state machine, in-distribution / out-of-distribution (ID/OOD) evaluation, failure mode and effects analysis (FMEA), sign-off questions, non-goals) is the portfolio discipline and survives. Four defects are P0 because the PRD it would generate would be false on its first page (F01), hazardous (F04) or impossible to execute (F03, F05), and twenty-eight are P1, most because the generated PRD would contain fabricated, stale or unverifiable content:

| P0 | Defect | Consequence if run as written |
|---|---|---|
| F01 | Sunday Robotics is mischaracterized (glove-based, embodiment-matched; no public task set; "replicates the core moat" overclaims) | the executive thesis and Task 2 framing are false on day one |
| F03 | the Phase-1 follower wrist and the Phase-2 handheld capture device do not share camera, lens, pose, fingers, mirrors or mass | UMI-style transfer fails by construction; Phase 2 is dead before its first episode |
| F04 | no hardware e-stop exists; STS3215 servos hold torque when the host dies; the prompt's `FAULT_LIMP_MODE` and `E_STOP_CUTOFF` drop the arm under gravity | the "safety" reactions are themselves the hazard |
| F05 | the espresso tamp needs 49–133 N, 1.3–13.6× what the 2.94 N·m stall can press at the tool (Table 8a S5); three behaviours bundled; tamp quality unobservable | Task 1 cannot be learned or graded on this arm |

The P1 defects cluster into eight themes, each resolved in section 3: the arm is 5-DoF plus jaw, not 6-DoF; 50 Hz with per-tick inference is infeasible on macOS, 30 Hz chunked execution is the design; n = 10 rollouts per condition supports no claim, n ≥ 30 with an A/A floor does; the stack is stale (Python 3.11+, `opencv-python` and LeRobotDataset v2 are wrong today, and `feetech-servo-sdk` survives only as the backend inside the `lerobot==0.6.1` pin, never as a listed component); there is no power, thermal, e-stop or liveness design; there is no evidence-bundle contract, so "Trace proves" has nothing to prove with; the wording violates the portfolio's honesty rails; and the six-week plan is not credible for one builder starting from procurement.

**Placement: a new, independent repository under the umbrella folder (option A), unanimous across three judges, not refuted.** Hermes cannot host it: its public identity is one falsifiable sentence, "simulation-only" (GitHub description, README line 4), which the first servo write would make false, and that, not the interpreter pin, is the decisive blocker. Its own interpreter range `>=3.11,<3.12` cannot install LeRobot `>=3.12`, and `src/hermes`, `pyproject.toml` and `.github` are test-protected; a separate pyproject and CI job under `Hermes/labs/` (C-prime, 4.3) would get around the pin and the protected package paths, which is why the identity sentence decides. Hephaestus cannot host it (`>=3.14,<3.15` and `torch==2.13.0` pins, no LICENSE file, a frozen torch.compile lab whose codename is already shared with a private repository). the owner's private repositories have a no-crossing rule; Origin is the website monorepo; a monorepo of the umbrella folder would fuse public, private and non-redistributable material. Recommended identity (the refuter's name, not a judge majority: the judges' first choices were Chiron twice and Daedalus once, and Kedalion was the third-listed candidate of two judges; 4.5): repository **Kedalion** (`bohueilin/Kedalion`, distribution `kedalion-lab`, package and CLI `kedalion`), Python `>=3.12,<3.13`, Apache-2.0, created private and flipped public at the first commit that carries the honest README line, the LICENSE and green CI. Runner-up name: Daedalus. Chiron is rejected for this lab specifically (three namesakes inside dexterous manipulation).

**What changes most relative to the prompt:**

1. The lab studies two things at hobby scale and says so: leader-follower teleoperation with action chunking (ALOHA/ACT lineage) and UMI-style handheld capture with relative-SE(3) diffusion policies (Chi et al.). Reproducing Sunday's glove pipeline, hand, data scale or policy class is a stated non-goal.
2. One Shared End-Effector Module (EEM) bought three times (two wrists, one handheld) is the first architectural decision; no Phase-2 purchase before it is signed off.
3. Two processes: a supervisor that owns both follower serial ports and the goal-write path at a 30 Hz actuation clock, and a policy process that delivers action chunks off the clock. A watchdog may only demote state. The policy owns no transition.
4. Gate 1 (episode admission) and Gate 2 (preregistered rollout evaluation with a measured A/A noise floor) are pure functions of stored bytes, with planted-defect fixtures that MUST fail.
5. A trust-state table on every bundle: gate verdict, evidence integrity, authenticity `NOT_AUTHENTICATED`, authorization, deployment permission `NONE` (constant), scope `SIMULATION_ONLY` or `HW_LAB_SUPERVISED`, authoritative status `NOT_DEFINED`.
6. Safeguards sized to hazard magnitudes `computed` on doc-stated inputs (0.64 kg is the URDF model arm mass, unmeasured until the built arm is weighed; 2.94 N·m datasheet stall; tip ≈ 1.4 m/s from no-load speed at 0.3 m; 18–57 N pinch at LeRobot's 50 % gripper cap, approximate until measured on a scale; Table 1.5, 1.16, 1.20, 1.21): hardware e-stop by de-energize-to-stop relay, HOLD / PARK_THEN_RELEASE / CUT stop actions, a 13-state supervisor machine with latching and recovery, eight arming guards, and a verification table with fault injections.
7. The plan becomes gated blocks with a Week-0 procurement-and-bring-up gate; "six weeks" is replaced by exit criteria that are named evidence files with digests, and it waits on two owner inputs (hours per week; who the supervising human and second grader are).

**Week-0 storage and backup requirements, independent of any design choice:** the lab workstation needs free space and a backup destination before any data is recorded. A Python 3.12 environment with torch is several GB (`experience`; measure after `uv sync`). One ACT checkpoint is ≈207 MB of weights and ≈3× that with optimizer state, so a 20k–50k-step run saved every 5,000 steps writes ≈2.5–6.2 GB (`computed`: 0.62 GB × 4–10); a Diffusion checkpoint is ≈1.05 GB of weights. The 300-episode data ladder is ≈622 GB uncompressed at 25 s per episode, or ≈836 GB at Table 7e's 33.6 s mean towel episode (3 cameras × 30 fps × 921,600 B per 640×480 frame, `computed`; compressed size unmeasured). Owner decision D-18: free ≥ ~100 GB or add an external SSD on the second front port's SuperSpeed link, choose a backup target, fix the video codec before episode one (LeRobot persists the first episode's encoder settings), and snapshot each data-ladder rung as an immutable copy before the next rung is appended.

**Top-3 questions requiring sign-off** (section 7 restates them): the EEM camera and finger decision (D-05 and D-16, with D-06); the control architecture and LeRobot pin (30 Hz chunked, two processes, D-02); the repository identity (D-01 name, D-03 visibility, D-11 interpreter). Also required before the Week-0 gate, though not architectural: D-18 storage and backup, D-08 host-dead behaviour (it fixes the e-stop and heartbeat wiring), and the owner's hours per week and second person.

---

## 2. Evaluation of the v1.0 prompt

### 2.1 What the prompt gets right (keep verbatim in spirit)

- Servo and bus facts are correct where specific: STS3215 1:345, 12-bit magnetic encoders (4096 steps), 1 Mbps bus, 12 V followers and 7.4 V leaders (Table 1.5, 1.11, 1.12). The prompt's "lighter-geared" leaders hold for five of six joints only: leader gearing is mixed per joint (1/191 on shoulder_pan and elbow_flex, 1/147 on wrist_flex, wrist_roll and gripper, and 1/345 on shoulder_lift, the same ratio as the followers; Table 1.8).
- Capturing at 60 fps for a 30 Hz loop is a defensible latency aid (frame age 8.3 ms vs 16.7 ms mean, `computed`), though not at 720p and not without Motion-JPEG (MJPEG) compression (F21).
- USB root-hub isolation is a real macOS concern and the lab's Mac mini has four independent xHCI controllers to exploit (Table 1.26, measured with `ioreg`).
- Exposure/white-balance lock, persistent device binding, an episode hygiene gate before commit, layered guardrails (EEPROM + limiter + cage + watchdog), a safety state machine, ID/OOD evaluation with sub-goal progress, p50/p99 latency and an intervention rate, an FMEA, week-by-week exit criteria and a sign-off list are all the right instruments. Only their mechanisms, numbers and statistics were missing or wrong.
- Routing Diffusion and vision-language-action (VLA) model fine-tunes to cloud GPUs while keeping ACT on MPS matches LeRobot's own hardware guide.
- Explicit v1.0 non-goals (tabletop before any mobile base) and a human sign-off gate before code generation are consistent with "capability is not permission".

### 2.2 Verified findings

All 36 were CONFIRMED by paired adversarial verifiers on 2026-11-03. Severity is the post-verification severity. The appendix column names where the corrected design lives; the full corrected fix text is in `evaluation/findings-corrected-fixes.md`.

| Id | Sev | Area | Defect in the v1.0 prompt | Correction adopted | Appendix |
|---|---|---|---|---|---|
| F01 | P0 | Thesis, Phase 2, Task 2 | Sunday captures with a worn glove that is "a one-to-one representation of Memo's hand"; its framing is embodiment-matched, not agnostic; no public Sunday/Memo task set, dataset or code exists; "ACT-1/ACT-2" are product names, not a disclosed policy class | Rewrite the thesis around ALOHA/ACT and UMI; Task 2 becomes an owner-defined, preregistered spec; a labeled "Sunday per public sources" subsection; Sunday's 778/785 (99.1 %, first-party, unaudited, towels outside declared scope) quoted only with those labels | 10a |
| F02 | P1 | Kinematics | SO-101 is a 5-DoF arm plus a pivoting jaw; the 6×5 Jacobian has rank 5 everywhere sampled; plain damped-least-squares IK on a 6-D target moves the tool 88 mm to chase an infeasible yaw or silently leaves 15° of orientation error | "5-DoF + jaw" wording everywhere; reduced, exactly determined IK (position + approach elevation on q1–q4, roll on wrist_roll, azimuth dropped and logged as eps_az); a preregistered sim-only feasibility gate before any Phase-2 policy work | 1.1–1.2, 10c |
| F03 | P0 | Phase 1 ↔ Phase 2 | UMI's transfer evidence (UR5 20/20 → Franka 18/20) depends on identical fingers and camera placement; the PRD's wrist USB Video Class (UVC) module and GoPro-plus-mirrors handheld share nothing | Shared End-Effector Module: one camera SKU/lens/firmware/pose, same fingers and width signal, mirrors on both or neither, bought ×3; pose contract ±2 mm/±2°; pixel-overlay acceptance ≤ 5 px; no Phase-2 purchase before sign-off | 10b |
| F04 | P0 | Stop semantics | The kit ships no e-stop; the servo has no host-watchdog register; a hung host leaves torque on; a 12 V cut or `Torque_Enable=0` drops the arm (1.4–2.4 J fall energy); the serial chip stays powered after a 12 V cut | Three stop actions HOLD / PARK_THEN_RELEASE / CUT; a latching mushroom e-stop breaking a de-energize-to-stop relay in every follower supply, with a monitoring contact; per-session e-stop test; commissioning drop test; any heartbeat relay timeout ≥ the PARK budget | 8a S1–S3, 8b |
| F05 | P0 | Task 1 | Tamping force 49–133 N is 1.3–13.6× beyond stall, stall is not holdable (overload trips to 20 %), three behaviours are bundled and tamp quality is unobservable | Task 1 = portafilter-replica handover and docking, hollow replica ≤ 120–150 g, arm-to-arm, four cumulative milestones; tamping and real portafilters are v1.0 non-goals | 1.17–1.18, 8a S5 |
| F06 | P1 | Evaluation | n = 10 per condition: 9/10 is compatible with a true rate anywhere in [60 %, 98 %]; two policies at 70 % vs 90 % are separated with power 0.057 | n ≥ 30 per condition per task per checkpoint for any claim; the 20-rollout design survives only as a pilot for harness bring-up and the A/A floor; every rate k/n with a Wilson 95 % CI; preregistered lower-confidence-bound rules | 7a–7b |
| F07 | P1 | Episode QA gate | LeRobot stores `timestamp = frame_index / fps` and records neither camera capture time nor bus-read time; the prompt's skew and dropped-frame thresholds cannot be computed from a stock dataset | A per-tick sidecar is a precondition for recording; thresholds per Table 6; one-time synchronization commissioning (rolling-QR or host-clock LED) | 6 |
| F08 | P1 | Control loop | 50 Hz with per-step MPS inference and four serial buses is infeasible; temporal ensembling forces inference every tick; the prompt's "15–27 ms bus" premise is wrong (wire time 0.62 ms `computed`; a community bench reports 1.00 ms mean per 6-servo read, OS unstated; the macOS/CH343 round-trip is unmeasured) | fps = 30 end to end; chunked execution with the policy forward off the loop; per-tick ACT branch admissible only at measured p99 ≤ 20 ms; 50 Hz as a stretch goal gated on a 10-minute soak | 5 |
| F09 | P1 | State machine | One-way escalation chain; no recovery, latching, event ownership, HOLD, PARK or manual states | Thirteen-state supervisor machine with owners per transition, latching faults, recovery jog, hardware-only e-stop state, JSONL events hashed into the bundle | 8c |
| F10 | P1 | Trust separation | TELEOP_RECORD flows into AUTONOMOUS_ACTIVE with no offline promotion gate; verdict, authorization and deployment permission are conflated | SHADOW and ARMED states; eight arming guards including an offline promotion gate verdict and an `HW_SESSION` authorization; deployment permission stays NONE | 8d, 8f |
| F11 | P1 | Evaluation | No preregistration, A/A floor, paired initial conditions, blinding definition or operational OOD definitions | ExperimentSpec frozen before any rollout (canonical JSON, digest in the bundle); A/A floor measured first; paired initial conditions (ICs) with exact McNemar; alias-blinded video grading by two graders; OOD-L/OOD-P/OOD-D defined in measurable units; a data card per dataset | 7c |
| F12 | P1 | Data scale | The PRD has no per-task data budget; its only number (50 episodes) is bound to the local ACT path; on the same embodiment and task (ArmnetBench, bimanual SO-101 towel, 50 demos, ~30 rollouts per policy) ACT scored ≈3/30, SmolVLA ≈5/30, Diffusion ≈15/30 and pi0.5 ≈21/30 | Task 2 v1.0 = single half-fold of a pre-flattened towel (D-14) on a data ladder 50 → 150 → 300 with CONTINUE (k ≥ 9/30) and STOP (k ≤ 3/30) rules; rungs 1–2 are cloud training jobs | 7e |
| F13 | P1 | Power | A 12 V 5 A brick cannot cover 6 × 0.9 A rated (5.4 A), let alone 9.0 A with two stalled joints; daisy-chain pins carry the whole chain; 12 V on a 7.4 V leader is a mis-plug away | One 12 V ≥ 10 A supply per follower injected at servo 1 and servo 4, 18 AWG, 5 A slow-blow per branch; leaders on 5 V 4 A; 12 V only on screw-terminal harnesses; voltage registers and supervisor bands | 1.15, 8a S14 |
| F14 | P1 | Thermal | The loop never reads temperature; the 70 °C unload is unverified (a bench reached 71 °C with no cutoff); its reaction is a torque drop mid-episode | 1 Hz telemetry on all follower servos; 50 warn / 55 no new episode / 60 PARK / 65 FAULT; episode start requires ≤ 55 °C and falling; commissioning test of the firmware unload | 1.22, 2 (addr 13), 8a S8 |
| F15 | P1 | EEPROM | `Protection_Current` default (≈3.3 A) is above the 2.7 A stall and never trips; overload reduces torque to 20 % rather than stopping; several registers misunderstood | A per-servo guardrail manifest for all 24 servos, written once with torque off, read back after a power cycle, hashed into every bundle, verified at every READY entry | 2 |
| F16 | P1 | Watchdog and liveness | The servo has no bus timeout; LeRobot accepts 500 ms stale frames and its exception path ends in torque-off | Liveness rules (absent motor 2 ticks → HOLD, 5 → FAULT; frame age > 150 ms → HOLD); the two-process architecture; HOLD is never torque-off | 5 (liveness), 8b |
| F17 | P1 | Cage | An end-effector bounding box ignores elbow and forearm vs table, arm-to-arm distance, gripper footprint and whole-chunk screening | Keypoint and geom cage on the pinned MJCF with `mj_geomDistance`, chunk screening before execution, graded response; precondition is a per-unit joint mapping with forward kinematics (FK) vs measured ≤ 15 mm | 8a S9, 9 |
| F18 | P1 | Limiter | Formula without values or units; LeRobot ships `max_relative_target` disabled and writes `Acceleration = 254` at every connect | Per-mode caps in LeRobot units (TELEOP 5°/tick, AUTONOMOUS 3°/tick, PARK/RECOVERY 1°/tick), servo-side `Goal_Velocity` and `Acceleration` per mode, calibrated from unclamped pilot episodes; a tracking-error bound as a fault detector, not a clamp | 2 (addr 41, 46, 48), 8a S6 |
| F19 | P2 | Pinch | No force sensing; the servo's own overload keeps squeezing at 20 %; "handover" could mean human-to-robot | Gripper force ceiling ≤ 20 N at the tip until pads are fitted, stall latch, "release gripper" key; handover is arm-to-arm only | 1.20, 8a S10 |
| F20 | P1 | Cameras | `cv2.VideoCapture` on macOS (AVFoundation) sets only width, height and fps; the prompt's exposure/WB lock is a no-op and every lighting result would be confounded | Out-of-band UVC writes (`macuvc`/`uvc-util`) after every connect with read-back; a grey-card step test proves the lock; a `photometric_lock.json` in every dataset | 3, 6 |
| F21 | P1 | Cameras | 720p buys nothing at a 30 Hz loop and 60 fps buys only a lower frame age (8.3 vs 16.7 ms mean); both exceed USB 2.0 without MJPEG, which OpenCV cannot force on macOS | 640×480 MJPEG at 30 fps on every camera, one SKU bought three times, a measured port map | 1.26, 10b |
| F22 | P1 | Stack | LeRobot requires Python ≥ 3.12 (classifiers 3.12/3.13 only); Feetech is driven via `rustypot` on `main`; `opencv-python-headless` is pinned; `feetech-servo-sdk` is gone on `main` and remains only as the 0.6.1 pin's backend | Two admissible pin sets, never mixed (D-02); Python `>=3.12,<3.13`; macOS prerequisites checklist (camera TCC permission, Accessibility for keyboard, ffmpeg, matched torch/torchcodec) | 3 |
| F23 | P1 | Dataset | "LeRobotDataset v2" is refused by current LeRobot (`CODEBASE_VERSION = "v3.0"`); VLAs need quantile and relative-action stats; the bimanual robot type exists | v3.0 everywhere; `bi_so_follower`; per-policy normalization stated | 3 |
| F24 | P1 | Diffusion Policy | LeRobot defaults differ from the paper (horizon 64, DDPM-100 at inference); measured 3.45 s per inference on M1 MPS | DDIM 10 (16 quality variant), horizon 48 / 24 action steps, 432×576 random crop; training in the cloud; execution off the loop; remote-serving support differs by pin | 4a, 5 |
| F25 | P2 | Model selection | "Pi-Zero" is superseded by pi0.5; no decision rule; the prompt names AMD MI300X without evidence (the finding's "no cited stack supports it" clause was dropped in verification: LeRobot docs state AMD GPUs work through ROCm) | Stage A (ACT local) → B (SmolVLA on an A100) → C (one large model by written rule after ≥ 21/30 on the primary task); MI300X kept only as a documented-but-unmeasured option behind a 100-step smoke run at the pin | 4a, 7e |
| F26 | P1 | Compute | "Expected training wall-clock on M4 Pro" has no source and would be fabricated | A measurement protocol replaces the number; until then the only admissible figure is the computed lower bound (4.2–12.7 h for 5–10 epochs of 50 episodes, 30k–45k frames, at 3×480p, batch 8) | 4b–4c |
| F27 | P1 | Wording | "production-grade", "real-time", "Physical AI" self-description, and a "Concrete Numbers Only" rule that forces invention | A wording-and-claims policy with the four labels, the forbidden-claim list and "concrete numbers with provenance" | H-10 (section 6) | <!-- claims-policy:allow -->
| F28 | P1 | Evidence | No bundle contract or reproducibility manifest | Bundle layout, manifest fields, canonical JSON, GNU `SHA256SUMS`, hash-chained `steps.jsonl`, an offline verifier that recomputes k/n, CIs and percentiles | 8f |
| F29 | P1 | Governance | `lerobot-record` pushes to the Hugging Face Hub by default; recorded home video | Lab wrappers with `HF_HUB_OFFLINE=1`, private-by-default datasets, consent register, retention and publication gate | corrected fix F29 |
| F30 | P1 | Metrics | Sub-goal score, dimensionless jerk, latency endpoints and intervention rate undefined | Milestone rubrics frozen by hash; SPARC primary, LDLJ secondary on measured joint speed; four latency line items; intervention taxonomy with denominators | 7d |
| F31 | P1 | USB | No concrete port map; serial binding by `/dev/cu.*` name is unstable | Measured topology (three rear Thunderbolt receptacles each on its own controller; two front ports share one); CH343 adapters bound by USB serial; CP2102 and CH340 excluded | 1.26–1.27 |
| F32 | P2 | BOM and bench | No bill of materials, cost, bench layout or procurement plan | BOM with dated prices and lead times (F32 seed total: Phase 1 ≈ $1,091 base / $1,309 with 20 % contingency, `computed` from prices fetched 2026-11-03 for kit arms, three global-shutter cameras, 12 V 5 A follower supplies and a ≈ $15 `experience` placeholder for the e-stop relay; it predates this design's D-05 camera default, the S14 ≥ 10 A supplies, the S1 e-stop circuit and the assembled-arm preference, and excludes Phase 2; re-total and re-quote before ordering); bench layout from measured reach; Week-0 gate | corrected fix F32, gaps 5 and 10 |
| F33 | P1 | Plan | Six weeks covering procurement, four printed arms, bimanual ACT and a UMI Phase 2 is not credible for one builder | Gated two-block plan with a Week-0 procurement-and-bring-up gate; prefer assembled arms; Phase 2 as its own gated block | section 3.15 |
| F34 | P1 | Placement | The prompt never asks where the project lives | Section 0 of the PRD: repository, name, license, interpreter, portfolio relation | section 4 |
| F35 | P1 | Simulation | MuJoCo listed without a question; no SO-101 environment ships in LeRobot; timestep does not divide the control period | One preregistered sim-only question (envelope and plumbing); model of record pinned by commit and SHA-256; replay gate and loop bench; everything else rejected scope | 9 |
| F36 | P2 | Hyperparameters | "Defaults" need version-pinned provenance; chunk horizon must be stated in seconds at the lab's rate | Provenance rule per row (value, unit, source at a pinned tag or commit, status copied/ablated/unverified) and a pre-filled table | 4a |

Carried without adversarial verification (all P2; treat as requirements the PRD generator must verify):

| Id | Finding | Direction |
|---|---|---|
| F37 | Phase-2 toolchain conflicts: ORB-SLAM3 is GPLv3 in an amd64-only container; the UMI pipeline is Ubuntu-only with a 24 GB NVIDIA GPU; the GoPro lens is discontinued; UMI uses ArUco, not AprilTag | Phase 2 uses the EEM plus a tracking source chosen by bench test (D-06); any SLAM runs as a separate process boundary on the cloud Linux box, never linked into the lab package |
| F38 | Action representation and normalization are unspecified per policy and the policies disagree | v1.0 action = absolute follower joint targets in calibrated degrees, 12-D, gripper 0–100; MEAN_STD for ACT and SmolVLA, MIN_MAX for Diffusion, quantiles for pi0.5; Phase 2 relative SE(3) + rotation_6d + width |
| F39 | No data-collection standard operating procedure (SOP) | Variation grid, one operator per task, start-on-trigger, trim only leading idle, duration band, per-episode metadata, held-out sessions, augmentation ranges, a DAgger correction round |
| F40 | Calibration protocol misdescribes LeRobot's mechanism | Offsets and limits live in servo EEPROM plus a JSON mirror whose SHA-256 is in every bundle; no drive-mode inversion on SO-101; explicit wrist_roll zero alignment; per-arm gripper range normalization; recalibration opens a new dataset epoch |

### 2.3 Completeness gaps

Found by a critic asked "what is missing"; four were researched (marked R), the rest need owner input or bench measurement.

| # | Gap | Owner input or action |
|---|---|---|
| 1 | Workstation storage and backup: free space and a backup destination are required before recording; `--resume` mutates the shards earlier checkpoints were trained on | D-18: free ≥ 100 GB or external SSD; backup target; immutable snapshot per data-ladder rung; codec frozen before episode one; measure bytes per episode at the chosen codec in Week 0 |
| 2 | Owner capacity: hours per week, calendar vs effort weeks, who the supervising human and second grader are | state them; the plan cannot be dated without them |
| 3 R | LeRobot pin: no release after v0.6.1 (2026-08-03) as of 2026-11-03; `main` carries 0.6.2-dev | D-02; kickoff re-check |
| 4 R | Camera calibration protocol and lab frame: LeRobot ships no camera calibration | ChArUco via `CharucoDetector` + `calibrateCameraExtended`, ≥ 20 views, RMS ≤ 0.5 px, per-view ≤ 1.0 px, hold-out ≤ 0.6 px; lab frame = left follower base with a printed table board as the measured anchor; per-session board re-detection gate |
| 5 | Task and cell geometry: towel size, replica dimensions, base spacing (shared workspace ≤ 2R − d = 376 mm at 450 mm spacing, `computed`), mount, lighting fixtures | measure reach on the built arm, then choose towel SKU, spacing (ArmnetBench-style shared mount), fixtures |
| 6 | Demonstration-collection SOP | required PRD section (F39) |
| 7 | Kinematic calibration SOP | required PRD section (F40) |
| 8 R | Wrist-camera SKU verification | candidate facts in Table 10b; one-unit acceptance test before buying three |
| 9 | Name, visibility sequencing, self-description | D-01, D-03 |
| 10 | Program budget, cloud account, procurement acceptance (homogeneous firmware across 24 servos because LeRobot refuses mixed firmware and Feetech's updater is Windows-only; C018 vs C047 unexplained by any vendor document) | owner decisions plus one vendor query |
| 11 | FMEA scoring convention (plus the mechanical and covariate-shift rows the prompt names), the three sign-off questions, exit criteria as evidence files | sign-off questions: section 7; exit criteria: the rule (named evidence file, measured value, digest) is in 3.15, and the files and values are drafted with the PRD; FMEA scoring convention: owner decision D-17, no default proposed |
| 12 R | Phase-2 pose-source accuracy | bench test spec in Table 10b; no handheld-ARKit accuracy figure was found in any source reached on 2026-11-03, so the test is mandatory |

---

## 3. Enhanced design

### 3.1 Position in the portfolio

| Pillar | Repo | Domain | What it emits |
|---|---|---|---|
| Trust layer | Origin | receipts, attestations, verifier surface | evidence formats, never robot code |
| Simulation evidence | Hermes (FleetLab, ADAS) | autonomy scenarios, simulation only | preregistered experiments, hash-chained bundles, trust records with `scope=SIMULATION_ONLY` |
| Compiler evidence | Hephaestus | torch.compile optimization on CPU | offline gate verdicts with a measured A/A noise floor |
| **Manipulation evidence (new)** | **Kedalion** (D-01) | bimanual SO-ARM101 imitation learning, supervised bench | episode admission verdicts, preregistered rollout evaluations, bundles with `scope ∈ {SIMULATION_ONLY, HW_LAB_SUPERVISED}` |

What is shared is the discipline, by specification and golden vectors, never by import (section 4.8). What is new is the hardware rung of the evidence ladder: sim-only → sim + domain randomization → sim validated against real data → hardware-validated (lab, supervised). The lab MUST label every result with its rung.

### 3.2 Honest framing

The lab resembles Sunday Robotics (the prompt's "Sunday-Style" framing) in exactly one sense: robot-free data capture feeding an end-to-end visuomotor policy, evaluated with a home-scale rubric. It differs in every mechanism, and the PRD MUST say so (Table 10a):

- Sunday captures with a human-worn Skill Capture Glove described by Sunday as "a one-to-one representation of Memo's hand", with the robot hand "co-designed … to be a perfect mirror of the glove's shape and sensors"; its framing is embodiment-matched. The lab's Phase 2 is UMI-style handheld-gripper capture (Chi et al. 2024), whose cross-embodiment evidence rests on identical fingers and camera placement.
- No public Sunday or Memo benchmark, dataset, task spec or code exists as of 2026-11-03 (absence `doc-stated`, Table 10a); the ACT-2 preview does publish its grading procedure (a five-star rubric fixed in advance, two-round grading) and its evaluation videos. Sunday's only task-success figure with a denominator is the first-party, unaudited ACT-2 preview: 778/785 folds (Wilson 95 % 98.2–99.6 %, `computed`), nine garment types, towels outside the declared scope. Task 2 is therefore "hand-towel folding — lab task spec v0.1, owner-defined, preregistered; motivated by Sunday's public laundry demos". Sunday's five-star fold rubric MAY be adapted with citation; the word "benchmark" MUST NOT be used for Sunday's numbers.
- Lineage credited by name: ALOHA/ACT (Zhao et al. 2023), Diffusion Policy and UMI (Chi et al.), LeRobot (Hugging Face), SO-ARM100/101 (TheRobotStudio), Menagerie (DeepMind). Sunday's "ACT-1/ACT-2" are product names, not a disclosed policy class; Sunday's policy architecture is undisclosed (`unverified`), so the lab neither equates them with the ACT policy class (Zhao et al. 2023) nor rules that class out.

Non-goals for v1.0: any mobile base; human hands inside either reach envelope while powered; human-to-robot handover; tamping or any sustained tool force; real portafilters, hot liquids or glass; sim-to-real transfer claims; any network control path; any language model in the control loop.

### 3.3 Hardware facts that bind the design (Table 1)

| Fact | Value | Label |
|---|---|---|
| Arm | 5 revolute joints + 1 pivoting jaw, six STS3215 per arm; the approach-axis azimuth equals −q_pan, so a horizontal approach with prescribed yaw is unreachable | doc-stated, computed (Jacobian rank 5 at 2,000 configurations) |
| Reach | 413 mm shoulder-lift axis → gripper frame (upper bound); 551 mm from base | computed on the URDF |
| Follower servo | ST-3215-C018, 12 V, stall 30 kg·cm = 2.94 N·m, rated 10 kg·cm at 0.9 A, stall current 2.7 A, no-load 270°/s | doc-stated |
| Gravity load | bare arm at horizontal extension needs 29–31 % of stall at `shoulder_lift`; +150 g at the gripper → 49–52 %; +500 g → 96–98 % | computed |
| Payload rule | ≤ 120 g if the grasp point may reach 0.30 m from the shoulder_lift axis; ≤ 150 g only if the demonstrated workspace is bounded at ≤ 0.25 m; never > 150 g (F05); 150 g at the full 0.413 m reach would cost 49–52 % of stall; "500 g" in a vendor PDF has no pose or duration | computed; vendor figure unverified |
| Pinch | 36 N at the 82 mm tip at stall; 18–57 N at LeRobot's 50 % gripper cap; reference 140 N quasi-static for hands and fingers | computed; doc-stated |
| Speed | 9.0°/tick at 30 Hz no-load; tip ≈ 1.4 m/s at 0.3 m; LeRobot writes `Acceleration = 254` at connect, so no servo-side slew exists unless written | computed; doc-stated |
| Thermal | datasheet "> 70 °C torque off"; a bench reached 71 °C with no shutdown observed | doc-stated; unload unverified |
| Bus | 1 Mbps; a 6-motor position sync-read is 0.62 ms of wire time, 1.00 ms mean measured by the community; an absent motor costs ~150 ms at LeRobot's default timeouts | computed; doc-stated |
| Power | one follower draws 1.1 A at no load (6 × 180 mA; idle is 6 × 30 mA = 0.18 A), 5.4 A at rated load, 9.0 A with two stalled joints, 16.2 A worst case; a 12 V 2 A brick browned out in the field | computed; doc-stated |
| Adapter | Waveshare Bus Servo Adapter (A), CH343 with a unique USB serial; 5 A board maximum; logic stays powered after a 12 V cut | doc-stated |
| USB | four xHCI controllers: one per rear Thunderbolt receptacle, one shared by both front ports | doc-stated (local `ioreg`) |
| Firmware | LeRobot refuses mixed firmware within a model; Feetech's updater is Windows-only | doc-stated |

Everything in this table that is `computed` from the URDF MUST be re-measured on the built arm (mass on a kitchen scale, reach with a tape, jaw opening with calipers) before any cage threshold or payload rule is frozen.

### 3.4 Stack (Table 3)

Two admissible pin sets, never mixed (D-02):

| Component | Option B (alternative): pinned `main` SHA ≥ `1d9bac2ab4` | Option A (recommended): `lerobot==0.6.1` |
|---|---|---|
| Python | `>=3.12,<3.13`; uv-managed CPython 3.12 | same |
| torch / torchvision / torchcodec | 2.15.0 / 0.29.2 / 0.17.0 (lock) | 2.11.0 / 0.26.0 / 0.11.1 |
| Feetech backend | `rustypot` `SerialMotorsBus` (alarm bits never raise; the host polls them) | `feetech-servo-sdk` `FeetechMotorsBus` |
| Remote inference | Zenoh `lerobot-policy-server` + `lerobot-rollout --inference.type=remote`; Diffusion not servable remotely; ACT remote only with ensembling off | gRPC async; Diffusion allow-listed but crashes (open issue) |
| EMA | `--ema.type=warmup` | none |
| Dataset | LeRobotDataset v3.0 | same |
| OpenCV | `opencv-python-headless` within LeRobot's pin; never co-install `opencv-python` | same |
| MuJoCo (lab pin) | `mujoco==3.17.0`; never co-install `gym-aloha` or `gym-hil` (both pin mujoco < 3.9) | same |

Deleted from the stack: "Python 3.11+", `feetech-servo-sdk` as a component, `opencv-python`, "LeRobotDataset v2". Recorded in every manifest: `pip freeze`, LeRobot version and SHA, torch family, motor backend, transport, MPS state. macOS prerequisites are acceptance-tested before the Week-0 gate closes (3.15) (camera TCC permission, Accessibility for `pynput`, `brew install ffmpeg`, `torch.backends.mps.is_available()`, fp32 training on MPS until bf16 loss curves are shown to match).

### 3.5 Control architecture (Table 5)

Design rule: **fps = 30 end to end**, chunked execution, policy forward off the actuation clock, two processes.

```mermaid
flowchart LR
  subgraph policy["Policy process (off the actuation clock)"]
    P1[observation snapshot] --> P2["policy forward → chunk of n actions"] --> Q[(chunk queue)]
  end
  subgraph supervisor["Supervisor process: owns both follower ports, 30 Hz tick"]
    T["tick: sync_read Present_Position, both buses"] --> A["pop next action (temporal blend)"]
    A --> C["cage check on FK keypoints + per-motor limiter"]
    C --> W["sync_write Goal_Position, both buses"]
    W --> L["sidecar: t_loop_start, bus timing, status bytes, camera ages, clamp flags"]
    WD["watchdog: deadline, frame age, bus liveness, heartbeat"] -. "demote only" .-> SM["state machine: HOLD / PARKING / FAULT_LATCHED (CUT is hardware-only)"]
  end
  CAM["cameras: reader threads keep the latest frame + arrival stamp"] --> P1
  CAM --> T
  Q --> A
  W --> SERVO["follower servos (12 V)"]
  ESTOP["hardware e-stop relay"] -. "removes 12 V" .-> SERVO
```

Budget headline (period 33.33 ms): the chunked autonomous tick totals ≤ 8 ms p50 / ≤ 20 ms p99 (`computed` from the per-stage targets of Table 5). A default Python thread wakes late by 3.2 ms p50 / 4.0 ms p99 when idle and by 12.1 ms p99 under load (`computed`, local jitter benchmark, Table 5). A Mach time-constraint thread with blocking waits cuts this to 0.018 ms p50 / 0.045 ms p99 idle and 0.016 ms p99 under load (`computed`, same benchmark). The supervisor loop therefore runs on a time-constraint thread and never busy-waits a whole period. The per-tick ACT forward (temporal ensembling) is a gated branch with targets ≤ 12 ms p50 / ≤ 20 ms p99. Synthetic M4 Pro p50 is 21.6 ms fp16 / 26.0 ms fp32 for three 480p cameras and 36.7 / 43.6 ms for the prompt's camera set (`computed`). Every one of these p50 values already exceeds both targets, so expect the branch to FAIL for both camera sets. Real-weights p99 is `unverified` and MUST be measured (100 warm-ups, 1,000 timed passes, `torch.mps.synchronize()`). Off the loop: ACT chunk turnaround ≤ 0.42 s at 25 action steps (`computed`, 0.5 × 25 / 30); Diffusion ≤ 400 ms (DDIM-10 225–258 ms p50 synthetic, `computed`); SmolVLA ≤ 0.83 s (M1 anchor 722 ms, `doc-stated`; M4 Pro `unverified`).

Liveness rules (host side, since the STS3215 has no bus watchdog): serial timeout = max(10 ms, 3 × measured healthy p99.9) with one retry so an absent motor costs ≤ ~40 ms; any motor absent for 2 consecutive ticks → HOLD both arms, 5 → FAULT_LATCHED; `slot_overruns` > 2 % in any 5 s window or 3 consecutive → HOLD; camera age 50–150 ms → skip inference and keep playing the committed chunk, > 150 ms → HOLD, > 1 s → FAULT_LATCHED (via HOLD); LeRobot's hard-coded 500 ms `read_latest` timeout is wrapped so it becomes a transition, not an exception that ends in torque-off. Percentiles come from a per-tick JSONL sidecar (≥ 10,000 ticks for p99.9).

Runtime observation-OOD detection (the v1.0 prompt's "OOD watchdog") is not specified in v1.0: no source reached gives a detector or threshold for ACT or Diffusion on this rig. OOD is handled offline by Gate 2's OOD-L/OOD-P/OOD-D conditions and by SHADOW-mode divergence logging (diagnostic only). A runtime detector is a later research item that may only demote state (HOLD), never promote it.

### 3.6 Gate 1: episode admission (Table 6)

Precondition (doc-stated): LeRobot records neither camera capture time, bus-read time nor loop timing, so **no Phase-1 episode may be recorded without the sidecar** (per-tick loop start, bus read window with retry count and status byte per motor, per-camera arrival stamp and sequence, loop period, encoder dropped-frame counters, voltage and temperature at episode start and end, raw and clamped action, clamp/cage/watchdog flags). Gate metrics and thresholds at 30 fps: camera age p99 ≤ 1.2 × T_cam; no arrival gap > 2 × T_cam; duplicate frames ≤ max(2 %, 1.5 × |1 − f_cam/f_loop|), no run ≥ 3; loop period p99 ≤ 40 ms with ≤ 2 % overruns; achieved frames ≥ 0.9 × fps × duration; read-retry failures = 0 and status byte = 0 every tick; encoder drops = 0; follower joint velocity spike > 1.25 × no-load speed per tick → FAIL (11.3°/tick at 12 V); leader spikes flagged above the 99.9th percentile of a 10-episode pilot (computed later, never invented now); leading idle > 0.5 s trimmed, ≥ 1 s of hold at goal kept (it is the only supervision for stopping); duration within 0.5–3 × the task median; no motor > 60 °C at episode end; calibration JSON hash equals the dataset's; photometric lock present and verified; clamp rate ≤ 1 % of ticks. Governance: `qa_gate_version` per episode, reason codes, rejects quarantined not deleted, recorded-vs-kept counts per session, false-reject rate measured on the pilot before thresholds freeze. Verdict vocabulary (Hermes release-gate terms): PASS / CONDITIONAL / HOLD / INVALID_EVIDENCE, with INVALID_EVIDENCE taking precedence; a Gate 1 HOLD verdict means "episode not admitted pending review" and is unrelated to the HOLD stop action of 3.10. Gate 2 and the 3.8 trust table use Hephaestus' PROVEN / NOT_PROVEN / CONDITIONAL / INVALID_EVIDENCE. Planted-defect fixtures (timestamp skew, dropped frames, velocity spike, stale calibration hash) MUST fail in CI; a clean control MUST pass.

### 3.7 Gate 2: preregistered rollout evaluation (Table 7)

| Element | Specification |
|---|---|
| Name | Preregistered Rollout Evaluation Protocol, hardware-only, supervised-lab rung; the 20-rollout design is kept only as "Pilot: harness bring-up and A/A noise floor; not a success-rate claim" |
| Conditions | ID, OOD-lighting (illuminance ≥ 2× or ≤ 0.5× training at the workspace centre, or an added 45° lamp; UVC controls unchanged), OOD-pose (object centre ≥ 5 cm outside the training box or yaw ≥ 30° beyond range, measured in the table-board frame), optional OOD-distractor; one axis per block; never pooled into one headline |
| n | pilot 10 per condition (interval only); any v1.0 claim ≥ 30 per condition per task per checkpoint; OOD exploratory at 10, reported as k/n + CI |
| Statistics | Wilson 95 % intervals on every rate (9/10 → [0.596, 0.982]; 21/30 → [0.521, 0.833]; 27/30 → [0.744, 0.965]); A/A floor first (same checkpoint, two aliases, same IC list, ABBA, blind grader; at p = 0.8, n = 20, the 95th percentile of the A/A difference is 25 pp); paired ICs with exact McNemar for A/B; equivalence at a 15 pp margin is declarable only at ≥ 40 per arm; otherwise the preregistered outcome is "not resolved" |
| Preregistration | ExperimentSpec frozen before any rollout: question, one variation axis per block, primary estimand, equivalence margin, non-compensatory guardrails (hard interventions > 2 per 20, any motor ≥ 60 °C, timeout = 3–5 × median demo, calibration-hash mismatch), seed set, IC template list with overlay photos frozen before the training set is inspected, rubric SHA-256, checkpoint rule, stopping rule, power statement, A/A floor id |
| Checkpoint rule | one checkpoint per policy by a rule fixed before rollouts; headline carries `n_training_seeds` and "single training seed" when it is 1 |
| Blinding | a lab launcher wraps `lerobot-rollout`, draws alias → checkpoint per IC bundle in randomized order, shows the operator only the alias; grading from video with the frozen rubric before unblinding by two graders with percent agreement and Cohen's κ; solo-lab fallback disclosed verbatim; blocks are "policy-blinded, condition-unblinded" |
| Metrics | success k/n (intervened, fault-terminated and timed-out episodes count as failures); 3–4 binary milestones per task (Task 2 = pi0's three-point rubric verbatim); SPARC primary and LDLJ secondary on measured joint speed with a preregistered filter; four latency items (loop, frame age, inference, glass-to-receive); hard interventions as episodes-with-≥ 1 / n and soft events per 1,000 ticks by cause code |
| Stage gates | A: ACT on the Mac, Task 1; B: SmolVLA fine-tune on an A100 (≈ 4 h, ≈ US$10 at Hugging Face Jobs prices on 2026-11-03) with Mac inference measured; C entry: ≥ 21/30 ID on the primary task, then one large model by written rule |
| Task 2 ladder | v1.0 task = single half-fold of a pre-flattened towel (D-14); 50 → 150 → 300 episodes; n = 30 ID per rung; CONTINUE if k ≥ 9/30 and mean rubric ≥ 1.0; STOP and re-route if k ≤ 3/30; same-embodiment anchor ArmnetBench (ACT ≈ 3/30, SmolVLA ≈ 5/30, Diffusion ≈ 15/30, pi0.5 ≈ 21/30 at 50 demos) |
| Data card | placement box and yaw range from the overhead camera, lighting ids with lux and instrument, locked exposure/WB values, distractors, operator, session id, calibration hash, camera calibration id |

### 3.8 Trust-state table and claims language (Table 8f)

Every bundle carries, in this order and exactly once:

| Dimension | Values | Rule |
|---|---|---|
| gate_verdict | PROVEN / NOT_PROVEN / CONDITIONAL / INVALID_EVIDENCE | pure function of stored bytes; any digest mismatch → INVALID_EVIDENCE |
| evidence_integrity | INTERNALLY_CONSISTENT / INVALID_EVIDENCE / UNVERIFIED | SHA-256 manifest over canonical JSON and JSONL |
| authenticity | NOT_AUTHENTICATED | no signing; local chaining is tamper-evident, not independently authenticated |
| authorization | NOT_ISSUED / HW_SESSION{issued_by, operator, supervising_human, issued_at, expires_at = session end, task, ic_set, checkpoint_digest} | issued by a human for one session; never derived from a verdict |
| deployment_permission | NONE | portfolio constant; a supervised lab trial is not a deployment |
| scope | SIMULATION_ONLY / HW_LAB_SUPERVISED | the evidence-ladder rung; SIMULATION_ONLY is Hermes' literal, HW_LAB_SUPERVISED is the lab extension |
| authoritative_status | NOT_DEFINED | carried for Hermes parity; the lab defines no authoritative status |

The verdict never issues authorization; authorization never upgrades a verdict; a hardware session moves the ladder only through a second gate over the EVAL_ROLLOUT bundle.

Claim language the lab may use: "Under ExperimentSpec `<digest>`, checkpoint `<digest>`, 27/30 ID rollouts succeeded (Wilson 95 % 74.4–96.5 %), A/A floor `<id>`, single training seed, supervised bench, HW_LAB_SUPERVISED, deployment permission NONE." Claim language it may not use: any bare percentage; for a sim-only result, "validated", "works" or any adjective of strength; any number in the evaluation table that came from simulation. A rung name of the evidence ladder ("sim validated against real data", "hardware-validated (lab, supervised)") is used only after that rung's gate has passed.

### 3.9 Evidence bundle contract (Table 8f, section 4.8)

Per run: `manifest.json` (dataset repo id and Hub commit, SHA-256 of every `meta/**`, parquet and mp4 file; checkpoint digests; LeRobot version and SHA; torch family; motor backend and transport; MPS state; seeds; `eval_spec` hash; `qa_gate_version`; register read-back snapshot; calibration hashes; camera settings dump; USB mapping; operator), `eval_spec.json`, hash-chained `steps.jsonl`, `rollouts.jsonl`, `hardware_snapshot.json`, `env.json`, `videos/`, GNU-format `SHA256SUMS` (verified with both `shasum -a 256 -c` and `/sbin/sha256sum -c` on macOS 26.5.2). Canonical JSON = `sort_keys`, separators `(",", ":")`, `allow_nan=False`, `ensure_ascii=False`, LF (D-12: the Hermes variant; Hephaestus uses `ensure_ascii=True`, so the choice is recorded with golden vectors from both). Domain string `kedalion.bundle.v1`. The Hermes `INTEGRITY_LIMITATION` sentence is copied verbatim. The verifier is stdlib-only and recomputes digests, k/n with Wilson intervals, latency percentiles by a named method and intervention rates from the JSONL; it MUST also verify Hephaestus' committed fixture bundle at manifest level, proving shape compatibility in CI. The bundle records unsigned provenance and makes its statistics re-derivable from stored bytes. Its authenticity is `NOT_AUTHENTICATED` (H-6): the verifier can show that the bundle is internally consistent, not who produced it, and the bundle does not claim bit-identical re-training on MPS.

### 3.10 Safeguards, stop actions and the state machine (Table 8)

Hazard magnitude for scale (`computed` on doc-stated inputs): moving mass ≈ 0.49 kg, fall energy 1.4–2.4 J, worst joint torque 2.94 N·m, tip speed ≈ 1.4 m/s, pinch 18–57 N at the shipped gripper cap. These magnitudes place the rig in a minor-injury and property-damage class when a supervising human is present (`experience` judgment; no hazard identification or risk assessment has been performed yet). None of the measures below is presented as a property of the system beyond what its own test shows.

Safeguards S1–S14 (each with its evidence in Table 8a):

- S1 Independent hardware e-stop: Category-0 removal of 12 V through a de-energize-to-stop relay driven by a latching mushroom switch with a monitoring contact. The circuit is self-holding, so release does not re-energize; a separate ARM button closes it.
- S2 Per-session e-stop test: all 12 follower servos unreadable within 100 ms and the monitoring contact open.
- S3 Commissioning drop test on a padded table.
- S4 Exclusion zone ≤ 0.55 m from each base plus margin. No hand enters either envelope while powered. Resets happen only in IDLE/PARKED or with the e-stop pressed.
- S5 Payload ≤ 120 g if the grasp point may reach 0.30 m, ≤ 150 g only within a workspace bounded at 0.25 m, never > 150 g (F05); no hot, glass or heavy objects.
- S6 Speed caps: per-motor `max_relative_target` (TELEOP 5°/tick, AUTONOMOUS 3°/tick, PARK/RECOVERY cap 1°/tick with a 0.5°/tick RECOVERY jog step per Table 8c; gripper 5 units/tick) and servo `Goal_Velocity`/`Acceleration` per Table 2 and D-09.
- S7 Torque caps and the EEPROM guardrail manifest: 24 servos, written once with torque off, read back after a power cycle, verified at every READY.
- S8 Thermal duty: 1 Hz telemetry with 50/55/60/65 °C thresholds.
- S9 Software cage on the pinned MJCF: arm, forearm, wrist and camera mount ≥ 15 mm above the table; inter-arm ≥ 40 mm except gripper-vs-gripper. The response is graded, never an exception.
- S10 Pinch limit: force ceiling first, stall latch second, arm-to-arm handover only.
- S11 A supervising human holds the e-stop for every powered run.
- S12 Pre-run checklist.
- S13 Every trial is logged under the bundle contract.
- S14 Power architecture per F13 and Table 8a S14 (current draws in 3.3).

Register plan highlights (Table 2; shipped 12 V values unverified until read back): `Max_Voltage_Limit` 140 on followers and 85 on leaders; `Min_Voltage_Limit` 80 on followers; `Max_Torque_Limit` 800 on shoulder and elbow, 700 on pan and wrists, 500 on the gripper; `Protection_Current` 300–350 on arm joints (the default never trips); `Protective_Torque` 20–35 on arm joints and 0 on the gripper under D-07; `Protection_Time` 100 on arm joints; `Unloading_Condition` 44 on followers (never add the voltage bit); PID kept at LeRobot's 16/0/32 in recording and rollout; `Torque_Enable` writes whitelisted to {0, 1, 2} outside the calibration tool. Commissioning bench tests settle the undocumented behaviours: thermal unload and hysteresis, whether a re-sent identical goal clears overload protection, the over-current action, Lock persistence.

Stop actions (Table 8b), replacing `FAULT_LIMP_MODE` and `E_STOP_CUTOFF`:

| Action | Definition |
|---|---|
| HOLD | latch the last applied target (never re-sample `Present_Position` each tick, which ratchets the arm down under P-only control); `Torque_Limit` stays at the session value; time-bounded (≤ 60 s) then PARK |
| PARK_THEN_RELEASE | scripted move to a documented low-energy rest pose at 15–30°/s (0.5–1°/tick, inside the S6 PARK cap and the `Goal_Velocity` 341 of Table 2); torque off only when every joint is within 3° of rest and still for 0.5 s; on timeout stay in HOLD and alert |
| CUT | hardware removal of servo power; software only observes it and latches E_STOP_ACTIVE |

Reaction classes: A (deadline miss > 2 ticks, stale frame > 150 ms, clamp saturation, cage hit, single read failure, heartbeat lost) → HOLD; B (temperature ≥ 60 °C, follower supply < 105 (10.5 V), Status overload bit 5, normal session end) → PARK, with S14 governing voltage and status reactions (< 110 → HOLD; Status bit0 or bit3 → FAULT_LATCHED via HOLD); C (pinch or stall latch) → gripper release with arm HOLD; D (e-stop, power loss) → uncontrolled stop, mitigated by the rest fixture, padded table and bounded object mass. Operator events belong to no class: STOP → HOLD from TELEOP_RECORD, SHADOW and AUTONOMOUS_SUPERVISED; PARK → PARKING from AUTONOMOUS_SUPERVISED, SOFT_CLAMP_WARNING, HOLD and RECOVERY (Table 8c).

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> READY: ARM [READY guards] / operator
    READY --> TELEOP_RECORD: START_TELEOP / operator
    READY --> SHADOW: START_SHADOW / operator
    READY --> ARMED: ARM_AUTO [8 guards of 8d] / operator
    ARMED --> AUTONOMOUS_SUPERVISED: START_AUTO [enabling input held] / operator
    AUTONOMOUS_SUPERVISED --> SOFT_CLAMP_WARNING: CLAMP_COUNTER / supervisor
    SOFT_CLAMP_WARNING --> AUTONOMOUS_SUPERVISED: COUNTER_CLEAR / supervisor
    SOFT_CLAMP_WARNING --> HOLD: CLAMP_SATURATED or CLASS_A_FAULT or STOP or ENABLE_RELEASED / supervisor or operator
    SOFT_CLAMP_WARNING --> PARKING: CLASS_B_FAULT or PARK / supervisor or operator
    TELEOP_RECORD --> HOLD: CLASS_A_FAULT or STOP / supervisor or operator
    SHADOW --> HOLD: CLASS_A_FAULT or CLASS_B_FAULT or STOP / supervisor or operator
    ARMED --> HOLD: FAULT / supervisor
    AUTONOMOUS_SUPERVISED --> HOLD: CLASS_A_FAULT or STOP or ENABLE_RELEASED / supervisor or operator
    TELEOP_RECORD --> READY: END_SESSION / operator
    SHADOW --> READY: END_SESSION / operator
    TELEOP_RECORD --> PARKING: CLASS_B_FAULT / supervisor
    AUTONOMOUS_SUPERVISED --> PARKING: CLASS_B_FAULT or PARK / supervisor or operator
    HOLD --> READY: ACK [READY guards] / operator
    HOLD --> PARKING: PARK or T_HOLD_60s / operator or supervisor
    HOLD --> FAULT_LATCHED: fault latched (reason_code, class) / supervisor
    FAULT_LATCHED --> RECOVERY: ACK_FAULT / operator
    FAULT_LATCHED --> READY: ACK [full READY guards] / operator
    RECOVERY --> READY: GUARDS_PASS / operator
    RECOVERY --> PARKING: PARK / operator
    PARKING --> PARKED: AT_REST [within 3 deg, still 0.5 s] / supervisor
    PARKING --> HOLD: TIMEOUT_10s / supervisor
    PARKED --> IDLE: DISARM / operator
    PARKED --> READY: ARM [READY guards] / operator
    TELEOP_RECORD --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    SHADOW --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    ARMED --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    AUTONOMOUS_SUPERVISED --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    HOLD --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    READY --> HOLD: FAULT / supervisor
    IDLE --> E_STOP_ACTIVE: ESTOP_PRESSED / hardware
    READY --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    SOFT_CLAMP_WARNING --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    PARKING --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    PARKED --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    RECOVERY --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    FAULT_LATCHED --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    E_STOP_ACTIVE --> IDLE: PHYSICAL_RELEASE then ACK / operator
    note right of AUTONOMOUS_SUPERVISED
        sub-mode EVAL_ROLLOUT bound to the ExperimentSpec digest;
        takeover via DAgger keys sets intervention=true;
        the policy owns no transition
    end note
    note right of E_STOP_ACTIVE
        hardware enters; torque is never re-enabled automatically;
        READY only via IDLE → ARM with all guards
    end note
```

Event ownership: hardware {ESTOP_PRESSED, POWER_LOST, USB_GONE} > supervisor {DEADLINE_MISS, FRAME_STALE, READ_FAIL, TEMP_HI, VOLT_OUT_OF_BAND, CURRENT_HI, STATUS_BIT, CAGE_HIT, CLAMP_SATURATED, HEARTBEAT_LOST} > operator {ARM, ARM_AUTO, START_*, STOP, PARK, ACK, ACK_FAULT, END_SESSION, ENABLE_RELEASED, GUARDS_PASS, DISARM, PHYSICAL_RELEASE}. The supervisor also owns the timers T_HOLD_60s and TIMEOUT_10s and the derived events AT_REST, CLAMP_COUNTER and COUNTER_CLEAR; CLASS_A_FAULT, CLASS_B_FAULT and FAULT name reaction classes of the supervisor events. Every state has a hardware-owned transition to E_STOP_ACTIVE (IDLE takes only ESTOP_PRESSED, because power and USB loss are detected through bus reads that may not run in IDLE). Every transition is a JSONL event with monotonic and wall time, from, to, event, owner, guard results, reason code and reaction class, hashed into the bundle.

The eight ARMED entry guards (Table 8d), all recorded with digests: promotion-gate verdict ∈ {PROVEN, CONDITIONAL} for this checkpoint and bundle; `HW_SESSION` authorization; e-stop test passed in this session; enabling input held; host watchdog self-test this session (injected camera freeze and inference stall each reach HOLD within 2 ticks of the deadline); cage acceptance digest matches (FK vs measured ≤ 15 mm at ≥ 3 poses) and limits loaded; post-connect register read-back equals the manifest; ExperimentSpec digest frozen when entering EVAL_ROLLOUT.

Verification table (Table 8e): run at commissioning and after any change to calibration, EEPROM manifest, firmware, supply, LeRobot version, inference backend or policy class; the physical e-stop row and the camera freeze/loss row (Table 8e rows 1 and 5) at the start of every evaluation day; ≥ 20 injections per transition with seeds logged. Rows: physical e-stop (100 ms), slew limiter (1 tick), virtual cage (1 tick), deadline watchdog (2 ticks, never torque-off), camera freeze or loss (HOLD before the 500 ms timeout path), servo or bus loss (HOLD within 2 ticks + 2 timeouts), policy-process death (drain, HOLD for the 0.5–1.0 s grace, then FAULT_LATCHED; arm never limp), control-process death (servos hold until the hardware heartbeat relay opens; confirm the drop lands on the pad), thermal guard (tested at a lowered threshold, never by heating a servo to 70 °C), gripper pinch limit (dowel on a scale while streaming goals at 30 Hz).

### 3.11 Phase 2: shared end-effector, pose source, retargeting (Table 10)

**Shared End-Effector Module (EEM)**, binding on both Phase-1 follower wrists and the Phase-2 handheld, and the first open architectural question:

| Requirement | Specification |
|---|---|
| Camera (D-05) | one module SKU, one lens, one firmware, bought ×3; UVC MJPEG 640×480 (YUY2 at 60 fps is impossible on USB 2.0); fixed focus; manual exposure/WB/gain written out-of-band and read back; mass ≤ 50 g; recommended default ≥ 150° fisheye with UMI/FastUMI framing (UMI cup task: 155° fisheye 20/20 vs a 69° crop 11/20); the global-shutter wish is dropped unless a 32×32 mm colour global-shutter UVC module appears (none found on 2026-11-03); buy one ELP OV7725 170° (order by model ELP-USB30W02M-L170, 32×32 mm), run the receipt-time acceptance test (negotiated format and rate, manual-exposure writability and persistence, mass, measured diagonal field of view (DFOV) ≥ 150° at 640×480), then buy the rest; if it fails, return to D-05 before buying more. The Innomaker U20CAM-1080P-S1 (vendor DFOV 120–130°, ≈ 113–121° at 4:3 if centre-cropped, 30 fps maximum, ArmnetBench precedent) is the candidate only under D-05's native-FOV alternative |
| Camera pose contract | ±2 mm / ±2° relative to the fingertip pads on both devices; identical intrinsics from a ChArUco calibration per unit (≥ 20 views, RMS ≤ 0.5 px); pixel-overlay test ≤ 5 px; Hex-Nut wrist mount only (the Plug mount moves with the jaw) |
| Fingers and jaw (D-16) | same geometry on both devices: either the SO-ARM100 compliant TPU finger on both or one parallel-gripper mod on both; the stock jaw is a wedge (16 mm at 0° → 133 mm at 100°), so either fit a parallel gripper or record jaw angle instead of width |
| Width signal | one normalized 0–100 scale; handheld width from a torque-off STS3215 on the same bus, an AS5600-class encoder, or ArUco width through measured pivot geometry |
| Mirrors | both devices or neither; if used, UMI's digital reflection and a tracking mask |
| Payload gate | hold horizontal extension ≥ 60 s with the configured torque limit, `Present_Load` at `shoulder_lift` ≤ 60 %; the 12 V C018 follower is a hard requirement (the 7.4 V default reaches 76–90 % of stall with 150 g); the GoPro stack (243–300 g mounted) is excluded on mass alone, and HERO9 and Max Lens Mod 1.0 are discontinued |
| Dataset schema | one feature schema for both phases, or separate datasets with a documented bridge (LeRobot refuses heterogeneous merges and multi-dataset training raises) |

**Pose source (D-06)**: a 1–2 day bench test before the Week-1 mechanical freeze decides between (i) an iPhone with ARKit rigidly mounted (precedents FeasibleCap, MagiClaw, UMI-on-Legs; none publishes handheld accuracy; per-session origin needs a table-frame registration step) and (ii) a multi-face ArUco solid tracked by a ≥ 1920×1200 global-shutter camera at ≤ 0.5 m (pinkrab Hermit precedent). A single flat tag under a 1280×720 overhead camera is not credible (8–20 mm of depth per pixel of edge error at 0.55 m, 3–9° tilt ambiguity, hand occlusion). Acceptance at the tool centre point (TCP) after the lever-arm transform: p95 ≤ 3.3 mm and ≤ 3.3°, no tracking loss > 1/6 s, drift ≤ 5 mm at 60 s, ground truth a ChArUco board; the handle carries mounting features for both.

**Retargeting to the 5-DoF arm** (Table 10c): TCP pose from the capture device expressed in the follower base frame via the table anchor and a measured base-to-board transform (`calibrateRobotWorldHandEye`, SHAH, as UMI's script does); reduced, exactly determined IK with position plus approach-axis elevation on q1–q4 and roll on wrist_roll; the azimuth is dropped by construction and logged per frame as eps_az; plain damped least squares on a 6-D target MUST NOT be used (88 mm position error at equal weights, 15.2° silently dropped at LeRobot's 1.0/0.01 weights); an FK residual step after every solve halts (HOLD) above threshold instead of tracking. Preregistered sim-only feasibility gate before any Phase-2 policy work: reject an episode if position residual > 5–10 mm, eps_az > 10° or elevation or roll residual > 10° occurs on > 5 % of its frames or in any contiguous failing run > 0.5 s, or if any joint comes within 2° of its limit, the jaw width exceeds capability, or a joint delta exceeds the velocity cap; proceed only if ≥ 90 % of a 10-episode pilot's frames and ≥ 80 % of its episodes pass. Fallbacks in cost order: radial or top-down task layout (vertical approach with any yaw is exactly reachable); a live HUD or beep when |eps_az| > 10° during capture; a printed wrist-yaw joint (pinkrab: seven STS3215 per arm); demotion of Phase 2 to a research spike. The only community UMI → SO-101 datapoint found (robotfuel, self-published, top-down pick-and-place) reports 13/20 for 16 teleop + 16 handheld demos against 14/20 for 32 teleop-only demos (2/12 for 16 teleop-only), with no retargeting code released and no fidelity measurement: the handheld data did not beat an equal count of teleop demos, and the task used the one geometry the 5-DoF arm reaches exactly, so SO-101 transfer is labeled unproven.

### 3.12 Simulation plan (Table 9)

One preregistered question: "Does every recorded teleop episode and every commanded action chunk keep both followers inside the joint-range, self-collision, table/cage and gravity-torque envelope of a version-pinned kinematic model, and does the control-loop/watchdog plumbing hold its tick budget?" Model of record: Menagerie `robotstudio_so101/so101.xml` at commit `3abca2e3` (SHA-256 `982c02c0…9805`), vendored; `mujoco==3.17.0`; timestep 1/300 s (10 substeps at 30 Hz); CPU MuJoCo on the Mac (MJX runs only on CPU XLA there; MuJoCo Warp needs an NVIDIA GPU; Isaac Sim has no macOS build). Deliverable 1: a deterministic replay gate (`mj_forward` only) reporting k of N episodes and M frames that violate ranges, contacts, cage or gravity torque, plus the Phase-2 reachability map. Deliverable 2: a stepped loop and cage bench with two attached arms, a stub policy, fault injection, ≥ 10,000 ticks per configuration and ≥ 20 injected faults per watchdog transition. Hygiene before trusting the model: zero compiler warnings, mass audit against a kitchen scale (model 0.644 kg; > 10 % deviation re-runs every gravity number), rest-pose contacts = 0, 60 s energy hold at three poses. Kill criteria: FK vs measured not within 15 mm after two days → joint-space limits only; loop bench cannot hold the budget with rendering off → stack defect, buy no fidelity; any proposal to populate the evaluation table from sim → stop. Rejected scope with reasons: deformable towel, fluids, contact-rich tamping, servo dynamics as identified physics, backlash and compliance, sensor noise inside physics, photoreal rendering, GPU RL and domain randomization.

### 3.13 Compute posture (Table 4)

| Job | Where | Figure (label) |
|---|---|---|
| ACT training, 50 episodes, 3 × 480p, batch 8 | Mac mini M4 Pro, MPS, fp32 | 4.2–12.7 h for 5–10 epochs (30k–45k frames); 1–2 days per 100k steps (`computed` lower bound from a synthetic step measured on the lab's Mac mini, 0.811 s/step; real-dataloader multiplier 1.0–1.5× `experience`); the prompt's 720p overhead camera doubles it |
| Same on cloud | A100 / RTX 4090 | ≈ 1.5 h (`doc-stated`, Hugging Face notebook) / 1.8–3.6 h (`computed` from a doc-stated 28,125 steps in 30–60 min) per 100k steps |
| Diffusion Policy training | cloud only (263 M params; M1 MPS inference 3.45 s) | H100 1.9–3.5 h for 80k–150k steps at batch 16 (`computed`) |
| SmolVLA fine-tune | one A100 | ≈ 4 h, ≈ US$10 at Hugging Face Jobs `a100-large` US$2.50/h on 2026-11-03 (`doc-stated`) |
| pi0.5 | A100 40 GB at batch 4; a full fine-tune is sized for one 80 GB GPU (`doc-stated`) | 4–8 h per 5 epochs of 45k frames at batch 4 on an A100 40 GB (`doc-stated`); full fine-tune wall-clock on the 80 GB GPU `unverified` (settled by a timed run: steps × measured step time) |
| ACT batch-1 inference | Mac mini | synthetic p50 21.6–43.6 ms depending on camera set (`computed`, Table 5); real-weights p99 `unverified` |

Rules: the measurement protocol of Table 4c runs in Block 1 (3.15) and replaces every number above; no wall-clock appears in the PRD without "steps × measured step time (date, SHA, torch, camera set, codec, batch)"; AMD MI300X stays a documented-but-unmeasured option for LeRobot PyTorch jobs only (F25: LeRobot docs state AMD GPUs work through ROCm; unverified at the lab's pin), admitted only after a 100-step smoke run at the pin that records steps/s and peak memory; openpi-JAX, GR00T N1.7, MolmoAct2 and MuJoCo Warp are NVIDIA-only; prices carry their date. Hard-fail without an owner decision: the storage blocker of section 1 (D-18).

### 3.14 Tasks

| | Task 1 (D-04) | Task 2 |
|---|---|---|
| Name | Portafilter-replica handover and docking | Hand-towel folding, lab task spec v0.1 |
| Object | hollow printed 58 mm-form replica, ≤ 120 g if the grasp point may reach 0.30 m, ≤ 150 g only within 0.25 m, never > 150 g (F05); radial or top-down grasps | towel SKU and size to be chosen after reach is measured (a 40 × 70 cm hand towel does not lie flat inside a 376 mm shared workspace, `experience`) |
| Success | four cumulative milestones: grasp / handover accepted / seated (within ±15° of the mark, UMI cup criterion) / rotated past the mark; binary success = all four within the time limit | v1.0 binary success = pi0 rubric point 1 (single half-fold of a pre-flattened towel, D-14); pi0's full three-point rubric (first half-fold, second half-fold, neatness) reported; Sunday's five-star rubric MAY be adapted with citation |
| Data | 100 episodes (10 per cell × 10 cells) | ladder 50 → 150 → 300 with the Table 7e gates |
| Non-goals | tamping, real portafilter, hot liquid, human-to-robot handover | garments other than the chosen towel; any Sunday comparison |

### 3.15 Plan (replaces the six-week plan)

- **Week 0, procurement and bring-up gate** (the clock does not start until every box is checked): all parts on hand (prefer assembled arms; four printed arms cost 32–64 h of printing, `computed` from third-party estimates); homogeneous firmware across 24 servos as a vendor acceptance condition; storage and backup per D-18, with the video codec frozen; the Python 3.12 environment resolved and locked; macOS prerequisites passed; one unit of the D-05 candidate camera acceptance-tested (3.11); e-stop circuit built and tested; a measured USB port map.
- **Block 1**: opens with the mechanical freeze of the EEM and the handheld's mounting features (the "Week-1 mechanical freeze" of 3.11, D-06 and section 7); then single-arm bring-up and calibration SOP → register manifest and read-back → bimanual teleop with the sidecar and Gate 1 live → the Table 4c and Table 5 measurements → ACT on Task 1 under a frozen ExperimentSpec with the A/A pilot first → Stage A evaluation at n = 30 ID; the Task 2 half-fold is a stretch goal only.
- **Block 2**: Task 2 ladder rung 0 (the 50-episode model-class smoke test: ACT local, Diffusion and SmolVLA or pi0.5 in the cloud; Table 7e) → Stage B → rungs 1–2 → Stage C entry decision; the full fold is Block 2 work (D-14).
- **Phase 2 block**: opens only after a Phase-1 Gate-2 verdict of PROVEN (F33, F37), EEM sign-off, a passing pose-source bench test and a passing sim-only feasibility gate on a 10-episode pilot (D-13).
- Every exit criterion is a named evidence file with a measured value and a digest. Dating the blocks requires the owner's hours per week and the second person's availability (gap 2). Effort anchors for that answer: assembly ≈ 3.5 h per leader+follower pair (`doc-stated`, Classmethod); Task 2 collection ≈ 144 s per demo including resets, so 150 episodes ≈ 6 h and 300 ≈ 12 h (`computed`); one evaluation at three conditions ≈ 10.5 h per policy per checkpoint plus an A/A block of equal size (`experience` until a pilot measures it); ACT training on the Mac is an overnight job per iteration; plus the Table 2, 8a and 8e commissioning tests, each needing the supervising human.

---

## 4. Placement decision

### 4.1 The question and the options

Where does the lab live: (A) a new repository inside the umbrella folder, with its own public GitHub repository; (B) a new repository at the top level of the owner's checkout folder; (C) inside Hermes (`src/hermes/manipulation` or `Hermes/labs/`); (D) inside Hephaestus; (E) inside a private repository or Origin; (F) converting the umbrella folder into one monorepo.

### 4.2 Decisive facts (all doc-stated unless marked, 2026-11-03)

| Fact | Value |
|---|---|
| LeRobot | `requires-python >=3.12`, classifiers 3.12 and 3.13 only; `torch>=2.7,<2.16.0` on `main`, `<2.12.0` at v0.6.1; `numpy<2.3.0`, whose last release ships no CPython 3.14 wheel; Apache-2.0 |
| Hermes | `requires-python >=3.11,<3.12`, CI on 3.11; GitHub description "Simulation-only lab for pre-production decisions …"; README line 4 "a simulation-only autonomous-driving scenario and safety-evidence lab"; `pyproject.toml`, `.gitignore`, `Makefile`, `.github`, `src/hermes` protected by Hermes' R6 boundary test (`tests/unit/test_fleet_playground_boundaries.py`); MuJoCo allowed only in a gitignored sandbox labelled NOT EVIDENCE; the FleetLab boundary copy "stays verbatim" and is pinned by a test |
| Hephaestus | `requires-python >=3.14,<3.15`, `torch==2.13.0`; no LICENSE file and GitHub license `null`; last push 2026-09-06; scope string frozen to "Machine-local CPU evidence; laptop thermal state may affect timings."; declared complete by the owner on 2026-09-04; its codename is also used by a private repository |
| Origin | public JavaScript/TypeScript site monorepo; ruleset "main: published history is immutable"; founder-approved production environment |
| Licenses upstream | Hermes, Origin, LeRobot, SO-ARM100, Menagerie: Apache-2.0; UMI: MIT |
| GitHub account | no profile README, no pinned repositories, so the repo list sorted by last push is the first screen; Spartan, Caerus, Demeter and Hephaestus show license "none" |
| Interpreter intersections (`computed`) | Hermes ∩ LeRobot = ∅; Hephaestus ∩ LeRobot's tested set = ∅; so neither sibling's own environment can install LeRobot and nothing can be imported across. This alone does not rule out co-location: a second distribution with its own pyproject, venv and CI job under `Hermes/labs/` (C-prime, the pattern Hermes already uses for its Node toolchain) sidesteps the pin, at the cost of an explicit `.github` boundary update. The refuter shows C-prime fails on Hermes' current identity sentence, not on the pin (4.3) |


### 4.3 Verdict

| Option | Judge scores (consolidation / boundaries / legibility lens) | Why it loses or wins |
|---|---|---|
| **A** new repo inside the umbrella folder | 9 / 9 / 9 | the only shape that satisfies all five boundaries at once: own interpreter, own license, own hardware rules without falsifying Hermes' identity sentence, own CI and release cadence (the FleetLab extraction criterion holds from day one), public visibility without touching the private split; follows the owner's own taxonomy and the sibling evidence-archive pattern |
| B same repo at the top level | 7 / 8 / 8 | identical on GitHub; avoids the umbrella folder's label in any visible path (judge 2); loses the owner's local grouping beside Hephaestus, its evidence archive and the other sibling folders; collapses into A with one symlink |
| C inside Hermes | 2 / 1 / 1 | the first servo write makes Hermes' public claim false; disjoint interpreters, so nothing can be imported; protected paths; legibility inside 228 docs and a 260 KB source-of-truth |
| D inside Hephaestus | 1 / 1 / 1 | interpreter and torch pins; no license; frozen, non-robotics; codename already overloaded |
| E a private repository or Origin | 1 / 1 / 2 | private with a no-crossing rule, or the website's build input under immutable-main rules; evidence should flow to Origin as receipts, not code |
| F monorepo of the umbrella folder | 1 / 0 / 0 | one git root cannot be public and private at once; it leaks private history or hides the public labs, and breaks Origin's rulesets and the separation of non-redistributable data |

The refuter's strongest counter-argument was C-prime (a `Hermes/labs/<name>/` with its own pyproject, venv and CI job, which Hermes already does for its Node toolchain). It fails on current text, not archived text: Hermes' GitHub description and README line 4 are one falsifiable sentence, "simulation-only"; `src/hermes` is protected while `labs/` would be the least-protected tree in a safety-evidence repo; MuJoCo is quarantined there as NOT EVIDENCE; and co-location would buy only fixture parity, which option A recovers with vendored golden vectors plus a scheduled parity check. Three refuter amendments are adopted: (1) private-then-public sequencing (D-03); (2) a scheduled parity workflow that re-fetches Hermes and Hephaestus fixtures and opens an issue on divergence; (3) the case against C rests on the current identity sentence, not on the archived "physical hardware" hard stop, and two judge claims (a CI-timeout argument and the duplicate-checkout misread) do not propagate.

### 4.4 Conditions under which the decision changes

- The lab must hold private material (NDA, customer data): decide before the first commit; material may move only from public to private, never the reverse.
- The lab becomes sim-only forever, **and** either it drops LeRobot or Hermes raises its pin to ≥ 3.12 and redefines its identity from "autonomous-driving, simulation-only" to a general simulation evidence lab: C-prime becomes the better consolidation. Both halves are required; the identity sentence, not the pin, is the decisive blocker.
- A third contract consumer exists at creation (Origin's verify page wants lab bundles; a second robotics lab is planned): keep A, but create a tiny public `evidence-spec` repository (JSON Schema, golden vectors, stdlib verifier) and depend on it from commit one instead of copy-by-specification.
- The owner creates a GitHub organization as the pantheon map: create the repo under the organization on day one, because evidence digests bind the remote URL.
- LeRobot adds Python 3.14 classifiers and numpy ≥ 2.3: D's technical objection disappears (its domain, license and codename objections remain).
- A name collision materializes before the first tagged public release: rename then, while no digests bind the name.
- Scope grows beyond two SO-101 pairs on a bench (mobile base, stronger actuators, humans inside the workspace): the hardware boundary in AGENTS.md is a new decision, not an edit.
- The lab and Hermes come to share contributors other than the owner, a release train or one CI runner (the FleetLab extraction criterion inverted): revisit C-prime. The identity half of the sim-only C-prime bullet (second in this list) still applies. None of the three holds today (separate pyprojects; Hermes CI on 3.11).
- Demo videos, screenshots or pasted tool output will routinely show the checkout path (H-8 treats the umbrella folder's name as a local label only, and the no-local-paths boundary test covers committed files only): prefer B plus a symlink from the umbrella folder to `../Kedalion`, which is A for every tool that follows the link and changes nothing on GitHub.
- Anyone proposes `git init` at the umbrella folder or a workspace file spanning siblings: that is option F; refuse.

### 4.5 Name (D-01; namespace and collision facts `doc-stated` from `evaluation/placement-panel.json` and the review's own GitHub search, 2026-11-03)

| Name | Namespace (2026-11-03) | Collisions | Fit | Verdict |
|---|---|---|---|---|
| **Kedalion** (Κηδαλίων; Latin Cedalion) | `bohueilin/Kedalion` free; PyPI `kedalion` and `kedalion-lab` free; GitHub search `kedalion`: 11 repos, all 0 stars, none tagged robotics or machine-learning, but not all outside the field: UCBCILab/kedalion ("BCI based Assistive Robotic Control", in the panel) and sameeerjadhav/kedalion (same description) are robotic-control repos, Vedolin/kedalion is a machine-learning wheelchair-routing app, and hephaistos-rs/kedalion ("Host agent that guides Lemnos") already pairs Kedalion with Hephaestus, the relation this name relies on (gh search 2026-11-03); outside GitHub, web search returned no robotics or ML project under either spelling | PyPI `cedalion` (Latin spelling) is an fNIRS framework with an 87-star repo | the forge-hand Hephaestus lent to the blinded Orion; Kedalion rode on the giant's shoulders and guided him toward the sunrise: a sighted guide steering a strong body that cannot see, which is a visuomotor policy on a servo arm and the invariant in one image; ties to Hephaestus by relation, not by reusing the twice-used name | **recommended**; costs are obscurity (the gloss goes on every surface), autocorrect to "cedalion", and the K spelling, recorded in the architecture decision record (ADR) |
| Daedalus | repo and PyPI `daedalus` free | Daedalus GmbH (Karlsruhe, founder ex-OpenAI robotics lead, $21 M Series A, AI-driven precision-manufacturing factories) in the same hiring market and adjacent to Origin's "factory" narrative; many FRC robots; a small "evidence-graded … simulated, not physically validated" robot-arm repo with overlapping vocabulary | archetypal craftsman; instantly recognizable; the Icarus episode as a "capability is not permission" parable | runner-up if recognition outweighs the collision |
| Chiron | repo free; PyPI `chiron` taken (a nanopore basecaller) | three namesakes inside dexterous manipulation itself: the ANR-DFG-JST CHIRON dual-arm dexterous-manipulation project (2021–2024), the Innovate UK CHIRON care-robotics project with Shadow Robot, and a "CHIRON — ANIMA" VLA-to-manipulator control stack; CHIRON Group machine tools; Bugatti | kheir = hand; teacher by demonstration | rejected for this lab |
| Cheiron | PyPI free | same search collision as Chiron | same | not recommended |
| Arachne | PyPI taken; `arachne-lab` free | uber/arachne, arachne-pnr, ArachneC2 (offensive-security tool); a hexapod repo on the same servo family | cloth imagery; the myth is about rivalry, not false claims; spiders suggest legged robots | fallback |

Also rejected: Talos (PAL Robotics humanoid; PyPI taken), Dactyl (OpenAI in-hand manipulation), Prometheus, Argus, Ergane (collides with a private repository's namesake), Hephaestus (used twice already). Name provenance: the panel did not converge on a name, and no judge scored names numerically. The consolidation and boundaries judges recommended Chiron (both had found the ANR-DFG-JST CHIRON dual-arm project and rated the collision risk MEDIUM), each with Kedalion/Cedalion as their third choice; judge 1 rated Kedalion low on collisions but high on legibility cost and warned that a Hephaestus attendant re-attaches the lab to the twice-used Hephaestus name. The legibility judge recommended Daedalus, as did the pre-panel draft. The refuter rejected Chiron on its three namesakes inside dexterous manipulation and recommended Kedalion. This proposal follows the refuter's final position, not the judges' majority; choosing Chiron at D-01 means siding with the judges and accepting those collisions.

### 4.6 Repository layout (named for Kedalion; only the tokens change if another name is chosen)

```
Kedalion/          git → github.com/bohueilin/Kedalion (Apache-2.0; private until the first honest commit, then public)
├── README.md                 line 1 = the claim and the gloss; line 2 = evidence-ladder rung + date ("sim-only; no powered hardware run yet"); what is NOT claimed
├── LICENSE                   Apache-2.0        ├── NOTICE  attributions: LeRobot, SO-ARM100 (Apache-2.0), UMI (MIT), Menagerie (Apache-2.0)
├── AGENTS.md                 hardware boundary (listed serial devices only; no network control path; no LLM in the loop); hard stops (no powered run
│                             without supervising human, e-stop test, exclusion zone, read-back manifest; no rate without denominator); protected paths;
│                             "record only checks you ran"; Hermes permission rules; committed files carry no local paths
├── KEDALION_SOURCE_OF_TRUTH.md   the one dated status + plan file, with a byte-size guard
├── pyproject.toml            name "kedalion-lab", requires-python ">=3.12,<3.13", lerobot[core_scripts,feetech] (pin per D-02; `lerobot[training]` in the train extra), mujoco==3.17.0, pydantic>=2, typer;
│                             extras train/diffusion/smolvla/pi/dev; scripts kedalion = "kedalion.cli:app"; pytest markers hardware, mps, slow
├── uv.lock  .python-version  LEROBOT_COMMIT  Makefile  .env.example (HF_LEROBOT_CALIBRATION, HF_LEROBOT_HOME, HF_HUB_OFFLINE=1)
├── .github/workflows/ci.yml  macOS + Ubuntu, Python 3.12; ruff; pytest -m "not hardware and not mps and not slow"; re-gates committed fixture bundles;
│                             parity.yml on a schedule re-fetches Hermes/Hephaestus golden fixtures and opens an issue on divergence
├── schemas/                  kedalion.bundle.v1, kedalion.trust.v1, kedalion.episode-manifest.v1, kedalion.experiment-spec.v1 (JSON Schema)
├── src/kedalion/
│   ├── cli.py                find-port | calibrate | record | qa | train | rollout | gate | verify | prereg | lock-cameras   (wraps lerobot-* entry points)
│   ├── evidence/             canonical.py, bundle.py (seal → verdict → re-manifest → re-gate byte-equality), trace.py, trust.py, scope.py, provenance.py
│   ├── gates/                episode_qa.py (Gate 1), promotion.py (Gate 2), planted/ fixtures that MUST fail
│   ├── experiments/          spec.py (ExperimentSpec), decision.py (DecisionRecord, deployment_permission Literal NONE), aa.py (A/A floor)
│   ├── safety/               state_machine.py (Table 8c), limiter.py, cage.py (MJCF keypoints), watchdog.py, registers.py (manifest from configs, never hard-coded)
│   ├── hardware/             ports.py (USB-serial binding), so101.py, cameras.py (out-of-band UVC lock + read-back), power.py (telemetry bands)
│   ├── calibration/          kinematic SOP helpers, camera ChArUco intrinsics/extrinsics, lab frame
│   ├── data/                 schema.py (v3.0 features), sidecar.py, collection SOP helpers
│   ├── policies/             act.py, diffusion.py, smolvla.py (config builders; lerobot trains)
│   ├── retarget/             umi_to_so101.py (reduced exactly determined IK, eps_az, feasibility gate)
│   ├── sim/                  so101_scene.py (vendored Menagerie model + commit + SHA-256), replay_gate.py, loop_bench.py (all outputs sim-only)
│   └── eval/                 launcher.py (alias blinding), metrics.py (Wilson, McNemar, SPARC/LDLJ, latency, interventions), datacard.py
├── configs/                  robots/ cameras/ policies/ safety/sts3215_limits.yaml (register → value → datasheet URL) cage.yaml limiter.yaml watchdog.yaml
│                             gates/ episode_qa.yaml promotion.yaml   eval/ protocol.yaml   tasks/ portafilter_replica.yaml towel_fold_v0_1.yaml
├── calibration/              committed per-arm JSON mirrors keyed by motor-bus serial, each with a provenance sidecar
├── hardware/                 README, bom/ (dated prices, lead times), cad/ (only redistributable or modified parts, with upstream commit + SHA), wiring/ (bus, power, e-stop, USB map; mermaid sources), eem/ (shared end-effector module), THIRD_PARTY.md
├── docs/                     plans/YYYY-MM-DD-<slug>-design.md and -plan.md; prd/PRD_v1.0.md; contracts/EVIDENCE_CONTRACT.md TRUST_CONTRACT.md CONTRACT_PARITY.md;
│                             protocols/ (calibration, collection SOP, episode QA, evaluation, hardware session checklist); decisions/ADR-0001-placement, -0002-name, -0003-contracts;
│                             trust-boundary.md; evidence-ladder.md; releases/
├── experiments/              frozen preregistration JSON (digest referenced by every bundle); append-only
├── evidence/                 small committed bundles only: gate fixtures, planted regressions, A/A floors, golden parity vectors
├── artifacts/  datasets/  sandbox/   gitignored (sandbox is NOT EVIDENCE)
├── tests/                    unit/ contract/ (golden vectors from Hermes and Hephaestus with source commit) boundary/ (no hardware import on the gate path; no network; no local paths; forbidden words absent from public text) fixtures/ hardware/ (pytest -m hardware; never in CI)
└── tools/                    verify_bundle.py (stdlib-only), lock_cameras.py, archive_bundle.py, export_origin_receipt.py (optional, public schema only)

../Kedalion-evidence-archive/   non-git sibling in the umbrella folder: sealed bundles, datasets, videos; composite digests recorded in the repo
```

### 4.7 Umbrella folder index (dropped from the public copy)

This section described a non-git index file for the local umbrella folder. It is not part of this repository and is dropped from the public copy.

### 4.8 Shared contracts, by specification only

The lab never imports `hermes.*`, `hephaestus.*` or anything from Origin or a private repository (interpreters are disjoint by construction; Origin's evidence core is JavaScript). Each copied rule is recorded with source repository, file and commit in `docs/contracts/CONTRACT_PARITY.md`, locked by golden vectors in `tests/contract/`, and re-checked by the scheduled parity workflow:

1. Canonical JSON and SHA-256 (Hermes `evidence/canonical.py`; Hephaestus `bundle.py`), with D-12 recorded.
2. Bundle layout and sealing semantics (manifest with `schema_version` and file digests; seal → verdict → re-manifest → verify → byte-identical re-gate; mismatch vocabulary missing/changed/unexpected; the `INTEGRITY_LIMITATION` sentence verbatim; domain `kedalion.bundle.v1`).
3. Manifest provenance fields adapted from Hermes (run id pattern, created_at_utc, repository commit and dirty flag, Python and platform, seed, control frequency, horizon, config digests, required files) with robot, camera, calibration, safety-limits, LeRobot, checkpoint and task digests in place of adapter/simulator/scenario/shield identities.
4. Hermes' five frozen trust records (authenticity, authorization, deployment_permission, scope, authoritative_status) in Hermes' order and with Hermes' categories. The lab's departures are listed in `CONTRACT_PARITY.md`: scope adds `HW_LAB_SUPERVISED` to `SIMULATION_ONLY`; authorization takes `NOT_ISSUED` or `HW_SESSION{…}` in place of `NOT_EVALUATED`; gate_verdict and evidence_integrity are the two extra dimensions of Table 8f. Hermes golden vectors lock only the unchanged (value, category) pairs, and each departure is recorded as a non-parity item. `deployment_permission` is the literal NONE in every record the lab can emit.
5. Preregistered ExperimentSpec and DecisionRecord (FleetLab): spec digest, seed-set digest, scene-distribution digest, validity with outcome None on INVALID_EXPERIMENT, required labels carried verbatim on every surface (HW_LAB_SUPERVISED or the sim rung, NOT_A_SAFETY_CLAIM, NO_DEPLOYMENT_AUTHORITY, NOT_CALIBRATED_TO_ANY_PRODUCTION_SYSTEM, SUCCESS_RATE_CARRIES_DENOMINATOR).
6. Offline gate vocabulary and purity, planted-regression self-test and the A/A noise-floor methodology (Hephaestus); the boundary sentence constant tested byte-for-byte; unsigned run provenance.
7. Agent and honesty rules (Hermes AGENTS.md; Hephaestus trust-boundary.md) plus the lab's hardware additions.
8. Optional, later, evidence only: an exporter that emits Origin's public receipt schema (`execution_mode` sim rungs → `simulated`, supervised bench → `sandbox`, never `live`) implemented from the public schema text; Origin never depends on the lab and the lab never on Origin.

---

## 5. Owner decisions

| Id | Decision | Recommended default | Alternatives | Where it bites |
|---|---|---|---|---|
| D-01 | Repository name | Kedalion | Daedalus; Arachne | repo URL, distribution, Hugging Face namespace, README line 1; rename only before the first tagged release |
| D-02 | LeRobot pin | Option A: `lerobot==0.6.1` (F22's recommendation and F33's Week-0 install; released, reproducible from PyPI, torch 2.11) | Option B: one `main` SHA at or after `1d9bac2ab4`, recorded in `LEROBOT_COMMIT` (rustypot backend, Zenoh remote inference, `--ema.type`), adopted only after a Week-0 MPS training smoke test (its torch 2.15 lock landed 2026-11-03 with no MPS training evidence; the Table 4b timings used torch 2.14.0, which belongs to neither set); or the next tagged release (0.6.2 or 0.7.0, `unverified`) after the kickoff re-check | motor backend, remote inference path, Diffusion serving, EMA, every CLI block |
| D-03 | Visibility sequencing | create private; public at the first commit carrying README line 1, LICENSE and green CI | public from commit one | the account's first screen is the repo list |
| D-04 | Task 1 | portafilter-replica handover and docking, ≤ 120 g (≤ 150 g only within 0.25 m), arm-to-arm | dish slotting | milestones, replica print, cell layout |
| D-05 | EEM camera | one SKU ×3, MJPEG 640×480@30, mass ≤ 50 g, ≥ 150° fisheye default (candidate ELP OV7725 170°); one-unit acceptance test, including measured DFOV, before buying three | the PRD's global-shutter module at its native FOV (ELP AR0234 or Arducam B0385, both 38×38 mm boards that need a new wrist mount; Table 10b), or the Innomaker U20CAM-1080P-S1 at its native 120–130° FOV, if a wrist-only Phase-2 policy is not intended | both phases' observation space; Phase-2 viability |
| D-06 | Phase-2 pose source | bench test iPhone-ARKit vs ArUco solid; accept p95 ≤ 3.3 mm / 3.3° | commit to one without the test | handheld mechanics at the Week-1 freeze |
| D-07 | Gripper trip behaviour | pinch-release (`Protective_Torque` 0 on the gripper, short `Protection_Time`) | grasp retention | pinch hazard vs dropped objects |
| D-08 | Host-dead behaviour | bounded HOLD, then a hardware heartbeat relay with timeout ≥ the PARK budget (5–10 s, `experience`); drop lands on the rest fixture | immediate torque-off | e-stop circuit design; commissioning drop test |
| D-09 | Servo `Acceleration` across modes | 254 in TELEOP_RECORD, 100 (879°/s²) in AUTONOMOUS, 10–20 (88–176°/s²) in PARK/RECOVERY (Table 2 addr 41; F18) | identical in both modes at the AUTONOMOUS value 100 (train–test plant match; adds 0.1–0.3 s of teleop lag; changing it later means re-recording); never identical at 254, which leaves AUTONOMOUS with no servo-side acceleration limit | train–test plant match vs teleop feel |
| D-10 | Placement | option A, new repo inside the umbrella folder | B | everything in section 4 |
| D-11 | Interpreter pin | `>=3.12,<3.13` (panel; uv already holds CPython 3.12.12) | `>=3.12,<3.14` (F34's corrected fix; LeRobot classifies 3.12 and 3.13) | lock, CI matrix |
| D-12 | Canonical JSON variant | Hermes (`ensure_ascii=False`) | Hephaestus (`True`) | golden vectors, verifier |
| D-13 | Phase-2 entry | contingent on a Phase-1 Gate-2 verdict of PROVEN (F33, F37), EEM sign-off, pose-source bench pass and the sim-only feasibility gate (≥ 90 % frames, ≥ 80 % episodes) | start Phase 2 in parallel | purchase timing, plan |
| D-14 | Task 2 scope | single half-fold of a pre-flattened hand towel (binary success = pi0 rubric point 1; full three-point rubric reported) on the 50 → 150 → 300 ladder, a stretch goal in Block 1; full fold in Block 2 (F12, F33) | full fold from rung 0 | data budget, rubric |
| D-15 | Plan form | gated blocks with a Week-0 gate; owner supplies hours per week and the second person | keep a calendar plan | every date in the PRD |
| D-16 | EEM fingers and jaw | no default yet; decided at EEM sign-off together with D-05 | SO-ARM100 compliant TPU finger on the pivoting jaw on both devices (jaw angle recorded); one parallel-gripper mod on both (width recorded) | width signal, retargeting feasibility gate, Task 1 grasp, handheld mechanics |
| D-17 | FMEA scoring convention | no default yet; chosen before the PRD's FMEA table is drafted | severity / occurrence / detection scales; a risk matrix | how every FMEA row is scored and ranked |
| D-18 | Storage and backup | external SSD on the second front port's SuperSpeed link, a named backup target, an immutable snapshot per data-ladder rung, video codec frozen before episode one | free ≥ ~100 GB internally | Week-0 gate; every dataset digest |
| D-19 | Cloud data path | private Hugging Face dataset revisions uploaded only after the F29 consent and publication gate | upload to a rented VM's disk, deleted after the job | SmolVLA, Diffusion and pi0.5 jobs; Task 2 rungs 1–2; consent register |

Owner inputs that are not decisions but are required before the PRD can be dated: hours per week; calendar start; the supervising human and second grader; cloud account and spend cap; whether a Windows machine or VM exists for the Feetech firmware updater; the program total including a Phase-2 reserve; assembled vs kit arms.

---

## 6. Honesty boundary

- H-1 No hardware has been powered, measured or ordered. Every hardware number is doc-stated from vendor or community documents, computed from the published URDF and MJCF, measured on the owner's workstation without any robot attached, or labeled experience or unverified; the numbers that MUST be replaced by measurement before they appear in a PRD as anything but "computed lower bound" or "unverified" are listed in the appendix's closing note.
- H-2 Nothing here is a safety claim, a certification or a conformity assessment. The safeguards are design requirements; each is as good as the test in Table 8e that it passes on the day. <!-- claims-policy:allow -->
- H-3 Simulation deliverables are sim-only and answer one envelope-and-plumbing question; no sim number may enter the evaluation table.
- H-4 Sunday Robotics figures are first-party and unaudited; the lab makes no comparison with them and uses the word "benchmark" for none of them.
- H-5 Prices and availability are single fetches dated 2026-11-03 and drift; Mac wall-clock figures are lower bounds from a synthetic step and cloud figures are third-party anchors, and the Table 4c protocol replaces both.
- H-6 Evidence bundles are tamper-evident by local SHA-256 chaining, not independently authenticated; authenticity stays `NOT_AUTHENTICATED` until signing exists.
- H-7 The lab's own success rates will carry denominators, seeds, condition and CI, and will say "single training seed" when that is true; the 20-rollout pilot cannot support a success-rate claim.
- H-8 The repository name and the local folder name are not self-descriptions of a category; "Physical AI" does not appear as one in any public text. <!-- claims-policy:allow -->
- H-9 The pre-panel judgments (name, several numbers) were superseded by the panel's sourced work wherever they disagreed; the panel's method is described in section 0 so its weight can be judged, and its outputs are preserved in the unpublished `evaluation/` folder for audit.
- H-10 Wording and claims policy (F27). No claim exceeds checked-in evidence, and the lab has no hardware evidence yet. Banned as claims about this system, in this proposal, the PRD and all lab text: safe, safely, fail-safe, secure, guaranteed, certified, certification, certificate, conformity assessment, production-ready, production-grade, traction, live (for results or effects), customer-owned evidence, and compliant or compliance in the regulatory sense. "Physical AI" is never a self-description (H-8). Allowed: "safety" as a noun (safety boundary, Safety State Machine), mechanical compliance (compliant fingers), and verbatim quotes or code identifiers marked as such. When "real-time" describes this macOS/Python loop it is written "soft real-time" (Apple's term for `THREAD_TIME_CONSTRAINT_POLICY`). Every number carries exactly one label from doc-stated / computed / experience / unverified, and "unverified" always beats an invented value. Every rate is k/n with its condition and CI. Sim results are labeled sim-only. The acceptance step for the generated PRD greps for the banned list and for numeric tokens without a label, and any hit blocks acceptance; the same list is what the `tests/boundary/` forbidden-word check (4.6) enforces on public text. <!-- claims-policy:allow -->

---

## 7. Sign-off and next steps

The three architectural questions that need the owner's answer before any code module is generated:

1. **EEM (D-05, D-16, D-06)**: fisheye-first shared camera module and finger choice, decided by a one-unit acceptance test and a pose-source bench test before the Week-1 mechanical freeze. This single decision determines whether Phase 1 data can ever serve Phase 2.
2. **Control architecture and pin (D-02 and 3.5)**: 30 Hz chunked execution, two processes with the supervisor owning the ports, per-tick inference only behind a measured gate, LeRobot pinned to `lerobot==0.6.1`, with a recorded `main` SHA as the named alternative.
3. **Repository identity (D-01, D-03, D-11)**: Kedalion, private until the first honest commit, Python 3.12.

Also required before the Week-0 gate starts, though not architectural: D-18 storage and backup (a hard fail without it, 3.13), D-08 host-dead behaviour (it fixes the e-stop and heartbeat wiring built in Week 0), and the section-5 owner inputs (hours per week; supervising human and second grader).

After approval: a redacted copy of this document moves to `<Name>/docs/plans/2026-11-03-manipulation-lab-design.md` once the repository exists. The copy uses repository-relative names in place of local paths and the umbrella folder name, drops the measured workstation state (keeping the Week-0 storage and backup requirements), drops session and agent references, and drops every detail about private repositories, folders and documents. It is committed only after `tests/boundary/` exists and passes on it, with only the line that quotes the v1.0 wording defect and the honesty-policy lines H-2, H-8 and H-10 allowlisted, and before its first commit rather than at the public flip, because the repository goes public with its full history (D-03). The unredacted original, the appendix and `evaluation/` stay outside the repository. Then the implementation plan is written next (brainstorming → writing-plans), covering repository creation, the Week-0 gate, and the Block-1 bring-up in that order; nothing is ordered or powered before the Week-0 gate items exist in the repository as checklists with evidence files.

Status of the revised Master PRD prompt v1.1: it was drafted once; three auditors checked coverage of F01–F40 and the 12 gaps, the wording rails, and usability; a reviser applied their issues; a final check against the technical appendix found no rail violations and no local paths. The remaining partial items (augmentation ranges, spares, the optional fourth camera, the policy-class FMEA row, one license line, the MI300X option) and the numbers still lacking a label were then closed by hand. It is meant to be run together with the technical appendix (both unpublished), after the owner's section-5 answers replace its defaults.

What was deliberately not done in this pass: no repository or scaffold; no umbrella index file; no change to Hermes, Hephaestus, Origin or any private repository; no hardware orders; no removal or move of anything in the umbrella folder.

---

## 8. Section map

| Need | Go to |
|---|---|
| The one-page answer | section 1 |
| Which defects, how severe, what fixes | 2.2, `evaluation/findings-corrected-fixes.md` |
| What is still unknown | 2.3, appendix closing note 1 |
| Hardware numbers | 3.3, Tables 1–2 |
| Stack and macOS | 3.4, Table 3 |
| Control loop and liveness | 3.5, Table 5 |
| Gate 1 | 3.6, Table 6 |
| Gate 2, statistics, blinding, metrics | 3.7, Table 7 |
| Trust states, bundle contract | 3.8–3.9, Table 8f |
| Safeguards, registers, stop actions, state machine, guards, verification | 3.10, Tables 2 and 8 |
| Phase 2 | 3.11, Table 10 |
| Simulation | 3.12, Table 9 |
| Compute | 3.13, Table 4 |
| Tasks and plan | 3.14–3.15 |
| Where the repo lives and why | 4, `evaluation/placement-panel.json` |
| Decisions to take | 5 |
| What is not claimed | 6 |
| Sources | appendix Table 11 |
