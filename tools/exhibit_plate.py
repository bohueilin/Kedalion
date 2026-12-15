"""Original side elevations for the planned bench. Coordinates are illustration units."""

from math import atan2, degrees, hypot

# Canvas, follower, leader, overhead, basket and dock positions for each composition.
VIEWS = {
    "wide": (1200, 464, (300, 367, 1), (68, 367, 0.412), 74, (585, 211), 354),
    "tablet": (704, 328, (195, 250, 0.515), (44, 250, 0.276), 52, (345, 170), 247),
    "phone": (320, 423, (37, 208, 0.41), (39, 373, 0.265), 40, (154, 143), 335),
}
DESCRIPTION = (
    "A person would guide two leader arms, shown separately. The donor and receiver "
    "followers face a portafilter replica. Each follower has a wrist camera. "
    "An overhead camera looks down. The empty dock has a seating mark. This is a plan."
)
JOINTS = ((0, -56, 26), (-55, -190, 22), (65, -272, 21), (165, -177, 16))


def arm(leader, small):
    pieces = [
        '<path d="M-43 0v-10h11v-23l16-15h32l16 15v23h11V0Z" fill="var(--wash)"/>',
        '<path class="detail" d="M-32-10h64M-32-18h64"/>',
    ]
    for (x, y, _), (u, v, _), w in zip(JOINTS[:-1], JOINTS[1:], (39, 35, 29), strict=True):
        length = hypot(u - x, v - y)
        angle = degrees(atan2(v - y, u - x))
        pieces.append(
            f'<g transform="translate({x} {y}) rotate({angle:.2f})">'
            f'<rect y="{-w / 2}" width="{length:.2f}" height="{w}"/>'
        )
        if not leader:
            pieces.append(f'<path class="detail" d="M18 {-w / 2 + 6}H{length - 18:.2f}"/>')
        pieces.append("</g>")
    if leader:
        pieces.append('<path d="M165-185l45 24-8 15-44-24Z" fill="var(--wash)"/>')
    else:
        pieces.append("""<path d="M157-167l36 23h17v-24l-39-20Z" fill="var(--wash)"/>
<path d="M192-170v-9m11 9v-9M183-201h28v22h-28Z"/>
<circle cx="197" cy="-190" r="7" fill="currentColor"/>
<circle cx="199" cy="-192" r="2" stroke="none"/>
<path d="M207-165l16-12h32v9h-26l-12 9h-10Zm0 18 16 12h32v-9h-26l-12-9h-10Z"/>
<path d="M198-168h14v24h-14Z" fill="var(--wash)"/>""")
    for x, y, r in JOINTS:
        pieces.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="var(--wash)"/>')
        if not leader:
            pieces.append(f'<circle class="detail" cx="{x}" cy="{y}" r="{r - 6}"/>')
            pieces.append(f'<circle cx="{x}" cy="{y}" r="3.5" fill="currentColor"/>')
            if not small:
                pieces.append(
                    f'<path class="detail" d="M{x - 3} {y - r + 3}h6M{x - 3} {y + r - 3}h6"/>'
                )
    return "".join(pieces)


def hardware(size):
    width, height, follower, leader, over, (bx, by), dock = VIEWS[size]
    mid = width // 2
    small = size == "phone"
    fx, fy, s = follower
    lx, ly, t = leader
    defs = "".join(
        f'<g id="{size}-{name}">{arm(name == "leader", small)}</g>'
        for name in ("leader", "follower")
    )
    base = f"M0 {fy + 1}H{width}"
    if small:
        base += "M0 374H100M220 374H320"
    else:
        edge = (fx + lx) // 2 + 10
        base += f"M{edge} 82V{fy - 14}M{width - edge} 82V{fy - 14}"
    sides = []
    for x, scale in ((0, 1), (width, -1)):
        sides.append(f"""<g transform="translate({x} 0) scale({scale} 1)">
<use href="#{size}-follower" transform="translate({fx} {fy}) scale({s})"/>
<use class="leader" href="#{size}-leader" transform="translate({lx} {ly}) scale({t})"/>
</g>""")
    camera_scale = max(s, 0.65)
    dock_scale = max(s, 0.6)
    return f"""<svg data-layout="{size}" viewBox="0 0 {width} {height}" aria-hidden="true">
<defs>{defs}</defs><path d="{base}" fill="none" stroke="var(--rule)" stroke-dasharray="3 6"/>
<g stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" fill="var(--paper)">
{"".join(sides)}
<g transform="translate({mid} {over}) scale({camera_scale})">
<path d="M-25-13h50v26h-50Z" fill="var(--wash)"/><path d="M-11 13h22v9h-22Z"/>
<circle r="7"/><circle r="3" fill="currentColor"/>
<path d="M-12 26l-22 31m46-31 22 31" fill="none" stroke="var(--drawing)" stroke-width="1.4"/>
</g>
<g transform="translate({bx} {by}) scale({s})">
<path d="M12-5h24v6H12Z"/><path d="M28-8h25v12H28Z" fill="currentColor"/>
<path d="M-19-7l6 22q13 7 26 0l6-22Z" fill="var(--wash)"/>
<ellipse cy="-8" rx="20" ry="7"/><ellipse cy="-8" rx="15" ry="3" stroke-width="1.25"/>
</g>
<g transform="translate({mid} {dock}) scale({dock_scale})">
<path d="M-47 0v7a47 11 0 0 0 94 0V0" fill="var(--wash)"/>
<ellipse rx="47" ry="12"/><ellipse rx="36" ry="7"/>
<path d="M0-28V-10m-8-17 5 16m11-16-5 16" stroke-width="1.6"/>
</g></g>"""


def labels(size, numbered):
    w, _, (fx, fy, s), (lx, _, _), over, (bx, by), dock = VIEWS[size]
    mid = w // 2
    phone = size == "phone"
    wide = size == "wide"
    text = []

    def mark(x, y, num, label, role=False):
        if numbered:
            r = 12 if phone else 15
            text.append(
                f'<circle cx="{x}" cy="{y}" r="{r}" stroke="currentColor" '
                'fill="var(--paper)" stroke-width="1.5"/>'
            )
            label = num
        font = (
            (13 if phone else 16)
            if numbered
            else (19 if wide else 15 if phone else 16)
            if role
            else (16 if wide else 13 if phone else 14)
        )
        weight = 600 if role else 500
        text.append(
            f'<text x="{x}" y="{y}" text-anchor="middle" dominant-baseline="central" '
            f'font-weight="{weight}" font-size="{font}">{label}</text>'
        )

    def call(x, y, u, v):
        text.append(
            f'<path d="M{x} {y}V{v - 12}L{u} {v}" stroke="var(--drawing)" fill="none" '
            'stroke-width="1.2"/>'
            f'<circle cx="{u}" cy="{v}" r="2.3" fill="var(--drawing)"/>'
        )

    role_y, sub_y, leader_y = (
        (401, 425, 401) if wide else (232, 250, 399) if phone else (278, 298, 278)
    )
    for right in (False, True):

        def pos(x, right=right):
            return w - x if right else x

        x = pos(fx)
        mark(
            x,
            role_y + (10 if phone and numbered else 0),
            2 if right else 1,
            "Receiver" if right else "Donor",
            True,
        )
        if not numbered:
            mark(x, sub_y, 0, "Follower")
        mark(pos(82 if wide else lx), leader_y, 4 if right else 3, "Leader")
        wrist = pos(470 if wide else 265 if not phone else 76)
        y = 72 if wide else 48 if not phone else 69
        if phone:
            wrist = pos(104)
        call(wrist, y + 17, round(pos(fx + 197 * s)), round(fy - 201 * s))
        mark(pos(80) if phone and not numbered else wrist, y, 5, "Wrist camera")
    mark(
        mid, 30 if wide else 14 if phone and numbered else 17 if phone else 18, 5, "Overhead camera"
    )
    mark(bx if numbered else mid, 264 if wide else 174 if phone else 197, 6, "Portafilter replica")
    mark(mid, 411 if wide else 371 if phone else 283, 7, "Dock")
    return "".join(text)


def plate(numbered=False):
    description = DESCRIPTION + (" Parts shown at different scales." if numbered else "")
    caption = (
        "Parts shown at different scales."
        if numbered
        else (
            "A person would guide the two leaders. The followers would copy their movements. "
            "At the dock, the receiver would seat the replica within ±15° of the mark, then "
            "turn it past the mark."
        )
    )
    drawings = "".join(hardware(size) + labels(size, numbered) + "</svg>" for size in VIEWS)
    return (
        '<figure class="plate" aria-labelledby="design-label" '
        f'aria-description="{description}">\n'
        f'<div class="label" id="design-label">Design schematic</div>{drawings}\n'
        f"<figcaption>{caption}</figcaption></figure>"
    )
