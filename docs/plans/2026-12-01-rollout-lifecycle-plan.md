# Rollout fault lifecycle and cleanup

The production-component matrix deliberately continues dispatch after HOLD. It therefore
cannot establish the real slot's exit, shutdown/PARK, dataset completion or final archive
behavior. The next check composes the existing slot lifecycle on fake devices rather than
adding another queue implementation.

## Design

Use the real `PolicyFeed`, `GuardedRobot`, `SidecarRobot`, supervisor, `_slot`, session-end
PARK and `_finish`. Keep policy replies, transport, relay contact and dataset as explicit
in-memory fixtures. Use a moving accepted chunk followed by a refused chunk while older
queued actions remain. The slot must leave STREAMING, retain the refused raw proposal and
held issued target, run the existing PARK path, release torque once, issue no later goal,
finalize its dataset and disconnect once. Independently replay the chunk/sidecar pair and
check the launcher's observed sidecar binding where available. This is software behavior;
it does not model physical coast, power circuitry or successful task execution.

## Confirmed cleanup defect and correction

On an already-PARKED fake robot, a `policy.close()` failure currently skips dataset saving,
finalization and disconnect. A save or finalize failure also skips disconnect. The correction
must attempt independent remaining cleanup after each such failure and preserve the primary
error, with later errors attached for diagnosis. It must not disconnect a potentially powered
robot merely because a `finally` block runs. Existing observed torque-off, monitored e-stop
and operator-handling requirements remain prerequisites. If contact confirmation or terminal
handling fails, report it and retain the existing control path; never synthesize a cut.

## Acceptance

Test the complete refusal-to-PARK lifecycle and each close/save/finalize failure with actual
production cleanup. Cover an unresolved powered state and failures in shutdown recording.
The tests must fail before the fix. Run existing driver, session-end, guard, slot-clock and
provenance regressions, followed by the full locked suite at a fixed revision. Keep protected
configuration, closed evidence schemas and hardware prerequisites unchanged. Record the
actual test results and remaining evidence limitations in the implementation notes.
