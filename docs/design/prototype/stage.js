/* The light on the shapes in parts.js: sky, sun, table, shadows and reflections, in WebGL 2 with no library.
   One hidden canvas draws every picture. Each picture is then copied to its own canvas on the page. */
(() => {
  "use strict";
  const K = window.Kedalion;
  const { RAD, TABLE, mix, norm, dot, cross, lin, mesh } = K;
  const { sin, cos, min, max, round } = Math;

  /* Mix two numbers, or two lists or objects of numbers. */
  const blend = (a, b, t) => {
    if (typeof a === "number") return mix(a, b, t);
    if (Array.isArray(a)) return a.map((v, i) => blend(v, b[i], t));
    return Object.fromEntries(Object.keys(a).map((k) => [k, blend(a[k], b[k], t)]));
  };

  /* Each look is one time of day. At night you see what a camera saw. By day you see what was true.
     shape: glow width, glow height, sky height, sun size. table: gloss, haze, hole pattern, mirror. */
  const light = (hex, strength = 1) => lin(hex).map((c) => c * strength);
  const LOOKS = {
    night: {
      skyTop: light(0x08202a),
      skyMid: light(0x235a65),
      skyLow: light(0x7fb0a6),
      glow: light(0xf0c48a, 0.7),
      halo: light(0, 0),
      key: light(0, 0),
      ambient: light(0x335862, 0.12),
      bounce: light(0x0d2229, 0.2),
      fill: light(0x5c5450, 0.058),
      ground: light(0x1a3a44, 0.35),
      back: light(0x9cc4bd, 0.22),
      shape: [0.3, 0.03, 0.105, 0.02],
      table: [0.8, 0.3, 0.3, 0.9],
      bloom: 0.3,
      dusk: 0.8,
    },
    /* Night with a lamp beside the camera, for things that would be lost in the dark. */
    lamp: {
      skyTop: light(0x06161c),
      skyMid: light(0x123640),
      skyLow: light(0x2f5f66),
      glow: light(0xf0c48a, 0.2),
      halo: light(0, 0),
      key: light(0xffdfae, 2.7),
      ambient: light(0x335862, 0.3),
      bounce: light(0x0d2229, 0.35),
      fill: light(0x5c5450, 0.1),
      ground: light(0x16323b, 0.5),
      back: light(0x9cc4bd, 0.3),
      shape: [0.3, 0.03, 0.105, 0.02],
      table: [0.5, 0.3, 0.3, 0.9],
      bloom: 0.2,
      dusk: 0.35,
    },
    dawn: {
      skyTop: light(0x0a242d),
      skyMid: light(0x3d7577),
      skyLow: light(0xe9d9a6),
      glow: light(0xffd694, 0.8),
      halo: light(0, 0),
      key: light(0, 0),
      ambient: light(0x2a5866, 0.22),
      bounce: light(0x10262d, 0.3),
      fill: light(0x1f4653, 0.07),
      ground: light(0x1a3a44, 0.32),
      back: light(0xe8cfa0, 0.4),
      shape: [0.4, 0.035, 0.062, 0.02],
      table: [0.7, 0.3, 0.3, 0.9],
      bloom: 0.35,
      dusk: 0.72,
    },
    eclipse: {
      skyTop: light(0x0b2630),
      skyMid: light(0x2f6468),
      skyLow: light(0xd9c08a, 0.9),
      glow: light(0xffd89a, 0.8),
      halo: light(0xffe6b8, 2.4),
      key: light(0, 0),
      ambient: light(0x2a5866, 0.24),
      bounce: light(0x10262d, 0.3),
      fill: light(0x2a5866, 0.1),
      ground: light(0x1a3a44, 0.32),
      back: light(0xf0d8a8, 0.45),
      shape: [0.16, 0.04, 0.07, 0.02],
      table: [0.6, 0.3, 0.3, 0.9],
      bloom: 0.3,
      dusk: 0.86,
    },
    day: {
      skyTop: light(0x98c2c9),
      skyMid: light(0xcbdfdc),
      skyLow: light(0xf6ecd4),
      glow: light(0xffe9c0, 0.3),
      halo: light(0xfff4dc, 0.2),
      key: light(0xfff1dc, 2.5),
      ambient: light(0xc0dbe2, 0.6),
      bounce: light(0xc4cfc8, 0.36),
      fill: light(0xc8dade, 0.18),
      ground: light(0xdde9e6, 0.84),
      back: light(0xfff0d0, 0.1),
      shape: [0.7, 0.14, 0.12, 0.012],
      table: [0.2, 0.2, 0.14, 0.6],
      bloom: 0.1,
      dusk: 0,
    },
  };

  const HEAD = `#version 300 es
    precision highp float;
    precision highp int;
    precision highp sampler2DShadow;
  `;
  const HASH = `
    float hash(vec2 p) {
      vec3 q = fract(vec3(p.xyx) * .1031);
      q += dot(q, q.yzx + 33.33);
      return fract((q.x + q.y) * q.z);
    }
  `;
  const LIGHT = `${HASH}
    uniform vec3 eye, sun, skyTop, skyMid, skyLow, glow, halo, key, ambient, bounce, fill, ground, back;
    uniform vec4 shape, table;
    uniform vec2 size;
    uniform float dusk, quiet;
    uniform mat4 toLight;
    uniform sampler2DShadow shadows;
    const float TABLE = ${TABLE}.;

    /* Bright light is squeezed into 0 to 1 while a picture is being made, then opened out again. */
    vec4 pack(vec3 c) { return vec4(sqrt(c / (1. + c)), 1.); }

    vec3 sky(vec3 d, float blur, float bright) {
      float y = max(d.y, 0.);
      float a = 1. - exp(-y / (shape.z * (1. + blur * 5.)));
      vec3 c = a < .5
        ? mix(skyLow, skyMid, smoothstep(0., 1., a * 2.))
        : mix(skyMid, skyTop, smoothstep(0., 1., a * 2. - 1.));
      float away = acos(clamp(dot(normalize(d.xz + 1e-5), normalize(sun.xz + 1e-5)), -1., 1.));
      float wide = sqrt(shape.x * shape.x + blur * blur * .9);
      float high = shape.y + blur * .35;
      c *= 1. - dusk * (1. - smoothstep(-.8, .75, cos(away)));
      c += glow * exp(-away * away / (2. * wide * wide)) * exp(-y / high) * (shape.x * shape.y) / (wide * high);
      float angle = acos(clamp(dot(d, sun), -1., 1.));
      return c + bright * halo * (exp(-angle * 21.) + .1 * exp(-angle * 7.)) / (1. + blur * 6.);
    }

    /* How much sun reaches a point: 16 looks at the shadow map, scattered so its steps don't show. */
    float sunlit(vec3 p, vec3 n, float soft) {
      if (key.r + key.g <= 0.) return 0.;
      vec3 s = (toLight * vec4(p + n * 1.1, 1.)).xyz * .5 + .5;
      if (any(lessThan(s, vec3(.002))) || any(greaterThan(s, vec3(.998)))) return 1.; /* Outside the sun's box. */
      float turn = hash(gl_FragCoord.xy) * 6.2831853, sum = 0.;
      for (int i = 0; i < 16; i++) {
        float r = sqrt((float(i) + .5) / 16.), a = turn + float(i) * 2.399963;
        sum += texture(shadows, vec3(s.xy + r * soft * vec2(cos(a), sin(a)), s.z - .0009));
      }
      return sum / 16.;
    }

    /* The table has a hole every 25 mm, like the planned bench. Far away the holes blur into a tone. */
    vec3 surface(vec3 from, vec3 ray, vec4 mirrored, float lit) {
      float down = max(-ray.y, 1e-4);
      vec3 p = from + ray * ((from.y - TABLE) / down);
      vec2 grid = p.xz / 25. + .5, wide = fwidth(grid);
      float d = length(abs(fract(grid) - .5)), edge = max(fwidth(d), 1e-4);
      float far = clamp(max(wide.x, wide.y) * 2.2 - .6, 0., 1.);
      float holes = mix(smoothstep(.12 + edge, .12 - edge, d), .045, far);
      holes *= table.z * smoothstep(quiet - .11, quiet + .11, gl_FragCoord.y / size.y);
      vec3 c = ground * (ambient + key * max(sun.y, 0.) * lit) * (1. - holes);
      vec3 seen = sky(normalize(vec3(ray.x, down * 1.5 + .004, ray.z)), .04, .12);
      seen = mix(seen, mirrored.rgb, mirrored.a * table.w);
      c = mix(c, seen, table.x * exp(-down * 17.) * (1. - .8 * holes));
      return mix(c, sky(normalize(vec3(ray.x, .001, ray.z)), .1, .3), table.y * exp(-down * 40.));
    }
  `;

  /* One triangle that covers the whole picture. */
  const COVER = `${HEAD}
    out vec2 at;
    void main() {
      at = vec2(gl_VertexID == 1 ? 3. : -1., gl_VertexID == 2 ? 3. : -1.);
      gl_Position = vec4(at, 0., 1.);
    }
  `;
  const BACKDROP = `${HEAD}${LIGHT}
    in vec2 at;
    out vec4 o;
    uniform vec3 forward, across, upward;
    uniform vec2 shift;
    uniform sampler2D mirror;
    void main() {
      vec3 ray = normalize(forward + across * (at.x - shift.x) + upward * (at.y - shift.y));
      float above = smoothstep(-.7, .7, ray.y / max(fwidth(ray.y), 1e-6));
      vec3 c = vec3(0.);
      if (above > 0.) {
        float angle = acos(clamp(dot(ray, sun), -1., 1.));
        c = sky(ray, 0., 1.) + halo * 9. * smoothstep(shape.w * 1.04, shape.w * .96, angle);
      }
      if (above < 1.) {
        vec4 seen = vec4(0.);
        for (int i = -4; i <= 4; i++) {
          vec4 q = texture(mirror, gl_FragCoord.xy / size + vec2(0., float(i) * .0032));
          vec3 e = q.rgb * q.rgb;
          seen += vec4(e / max(1. - e, .002) * q.a, q.a);
        }
        seen = seen.a > 0. ? vec4(seen.rgb / seen.a, seen.a / 9.) : vec4(0.);
        vec3 p = eye + ray * ((eye.y - TABLE) / max(-ray.y, 1e-4));
        c = mix(surface(eye, ray, seen, sunlit(p, vec3(0., 1., 0.), .0035)), c, above);
      }
      o = pack(c);
    }
  `;
  const BODY_PLACE = `${HEAD}
    layout(location = 0) in vec3 point;
    layout(location = 1) in vec3 direction;
    layout(location = 2) in vec4 colour;
    layout(location = 3) in float rough;
    uniform mat4 view, model;
    uniform bool mirrored;
    out vec3 P, N, inside;
    out vec4 paint;
    out float roughness;
    void main() {
      vec4 p = model * vec4(point, 1.);
      P = p.xyz;
      N = mat3(model) * direction;
      inside = point;
      paint = colour;
      roughness = rough;
      if (mirrored) p.y = 2. * ${TABLE}. - p.y;
      gl_Position = view * p;
    }
  `;
  const BODY = `${HEAD}${LIGHT}
    in vec3 P, N, inside;
    in vec4 paint;
    in float roughness;
    out vec4 o;
    uniform bool mirrored, isFloor;
    uniform vec3 tint;
    uniform float pattern;
    uniform int count;
    uniform vec4 holes[56];
    vec3 around(vec3 r, float rough) {
      vec3 high = sky(normalize(vec3(r.x, abs(r.y) + .01, r.z)), rough, .6);
      vec3 low = mix(bounce, high, .3 * exp(-abs(r.y) * 7.));
      return mix(low, high, smoothstep(-.06 - rough * .35, .06 + rough * .35, r.y));
    }
    void main() {
      if (mirrored && P.y < TABLE) discard;
      vec3 n = normalize(N), v = normalize(eye - P);
      if (dot(n, v) < 0.) n = -n;
      vec3 base = paint.rgb * paint.rgb * tint;
      float metal = paint.a, rough = roughness, open = 0., rim = 0., lamp = 0.;
      if (isFloor) {
        /* The basket's floor has a fine pattern of holes that shows what is behind it, or one hole for each test. */
        vec2 p = inside.xy;
        float px = max(length(fwidth(p)) * .72, .001), r = length(p), ring = floor(r / 3.3 + .5);
        if (pattern > .01 && ring < 8.5) {
          float step = 6.2831853 / (ring < .5 ? 1. : 6. * ring), a = floor(atan(p.y, p.x) / step + .5) * step;
          open = smoothstep(pattern + px, pattern - px, length(p - ring * 3.3 * vec2(cos(a), sin(a))));
        }
        for (int i = 0; i < count; i++) {
          vec4 h = holes[i];
          float d = length(p - h.xy);
          if (d > h.z + 1.2) continue;
          float cut = smoothstep(h.z * h.w + px * .5, h.z * h.w - px * .5, d) * step(.02, h.w);
          open = max(open, cut);
          lamp = max(lamp, cut);
          rim = max(rim, smoothstep(.2 + px, .2, abs(d - h.z)) * smoothstep(.3, 1., h.z));
        }
        n = normalize(vec3(-p / max(r, 1.) * .05 * sin(atan(p.y, p.x) * 2. + .6), 1.));
        rough = .42;
        base *= .5;
      }
      float facing = max(dot(n, v), .02), lit = sunlit(P, n, .0016);
      vec3 shine = mix(vec3(.04), base, metal);
      vec3 mirror = shine + (max(vec3(1. - rough), shine) - shine) * pow(1. - facing, 5.);
      float near = mix(.55, 1., smoothstep(0., 70., P.y - TABLE));
      float rear = max(dot(n, normalize(vec3(sun.x, max(sun.y, .06), sun.z))) * .5 + .5, 0.);
      vec3 soft = mix(bounce, ambient, smoothstep(-1., 1., n.y)) + back * rear * rear * rear;
      soft += fill * (.5 + .5 * dot(n, v));
      float a = rough * rough, nh = max(dot(n, normalize(sun + v)), 0.), nl = max(dot(n, sun), 0.);
      float spot = nh * nh * (a * a - 1.) + 1.;
      vec3 c = base * (1. - metal) * (soft * near + key * lit * nl) + around(reflect(-v, n), rough) * mirror * near;
      c += key * lit * nl * a * a / (3.1416 * spot * spot) * mirror * .25 / max(nl * facing, .15) * facing;
      if (isFloor) {
        vec3 behind = -v.y > 0. ? sky(-v, 0., 1.) : surface(eye, -v, vec4(0.), 1.);
        c = mix(c + ambient * rim * 3.4, mix(behind, vec3(1.3, 1.14, .8), lamp), open);
      }
      o = pack(c);
      if (mirrored) o.a = exp(-(P.y - TABLE) / 90.);
    }
  `;
  const SHADOW_PLACE = `${HEAD}
    layout(location = 0) in vec3 point;
    uniform mat4 view, model;
    void main() { gl_Position = view * model * vec4(point, 1.); }
  `;
  const SHADOW = `${HEAD} void main() {}`;

  /* Bright spots spread a little light: shrink the picture step by step, then add the steps back up. */
  const SHRINK = `${HEAD}
    in vec2 at;
    out vec4 o;
    uniform sampler2D from;
    uniform vec2 px;
    uniform bool first;
    vec3 get(float x, float y) {
      vec3 e = texture(from, at * .5 + .5 + vec2(x, y) * px).rgb;
      if (!first) return e;
      e *= e;
      e = e / max(1. - e, .01);
      float m = max(e.r, max(e.g, e.b));
      return e * min(max(m - .85, 0.), 6.) / max(m, .001);
    }
    void main() {
      vec3 c = get(0., 0.) * 4. + get(-1., -1.) + get(1., 1.) + get(1., -1.) + get(-1., 1.);
      o = vec4((c + (get(2., 0.) + get(-2., 0.) + get(0., 2.) + get(0., -2.)) * .5) / 10., 1.);
    }
  `;
  const GROW = `${HEAD}
    in vec2 at;
    out vec4 o;
    uniform sampler2D from;
    uniform vec2 px;
    void main() {
      vec3 c = vec3(0.);
      for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++)
          c += texture(from, at * .5 + .5 + vec2(x, y) * px).rgb * (x == 0 ? 2. : 1.) * (y == 0 ? 2. : 1.);
      o = vec4(c / 16., 1.);
    }
  `;
  /* The finished picture: darker behind the words at night, melting into the page by day, with a fine grain. */
  const FINISH = `${HEAD}${HASH}
    in vec2 at;
    out vec4 o;
    uniform sampler2D from, spread;
    uniform vec4 page;
    uniform vec2 shade;
    uniform float bloom;
    void main() {
      vec2 u = at * .5 + .5;
      vec3 e = texture(from, u).rgb;
      e *= e;
      vec3 c = e / max(1. - e, .002) + texture(spread, u).rgb * bloom;
      c *= (1. - shade.x * smoothstep(.5, .95, u.y)) * (1. - shade.y * smoothstep(.42, .12, u.y));
      c = mix(c, .62 + .38 * (1. - exp(-(c - .62) / .38)), step(.62, c));
      c = mix(c * 12.92, 1.055 * pow(max(c, 0.), vec3(1. / 2.4)) - .055, step(.0031308, c));
      c = mix(c, page.rgb, page.a * smoothstep(.34, .02, u.y));
      o = vec4(c + (hash(gl_FragCoord.xy) + hash(gl_FragCoord.xy + 71.7) - 1.) * .011, 1.);
    }
  `;

  const SHADOW_SIZE = 2048;
  const PAGE = [0xdf, 0xe8, 0xe3].map((c) => c / 255);

  /* Everything that lives on the graphics chip. */
  const open = () => {
    const gl = document.createElement("canvas").getContext("webgl2", { antialias: false, alpha: false });
    if (!gl) return null;
    const program = (...sources) => {
      const p = gl.createProgram();
      sources.forEach((source, i) => {
        const shader = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER);
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        gl.attachShader(p, shader);
      });
      gl.linkProgram(p);
      return p;
    };
    const programs = {
      backdrop: program(COVER, BACKDROP),
      body: program(BODY_PLACE, BODY),
      shadow: program(SHADOW_PLACE, SHADOW),
      shrink: program(COVER, SHRINK),
      grow: program(COVER, GROW),
      finish: program(COVER, FINISH),
    };
    const inputs = new Map();
    for (const p of Object.values(programs)) {
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return null;
      const list = {};
      for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
        const { name, type } = gl.getActiveUniform(p, i);
        list[name.replace("[0]", "")] = { type, where: gl.getUniformLocation(p, name) };
      }
      inputs.set(p, list);
    }
    let unit = 0;
    const sampler = (where, texture) => {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.uniform1i(where, unit++);
    };
    const send = {
      [gl.FLOAT]: (where, v) => gl.uniform1f(where, v),
      [gl.FLOAT_VEC2]: (where, v) => gl.uniform2fv(where, v),
      [gl.FLOAT_VEC3]: (where, v) => gl.uniform3fv(where, v),
      [gl.FLOAT_VEC4]: (where, v) => gl.uniform4fv(where, v),
      [gl.FLOAT_MAT4]: (where, v) => gl.uniformMatrix4fv(where, false, v),
      [gl.INT]: (where, v) => gl.uniform1i(where, v),
      [gl.BOOL]: (where, v) => gl.uniform1i(where, v ? 1 : 0),
      [gl.SAMPLER_2D]: sampler,
      [gl.SAMPLER_2D_SHADOW]: sampler,
    };
    const give = (p, values) => {
      for (const [name, { type, where }] of Object.entries(inputs.get(p)))
        if (name in values) send[type](where, values[name]);
    };
    const use = (name, values) => {
      gl.useProgram(programs[name]);
      unit = 0;
      give(programs[name], values);
      return (more) => give(programs[name], more);
    };

    const texture = (format, w, h, options) => {
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texStorage2D(gl.TEXTURE_2D, 1, format, w, h);
      for (const [k, v] of [
        [gl.TEXTURE_MIN_FILTER, gl.LINEAR],
        [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
        [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE],
        [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
        ...options,
      ])
        gl.texParameteri(gl.TEXTURE_2D, k, v);
      return t;
    };
    const buffer = (format, w, h, samples) => {
      const b = gl.createRenderbuffer();
      gl.bindRenderbuffer(gl.RENDERBUFFER, b);
      gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, format, w, h);
      return b;
    };
    /* Something to draw into. A texture can be read again afterwards. A buffer has smoother edges. */
    const target = (w, h, { colour, depth, samples = 0 }) => {
      const t = { w, h, frame: gl.createFramebuffer(), all: [] };
      gl.bindFramebuffer(gl.FRAMEBUFFER, t.frame);
      if (samples) {
        const b = buffer(colour, w, h, samples);
        gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, b);
        t.all.push(["Renderbuffer", b]);
      } else {
        t.texture = texture(colour, w, h, []);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t.texture, 0);
        t.all.push(["Texture", t.texture]);
      }
      if (depth) {
        const b = buffer(gl.DEPTH_COMPONENT24, w, h, samples);
        gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, b);
        t.all.push(["Renderbuffer", b]);
      }
      t.all.push(["Framebuffer", t.frame]);
      return t;
    };
    const bright = gl.getExtension("EXT_color_buffer_float") ? gl.R11F_G11F_B10F : gl.RGB10_A2;
    const samples = min(4, gl.getParameter(gl.MAX_SAMPLES));
    const sizes = new Map();
    /* The targets for one picture size. The three sizes used last are kept. */
    const targets = (w, h) => {
      const name = `${w} ${h}`;
      const kept = sizes.get(name) || {
        smooth: target(w, h, { colour: gl.RGB10_A2, depth: true, samples }),
        flat: target(w, h, { colour: gl.RGB10_A2 }),
        mirror: target(max(2, w >> 1), max(2, h >> 1), { colour: gl.RGBA8, depth: true }),
        small: [1, 2, 3, 4, 5].map((n) => target(max(2, w >> n), max(2, h >> n), { colour: bright })),
      };
      sizes.delete(name);
      sizes.set(name, kept);
      if (sizes.size > 3) {
        const [oldest, { smooth, flat, mirror, small }] = sizes.entries().next().value;
        for (const t of [smooth, flat, mirror, ...small]) for (const [kind, thing] of t.all) gl["delete" + kind](thing);
        sizes.delete(oldest);
      }
      return kept;
    };
    const shadows = texture(gl.DEPTH_COMPONENT24, SHADOW_SIZE, SHADOW_SIZE, [
      [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE],
      [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL],
    ]);
    const shadowFrame = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFrame);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadows, 0);

    /* A part is sent to the graphics chip once: 24 bytes for place and direction, then five bytes for its paint. */
    const parts = {};
    const part = (name) => {
      if (parts[name]) return parts[name];
      const corners = mesh(name);
      const bytes = new ArrayBuffer(corners.length * 32);
      const numbers = new Float32Array(bytes);
      const small = new Uint8Array(bytes);
      corners.forEach(([x, y, z, i, j, k, r, g, b, rough, metal], n) => {
        numbers.set([x, y, z, i, j, k], n * 8);
        const paint = [Math.sqrt(r), Math.sqrt(g), Math.sqrt(b), metal, rough];
        small.set(
          paint.map((v) => round(v * 255)),
          n * 32 + 24,
        );
      });
      const shape = gl.createVertexArray();
      gl.bindVertexArray(shape);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, bytes, gl.STATIC_DRAW);
      for (const [slot, count, type, from] of [
        [0, 3, gl.FLOAT, 0],
        [1, 3, gl.FLOAT, 12],
        [2, 4, gl.UNSIGNED_BYTE, 24],
        [3, 1, gl.UNSIGNED_BYTE, 28],
      ]) {
        gl.enableVertexAttribArray(slot);
        gl.vertexAttribPointer(slot, count, type, type === gl.UNSIGNED_BYTE, 32, from);
      }
      return (parts[name] = { shape, count: corners.length });
    };
    return { gl, use, targets, part, shadows, shadowFrame, cover: gl.createVertexArray() };
  };

  /* A phone may drop its graphics in the background. The next picture then starts afresh. */
  let chip;
  const start = () => {
    if (chip === undefined) {
      chip = open();
      if (chip) chip.gl.canvas.addEventListener("webglcontextlost", () => (chip = undefined));
    }
    return chip;
  };

  /* The camera looks at a point. yaw walks it round the table, pitch lifts it, and rise lifts it without tilting.
     tall is how many millimetres fit into the picture's height there. cx and cy say where that point lands. */
  const lens = ({ at, yaw = 0, pitch = 0, rise = 0, far = 1000, tall, cx = 0.5, cy = 0.5 }, w, h) => {
    const [a, p] = [yaw * RAD, pitch * RAD];
    const forward = [-sin(a) * cos(p), -sin(p), -cos(a) * cos(p)];
    const right = [cos(a), 0, -sin(a)];
    const up = cross(right, forward);
    const eye = [at[0] - forward[0] * far, at[1] - forward[1] * far + rise, at[2] - forward[2] * far];
    const sy = (2 * far) / tall;
    const sx = (sy * h) / w;
    const toward = at.map((v, i) => v - eye[i]);
    const deep = dot(forward, toward);
    const shift = [2 * cx - 1 - (sx * dot(right, toward)) / deep, 1 - 2 * cy - (sy * dot(up, toward)) / deep];
    const [near, end] = [40, 9000];
    const rows = [
      right.map((v, i) => v * sx + shift[0] * forward[i]),
      up.map((v, i) => v * sy + shift[1] * forward[i]),
      forward.map((v) => (v * (end + near)) / (end - near)),
      forward,
    ];
    const last = rows.map((row, i) => -dot(row, eye) - (i === 2 ? (2 * end * near) / (end - near) : 0));
    return {
      eye,
      forward,
      across: right.map((v) => v / sx),
      upward: up.map((v) => v / sy),
      shift,
      view: [0, 1, 2].flatMap((k) => rows.map((row) => row[k])).concat(last),
    };
  };

  /* The sun sees a box round the middle of the scene, and shadows are kept for that box. */
  const sunlight = (sun, [x, y, z, half]) => {
    const across = norm(cross([0, 1, 0], sun));
    const up = cross(sun, across);
    const rows = [
      across.map((v) => v / half),
      up.map((v) => v / (half * 0.7)),
      sun.map((v) => -v / (half * 1.9)),
      [0, 0, 0],
    ];
    const last = rows.map((row, i) => (i === 3 ? 1 : -dot(row, [x, y, z])));
    return [0, 1, 2].flatMap((k) => rows.map((row) => row[k])).concat(last);
  };

  const WHITE = [1, 1, 1];
  const render = (canvas, scene, W, H) => {
    const { gl, use, targets, part, shadows, shadowFrame, cover } = chip;
    const { look, bodies, camera, holes = [], lit = [66, -20, 0, 470], shade = [0, 0], fade = 0 } = scene;
    const view = lens(camera, W, H);
    const sun = norm(scene.sun.map((v, i) => v - view.eye[i]));
    const toLight = sunlight(sun, lit);
    const { smooth, flat, mirror, small } = targets(W, H);
    const into = (frame, w, h) => {
      gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
      gl.viewport(0, 0, w, h);
    };
    const drawBodies = (give) => {
      for (const [name, model, tint = WHITE] of bodies) {
        const { shape, count } = part(name);
        give({ model, tint, isFloor: name === "floor" });
        gl.bindVertexArray(shape);
        gl.drawArrays(gl.TRIANGLES, 0, count);
      }
    };
    const drawCover = () => {
      gl.bindVertexArray(cover);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    };
    const common = { ...look, ...view, sun, toLight, shadows, size: [W, H], quiet: scene.quiet || -1 };
    const floor = { count: holes.length, holes: holes.flat(), pattern: scene.pattern ?? 0.8 };
    if (!holes.length) delete floor.holes;
    if (gl.canvas.width < W || gl.canvas.height < H) {
      gl.canvas.width = max(gl.canvas.width, W);
      gl.canvas.height = max(gl.canvas.height, H);
    }

    gl.enable(gl.DEPTH_TEST);
    if (look.key[0] > 0) {
      into(shadowFrame, SHADOW_SIZE, SHADOW_SIZE);
      gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.POLYGON_OFFSET_FILL);
      gl.polygonOffset(1.5, 2);
      drawBodies(use("shadow", { view: toLight }));
      gl.disable(gl.POLYGON_OFFSET_FILL);
    }
    into(mirror.frame, mirror.w, mirror.h);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    drawBodies(use("body", { ...common, ...floor, mirrored: true }));

    into(smooth.frame, W, H);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.disable(gl.DEPTH_TEST);
    use("backdrop", { ...common, mirror: mirror.texture });
    drawCover();
    gl.enable(gl.DEPTH_TEST);
    drawBodies(use("body", { ...common, ...floor, mirrored: false }));
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, flat.frame);
    gl.blitFramebuffer(0, 0, W, H, 0, 0, W, H, gl.COLOR_BUFFER_BIT, gl.NEAREST);

    gl.disable(gl.DEPTH_TEST);
    const pass = (name, from, to, values) => {
      into(to.frame, to.w, to.h);
      use(name, { from: from.texture, px: [1 / from.w, 1 / from.h], ...values });
      drawCover();
    };
    [flat, ...small].slice(0, -1).forEach((from, i) => pass("shrink", from, small[i], { first: i === 0 }));
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    for (let i = small.length - 1; i > 0; i--) pass("grow", small[i], small[i - 1], {});
    gl.disable(gl.BLEND);
    const finish = { spread: small[0].texture, page: [...PAGE, fade], shade, bloom: look.bloom };
    pass("finish", flat, { frame: null, w: W, h: H }, finish);

    if (canvas.width !== W || canvas.height !== H) {
      canvas.width = W;
      canvas.height = H;
    }
    canvas.getContext("2d").drawImage(gl.canvas, 0, gl.canvas.height - H, W, H, 0, 0, W, H);
    return view.view;
  };

  /* If frames keep coming slower than about 22 a second, pictures are drawn with fewer pixels, then once more in full.
     After 30 quick frames in a row they get some pixels back, or a slow start would leave them rough for good.
     One late frame moves the pace by 5 ms at most: the computer was busy, and a smaller picture wouldn’t help.
     The time between two frames counts, not between two pictures: a slow hand leaves gaps too. */
  const MOST = 5.2e6;
  let detail = 1;
  let pace = 16;
  let quick = 0;
  let timed;
  let later;
  const rough = new Map();
  const draw = (canvas, scene) => {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (!w || !h || !start()) return null;
    requestAnimationFrame((one) =>
      requestAnimationFrame((two) => {
        if (timed === two) return; /* Two pictures in one frame count once. */
        timed = two;
        pace += max(-5, min(two - one - pace, 5));
        quick = pace < 25 ? quick + 1 : 0;
      }),
    );
    if (pace > 45 && detail > 0.5) {
      detail *= 0.8;
      pace = 16;
    } else if (quick > 30 && detail < 1) {
      detail = min(1, detail / 0.8);
      quick = 0;
    }
    const full = min(window.devicePixelRatio || 1, 2, Math.sqrt(MOST / (w * h)));
    const paint = (scale) => render(canvas, scene, round(w * scale), round(h * scale));
    const view = paint(full * detail);
    if (detail < 1) {
      rough.set(canvas, () => paint(full));
      clearTimeout(later);
      later = setTimeout(() => {
        rough.forEach((again) => start() && again());
        rough.clear();
      }, 200);
    } else rough.delete(canvas); /* Or the older picture still waiting there would cover this one. */
    /* Where a point in the scene lands on the canvas, in CSS pixels. */
    return ([x, y, z]) => {
      const [right, up, deep] = [0, 1, 3].map((r) => view[r] * x + view[4 + r] * y + view[8 + r] * z + view[12 + r]);
      return [((right / deep + 1) / 2) * w, ((1 - up / deep) / 2) * h];
    };
  };

  Object.assign(K, { LOOKS, blend, lens, draw, ready: () => !!start() });
})();
