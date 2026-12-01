# Portable rollout artifact custody

The rollout record now binds its source sidecar, and the chunk log independently binds that
same file. The portable evaluation bundle still requires the original session directory to
replay the proposals, and shutdown/PARK files have no explicit attempt association. The next
increment adds a separately versioned, report-only custody group. It does not change grading,
launch authority, G2/G3 schemas, physical thresholds or legacy bundle interpretation.

## Producer and attempt binding

Record exact successful writer opens/closes outside control ticks. Preserve role, file identity
and completeness for the rollout, chunks, normal PARK, fallback shutdown and transition log.
An existing orphan file must not become this attempt's output simply because its filename
matches. Bind the allocated rollout index, block/order, session and armed-packet digest; attach
the resulting receipt digest to the launcher's resolved attempt for normal returns and
interruptions. Distinguish missing, preexisting, interrupted and completed artifacts. An empty
shutdown file after CUT or bus loss is not evidence that a PARK motion completed.

## Portable copy and independent check

Resolve only declared role paths within the session boundary, read each admitted member once,
check its digest and copy those exact bytes into a per-slot execution directory. Retain the
launcher and attempt identities, source sidecar, chunk log, cleanup files and full transition
log with a versioned index. The existing bundle manifest seals these added files. A standalone
reader checks complete declared coverage, identities, names, roles and digests, then runs the
independent chunk reader against the retained sidecar. Cleanup interpretation remains scoped
to observed records; it does not infer physical release from an empty file or a state label.

Legacy bundles without this optional group remain readable. Once a current index declares a
member, missing or contradictory bytes fail this supplementary verification. Byte custody and
semantic replay provide internal consistency, not authentication of the worker or the rig.

## Acceptance and integration

Test-first cases cover normal and fallback shutdown, CUT, empty bus-loss cleanup, interrupted
workers, legacy absence, swapped slots/roles, orphan and symlink paths, edited bytes, and replay
with the source session unavailable. Evaluation outcomes must stay identical when valid
report-only custody is added. Keep the worker hook after shutdown and preserve sibling
finalizers and the original failure. Review the producer separately from the portable reader,
then run the selected launcher/bundle/driver checks and the full locked suite on a fixed commit.
