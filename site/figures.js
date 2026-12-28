// The four figures under "How it works". Like the duck, everything in them is made of columns.
import { DUCK } from "./duck.js";

const C = { ink: "#1c0b0f", soft: "#5b474c", mist: "#dcebf3", line: "#c3d3dc", water: "#12384d", blood: "#b0172b", bill: "#2b83b8" };
const FONT = '"Avenir Next", "Segoe UI Variable Display", "Segoe UI", "Nunito Sans", Ubuntu, system-ui, sans-serif';
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ease = (v) => { v = clamp(v); return v * v * (3 - 2 * v); };
const mix = (a, b, t) => a + (b - a) * t;
/** The same "random" numbers on every visit. */
const noise = (i) => { const v = Math.sin(i * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v); };
function bar(g, x, y, w, h, color) { if (h < .3 || w < .3) return; g.fillStyle = color; g.beginPath(); g.roundRect(x, y, w, h, Math.min(1.5, w / 2, h / 2)); g.fill(); }
function label(g, text, x, y, color = C.soft, align = "left") { g.fillStyle = color; g.textAlign = align; g.fillText(text, x, y); }

/** Runs draw(g, w, h, t) while the canvas can be seen. `t` stands still when animations are paused. */
function mount(id, still, draw) {
  const canvas = document.getElementById(id), note = canvas.parentElement.querySelector(".note");
  const me = { t: still, on: false, seen: false, dirty: true, note: (s) => { if (note.textContent !== s) note.textContent = s; } };
  const g = canvas.getContext("2d");
  let last = 0;
  me.frame = (now) => {
    const dt = Math.min((now - last) / 1000, .05);
    last = now;
    if (!me.seen || !(me.on || me.dirty)) return;
    if (me.on) me.t += dt;
    me.dirty = false;
    const dpr = Math.min(devicePixelRatio, 2), w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    g.font = `13px ${FONT}`;
    draw(g, w, h, me);
  };
  new IntersectionObserver(([e]) => { me.seen = e.isIntersecting; }).observe(canvas);
  new ResizeObserver(() => { me.dirty = true; }).observe(canvas);
  return me;
}
function choice(id, pick) {
  const all = [...document.querySelectorAll(`#${id} button`)];
  for (const b of all) b.onclick = () => { for (const o of all) o.setAttribute("aria-pressed", String(o === b)); pick(+b.value); };
}

// ---------------------------------------------------------------- a vector at a time

function vectors() {
  const N = 48, size = Array.from({ length: N }, (_, i) => .3 + .7 * noise(i)), keep = size.map((_, i) => noise(i + 300) > .42);
  const total = size.reduce((s, v, i) => s + (keep[i] ? v : 0), 0);
  let step = 12;
  const me = mount("fig-vector", 1.65, (g, w, h, me) => {
    const each = step === 1 ? .34 : 1.5, rounds = N / step, whole = rounds * each + 1.6;
    if (me.t > whole) me.t %= whole;
    const right = w - 54, pitch = (right - 22) / N, bw = pitch * .72, top = 74, low = h - 26, tall = 48;
    label(g, "stored column", 0, 14);
    label(g, "sum", right + 27, low + 18, C.soft, "center");
    label(g, step === 1 ? "one value, filtered" : "one vector, filtered", 0, low + 18);
    bar(g, right, low + 2, 54, 2, C.ink);
    const round = Math.min(Math.floor(me.t / each), rounds), at = (me.t - round * each) / each;
    let sum = 0, added = 0;
    for (let i = 0; i < N; i++) {
      const mine = Math.floor(i / step), x = i * pitch, v = size[i] * tall;
      const live = mine === round;
      bar(g, x, top - v, bw, v, mine < round ? C.mist : live ? C.mist : C.blood);
      if (mine < round) { if (keep[i]) sum += size[i]; added++; continue; }
      if (!live) continue;
      // Down to the operator, through the filter, across to the sum.
      const down = ease(at / .3), gone = ease((at - .38) / .17), over = ease((at - .62 - (step === 1 ? 0 : (step - 1 - i % step) * .008)) / .28);
      const y = mix(top, low, down);
      if (!keep[i]) { bar(g, x, y - v * (1 - gone), bw, v * (1 - gone), gone > 0 ? C.line : C.blood); continue; }
      bar(g, mix(x, right + 27, over), y - v * (1 - over * .6), bw, v * (1 - over * .6), C.blood);
      if (over > .98) sum += size[i];
    }
    const full = (low - top + 30) * sum / total;
    bar(g, right + 6, low - full, 42, full, C.water);
    if (round < rounds) { const a = round * step * pitch - 3, b = a + step * pitch + 3; g.strokeStyle = C.ink; g.lineWidth = 1.5; g.beginPath(); g.moveTo(a, top + 3); g.lineTo(a, top + 8); g.lineTo(b, top + 8); g.lineTo(b, top + 3); g.stroke(); }
    me.note(`${added} of ${N} values done`);
  });
  choice("vector-mode", (n) => { step = n; me.t = me.on ? 0 : n === 1 ? .2 : 1.65; me.dirty = true; });
  return me;
}

// ---------------------------------------------------------------- skipping row groups

function skipping() {
  const G = 16, V = 6, slider = document.getElementById("skip-from");
  const groups = Array.from({ length: G }, (_, i) => {
    const mid = (i + .5) / G * .84 + .08, reach = .05 + noise(i + 40) * .13;
    const v = Array.from({ length: V }, (_, k) => clamp(mid + (noise(i * 9 + k) * 2 - 1) * reach, .02, 1));
    return { v, lo: Math.min(...v), hi: Math.max(...v), lit: 1 };
  });
  const stops = [55, 82, 30, 68];
  let own = false, from = .55;
  const me = mount("fig-skip", 0, (g, w, h, me) => {
    if (!own && me.on) {
      const k = Math.floor(me.t / 3.2), a = stops[k % 4], b = stops[(k + 1) % 4];
      slider.value = mix(a, b, ease((me.t % 3.2 - 1.9) / 1.3));
    }
    from = slider.value / 100;
    const top = 8, low = h - 22, span = low - top, gw = w / G, y = (v) => low - v * span;
    let read = 0;
    groups.forEach((r, i) => {
      const on = r.hi >= from;
      if (on) read++;
      r.lit = me.on ? r.lit + ((on ? 1 : 0) - r.lit) * .16 : on ? 1 : 0;
      const x = i * gw + gw * .1, bw = gw * .8;
      g.globalAlpha = 1;
      bar(g, x, y(r.hi) - 2, bw, y(r.lo) - y(r.hi) + 4, C.mist);
      // Only a group that is read shows what is in it.
      r.v.forEach((v, k) => {
        const px = x + bw * (k + .5) / V - bw / V * .36, tall = (y(r.lo) - y(v) + 4) * r.lit;
        bar(g, px, y(r.lo) + 2 - tall, bw / V * .72, tall, v >= from ? C.blood : C.line);
      });
    });
    g.strokeStyle = C.ink; g.lineWidth = 1.5; g.setLineDash([5, 4]);
    g.beginPath(); g.moveTo(0, y(from)); g.lineTo(w, y(from)); g.stroke(); g.setLineDash([]);
    label(g, "row groups, oldest first", 0, h - 4);
    me.note(`reads ${read} of ${G} groups, skips ${G - read}`);
  });
  slider.addEventListener("input", () => { own = true; me.dirty = true; });
  return me;
}

// ---------------------------------------------------------------- ducklings as cores

/** Every fifth column of the duck, for a small one. */
const small = DUCK.filter(([x]) => x % 5 === 2);
function duckling(g, x, y, size, left) {
  const u = size / 78, colors = { tail: C.ink, cap: C.ink, body: C.blood, wing: "#7a0f1e", cheek: "#fff", eye: "#fff", bill: C.bill };
  for (const [c, part, lo, hi] of small) bar(g, x + (left ? 76 - c : c) * 1.53 * u, y - (hi - 9) * u, size < 30 ? 8 * u : 6 * u, (hi - Math.max(lo, 7)) * u, colors[part]);
}
function cores() {
  const B = 16, work = Array.from({ length: B }, (_, i) => i === 3 ? 2.1 : .55 + noise(i + 77) * .75), BACK = .3;
  let n = 4, plan = [], end = 0;
  const schedule = () => {
    const free = Array(n).fill(0);
    plan = work.map((d) => { const who = free.indexOf(Math.min(...free)), from = free[who]; free[who] = from + d + BACK; return { who, from, to: from + d }; });
    end = Math.max(...plan.map((p) => p.to));
  };
  schedule();
  const me = mount("fig-cores", 1.2, (g, w, h, me) => {
    if (me.t > end + 1.8) me.t = 0;
    const t = me.t, lane = (h - 20) / n, tall = Math.min(lane * .92, 44), pile = 58, goal = w - 62, box = 10;
    label(g, "row groups", 0, h - 3);
    label(g, "done", w, h - 3, C.soft, "right");
    const spot = (k, x) => [x + (k % 4) * (box + 4), h - 36 - Math.floor(k / 4) * 32];
    const block = (x, y, i, color, size = 1) => { for (let c = 0; c < 3; c++) { const v = (8 + 16 * noise(i * 5 + c)) * size; bar(g, x + c * 3.6 * size, y + 14 - v, 2.8 * size, v, color); } };
    let done = 0;
    for (let l = 0; l < n; l++) { const y = (l + 1) * lane - 2; bar(g, pile + 6, y, goal - pile - 14, 2, C.mist); }
    const swim = (who, x, left) => { const y = (who + 1) * lane; duckling(g, x, y + Math.sin(t * 6 + who * 2) * 1.2, tall, left); return y; };
    const wide = tall * 1.5, where = Array.from({ length: n }, () => ({ x: pile + 8, left: false }));
    plan.forEach((p, i) => {
      if (t < p.from) { const waiting = plan.filter((q) => t < q.from).length, k = waiting - 1 - (i - (B - waiting)); block(...spot(k, 0), i, C.water); return; }
      if (t < p.to) {
        const x = mix(pile + 8, goal - wide - 4, (t - p.from) / (p.to - p.from));
        where[p.who] = { x, left: false, load: i };
      } else {
        block(...spot(done, goal + 4), i, C.bill);
        done++;
        const back = (t - p.to) / BACK;
        const more = plan.some((q) => q.who === p.who && q.from >= p.to);
        where[p.who] = { x: mix(goal - wide - 4, pile + 8, more ? ease(back) : 0), left: more && back < 1 };
      }
    });
    where.forEach((d, who) => { const y = swim(who, d.x, d.left); if (d.load !== undefined) block(d.x + tall * .36, y - tall * .34 - 14, d.load, C.water, clamp(tall / 40, .6)); });
    me.note(`${done} of ${B} row groups done`);
  });
  choice("cores", (k) => { n = k; schedule(); me.t = me.on ? 0 : 1.2; me.dirty = true; });
  return me;
}

// ---------------------------------------------------------------- saving

function saving() {
  const BLOCKS = 4, WRITE = .75, CAT = BLOCKS * WRITE + .4, HEAD = CAT + 1.3, REST = HEAD + 2.4;
  let version = 7, killed = null;
  const heights = (v, k, c) => .35 + .65 * noise(v * 31 + k * 7 + c);
  const me = mount("fig-save", CAT + .7, (g, w, h, me) => {
    if (killed === null && me.t > REST) { me.t = 0; version++; }
    if (killed !== null && me.t > killed.at + 3) { if (killed.at >= HEAD) version++; killed = null; me.t = 0; }
    const t = killed ? killed.at : me.t, dead = killed !== null;
    const slot = 34, gap = 6, start = 2 * (slot + gap) + 12, each = (w - start - 24) / 2, cat = 26, bw = (each - cat - gap * BLOCKS - 4) / BLOCKS;
    const low = h - 48, tall = 74, saved = t >= HEAD;
    const data = (x, v, grown, torn) => {
      for (let k = 0; k < BLOCKS; k++) {
        const part = clamp(grown / WRITE - k), cols = 7;
        for (let c = 0; c < cols; c++) { const on = clamp(part * cols - c); const v2 = heights(v, k, c) * tall * (on > 0 ? 1 : 0); bar(g, x + k * (bw + gap) + c * bw / cols, low - v2, bw / cols * .74, v2, torn ? C.line : C.blood); }
      }
      const c = clamp((grown - CAT) / .5) , cx = x + BLOCKS * (bw + gap);
      for (let r = 0; r < 5; r++) if (c * 5 > r) bar(g, cx, low - 8 - r * 14, cat, 8, torn ? C.line : C.bill);
      return cx + cat / 2;
    };
    const oldCat = data(start, version, 99, false);
    const newX = start + each + 24, newCat = data(newX, version + 1, t, dead && !saved);
    bar(g, 0, low + 3, w, 2, C.ink);
    // Two header slots. The one that is in use points at its catalog.
    const live = saved ? version + 1 : version;
    for (let s = 0; s < 2; s++) {
      const v = version % 2 === s ? version : saved ? version + 1 : version - 1, x = s * (slot + gap), on = v === live;
      bar(g, x, low - 40, slot, 40, on ? C.water : C.mist);
      label(g, `v${v}`, x + slot / 2, low - 15, on ? "#fff" : C.soft, "center");
      if (on) {
        const to = saved ? newCat : oldCat, from = x + slot / 2, y = low - 44, lift = low - tall - 34;
        g.strokeStyle = C.water; g.lineWidth = 2; g.beginPath(); g.moveTo(from, y); g.bezierCurveTo(from, lift, to, lift, to, low - 78); g.stroke();
        g.beginPath(); g.moveTo(to - 5, low - 84); g.lineTo(to, low - 77); g.lineTo(to + 5, low - 84); g.stroke();
      }
    }
    label(g, "headers", 0, low + 22); label(g, `version ${version}`, start, low + 22);
    if (t > 0) label(g, dead && !saved ? "never finished, ignored" : `version ${version + 1}`, newX, low + 22, dead && !saved ? C.blood : C.soft);
    me.note(dead ? (saved ? `Killed after the switch: version ${version + 1} opens` : `Killed: version ${version} opens, nothing lost`)
      : t < CAT ? "adding new blocks" : t < HEAD ? "adding the catalog" : `header switched to version ${version + 1}`);
  });
  document.getElementById("kill").onclick = () => {
    // Standing still, a second click starts the save over.
    if (killed) { if (!me.on) { killed = null; me.t = CAT + .7; me.dirty = true; } return; }
    if (!me.on) me.t = WRITE * 2.4;
    if (me.t < .5) me.t = .5;
    killed = { at: me.t };
    me.dirty = true;
  };
  return me;
}

export function startFigures() {
  const all = [vectors(), skipping(), cores(), saving()];
  const loop = (t) => { requestAnimationFrame(loop); for (const f of all) f.frame(t); };
  requestAnimationFrame(loop);
  return { play(on) { for (const f of all) { f.on = on; f.dirty = true; } } };
}
