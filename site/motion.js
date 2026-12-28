// The duck swims because the engine runs one query per frame. This worker has its own small
// database: `pose` holds the bars to show, and `wave` holds one period of a wave, 96 steps long.
import { DUCK } from "./duck.js";

export const COLUMNS = 77, HEIGHT = 78, WATERLINE = 9, PITCH = 118 / COLUMNS;
const STEPS = 96;
// Written with an exponent, so that the engine reads a DOUBLE and not a DECIMAL.
const num = (v) => `${(Math.abs(v) < 1e-6 ? 0 : v).toFixed(4)}e0`;

/** Two smooth bumps that leave the poked column in both directions. */
const ripple = (x, at, ring, high) => {
  const bump = (from) => `exp(-(${x} - ${num(from)}) * (${x} - ${num(from)}) / 28e0)`;
  return `${num(high)} * (${bump(at - ring)} + ${bump(at + ring)})`;
};

/** One frame: the pose, moved by the swell, by the duck's own roll and by the ring of a poke. */
export const frameSql = ({ mix, step, bob, roll, poke, at, ring, left, water }) => `with moved as (
  select n, x, part,
    lo0 + (lo - lo0) * m as lo, hi0 + (hi - hi0) * m as hi,
    ${num(bob)} + ${num(roll)} * (x - 38) + y * case part when 'tail' then 1.1e0 else 0.3e0 end
      + ${ripple("x", at, ring, poke)} as lift
  from (select *, greatest(0e0, least(1e0, ${num(mix)} - x * 0.012e0)) as m from pose) p
  join wave w on w.k = (p.k + ${step}) % ${STEPS}
)
select n, x, part, lo + lift as lo, hi + lift as hi from moved
union all
select 100000 + c, c - ${left}, 'water', 0e0,
  y + ${ripple("c", left + at, ring, poke * .6)}
from range(${water}) r(c) join wave w on w.k = (c * 3 + ${step * 2}) % ${STEPS}
order by 1`;

export function startMotion({ draw, tell }) {
  const worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
  let id = 0, waiting = null, busy = false;
  const run = (sql) => new Promise((done) => { waiting = done; worker.postMessage({ id: ++id, sql, image: null }); });
  worker.onmessage = ({ data }) => { const done = waiting; waiting = null; done?.(data); };
  worker.onerror = (e) => { const done = waiting; waiting = null; done?.({ results: [], error: e.message || "no worker", ms: 0 }); };

  let now = [], next = null, since = 0, clock = 0, last = 0, broken = false;
  let playing = false, seen = true, poke = { t: 9, at: 38 }, water = { left: 0, count: 0 }, frames = 0, ms = 0;

  const literal = (r, i, old) => {
    const x = Math.round(r.x), k = ((x % STEPS) + STEPS) % STEPS;
    return `(${i}, ${num(r.x)}, ${k}, '${r.part}', ${num(old.lo)}, ${num(old.hi)}, ${num(r.lo)}, ${num(r.hi)})`;
  };
  /** Loads a new pose. Every bar starts from where the bar with its number stood. */
  async function load(rows) {
    const flat = (r) => { const mid = r ? (r.lo + r.hi) / 2 : WATERLINE; return { lo: mid, hi: mid }; };
    const all = [];
    for (let i = 0; i < Math.max(rows.length, now.length); i++) all.push(rows[i] ? literal(rows[i], i, now[i] ?? { lo: WATERLINE, hi: WATERLINE }) : literal({ ...now[i], ...flat(now[i]) }, i, now[i]));
    const out = await run(`drop table if exists pose; create table pose (n bigint, x double, k bigint, part varchar, lo0 double, hi0 double, lo double, hi double);${all.length ? ` insert into pose values ${all.join(",")};` : ""}`);
    if (out.error) broken = true;
    now = rows;
    since = 0;
  }
  const pulse = (t) => Math.sin(t * Math.PI * 2);

  async function frame(sql) {
    const out = await run(sql), res = out.results.at(-1);
    if (out.error || !res?.cols) { broken = true; draw(now); return; }
    draw(res.rows.map((r) => ({ x: +r[1], part: r[2], lo: +r[3], hi: +r[4] })));
    frames++;
    ms = ms ? ms * .95 + out.ms * .05 : out.ms;
    if (frames % 20 === 0) tell(frames, ms);
  }
  let stillDrawn = false;
  async function tick(t) {
    requestAnimationFrame(tick);
    const dt = Math.min((t - last) / 1000, .1);
    last = t;
    if (busy || broken || !ready) return;
    // Out of sight, nothing runs.
    if (!seen) return;
    if (playing) { clock += dt; since += dt; poke.t += dt; }
    else { if (stillDrawn && !next) return; since = 9; poke.t = 9; }
    busy = true;
    if (next) { const rows = next; next = null; await load(rows); if (!playing) since = 9; }
    const c = clock, beat = Math.max(0, 1 - poke.t / 2.4);
    await frame(frameSql({
      mix: since * 1.25, step: Math.floor(c * 26) % STEPS, bob: .7 * pulse(c / 3.1), roll: .03 * pulse(c / 4.3 + .2),
      poke: 4.5 * beat * beat * Math.min(1, poke.t * 8), at: poke.at, ring: poke.t * 42, left: water.left, water: water.count,
    }));
    stillDrawn = !playing && !next;
    busy = false;
  }
  let ready = false;
  const wave = Array.from({ length: STEPS }, (_, k) => `(${k}, ${num(Math.sin(k / STEPS * Math.PI * 2))})`);
  run(`create table wave (k bigint, y double); insert into wave values ${wave.join(",")};`).then((out) => {
    if (out.error) { broken = true; draw(next ?? now); return; }
    ready = true;
    requestAnimationFrame(tick);
  });
  next = DUCK.map(([x, part, lo, hi]) => ({ x, part, lo, hi }));
  return {
    pose(rows) { if (broken) { now = rows; draw(rows); } else next = rows; },
    play(on) { playing = on; stillDrawn = false; },
    see(on) { seen = on; },
    water(left, count) { if (left !== water.left || count !== water.count) { water = { left, count }; stillDrawn = false; } },
    poke(at) { poke = { t: 0, at }; },
  };
}
