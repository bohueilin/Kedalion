"""Nearest-neighbor response classification and exact observational-ambiguity accounting."""

from collections import defaultdict

import numpy as np


def _cases(rows):
    ids = [r["case"] for r in rows]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("missing or repeated labeled case")
    values = np.asarray([r["x"] for r in rows], dtype=float)
    if values.ndim != 2 or values.shape[1] == 0 or not np.isfinite(values).all():
        raise ValueError("incomplete case features")
    return ids, values


def fit_predict(train, test, labels):
    """The only labels supplied are those of the explicitly disjoint training cases."""
    ids, x = _cases(train)
    held, q = _cases(test)
    if set(ids) & set(held) or {r["geometry"] for r in train} & {r["geometry"] for r in test}:
        raise ValueError("training and held-out cases or geometry overlap")
    if set(labels) != set(ids) or set(labels.values()) != {0, 1}:
        raise ValueError("need exactly the training labels and both response classes")
    if x.shape[1] != q.shape[1]:
        raise ValueError("representations differ across folds")
    y = np.array([labels[k] for k in ids])
    mean = x.mean(axis=0)
    scale = x.std(axis=0)
    # A mathematically constant coordinate can acquire variance through summation rounding.
    scale[(scale == 0) | (x.max(axis=0) == x.min(axis=0))] = 1
    normalized = (x - mean) / scale
    majority = int(2 * y.sum() > len(y))
    known = defaultdict(set)
    for r, v in zip(train, y, strict=True):
        known[r["signature"]].add(int(v))
    answers = []
    for r, inputs in zip(test, q, strict=True):
        distances = np.linalg.norm(normalized - (inputs - mean) / scale, axis=1)
        d0 = float(distances[y == 0].min())
        d1 = float(distances[y == 1].min())
        forced = majority if d0 == d1 else int(d1 < d0)
        votes = known.get(r["signature"], set())
        answers.append(
            dict(
                case=r["case"],
                distance_other=d0,
                distance_intended=d1,
                nearest_intended=sorted(
                    ids[i] for i in np.flatnonzero((y == 1) & (distances == d1))
                ),
                nearest_other=sorted(ids[i] for i in np.flatnonzero((y == 0) & (distances == d0))),
                forced=forced,
                majority=majority,
                strict_nearest=forced if d0 != d1 else None,
                exact_support=next(iter(votes)) if len(votes) == 1 else None,
                signature_seen_in_training=bool(votes),
                margin=abs(d0 - d1) / (d0 + d1) if d0 + d1 else 0.0,
            )
        )
    return {
        "mean": mean.tolist(),
        "scale": scale.tolist(),
        "training": ids,
        "majority": majority,
        "rows": answers,
    }


def metrics(truth, decisions):
    if len(truth) != len(decisions) or not all(t in (0, 1) for t in truth):
        raise ValueError("predictions and binary labels do not align")
    confusion = {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
    for t, p in zip(truth, decisions, strict=True):
        if p is None:
            continue
        if p not in (0, 1):
            raise ValueError("unknown binary decision")
        key = {(0, 0): "tn", (0, 1): "fp", (1, 1): "tp", (1, 0): "fn"}[t, p]
        confusion[key] += 1
    n = len(truth)
    accepted = sum(confusion.values())
    errors = confusion["fp"] + confusion["fn"]
    return dict(
        cases=n,
        accepted=accepted,
        coverage=accepted / n if n else None,
        errors=errors,
        selective_error=errors / accepted if accepted else None,
        confusion=confusion,
    )


def margin_curve(rows):
    thresholds = [None, *sorted({r["margin"] for r in rows}, reverse=True)]
    curve = []
    for threshold in thresholds:
        selected = [
            r["forced"] if threshold is not None and r["margin"] >= threshold else None
            for r in rows
        ]
        curve.append(
            {"margin_threshold": threshold, **metrics([r["truth"] for r in rows], selected)}
        )
    return curve


def equivalence_bound(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["fold"], r["signature"]].append(r)
    errors = pure = pos = neg = 0
    atoms = []
    for (fold, signature), group in sorted(groups.items()):
        n1 = sum(r["truth"] for r in group)
        n0 = len(group) - n1
        if n1 and n0:
            errors += min(n1, n0)
            pos += n1
            neg += n0
        else:
            pure += len(group)
        atoms.append(
            dict(
                fold=fold,
                signature=signature,
                intended=n1,
                other=n0,
                cases=sorted(r["case"] for r in group),
            )
        )
    return dict(
        cases=len(rows),
        mandatory_errors_full_coverage=errors,
        pure_cases=pure,
        ambiguous_by_label={"intended": pos, "other": neg},
        atoms=atoms,
    )
