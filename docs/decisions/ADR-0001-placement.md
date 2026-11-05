# ADR-0001: Placement in a new, independent repository

Status: accepted
Date: 2026-11-04
Decision: D-10 of design proposal v0.2, approved by the owner with all recommended defaults.

## Context

The lab needs Python `>=3.12,<3.13` for LeRobot 0.6.1, its own Apache-2.0 license, hardware
rules for a supervised bench and its own CI. The candidate homes were: (A) a new repository
inside the umbrella folder chosen in D-10; (B) the same repository at the top level of the
owner's checkout folder; (C) inside Hermes; (D) inside Hephaestus; (E) inside a private
repository or the Origin website monorepo; (F) one monorepo over the umbrella folder.

## Decision

Option A: the new, independent repository `bohueilin/Kedalion`, created private and made
public at the first commit that carries README lines 1-2, the LICENSE and green CI (D-03).

## Reasons (design sections 4.2 and 4.3)

- Hermes' public identity is one sentence, "simulation-only" (its GitHub description and
  README line 4); the first servo write here would make it false. Its interpreter range
  `>=3.11,<3.12` also cannot install LeRobot, which needs `>=3.12`.
- Hephaestus pins `>=3.14,<3.15` and `torch==2.13.0`, has no LICENSE file and is a frozen
  torch.compile lab.
- A private repository cannot carry public evidence, and the Origin monorepo is a website
  whose published history is immutable.
- One git root cannot be public and private at once (F).

## Consequences

- Nothing is imported from Hermes, Hephaestus or Origin; shared rules are copied by
  specification with golden vectors (ADR-0003).
- Committed files carry no local paths, and the umbrella folder's name is never a public
  self-description; `tests/boundary/` enforces both.
- The decision is revisited under the conditions listed in design section 4.4, for example
  if the lab must hold private material.
