"""Reading order, finding labels and dated notes for the portable exhibit."""

OPENINGS = {
    "index": (
        "Can two arms learn a handover?",
        (
            "Kedalion will test whether two tabletop robot arms can learn from human "
            "demonstrations to pass a portafilter replica and turn it in a dock. A "
            "portafilter is the handled basket of an espresso machine."
        ),
    ),
    "findings": (
        "What did the tests show?",
        "Results from simulation, fake devices, the host computer and software tests. "
        "None is a physical result.",
    ),
    "rig": (
        "Which arms do the work?",
        "A person would guide two leaders, and two followers would copy their movements.",
    ),
    "how": (
        "Who can issue a motor goal?",
        "Only the supervisor can send a goal to the follower arms.",
    ),
    "corrections": (
        "What changed, and why?",
        "Each entry pairs an earlier statement with the evidence that changed it.",
    ),
    "roadmap": (
        "What has to happen next?",
        "Step 1 is open because the backup and restore still need an owner record.",
    ),
    "trust": (
        "What can you check?",
        "A matching digest tells you that the checked bytes agree with a recorded value.",
    ),
    "inspect": (
        "What did the supervisor issue?",
        "Follow a simulated decision from the model’s proposal to the supervisor’s response.",
    ),
}

NOTES = {
    "closing corrections and software freeze": (
        "Evaluation summaries now combine grader faults, launcher exit codes and "
        "HOLD flags before unblinding."
    ),
    "decision after the native recorder study": (
        "The stock recorder stayed in place because the natural-idle control was missing."
    ),
    "controlled recorder and interruption follow-up": (
        "In the controlled comparison, late image writes kept the faster clock "
        "from settling the recorder decision."
    ),
    "paired recorder pacing and interrupted replay": (
        "The replay reader recovers the verified part of an interrupted rollout."
    ),
    "production queue and fault evidence": (
        "The fake-device comparison checked camera timing before the supervisor "
        "issued a queued goal."
    ),
    "native timing and startup cleanup": (
        "The host measurement used generated images and an untrained ACT fixture."
    ),
    "software-only evidence": "The simulation used separate groups for training and evaluation.",
}

CORRECTIONS = {
    "recorder": (
        "The recorder replacement did not qualify",
        "Fake devices · Shared host",
        (
            "The first account left out an interrupted natural-idle attempt and other "
            "work on the host."
        ),
        (
            "The revised account separates that attempt from the selected runs. The "
            "stock recorder stayed in place."
        ),
        (
            "The registered positive control was missing. Neither stock control ran "
            "under natural idle."
        ),
    ),
    "shutdown": (
        "An interrupted save could leave an unindexed tail",
        "Software regression test",
        "A later interruption could prevent the reader from reopening indexed rows.",
        "Cleanup now preserves the indexed prefix.",
        "Physical power loss remains untested.",
    ),
    "pacing": (
        "Recorder pacing needed separate clock and storage checks",
        "Fake devices · Shared host",
        "A tighter control clock still left late image writes.",
        "The follow-up separated timing from storage and kept interrupted captures visible.",
        "The comparison could not isolate the source of the delay.",
    ),
    "camera": (
        "A stopped camera was noticed a tick late",
        "Fake devices · Logical time",
        "The monitor used the previous observation.",
        "In the 175-case matrix, the fix moved HOLD from five ticks after onset to four.",
        "The test measured logical ticks. Frozen picture content is a separate problem.",
    ),
    "cleanup": (
        "Shutdown could lose the original failure",
        "Software regression test",
        "A release failure could obscure the failed read.",
        "Cleanup now preserves the failed read alongside a failed release confirmation.",
        "The supervisor state, register readback and fake-device relay cut have separate records.",
    ),
}

# Home shows the two newest notes in plain words; Corrections keeps the technical record.
HOME_CORRECTIONS = {
    "recorder": (
        *CORRECTIONS["recorder"][:2],
        (
            "The recorder would save demonstrations. The first account left out an interrupted "
            "run when the computer entered its idle state on its own. It also left out other "
            "work on the computer."
        ),
        (
            "The revised account separates that attempt from the selected runs. The original "
            "recorder stayed in place."
        ),
        (
            "The comparison required the computer to enter its idle state on its own. For the "
            "original recorder, the runs assigned to that condition used a forced setting instead."
        ),
    ),
    "shutdown": (
        "An interrupted save could leave data outside the index",
        CORRECTIONS["shutdown"][1],
        (
            "A later interruption could prevent the software from reopening rows already "
            "listed in the index."
        ),
        "Cleanup now keeps the rows that were in the index before the interruption.",
        CORRECTIONS["shutdown"][4],
    ),
}

TRUST = {
    "gate_verdict": (
        "What did this gate conclude?",
        "The gate reports whether its stated test passed.",
    ),
    "evidence_integrity": (
        "Do the checked bytes agree?",
        "The verifier checks whether the supplied records agree.",
    ),
    "authenticity": (
        "Was authorship established?",
        "A local digest check leaves authorship unverified.",
    ),
    "authorization": (
        "Did a person authorize a session?",
        "A human issues permission for a single supervised session. No permission has been issued.",
    ),
    "deployment_permission": (
        "What deployment is permitted?",
        "This evidence grants no deployment permission.",
    ),
    "scope": (
        "Which setting does this cover?",
        "Read each result within its stated simulation or supervised-lab setting.",
    ),
    "authoritative_status": (
        "Is authoritative status defined?",
        "No authoritative standing has been assigned.",
    ),
}

DECISIONS = (
    (
        "Episode admission",
        (
            "Episode admission can return PASS, CONDITIONAL, HOLD or "
            "INVALID_EVIDENCE. Only the latest PASS admits a demonstration to "
            "training."
        ),
    ),
    (
        "Promotion",
        (
            "Promotion is decided before any evaluation rollout. It checks loop "
            "timing, chunk turnaround, the motion envelope, fault-injection results "
            "and shadow-mode divergence."
        ),
    ),
    ("Human authorization", "A person authorizes one session for one task and checkpoint."),
    (
        "Post-session assessment",
        (
            "After a session, a separate assessment decides what was established. It "
            "needs an A/A pilot, which compares the same checkpoint under two labels "
            "to measure variation, and at least 30 rollouts per condition. A later "
            "check determines what the session established."
        ),
    ),
)

PRINCIPLES = (
    ("Model proposes.", "The policy suggests a short sequence of actions."),
    (
        "Environment verifies.",
        "The supervisor checks each action against the virtual cage, joint limits and step limits.",
    ),
    ("Gate decides.", "A fixed rule reads the evidence and returns a verdict."),
    (
        "Trace proves.",
        (
            "The trace lets a reader check what was recorded. It cannot establish who "
            "wrote it or what moved on a real bench."
        ),
    ),
    (
        "Capability is not permission.",
        "A person authorizes one session for a particular task and checkpoint.",
    ),
)

MODES = (
    (
        "Human demonstration",
        "The operator guides the leaders. The recorder saves the demonstration.",
    ),
    ("SHADOW", "The policy predicts actions while the person keeps control."),
    (
        "Supervised autonomy",
        "The supervisor checks the policy’s proposals before issuing any goal.",
    ),
)
STOPS = (
    ("HOLD", "HOLD keeps the current target with torque on."),
    (
        "PARK_THEN_RELEASE",
        (
            "PARK_THEN_RELEASE moves toward the recorded rest pose and releases only "
            "after rest is confirmed."
        ),
    ),
    ("CUT", "CUT removes follower power through an independent relay. It is a hardware action."),
)
KEY = (
    ("Donor follower", "Would pass the replica."),
    ("Receiver follower", "Would take it and turn it in the dock."),
    ("Donor leader", "A person would guide the donor."),
    ("Receiver leader", "A person would guide the receiver."),
    ("Camera views", "One overhead and one on each follower wrist."),
    ("Portafilter replica", "A printed basket with a handle, at most 120 g."),
    ("Dock", "Seat within ±15° of the mark, then turn past it."),
)
