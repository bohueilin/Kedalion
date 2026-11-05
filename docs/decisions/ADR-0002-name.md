# ADR-0002: The name Kedalion

Status: accepted
Date: 2026-11-04
Decision: D-01 of design proposal v0.2, approved by the owner with all recommended defaults.

## Decision

Repository `bohueilin/Kedalion`, distribution `kedalion-lab`, package and CLI `kedalion`.
The gloss goes on every surface: "Kedalion, the forge-hand Hephaestus lent to the blinded
Orion; Kedalion rode on the giant's shoulders and guided him toward the sunrise: a sighted
guide steering a strong body that cannot see."

## Reasons

- A sighted guide steering a strong body that cannot see is a visuomotor policy on a servo
  arm, and the portfolio invariant in one image. The name ties to Hephaestus by relation
  without reusing a name the portfolio already uses twice.
- On 2026-11-03 the repository name and the PyPI names `kedalion` and `kedalion-lab` were
  free (design section 4.5, doc-stated).

## Costs and collisions (design section 4.5, searches of 2026-11-03)

- Obscurity, so the gloss is mandatory; autocorrect to "cedalion"; the K spelling is
  deliberate (Greek Κηδαλίων, Latin Cedalion).
- A GitHub search found 11 repositories named kedalion, all with 0 stars; two are
  robotic-control repositories and one pairs Kedalion with Hephaestus. PyPI `cedalion` is an
  fNIRS framework. This repository never claims that the name is unique.
- Runner-up Daedalus collides with a funded manufacturing-robotics company in the same hiring
  market; Chiron was rejected for three namesakes inside dexterous manipulation.

## Consequences

Rename only before the first tagged release, while no evidence digest binds the name.
