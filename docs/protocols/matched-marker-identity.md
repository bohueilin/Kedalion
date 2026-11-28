# Can two images identify the assigned target?

A two-color legend recovered the assigned virtual target in all 128 coded stereo cases. Swapping the same physical colors between task roles made the same rule return the wrong object in all 128 cases. Each swapped-role case had exactly the same image bytes as one correctly coded case with the opposite role. The images alone could identify the visible color. The assignment of that color to the intended target depended on a separate experimental contract.

This test used four held-out bimanual starting poses, both donor-motion directions and four previously recorded ticks. Each of the 32 poses supplied two placements for a second 12 mm radius sphere. Both task assignments were tested at every placement. All three algorithms saw the same 384 distinct virtual-camera rasters, with no task-role metadata. Two synchronized 160 × 120 views were required for each decision.

| Visible markers | Decoder | Attempts | Correct | Wrong | Abstain | Mean position error among accepted |
|---|---|---:|---:|---:|---:|---:|
| Identical colors | Pool both colors or select magenta | 128 each | 0 | 64 mixed | 64 | 17.57 mm |
| Identical colors | Require both codes | 128 | 0 | 0 | 128 | — |
| Correct role coding | Pool both colors | 128 | 0 | 64 mixed | 64 | 17.57 mm |
| Correct role coding | Select magenta or require both codes | 128 each | 128 | 0 | 0 | 2.79 mm |
| Swapped role coding | Pool both colors | 128 | 0 | 64 mixed | 64 | 17.57 mm |
| Swapped role coding | Select magenta or require both codes | 128 each | 0 | 128 pure wrong object | 0 | 52.50 mm |

A selection counted as correct only if every selected pixel in both views came from the assigned object and the stereo pair reconstructed. A fused component counted as wrong even if its centroid fell near the intended target. A decoder had to abstain if either view lacked an eligible component. Both per-attempt and per-acceptance error fractions are retained with their denominators.

The two roles in the identical-color condition yielded byte-identical image pairs across all 64 scenes. For an observer given only those pixels, a pure A-or-B choice could be correct for at most one member of a balanced role pair. A separate auditor authenticated the equality of those pairs and of the 128 correctly coded versus swapped-role pairs. It rebuilt depth-tested object masks using a different truth palette, checked the emitted source color at every marker pixel, re-detected components independently and rescored all 1,152 stereo decisions.

The code is a pair of ideal RGB identities. The synthetic camera and clean palette provide no estimate of real marker-reading performance. If a later study needs identity through a handoff, it can test how the task role is bound to a marker and how an incorrect assignment becomes observable.
