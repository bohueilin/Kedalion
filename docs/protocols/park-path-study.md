# Modeled geometry of commands on a PARK path

F-04 asks what happens when a HOLD at a handover pose progresses automatically toward rest. Two acceptable endpoint configurations are insufficient to establish clearance at the intermediate commands. Use this offline study to generate reviewable examples on the pinned SO-101 model.

The command below reproduces the recorded exploratory design from the repository root. Use a fresh filename. This CLI opens only model and configuration files.

```sh
uv run --offline --locked python -m kedalion.sim.park_path_study --seed 1904 --starts 128 --out modeled-park.json
```

The generator samples each joint uniformly inside its vendored MJCF range, with the same base transform as the Stage 0 fixture. Each initial pose already classified HOLD is counted and excluded. For the remainder, each nominal command uses the supervisor's PARK caps and the production per-joint slew rule toward the modeling fixture's all-zero-radian destination. A command on the timeout tick is suppressed, as in the supervisor. The model checks S9 at the initial and each issued goal. This describes the commanded portion of PARK under the stated setup. The actual supervisor also uses observations to determine stillness, release and timeout, and can keep a latched jaw open.

At the shipped identity maps and synthetic base transform, 74 of the 128 starts were already in HOLD. Of the remaining 54, 11 crossed a modeled HOLD on the way to an acceptable destination and 43 cleared the sampled goals. All reached the synthetic destination inside the allotted command count. The first crossing into an S9 HOLD band was inter-arm for four traces, table-link for five, table-jaw for one, and both table classes for one. The all-pair and filtered S9 implementations agreed on each crossing trajectory and the first control. Draw 5 reached the table-link HOLD band at command 7. The generator retains every start and the first adverse goal per affected trajectory. These counts describe this generator and this layout.

Settings and source digests accompany each report. Actual rest configuration, base placement, tracking, payload, pinch state, contacts with bench objects and geometry between issued commands need independent evidence. The owner still decides the witnessed PARK procedure and disposition of F-04. For a real archived session, the following separate procedure reconstructs the measured poses and completed goals it actually contains. [Recorded HOLD/PARK geometry](park-diagnostic.md)


A matched follow-up replayed the 54 eligible traces with hypothetical lag and
quantization. The ten body readings closed half the remaining gap on each command
and were rounded to the encoder step. Each jaw either followed the command or
stayed at its initial opening. All three conditions flagged 11 paths. When the
jaws followed, each first crossing appeared one response later than the goal.
With blocked jaws, draw 45 first entered the inter-arm HOLD band at response
13, eight intervals before the command crossed at 21. The independent
reconstruction checked all 162 trajectory digests. The planted behavior
illustrates why a commanded pose alone cannot establish when a physical response
crossed a clearance threshold. F-04 remains an owner decision.
