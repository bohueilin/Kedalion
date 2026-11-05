"""`kedalion exit record|status|energize-check`: write and read exit-criterion records."""

from __future__ import annotations

import argparse
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.gate import energize_refusals, week0_status
from kedalion.exit_criteria import TBD


def _threshold(text: str) -> float | str:
    return TBD if text == TBD else float(text)


def _record(args: argparse.Namespace) -> int:
    root = Path(args.root)
    session = Path(args.session_dir) if args.session_dir else None
    record, path = record_measurement(
        root,
        Path(args.evidence_dir),
        write_to=session,
        criterion=args.criterion,
        threshold=_threshold(args.threshold),
        unit=args.unit,
        label=args.label,
        measured_value=args.measured,
        run_id=args.run_id,
        comparator=args.comparator,
        supervising_human=args.supervising_human,
    )
    print(f"{record.outcome} {path.relative_to(session or root).as_posix()}")
    return 0


def _value(text: str) -> float | str:
    try:
        return float(text)
    except ValueError:
        return text


def _seal(args: argparse.Namespace) -> int:
    values = dict(item.split("=", 1) for item in args.value)
    attachments = {Path(p).name: Path(p) for p in args.attach}
    digest = seal_measurement(
        Path(args.evidence_dir),
        {"measurement.json": {k: _value(v) for k, v in values.items()}},
        attachments,
    )
    print(f"sealed {args.evidence_dir} SHA256SUMS {digest}")
    return 0


def _status(args: argparse.Namespace) -> int:
    closed, rows = week0_status(Path(args.root), Path(args.config) if args.config else None)
    for row in rows:
        print(f"{'x' if row.closed else ' '} {row.criterion} {row.status}")
    print("WEEK0 GATE CLOSED" if closed else "WEEK0 GATE OPEN")
    return 0 if closed else 1


def _energize(args: argparse.Namespace) -> int:
    reasons = energize_refusals(
        Path(args.root),
        args.supervising_human,
        Path(args.session_dir) if args.session_dir else None,
        args.session_id,
    )
    for reason in reasons:
        print(f"REFUSED {reason}")
    if not reasons:
        print("ENERGIZE PRECONDITIONS MET")
    return 2 if reasons else 0


def register(subparsers: argparse._SubParsersAction) -> None:
    exit_parser = subparsers.add_parser("exit", help="exit-criterion evidence records")
    sub = exit_parser.add_subparsers(dest="exit_command", required=True)

    rec = sub.add_parser("record", help="write exit/<criterion>.json (append-only)")
    rec.add_argument("--criterion", required=True)
    rec.add_argument("--threshold", required=True, help="a number or TBD-measure")
    rec.add_argument("--unit", required=True)
    rec.add_argument(
        "--label", required=True, help="label and source, e.g. 'doc-stated Table 8a S2'"
    )
    rec.add_argument("--measured", required=True, type=float)
    rec.add_argument("--comparator", default="record", choices=["<=", ">=", "==", "record"])
    rec.add_argument("--run-id", required=True)
    rec.add_argument("--evidence-dir", required=True)
    rec.add_argument("--supervising-human")
    rec.add_argument("--session-dir", help="write the record under <session-dir>/exit/")
    rec.add_argument("--root", default=".")
    rec.set_defaults(func=_record)

    se = sub.add_parser("seal", help="seal a manual measurement directory")
    se.add_argument("--evidence-dir", required=True)
    se.add_argument("--value", action="append", default=[], help="key=value, repeatable")
    se.add_argument("--attach", action="append", default=[], help="file to copy in, repeatable")
    se.set_defaults(func=_seal)

    st = sub.add_parser("status", help="Week-0 gate checklist")
    st.add_argument("--root", default=".")
    st.add_argument("--config")
    st.set_defaults(func=_status)

    en = sub.add_parser("energize-check", help="refuse unless the e-stop rows pass (rule 4)")
    en.add_argument("--supervising-human", required=True)
    en.add_argument("--session-dir")
    en.add_argument("--session-id")
    en.add_argument("--root", default=".")
    en.set_defaults(func=_energize)
