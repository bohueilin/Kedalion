"""Openings, headlines, dated notes and definitions for the public site."""

OPENINGS = {
    "index": (
        "When can the first hand let go?",
        "Two robot arms are passing an object. You have one camera and one button. "
        "A personal robotics lab by Bo-Huei Lin, in simulation only so far.",
    ),
    "findings": (
        "What the tests showed",
        "Nine results, including some that went badly. They come from simulation, software "
        "stand-ins and one computer. None comes from a real arm.",
    ),
    "how": (
        "How a handover should go",
        "Six moves. Everything turns on the fifth, when the first hand lets go.",
    ),
    "rig": (
        "The bench, as planned",
        "A person will guide two leader arms. Two follower arms will copy them, and pass the "
        "basket across.",
    ),
    "roadmap": (
        "44 steps to a scored test. Step 1 is next.",
        "Step 1 is a backup, and proof that it restores. Step 11 is the first time a motor is "
        "switched on. Steps 38 to 44 train a model and score it blind. None is done yet.",
    ),
    "corrections": (
        "When I’m wrong, it stays here",
        "Each entry shows what stood before, what replaced it, and what is still open. "
        "The camera check comes first. The rest run from newest to oldest.",
    ),
    "trust": (
        "Check it yourself",
        "Your browser can compare every file on this site with the published list. Some original "
        "reports are private, and for those you are still taking my word.",
    ),
    "inspect": (
        "Replay a decision",
        "Step through a recorded simulation. See what the model asked for, what the check let "
        "through, and where each arm went.",
    ),
    "investors": (
        "Did the robot really do it?",
        "Robot skills are getting easier to show. Knowing whether they worked is still hard. "
        'I’m <span class="whole">Bo-Huei Lin</span>, and my one-person robotics lab, Kedalion, '
        "works on the check. Simulation only so far.",
    ),
    "404": (
        "There’s no page here",
        "The link looked right, but there’s nothing behind it. My lab works on mistakes like that. "
        '<a href="index.html">Start at the beginning</a>.',
    ),
}

FINDINGS = {
    "ball": "My software took a falling ball for a handover",
    "act": "Twelve trained models lost to an arm that stood still",
    "faults": "A frozen camera still looked live",
    "codec": "After video compression, the check refused every clean card",
    "reach": "Both hands could reach the basket with the tips of the jaws. "
    "No\u00a0full route was confirmed.",
    "placement": "{count} of {positions} dock positions passed",
    "recorder": "The original recorder missed starts, and no replacement qualified",
    "shutdown": "An interrupted save could leave a recording unreadable, until the repair",
    "host": "Every answer came back in time",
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
        "In the controlled comparison, late image writes kept the tighter clock "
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
        "Software stand-ins · Shared Mac",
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
        "Software stand-ins · Shared Mac",
        "A tighter control clock still left late image writes.",
        "The follow-up separated timing from storage and kept interrupted captures visible.",
        "The comparison could not isolate the source of the delay.",
    ),
    "camera": (
        "A stopped camera was noticed a tick late",
        "Software stand-ins · Simulated time",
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

# These lead with plain words. The technical record stays under Source and method.
PLAIN_CORRECTIONS = {
    "recorder": (
        "My recorder report left out a run",
        CORRECTIONS["recorder"][1],
        (
            "The recorder would save demonstrations. My first report left out a run that had "
            "been interrupted, and didn’t mention other work the computer was doing."
        ),
        (
            "The new report keeps that run apart from the scored runs. The original recorder "
            "stayed in place."
        ),
        (
            "The comparison required the computer to enter its idle state on its own. For the "
            "original recorder, the runs assigned to that condition used a forced setting instead."
        ),
    ),
    "shutdown": (
        "An interrupted save could leave a recording unreadable",
        CORRECTIONS["shutdown"][1],
        (
            "A later interruption could prevent the software from reopening rows already "
            "listed in the index."
        ),
        "Cleanup now keeps the rows that were in the index before the interruption.",
        CORRECTIONS["shutdown"][4],
    ),
    "camera": (
        "A stopped camera was noticed one step late",
        CORRECTIONS["camera"][1],
        "The check looked at the previous observation instead of the current one.",
        (
            "In the 25 stopped-camera cases, the stop came at four steps instead of five. In the "
            "25 cases with missing frames, it came at once instead of one step late. The other "
            "125 cases didn’t change."
        ),
        (
            "The test counted steps of simulated time. A frozen picture with fresh timestamps is a "
            "separate problem, and it is still unsolved."
        ),
    ),
    "pacing": (
        "The recorder’s clock and its saving needed separate checks",
        CORRECTIONS["pacing"][1],
        "A tighter clock still left pictures being saved late.",
        (
            "A follow-up registered on 7 December checks the clock and the saving separately, and "
            "it keeps interrupted recordings in view."
        ),
        "The comparison couldn’t show where the delay came from.",
    ),
    "cleanup": (
        "A failed shutdown could hide the first fault",
        CORRECTIONS["cleanup"][1],
        "If the motors couldn’t be confirmed released, that error could hide the failed read "
        "that came before it.",
        "The record now keeps both: the failed read, and the release that wasn’t confirmed.",
        "Nothing here shows that a real arm lets go or stops.",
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
        "These files have no official standing.",
    ),
}

DECISIONS = (
    (
        "Before a recording is used",
        (
            "Each recorded demonstration gets one of four answers: pass, conditional, hold or "
            "invalid. Only a current pass lets it into training."
        ),
    ),
    (
        "Before a trained model is tried",
        (
            "Five things are checked: whether the control steps finish in time (with a stand-in "
            "for the model), how fast the model answers, whether its moves stay inside set limits, "
            "what the software does when faults are caused on purpose, and how far its proposals "
            "differ from a person’s moves."
        ),
    ),
    ("Before each session", "A person authorizes one session, for one task and one model."),
    (
        "After a session",
        (
            "A separate assessment decides what was established. It needs a pilot that compares "
            "one model with itself under two labels, to measure how much results vary by chance, "
            "and at least 30 attempts for each condition."
        ),
    ),
)

PRINCIPLES = (
    ("The model suggests.", "It proposes a short run of movements, and nothing more."),
    (
        "The supervisor checks.",
        "It compares each movement with the virtual cage, the joint limits and the step limits.",
    ),
    ("A fixed rule decides.", "It reads the evidence and returns a verdict."),
    (
        "A record is kept.",
        "A reader can check what was recorded. It can’t show who wrote it, or what moved on a real "
        "bench.",
    ),
    (
        "Being able isn’t being allowed.",
        "A person authorizes one session, for one task and one model.",
    ),
)

MODES = (
    (
        "Human demonstration",
        "A person guides the leader arms. The recorder saves the demonstration.",
    ),
    ("Shadow", "The model predicts movements while the person keeps control."),
    (
        "Supervised autonomy",
        "The supervisor checks each of the model’s proposals before it issues any goal.",
    ),
)
STOPS = (
    (
        "hold",
        "Hold",
        "HOLD",
        "The motors stay on, at the last target. The hand keeps its grip. After 60 seconds at "
        "most, the arm parks by itself. After some faults, it waits for a person instead.",
    ),
    (
        "park",
        "Park, then release",
        "PARK_THEN_RELEASE",
        "The arm moves to its recorded rest position, without checking the virtual cage on the "
        "way. The motors go off only once it is there.",
    ),
    (
        "cut",
        "Cut",
        "CUT",
        "A separate switch, a relay, takes power away from the follower arms. The arm can drop, "
        "and so can the basket.",
    ),
)
KEY = (
    ("First follower", "Will pick up the basket and pass it across."),
    ("Second follower", "Will take it, fit it into the dock and turn it."),
    ("First leader", "A person will guide it. The first follower will copy."),
    ("Second leader", "A person will guide it. The second follower will copy."),
    ("Cameras", "One overhead, and one on each follower’s wrist. The wrist cameras are not drawn."),
    (
        "The basket",
        "A printed copy of a portafilter, the handled filter holder of an espresso machine. At "
        "most 120 g.",
    ),
    ("Dock", "The basket goes in within ±15° of the mark, and then turns past it."),
)

# Plain names for the owner's 44 steps. The names used in the lab stay beside them.
STEPS = """Back everything up, and prove it restores
Lock the software versions
Set up the computer for the cameras
Accept the first camera
Name each camera and fix its picture settings
Check video compression and storage
Load the relay controller’s firmware
Identify each adapter
Test the relay that cuts power
Mark the keep-out zone and check the fixture
Switch a motor on for the first time
Check motor firmware, timing and speed
Close week 0 with every part counted
Fix the units of measured speed
Weigh everything the arms will carry
Calibrate the arms
Choose how to measure the hand’s position
Check that both arms can hold the planned weight
Sign off the gripper, then stop changing it
Measure holding load and tip force
Record the rest position
Measure grip current for each object
Choose the motor protection limits
Write the limits, and read them back after a power cycle
Move to a few set poses and compare them with the model
Finish the power measurements
Cut power at full reach over a padded table
Cut the motor bus on purpose, 20 times
Stop the model and control programs on purpose
Record a pilot and review it
Set the admission rules from the pilot
Measure tracking and peak speed
Freeze the speed limits
Record at least 100 accepted demonstrations
Freeze the warning level and the gap between the grippers
Record natural motion and two test profiles
Twenty jogs and twenty chunk trials
Train the model
Pick one trained model and time it
Final shadow session, with a person in control
Time a stand-in, then decide whether the model may run
Freeze the experiment plan
Compare one model with itself, graded blind
Run the scored test, graded blind""".splitlines()
