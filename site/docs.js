// The documentation pages work without this. It runs the examples, searches, and copies.
const $ = (id) => document.getElementById(id);
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };

// ---------------------------------------------------------------- examples

const blocks = [...document.querySelectorAll(".code[data-live]")];
const setup = JSON.parse($("setup")?.textContent ?? "[]");
// states[k] is the database before example k, so an example can run any number of times, and after a
// change only what comes behind it is worked out again.
const states = [];
let worker, nextId = 1, waiting = null, running = null;

function ask(sql, image) {
  worker ??= new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
  return new Promise((done) => {
    const id = nextId++;
    waiting = done;
    worker.onmessage = ({ data }) => { if (data.id === id) { waiting = null; done(data); } };
    worker.onerror = (e) => done({ results: [], error: `The engine did not load: ${e.message || "this browser may not support it"}`, ms: 0 });
    worker.postMessage({ id, sql, image });
  });
}
function stop() {
  worker?.terminate();
  worker = null;
  waiting?.({ results: [], error: "Stopped.", ms: 0 });
  waiting = null;
}
const sqlOf = (b) => b.querySelector("code").innerText;

async function before(k) {
  if (!states[0]) {
    const out = await ask(setup.join("\n"), new Uint8Array());
    if (out.error) return out;
    states[0] = out.image ?? new Uint8Array();
  }
  let i = k;
  while (!states[i]) i--;
  for (; i < k; i++) {
    if (!("changes" in blocks[i].dataset)) { states[i + 1] = states[i]; continue; }
    const out = await ask(sqlOf(blocks[i]), states[i]);
    if (out.error) return { ...out, error: out.error === "Stopped." ? out.error : `An example further up fails now, and this one needs it: ${out.error}` };
    states[i + 1] = out.image ?? states[i];
  }
  return null;
}

const numeric = (type) => /^(BIGINT|DOUBLE|DECIMAL.*\))$/.test(type);
function show(box, out) {
  box.replaceChildren();
  for (const r of out.results) {
    if (!r.cols) { if (out.results.length === 1 && r.note) box.append(make("p", r.note)); continue; }
    const table = make("table"), head = table.createTHead().insertRow(), body = table.createTBody();
    for (const [name, type] of r.cols) { const h = make("th", name, numeric(type) ? "num" : ""); h.scope = "col"; h.append(make("small", type.toLowerCase())); head.append(h); }
    for (const row of r.rows) {
      const tr = body.insertRow();
      row.forEach((v, i) => tr.append(make("td", v ?? "NULL", v === null ? "null" : numeric(r.cols[i][1]) ? "num" : "")));
    }
    box.append(table, make("p", `${r.total > r.rows.length ? `The first ${r.rows.length} of ` : ""}${r.total.toLocaleString("en")} ${r.total === 1 ? "row" : "rows"}`));
  }
  if (out.error) box.append(make("p", out.error, "error"));
  else {
    const time = `${out.ms < 10 ? out.ms.toFixed(1) : Math.round(out.ms)} ms in your browser`, last = box.lastElementChild;
    if (last?.tagName === "P") last.textContent += `, ${time}`; else box.append(make("p", `Done, ${time}`));
  }
  box.scrollTop = 0;
}

async function run(b) {
  if (running) { const same = running === b; stop(); if (same) return; await new Promise((r) => setTimeout(r)); }
  const k = blocks.indexOf(b), go = b.querySelector(".go");
  let box = b.querySelector(".out");
  if (!box) { box = make("div", undefined, "out"); box.tabIndex = 0; box.setAttribute("role", "region"); box.setAttribute("aria-label", "Result"); b.append(box); }
  running = b;
  const slow = setTimeout(() => { go.textContent = "Stop"; if (!box.hasChildNodes()) box.append(make("p", "Running")); }, 250);
  const failed = await before(k);
  const out = failed ?? await ask(sqlOf(b), states[k]);
  if (!out.error) { states.length = k + 1; states[k + 1] = out.image ?? states[k]; }
  clearTimeout(slow);
  go.textContent = "Run";
  if (running === b) running = null;
  show(box, out);
}

blocks.forEach((b, k) => {
  const code = b.querySelector("code"), tools = b.querySelector(".tools"), first = code.innerHTML, shown = b.querySelector(".out")?.innerHTML;
  b.querySelector(".go").onclick = () => run(b);
  code.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); run(b); } });
  code.addEventListener("input", () => {
    states.length = Math.min(states.length, k + 1);
    if (tools.querySelector(".back")) return;
    const back = make("button", "Undo changes", "back");
    back.type = "button";
    back.onclick = () => {
      code.innerHTML = first;
      states.length = Math.min(states.length, k + 1);
      if (shown === undefined) b.querySelector(".out")?.remove(); else b.querySelector(".out").innerHTML = shown;
      back.remove();
      b.querySelector(".go").focus();
    };
    tools.prepend(back);
  });
  // Browsers without this kind of editing leave the text as it is, which still runs.
  if (code.contentEditable !== "plaintext-only") code.removeAttribute("contenteditable");
});

for (const c of document.querySelectorAll(".copy")) c.onclick = async () => {
  try { await navigator.clipboard.writeText(c.closest(".code").querySelector("code").innerText); c.textContent = "Copied"; }
  catch { c.textContent = "Not allowed"; }
  setTimeout(() => { c.textContent = "Copy"; }, 1500);
};

// ---------------------------------------------------------------- finding things

const dialog = $("search"), field = dialog.querySelector("input"), hits = $("hits");
let index = null, chosen = 0;
async function open() {
  dialog.showModal();
  field.select();
  index ??= await fetch(new URL("./docs/search.json", import.meta.url)).then((r) => r.json()).catch(() => null);
  if (!index) $("none").textContent = "The search did not load. Reload the page to try again.";
  else if (field.value) search();
}
/** How well an entry fits all the words. Functions by their name come first, then headings, then text. */
function score(e, words, all) {
  let sum = 0;
  for (const w of words) {
    let s = 0;
    if (e.f) s = Math.max(...e.f.map((n) => n === w ? 100 : n.startsWith(w) ? 60 - Math.min(n.length, 30) / 2 : n.includes(w) ? 25 : 0), `${e.x} ${e.g}`.toLowerCase().includes(w) ? 6 : 0);
    else {
      const h = (e.h || e.t).toLowerCase(), at = h.indexOf(w), x = e.x.toLowerCase();
      if (at === 0) s = 55; else if (at > 0) s = /\W/.test(h[at - 1]) ? 45 : 15;
      else if (e.t.toLowerCase().includes(w)) s = 14;
      const in_ = x.split(w).length - 1;
      s += Math.min(in_, 6) * 2;
    }
    if (!s && all) return 0;
    sum += s;
  }
  // How it is built interests fewer people than how to use it.
  return e.p === "how-it-works" ? sum / 3 : sum;
}
function marked(text, words) {
  const low = text.toLowerCase(), at = Math.max(0, Math.min(...words.map((w) => low.indexOf(w)).filter((i) => i >= 0), Infinity));
  const from = Number.isFinite(at) && at > 40 ? text.indexOf(" ", at - 40) + 1 : 0, p = make("p");
  let rest = text.slice(from, from + 130);
  if (from) p.append("… ");
  while (rest) {
    const found = words.map((w) => [rest.toLowerCase().indexOf(w), w.length]).filter(([i]) => i >= 0).sort((a, b) => a[0] - b[0])[0];
    if (!found) { p.append(rest); break; }
    p.append(rest.slice(0, found[0]), make("mark", rest.slice(found[0], found[0] + found[1])));
    rest = rest.slice(found[0] + found[1]);
  }
  return p;
}
function choose(n) {
  const all = [...hits.querySelectorAll("a")];
  if (!all.length) return;
  chosen = (n + all.length) % all.length;
  all.forEach((a, i) => a.setAttribute("aria-selected", String(i === chosen)));
  all[chosen].scrollIntoView({ block: "nearest" });
}
function search() {
  if (!index) return;
  const words = field.value.toLowerCase().replace(/\(.*$/, "").split(/\s+/).filter(Boolean);
  const look = (all) => index.map((e) => [score(e, words, all), e]).filter(([s]) => s > 0).sort((a, b) => b[0] - a[0]).slice(0, 12);
  let found = words.length ? look(true) : [];
  const some = words.length > 1 && !found.length;
  if (some) found = look(false);
  hits.replaceChildren(...found.map(([, e]) => {
    const li = make("li"), a = make("a");
    a.href = new URL(`./docs/${e.p}.html${e.a ? `#${e.a}` : ""}`, import.meta.url);
    a.append(make("b", e.f ? e.s : e.h || e.t, e.f ? "f" : ""), make("span", e.f ? "Function" : e.h && e.h !== e.t ? e.t : ""), marked(e.x, words));
    a.onclick = () => dialog.close();
    li.append(a);
    return li;
  }));
  $("none").textContent = words.length && !found.length ? "Nothing found. Try another word." : some ? "Nothing has all of these words. These have some of them." : "";
  choose(0);
}
$("find").onclick = open;
field.addEventListener("input", search);
field.addEventListener("keydown", (e) => {
  if (e.key === "ArrowDown") { e.preventDefault(); choose(chosen + 1); }
  else if (e.key === "ArrowUp") { e.preventDefault(); choose(chosen - 1); }
  else if (e.key === "Enter") { e.preventDefault(); hits.querySelectorAll("a")[chosen]?.click(); }
});
dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });
addEventListener("keydown", (e) => {
  if (dialog.open || e.target.closest("input, textarea, [contenteditable]")) return;
  if (e.key === "/" || (e.key === "k" && (e.metaKey || e.ctrlKey))) { e.preventDefault(); open(); }
});

// The list of all functions, narrowed down while typing.
const filter = $("filter");
if (filter) {
  const rows = [...document.querySelectorAll("tr[data-names]")], parts = [...document.querySelectorAll("article > h2")].map((h) => {
    const all = [h];
    for (let n = h.nextElementSibling; n && n.tagName !== "H2"; n = n.nextElementSibling) all.push(n);
    return all;
  });
  const narrow = () => {
    const q = filter.value.trim().toLowerCase();
    let n = 0;
    for (const r of rows) { const fits = !q || r.dataset.names.includes(q) || r.cells[1].textContent.toLowerCase().includes(q); r.hidden = !fits; if (fits) n++; }
    for (const all of parts) for (const e of all) e.hidden = !!q && !(e === all[0] || e.matches(".funcs") ? all.some((x) => x.matches(".funcs") && x.querySelector("tr[data-names]:not([hidden])")) : false);
    $("left").textContent = !q ? "" : n ? `${n} of ${rows.length}` : "None. The search in the header looks through all pages.";
  };
  filter.addEventListener("input", narrow);
}

// ---------------------------------------------------------------- finding the way

const menu = $("menu");
if (menu) menu.onclick = () => menu.setAttribute("aria-expanded", String(menu.getAttribute("aria-expanded") !== "true"));
const side = document.querySelector(".side"), current = side?.querySelector("[aria-current]");
if (current && current.offsetTop > side.clientHeight - 60) side.scrollTop = current.offsetTop - side.clientHeight / 2;
const links = new Map([...document.querySelectorAll(".toc a")].map((a) => [decodeURIComponent(a.hash.slice(1)), a]));
if (links.size) {
  const heads = [...links.keys()].map($).filter(Boolean);
  const mark = () => {
    let now = heads[0];
    for (const h of heads) if (h.getBoundingClientRect().top < 120) now = h;
    for (const [id, a] of links) if (id === now.id) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
  };
  addEventListener("scroll", mark, { passive: true });
  mark();
}
