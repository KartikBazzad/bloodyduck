import { DUCK } from "./duck.js";
import { COLUMNS, HEIGHT, WATERLINE, PITCH, frameSql, startMotion } from "./motion.js";
import { startFigures } from "./figures.js";

const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const el = (tag, attrs = {}, text) => {
  const e = document.createElementNS(SVG, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  return e;
};

// ---------------------------------------------------------------- engine

let worker, image = null, nextId = 1;
const waiting = new Map();
function start() {
  worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
  worker.onmessage = ({ data }) => {
    if (data.image) image = data.image;
    waiting.get(data.id)?.(data);
    waiting.delete(data.id);
  };
  worker.onerror = (e) => {
    for (const done of waiting.values()) done({ results: [], error: `The engine did not load: ${e.message || "this browser may not support module workers"}`, ms: 0 });
    waiting.clear();
  };
}
let restore = null;
const run = (sql) => new Promise((done) => {
  const id = nextId++;
  waiting.set(id, done);
  worker.postMessage({ id, sql, image: restore });
  restore = null;
});
/** Stops a running query. The last saved database goes to the new worker. */
function stop() {
  worker.terminate();
  for (const done of waiting.values()) done({ results: [], stopped: true, error: "Stopped. Nothing was changed.", ms: 0 });
  waiting.clear();
  restore = image;
  start();
}

// ---------------------------------------------------------------- the duck

const PARTS = new Set(["tail", "body", "wing", "cap", "cheek", "bill", "eye"]);
const bars = [], swells = [...document.querySelectorAll(".swell")];
let scale = 1, shown = [];
/** Draws one frame: bars into the SVG, and the water's columns into the strips before and behind it. */
function paint(rows) {
  let n = 0;
  const water = [];
  for (const r of rows) {
    if (r.part === "water") { water.push(r); continue; }
    if (!bars[n]) { bars[n] = el("rect", { rx: .35, width: (PITCH * .78).toFixed(2) }); $("duck").append(bars[n]); }
    const b = bars[n++], low = Math.min(r.lo, r.hi);
    if (b.part !== r.part) { b.part = r.part; b.setAttribute("class", PARTS.has(r.part) ? r.part : r.part ? "other" : "body"); }
    b.setAttribute("x", (r.x * PITCH + PITCH * .11).toFixed(2));
    b.setAttribute("y", (HEIGHT - Math.max(r.lo, r.hi)).toFixed(2));
    b.setAttribute("height", (Math.abs(r.hi - r.lo)).toFixed(2));
  }
  for (; n < bars.length; n++) bars[n].setAttribute("height", 0);
  for (const c of swells) {
    const g = c.getContext("2d"), dpr = c.width / c.clientWidth, h = c.clientHeight, pitch = PITCH * scale;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, c.clientWidth, h);
    g.fillStyle = "#12384d";
    for (const w of water) {
      const top = Math.max(0, h - Math.max(.4, 1.9 + w.hi) * scale);
      g.fillRect(origin + w.x * pitch, top, pitch * .86, h - top);
    }
  }
}
let origin = 0;
const motion = startMotion({
  draw: paint,
  tell: (frames, ms) => { $("frames").textContent = `${frames.toLocaleString("en")} queries so far, ${ms.toFixed(1)} ms each`; },
});
/** Lines the water's columns up with the duck's. */
function measure() {
  const m = $("duck").getScreenCTM(), box = swells[0].parentElement.getBoundingClientRect();
  if (!m) return;
  scale = m.a;
  origin = m.e - box.left;
  for (const c of swells) { const dpr = Math.min(devicePixelRatio, 2); c.width = Math.round(c.clientWidth * dpr); c.height = Math.round(c.clientHeight * dpr); }
  const pitch = PITCH * scale, left = Math.ceil(origin / pitch);
  motion.water(left, left + Math.ceil((box.width - origin) / pitch));
}
new ResizeObserver(measure).observe($("duck"));
addEventListener("resize", measure);
document.fonts?.ready.then(measure);
new IntersectionObserver(([e]) => motion.see(e.isIntersecting)).observe(document.querySelector(".sky"));
$("poke").onclick = () => { wake(); motion.poke(44); };
document.querySelector(".sky").addEventListener("pointerdown", (e) => {
  if (e.target.closest("button, details, a, p, h1")) return;
  measure();
  motion.poke(((e.clientX - $("duck").getScreenCTM().e) / scale) / PITCH);
});
$("frame-sql").textContent = frameSql({ mix: 2, step: 40, bob: .31, roll: .012, poke: 2.5, at: 44, ring: 12, left: 20, water: 120 });

/** Hands rows that have x, lo and hi to the animation. */
function drawDuck(result) {
  const at = (name) => result.cols.findIndex((c) => c[0].toLowerCase() === name);
  const [x, part, lo, hi] = ["x", "part", "lo", "hi"].map(at);
  if (x < 0 || lo < 0 || hi < 0) return;
  shown = result.rows.filter((r) => [x, lo, hi].every((i) => r[i] !== null && Number.isFinite(+r[i]) && Math.abs(+r[i]) < 1e6))
    .map((r) => ({ x: +r[x], part: part < 0 ? "body" : PARTS.has(r[part]) ? r[part] : "other", lo: +r[lo], hi: +r[hi] }));
  motion.pose(shown);
}

// ---------------------------------------------------------------- one switch for everything that moves

const calm = matchMedia("(prefers-reduced-motion: reduce)");
let moving = !calm.matches;
const figures = startFigures();
function setMoving(on) {
  moving = on;
  $("motion").textContent = on ? "Pause animations" : "Play animations";
  motion.play(on);
  figures.play(on);
}
const wake = () => { if (!moving) setMoving(true); };
$("motion").onclick = () => setMoving(!moving);
calm.addEventListener("change", () => setMoving(!calm.matches));
setMoving(moving);

// ---------------------------------------------------------------- console

const DUCK_QUERIES = {
  "Whole duck": "select x, part, lo, hi\nfrom duck\norder by x, lo;",
  "Just the bill": "select x, part, lo, hi\nfrom duck\nwhere part in ('bill', 'eye')\norder by x, lo;",
  "Every other column": "select x, part, lo, hi\nfrom duck\nwhere x % 2 = 0\norder by x, lo;",
  "Turn around": "select 76 - x as x, part, lo, hi\nfrom duck\norder by x, lo;",
  "Ruffle its feathers": "select x, part, lo,\n  case when part = 'body' and x % 3 = 0 then hi + 3 else hi end as hi\nfrom duck\norder by x, lo;",
  "Silhouette": "select x, min(lo) as lo, max(hi) as hi\nfrom duck\ngroup by x\norder by x;",
};
const DATA_QUERIES = {
  "Group a million rows": "select species, count(*) as sightings, sum(birds) as birds\nfrom sightings\ngroup by species\norder by birds desc;",
  "Join and filter": "select p.name, sum(s.birds) as ruddy_ducks\nfrom sightings s\njoin ponds p on p.id = s.pond\nwhere s.species = 'Ruddy duck'\n  and s.day >= date '2024-01-01'\ngroup by p.name\norder by ruddy_ducks desc;",
  "Rank with a window": "select * from (\n  select year(day) as year, p.name as pond, sum(birds) as birds,\n    rank() over (partition by year(day) order by sum(birds) desc) as place\n  from sightings s join ponds p on p.id = s.pond\n  group by year(day), p.name\n) t\nwhere place <= 3\norder by year, place;",
  "Turn years into columns": "pivot (\n  select year(day) as year, species, birds\n  from sightings\n)\non year\nusing sum(birds)\ngroup by species\norder by species;",
  "Look at a table": "summarize sightings;",
  "Show the plan": "explain\nselect p.region, max(s.day)\nfrom sightings s\njoin ponds p on p.id = s.pond\nwhere s.birds > 20 and p.region = 'north'\ngroup by p.region;",
};
const POND_SQL = `
create table ponds as select * from (values (0,'Mill Pond','north'), (1,'Heron Mere','north'), (2,'Black Tarn','west'),
  (3,'Reed Lake','west'), (4,'The Moat','south'), (5,'Long Water','south'), (6,'Quarry Pool','east'), (7,'Salt Lagoon','east')) p(id, name, region);
create table sightings as select range as id, date '2021-01-01' + cast((range * 7919) % 1461 as int) as day,
  (range * 31 + range // 17) % 8 as pond,
  case (range * 13 + range // 7) % 11 when 0 then 'Ruddy duck' when 1 then 'Pintail' when 2 then 'Pintail' when 3 then 'Shoveler'
    when 4 then 'Teal' when 5 then 'Teal' when 6 then 'Teal' else 'Mallard' end as species,
  1 + (range * 104729) % 23 as birds
from range(1000000);`;

let busy = false, slow = 0;
const buttons = [];
function setBusy(on) {
  busy = on;
  clearTimeout(slow);
  if (on) slow = setTimeout(() => { $("go").textContent = "Stop"; $("status").textContent = "Running"; }, 250);
  else $("go").textContent = "Run query";
}

const cell = (tag, text, cls) => { const c = document.createElement(tag); c.textContent = text; if (cls) c.className = cls; return c; };
const numeric = (type) => type === "BIGINT" || type === "DOUBLE" || (type.startsWith("DECIMAL") && !type.endsWith("]"));
function show(out) {
  const box = $("answer");
  box.replaceChildren();
  box.scrollTop = 0;
  if (out.error) box.append(cell("p", out.error, "error"));
  else if (!out.results.length) box.append(cell("p", "Nothing to run. Write a statement, or pick one above."));
  const last = out.results.at(-1);
  if (!last) return;
  if (!last.cols) { if (!out.error) box.append(cell("p", last.note)); return; }
  const table = document.createElement("table"), head = table.createTHead().insertRow(), body = table.createTBody();
  for (const [name, type] of last.cols) { const h = cell("th", name, numeric(type) ? "num" : ""); h.scope = "col"; h.title = type; head.append(h); }
  for (const r of last.rows) {
    const tr = body.insertRow();
    r.forEach((v, i) => tr.append(cell("td", v ?? "null", v === null ? "null" : numeric(last.cols[i][1]) ? "num" : "")));
  }
  box.append(table);
  if (last.total > last.rows.length) box.append(cell("p", `Showing the first ${last.rows.length} of ${last.total.toLocaleString("en")} rows.`));
}

async function submit() {
  if (busy) { stop(); return; }
  const sql = $("sql").value;
  for (const b of buttons) b.setAttribute("aria-pressed", String(b.sql === sql));
  setBusy(true);
  const out = await run(sql);
  setBusy(false);
  show(out);
  const last = out.results.at(-1);
  if (last?.cols && !out.error) drawDuck(last);
  const rows = last?.cols ? `${last.total.toLocaleString("en")} ${last.total === 1 ? "row" : "rows"} in ` : "";
  $("status").textContent = out.error || !last ? "" : `${rows}${out.ms < 10 ? out.ms.toFixed(1) : Math.round(out.ms)} ms`;
}

function presets(home, queries) {
  for (const [name, sql] of Object.entries(queries)) {
    const b = cell("button", name);
    b.type = "button";
    b.sql = sql;
    b.setAttribute("aria-pressed", "false");
    b.onclick = () => { if (busy) return; $("sql").value = sql; submit(); };
    buttons.push(b);
    home.append(b);
  }
}

$("console").addEventListener("submit", (e) => { e.preventDefault(); submit(); });
$("sql").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); submit(); } });
if (/Mac|iPhone|iPad/.test(navigator.platform)) $("mod").textContent = "⌘";
$("save").onclick = () => {
  if (!image) return;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([image], { type: "application/octet-stream" }));
  a.download = "ponds.bdb";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
presets($("duck-presets"), DUCK_QUERIES);
presets($("data-presets"), DATA_QUERIES);

(async () => {
  start();
  $("sql").value = DUCK_QUERIES["Whole duck"];
  setBusy(true);
  const values = DUCK.map(([x, part, lo, hi]) => `(${x},'${part}',${lo.toFixed(2)},${hi.toFixed(2)})`).join(",");
  const made = await run(`create table duck (x bigint, part varchar, lo double, hi double); insert into duck values ${values}; ${POND_SQL}`);
  setBusy(false);
  if (made.error) { show(made); return; }
  await submit();
})();

// ---------------------------------------------------------------- the examples of what it does

const tabs = [...document.querySelectorAll('.pick [role="tab"]')];
function pick(tab) {
  for (const t of tabs) {
    const on = t === tab;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
    $(t.getAttribute("aria-controls")).hidden = !on;
  }
}
tabs.forEach((t, i) => {
  t.onclick = () => pick(t);
  t.onkeydown = (e) => {
    const to = { ArrowDown: i + 1, ArrowRight: i + 1, ArrowUp: i - 1, ArrowLeft: i - 1, Home: 0, End: -1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    const next = tabs.at(to % tabs.length);
    pick(next);
    next.focus();
  };
});
pick(tabs[0]);

for (const c of document.querySelectorAll("[data-copy]")) c.onclick = async () => {
  try { await navigator.clipboard.writeText($(c.dataset.copy).textContent); c.textContent = "Copied"; }
  catch { c.textContent = "Not allowed"; }
  setTimeout(() => { c.textContent = "Copy"; }, 1500);
};

// ---------------------------------------------------------------- benchmark chart

const ms = (v) => v < 10 ? v.toFixed(1) : String(Math.round(v));
function chart(data) {
  const narrow = innerWidth < 720;
  const W = narrow ? 420 : 1100, left = 40, right = 40, band = 27, top = 24, H = top + data.length * band + 8;
  const max = 40, x = (v) => left + (v / max) * (W - left - right);
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Grouped bars of query time for the 22 TPC-H queries. The same numbers are in the table below." });
  for (let v = 0; v <= max; v += 10) {
    svg.append(el("line", { class: "grid", x1: x(v), x2: x(v), y1: top - 4, y2: H - 6 }), el("text", { x: x(v), y: 13, "text-anchor": "middle" }, v === 0 ? "0 ms" : v));
  }
  const tip = document.createElement("div");
  tip.className = "tip"; tip.hidden = true;
  const bar = (cls, v, y) => { const w = Math.max(x(v) - left, 1.5), r = Math.min(4, w / 2); return el("path", { class: cls, "data-ms": v, d: `M${left},${y}h${w - r}a${r},${r} 0 0 1 ${r},${r}v${9 - 2 * r}a${r},${r} 0 0 1 ${-r},${r}h${r - w}z` }); };
  data.forEach((d, i) => {
    const y = top + i * band, name = `Q${+d.query.slice(1)}`;
    svg.append(el("text", { x: left - 8, y: y + 16, "text-anchor": "end" }, name), bar("ours-bar", d.bloodyduck_ms, y + 3), bar("theirs-bar", d.duckdb_ms, y + 14));
    // Label only the query the text talks about.
    if (d === worst) svg.append(el("text", { x: x(d.bloodyduck_ms) + 6, y: y + 12 }, ms(d.bloodyduck_ms)));
    const hit = el("rect", { class: "hit", x: 0, y, width: W, height: band, tabindex: 0, "aria-label": `${name}: BloodyDuck ${ms(d.bloodyduck_ms)} ms, DuckDB ${ms(d.duckdb_ms)} ms` });
    const open = () => {
      tip.replaceChildren(cell("strong", name), document.createTextNode(`BloodyDuck ${ms(d.bloodyduck_ms)} ms, DuckDB ${ms(d.duckdb_ms)} ms`));
      tip.hidden = false;
      const scale = $("chart").clientWidth / W, far = x(Math.max(d.bloodyduck_ms, d.duckdb_ms)) * scale + 48;
      tip.style.left = `${Math.min(far, $("chart").clientWidth - tip.offsetWidth)}px`;
      tip.style.top = `${(y + band / 2) * scale - tip.offsetHeight / 2}px`;
    };
    hit.onpointerenter = hit.onfocus = open;
    hit.onpointerleave = hit.onblur = () => { tip.hidden = true; };
    svg.append(hit);
  });
  $("chart").replaceChildren(svg, tip);
}
/** Each bar takes 60 times as long to grow as its query took to run, so the shorter one visibly wins. */
function race() {
  for (const b of document.querySelectorAll("#chart [data-ms]")) {
    b.getAnimations().forEach((a) => a.cancel());
    b.animate([{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0 0 0)" }], { duration: b.dataset.ms * 60, delay: 200, fill: "backwards" });
  }
}
$("race").onclick = race;

const data = await (await fetch(new URL("./bench.json", import.meta.url))).json();
const ratio = Math.exp(data.reduce((s, d) => s + Math.log(d.bloodyduck_ms / d.duckdb_ms), 0) / data.length);
// DuckDB reports whole milliseconds, so a smaller lead than half of one is a tie.
const wins = data.filter((d) => d.duckdb_ms - d.bloodyduck_ms > .5).length;
const worst = data.reduce((a, d) => d.bloodyduck_ms / d.duckdb_ms > a.bloodyduck_ms / a.duckdb_ms ? d : a);
$("speed-lead").textContent = `On the 22 TPC-H queries, BloodyDuck takes ${Math.abs(ratio - 1) < .005 ? "as long" : `${ratio.toFixed(2)} times as long`} as DuckDB on average (geometric mean). It is clearly faster on ${wins} of them, and furthest behind on Q${+worst.query.slice(1)}, where it takes ${(worst.bloodyduck_ms / worst.duckdb_ms).toFixed(1)} times as long.`;
const table = $("timings"), head = table.createTHead().insertRow();
for (const h of ["Query", "BloodyDuck, ms", "DuckDB, ms", "Ratio"]) { const c = cell("th", h); c.scope = "col"; head.append(c); }
const body = table.createTBody();
for (const d of data) {
  const r = body.insertRow(), h = cell("th", `Q${+d.query.slice(1)}`);
  h.scope = "row";
  r.append(h, cell("td", ms(d.bloodyduck_ms)), cell("td", ms(d.duckdb_ms)), cell("td", (d.bloodyduck_ms / d.duckdb_ms).toFixed(2)));
}
chart(data);
new IntersectionObserver(([e], self) => { if (e.isIntersecting) { self.disconnect(); if (moving) race(); } }, { threshold: .25 }).observe($("chart"));
let wide = innerWidth;
addEventListener("resize", () => { if ((wide < 720) !== (innerWidth < 720)) chart(data); wide = innerWidth; });
