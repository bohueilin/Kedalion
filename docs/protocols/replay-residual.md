# Preregistering the Table 9 replay-residual study (D-V)

The study asks how closely the inherited-gain model reproduces held-out free-space arm motion when driven by the recorded goals from a measured starting state. It complements the separate gripperframe position test. A preregistration describes a future comparison. The simulator and a valid draft alone supply no physical accuracy result.

## Prepare the owner draft

Run from the repository root with the locked local Python environment available. Choose a fresh local study directory outside the checkout. The template is deliberately incomplete. The first command prints it to the terminal. Redirect it into a new draft file if desired.

```sh
uv run --offline --locked python -m kedalion.sim.replay_prereg template
uv run --offline --locked python -m kedalion.sim.replay_prereg validate "$STUDY/draft.json"
```

Fill in the owner choices before collecting any session the study might include. A valid draft contains:

- A study ID and decision owner. List the prospective development and held-out session IDs separately. Every session belongs to exactly one split. An empty development list is valid for a wholly prospective study that uses no development sessions.
- The recording mode and actual register profile as separate fields. Specify how to identify eligible sessions, episodes, free-space/no-object observations and the source of the register read-back. Timing measured under TELEOP registers does not establish an AUTONOMOUS-profile error bound.
- A deterministic segment rule and time-alignment rule. Specify the measured initial state and how to initialize any unobserved state. Replay completed `a_clamped` goals against subsequent `q_follower` reads. Specify how the host's monotonic `t_send_end` and `t_bus_read_end` map to the model clock, including any lag and interpolation. These stamps mark host operation completion. A combined observation can include sequential bus and camera reads. The read on a tick precedes its goal write.
- The minimum segment length in observed ticks, and the minimum numbers of held-out sessions, segments and scored ticks. Define which predictions enter the per-joint RMS calculation. Break segments at session and episode boundaries, failed reads, missing sends, HOLD, PARK, clamp and commissioning intervals. The v1 regime excludes the jaw, contact and object handling.
- A numerical RMS threshold in degrees for each of the five body joints on **each** follower, using the raw sidecar's `.pos` keys. Each needs its basis and reference. The supported bases are `tracking_bound`, `encoder_quantization` and `tcp_tolerance`. Cite the measured bound and its evidence, the chosen multiplier on the encoder RMS floor, or the TCP tolerance and model lever/pose conversion, respectively. Table 1.11 gives the reference floor of 360/4095/√12 degrees. Validation rejects values at or below that floor. The owner must justify the headroom above it.

A draft that validates can still contain a poor scientific choice. Review the source evidence, basis calculations and written rules independently. This command checks the specification without reading sessions, moving the rig, issuing permission or computing residuals. Step 1 is independent and remains open.

## Freeze and independently check the receipt

For an optional D-V study, freeze before the first session it might include. Do this before step 25 if using eligible data from that session, or before the step-30 pilot at the latest. Choose an existing local study directory with hard-link support. Review the completed draft and run the following from the committed checkout. The command refuses uncommitted package or dependency metadata changes.

```sh
uv run --offline --locked python -m kedalion.sim.replay_prereg freeze "$STUDY/draft.json" "$STUDY/frozen.json"
```

Save the displayed SHA-256 separately from the receipt, for example in the dated owner study log before collection. Preserve the receipt bytes when copying it. A matching retry in the same source revision returns the original receipt. A different spec or revision at the same destination refuses. The digest covers the accepted spec, source commit and host UTC stamp.

Supply the previously saved digest to check a copy. To compare times, repeat `--session-start` once for **every** declared session with the ID and UTC start from its session record. This example has one session per split.

```sh
uv run --offline --locked python -m kedalion.sim.replay_prereg check "$STUDY/frozen.json" --sha256 "$PREREG_SHA256" \
  --session-start "$DEV_SESSION=$DEV_START_UTC" --session-start "$HELD_SESSION=$HELD_START_UTC"
```

Without session starts, the check reports `chronology unchecked`. With supplied starts, it requires each one to be strictly later than the freeze. The owner retains the source records and the independently dated digest. These checks compare bytes and supplied times. Independent custody and clock accuracy still require evidence.

Once the prospective receipt exists, follow the annotation, scoring and independent reproduction commands. The scorer binds both accepted unit maps, the register profile, calibration, timed goals and measured joint positions. The normal step-25 cage capture uses commissioning mode. The first eligible non-commissioning session is ordinarily the step-30 pilot. D-G and contact behavior require separate observations. [Held-out replay scorer](replay-scorer.md)
