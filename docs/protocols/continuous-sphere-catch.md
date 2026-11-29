# A falling sphere can satisfy all four proxy cues

Two single-body simulations produced the complete sequence of grasp, accepted-handover, seating and rotation **proxy cues** with an accurately identified contact interface. The object was a solid sphere falling onto a horizontal plane. The model had no insertion cavity, handle, lugs or retaining mechanism. The unchanged Task 1 rubric still requires the owner’s grading instructions and suitable video evidence. [Milestone contract](task1-milestones.md)

| Observation of the 48 target-plane trials with natural spin | Grasp cue | Through withdrawal cue | Through plane/mark cue | Through signed bracket |
| --- | ---: | ---: | ---: | ---: |
| Fixed camera, native samples, keyed target reaction | 48 | 36 | 24 | 0 |
| Object-centered optical diagnostic, native samples, keyed target reaction | 48 | 36 | 32 | 2 |
| Object-centered diagnostic and keyed reaction, every twentieth read | 48 | 36 | 28 | 0 |
| Object-centered diagnostic and keyed reaction, endpoints alone | 48 | 36 | 24 | 0 |

The two counterexamples used the same disjoint held-out layout, tip 1 and orientation 263, at the two modeled masses of 120 and 150 g. Receiving friction was set to zero. Donor removal preceded half a second of continued descent; the earlier support cue had credited a reduction relative to the matched free-fall twin. After receiver release the 120 g sphere fell a further 0.661 m to its eventual resting height and reached the plane at 5.985 m/s downward. It naturally spun past the optical mark. The diagnostic saw a definitely negative angle at 2.395 s and definitely positive at 2.455 s while the plane carried load. No external torque kick was applied on either trajectory. [Previous independent-cue study](custody-seating-observations.md)

The full factorial contains 288 continuous native trials, including three supports and two torque schedules for each of 48 mass, friction and layout conditions. Each trial retains all 600 native pose, velocity, force and clock samples. Forty-eight 200-step reference runs supplied matched early-phase counterfactuals. Six of 3,456 observation presentations completed the proxy sequence. They come from four native trajectories on one layout. Two were the correctly keyed target-plane cases, two were their duplicates scored with a general switch presented as target-specific, and two were the coincident stand twins scored with that misidentified switch. All six needed the object-centered diagnostic and full native sampling. The fixed camera produced zero full vectors. The repeated factorial presentations are correlated and provide no estimate of bench event frequency.

## What the replay observes

The original jaw meshes and a free sphere run continuously through the same native integration. The donor initially supports the sphere, then both fixtures may contact it, then the receiver acts alone. Both release at step 200. A plain target plane or coincident unrelated stand sits 32 nominal sphere diameters below the initial center. The third branch has neither. This low, planar catch is an illustrative model assumption, unrelated to physical insertion depth. A second branch adds a single, declared vertical torque impulse at step 400. The raw pose and rotation always come from the native trajectory.

The optical read projects a body-fixed point through a mathematical top-down camera and rounds visible center/point positions to pixels. A calibrated horizontal reference supplies the mark direction. The fixed field can lose the sphere; a rear-facing point remains unobserved under either camera. The diagnostic assumes ideal object-center tracking. It supplies an upper bound on visibility for this optical construction. An independent range channel compares the known-radius article bottom to the plane. The reaction on that designated plane, compatible height and a full angle interval inside ±15° can jointly witness the plane/mark cue. The mark bracket requires ordered, supporting observations across the sampled interval. A jump between unobserved positions cannot witness a crossing. Projected marker coordinates here have no photometric or detection errors.

The audit checked the 96 target/stand twin pairs, including identical center, quaternion, velocity, jaw readings and optical projections. It separately rebuilt a jaw-free native model and restarted from each saved receiver-release state. Its 115,200 resulting postrelease states, interface forces and applied torques matched the original arrays exactly on the pinned engine. The pre-release centers, quaternions, linear velocities and pad-normal loads matched all preceding source trials exactly. The largest discrepancy in summed vertical jaw force was 2.85 × 10⁻¹⁴ N. The study retains continuous identity, known timestamps, independent geometry and the same-degree optical uncertainty as the prior experiment. [Frozen population and observation rules](continuous-sphere-catch-study.json)

## What would distinguish the replica from this counterexample?

The reviewer and owner need observable criteria for accepted custody, including how to distinguish slowing a fall from receiving and maintaining control. For the hollow nominal 58 mm replica and matching dock, relevant evidence includes measured outer and inner geometry, approach datum, mass distribution, marker-to-lock orientation, actual engagement surfaces and their phase or direction. The owner must identify the real feature that witnesses seating or mechanical retention and how a camera or interface-specific measurement distinguishes it from incidental or obstructed contact. Actual lighting, occlusion, timing and reference registration remain unmeasured. The software supplies no motion, retention-force or insertion-depth threshold and changes no grading or energizing gate.

The local research handoff provides a source-only Mac driver that binds the original gauge, orientation census and prior observer report. With those inputs staged under `SOURCES` as documented there and the locked base environment installed, choose a fresh destination and run from the repository root.

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.continuous_sphere_catch_study \
  --sources "$SOURCES" --out continuous-sphere-study
```
