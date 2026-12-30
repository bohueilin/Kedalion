/* What moves on the site. Every page reads without this file. The pictures are schematics, never results. */
(() => {
  "use strict";
  /* The drawings need both other scripts. If either is missing, the still pictures show instead. */
  const K = window.Kedalion?.ready ? window.Kedalion : { ready: () => false };
  const { LOOKS, GRIP, TABLE, BALL, CARD, RAD, clamp, mix, blend, mul, move, arm, passed, fallen, lens, draw } = K;
  const find = (selector) => document.querySelector(selector);
  document.documentElement.classList.add("js"); /* Until then the controls stay hidden. */
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const low = matchMedia("(max-height: 31em)"); /* Too low to pin a picture, as on a phone held sideways. */
  /* Words above or below a picture, as on a phone. The stylesheet has the same limit. */
  const stacked = matchMedia("(max-width: 47.5em), (max-width: 62.5em) and (orientation: portrait)");
  const ease = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2);
  const percent = (t) => `${Math.round(100 * t)} percent`;
  /* Where a camera slider stands, in words. */
  const between = (t, from, to) => (t < 0.05 ? from : t > 0.95 ? to : `${percent(t)} of the way round`);
  const part = (t, a, b) => clamp((t - a) / (b - a));

  /* Run step(0 to 1) for ms, painting each frame. With reduced motion, go straight to the end. */
  const player = (paint) => {
    let frame = 0;
    const stop = () => {
      cancelAnimationFrame(frame);
      frame = 0;
    };
    const play = (ms, step, done = () => {}) => {
      stop();
      const from = performance.now();
      const tick = (now) => {
        const t = calm ? 1 : clamp((now - from) / ms);
        frame = t < 1 && requestAnimationFrame(tick); /* First, so that a new run started in paint() can cancel it. */
        step(t);
        paint();
        if (t === 1) done();
      };
      if (calm) tick();
      else frame = requestAnimationFrame(tick);
    };
    return { play, stop, playing: () => frame > 0 };
  };

  /* Paint when a picture first comes near the screen, then whenever its size or the words beside it change. */
  const show = (canvas, paint, ...words) =>
    new IntersectionObserver(
      (entries, near) => {
        /* A slow browser reports several changes at once. The last one holds. */
        if (!entries.at(-1).isIntersecting) return;
        near.disconnect();
        const sizes = new ResizeObserver(paint);
        for (const element of [canvas, ...words]) sizes.observe(element);
      },
      { rootMargin: "60% 0px" },
    ).observe(canvas);

  /* Paint while the reader scrolls past a section or turns the phone. */
  const follow = (section, paint) => {
    let queued = false;
    const wake = () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => {
        queued = false;
        const { top, bottom } = section.getBoundingClientRect();
        if (top < innerHeight && bottom > 0) paint();
      });
    };
    for (const event of ["scroll", "resize"]) addEventListener(event, wake, { passive: true });
  };

  /* The light, from night at 0 through first light to day at 1. The sun climbs with it. */
  const hour = (t) => ({
    look: t < 0.5 ? blend(LOOKS.night, LOOKS.dawn, t * 2) : blend(LOOKS.dawn, LOOKS.day, t * 2 - 1),
    sun: blend([-560, -190, -300], [-9000, 6200, 7000], t ** 3),
  });
  const FIRST = { foot: [-330, 0], kind: "round" };
  const SECOND = { foot: [474, -46], kind: "straight" };
  /* How much height a picture shows, in millimetres, so that at least this much fits across and up. */
  const fit = (canvas, across, up) => Math.max(up, (across * canvas.clientHeight) / canvas.clientWidth);

  /* The header takes the colours of the section under it. Over a picture that stands still it is clear. */
  const bar = find(".top");
  const sections = [...document.querySelectorAll("main > *, footer")];
  const settle = () => {
    const edge = bar.offsetHeight + 2;
    const under = sections.find((section) => {
      const { top, bottom } = section.getBoundingClientRect();
      return top <= edge && edge < bottom;
    });
    const still = under?.querySelector(".pin") || (under === sections[0] && under);
    bar.classList.toggle("day", !under?.matches(".scene:not(.day), footer"));
    bar.classList.toggle("moved", !still || Math.abs(still.getBoundingClientRect().top) > 8);
  };
  addEventListener("scroll", settle, { passive: true });
  addEventListener("resize", settle);
  addEventListener("load", settle); /* Safari can run this file before the page has its layout. */
  settle();
  /* The words turn dark once dark letters read better than light ones over the picture. */
  const daylight = (section, on) => {
    if (section.classList.contains("day") === on) return;
    section.classList.toggle("day", on);
    settle();
  };

  /* The opening of the home page. In the first round the second hand is behind the handle. In the second it holds on.
     From the front, a hand further away covers the same spot if it is larger in proportion. So both rounds start
     from one picture, drawn from the same numbers, and the hand's true place matters once the camera moves. */
  const call = (canvas) => {
    const hero = canvas.closest("section");
    const [say, foot] = [hero.querySelector(".say"), hero.querySelector(".foot")];
    const [go, deck, turn, view] = ["#go", "#deck", "#turn", "#view"].map(find);
    const first = deck.innerHTML;
    const BEHIND = 96;
    const s = { view: 0, day: 0, open: 0, back: 0, close: 14, time: -1 };
    let held = false;
    let pressed = false;
    let busy = false;
    const tell = (words) => {
      if (deck.innerHTML !== words) deck.innerHTML = words;
    };
    const paint = () => {
      const [top, bottom] = [say.offsetTop + say.offsetHeight, foot.offsetTop];
      /* The camera steps back until this much of the scene stands between the words. */
      const room = (size) => (size * canvas.clientHeight) / (bottom - top);
      const front = {
        at: [68, 0, 0],
        yaw: 0,
        rise: -70,
        far: 1100,
        tall: Math.max(fit(canvas, 300, 400), room(170)),
        cy: (top + bottom - 36) / 2 / canvas.clientHeight /* Once dropped, the basket lies just above the words. */,
      };
      const side = { ...front, at: [84, 2, -34], yaw: 47, rise: 44, tall: Math.max(front.tall * 1.06, room(238)) };
      const { eye } = lens(front, canvas.clientWidth, canvas.clientHeight);
      const k = 1 + BEHIND / front.far;
      const behind = [k, 0, 0, 0, 0, k, 0, 0, 0, 0, k, 0, ...eye.map((v) => v * (1 - k)), 1];
      const second = arm({ ...SECOND, grip: [GRIP, 0, 0], open: s.close });
      const [x, y, angle] = s.time < 0 ? [0, 0, 0] : fallen(s.time);
      daylight(hero, s.day > 0.7);
      /* Around that moment small words can't be read in either colour. They fade out and come back. */
      for (const words of foot.querySelectorAll("p")) words.style.opacity = clamp(Math.abs(s.day - 0.7) * 5);
      draw(canvas, {
        ...hour(s.day),
        camera: blend(front, side, s.view),
        shade: [0.35 * (1 - s.day), 0.55 * (1 - s.day)],
        quiet: 0.3,
        fade: part(s.day, 0.5, 1),
        bodies: [
          ...arm({ ...FIRST, grip: [-26 * s.open - 70 * s.back, 5 * s.open, 0], open: 34 * s.open }),
          ...(held || s.view === 0 ? second : second.map(([name, at]) => [name, mul(behind, at)])),
          ...passed(x, y, angle),
        ],
      });
      view.setAttribute("aria-valuetext", between(s.view, "From the front", "From the side"));
      const seen = held
        ? "The second hand holds the handle."
        : "The second hand has closed on the air behind the handle.";
      const after = s.time < 0 ? "" : " The basket lies on the table.";
      canvas.setAttribute(
        "aria-label",
        s.view < 0.5 && !s.open
          ? "Drawing, seen from the front. The first robot hand holds a metal basket with a red handle. The second hand looks as if it has closed on the handle."
          : `Drawing, seen from the ${s.view < 0.5 ? "front" : "side"}. ${seen}${after}`,
      );
    };
    const { play, playing } = player(paint);
    const sky = player(paint);
    /* The second hand closes, or seems to. */
    const ready = () => {
      Object.assign(s, { view: 0, day: 0, open: 0, back: 0, close: 14, time: -1 });
      turn.hidden = true;
      go.textContent = "Let go";
      play(1100, (t) => (s.close = 14 * (1 - ease(t))));
    };
    const release = () => {
      busy = pressed = true;
      sky.stop();
      deck.ariaLive = "polite"; /* Only now, or scrolling past would interrupt a screen reader. */
      go.setAttribute("aria-disabled", "true");
      const from = { ...s };
      play(
        3600,
        (t) => {
          s.close = 0;
          s.open = ease(part(t, 0, 0.12));
          s.view = mix(from.view, 1, ease(part(t, 0.2, 0.75)));
          s.day = mix(from.day, 1, ease(part(t, 0.16, 0.62)));
          view.value = s.view;
          if (held) s.back = ease(part(t, 0.4, 0.95));
          else s.time = Math.max(0, t - 0.07) * 1.3; /* The fall is shown at about a third of its speed. */
        },
        () => {
          busy = false;
          go.removeAttribute("aria-disabled");
          go.textContent = held ? "Start again" : "Try once more";
          turn.hidden = false;
          tell(
            held
              ? 'This time it held. The picture was the same both times, so it couldn’t tell you when to let go. Kedalion works on the check that can. <a href="#plan">Software was fooled too</a>'
              : "The second hand never had it. It had closed on the air behind the handle. From the front, that looks just like a grip.",
          );
        },
      );
    };
    go.addEventListener("click", () => {
      if (busy) return;
      if (turn.hidden) {
        release();
        return;
      }
      held = !held;
      tell(held ? "Same camera. Same picture. Same button." : first);
      ready();
    });
    view.addEventListener("input", () => {
      s.view = +view.value;
      paint();
    });
    /* A reader who scrolls on without pressing sees the same thing: the camera walks round as they go.
       Half-way, day breaks in its own time. If scrolling did that too, they could stop where no words can be read. */
    let lit = false;
    follow(hero, () => {
      if (pressed) return;
      const walked = -hero.getBoundingClientRect().top / (hero.offsetHeight - canvas.clientHeight);
      const t = low.matches ? 0 : part(walked, 0.05, 0.8); /* Turning a phone sideways goes back to the start. */
      s.view = calm ? Math.round(t) : ease(t);
      const past = s.view > 0.5;
      if (lit !== past) {
        lit = past;
        const from = s.day;
        sky.play(900, (t) => {
          s.day = mix(from, +past, ease(t));
          tell(
            s.day > 0.7
              ? "The second hand was never touching it. It had closed on the air behind the handle. From the front, that looks just like a grip."
              : first,
          );
        });
      }
      if (!sky.playing() && !playing()) paint(); /* The second hand may still be closing. */
    });
    ready();
    show(canvas, paint, say, foot);
  };

  /* The falling ball. Scrolling moves it. The order of the ticks is schematic, not timed. */
  const [HIGH, LOW, REST] = [168, 40, TABLE + BALL];
  const twoHands = (y, open) => [
    ...arm({ foot: [330, -80], grip: [0, HIGH, 0], kind: "round", roll: 90, open }),
    ...arm({ foot: [318, 96], grip: [0, LOW, 0], kind: "round", roll: 90, open: 9 }),
    ["ball", move(0, y)],
  ];
  const fall = (canvas) => {
    const section = canvas.closest("section");
    const say = section.querySelector(".say");
    const signs = [...find("#signs").children];
    let [lit, day] = [false, 0];
    const paint = () => {
      const box = section.getBoundingClientRect();
      const t = calm || low.matches ? 1 : clamp(-box.top / (box.height - canvas.clientHeight));
      /* The first hand lets go. The second only slows the ball. Then the ball drops to the table. */
      const y =
        HIGH -
        (HIGH - LOW - 26) * part(t, 0.14, 0.36) ** 1.8 -
        56 * part(t, 0.36, 0.54) -
        (LOW - 30 - REST) * part(t, 0.54, 0.66) ** 1.8;
      const upright = stacked.matches;
      const [height, room] = [canvas.clientHeight, say.offsetTop - 64]; /* On a phone, from the header to the words */
      /* Once the ball has come to rest, day breaks in its own time, as in the opening. */
      const rested = t > 0.76;
      if (lit !== rested) {
        lit = rested;
        const from = day;
        sky.play(900, (u) => (day = mix(from, +rested, ease(u))));
      }
      daylight(section, day > 0.28);
      const to = draw(canvas, {
        look: blend(LOOKS.lamp, LOOKS.day, day),
        sun: [-9000, 5200, 4400],
        camera: {
          at: [10, 42, 0],
          yaw: -20,
          pitch: 13 /* Looking down enough to keep the horizon out of the picture */,
          far: 1100,
          tall: fit(canvas, 290, upright ? (330 * height) / room : 400),
          cx: upright ? 0.56 : 0.7,
          cy: upright ? (64 + 0.52 * room) / height : 0.52,
        },
        quiet: upright ? 0.4 : 0,
        bodies: twoHands(y, 32 * ease(part(t, 0.06, 0.16))),
      });
      if (!to) return;
      const spots = [
        [-58, HIGH, 0],
        [-58, LOW, 0],
        [-52, REST + 18, 0],
        [-52, REST - 20, 0],
      ];
      const places = spots.map(to);
      const margin = parseFloat(getComputedStyle(say).paddingLeft);
      const edge = Math.max(
        margin + Math.max(...signs.map((sign) => sign.offsetWidth)),
        Math.min(...places.map(([x]) => x)),
      );
      let free = 0;
      signs.forEach((sign, i) => {
        const top = Math.max(free, places[i][1] - sign.offsetHeight / 2);
        free = top + sign.offsetHeight + 6;
        sign.style.transform = `translate(${edge - sign.offsetWidth}px,${top}px)`;
        sign.classList.toggle("on", y < [HIGH + 1, LOW + 4, REST + 6, REST + 0.5][i]);
      });
    };
    const sky = player(paint);
    follow(section, () => sky.playing() || paint());
    show(canvas, paint, say);
  };

  /* The count. The factory pattern in the basket's floor closes, and one hole opens for each trial.
     Two of them let light through. Which two means nothing. How many is the finding. */
  const count = (canvas) => {
    const section = canvas.closest("section");
    const HOLES = [
      [8, 8.1],
      [16, 15.7],
      [24, 23.3],
    ].flatMap(([n, r]) =>
      Array.from({ length: n }, (_, i) => [
        r * Math.cos((i + 0.5) * (360 / n) * RAD),
        r * Math.sin((i + 0.5) * (360 / n) * RAD),
      ]),
    );
    const lit = new Set([12, 37]);
    let [counted, done] = [false, 0];
    const paint = () => {
      const t = calm ? 1 : clamp(1 - section.getBoundingClientRect().top / innerHeight);
      const upright = stacked.matches;
      /* The holes change in their own time. If scrolling changed them, a reader could stop at an empty basket. */
      const near = t > 0.5;
      if (counted !== near) {
        counted = near;
        const from = done;
        change.play(1400, (u) => (done = mix(from, +near, u)));
      }
      const grow = ease(part(done, 0.35, 1));
      draw(canvas, {
        look: LOOKS.eclipse,
        sun: [0, -14, 0],
        camera: {
          at: [0, 0, 0],
          yaw: mix(16, 5, ease(t)),
          rise: -42,
          far: 560,
          tall: fit(canvas, 88, upright ? 170 : 150),
          cx: upright ? 0.5 : 0.68,
          cy: upright ? (0.5 * canvas.clientWidth + 44) / canvas.clientHeight : 0.47,
        },
        quiet: 0.4,
        shade: [0.2, 0.4],
        pattern: 0.8 * (1 - ease(part(done, 0, 0.45))),
        holes: grow ? HOLES.map(([x, y], i) => [x, y, 2.3 * grow, lit.has(i) ? grow : 0]) : [],
        bodies: passed(),
      });
    };
    const change = player(paint);
    follow(section, () => change.playing() || paint());
    show(canvas, paint);
  };

  /* Two cameras. My software reads only their clocks, so the reader sees only the clocks until they answer. */
  const feeds = (box) => {
    const section = box.closest("section");
    const cameras = [...box.children];
    const [ask, pause] = ["#ask", "#pause"].map(find);
    const frozen = calm || Math.random() < 0.5 ? 0 : 1;
    let seconds = 0;
    let told = false;
    let wanted = !calm;
    let running = false;
    let before = 0;
    let left = Infinity;
    const paint = () =>
      cameras.forEach((camera, i) => {
        const live = i !== frozen;
        const now = 7.4 + seconds;
        const minute = String(4 + Math.floor(now / 60)).padStart(2, "0");
        camera.querySelector(".clock").textContent = `12:${minute}:${(now % 60).toFixed(3).padStart(6, "0")}`;
        if (!told) return;
        const x = live ? 34 * Math.sin(seconds / 1.2) : 12;
        draw(camera.firstElementChild, {
          look: live ? LOOKS.day : LOOKS.lamp,
          sun: [-9000, 6200, 7000],
          camera: { at: [-34, -4, 0], yaw: -24, rise: 60, far: 900, tall: 250 },
          bodies: [...arm({ ...FIRST, grip: [x, 0, 0] }), ...passed(x)],
        });
      });
    const tick = (now) => {
      if (!running) return;
      const gone = Math.min((now - before) / 1000, 0.1); /* A sleeping tab must not make the clocks jump. */
      before = now;
      seconds += gone;
      left -= gone;
      paint();
      if (left > 0) requestAnimationFrame(tick);
      else {
        wanted = false;
        run(false);
      }
    };
    const run = (on) => {
      if (on && !running) {
        before = performance.now();
        requestAnimationFrame(tick);
      }
      running = on;
      pause.textContent = on ? "Pause" : "Play";
    };
    const tell = () => {
      told = true;
      left = 6; /* Then everything stands still, unless the reader presses Play. */
      run((wanted = !calm)); /* Even after a pause, or neither clock would show that it kept going. */
      section.classList.add("told");
      cameras.forEach((camera, i) => {
        const state = i === frozen ? "Frozen" : "Live";
        camera.classList.toggle("live", i !== frozen);
        camera.querySelector(".mark").textContent = state;
        camera.setAttribute("aria-label", `${i ? "Second" : "First"} camera. ${state}.`);
      });
      paint();
    };
    cameras.forEach((camera, i) =>
      camera.addEventListener("click", () => {
        if (told) return;
        tell();
        ask.textContent =
          i === frozen
            ? "Yes, though the clocks couldn’t have told you. That picture stopped, and its clock kept going."
            : "That one is live. The other picture stopped, and its clock kept going.";
      }),
    );
    pause.addEventListener("click", () => {
      left = Infinity;
      wanted = !running;
      run(wanted);
    });
    new IntersectionObserver((entries) => run(entries.at(-1).isIntersecting && wanted)).observe(box);
    if (calm) {
      pause.hidden = true;
      tell();
      ask.textContent = "The first picture has frozen. In the test, its clock kept running.";
    }
    show(cameras[0].firstElementChild, paint);
  };

  /* Six moves on one slider. */
  const moves = (canvas) => {
    const [time, button, deck] = ["#time", "#play", ".deck"].map(find);
    const items = [...find("#moves").children];
    const paint = () => {
      const t = +time.value;
      const p = (from) => ease(clamp(t - from));
      const upright = canvas.clientWidth < canvas.clientHeight * 1.2;
      const [height, top] = [canvas.clientHeight, deck.offsetTop + deck.offsetHeight];
      const [x, y] = [-84 * (1 - p(0)), 36 * (1 - p(0))];
      const away = 1 - p(1);
      draw(canvas, {
        ...hour(1),
        camera: {
          at: [upright ? 66 : 50, 0, 0],
          yaw: 22,
          rise: 62,
          far: 1050,
          /* The arms stand in the room under the words. */
          tall: fit(canvas, 330, (300 * height) / (height - top)),
          cy: (top + (height - top) * 0.42) / height,
        },
        fade: 1,
        bodies: [
          ...arm({ ...FIRST, grip: [x - 96 * p(5), y + 12 * p(5), 0], open: 34 * p(4) }),
          ...arm({ ...SECOND, grip: [GRIP + 150 * away, 18 * away, 0], open: 14 * (1 - p(2)) }),
          ...passed(x, y),
        ],
      });
      const now = Math.max(0, Math.ceil(t - 0.001) - 1);
      items.forEach((item, i) => {
        item.classList.toggle("now", i === now);
        item.ariaCurrent = i === now ? "step" : null;
      });
      const [name, about] = [...items[now].children].map((words) => words.textContent);
      time.setAttribute("aria-valuetext", `Move ${now + 1} of 6, ${name}, ${percent(t - now)}`);
      canvas.setAttribute("aria-label", `Drawing of two robot hands and a handled basket. ${name}. ${about}`);
    };
    const { play, stop } = player(paint);
    const rest = () => {
      button.textContent = calm ? "Next move" : "Play";
      button.dataset.on = "";
    };
    const go = (to) => {
      stop();
      rest();
      time.value = to;
      paint();
    };
    button.addEventListener("click", () => {
      const from = +time.value > 5.98 ? 0 : +time.value;
      if (calm) go(Math.floor(from) + 1);
      else if (button.dataset.on) go(time.value);
      else {
        button.textContent = "Pause";
        button.dataset.on = "1";
        play((6 - from) * 1500, (t) => (time.value = mix(from, 6, t)), rest);
      }
    });
    for (const event of ["pointerdown", "input"]) time.addEventListener(event, () => go(time.value));
    rest();
    show(canvas, paint, deck);
  };

  /* The planned bench, from the overhead camera's view round to the side. */
  const bench = (canvas) => {
    const view = find("#view");
    const section = canvas.closest("section");
    const [say, foot] = [section.querySelector(".say"), section.querySelector(".foot")];
    const labels = [...find("#labels").children];
    const LEADER = [0.42, 0.52, 0.56];
    const SPOTS = [
      [-330, 36, 0],
      [474, 36, -46],
      [-450, 10, -250],
      [590, 90, -250],
      [60, 402, 0],
      [0, 38, 0],
      [214, TABLE + 30, 150],
    ];
    const paint = () => {
      const v = +view.value;
      const upright = canvas.clientWidth < canvas.clientHeight;
      const above = v < 0.2; /* The camera itself would hide its own view. */
      /* From above, the picture keeps clear of the heading. From the side it stands next to the heading. */
      const height = canvas.clientHeight;
      const heading = say.offsetTop + say.offsetHeight;
      const under = stacked.matches ? heading : heading + 52; /* Here the labels stand above the arms. */
      const beside = stacked.matches ? heading : Math.max(64, heading - 0.3 * height);
      const top = mix(under, beside, part(v, 0, 0.5));
      const room = foot.offsetTop - top;
      const back = 190 * Math.sin(Math.PI * clamp(v / 0.8)); /* Half-way, the camera post would reach the menu. */
      const to = draw(canvas, {
        ...hour(1),
        /* From above, the sun shines along the arms, so no shadow falls on the heading. */
        sun: blend([-9000, 4900, 0], [-9000, 6200, 7000], part(v, 0, 0.6)),
        lit: [70, 0, 0, 900],
        camera: {
          at: [upright ? 70 : 40, mix(0, 90, v), mix(-40, -60, v)],
          yaw: mix(0, -26, v),
          pitch: mix(90, 11, v),
          far: 2400,
          tall: fit(canvas, 1240, ((mix(520, 725, v) + back) * height) / room),
          cy: (top + room * mix(0.5, 0.63, v)) / height,
        },
        bodies: [
          ...arm({ ...FIRST, grip: [0, 0, 0] }),
          ...arm({ ...SECOND, grip: [GRIP, 0, 0] }),
          ...passed(),
          ["dock", move(214, 0, 150)],
          ...arm({ foot: [-450, -250], grip: [-170, 6, -250], kind: "straight", tint: LEADER }),
          ...arm({ foot: [590, -250], grip: [310, 6, -250], kind: "straight", tint: LEADER }),
          ...(above ? [] : [["camera", move(60, 0)]]),
        ],
      });
      view.setAttribute("aria-valuetext", between(v, "From above", "From the side"));
      if (to)
        labels.forEach((label, i) => {
          const [x, y] = to(SPOTS[i]);
          label.style.transform = `translate(${x}px,${y}px)`;
          label.hidden = i === 4 && above;
          label.classList.toggle("left", x > canvas.clientWidth - 200); /* Its name would run off the page. */
        });
    };
    const { play, stop } = player(paint);
    for (const event of ["pointerdown", "input"])
      view.addEventListener(event, () => {
        stop();
        paint();
      });
    show(canvas, paint, say, foot);
    new IntersectionObserver(
      (entries, watch) => {
        if (!entries.at(-1).isIntersecting) return;
        watch.disconnect();
        setTimeout(() => {
          if (view.value === "0") play(3000, (t) => (view.value = 0.8 * ease(t)));
        }, 1100);
      },
      { rootMargin: "-40% 0px" },
    ).observe(canvas);
  };

  /* Still pictures, by the name in data-draw. */
  const PICTURES = {
    /* Sunlight through the basket's floor. */
    holes: (canvas, upright) => ({
      look: LOOKS.eclipse,
      sun: [4, 6, 0],
      camera: {
        at: [0, 0, 0],
        yaw: 14,
        rise: upright ? -49 : -44,
        far: 560,
        tall: fit(canvas, 100, 128),
        cx: upright ? 0.5 : 0.72,
        cy: upright ? 0.76 : 0.56,
      },
      shade: [0.7, 0.2],
      bodies: passed(),
    }),
    /* An arm folded at first light, with nothing switched on. */
    rest: (canvas, upright) => ({
      ...hour(0.5),
      camera: {
        at: [upright ? 110 : 180, -20, 0],
        yaw: 14,
        rise: 6,
        far: 1500,
        tall: fit(canvas, 460, 430),
        cx: upright ? 0.5 : 0.77,
        cy: 0.72,
      },
      shade: [0.3, 0],
      bodies: [
        ...arm({ foot: [440, 0], kind: "straight", grip: [218, -58, 0] }),
        ...passed(20, ...fallen(1.45).slice(1)),
      ],
    }),
    /* After the drop, seen from behind, so that the arm comes in from the right. */
    dropped: (canvas, upright) => ({
      ...hour(1),
      sun: [9000, 6200, -7000],
      camera: {
        at: [-40, -16, 0],
        yaw: 156,
        rise: 80,
        far: 1100,
        tall: fit(canvas, 330, 360),
        cx: upright ? 0.58 : 0.85,
        cy: upright ? 0.72 : 0.62,
      },
      bodies: [...arm({ ...FIRST, grip: [-34, 24, 0], open: 34 }), ...passed(...fallen(1.45))],
    }),
    /* A close look at the second hand. */
    close: (canvas, upright) => ({
      ...hour(0.42),
      camera: {
        at: [140, -4, 0],
        yaw: 24,
        rise: 30,
        far: 620,
        tall: upright ? fit(canvas, 290, 190) : fit(canvas, 460, 225),
        cx: upright ? 0.66 : 0.89,
        cy: upright ? 0.76 : 0.56,
      },
      shade: [0.35, 0.3],
      bodies: [...arm({ ...SECOND, grip: [GRIP, 0, 0] }), ...passed()],
    }),
    /* The same at night, for a longer heading, so the basket stands further right. */
    lamp: (canvas, upright) => {
      const scene = PICTURES.close(canvas, upright);
      if (!upright) scene.camera.cx = 0.93;
      return { ...scene, look: LOOKS.lamp, sun: [-9000, 5200, 4400], shade: [0, 0] };
    },
    /* The same hand, closed on nothing. */
    empty: (canvas, upright) => {
      const scene = PICTURES.close(canvas, upright);
      if (!upright) scene.camera.cx = 0.72;
      return { ...scene, bodies: arm({ ...SECOND, grip: [GRIP, 0, 0] }) };
    },
    /* The ball as it leaves the second hand. */
    slip: (canvas, upright) => ({
      look: LOOKS.lamp,
      sun: [-9000, 5200, 4400],
      camera: {
        at: [70, 74, 0],
        yaw: -20,
        pitch: 13,
        far: 1100,
        tall: fit(canvas, 330, 290),
        cx: upright ? 0.45 : 0.62,
      },
      bodies: twoHands(LOW - 42, 32),
    }),
    /* The story of the name: a small arm on a giant's shoulder, at first light, in the room under the footer's words. */
    giant: (canvas, upright) => {
      const height = canvas.clientHeight;
      const shoulder = [0.45, 0, 0, 0, 0, 0.45, 0, 0, 0, 0, 0.45, 0, -159.5, 146.75, 0, 1];
      const rider = arm({ ...FIRST, grip: [-60, 100, 0] });
      return {
        look: LOOKS.dawn,
        sun: [700, -60, -2500],
        camera: {
          at: [upright ? -83 : -60, 40, 0],
          far: 1500,
          tall: (upright ? 1.68 : 0.95) * height,
          cy: 1 - (upright ? 170 : 215) / height,
        },
        bodies: [...arm({ ...FIRST, grip: [0, 0, 0] }), ...rider.map(([name, at]) => [name, mul(shoulder, at)])],
      };
    },
    hold: (canvas) => stopped(canvas, { grip: [40, 10, 0] }, passed(40, 10)),
    park: (canvas) => stopped(canvas, { grip: [-96, -46, 0], open: 12 }, []),
    cut: (canvas) => {
      const slack = { grip: [-84, -56, 0], open: 20, tint: [0.4, 0.46, 0.5] };
      return stopped(canvas, slack, passed(46, ...fallen(1.45).slice(1)));
    },
  };
  const stopped = (canvas, pose, thing) => ({
    ...hour(1),
    camera: { at: [-65, -6, 0], yaw: 20, rise: 60, far: 1200, tall: fit(canvas, 640, 330), cy: 0.56 },
    bodies: [...arm({ ...FIRST, ...pose }), ...thing],
  });
  const picture = (canvas) => show(canvas, () => draw(canvas, PICTURES[canvas.dataset.draw](canvas, stacked.matches)));

  /* Every page ends with a hand that holds out a card. It lets go when the reader reaches for the card. */
  const offer = (canvas) => {
    const card = find("#card");
    let out = calm ? 1 : 0;
    let open = 0;
    const paint = () => {
      const upright = stacked.matches;
      const x = 190 * (1 - out);
      const to = draw(canvas, {
        ...hour(1),
        camera: {
          at: [CARD.left, 0, 0],
          rise: 26,
          far: 1000,
          /* The card is about 280 pixels wide under the words and at least 320 beside them, so that its words fit. */
          tall: upright ? 150 : fit(canvas, Math.min(400, (128 * canvas.clientWidth) / 320), 270),
          cx: upright ? 0.045 : 0.54,
          cy: upright ? 0.5 : 0.45,
        },
        fade: 1,
        bodies: [
          ...arm({ foot: [330, -30], kind: "round", grip: [x + 26 * open, 5 * open, 0], open: 34 * open }),
          ["card", move(x), [0.26, 0.017, 0.008]],
        ],
      });
      if (!to) return;
      const [left, top] = to([CARD.left + x, CARD.top, 0]);
      const [right, bottom] = to([CARD.right + x, CARD.bottom, 0]);
      card.style.cssText = `transform:translate(${left}px,${top}px);width:${right - left}px;height:${bottom - top}px`;
      /* Enlarged words can reach below the picture. What follows then starts 20 pixels under them. */
      const under = top + card.firstElementChild.offsetHeight + 20 - canvas.clientHeight;
      canvas.parentElement.style.marginBottom = `${Math.max(0, under)}px`;
    };
    const { play } = player(paint);
    /* At once, not when it comes near. The Tab key can reach the card from far above, so it needs its place. */
    const sizes = new ResizeObserver(paint);
    for (const part of [canvas, card.firstElementChild]) sizes.observe(part);
    const arrival = new IntersectionObserver(
      (entries) => {
        if (!entries.at(-1).isIntersecting) return;
        arrival.disconnect();
        play(1500, (t) => (out = 1 - (1 - t) ** 3));
      },
      { threshold: 0.3 } /* When 30% of the picture shows, so that readers see the card come in. */,
    );
    if (!calm) arrival.observe(canvas);
    const reach = (to) => {
      arrival.disconnect(); /* Reaching for the card brings it in as well. */
      const [slid, from] = [out, open]; /* The pointer may already wait where the card arrives. */
      play(420, (t) => {
        out = mix(slid, 1, ease(t));
        open = mix(from, to, ease(t));
      });
    };

    for (const event of ["pointerenter", "focusin"]) card.addEventListener(event, () => reach(1));
    card.addEventListener("focusout", () => reach(0));
    card.addEventListener("pointerleave", (event) => {
      if (event.pointerType !== "touch") reach(0); /* A finger leaves as the tap ends. The reader has the card then. */
    });
  };

  /* The first message. Each line the reader picks is added to it. */
  const message = (box) => {
    const lines = [...box.querySelectorAll("button[aria-pressed]")];
    const [letter, mail, copy, told] = ["#letter", "#mail", "#copy", "#copied"].map(find);
    const [address, said, draft] = ["#card address", "#said", "#draft"].map(find);
    const [email, linkedIn] = document.querySelectorAll("#card a");
    let subject = "";
    const write = () => {
      const picked = lines.filter((line) => line.getAttribute("aria-pressed") === "true");
      letter.textContent = ["Hello Bo-Huei.", subject, ...picked.map((line) => line.textContent)]
        .filter(Boolean)
        .join(" ");
      mail.href = `${email.href}?subject=About%20Kedalion&body=${encodeURIComponent(letter.textContent)}`;
      draft.hidden = !picked.length && !subject;
      told.textContent = "";
    };
    for (const line of lines)
      line.addEventListener("click", () => {
        line.setAttribute("aria-pressed", line.getAttribute("aria-pressed") !== "true");
        write();
        said.textContent = draft.hidden ? "" : `Your message: ${letter.textContent}`;
        draft.scrollIntoView({ block: "nearest" });
      });
    const answer = (html) => {
      told.innerHTML = html;
      draft.scrollIntoView({ block: "nearest" });
    };
    mail.addEventListener("click", () => answer("No email opened? Copy these words instead."));
    copy.addEventListener("click", async () => {
      const paste = `<a href="${linkedIn.href}">paste them on LinkedIn</a> or in an email to <b>${address.innerHTML}</b>.`;
      try {
        await navigator.clipboard.writeText(letter.textContent);
        answer(`Copied. Now ${paste}`);
      } catch {
        getSelection().selectAllChildren(letter);
        answer(`Selected. Copy them, then ${paste}`);
      }
    });
    /* A question elsewhere on the page can start the message. */
    for (const link of document.querySelectorAll("a[data-about]")) {
      link.setAttribute("aria-label", `${link.textContent}: ${link.dataset.about}`);
      link.addEventListener("click", (event) => {
        event.preventDefault();
        history.pushState(null, "", "#talk"); /* So Back returns to the question. */
        subject = `About your question, “${link.dataset.about}”`;
        write();
        letter.focus({ preventScroll: true });
        draft.scrollIntoView({ block: "center" });
      });
    }
  };

  /* Evidence: recompute the digest of every listed file in the browser, one after another. */
  const check = async (button) => {
    const [list, told, count] = ["#files", "#verdict", "#count"].map(find);
    /* A missing file counts as different. A missing list, or a server too busy to answer, doesn’t. */
    const get = async (name) => {
      const answer = await fetch(name, { cache: "no-store" });
      if (!answer.ok && (answer.status !== 404 || name === "SHA256SUMS")) throw new Error(name);
      return answer;
    };
    let rows = [];
    let busy = false;
    const load = async () => {
      rows = (await (await get("SHA256SUMS")).text())
        .trim()
        .split("\n")
        .map((line) => line.split("  "));
      list.replaceChildren(...rows.map(() => document.createElement("li")));
    };
    button.addEventListener("click", async () => {
      if (busy) return;
      busy = true;
      told.textContent = "Checking.";
      for (const dot of list.children) dot.className = ""; /* An earlier result says nothing about this one. */
      try {
        await load();
        const wrong = [];
        for (const [i, [digest, name]] of rows.entries()) {
          count.textContent = `${i + 1} of ${rows.length}`;
          const answer = await get(name);
          const found = [...new Uint8Array(await crypto.subtle.digest("SHA-256", await answer.arrayBuffer()))]
            .map((b) => b.toString(16).padStart(2, "0"))
            .join("");
          if (found !== digest) wrong.push(name);
          list.children[i].className = found === digest ? "same" : "differs";
        }
        told.textContent = wrong.length
          ? `${wrong.length} of ${rows.length} files differ from the list: ${wrong.join(", ")}.`
          : `All ${rows.length} files match the list.`;
      } catch {
        told.textContent = isSecureContext
          ? "The browser couldn’t read the files. Check your connection and try again. A saved copy of this page can’t do this."
          : "Browsers check files only on an https page or on localhost.";
      }
      count.textContent = "";
      busy = false;
      button.textContent = "Check again";
    });
    find("#check").hidden = list.hidden = false;
    try {
      await load();
    } catch {
      /* The button explains what went wrong. */
    }
  };

  /* Talk to me stays in view on every page, except beside the card itself. */
  const talk = find(".top .talk");
  new IntersectionObserver((entries) => talk.classList.toggle("there", entries.at(-1).isIntersecting)).observe(
    find("#card"),
  );

  const menu = find(".menu");
  const shut = () => (menu.open = false);
  menu.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    shut();
    menu.firstElementChild.focus();
  });
  talk.addEventListener("click", shut);
  addEventListener("pagehide", shut); /* Or it would still be open after Back. */
  menu.addEventListener("focusout", ({ relatedTarget }) => {
    if (relatedTarget && !menu.contains(relatedTarget)) shut();
  });
  /* Arrow keys move every slider in steps large enough to see. */
  for (const slider of document.querySelectorAll("input[type=range]"))
    slider.addEventListener("keydown", (event) => {
      const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[event.key];
      if (!by || event.altKey || event.ctrlKey || event.metaKey) return; /* Alt and Left is Back. */
      event.preventDefault();
      slider.value = +slider.value + (by * slider.max) / (slider.max > 1 ? 24 : 8);
      for (const name of ["input", "change"]) slider.dispatchEvent(new Event(name));
    });

  /* Open the closed group that holds the step a link points to. */
  const reveal = () => {
    const target = location.hash.length > 1 && document.getElementById(location.hash.slice(1));
    const group = target && target.closest("details");
    if (group && !group.open) {
      group.open = true;
      target.scrollIntoView();
    }
  };
  addEventListener("hashchange", reveal);
  reveal();

  /* Glide between sections only after a click. On arrival the page is still settling, and a glide would miss. */
  let glided = -500;
  const press = (event) => {
    document.documentElement.classList.add("glide");
    if (event.timeStamp - glided < 500) {
      event.preventDefault(); /* A double click. By now the glide has brought something else under the pointer. */
      event.stopPropagation();
    } else if (event.target.closest('a[href^="#"]')) glided = event.timeStamp;
  };
  addEventListener("click", press, true);

  const drawings = { call, fall, count, moves, bench, offer };
  if (K.ready()) {
    for (const canvas of document.querySelectorAll("canvas[data-draw]"))
      (drawings[canvas.dataset.draw] || picture)(canvas);
    if (find("#feeds")) feeds(find("#feeds"));
  } else
    for (const still of document.querySelectorAll(".plain"))
      still.outerHTML = still.textContent; /* No WebGL: stills. */
  if (find("#lines")) message(find("#lines"));
  if (find("#check-files")) check(find("#check-files"));
})();
