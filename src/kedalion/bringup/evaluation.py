"""Blinded evaluation: alias schedule, ARMED entry guards and the Stage A summary.

Design 3.7 / appendix Table 7c: the launcher draws alias -> checkpoint per IC bundle in a seeded,
randomized order and shows the operator only the alias; two aliases interleave ABBA (Table 7b
A/A floor). Table 7d: intervened, fault-terminated and timed-out episodes count as failures.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Slot:
    order: int
    bundle: int
    ic_id: str
    alias: str


def draw_schedule(
    ic_ids: Sequence[str], aliases: Sequence[str], n_per_alias: int, seed: int
) -> list[Slot]:
    """n_per_alias IC bundles; each bundle runs every alias once on the same IC."""
    rng = random.Random(seed)
    ics: list[str] = []
    while len(ics) < n_per_alias:
        block = list(ic_ids)
        rng.shuffle(block)
        ics.extend(block)
    ics = ics[:n_per_alias]
    pair = list(aliases)
    rng.shuffle(pair)
    slots, order = [], 0
    for bundle, ic in enumerate(ics):
        if len(pair) == 2:
            run = pair if bundle % 4 in (0, 3) else pair[::-1]  # A B | B A | B A | A B -> ABBA
        else:
            run = list(pair)
            rng.shuffle(run)
        for alias in run:
            slots.append(Slot(order=order, bundle=bundle, ic_id=ic, alias=alias))
            order += 1
    return slots


def assign_aliases(checkpoint_digests: Sequence[str], seed: int) -> dict[str, str]:
    """alias -> checkpoint digest; identical digests twice give an A/A block."""
    names = [f"alias-{chr(ord('a') + k)}" for k in range(len(checkpoint_digests))]
    shuffled = list(checkpoint_digests)
    random.Random(seed).shuffle(shuffled)
    return dict(zip(names, shuffled, strict=True))
