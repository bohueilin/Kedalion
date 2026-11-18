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
- A deterministic segment rule and time-alignment rule. Specify the measured initial state and how to initialize any unobserved state. Replay completed `a_clamped` goals against subsequent `q_follower` reads. Specify how the host's monotonic `t_send_end` and `t_bus_read_end` map to the model clock, including any lag and interpolation. The read on a tick precedes its goal write.
- The minimum segment length in observed ticks, and the minimum numbers of held-out sessions, segments and scored ticks. Define which predictions enter the per-joint RMS calculation. Break segments at session and episode boundaries, failed reads, missing sends, HOLD, PARK, clamp and commissioning intervals. The v1 regime excludes the jaw, contact and object handling.
- A numerical RMS threshold in degrees for each of the five body joints on **each** follower, using the raw sidecar's `.pos` keys. Each needs its basis and reference. The supported bases are `tracking_bound`, `encoder_quantization` and `tcp_tolerance`. Cite the measured bound and its evidence, the chosen multiplier on the encoder RMS floor, or the TCP tolerance and model lever/pose conversion, respectively. Table 1.11 gives the reference floor of 360/4095/√12 degrees. Validation rejects values at or below that floor. The owner must justify the headroom above it.

A draft that validates can still contain a poor scientific choice. Review the source evidence, basis calculations and written rules independently. This command checks the specification without reading sessions, moving the rig, issuing permission or computing residuals. Step 1 is independent and remains open.
