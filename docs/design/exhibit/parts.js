/* The shapes on the site: small robot arms, the basket they pass, and what stands on the planned bench.
   Units are millimetres and the table top is y = -95. They are schematics, not CAD models. stage.js lights them. */
(() => {
  "use strict";
  const { min, max, sin, cos, abs, PI, atan2, hypot } = Math;
  const RAD = PI / 180;
  const TABLE = -95;
  const clamp = (x, low = 0, high = 1) => min(high, max(low, x));
  const mix = (a, b, t) => a + (b - a) * t;
  const norm = (v) => {
    const length = hypot(...v) || 1;
    return v.map((c) => c / length);
  };
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

  /* 4x4 matrices, one column after another. */
  const mat = (x, y, z, at) => [...x, 0, ...y, 0, ...z, 0, ...at, 1];
  const mul = (a, b) =>
    a.map((_, i) => {
      const [c, r] = [i >> 2, i & 3];
      return a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    });
  const chain = (...m) => m.reduce(mul);
  const move = (x, y = 0, z = 0) => mat([1, 0, 0], [0, 1, 0], [0, 0, 1], [x, y, z]);
  const turnX = (a) => mat([1, 0, 0], [0, cos(a), sin(a)], [0, -sin(a), cos(a)], [0, 0, 0]);
  const turnZ = (a) => mat([cos(a), sin(a), 0], [-sin(a), cos(a), 0], [0, 0, 1], [0, 0, 0]);
  const FLAT = turnX(PI / 2); /* Lay an outline down, so its thickness points up. */

  /* Paint: colour in linear light, roughness, and whether it is metal. */
  const lin = (hex) =>
    [16, 8, 0].map((shift) => {
      const c = ((hex >> shift) & 255) / 255;
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
  const paint = (hex, rough, metal = 0) => ({ c: lin(hex), rough, metal });
  const PRINT = paint(0xdfe0da, 0.62);
  const SERVO = paint(0x2b3134, 0.5);
  const HORN = paint(0x3c4346, 0.4);
  const PAD = paint(0x33393b, 0.85);
  const CABLE = paint(0x24292b, 0.6);
  const RED = paint(0xc9301c, 0.34);
  const PAPER = paint(0xf4f1e6, 0.8);
  const STEEL = paint(0xc9c8c2, 0.3, 1);
  const DARK_STEEL = paint(0x82868a, 0.38, 1);

  const arc = (cx, cy, r, from, to, n = 14) =>
    Array.from({ length: n + 1 }, (_, i) => {
      const a = mix(from, to, i / n) * RAD;
      return [cx + r * cos(a), cy + r * sin(a)];
    });

  /* Turn corners [x, y, radius] into arcs. */
  const soften = (points) => {
    const out = [];
    points.forEach((p, i) => {
      if (!p[2]) return out.push([p[0], p[1]]);
      const toward = (q) => {
        const length = hypot(q[0] - p[0], q[1] - p[1]);
        return [(q[0] - p[0]) / length, (q[1] - p[1]) / length, length];
      };
      const u = toward(points[(i + points.length - 1) % points.length]);
      const v = toward(points[(i + 1) % points.length]);
      const half = Math.acos(clamp(u[0] * v[0] + u[1] * v[1], -1, 1)) / 2;
      const cut = min(p[2] / Math.tan(half), u[2] * 0.49, v[2] * 0.49);
      const r = cut * Math.tan(half);
      const [bx, by] = norm([u[0] + v[0], u[1] + v[1]]);
      const [cx, cy] = [p[0] + (bx * r) / sin(half), p[1] + (by * r) / sin(half)];
      const start = atan2(p[1] + u[1] * cut - cy, p[0] + u[0] * cut - cx);
      let end = atan2(p[1] + v[1] * cut - cy, p[0] + v[0] * cut - cx);
      if (end - start > PI) end -= 2 * PI;
      if (start - end > PI) end += 2 * PI;
      const n = max(2, Math.ceil(abs(end - start) / 0.2));
      out.push(...arc(cx, cy, r, start / RAD, end / RAD, n));
    });
    return out.filter((p, i) => {
      const q = out[(i + 1) % out.length];
      return hypot(p[0] - q[0], p[1] - q[1]) > 0.02;
    });
  };
  const box = (x0, x1, y0, y1, r) =>
    soften([
      [x0, y0, r],
      [x1, y0, r],
      [x1, y1, r],
      [x0, y1, r],
    ]);
  const area = (loop) =>
    loop.reduce((sum, a, i) => {
      const b = loop[(i + 1) % loop.length];
      return sum + a[0] * b[1] - b[0] * a[1];
    }, 0);
  const wound = (loop, left) => (area(loop) > 0 === left ? loop : [...loop].reverse());
  const side = (a, b, p) => (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]);

  /* Cut a flat outline into triangles. Each hole is first joined to the outline by a cut that crosses nothing. */
  const triangles = (outline, holes) => {
    let loop = outline;
    const crosses = (a, b, c, d) =>
      a !== c &&
      a !== d &&
      b !== c &&
      b !== d &&
      side(a, b, c) * side(a, b, d) < 0 &&
      side(c, d, a) * side(c, d, b) < 0;
    const right = (hole) => max(...hole.map((p) => p[0]));
    for (const hole of [...holes].sort((a, b) => right(b) - right(a))) {
      const cuts = loop.flatMap((p, i) => hole.map((q, j) => [hypot(p[0] - q[0], p[1] - q[1]), i, j]));
      const [, i, j] = cuts
        .sort((a, b) => a[0] - b[0])
        .find(([, i, j]) =>
          [loop, ...holes].every((l) => l.every((p, k) => !crosses(loop[i], hole[j], p, l[(k + 1) % l.length]))),
        );
      loop = [...loop.slice(0, i + 1), ...hole.slice(j), ...hole.slice(0, j + 1), ...loop.slice(i)];
    }
    const left = [...loop];
    const same = (p, q) => p[0] === q[0] && p[1] === q[1];
    const out = [];
    while (left.length > 2) {
      const ear = left.findIndex((b, i) => {
        const a = left[(i + left.length - 1) % left.length];
        const c = left[(i + 1) % left.length];
        const inside = (p) => side(a, b, p) >= 0 && side(b, c, p) >= 0 && side(c, a, p) >= 0;
        return side(a, b, c) > 1e-9 && !left.some((p) => ![a, b, c].some((q) => same(p, q)) && inside(p));
      });
      const i = max(ear, 0);
      if (ear >= 0) out.push(left[(i + left.length - 1) % left.length], left[i], left[(i + 1) % left.length]);
      left.splice(i, 1);
    }
    return out;
  };

  /* A list of triangles. Each corner has a place, a direction, a colour, a roughness and a share of metal. */
  class Mesh {
    constructor(build) {
      this.corners = [];
      this.at = null;
      build(this);
    }
    put([x, y, z], [i, j, k], { c, rough, metal }) {
      const a = this.at;
      if (a) {
        [x, y, z] = [0, 1, 2].map((r) => a[r] * x + a[4 + r] * y + a[8 + r] * z + a[12 + r]);
        [i, j, k] = [0, 1, 2].map((r) => a[r] * i + a[4 + r] * j + a[8 + r] * k);
      }
      this.corners.push([x, y, z, i, j, k, ...c, rough, metal]);
    }
    quad(points, normals, m) {
      for (const i of [0, 1, 2, 0, 2, 3]) this.put(points[i], normals[i], m);
    }
    within(at, build) {
      const before = this.at;
      this.at = before ? mul(before, at) : at;
      build();
      this.at = before;
    }

    /* A flat part: an outline in x and y, from z0 to z1, with a rounded edge. */
    plate(outline, z0, z1, m, { edge = 1, holes = [] } = {}) {
      const loops = [wound(outline, true), ...holes.map((hole) => wound(hole, false))];
      const inset = (loop, d) =>
        loop.map((p, i) => {
          const a = loop[(i + loop.length - 1) % loop.length];
          const b = loop[(i + 1) % loop.length];
          const n1 = norm([p[1] - a[1], a[0] - p[0]]);
          const n2 = norm([b[1] - p[1], p[0] - b[0]]);
          const k = d / max(0.35, 1 + n1[0] * n2[0] + n1[1] * n2[1]);
          return [p[0] - (n1[0] + n2[0]) * k, p[1] - (n1[1] + n2[1]) * k];
        });
      const STEPS = 3;
      const bend = [0, 1, 2, 3].map((s) => ((s / STEPS) * PI) / 2);
      for (const loop of loops) {
        const count = loop.length;
        const face = loop.map((p, i) => {
          const b = loop[(i + 1) % count];
          return norm([b[1] - p[1], p[0] - b[0]]);
        });
        /* Two edges that nearly line up share a direction, so arcs look round and corners stay sharp. */
        const shared = (e, other) => {
          const [a, b] = [face[e], face[(other + count) % count]];
          return a[0] * b[0] + a[1] * b[1] > 0.8 ? norm([a[0] + b[0], a[1] + b[1]]) : a;
        };
        const ring = (a, z, up) => ({ p: inset(loop, edge * (1 - sin(a))), z, out: sin(a), up });
        const rings = [
          ...bend.map((a) => ring(a, z0 + edge * (1 - cos(a)), -cos(a))),
          ...[...bend].reverse().map((a) => ring(a, z1 - edge * (1 - cos(a)), cos(a))),
        ];
        rings.slice(1).forEach((B, r) => {
          const A = rings[r];
          for (let i = 0; i < count; i++) {
            const j = (i + 1) % count;
            const [ni, nj] = [shared(i, i - 1), shared(i, i + 1)];
            this.quad(
              [
                [...A.p[i], A.z],
                [...A.p[j], A.z],
                [...B.p[j], B.z],
                [...B.p[i], B.z],
              ],
              [
                [ni[0] * A.out, ni[1] * A.out, A.up],
                [nj[0] * A.out, nj[1] * A.out, A.up],
                [nj[0] * B.out, nj[1] * B.out, B.up],
                [ni[0] * B.out, ni[1] * B.out, B.up],
              ],
              m,
            );
          }
        });
      }
      const [top, ...gaps] = loops.map((loop) => inset(loop, edge));
      const flat = triangles(top, gaps);
      for (const p of flat) this.put([...p, z0], [0, 0, -1], m);
      for (const p of flat) this.put([...p, z1], [0, 0, 1], m);
    }

    /* A round part, turned about x, y or z. Each point of the profile is a distance along the axis and a radius. */
    turned(profile, axis, m, sides = 40) {
      const place = (u, r, a) =>
        axis === "x"
          ? [u, r * cos(a), r * sin(a)]
          : axis === "y"
            ? [r * sin(a), u, r * cos(a)]
            : [r * cos(a), r * sin(a), u];
      const face = profile.slice(1).map((p, i) => norm([profile[i][1] - p[1], p[0] - profile[i][0]]));
      const shared = (a, b) => (b && a[0] * b[0] + a[1] * b[1] > 0.75 ? norm([a[0] + b[0], a[1] + b[1]]) : a);
      face.forEach((n, e) => {
        const [p, q] = [profile[e], profile[e + 1]];
        const [np, nq] = [shared(n, face[e - 1]), shared(n, face[e + 1])];
        for (let s = 0; s < sides; s++) {
          const [a, b] = [(s / sides) * 2 * PI, ((s + 1) / sides) * 2 * PI];
          this.quad(
            [place(...p, a), place(...p, b), place(...q, b), place(...q, a)],
            [place(...np, a), place(...np, b), place(...nq, b), place(...nq, a)],
            m,
          );
        }
      });
    }
    disc(x, y, z0, z1, r, m, edge = 0.8) {
      const profile = [
        [z0, 0],
        [z0, r - edge],
        [z0 + edge, r],
        [z1 - edge, r],
        [z1, r - edge],
        [z1, 0],
      ];
      this.within(move(x, y), () => this.turned(profile, "z", m, 36));
    }

    /* A cable: a round tube along a smooth curve through the points. */
    tube(points, r, m) {
      const path = points.slice(1).flatMap((p2, i) => {
        const [p0, p1, p3] = [points[max(0, i - 1)], points[i], points[min(points.length - 1, i + 2)]];
        return Array.from({ length: 10 }, (_, k) => {
          const t = k / 10;
          return [0, 1, 2].map(
            (c) =>
              0.5 *
              (2 * p1[c] +
                (p2[c] - p0[c]) * t +
                (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t * t +
                (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * t ** 3),
          );
        });
      });
      path.push(points[points.length - 1]);
      let up = [0, 0, 1];
      let before;
      path.forEach((p, i) => {
        const [a, b] = [path[max(0, i - 1)], path[min(path.length - 1, i + 1)]];
        const along = norm([b[0] - a[0], b[1] - a[1], b[2] - a[2]]);
        const out = norm(cross(along, up));
        up = norm(cross(out, along));
        const ring = Array.from({ length: 9 }, (_, s) => {
          const turn = (s / 8) * 2 * PI;
          const n = up.map((c, k) => c * cos(turn) + out[k] * sin(turn));
          return { n, p: n.map((c, k) => p[k] + c * r) };
        });
        if (before)
          for (let s = 0; s < 8; s++) {
            const corners = [before[s], before[s + 1], ring[s + 1], ring[s]];
            this.quad(
              corners.map((q) => q.p),
              corners.map((q) => q.n),
              m,
            );
          }
        before = ring;
      });
    }

    /* A screw head on a face that looks along z, or against it when s is -1. */
    screw(x, y, z, r, s = 1) {
      const head = [
        [0, r],
        [r * 0.5, r * 0.92],
        [r * 0.62, r * 0.7],
        [r * 0.62, r * 0.42],
      ];
      const socket = [
        [r * 0.3, r * 0.42],
        [r * 0.3, 0],
      ];
      const facing = (profile) => (s > 0 ? profile : profile.map(([u, w]) => [-u, w]).reverse());
      this.within(move(x, y, z), () => {
        this.turned(facing(head), "z", DARK_STEEL, 14);
        this.turned(facing(socket), "z", SERVO, 6);
      });
    }
  }

  /* Front and back of a part, which lies between them. */
  const both = (build) => [1, -1].forEach(build);
  const layer = (s, near, far) => (s > 0 ? [near, far] : [-far, -near]);

  /* Each hand has its grip at 0, 0 and its fingers along x. The upper jaw is fixed. The lower jaw turns on a hinge. */
  const ROUND_HINGE = [-74, -22];
  const STRAIGHT_HINGE = [-80, -22];
  const cables = (m, points) =>
    [-2.6, 0, 2.6].forEach((d) =>
      m.tube(
        points.map(([x, y, z]) => [x, y, z + d]),
        1.25,
        CABLE,
      ),
    );

  const wrist = (m) => {
    m.turned(
      [
        [-126, 0],
        [-126, 16],
        [-125, 17],
        [-121, 17],
        [-120, 16],
        [-120, 0],
      ],
      "x",
      HORN,
    );
    m.plate(box(-172, -127, -12.5, 12.5, 2), -17, 17, SERVO, { edge: 1.2 });
    const cover = [
      [-168, 12.5, 1],
      [-130, 12.5, 1],
      [-130, 17, 2],
      [-196, 17, 9],
      [-196, 12.5, 3],
    ];
    m.plate(soften(cover), -14, 14, PRINT);
    m.plate(box(-168, -130, -17, -12.5, 1), -14, 14, PRINT);
    m.disc(-190, 0, -17, 17, 11, HORN, 1);
    both((s) => {
      m.disc(-190, 0, ...layer(s, 17, 21), 15, PRINT, 1);
      m.disc(-190, 0, ...layer(s, 21, 23), 8.5, HORN, 0.6);
      for (const [x, y] of arc(-190, 0, 5.6, 45, 315, 3)) m.screw(x, y, 23 * s, 1.5, s);
      m.screw(-190, 0, 23 * s, 2.1, s);
    });
  };

  /* The servo that drives the hinged jaw, and the bracket that holds it. */
  const palm = (m, [x, y]) => {
    m.plate(box(x - 35, x + 10.5, y - 12.5, y + 12.5, 2), -17, 17, SERVO, { edge: 1.2 });
    m.plate(box(x - 40, x - 13, y - 16.5, y - 12.5, 1.5), -15, 15, PRINT);
    const bracket = [
      [-122, -10, 2],
      [x - 35, -10, 1],
      [x - 35, y - 16.5, 2],
      [x - 40, y - 16.5, 4],
      [-122, y - 6, 5],
    ];
    m.plate(soften(bracket), -15, 15, PRINT, { edge: 1.2 });
    both((s) => {
      m.disc(x, y, ...layer(s, 17, 18.6), 10, HORN, 0.5);
      for (const [dx, dy] of [
        [-31, 8.5],
        [-31, -8.5],
        [6.5, 9],
        [-14, 9],
      ])
        m.screw(x + dx, y + dy, 17 * s, 1.5, s);
    });
  };

  /* Two cheeks run back to the hinge on either side of the servo. The finger sits between them. */
  const hinged = (m, [x, y], cheek, finger, slot, pads) => {
    both((s) => {
      m.plate(soften(cheek), ...layer(s, 18.8, 22.6), PRINT, { edge: 0.9 });
      m.disc(x, y, ...layer(s, 22.6, 24), 7.6, HORN, 0.4);
      for (const [sx, sy] of arc(x, y, 10.3, 30, 300, 3)) m.screw(sx, sy, 22.6 * s, 1.5, s);
      m.screw(x, y, 24 * s, 2.4, s);
    });
    m.plate(soften(finger), -11, 11, PRINT, { edge: 1.2, holes: [soften(slot)] });
    for (const pad of pads) m.plate(pad, -10, 10, PAD, { edge: 0.5 });
  };

  /* Rubber pads with teeth: curved for the basket, straight for the handle. */
  const curved = (from, to) => {
    const n = Math.round(abs(to - from) / 5.2);
    const teeth = Array.from({ length: n }, (_, i) => {
      const at = (r, back) => {
        const a = mix(from, to, (n - i - back) / n) * RAD;
        return [r * cos(a), r * sin(a)];
      };
      return [at(36.1, 0.1), at(36.1, 0.62), at(37.4, 0.8)];
    });
    return [...arc(0, 0, 39.6, from, to, 16), ...teeth.flat()];
  };
  const straight = (y, up) => {
    const [x0, x1, n, h] = [-30, 19, 15, 3.3];
    const w = (x1 - x0) / n;
    const teeth = Array.from({ length: n }, (_, i) => {
      const x = x1 - i * w;
      return [
        [x - w * 0.12, y + up * h],
        [x - w * 0.62, y + up * h],
        [x - w * 0.78, y + up * h * 0.55],
      ];
    });
    return [[x0, y], [x1, y], ...teeth.flat()];
  };

  /* The first hand has round fingers for the basket. */
  const roundHand = (m) => {
    palm(m, ROUND_HINGE);
    const body = [
      [-122, -9.5, 2],
      [-58, -9.5, 3],
      [-51, 4, 5],
      [-46, 20, 6],
      [-40, 34, 8],
      [-58, 52, 16],
      [-96, 40, 10],
      [-122, 24, 5],
    ];
    const cutout = [
      [-108, 8, 4],
      [-84, 8, 4],
      [-72, 26, 5],
      [-104, 17, 4],
    ];
    m.plate(soften(body), -17, 17, PRINT, { edge: 1.4, holes: [soften(cutout)] });
    const finger = [
      [-70, 0, 2],
      [-49, 2, 3],
      ...arc(0, 0, 39.6, 164, 76, 20),
      [15.5, 38.4, 2],
      [19, 44.5, 4],
      [14, 52, 5],
      [-13, 60, 16],
      [-58, 54, 18],
      [-76, 38, 6],
    ];
    const slot = [...arc(0, 0, 46.5, 100, 148, 10), [-49, 33, 3], [-46, 44, 6], [-24, 50.5, 8], [-10, 51.5, 3]];
    m.plate(soften(finger), -11, 11, PRINT, { edge: 1.4, holes: [soften(slot)] });
    for (const pad of [curved(84, 108), curved(128, 154)]) m.plate(pad, -10, 10, PAD, { edge: 0.5 });
    both((s) => {
      for (const [x, y] of [
        [-114, 16],
        [-114, -3],
        [-66, -1],
      ])
        m.screw(x, y, 17 * s, 1.7, s);
      m.screw(7, 45.5, 11 * s, 1.5, s);
    });
    cables(m, [
      [-108, -28, 8],
      [-120, -38, 9],
      [-142, -40, 8],
      [-158, -26, 6],
      [-160, -12, 5],
    ]);
  };
  const roundJaw = (m) => {
    const cheek = [
      ...arc(...ROUND_HINGE, 14, 75, 262, 18),
      [-50, -52, 10],
      [-33, -56, 6],
      [-24, -44, 6],
      [-37, -22, 8],
      [-50, -11, 7],
    ];
    const finger = [
      [-50, -11, 6],
      [-58, -30, 6],
      [-52, -52, 14],
      [-13, -60.5, 16],
      [14, -52, 5],
      [19, -44.5, 4],
      [15.5, -38.4, 2],
      ...arc(0, 0, 39.6, 284, 196, 20),
    ];
    const slot = [...arc(0, 0, 46.5, 260, 214, 10), [-46, -36, 4], [-42, -47, 6], [-24, -51, 8], [-10, -51.5, 3]];
    hinged(m, ROUND_HINGE, cheek, finger, slot, [curved(252, 276), curved(206, 232)]);
    both((s) => m.screw(7, -45.5, 11 * s, 1.5, s));
  };

  /* The second hand has straight fingers for the handle. */
  const straightHand = (m) => {
    palm(m, STRAIGHT_HINGE);
    const body = [
      [-122, -9.5, 2],
      [-62, -9.5, 3],
      [-55, 3, 5],
      [-49, 17, 4],
      [-36, 24, 5],
      [-46, 42, 14],
      [-96, 41, 10],
      [-122, 24, 5],
    ];
    const cutout = [
      [-110, 8, 4],
      [-88, 8, 4],
      [-76, 28, 5],
      [-106, 17, 4],
    ];
    m.plate(soften(body), -17, 17, PRINT, { edge: 1.4, holes: [soften(cutout)] });
    const finger = [
      [-60, 16, 2],
      [22, 16, 1.5],
      [27.5, 19, 3],
      [27.5, 25.5, 4],
      [-6, 37, 14],
      [-56, 43, 16],
    ];
    const slot = [
      [-42, 21.5, 2.5],
      [6, 21.5, 2],
      [-9, 30.5, 5],
      [-42, 35.5, 4],
    ];
    m.plate(soften(finger), -11, 11, PRINT, { edge: 1.4, holes: [soften(slot)] });
    m.plate(straight(16.4, -1), -10, 10, PAD, { edge: 0.5 });
    both((s) => {
      for (const [x, y] of [
        [-114, 16],
        [-114, -3],
        [-70, -1],
      ])
        m.screw(x, y, 17 * s, 1.7, s);
      m.screw(19, 21.5, 11 * s, 1.5, s);
    });
    cables(m, [
      [-114, -28, 8],
      [-124, -38, 9],
      [-143, -41, 8],
      [-158, -27, 6],
      [-160, -12, 5],
    ]);
  };
  const straightJaw = (m) => {
    const cheek = [
      ...arc(...STRAIGHT_HINGE, 14, 62, 262, 18),
      [-56, -46, 10],
      [-38, -44, 6],
      [-28, -30, 5],
      [-34, -16, 4],
      [-54, -14, 6],
    ];
    const finger = [
      [-56, -16, 3],
      [-60, -30, 6],
      [-56, -45, 14],
      [-6, -37, 14],
      [27.5, -25.5, 4],
      [27.5, -19, 3],
      [22, -16, 1.5],
    ];
    const slot = [
      [-42, -21.5, 2.5],
      [6, -21.5, 2],
      [-9, -30.5, 5],
      [-42, -36.5, 4],
    ];
    hinged(m, STRAIGHT_HINGE, cheek, finger, slot, [straight(-16.4, 1)]);
    both((s) => m.screw(19, -21.5, 11 * s, 1.5, s));
  };

  /* The links, drawn along x, and the foot. */
  const FORE = 135;
  const UPPER = 116;
  const SHOULDER = -28;
  const forearm = (m) => {
    const outline = [
      ...arc(0, 0, 15, 120, 240, 10),
      [40, -13, 20],
      [FORE - 30, -15, 20],
      ...arc(FORE, 0, 19, 250, 470, 14),
      [FORE - 30, 15, 20],
      [40, 13, 20],
    ];
    const holes = [box(20, 48, -7, 7, 4), box(56, FORE - 24, -8.5, 8.5, 4)];
    m.plate(box(62, 107, -12.5, 12.5, 2), -21, 21, SERVO, { edge: 1.2 });
    m.plate(box(26, 40, -9, 9, 3), -21.4, 21.4, PRINT);
    m.disc(FORE, 0, -21, 21, 13, HORN, 1);
    both((s) => {
      m.plate(soften(outline), ...layer(s, 21.4, 25.4), PRINT, { holes });
      m.disc(FORE, 0, ...layer(s, 25.4, 27.4), 10, HORN, 0.6);
      for (const [x, y] of arc(FORE, 0, 6.6, 0, 270, 3)) m.screw(x, y, 27.4 * s, 1.6, s);
      m.screw(FORE, 0, 27.4 * s, 2.4, s);
    });
    cables(m, [
      [-16, -16, 4],
      [4, -30, 6],
      [30, -30, 7],
      [56, -20, 6],
      [70, -10, 6],
    ]);
  };
  const upperArm = (m) => {
    const outline = [
      ...arc(0, 0, 18, 110, 250, 10),
      [30, -15, 14],
      [UPPER - 26, -14, 14],
      ...arc(UPPER, 0, 17, 250, 470, 14),
      [UPPER - 26, 14, 14],
      [30, 15, 14],
    ];
    m.plate(box(20, 65, -12.5, 12.5, 2), -27.6, 27.6, SERVO, { edge: 1.2 });
    m.plate(box(76, 92, -9, 9, 3), -28, 28, PRINT);
    m.disc(0, 0, -27.6, 27.6, 14, HORN, 1);
    both((s) => {
      m.plate(soften(outline), ...layer(s, 28, 32), PRINT, { holes: [box(26, UPPER - 24, -7.7, 7.7, 4)] });
      m.disc(0, 0, ...layer(s, 32, 34), 11, HORN, 0.6);
      m.screw(0, 0, 34 * s, 2.4, s);
    });
  };
  const foot = (m) => {
    m.within(FLAT, () => {
      m.plate(box(-46, 46, -36, 36, 9), -TABLE - 7, -TABLE, PRINT, { edge: 1.2 });
      m.plate(box(-30, 28, -26, 26, 5), -TABLE - 34, -TABLE - 7, PRINT, { edge: 1.4 });
      m.disc(0, 0, -TABLE - 39, -TABLE - 34, 22, HORN);
      for (const [x, y] of box(-38, 38, -27, 27, 0)) m.disc(x, y, -TABLE - 9.4, -TABLE - 7, 3, DARK_STEEL, 0.5);
    });
    m.plate(box(-22, 24, TABLE + 39, SHOULDER + 13, 3), -26, 26, SERVO, { edge: 1.4 });
  };

  /* The handled basket. It is turned on its side, so its round face looks at the reader. */
  const basket = (m) => {
    const wall = [
      [-13, 30.6],
      [-13, 34.6],
      [-12, 35.8],
      [3, 35.8],
      [4, 34.6],
      [6, 34.6],
      [7, 36],
      [11.6, 36],
      [12.8, 35],
      [12.8, 31.4],
      [13.6, 32],
      [14.5, 31.6],
      [14.7, 30.6],
      [14.2, 29.7],
      [12.6, 29.3],
      [-11, 28.6],
    ];
    const neck = [
      [31, 11.5],
      [36, 9.6],
      [42, 8],
      [48, 7.6],
      [52, 8.4],
      [53, 10.6],
      [57.5, 11],
      [58.4, 10.4],
    ];
    const handle = [
      [58.4, 10],
      [60, 11.2],
      [68, 12.6],
      [80, 13.6],
      [94, 13.8],
      [108, 13.4],
      [122, 13],
      [150, 13],
      [158, 12.8],
      [163, 11.8],
      [166, 10],
    ];
    const cap = [
      [166, 9.6],
      [167.6, 9],
      [168.4, 7.4],
      [168.4, 0],
    ];
    m.turned(wall, "z", STEEL, 84);
    for (const a of [48, -48])
      m.within(turnZ(a * RAD), () => m.plate(box(33.5, 42, -6.5, 6.5, 1.6), 6.6, 11.6, STEEL, { edge: 0.8 }));
    m.turned(neck, "x", STEEL, 44);
    m.turned(handle, "x", RED, 52);
    m.turned(cap, "x", STEEL);
  };
  /* Its floor is a plain disc. The light cuts the holes. */
  const floor = (m) => {
    for (let i = 0; i < 64; i++)
      for (const p of [[0, 0], ...arc(0, 0, 28.8, (i / 64) * 360, ((i + 1) / 64) * 360, 1)])
        m.put([...p, -11], [0, 0, 1], STEEL);
  };

  const BALL = 35;
  const ball = (m) =>
    m.turned(
      arc(0, 0, BALL, 180, 0, 28).map(([u, r]) => [u, max(r, 0)]),
      "y",
      RED,
      56,
    );
  /* A card that the round fingers hold by its top and bottom edges. */
  const CARD = { left: -120, right: 8, top: 36, bottom: -36 };
  const card = (m) => m.plate(box(CARD.left, CARD.right, CARD.bottom, CARD.top, 3), -0.6, 0.6, PAPER, { edge: 0.3 });

  /* On the planned bench: the dock, and the camera that looks straight down. */
  const dock = (m) => {
    m.within(FLAT, () => m.plate(box(-52, 52, -52, 52, 10), -TABLE - 24, -TABLE, SERVO, { edge: 2 }));
    m.within(move(0, TABLE + 24), () =>
      m.turned(
        [
          [0, 44],
          [6, 44],
          [7, 43],
          [7, 38],
          [0, 37],
        ],
        "y",
        STEEL,
        64,
      ),
    );
    m.plate(box(-3, 3, TABLE + 24, TABLE + 26, 0.5), 44, 52, RED, { edge: 0.3 });
  };
  const camera = (m) => {
    m.plate(box(-10, 10, TABLE, 420, 2), -330, -310, SERVO);
    m.within(FLAT, () => m.plate(box(-60, 60, -350, -290, 8), -TABLE - 8, -TABLE, SERVO));
    m.plate(box(-10, 10, 400, 420, 2), -312, 24, SERVO);
    m.plate(box(-34, 34, 372, 402, 5), -22, 22, PRINT, { edge: 2 });
    m.within(move(0, 372), () =>
      m.turned(
        [
          [-16, 0],
          [-16, 13],
          [-14, 15],
          [0, 15],
        ],
        "y",
        HORN,
      ),
    );
  };

  /* One arm, from its foot on the table to its fingers. Two links are solved to put the fingers at `grip`. */
  const HANDS = {
    round: ["roundHand", "roundJaw", ROUND_HINGE],
    straight: ["straightHand", "straightJaw", STRAIGHT_HINGE],
  };
  const arm = ({ foot: [fx, fz], grip: [gx, gy, gz], kind, open = 0, roll = 0, tint }) => {
    const [hand, jaw, [hx, hy]] = HANDS[kind];
    const reach = hypot(gx - fx, gz - fz);
    const along = [(gx - fx) / reach, 0, (gz - fz) / reach];
    const frame = mat(along, [0, 1, 0], cross(along, [0, 1, 0]), [fx, 0, fz]);
    const x = reach - 190;
    const y = gy - SHOULDER;
    const d = clamp(hypot(x, y), 25, UPPER + FORE - 1);
    const lift = atan2(y, x) + Math.acos(clamp((UPPER ** 2 + d * d - FORE ** 2) / (2 * UPPER * d), -1, 1));
    const elbow = atan2(SHOULDER + UPPER * sin(lift) - gy, UPPER * cos(lift) - x);
    const wristAt = mul(frame, move(reach, gy));
    const handAt = mul(wristAt, turnX(roll * RAD));
    return [
      ["foot", frame, tint],
      ["upperArm", chain(frame, move(0, SHOULDER), turnZ(lift)), tint],
      ["forearm", chain(frame, move(x, gy), turnZ(elbow)), tint],
      ["wrist", wristAt, tint],
      [hand, handAt, tint],
      [jaw, chain(handAt, move(hx, hy), turnZ(-open * RAD), move(-hx, -hy)), tint],
    ];
  };
  const GRIP = 142; /* Where the second hand holds the handle, measured from the middle of the basket. */
  const passed = (x = 0, y = 0, turn = 0) => {
    const at = mul(move(x, y), turnZ(turn));
    return [
      ["basket", at],
      ["floor", at],
    ];
  };

  /* How the basket falls, worked out once: a disc and a handle, gravity, two contacts and a little friction. */
  const fallen = (() => {
    const [MIDDLE, SPIN, STEP] = [40, 56 * 56, 1 / 4000];
    const path = [];
    let [x, y, a, vx, vy, w] = [MIDDLE, 0, 0, 0, 0, 0];
    for (let i = 0; i < 1.5 / STEP; i++) {
      vy -= 9810 * STEP;
      x += vx * STEP;
      y += vy * STEP;
      a += w * STEP;
      for (const [along, r] of [
        [-MIDDLE, 36],
        [160 - MIDDLE, 12.6],
      ]) {
        const px = along * cos(a);
        const py = along * sin(a) - r;
        const deep = TABLE - (y + py);
        if (deep <= 0) continue;
        y += deep * 0.4;
        const into = vy + w * px;
        if (into >= 0) continue;
        const push = (-(1 + (into < -120 ? 0.32 : 0)) * into) / (1 + (px * px) / SPIN);
        const rub = clamp(-(vx - w * py) / (1 + (py * py) / SPIN), -0.3 * push, 0.3 * push);
        vy += push;
        vx += rub;
        w += (px * push - py * rub) / SPIN;
      }
      if (i % 20 === 0) path.push([x - MIDDLE * cos(a), y - MIDDLE * sin(a), a]);
    }
    return (seconds) => path[Math.round(clamp(seconds * 200, 0, path.length - 1))];
  })();

  const PARTS = {
    foot,
    upperArm,
    forearm,
    wrist,
    roundHand,
    roundJaw,
    straightHand,
    straightJaw,
    basket,
    floor,
    ball,
    card,
    dock,
    camera,
  };
  const mesh = (name) => new Mesh(PARTS[name]).corners;
  window.Kedalion = {
    ...{ RAD, TABLE, GRIP, BALL, CARD, clamp, mix, norm, dot, cross, mul, move, lin },
    ...{ mesh, arm, passed, fallen },
  };

  /* If site.js never arrives, the still pictures show, as they do without JavaScript. */
  addEventListener("load", () => {
    if (document.documentElement.classList.contains("js")) return;
    for (const still of document.querySelectorAll(".plain")) still.outerHTML = still.textContent;
  });
})();
