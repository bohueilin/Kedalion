"""Optional macOS review PNGs from independently pinned, locally sealed results (§2.3)."""

from __future__ import annotations

import argparse
import math
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import sha256_hex, strict_json_loads

FILES = {"joint-map": "joint_map.json", "cage-replay": "cage_replay.json"}
FAMILIES = {
    "calib_range": "Calibration range",
    "model_range": "Model joint range",
    "cage": "Cage envelope",
    "contact": "Modeled contact",
    "gravity_torque": "Gravity torque",
}
COLORS = {
    "measured": "#b54e14",
    "predicted": "#174965",
    "fixed jaw": "#187452",
    "moving jaw": "#7d468f",
    "camera mount": "#7c8591",
}
INK = "#172e3b"
SUBTLE = "#465f6b"
WIDTH = 1200


def _node(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def _text(parent, x, y, value, size=18, color=INK, **attrs):
    item = _node(parent, "text", x=x, y=y, font_size=size, fill=color, **attrs)
    item.text = str(value)


def _canvas(title, subtitle, digest, height):
    chart = ET.Element(
        "svg",
        xmlns="http://www.w3.org/2000/svg",
        width=str(WIDTH),
        height=str(height),
        attrib={"font-family": "Helvetica Neue, Helvetica, sans-serif"},
    )
    _node(chart, "rect", x=0, y=0, width=WIDTH, height=height, fill="#f8faf9")
    _text(chart, 42, 47, "NOT EVIDENCE", 21, "#953d21", font_weight="bold")
    _text(chart, 42, 95, title, 37, font_weight="bold")
    _text(chart, 42, 132, subtitle, 18, SUBTLE)
    _node(chart, "line", x1=42, x2=1154, y1=height - 55, y2=height - 55, stroke="#ccd6d6")
    _text(chart, 42, height - 26, "Source SHA256SUMS   " + digest, 15, SUBTLE)
    return chart


def _sealed(bundle, kind, expected):
    bundle = Path(bundle)
    if bundle.is_symlink() or not bundle.is_dir() or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("supply a sealed directory and independent SHA256SUMS digest")
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError(f"bundle integrity: {problems[0]}")
    sums = (bundle / "SHA256SUMS").read_bytes()
    if sha256_hex(sums) != expected:
        raise ValueError("independent SHA256SUMS digest differs")
    name = FILES[kind]
    path = bundle / name
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing sealed {name}")
    content = path.read_bytes()
    # Bind the exact bytes rendered to the same externally pinned listing, even on a reread.
    if f"{sha256_hex(content)}  {name}".encode() not in sums.splitlines():
        raise ValueError(f"{name} differs from pinned SHA256SUMS")
    return strict_json_loads(content)


def _xyz(value):
    if (
        not isinstance(value, list)
        or len(value) != 3
        or any(type(v) not in (int, float) or not math.isfinite(v) for v in value)
    ):
        raise ValueError("positions must be finite XYZ triples in metres")
    return tuple(v * 1000 for v in value)


def _key_roles():
    return {
        f"{jaw}_jaw_sph_tip{i}": f"{jaw} jaw" for jaw in ("fixed", "moving") for i in (1, 2, 3)
    } | {f"camera_box{b}_corner{i}": "camera mount" for b in (1, 2) for i in range(8)}


def _joint_view(report, digest, pose):
    rows = report["pose_reports"]
    names = [r["name"] for r in rows]
    if (
        not rows
        or len(set(names)) != len(names)
        or any(not isinstance(name, str) for name in names)
    ):
        raise ValueError("pose_reports must include named distinct poses")
    if pose is not None and pose not in names:
        raise ValueError("requested pose is absent")
    chosen = rows if pose is None else [r for r in rows if r["name"] == pose]
    pairs = []
    keypoints = []
    details = []
    roles = _key_roles()
    for r in chosen:
        val = r["validation"]
        residual = r["residual_mm"]
        if (
            type(val) is not bool
            or type(residual) not in (int, float)
            or not math.isfinite(residual)
            or residual < 0
        ):
            raise ValueError("invalid pose class or recorded residual")
        p, m = (_xyz(r[k]) for k in ("predicted_gripper_position_m", "measured_gripper_position_m"))
        pairs.append((p, m))
        if val:
            points = r["cage_keypoints_m"]
            if (
                r.get("cage_keypoints_report_only") is not True
                or set(points) != set(roles) | {"gripperframe"}
                or _xyz(points["gripperframe"]) != p
            ):
                raise ValueError("held-out pose lacks its reported keypoints or gripperframe")
            keypoints.extend((role, _xyz(points[key])) for key, role in roles.items())
        details.append((r["name"], "held-out" if val else "fit", residual))
    height = 784
    chart = _canvas(
        "Joint map · gripperframe positions",
        f"{len(chosen)} of {len(rows)} poses shown   /   arm-base coordinates in millimetres",
        digest,
        height,
    )
    for x, (role, color) in zip((43, 258, 487, 661, 850), COLORS.items(), strict=True):
        _marker(chart, x + 7, 177, role, legend=True)
        label = role + " gripperframe" if role in ("measured", "predicted") else role
        _text(chart, x + 22, 183, label, 16, color)
    _text(
        chart,
        43,
        217,
        "Lines connect gripperframe pairs. Jaw tips and camera mount corners are predicted only.",
        17,
        SUBTLE,
    )
    coords = [point for pair in pairs for point in pair] + [point for _, point in keypoints]
    ranges = [(min(c[i] for c in coords), max(c[i] for c in coords)) for i in range(3)]
    span = max(hi - lo for lo, hi in ranges)
    # If every coordinate is identical, a plotting span is needed only to draw the point.
    span = span * 1.18 if span else 1.0
    center = [(lo + hi) / 2 for lo, hi in ranges]
    y, size = 285, 290
    for n, (i, j) in enumerate([(0, 1), (0, 2), (1, 2)]):
        x = 69 + 385 * n

        def xy(p, i=i, j=j, x=x):
            return x + size * (0.5 + (p[i] - center[i]) / span), y + size * (
                0.5 - (p[j] - center[j]) / span
            )

        axes = "XYZ"
        _text(chart, x, 264, f"{axes[i]} / {axes[j]}", 21, font_weight="bold")
        _node(chart, "rect", x=x, y=y, width=size, height=size, fill="white", stroke="#b6c5c7")
        for f in (0.25, 0.5, 0.75):
            _node(
                chart, "line", x1=x + size * f, x2=x + size * f, y1=y, y2=y + size, stroke="#e5ebeb"
            )
            _node(
                chart, "line", x1=x, x2=x + size, y1=y + size * f, y2=y + size * f, stroke="#e5ebeb"
            )
        for role, pt in keypoints:
            _marker(chart, *xy(pt), role)
        for p, m in pairs:
            xp, yp = xy(p)
            xm, ym = xy(m)
            _node(chart, "line", x1=xp, y1=yp, x2=xm, y2=ym, stroke="#536c73", stroke_width=1.5)
            _marker(chart, xm, ym, "measured")
            _marker(chart, xp, yp, "predicted")
        for f in (0.0, 1.0):
            _text(
                chart,
                x + size * f,
                y + size + 24,
                f"{center[i] + span * (f - 0.5):.1f}",
                14,
                SUBTLE,
                text_anchor="middle",
            )
            _text(
                chart,
                x - 6,
                y + size * f + 4,
                f"{center[j] + span * (0.5 - f):.1f}",
                13,
                SUBTLE,
                text_anchor="end",
            )
    if pose is None:
        fit = [r for r in details if r[1] == "fit"]
        held = [r for r in details if r[1] == "held-out"]
        _text(
            chart,
            43,
            648,
            f"{len(fit)} fit poses   /   {len(held)} held-out poses",
            23,
            font_weight="bold",
        )
        _text(
            chart,
            43,
            686,
            "Largest recorded gripperframe residual: "
            + f"{max(r[2] for r in details):.2f} mm. Use --pose to isolate one measurement.",
            17,
            SUBTLE,
        )
    else:
        name, cls, residual = details[0]
        _text(chart, 43, 648, f"{cls} pose · " + name[:85], 23, font_weight="bold")
        _text(chart, 43, 686, f"Recorded gripperframe residual: {residual} mm", 18, SUBTLE)
    return chart


def _marker(chart, x, y, role, legend=False):
    color = COLORS[role]
    tag = {} if legend else {"data_role": role}
    if role == "measured":
        _node(chart, "circle", cx=x, cy=y, r=7, fill="none", stroke=color, stroke_width=2.5, **tag)
    elif role == "predicted":
        _node(
            chart,
            "path",
            d=f"M {x - 5} {y} h 10 M {x} {y - 5} v 10",
            stroke=color,
            stroke_width=2.5,
            **tag,
        )
    elif role == "camera mount":
        _node(chart, "rect", x=x - 2, y=y - 2, width=4, height=4, fill=color, **tag)
    else:
        _node(chart, "circle", cx=x, cy=y, r=3.6, fill=color, **tag)


def _count(v):
    if type(v) is not int or v < 0:
        raise ValueError("expected a nonnegative frame or episode count")
    return v


def _replay_view(report, digest):
    if report["scope"] != "SIMULATION_ONLY":
        raise ValueError("expected a SIMULATION_ONLY replay")
    totals = Counter()
    counts = Counter()
    episodes = report["episodes"]
    for item in episodes:
        record = item["report"]
        n, k = (_count(record[key]) for key in ("n_frames", "k_violating"))
        c = {family: _count(value) for family, value in record["frames_by_family"].items()}
        if (
            record["scope"] != "SIMULATION_ONLY"
            or k > n
            or set(c) - FAMILIES.keys()
            or max(c.values(), default=0) > k
            or sum(c.values()) < k
        ):
            raise ValueError("inconsistent episode replay scope, family or counts")
        totals.update(
            n_episodes=1,
            k_episodes_violating=int(k > 0),
            n_frames=n,
            m_frames_violating=k,
            k_episodes_contact_or_range=int(
                any(c.get(f) for f in ("contact", "calib_range", "model_range"))
            ),
            frames_below_cage_threshold=c.get("cage", 0),
            frames_over_gravity_torque=c.get("gravity_torque", 0),
        )
        counts.update(c)
    fields = (
        "n_episodes",
        "k_episodes_violating",
        "n_frames",
        "m_frames_violating",
        "k_episodes_contact_or_range",
        "frames_below_cage_threshold",
        "frames_over_gravity_torque",
    )
    if any(_count(report["summary"][key]) != totals[key] for key in fields):
        raise ValueError("episode counts differ from replay summary")
    n = totals["n_frames"]
    chart = _canvas(
        "Cage replay · violation families",
        "SIMULATION ONLY   /   recorded configuration and kinematic replay",
        digest,
        714,
    )
    _text(chart, 42, 200, f"{totals['m_frames_violating']} / {n} frames", 32, font_weight="bold")
    _text(
        chart,
        585,
        200,
        f"{totals['k_episodes_violating']} / {totals['n_episodes']} episodes",
        32,
        font_weight="bold",
    )
    _text(chart, 42, 232, "with at least one recorded violation", 17, SUBTLE)
    _text(chart, 585, 232, "with at least one violating frame", 17, SUBTLE)
    _text(chart, 42, 288, "Distinct violating frames per family", 21, font_weight="bold")
    for i, (family, label) in enumerate(FAMILIES.items()):
        y = 318 + i * 51
        value = counts[family]
        group = _node(chart, "g", data_family=family, data_frames=value)
        _text(group, 42, y + 17, label, 18)
        _node(group, "rect", x=300, y=y, width=688, height=19, fill="#e2e9e8")
        if value:
            _node(group, "rect", x=300, y=y, width=688 * value / n, height=19, fill="#277165")
        _text(group, 1020, y + 17, f"{value} / {n}", 18)
    _text(
        chart,
        42,
        618,
        "Families can overlap. The denominator of each bar is all replayed frames.",
        17,
        SUBTLE,
    )
    return chart


def review_svg(kind, bundle, sha256sums, *, pose=None):
    if kind not in FILES:
        raise ValueError("unknown review kind")
    if kind == "cage-replay" and pose is not None:
        raise ValueError("--pose applies to joint-map")
    source = _sealed(bundle, kind, sha256sums)
    chart = (
        _joint_view(source, sha256sums, pose)
        if kind == "joint-map"
        else _replay_view(source, sha256sums)
    )
    return ET.tostring(chart, encoding="utf-8", xml_declaration=True)


def _rasterize(src, png):
    if sys.platform != "darwin" or not Path("/usr/bin/sips").is_file():
        raise ValueError("PNG rendering requires macOS /usr/bin/sips")
    subprocess.run(
        ["/usr/bin/sips", "-s", "format", "png", str(src), "--out", str(png)],
        check=True,
        capture_output=True,
    )


def write_review(kind, bundle, sha256sums, root, name, *, pose=None):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.png", name):
        raise ValueError("use a PNG basename in sandbox/")
    sandbox = Path(root).resolve() / "sandbox"
    target = sandbox / name
    if (
        sandbox.is_symlink()
        or target.is_relative_to(Path(bundle).resolve())
        or (sandbox / "SHA256SUMS").exists()
        or (sandbox / "manifest.json").exists()
    ):
        raise ValueError("sandbox must be separate from evidence and must not redirect")
    if target.is_symlink() or target.exists():
        raise FileExistsError(name)
    svg = review_svg(kind, bundle, sha256sums, pose=pose)
    sandbox.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix=".review-", dir=sandbox) as staging:
        src = Path(staging) / "chart.svg"
        png = Path(staging) / "chart.png"
        src.write_bytes(svg)
        _rasterize(src, png)
        with png.open("rb") as stream:
            if stream.read(16) != b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR":
                raise ValueError("renderer did not produce a PNG")
        os.link(png, target)
    return target


def main(argv=None):
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("kind", choices=FILES)
    args.add_argument("--bundle", required=True, type=Path)
    args.add_argument("--sha256sums", required=True)
    args.add_argument("--name", required=True)
    args.add_argument("--pose")
    v = args.parse_args(argv)
    root = Path.cwd()
    try:
        if not (root / "src/kedalion/sim/review_png.py").is_file():
            raise ValueError("run from the Kedalion repository root")
        print(write_review(v.kind, v.bundle, v.sha256sums, root, v.name, pose=v.pose))
        return 0
    except (
        KeyError,
        TypeError,
        AttributeError,
        ValueError,
        OSError,
        subprocess.CalledProcessError,
    ) as e:
        print(f"cannot render review: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
