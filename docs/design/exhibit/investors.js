// The handover is one number, t, from 0 to 6. Everything drawn is a function of it.
const $ = (id) => document.getElementById(id);
document.documentElement.classList.add("js");

// Pose at the end of each move: replica x, receiver distance, receiver jaw, load share, donor jaw, donor distance.
const POSES = [
  [-130, 190, 36, 0, 0, 0],
  [0, 190, 36, 0, 0, 0],
  [0, 0, 36, 0, 0, 0],
  [0, 0, 0, 0, 0, 0],
  [0, 0, 0, 1, 0, 0],
  [0, 0, 0, 1, 30, 0],
  [0, 0, 0, 1, 30, -190],
];
const time = $("time"), play = $("play");
const moves = [...document.querySelectorAll(".moves li")];
const calm = matchMedia("(prefers-reduced-motion: reduce)");
let t = 4, frame = 0;

function draw(next) {
  t = Math.min(6, Math.max(0, next));
  const i = Math.min(5, Math.floor(t)), f = t - i, e = f * f * (3 - 2 * f);
  const [x, rx, rj, load, dj, dx] = POSES[i].map((a, k) => a + (POSES[i + 1][k] - a) * e);
  $("replica").setAttribute("transform", `translate(${x} 0)`);
  $("donor").setAttribute("transform", `translate(${x + dx} 0)`);
  $("donor-jaw").setAttribute("transform", `rotate(${-dj} -64 -37)`);
  $("receiver").setAttribute("transform", `translate(${106 + rx} 0) scale(-1 1)`);
  $("receiver-jaw").setAttribute("transform", `rotate(${-rj} -64 -18)`);
  $("glow-d").setAttribute("cx", x + dx - 60);
  $("glow-d").setAttribute("opacity", 1 - load);
  $("glow-r").setAttribute("cx", 170 + rx);
  $("glow-r").setAttribute("opacity", load);
  const now = Math.max(0, Math.ceil(t - 1e-9) - 1);
  moves.forEach((li, k) => {
    li.classList.toggle("now", k === now);
    li.firstElementChild.setAttribute("aria-pressed", k === now);
  });
  time.value = t;
  time.style.setProperty("--at", `${(t / 6) * 100}%`);
  time.setAttribute("aria-valuetext", `Move ${now + 1} of 6, ${moves[now].firstElementChild.textContent}`);
}

function stop() {
  cancelAnimationFrame(frame);
  frame = 0;
  play.textContent = "Play";
}

function run(to, perMove, most = Infinity) {
  stop();
  if (calm.matches) return draw(to);
  const from = t, start = performance.now(), span = Math.min(most, Math.abs(to - from) * perMove);
  play.textContent = "Pause";
  const step = (now) => {
    const k = span ? Math.min(1, (now - start) / span) : 1;
    draw(from + (to - from) * k);
    if (k < 1) frame = requestAnimationFrame(step);
    else stop();
  };
  frame = requestAnimationFrame(step);
}

moves.forEach((li, k) => {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = li.firstElementChild.textContent;
  li.firstElementChild.replaceWith(b);
  b.addEventListener("click", () => run(k + 1, 700, 1400));
});
play.addEventListener("click", () => {
  if (frame) return stop();
  if (t >= 6) draw(0);
  run(6, 1500);
});
time.addEventListener("input", () => { const v = +time.value; stop(); draw(v); });
time.addEventListener("keydown", (e) => {
  const by = { ArrowRight: 0.25, ArrowUp: 0.25, ArrowLeft: -0.25, ArrowDown: -0.25 }[e.key];
  if (!by) return;
  e.preventDefault();
  stop();
  draw(t + by);
});
document.querySelector(".scrub").hidden = false;

// Open on the question itself: play up to the moment before the first hand lets go.
if (calm.matches) draw(4);
else { draw(0); run(4, 1300); }

const fall = document.querySelector(".fall");
new IntersectionObserver((seen, watch) => {
  if (seen.some((s) => s.isIntersecting)) { fall.classList.add("run"); watch.disconnect(); }
}, { threshold: 0.5 }).observe(fall);
