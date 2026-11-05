# S1 and S14 wiring worksheets

**Owner to complete — physical wiring unverified.**

These are Mermaid skeletons for design section 4.6, not an assembly drawing. The owner must
supply actual component references, terminal numbers, wire colours, ratings, polarity,
returns, strain relief and test evidence before power is applied. Link components to the
[BOM](../bom/README.md), then seal both worksheets with Week-0 row 01. Procedures are ready
for the owner, not executed.

## S1: latched e-stop and D-08 in the coil circuit

Source: appendix Table 8a S1 and D-08. A latching mushroom switch has two positive-opening
NC contacts. Its first contact and the D-08 heartbeat relay interrupt the self-holding
contactor coil circuit. Releasing the mushroom alone does not re-energize the supplies;
the separate momentary ARM button establishes the holding circuit. D-08 also needs its
MCU arm command before ARM. The second mushroom contact is the monitoring contact read by
the USB MCU; it is distinct from the coil path.

```mermaid
flowchart LR
    CP[Owner-defined coil supply] --> NC[Mushroom NC contact 1]
    NC --> HB[D-08 relay contact]
    HB --> J[Reset branch]
    J --> ARM[Momentary ARM NO]
    J --> AUX[Contactor auxiliary NO: self-holding]
    ARM --> COIL[Contactor coil]
    AUX --> COIL
    COIL --> CR[Coil return]
    COIL -. mechanically operates .-> POLES[Separate DC-rated supply poles]
    POLES --> F[Both follower positive supplies: S14]
    POLES --> L[Both leader 5 V positive supplies]
    NC2[Mushroom NC contact 2: monitoring contact] --> MCU[USB MCU input and owner-verified reference]
    MCU -. heartbeat relay output .-> HB
```

Select actual DC load/coil ratings from Table 8a S1; do not carry follower load through the
mushroom contacts. The D-08 timeout must cover the configured PARK budget. Complete the
return paths, coil suppression and contact/MCU logic from the selected devices, and verify
manual-reset, monitoring and dropout behavior with the owner procedures before energizing.

## S14: direct follower power injection

Sources: appendix Table 1.15 and Table 8a S14. Each follower uses its own 12 V supply rated
at least 10 A, with 18 AWG leads and a 5 A slow-blow fuse per branch, injected at servo 1 and
servo 4. The adapter DC input remains unloaded. Leader supplies are separate 5 V supplies;
12 V uses the screw-terminal harness and 5 V uses the designated barrel connections.

```mermaid
flowchart LR
    LP[Left 12 V supply, at least 10 A] --> LK[S1 left follower power pole]
    LK --> LF1[5 A slow-blow fuse, 18 AWG]
    LK --> LF4[5 A slow-blow fuse, 18 AWG]
    LF1 --> L1[Left servo 1 injection]
    LF4 --> L4[Left servo 4 injection]
    L1 --> LR[Owner-defined left return harness]
    L4 --> LR
    LR --> LP
    RP[Right 12 V supply, at least 10 A] --> RK[S1 right follower power pole]
    RK --> RF1[5 A slow-blow fuse, 18 AWG]
    RK --> RF4[5 A slow-blow fuse, 18 AWG]
    RF1 --> R1[Right servo 1 injection]
    RF4 --> R4[Right servo 4 injection]
    R1 --> RR[Owner-defined right return harness]
    R4 --> RR
    RR --> RP
    USB[USB logic and serial data] -. data only .-> AD[Bus adapters: DC input unloaded]
```

The owner must complete connector pinouts and polarity, signal reference, branch routing and
power-return design; the skeleton does not specify these. Capture S14 inrush at the first
12 V application, worst-pose current after calibration, and connector temperature after
10 minutes of the first teleop, then seal the evidence for `S14-01-power-bringup`.
