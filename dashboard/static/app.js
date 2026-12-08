// Read-only research inspection UI. All data text is escaped with esc() before it reaches innerHTML.
"use strict";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const isNil = v => v === null || v === undefined || v === "" || (Array.isArray(v) && !v.length);
const unk = (v, l = "Not available") => isNil(v) ? `<span class="unk">${esc(l)}</span>` : esc(v);
const safeUrl = u => /^https?:\/\//.test(u || "") ? esc(u) : "#";
const fmtN = v => isNil(v) ? "n/a" : Number(v).toLocaleString("en-IN");
const clip = (s, w = "") => isNil(s) ? '<span class="unk">None</span>' : `<div class="clip ${w}" data-tip="${esc(s)}">${esc(s)}</div>`;
const PAL = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#14b8a6", "#f97316", "#64748b", "#ec4899"];
const hashColor = s => PAL[[...String(s)].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7) % PAL.length];
const avatar = (name, size = 36) => `<div class="av" style="width:${size}px;height:${size}px;background:${hashColor(name)};font-size:${Math.round(size * .4)}px">${esc((name || "?").trim()[0].toUpperCase())}</div>`;

let CACHE = {};
// Static mode (the GitHub Pages build): scripts/build_static.py writes every API answer to api/*.json, and the
// company list is filtered, sorted and paged here with the same rules as the server. Otherwise the FastAPI server answers.
const STATIC = document.documentElement.dataset.static === "1";
const staticPath = p => "api/" + p.replace(/^\/api\//, "") + ".json";
const exportHref = kind => STATIC ? `api/export/${kind}.csv` : `/api/export?kind=${kind}&fmt=csv`;
let CO_INDEX = null;
async function staticCompanies(qs) {
  if (!CO_INDEX) {
    const r = await fetch("api/companies_index.json");
    if (!r.ok) throw new Error(`Request failed (${r.status})`);
    CO_INDEX = await r.json();
  }
  const p = new URLSearchParams(qs), q = (p.get("q") || "").toLowerCase(), sector = (p.get("sector") || "").toLowerCase();
  const source = p.get("source") || "", cohort = p.get("cohort") || "", status = p.get("status") || "", ai = p.get("ai") === "true";
  const sort = p.get("sort") || "cohort", dir = p.get("dir") || "desc", offset = Number(p.get("offset")) || 0, limit = Math.min(200, Number(p.get("limit")) || 50);
  const key = CO_INDEX.pos[`${sort}_${dir}`] || CO_INDEX.pos.cohort_desc;
  const hit = [];
  CO_INDEX.rows.forEach((c, i) => {
    if ((!q || c._s.includes(q)) && (!source || c.source === source) && (!cohort || c.cohort === cohort) && (!sector || (c.sector || "").toLowerCase().includes(sector))
      && (!status || c.status === status) && (!ai || c.ai_related)) hit.push(i);
  });
  hit.sort((a, b) => key[a] - key[b]);
  return {total: hit.length, rows: hit.slice(offset, offset + limit).map(i => { const {_s, ...c} = CO_INDEX.rows[i]; return c; })};
}
async function api(p) {
  if (CACHE[p]) return CACHE[p];
  if (STATIC && p.startsWith("/api/companies?")) return (CACHE[p] = await staticCompanies(p.slice(p.indexOf("?") + 1)));
  const r = await fetch(STATIC ? staticPath(p) : p);
  if (!r.ok) throw new Error(r.status === 404 ? "Not found" : `Request failed (${r.status})`);
  return (CACHE[p] = await r.json());
}

const LABELS = {
  pain_urgency: "Pain and urgency", budget_payment: "Budget and payment", solo_feasibility: "Solo feasibility",
  distribution: "Distribution", unit_economics: "Unit economics", differentiation: "Differentiation",
  technical_feasibility: "Technical feasibility", expansion: "Expansion",
  paying_b2b_buyer: "Paying buyer", data_api_access: "Data access", narrow_entry_point: "Narrow entry",
  reachable_channel: "Reachable channel", part_time_operable: "Part-time", acceptable_initial_cost: "Initial cost",
  manageable_legal_security: "Legal and security", workflow_advantage: "Advantage over alternatives",
  "01_basics": "Basics", "02_problem_evidence": "Problem", "02b_frequency_cost": "Frequency", "03_why_now": "Why now",
  "04_wedge": "Entry product", "05_competition": "Competitors", "06_architecture": "Architecture", "07_effort_cost": "Effort",
  "08_economics": "Economics", "10_route_to_1000_usd_mrr": "First revenue", "11_market_size": "Market size",
  "12_five_year_upside": "Upside", "13_strategic_buyers": "Acquirers", "14_failure_modes": "Risks", "15_30_60_90": "90-day plan",
  opened: "Read in full", snippet_only: "Snippet only", blocked: "Blocked", failed: "Failed",
  announced_pending: "Pending", closed: "Closed", unverified: "Not verified", product_shutdown: "Product shut down",
  acquihire_license: "Team and licence", terminated: "Ended",
  company_reported: "Company reported", third_party_reported: "Third party", analyst_estimate: "Estimate", observed: "Observed",
  disputed: "Disputed", hypothesis: "Hypothesis", agentic_100: "Agentic", original_30: "Original", test: "Test", watch: "Watch",
};
const label = k => LABELS[k] || String(k ?? "").replace(/^\d+[a-z]?_/, "").replace(/_/g, " ").replace(/^./, c => c.toUpperCase());
const pill = (t, cls = "") => `<span class="pill ${esc(cls)}">${esc(t)}</span>`;

function renderVal(v) {
  if (isNil(v)) return '<span class="unk">None</span>';
  if (Array.isArray(v)) {
    if (v.every(x => x && typeof x === "object" && "name" in x && "note" in x))
      return `<ul class="clean">${v.map(x => `<li><b>${esc(x.name)}</b> <span class="muted">${esc(x.note)}</span></li>`).join("")}</ul>`;
    return `<ul class="clean">${v.map(x => `<li>${renderVal(x)}</li>`).join("")}</ul>`;
  }
  if (typeof v === "object") return `<dl class="kv">${Object.entries(v).map(([k, x]) => `<dt>${esc(label(k))}</dt><dd>${renderVal(x)}</dd>`).join("")}</dl>`;
  if (typeof v === "number") return esc(v.toLocaleString("en-IN"));
  if (typeof v === "boolean") return v ? "Yes" : "No";
  return esc(v);
}

/* ---------------- charts (SVG, animated by CSS) ---------------- */
function hbar(data, o = {}) {
  data = data.filter(d => d.value !== null && d.value !== undefined);
  if (!data.length) return '<div class="empty">No data</div>';
  const W = 560, lw = o.labelW || 170, rh = 28, H = data.length * rh + 4, max = o.max || Math.max(...data.map(d => d.value), 1);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMinYMin meet">${data.map((d, i) => {
    const w = Math.max(2, (W - lw - 50) * d.value / max), y = i * rh + 4, c = o.color || PAL[i % PAL.length];
    const go = o.go ? ` data-go="${esc(o.go(d))}" style="cursor:pointer"` : "";
    return `<g${go} data-tip="${esc(d.label)}: ${esc(o.fmt ? o.fmt(d.value) : fmtN(d.value))}"><text class="lbl" x="${lw - 10}" y="${y + 15}" text-anchor="end">${esc(trunc(d.label, 26))}</text>
      <rect class="b hb" x="${lw}" y="${y + 3}" width="${w}" height="${rh - 10}" rx="4" fill="${c}" style="animation-delay:${i * 40}ms"></rect>
      <text class="val" x="${lw + w + 6}" y="${y + 15}">${esc(o.fmt ? o.fmt(d.value) : fmtN(d.value))}</text></g>`;
  }).join("")}</svg>`;
}
const trunc = (s, n) => (s = String(s ?? "")).length > n ? s.slice(0, n - 1) + "…" : s;
function vbar(data, o = {}) {
  if (!data.length) return '<div class="empty">No data</div>';
  const W = 600, H = o.h || 220, pb = 46, pt = 16, pl = 34, max = Math.max(...data.map(d => d.value), 1), n = data.length;
  const bw = (W - pl) / n, ticks = 4;
  let g = "";
  for (let k = 0; k <= ticks; k++) { const y = pt + (H - pb - pt) * (1 - k / ticks); g += `<line class="grid" x1="${pl}" x2="${W}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${y + 4}" text-anchor="end">${Math.round(max * k / ticks)}</text>`; }
  return `<svg class="chart" viewBox="0 0 ${W} ${H}">${g}${data.map((d, i) => {
    const h = (H - pb - pt) * d.value / max, x = pl + i * bw + bw * .18, y = H - pb - h, c = o.color || PAL[0];
    const go = o.go ? ` data-go="${esc(o.go(d))}" style="cursor:pointer"` : "";
    const rot = n > 8;
    return `<g${go} data-tip="${esc(d.label)}: ${fmtN(d.value)}"><rect class="b vb" x="${x}" y="${y}" width="${bw * .64}" height="${Math.max(h, 1)}" rx="4" fill="${c}" style="animation-delay:${i * 35}ms"></rect>
      <text x="${x + bw * .32}" y="${H - pb + 14}" text-anchor="${rot ? "end" : "middle"}" ${rot ? `transform="rotate(-35 ${x + bw * .32} ${H - pb + 14})"` : ""}>${esc(trunc(d.label, 14))}</text></g>`;
  }).join("")}</svg>`;
}
function line(data, o = {}) {
  if (data.length < 2) return vbar(data, o);
  const W = 600, H = o.h || 220, pb = 46, pt = 16, pl = 34, pr = 10, max = Math.max(...data.map(d => d.value), 1);
  const X = i => pl + (W - pl - pr) * i / (data.length - 1), Y = v => pt + (H - pb - pt) * (1 - v / max);
  const pts = data.map((d, i) => [X(i), Y(d.value)]), path = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const c = o.color || PAL[1], id = "g" + Math.random().toString(36).slice(2, 8);
  let g = "";
  for (let k = 0; k <= 4; k++) { const y = pt + (H - pb - pt) * (1 - k / 4); g += `<line class="grid" x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${y + 4}" text-anchor="end">${Math.round(max * k / 4)}</text>`; }
  const rot = data.length > 8;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}"><defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${c}" stop-opacity=".25"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></linearGradient></defs>${g}
    <path class="area" d="${path} L${X(data.length - 1)},${H - pb} L${X(0)},${H - pb} Z" fill="url(#${id})"/>
    <path class="ln" d="${path}" fill="none" stroke="${c}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
    ${pts.map((p, i) => `<g ${o.go ? `data-go="${esc(o.go(data[i]))}" style="cursor:pointer"` : ""} data-tip="${esc(data[i].label)}: ${fmtN(data[i].value)}"><circle class="dot" cx="${p[0]}" cy="${p[1]}" r="4.5" fill="#fff" stroke="${c}" stroke-width="2.5" style="animation-delay:${800 + i * 40}ms"/>
      <text x="${p[0]}" y="${H - pb + 16}" text-anchor="${rot ? "end" : "middle"}" ${rot ? `transform="rotate(-35 ${p[0]} ${H - pb + 16})"` : ""}>${esc(trunc(data[i].label, 14))}</text></g>`).join("")}</svg>`;
}
function donut(data, o = {}) {
  data = data.filter(d => d.value > 0);
  const tot = data.reduce((a, d) => a + d.value, 0);
  if (!tot) return '<div class="empty">No data</div>';
  const S = o.size || 150, r = S / 2 - 12, C = 2 * Math.PI * r;
  let acc = 0;
  const segs = data.map((d, i) => {
    const len = C * d.value / tot, c = o.colors ? o.colors(d, i) : PAL[i % PAL.length];
    const s = `<circle class="seg" cx="${S / 2}" cy="${S / 2}" r="${r}" fill="none" stroke="${c}" stroke-width="20" stroke-dasharray="0 ${C}" stroke-dashoffset="${-acc}"
      data-len="${len}" data-c="${C}" data-tip="${esc(label(d.label))}: ${fmtN(d.value)} (${Math.round(100 * d.value / tot)}%)" ${o.go ? `data-go="${esc(o.go(d))}" style="cursor:pointer"` : ""}/>`;
    acc += len; return s;
  }).join("");
  return `<div class="donut-wrap"><div style="position:relative;width:${S}px;height:${S}px;flex:none"><svg width="${S}" height="${S}" viewBox="0 0 ${S} ${S}" class="chart donut" style="transform:rotate(-90deg)">${segs}</svg>
    <div style="position:absolute;inset:0;display:grid;place-items:center;text-align:center;pointer-events:none"><div><div style="font-weight:700;font-size:22px;line-height:1">${fmtN(tot)}</div><div class="sub" style="font-size:11px">total</div></div></div></div>
    <div class="legend" style="flex:1">${data.map((d, i) => `<div><i style="background:${o.colors ? o.colors(d, i) : PAL[i % PAL.length]}"></i><span>${esc(label(d.label))}</span><b>${fmtN(d.value)}</b></div>`).join("")}</div></div>`;
}
function radar(labels, series, o = {}) {
  const S = o.size || 320, cx = S / 2, cy = S / 2, R = S / 2 - 54, n = labels.length, max = o.max || 10;
  const P = (i, v) => { const a = -Math.PI / 2 + 2 * Math.PI * i / n; return [cx + R * v / max * Math.cos(a), cy + R * v / max * Math.sin(a)]; };
  let g = "";
  for (let k = 1; k <= 5; k++) g += `<polygon points="${labels.map((_, i) => P(i, max * k / 5).join(",")).join(" ")}" fill="none" class="grid"/>`;
  labels.forEach((l, i) => { const [x, y] = P(i, max), [lx, ly] = P(i, max * 1.17); g += `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" class="grid"/><text x="${lx}" y="${ly + 4}" text-anchor="${Math.abs(lx - cx) < 8 ? "middle" : lx > cx ? "start" : "end"}" class="lbl">${esc(trunc(label(l), 18))}</text>`; });
  const sv = series.map((s, j) => {
    const pts = s.values.map((v, i) => P(i, v ?? 0).join(",")).join(" "), c = s.color || PAL[j];
    return `<g style="transform-origin:${cx}px ${cy}px;animation:pop .7s ${j * 120}ms cubic-bezier(.2,.8,.2,1) both"><polygon points="${pts}" fill="${c}" fill-opacity="${s.fill ?? .18}" stroke="${c}" stroke-width="2" ${s.dash ? 'stroke-dasharray="4 4"' : ""}/>
      ${s.values.map((v, i) => { const [x, y] = P(i, v ?? 0); return `<circle cx="${x}" cy="${y}" r="3.5" fill="${c}" data-tip="${esc(s.name)} · ${esc(label(labels[i]))}: ${v ?? "n/a"}"/>`; }).join("")}</g>`;
  }).join("");
  return `<svg class="chart" viewBox="0 0 ${S} ${S}" style="max-width:${S + 60}px;margin:auto">${g}${sv}</svg>
   ${series.length > 1 ? `<div class="legend" style="flex-direction:row;flex-wrap:wrap;gap:14px;justify-content:center">${series.map((s, j) => `<div><i style="background:${s.color || PAL[j]}"></i><span>${esc(s.name)}</span></div>`).join("")}</div>` : ""}`;
}
function scatter(pts, o = {}) {
  if (!pts.length) return '<div class="empty">No data</div>';
  const W = 600, H = 240, pl = 40, pb = 34, pt = 12, pr = 12;
  const xmax = Math.max(...pts.map(p => p.x), 1), ymin = Math.floor(Math.min(...pts.map(p => p.y)) / 5) * 5, ymax = Math.ceil(Math.max(...pts.map(p => p.y)) / 5) * 5;
  const X = v => pl + (W - pl - pr) * v / xmax, Y = v => pt + (H - pb - pt) * (1 - (v - ymin) / Math.max(ymax - ymin, 1));
  let g = "";
  for (let k = 0; k <= 4; k++) { const v = ymin + (ymax - ymin) * k / 4, y = Y(v); g += `<line class="grid" x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${y + 4}" text-anchor="end">${Math.round(v)}</text>`; }
  g += `<text x="${W / 2}" y="${H - 4}" text-anchor="middle">${esc(o.xlabel || "")}</text>`;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}">${g}${pts.map((p, i) => `<circle class="dot" cx="${X(p.x) + (Math.sin(i * 7.3) * 4)}" cy="${Y(p.y)}" r="5" fill="${o.color ? o.color(p) : PAL[0]}" fill-opacity=".75"
     data-tip="${esc(p.name)}: score ${p.y}, ${p.x} look-alikes" ${o.go ? `data-go="${esc(o.go(p))}" style="cursor:pointer"` : ""} style="animation-delay:${i * 6}ms"/>`).join("")}</svg>`;
}
function ring(score, size = 64, max = 100) {
  const r = size / 2 - 6, C = 2 * Math.PI * r, v = isNil(score) ? 0 : score, c = v >= 65 ? "#059669" : v >= 55 ? "#4f46e5" : v >= 45 ? "#f59e0b" : "#ef4444";
  return `<div class="ring" style="width:${size}px;height:${size}px"><svg width="${size}" height="${size}"><circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="#eef2f7" stroke-width="6"/>
    <circle class="fg" cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${c}" stroke-width="6" stroke-linecap="round" stroke-dasharray="${C}" stroke-dashoffset="${C}" data-off="${C * (1 - v / max)}"/></svg>
    <div class="v" style="font-size:${Math.round(size * .28)}px">${isNil(score) ? "n/a" : esc(score)}</div></div>`;
}
function afterRender(root) {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    root.querySelectorAll(".ring circle.fg").forEach(e => e.style.strokeDashoffset = e.dataset.off);
    root.querySelectorAll("circle.seg").forEach((e, i) => { e.style.transition = `stroke-dasharray .9s ${i * 60}ms cubic-bezier(.2,.8,.2,1), transform .2s`; e.style.strokeDasharray = `${e.dataset.len} ${e.dataset.c}`; });
    root.querySelectorAll("[data-count]").forEach(e => {
      const t = +e.dataset.count, t0 = performance.now(), d = 900;
      const step = now => { const p = Math.min(1, (now - t0) / d), v = Math.round(t * (1 - Math.pow(1 - p, 3))); e.textContent = v.toLocaleString("en-IN"); if (p < 1) requestAnimationFrame(step); };
      requestAnimationFrame(step);
    });
  }));
}

/* ---------------- tooltip and click delegation ---------------- */
const tip = document.getElementById("tip");
document.addEventListener("mousemove", e => {
  const t = e.target.closest && e.target.closest("[data-tip]");
  if (!t) { tip.style.opacity = 0; return; }
  tip.textContent = t.dataset.tip; tip.style.opacity = 1;
  const x = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8);
  tip.style.left = x + "px"; tip.style.top = (e.clientY + 16) + "px";
});
document.addEventListener("click", e => {
  const t = e.target.closest && e.target.closest("[data-go]");
  if (t && !e.target.closest("a")) { e.preventDefault(); location.hash = t.dataset.go; }
});

/* ---------------- shared UI ---------------- */
const card = (title, body, extra = "", delay = 0) => `<div class="card anim" style="animation-delay:${delay}ms">${title ? `<h2>${esc(title)}</h2>` : ""}${body}${extra}</div>`;
const kpi = (l, v, frac, delay = 0) => `<div class="card kpi anim" style="animation-delay:${delay}ms"><div class="n" data-count="${+v || 0}">0</div><div class="l">${esc(l)}</div>${frac !== undefined ? `<div class="bar-mini"><i style="width:${Math.round(100 * frac)}%"></i></div>` : ""}</div>`;
const searchBox = (id, val, ph) => `<div class="search"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input id="${id}" value="${esc(val)}" placeholder="${esc(ph)}"></div>`;
const select = (id, val, opts) => `<select id="${id}">${opts.map(([v, l]) => `<option value="${esc(v)}" ${String(val) === String(v) ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
const seg = (id, val, opts) => `<div class="seg" id="${id}">${opts.map(([v, l]) => `<button data-v="${esc(v)}" class="${val === v ? "on" : ""}">${esc(l)}</button>`).join("")}</div>`;
function pager(total, page, size, fn) {
  const pages = Math.max(1, Math.ceil(total / size));
  if (pages <= 1) return `<div class="pager"><span class="sub">${fmtN(total)} results</span></div>`;
  const nums = new Set([0, pages - 1, page - 1, page, page + 1].filter(p => p >= 0 && p < pages));
  let last = -1, btns = "";
  [...nums].sort((a, b) => a - b).forEach(p => { if (p - last > 1) btns += `<button disabled>…</button>`; btns += `<button class="${p === page ? "on" : ""}" onclick="${fn}(${p})">${p + 1}</button>`; last = p; });
  return `<div class="pager"><span class="sub">${fmtN(page * size + 1)} to ${fmtN(Math.min(total, (page + 1) * size))} of ${fmtN(total)}</span>
    <div class="pages"><button ${page ? "" : "disabled"} onclick="${fn}(${page - 1})">Previous</button>${btns}<button ${page < pages - 1 ? "" : "disabled"} onclick="${fn}(${page + 1})">Next</button></div></div>`;
}
function sortableTable(cols, rows, st, onSort, rowGo) {
  const head = cols.map((c, i) => c.sort ? `<th class="sort ${c.num ? "num" : ""}" onclick="${onSort}(${i})">${esc(c.label)}<span class="arr">${st.k === i ? (st.d > 0 ? "▲" : "▼") : ""}</span></th>` : `<th class="${c.num ? "num" : ""}">${esc(c.label)}</th>`).join("");
  const body = rows.map((r, j) => `<tr ${rowGo ? `class="click" data-go="${esc(rowGo(r))}"` : ""} style="animation-delay:${Math.min(j, 20) * 15}ms">${cols.map(c => `<td class="${c.num ? "num" : ""} ${c.nw ? "nw" : ""}">${c.html(r)}</td>`).join("")}</tr>`).join("")
    || `<tr><td colspan="${cols.length}" class="empty">No results</td></tr>`;
  return `<div class="tbl"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}
function sortRows(rows, cols, st) {
  if (st.k === null || !cols[st.k] || !cols[st.k].sort) return rows;
  const g = cols[st.k].sort;
  return rows.slice().sort((a, b) => { const x = g(a), y = g(b); if (isNil(x)) return 1; if (isNil(y)) return -1; return (x > y ? 1 : x < y ? -1 : 0) * st.d; });
}
const decisionPill = d => pill(label(d), d);
function onInput(id, fn, delay = 250) { const el = document.getElementById(id); if (!el) return; let t; el.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => fn(el.value), delay); }); }
function onChange(id, fn) { const el = document.getElementById(id); if (el) el.addEventListener("change", () => fn(el.type === "checkbox" ? el.checked : el.value)); }
function onSeg(id, fn) { const el = document.getElementById(id); if (el) el.querySelectorAll("button").forEach(b => b.addEventListener("click", () => fn(b.dataset.v))); }

/* ---------------- router ---------------- */
const NAV = [["", "Overview"], ["v3", "Top ideas"], ["research", "Research"], ["yc", "YC 2020 to 2026"], ["market", "Market ideas (v2)"], ["ideas", "Earlier ideas"], ["companies", "Companies"], ["compare", "Compare"], ["evidence", "Evidence"], ["acquisitions", "Acquisitions"]];
function parseHash() {
  const h = decodeURIComponent(location.hash.replace(/^#\/?/, "")), [path, qs] = h.split("?");
  const parts = path.split("/").filter(Boolean), params = Object.fromEntries(new URLSearchParams(qs || ""));
  return {parts, params};
}
function setQuery(params) {
  const {parts} = parseHash(), q = new URLSearchParams(Object.entries(params).filter(([, v]) => !isNil(v) && v !== false)).toString();
  history.replaceState(null, "", "#/" + parts.join("/") + (q ? "?" + q : ""));
}
function nav(active) { document.getElementById("nav").innerHTML = NAV.map(([p, l]) => `<a href="#/${p}" class="${active === p ? "on" : ""}">${l}</a>`).join("") + (STATIC ? `<a href="reports/index.html">Reports</a>` : ""); }
async function route() {
  POST.length = 0;
  const {parts, params} = parseHash(), m = document.getElementById("main");
  const top = parts[0] || "";
  nav(NAV.some(([p]) => p === top) ? top : "");
  const R = {"": Overview, v3: parts[1] ? () => V3IdeaPage(parts[1]) : () => V3Page(params), research: ResearchPage, yc: YcPage, market: parts[1] ? () => MarketIdeaPage(parts[1]) : () => MarketPage(params), ideas: parts[1] ? () => IdeaPage(parts[1]) : () => Ideas(params), companies: parts[1] ? () => CompanyPage(parts[1]) : () => Companies(params),
    compare: () => Compare(params), evidence: () => Evidence(params), acquisitions: () => Acquisitions(params)};
  const fn = R[top] || Overview;
  try { m.innerHTML = `<div class="page">${await fn()}</div>`; } catch (e) { m.innerHTML = `<div class="page"><div class="card empty">${esc(e.message)}</div></div>`; }
  afterRender(m);
  (POST.shift() || (() => {}))();
}
const POST = [];
window.addEventListener("hashchange", () => { route(); window.scrollTo({top: 0}); });

/* ---------------- Overview ---------------- */
async function Overview() {
  const [o, s, mk] = await Promise.all([api("/api/overview"), api("/api/stats"), api("/api/market-stats")]), n = o.counts;
  const targets = Object.entries(o.targets || {}).filter(([, v]) => typeof v.target === "number" && typeof v.actual === "number");
  return `<div class="ph"><div><h1>Research overview</h1><div class="sub">Research as of ${unk(o.research_as_of)}</div></div></div>
  ${mk.n ? marketBanner(mk) : ""}
  <div class="g g4">${kpi("Ideas scored", n.ideas, n.test / Math.max(n.ideas, 1), 0)}${kpi("Worth testing", n.test, n.test / Math.max(n.ideas, 1), 60)}
   ${kpi("Companies tracked", n.companies, n.profiled / Math.max(n.companies, 1), 120)}${kpi("Sources read in full", n.opened, n.opened / Math.max(n.sources, 1), 180)}</div>
  <div class="g g21">${card("Idea score distribution", vbar(s.ideas.score_hist, {color: PAL[0], go: () => "#/ideas?view=all"}), "", 100)}
   ${card("Decisions", donut(s.ideas.by_decision, {colors: d => d.label === "test" ? "#10b981" : "#ef4444", go: d => `#/ideas?view=${d.label}`}), "", 160)}</div>
  <div class="g g2">${card("Top ideas", `<div class="list">${o.top.map(i => `<div class="it" data-go="#/ideas/${esc(i.idea_id)}" style="cursor:pointer">${ring(i.score_value, 44)}
     <div style="flex:1;min-width:0"><div class="t-name">${esc(i.name)}</div><div class="sub">${esc(i.idea_id)} · ${esc(label(i.origin))}</div></div>${pill(i.band, "band")}${decisionPill(i.decision)}</div>`).join("")}</div>`, "", 200)}
   ${card("Why ideas fail gates", hbar(s.ideas.gate_fail.map(d => ({...d, label: label(d.label)})), {color: "#ef4444", labelW: 190}), "", 240)}</div>
  <div class="g g2">${card("YC B2B companies by batch", line(s.companies.yc_by_batch, {go: d => `#/companies?cohort=${encodeURIComponent(d.label)}`}), "", 280)}
   ${card("Companies by inferred workflow", hbar(s.companies.yc_by_cluster.slice(0, 10), {color: PAL[1]}), "", 320)}</div>
  <div class="g g3">${card("Evidence access", donut(s.evidence.by_access, {go: () => "#/evidence?tab=sources"}), "", 360)}
   ${card("Acquisitions by status", donut(s.acquisitions.by_status, {go: d => `#/acquisitions?status=${d.label}`}), "", 400)}
   ${card("Ideas by origin", donut(s.ideas.by_origin, {go: d => `#/ideas?view=${d.label.startsWith("Agentic") ? "agentic" : "original"}`}), "", 440)}</div>
  <div class="g g2">${card("Coverage against targets", targets.map(([k, v]) => `<div class="dimrow" style="grid-template-columns:1fr 160px 90px"><span class="clip" data-tip="${esc(k)}">${esc(k)}</span>
     <div class="track"><i style="width:${Math.min(100, Math.round(100 * v.actual / Math.max(v.target, 1)))}%"></i></div><span class="num sub">${fmtN(v.actual)} / ${fmtN(v.target)}</span></div>`).join(""), "", 480)}
   ${card("Open research gaps", `<ul class="clean">${(o.gaps || []).map(g => `<li>${esc(g)}</li>`).join("")}</ul>${o.next_action ? `<h3 style="margin-top:16px">Next step</h3><div>${esc(o.next_action)}</div>` : ""}`, "", 520)}</div>`;
}

/* ---------------- v3: 20-judge venture panel ---------------- */
const VS = {view: "q90", q: "", mode: "cards", page: 0, tk: null, td: 1};
const pillQ = p => p.qualifies ? pill("Panel 90+", "pass") : pill(`${p.mean}`, "tag");
const V3_COLS = [
  {label: "Rank", num: 1, sort: r => r.rank, html: r => fmtN(r.rank)},
  {label: "Idea", sort: r => r.title, html: r => `<div class="t-name">${esc(r.title)}</div><div class="sub clip m">${esc(r.name)}</div>`},
  {label: "Panel", num: 1, sort: r => r.panel.mean, html: r => `<b>${esc(r.panel.mean)}</b>`},
  {label: "Lowest judge", num: 1, sort: r => r.panel.min, html: r => esc(r.panel.min)},
  {label: "Judges 90+", num: 1, sort: r => r.panel.n_ge90, html: r => `${r.panel.n_ge90} of ${r.panel.n_scored}`},
  {label: "Low-end market", num: 1, sort: r => r.robustness.low_end_market, html: r => esc(r.robustness.low_end_market)},
  {label: "Founder fit", num: 1, sort: r => r.founder_fit, html: r => unk(r.founder_fit, "n/a")},
  {label: "Market", sort: r => r.market, html: r => clip(r.market, "s")},
  {label: "Best analog", sort: r => r.best_analog, html: r => unk(r.best_analog, "None")},
];
function v3Card(i, j) {
  return `<div class="card icard anim" data-go="#/v3/${esc(i.idea_id)}" style="animation-delay:${j * 25}ms">
   <div class="top"><div style="text-align:center">${ring(i.panel.mean, 58)}<div class="sub" style="font-size:10px">20-judge panel</div></div>
    <div style="min-width:0"><div class="ttl">${esc(i.title)}</div><div class="sub clip">${esc(i.name)}</div>
    <div class="meta">${pill(`Rank ${i.rank}`, "tag")}${pillQ(i.panel)}${pill(`${i.panel.n_ge90} of ${i.panel.n_scored} judges 90+`, "tag")}${i.upgrades ? pill(`From ${i.upgrades}`, "tag") : pill("New", "tag")}</div></div></div>
   <div class="prop">${esc(i.revolution)}</div>
   <div class="dbars">${i.judges.map((x, n) => `<i style="height:${x.score ?? 0}%;animation-delay:${150 + n * 25}ms;${x.score === null ? "opacity:.2" : x.score < 80 ? "background:#f59e0b" : ""}" data-tip="${esc(x.id)}: ${x.score ?? "abstained"}"></i>`).join("")}</div>
   <div class="foot"><span>${esc(trunc(i.market || "", 26))}</span><span>${esc(i.best_analog || "no analog")}</span><span>Founder fit ${unk(i.founder_fit, "n/a")}</span></div></div>`;
}
function v3Page(p) { VS.page = p; route(); window.scrollTo({top: 0, behavior: "smooth"}); }
function v3Sort(i) { VS.td = VS.tk === i ? -VS.td : 1; VS.tk = i; VS.page = 0; route(); }
async function V3Page(params) {
  Object.assign(VS, {view: params.view || VS.view, q: params.q ?? VS.q, mode: params.mode || VS.mode});
  const [all, s] = await Promise.all([api("/api/v3/ideas"), api("/api/v3/summary")]);
  const keep = i => VS.view === "all" || (VS.view === "q90" && i.panel.qualifies) || (VS.view === "strict" && i.panel.qualifies && i.panel.min >= 80)
    || (VS.view === "robust" && i.robustness.low_end_market >= 90) || (VS.view === "below" && !i.panel.qualifies);
  const ql = VS.q.toLowerCase();
  const rows = all.filter(keep).filter(i => !ql || (i.title + " " + i.name + " " + i.buyer + " " + (i.market || "") + " " + (i.best_analog || "") + " " + i.themes.join(" ")).toLowerCase().includes(ql));
  const size = VS.mode === "cards" ? 24 : 50, page = Math.min(VS.page, Math.max(0, Math.ceil(rows.length / size) - 1));
  const view = VS.mode === "cards" ? rows.slice(page * size, (page + 1) * size) : sortRows(rows, V3_COLS, {k: VS.tk, d: VS.td}).slice(page * size, (page + 1) * size);
  POST.push(() => {
    onSeg("vv", v => { VS.view = v; VS.page = 0; setQuery({view: v, q: VS.q, mode: VS.mode}); route(); });
    onSeg("vm", v => { VS.mode = v; VS.page = 0; setQuery({view: VS.view, q: VS.q, mode: v}); route(); });
    onInput("vq", v => { VS.q = v; VS.page = 0; setQuery({view: VS.view, q: v, mode: VS.mode}); route().then(() => { const e = document.getElementById("vq"); e.focus(); e.setSelectionRange(v.length, v.length); }); });
  });
  const jn = s.judge_names || {};
  const body = VS.mode === "cards" ? `<div class="cards">${view.map((i, j) => v3Card(i, j)).join("") || '<div class="card empty">No ideas match</div>'}</div>`
    : sortableTable(V3_COLS, view, {k: VS.tk, d: VS.td}, "v3Sort", r => `#/v3/${r.idea_id}`);
  return `<div class="ph"><div><h1>Top ideas: 20-judge panel</h1><div class="sub">${fmtN(rows.length)} of ${fmtN(all.length)} candidates. Rubric fixed before scoring (SHA-256 ${esc((s.rubric_sha256 || "").slice(0, 12))}). Judges are synthetic rules applied to sourced evidence.</div></div><a href="#/research"><button>Research library</button></a></div>
  <div class="card anim" style="margin-bottom:16px;border-left:4px solid #f59e0b"><b>${s.qualifying_90} of ${s.candidates} candidates reach a panel average of 90 or higher.</b>
   <div class="sub" style="margin-top:6px">${s.robust_low_end_market_90} stay at 90+ with the lowest market estimates. ${s.robust_one_notch_worse_90} stay at 90+ if every judgment call is one notch worse. ${s.every_judge_80_plus_and_90} have every judge at 80+. None is validated with buyers.</div></div>
  <div class="g g4">${kpi("Panel 90 or higher", s.qualifying_90, s.qualifying_90 / s.candidates, 0)}${kpi("Candidates scored", s.candidates, undefined, 60)}${kpi("Analyst predictions used", s.evidence_counts.predictions, undefined, 120)}${kpi("Studies used", s.evidence_counts.studies, undefined, 180)}</div>
  <div class="g g2">${card("Panel score distribution", vbar(s.hist || [], {color: PAL[0]}))}
   ${card("Average score by judge (all candidates)", hbar(Object.entries(s.judge_means || {}).map(([k, v]) => ({label: `${k} ${jn[k] || ""}`, value: v})), {color: PAL[1], labelW: 250, max: 100, fmt: v => v}))}</div>
  <div class="g g2">${card("Themes of the ideas at 90+", hbar(s.by_theme || [], {color: PAL[2], labelW: 190}))}
   ${card("YC business-facing companies by industry, 2020 to 2026", hbar(((s.yc_industry || {}).industries || []).slice(0, 8).map(d => ({label: d.name, value: d.total})), {color: PAL[3], labelW: 200}), '<div class="sub">Per-batch growth is on the YC page.</div>')}</div>
  <div class="toolbar">${seg("vv", VS.view, [["q90", "Panel 90+"], ["strict", "90+ and every judge 80+"], ["robust", "90+ at low-end market"], ["below", "Below 90"], ["all", "All candidates"]])}${searchBox("vq", VS.q, "Search ideas, buyers, analogs, themes")}
   <span class="spacer"></span>${seg("vm", VS.mode, [["cards", "Cards"], ["table", "Table"]])}</div>
  ${body}${pager(rows.length, page, size, "v3Page")}`;
}
const VT = {tab: "judges"};
async function V3IdeaPage(id) {
  const x = await api(`/api/v3/ideas/${encodeURIComponent(id)}`), i = x.idea, p = i.panel, m = i.market, ys = i.yc_signal;
  const tabs = [["judges", "20 judges"], ["analogs", `Inspired by (${i.analogs.length})`], ["analysts", `Analyst predictions (${x.predictions.length})`], ["studies", `Studies (${x.studies.length})`],
    ["market", "Market"], ["yc", `YC and Antler (${ys.yc_total + ys.antler})`], ["evidence", `Evidence (${x.claims.length})`]];
  POST.push(() => { document.querySelectorAll("#vtabs button").forEach(b => b.addEventListener("click", () => { VT.tab = b.dataset.v; route(); })); });
  let tab = "";
  if (VT.tab === "judges") tab = `<div class="g g2" style="margin:0"><div>${hbar(i.judges.map(j => ({label: `${j.id} ${j.name}`, value: j.score ?? 0})), {max: 100, labelW: 250, color: PAL[0], fmt: v => v || "abstained"})}</div>
     <div class="tbl" style="max-height:640px"><table><thead><tr><th>Judge</th><th class="num">Score</th><th>Evidence used</th></tr></thead><tbody>${i.judges.map(j => `<tr><td class="nw" data-tip="${esc(j.asks)}">${esc(j.id)} ${esc(j.name)}</td><td class="num">${j.abstained ? '<span class="unk">abstained</span>' : esc(j.score)}</td><td>${clip(j.evidence)}</td></tr>`).join("")}</tbody></table></div></div>`;
  if (VT.tab === "analogs") tab = i.analogs.length ? i.analogs.map(a => `<div class="card anim" style="margin-bottom:12px"><div style="display:flex;gap:12px;align-items:center;margin-bottom:10px">${avatar(a.company, 40)}<div><div class="t-name" style="font-size:16px">${esc(a.company)}</div>
      <div>${pill(a.relevance, a.relevance === "direct" ? "pass" : "tag")}${a.exit ? pill("Acquired", "band") : ""}${pill(`As of ${a.as_of || "n/a"}`, "tag")}</div></div></div>
      <dl class="kv"><dt>Funding or deal</dt><dd>${unk(a.funding)}</dd><dt>What it does</dt><dd>${unk(a.does)}</dd><dt>How it works</dt><dd>${unk(a.how)}</dd><dt>What is unique</dt><dd>${unk(a.unique)}</dd><dt>Why it was funded</dt><dd>${unk(a.why_funded)}</dd>
      <dt>Sources</dt><dd>${(a.urls || []).map(u => `<div><a href="${safeUrl(u)}" target="_blank" rel="noopener noreferrer">${esc(trunc(u.replace(/^https?:\/\//, ""), 90))}</a></div>`).join("")}</dd></dl></div>`).join("")
    : '<div class="empty">No funded analog was found for this idea.</div>';
  const plist = arr => `<div class="list">${arr.map(e => `<div class="it"><div style="min-width:0"><div>${esc(e.statement || e.finding)}</div><div class="sub"><a href="${safeUrl(e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.org || e.title || "source")}</a>${e.stance ? ` · ${esc(e.stance)}` : ""}${e.design ? ` · ${esc(e.design)}, ${esc(e.direction)}${e.effect_pct !== null && e.effect_pct !== undefined ? `, ${esc(e.effect_pct)}%` : ""}` : ""} · ${esc(e.confidence || "")} confidence</div></div></div>`).join("") || '<div class="empty">None matched.</div>'}</div>`;
  if (VT.tab === "analysts") tab = plist(x.predictions);
  if (VT.tab === "studies") tab = `<p class="sub">Task type: ${esc(i.task_type)}. Research level ${esc(i.research_level)}.</p>${plist(x.studies)}`;
  if (VT.tab === "market") tab = m ? `<h3>${esc(m.name)}</h3>${hbar(m.estimates.map(e => ({label: e.publisher, value: e.size_usd_b})), {fmt: money, labelW: 220, color: PAL[1]})}
     <p class="sub">Median ${money(m.median)}, range ${money(m.min)} to ${money(m.max)} (${esc(m.spread_x)}x apart), median growth ${esc(m.cagr_median)}% a year.${m.conservative ? " Estimates differ by more than 20x, so the lowest figures are used." : ""}</p>
     ${i.labor.length ? `<h3>US labor in play</h3>${i.labor.map(o => `<div>${esc(o.title)}: ${fmtN(o.employment)} jobs × ${fmtN(o.median_pay)} median pay = ${money(o.wage_bill_usd_b)}</div>`).join("")}` : '<p class="sub">Labor-spend judge abstained: BLS job counts for these occupations could not be fetched.</p>'}` : '<div class="empty">No sourced market.</div>';
  if (VT.tab === "yc") tab = `<p class="sub">${ys.yc_total} YC matches (2020 to 2023: ${ys.yc_early}, 2024 to 2026: ${ys.yc_late}), ${ys.antler} Antler. Keywords: ${esc((ys.keywords_used || []).join(", "))}. Matching is keyword inference on company descriptions.</p>
     ${ys.peers.length ? `<div class="co-grid">${ys.peers.map(c => `<div class="co-card">${avatar(c.name)}<div style="min-width:0"><div class="t-name">${esc(c.name)}</div><div class="sub">${esc(c.cohort)} · ${esc(c.status || "")}</div><div class="sub clip">${esc(c.one_liner || "")}</div></div></div>`).join("")}</div>` : '<div class="empty">No matching companies.</div>'}`;
  if (VT.tab === "evidence") tab = `<div class="list">${x.claims.map(c => `<div class="it"><div style="min-width:0"><div>${esc(typeof c.value === "object" ? JSON.stringify(c.value) : c.value)}</div><div class="sub">${esc(c.subject)} · ${esc(label(c.evidence_type))} · ${esc(c.confidence)} confidence · ${esc(c.claim_id)}</div></div></div>`).join("")}</div>`;
  const f = i.fields;
  return `<a class="back" href="#/v3">← Top ideas</a>
  <div class="card anim"><div class="hero"><div style="display:flex;gap:14px"><div style="text-align:center">${ring(p.mean, 100)}<div class="sub">Panel (${p.n_scored} judges)</div></div><div style="text-align:center">${ring(i.founder_fit.score, 100)}<div class="sub">Founder fit</div></div></div>
   <div style="min-width:0"><h1>${esc(i.title)}</h1><div class="sub" style="margin-bottom:8px">${esc(i.name)}</div>
    <div style="margin-bottom:10px">${pill(`Rank ${i.rank}`, "tag")}${pill(i.idea_id, "tag")}${pillQ(p)}${pill(`Lowest judge ${p.min}`, p.min >= 80 ? "pass" : "fail")}${i.upgrades ? pill(`Upgrades ${i.upgrades}`, "tag") : ""}${pill("Unvalidated", "tag")}</div>
    <p><b>The revolution:</b> ${esc(i.revolution)}</p><p>${esc(i.agent_does.charAt(0).toUpperCase() + i.agent_does.slice(1))}. Human step: ${esc(i.human_gate)}.</p></div></div></div>
  <div class="g g4" style="margin-top:16px;grid-template-columns:repeat(5,minmax(0,1fr))">${[["Buyer", i.buyer], ["Price a month", "$" + fmtN(i.price_usd_month)], ["Low-end market score", i.robustness.low_end_market], ["Judgments one notch worse", i.robustness.judgments_one_notch_worse], ["Judges at 90+", `${p.n_ge90} of ${p.n_scored}`]].map(([l, v], n) => `<div class="card kpi anim" style="animation-delay:${n * 50}ms"><div class="l">${esc(l)}</div><div style="font-weight:600;font-size:15px;margin-top:4px">${unk(v, "n/a")}</div></div>`).join("")}</div>
  <div class="g g2">${card("Judgment calls (the agent's, before scoring)", `<dl class="kv">${Object.entries(f).map(([k, v]) => `<dt>${esc(label(k))}</dt><dd>${esc(label(v))}</dd>`).join("")}<dt>Incumbent</dt><dd>${esc(i.notes.incumbent)}</dd><dt>Regulation</dt><dd>${esc(i.notes.regulation)}</dd></dl>`)}
   ${card("Risks and fit", `<p><b>Biggest risk:</b> ${esc(i.biggest_risk)}</p><p class="sub">Founder fit: ${esc(i.founder_fit.basis)}</p><p class="sub">Themes: ${esc(i.themes.join(", "))}</p>`)}</div>
  <div class="card anim" style="margin-top:16px"><div class="tabs" id="vtabs">${tabs.map(([v, l]) => `<button data-v="${v}" class="${VT.tab === v ? "on" : ""}">${esc(l)}</button>`).join("")}</div>${tab}</div>`;
}
const RS = {tab: "predictions"};
async function ResearchPage() {
  const lib = await api("/api/v3/library");
  POST.push(() => { document.querySelectorAll("#rtabs button").forEach(b => b.addEventListener("click", () => { RS.tab = b.dataset.v; route(); })); });
  const tabs = [["predictions", `Analyst predictions (${lib.predictions.length})`], ["studies", `Studies (${lib.studies.length})`], ["markets", `Markets (${lib.markets.length})`], ["analogs", `Funded companies (${lib.analogs.length})`]];
  const row = (cells) => `<tr>${cells.map(c => `<td>${c}</td>`).join("")}</tr>`;
  let body = "";
  if (RS.tab === "predictions") body = `<div class="tbl"><table><thead><tr><th>Source</th><th>Prediction</th><th>Stance</th><th>Themes</th></tr></thead><tbody>${lib.predictions.map(p => row([`<a href="${safeUrl(p.url)}" target="_blank" rel="noopener noreferrer">${esc(p.org || "")}</a>`, clip(p.statement), pill(p.stance || "", p.stance === "warning" ? "fail" : "pass"), esc((p.themes || []).join(", "))])).join("")}</tbody></table></div>`;
  if (RS.tab === "studies") body = `<div class="tbl"><table><thead><tr><th>Study</th><th>Task</th><th>Design</th><th class="num">Effect</th><th>Finding</th></tr></thead><tbody>${lib.studies.map(p => row([`<a href="${safeUrl(p.url)}" target="_blank" rel="noopener noreferrer">${esc(trunc(p.title || "", 60))}</a><div class="sub">${esc(p.authors || "")} ${esc(p.year || "")}</div>`, esc(label(p.task_type)), esc(p.design), isNil(p.effect_pct) ? "n/a" : esc(p.effect_pct) + "%", clip(p.finding)])).join("")}</tbody></table></div>`;
  if (RS.tab === "markets") body = `<div class="tbl"><table><thead><tr><th>Category</th><th class="num">Median</th><th class="num">Range</th><th class="num">Estimates</th><th class="num">CAGR</th></tr></thead><tbody>${lib.markets.slice().sort((a, b) => b.median - a.median).map(m => row([esc(m.name) + (m.conservative ? ' <span class="sub">(lowest used)</span>' : ""), money(m.median), `${money(m.min)} to ${money(m.max)}`, esc(m.n), isNil(m.cagr_median) ? "n/a" : esc(m.cagr_median) + "%"])).join("")}</tbody></table></div>`;
  if (RS.tab === "analogs") body = `<div class="tbl"><table><thead><tr><th>Company</th><th>What it does</th><th>Funding or deal</th><th>As of</th></tr></thead><tbody>${lib.analogs.slice().sort((a, b) => (b.val_b || 0) - (a.val_b || 0)).map(a => row([`<b>${esc(a.company)}</b>${a.exit ? " " + pill("Acquired", "band") : ""}`, clip(a.does), clip(a.funding), esc(a.as_of || "")])).join("")}</tbody></table></div>`;
  return `<div class="ph"><div><h1>Research library</h1><div class="sub">Everything the 20 judges can see. Figures come from search snippets and public pages retrieved 2026-11-21; no paid report was opened.</div></div></div>
  <div class="card anim"><div class="tabs" id="rtabs">${tabs.map(([v, l]) => `<button data-v="${v}" class="${RS.tab === v ? "on" : ""}">${esc(l)}</button>`).join("")}</div>${body}</div>`;
}

/* ---------------- YC 2020 to 2026 and how AI is changing buying ---------------- */
async function YcPage() {
  const [t, ev] = await Promise.all([api("/api/yc-trends"), api("/api/ai-evidence")]), py = t.per_year, yrs = t.years;
  const cg = t.cluster_growth.filter(g => g.multiple !== null && g.early_per_batch >= 0.3 && g.cluster !== "unclassified");
  const cy = Object.entries(t.clusters_by_year).filter(([k]) => k !== "unclassified").slice(0, 14);
  return `<div class="ph"><div><h1>YC 2020 to 2026</h1><div class="sub">${fmtN(t.totals.b2b)} B2B companies in ${fmtN(t.totals.all)} YC companies. Source: yc-oss mirror of the YC directory (publicly launched companies only).</div></div></div>
  <div class="g g4">${kpi("B2B companies, 2020 to 2026", t.totals.b2b, undefined, 0)}${kpi("Mention AI (keyword match)", t.totals.b2b_ai, t.totals.b2b_ai / t.totals.b2b, 60)}
   ${kpi("AI share in 2020 (percent)", Math.round(py[0].ai_share_of_b2b * 100), py[0].ai_share_of_b2b, 120)}${kpi("AI share in 2026 (percent)", Math.round(py[py.length - 1].ai_share_of_b2b * 100), py[py.length - 1].ai_share_of_b2b, 180)}</div>
  <div class="g g2">${card("B2B companies per year", vbar(py.map(y => ({label: String(y.year), value: y.b2b})), {color: PAL[0]}))}
   ${card("Share of B2B companies mentioning AI (percent)", line(py.map(y => ({label: String(y.year), value: Math.round(y.ai_share_of_b2b * 100)})), {color: PAL[2]}), '<div class="sub">Keyword proxy on company text (ai, agent, llm and similar). It overstates real AI products in earlier years.</div>')}</div>
  <div class="g g2">${card("Still active (percent of the cohort)", line(py.map(y => ({label: String(y.year), value: Math.round(y.active_share * 100)})), {color: PAL[1]}), '<div class="sub">Status at the time of the mirror snapshot. Later cohorts have had less time to fail, so this is not a like-for-like survival rate.</div>')}
   ${card("Workflows growing fastest (companies per batch, 2024 to 2026 vs 2020 to 2023)", hbar(cg.slice(0, 10).map(g => ({label: label(g.cluster), value: g.multiple})), {color: PAL[3], labelW: 170, fmt: v => v + "x"}))}</div>
  ${card("Companies by inferred workflow and launch year", `<div class="tbl"><table><thead><tr><th>Workflow</th>${yrs.map(y => `<th class="num">${y}</th>`).join("")}<th class="num">Total</th></tr></thead><tbody>${cy.map(([k, v]) => `<tr><td>${esc(label(k))}</td>${yrs.map(y => `<td class="num">${fmtN(v[y] || 0)}</td>`).join("")}<td class="num"><b>${fmtN(Object.values(v).reduce((a, b) => a + b, 0))}</b></td></tr>`).join("")}</tbody></table></div>`, `<div class="sub" style="margin-top:8px">${esc(t.note)}</div>`)}
  ${card("How AI is changing what companies buy", `<div class="list">${ev.map(e => `<div class="it"><div style="min-width:0"><div>${esc(e.statement)}</div><div class="sub"><a href="${safeUrl(e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.publisher)}</a> · ${esc(label(e.evidence_type))} · ${esc(e.confidence)} confidence</div></div></div>`).join("")}</div>`,
    '<div class="sub" style="margin-top:8px">Adoption is broad but production use is narrower, and Gartner expects many agent projects to be cancelled. Ideas that commit to a measured workflow result with a human approval step fit that evidence best.</div>')}`;
}

/* ---------------- Market-first 100 ---------------- */
const MS = {view: "all", q: "", sort: "market", mode: "cards", page: 0, tk: null, td: 1};
const VIEWS_M = [["all", "All scored"], ["q90", "Score 90 or higher"], ["top", "Top 30 by market"], ["pass", "Pass all tests"], ["rewrite", "Earlier 30 rewritten"], ["new", "New"]];
const TEST_LABELS = {
  serviceable_market_at_least_1b: "Serviceable market at least $1B", analog_valued_at_least_1b: "An analog valued at $1B or more",
  category_growth_at_least_10pct: "Category grows 10% or more a year", needs_at_most_10pct_of_serviceable_for_100m_arr: "$100M ARR needs 10% or less of the serviceable market",
};
const PART_LABELS = {size: "Size", growth: "Growth", analog_proof: "Analog proof", yc_demand: "YC demand", ai_shift: "AI shift", whitespace: "White space"};
const PART_CAPS = {size: 25, growth: 15, analog_proof: 20, yc_demand: 15, ai_shift: 15, whitespace: 10};
const PART_HELP = {size: "Median category size times a 5% serviceable share", growth: "Median yearly growth of the category", analog_proof: "Best funded analog company",
  yc_demand: "YC B2B companies 2020 to 2026 working on this", ai_shift: "Are more of them launching per batch since 2024", whitespace: "Matches launched 2024 to 2026 (fewer is better)"};
const money = v => isNil(v) ? "n/a" : v >= 1 ? "$" + (+v).toFixed(v >= 10 ? 0 : 1) + "B" : "$" + Math.round(v * 1000) + "M";
function marketBanner(m) {
  return `<div class="card anim" data-go="#/market" style="cursor:pointer;margin-bottom:16px"><h2>Market-first 100</h2>
   <div class="sub" style="margin-bottom:12px">Ideas modelled on funded companies, scored on market and on founder fit. Click to open.</div>
   <div class="g g4" style="margin:0">${kpi("Market score 80 or higher", m.ge80, m.ge80 / m.n)}${kpi("Market score 90 or higher", m.ge90, m.ge90 / m.n)}${kpi("Pass all four billion tests", m.pass_all, m.pass_all / m.n)}${kpi("Markets sourced", m.markets)}</div></div>`;
}
function scatterXY(pts, o = {}) {
  if (!pts.length) return '<div class="empty">No data</div>';
  const W = 600, H = 250, pl = 40, pb = 40, pt = 12, pr = 12;
  const xs = pts.map(p => p.x), ys = pts.map(p => p.y);
  const xmin = Math.floor(Math.min(...xs) / 5) * 5, xmax = Math.ceil(Math.max(...xs) / 5) * 5, ymin = Math.floor(Math.min(...ys) / 5) * 5, ymax = Math.ceil(Math.max(...ys) / 5) * 5;
  const X = v => pl + (W - pl - pr) * (v - xmin) / Math.max(xmax - xmin, 1), Y = v => pt + (H - pb - pt) * (1 - (v - ymin) / Math.max(ymax - ymin, 1));
  let g = "";
  for (let k = 0; k <= 4; k++) { const v = ymin + (ymax - ymin) * k / 4, y = Y(v); g += `<line class="grid" x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${y + 4}" text-anchor="end">${Math.round(v)}</text>`; }
  for (let k = 0; k <= 4; k++) { const v = xmin + (xmax - xmin) * k / 4; g += `<text x="${X(v)}" y="${H - pb + 16}" text-anchor="middle">${Math.round(v)}</text>`; }
  g += `<text x="${W / 2}" y="${H - 6}" text-anchor="middle">${esc(o.xlabel || "")}</text>`;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}">${g}${pts.map((p, i) => `<circle class="dot" cx="${X(p.x)}" cy="${Y(p.y)}" r="5" fill="${o.color ? o.color(p) : PAL[0]}" fill-opacity=".7"
    data-tip="${esc(p.name)}: market ${p.y}, founder fit ${p.x}" data-go="${esc(o.go(p))}" style="cursor:pointer;animation-delay:${i * 6}ms"/>`).join("")}</svg>`;
}
const MARKET_COLS = [
  {label: "Rank", num: 1, sort: r => r.rank, html: r => fmtN(r.rank)},
  {label: "Idea", sort: r => r.title, html: r => `<div class="t-name">${esc(r.title)}</div><div class="sub clip m">${esc(r.name)}</div>`},
  {label: "Market", num: 1, sort: r => r.market, html: r => `<b>${esc(r.market)}</b>`},
  {label: "Founder fit", num: 1, sort: r => r.fit, html: r => unk(r.fit, "n/a")},
  {label: "Category", sort: r => r.category, html: r => clip(r.category, "s")},
  {label: "Serviceable", num: 1, sort: r => r.serviceable, html: r => money(r.serviceable)},
  {label: "Best analog", sort: r => r.best_analog, html: r => unk(r.best_analog, "None verified")},
  {label: "Tests", num: 1, sort: r => r.tests_passed, html: r => `${r.tests_passed} of 4`},
  {label: "From", sort: r => r.rewrites, html: r => r.rewrites ? esc(r.rewrites) : "New"},
];
function marketCard(i, j) {
  return `<div class="card icard anim" data-go="#/market/${esc(i.idea_id)}" style="animation-delay:${j * 30}ms">
   <div class="top"><div style="text-align:center">${ring(i.market, 58)}<div class="sub" style="font-size:10px">Market</div></div><div style="text-align:center">${ring(i.fit, 58)}<div class="sub" style="font-size:10px">Founder fit</div></div>
    <div style="min-width:0"><div class="ttl">${esc(i.title)}</div><div class="sub clip">${esc(i.name)}</div>
    <div class="meta">${pill(`Rank ${i.rank}`, "tag")}${i.tests.passes_all ? pill("Passes all tests", "pass") : pill(`${i.tests_passed} of 4 tests`, "tag")}${i.rewrites ? pill(`From ${i.rewrites}`, "tag") : pill("New", "tag")}</div></div></div>
   <div class="prop">${esc(i.wedge)}</div>
   <div class="meta" style="margin-top:8px">${i.analogs.length ? i.analogs.map(a => pill(`${a.company} (${a.relevance})`, "tag")).join("") : pill("No analog verified", "fail")}</div>
   <div class="foot"><span>${esc(trunc(i.category, 26))}</span><span>Serviceable ${money(i.serviceable)}</span><span>$${fmtN(i.price)}/mo</span></div></div>`;
}
function marketPage(p) { MS.page = p; route(); window.scrollTo({top: 0, behavior: "smooth"}); }
function marketSort(i) { MS.td = MS.tk === i ? -MS.td : 1; MS.tk = i; MS.page = 0; route(); }
async function MarketPage(params) {
  Object.assign(MS, {view: params.view || MS.view, q: params.q ?? MS.q, mode: params.mode || MS.mode});
  const [all, s] = await Promise.all([api("/api/market-ideas"), api("/api/market-stats")]);
  const keep = i => MS.view === "all" || (MS.view === "q90" && i.qualifies) || (MS.view === "top" && i.rank <= 30) || (MS.view === "pass" && i.tests.passes_all) || (MS.view === "rewrite" && i.rewrites) || (MS.view === "new" && !i.rewrites);
  const ql = MS.q.toLowerCase();
  let rows = all.filter(keep).filter(i => !ql || (i.title + " " + i.name + " " + i.buyer + " " + i.category + " " + (i.best_analog || "")).toLowerCase().includes(ql));
  const sorters = {market: i => -i.market, fit: i => -(i.fit ?? -1), serviceable: i => -i.serviceable, tests: i => -i.tests_passed, name: i => i.title.toLowerCase()};
  rows = rows.slice().sort((a, b) => { const x = sorters[MS.sort](a), y = sorters[MS.sort](b); return x > y ? 1 : x < y ? -1 : 0; });
  const size = MS.mode === "cards" ? 24 : 50, page = Math.min(MS.page, Math.max(0, Math.ceil(rows.length / size) - 1));
  const view = MS.mode === "cards" ? rows.slice(page * size, (page + 1) * size) : sortRows(rows, MARKET_COLS, {k: MS.tk, d: MS.td}).slice(page * size, (page + 1) * size);
  POST.push(() => {
    onSeg("mv", v => { MS.view = v; MS.page = 0; setQuery({view: v, q: MS.q, mode: MS.mode}); route(); });
    onSeg("mm", v => { MS.mode = v; MS.page = 0; setQuery({view: MS.view, q: MS.q, mode: v}); route(); });
    onInput("mq", v => { MS.q = v; MS.page = 0; setQuery({view: MS.view, q: v, mode: MS.mode}); route().then(() => { const e = document.getElementById("mq"); e.focus(); e.setSelectionRange(v.length, v.length); }); });
    onChange("ms", v => { MS.sort = v; MS.page = 0; route(); });
  });
  const body = MS.mode === "cards" ? `<div class="cards">${view.map((i, j) => marketCard(i, j)).join("") || '<div class="card empty">No ideas match</div>'}</div>`
    : sortableTable(MARKET_COLS, view, {k: MS.tk, d: MS.td}, "marketSort", r => `#/market/${r.idea_id}`);
  return `<div class="ph"><div><h1>Market-first 100</h1><div class="sub">${fmtN(rows.length)} of ${fmtN(all.length)} ideas. Each idea is modelled on a funded company. Market score and founder fit are shown separately.</div></div></div>
  <div class="card anim" style="margin-bottom:16px;border-left:4px solid ${s.ge90 ? "#10b981" : "#f59e0b"}"><b>${s.ge90} of ${s.n} ideas reach the 90 threshold. The highest market score is ${s.top}.</b>
   <div class="sub" style="margin-top:6px">The rule was fixed before scoring and is not adjusted to reach a count. Only ${s.ceiling.filter(c => c.value >= 90).length} of ${s.markets} categories could reach 90 even with perfect demand, AI-shift and white-space points, because high YC demand means crowding and crowding costs white-space points.</div></div>
  <div class="g g4">${kpi("Score 90 or higher", s.ge90, s.ge90 / s.n, 0)}${kpi("Score 80 or higher", s.ge80, s.ge80 / s.n, 60)}${kpi("Pass all four billion tests", s.pass_all, s.pass_all / s.n, 120)}${kpi("Analog companies verified", s.analogs, undefined, 180)}</div>
  <div class="g g2">${card("Market score distribution", vbar(s.hist, {color: PAL[0]}))}
   ${card("Market score against founder fit", scatterXY(s.scatter, {xlabel: "Founder fit score", go: p => `#/market/${p.id}`}))}</div>
  <div class="g g3">${card("Billion-dollar tests passed", hbar(s.tests.map(t => ({label: TEST_LABELS[t.label], value: t.value})), {color: PAL[2], labelW: 230, max: s.n}))}
   ${card("Average points by part", hbar(s.avg_parts.map(p => ({label: `${PART_LABELS[p.label]} (of ${s.max_parts[p.label]})`, value: p.value})), {color: PAL[1], labelW: 150, fmt: v => v}))}
   ${card("Highest score each category allows", hbar(s.ceiling.map(c => ({label: c.label, value: c.value})), {color: PAL[4], labelW: 190, max: 100, fmt: v => v}), '<div class="sub">Size and growth points for the category plus 60 for a perfect idea in every other part.</div>')}
   ${card("Analogs most used", hbar(s.analog_use, {color: PAL[3], labelW: 130}))}</div>
  <div class="toolbar">${seg("mv", MS.view, VIEWS_M)}${searchBox("mq", MS.q, "Search ideas, buyers, analogs")}
   ${select("ms", MS.sort, [["market", "Sort by market score"], ["fit", "Sort by founder fit"], ["serviceable", "Largest serviceable market"], ["tests", "Most tests passed"], ["name", "Sort by name"]])}
   <span class="spacer"></span>${seg("mm", MS.mode, [["cards", "Cards"], ["table", "Table"]])}</div>
  ${body}${pager(rows.length, page, size, "marketPage")}`;
}
const MT = {tab: "analogs"};
async function MarketIdeaPage(id) {
  const x = await api(`/api/market-ideas/${encodeURIComponent(id)}`), i = x.idea, m = i.market_score, mk = i.category_market, ff = i.founder_fit, bt = i.billion_test;
  const ys = i.yc_signal;
  const tabs = [["analogs", `Inspired by (${i.analogs.length})`], ["market", "Market"], ["yc", `YC evidence (${ys.yc_total})`], ["lookalikes", `Look-alikes (${i.lookalikes.length})`], ["evidence", `Evidence (${x.claims.length + x.sources.length})`]];
  POST.push(() => { document.querySelectorAll("#mtabs button").forEach(b => b.addEventListener("click", () => { MT.tab = b.dataset.v; route(); })); });
  let tab = "";
  if (MT.tab === "analogs") tab = i.analogs.length ? i.analogs.map(a => `<div class="card anim" style="margin-bottom:12px"><div style="display:flex;gap:12px;align-items:center;margin-bottom:10px">${avatar(a.company, 40)}<div><div class="t-name" style="font-size:16px">${esc(a.company)}</div>
      <div>${pill(a.relevance, a.relevance === "direct" ? "pass" : "tag")}${pill(`${a.points} proof points`, "tag")}${pill(`As of ${a.as_of}`, "tag")}</div></div></div>
      <dl class="kv"><dt>Funding or deal</dt><dd>${esc(a.funding)}</dd><dt>What it does</dt><dd>${esc(a.does)}</dd><dt>How it works</dt><dd>${esc(a.how)}</dd><dt>What is unique</dt><dd>${esc(a.unique)}</dd><dt>Why it was funded</dt><dd>${esc(a.why_funded)}</dd>
      <dt>Sources</dt><dd>${a.urls.map(u => `<div><a href="${safeUrl(u)}" target="_blank" rel="noopener noreferrer">${esc(trunc(u.replace(/^https?:\/\//, ""), 90))}</a></div>`).join("")}</dd></dl></div>`).join("")
    : '<div class="empty">No funded analog with a verified figure was found for this idea. It scores 0 on analog proof.</div>';
  if (MT.tab === "market") tab = `<div class="g g2" style="margin:0"><div><h3>${esc(mk.name)}</h3>${hbar(mk.estimates.map(e => ({label: e.publisher, value: e.size_usd_b})), {fmt: money, labelW: 200, color: PAL[1]})}
     <div class="sub" style="margin-top:8px">Median ${money(mk.median_size_usd_b)}, range ${money(mk.min_usd_b)} to ${money(mk.max_usd_b)} (${mk.spread_x}x apart), median growth ${mk.median_cagr_pct}% a year. Confidence ${esc(mk.confidence)}. 2025 figures from search snippets.</div></div>
     <div><h3>Serviceable share</h3><p>This idea is assumed to serve ${esc(i.serviceable_pct_assumption)}% of the category, which is ${money(i.serviceable_usd_b)}. That share is an assumption, not a measurement.</p>
     <p>Market score if the share were halved: <b>${esc(m.sensitivity.share_halved)}</b>. If doubled: <b>${esc(m.sensitivity.share_doubled)}</b>.</p>${m.single_estimate_haircut ? '<p class="sub">Only one estimate exists for this category, so it counts at half size.</p>' : ""}
     <h3 style="margin-top:14px">Sources</h3>${mk.estimates.map(e => `<div><a href="${safeUrl(e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.publisher)}</a> <span class="sub">${esc(e.size_usd_b)}B, ${esc(e.cagr_pct)}%</span></div>`).join("")}</div></div>`;
  if (MT.tab === "yc") tab = `<div class="g g4" style="margin:0 0 14px">${[["YC B2B matches, 2020 to 2026", ys.yc_total], ["Launched 2020 to 2023", ys.yc_early], ["Launched 2024 to 2026", ys.yc_late], ["Antler matches", ys.antler]].map(([l, v]) => `<div class="card kpi"><div class="n">${fmtN(v)}</div><div class="l">${esc(l)}</div></div>`).join("")}</div>
     <p class="sub">Per batch: ${esc(ys.early_per_batch)} in 2020 to 2023 and ${esc(ys.late_per_batch)} in 2024 to 2026${ys.rate_multiple ? `, a ${esc(ys.rate_multiple)}x change` : ""}. ${ys.active_share !== null ? `${Math.round(ys.active_share * 100)}% of the YC matches are still active. ` : ""}${ys.ai_share !== null ? `${Math.round(ys.ai_share * 100)}% mention AI. ` : ""}Matches are keyword inference on each company's own description, not a human review.</p>
     ${ys.peers.length ? `<div class="co-grid">${ys.peers.map(c => `<div class="co-card">${avatar(c.name)}<div style="min-width:0"><div class="t-name">${esc(c.name)}</div><div class="sub">${esc(c.cohort)} · ${esc(c.status || "")}</div><div class="sub clip">${esc(c.one_liner || "")}</div></div></div>`).join("")}</div>` : '<div class="empty">No YC or Antler companies match this idea\'s keywords.</div>'}`;
  if (MT.tab === "lookalikes") tab = i.lookalikes.length ? `<div class="co-grid">${i.lookalikes.map(c => `<div class="co-card" ${c.company_id ? `data-go="#/companies/${esc(c.company_id)}"` : ""}>${avatar(c.name)}<div style="min-width:0"><div class="t-name">${esc(c.name)}</div><div class="sub">${esc(c.cohort)}</div><div class="sub clip">${esc(c.one_liner || "")}</div></div></div>`).join("")}</div>`
    : '<div class="empty">No look-alike companies in the YC and Antler directories.</div>';
  if (MT.tab === "evidence") tab = `<div class="g g2" style="margin:0"><div><h3>Claims</h3><div class="list">${x.claims.map(c => `<div class="it"><div style="min-width:0"><div>${esc(typeof c.value === "object" ? JSON.stringify(c.value) : c.value)}</div><div class="sub">${esc(c.subject)} · ${esc(label(c.evidence_type))} · ${esc(c.confidence)} confidence</div></div></div>`).join("")}</div></div>
    <div><h3>Sources</h3><div class="list">${x.sources.map(s2 => `<div class="it"><div style="min-width:0"><a href="${safeUrl(s2.final_url || s2.requested_url)}" target="_blank" rel="noopener noreferrer">${esc(s2.title || s2.publisher || s2.requested_url)}</a><div class="sub">${esc(s2.publisher || "")} · ${esc(label(s2.access_status))}</div></div></div>`).join("")}</div></div></div>`;
  const maxes = PART_CAPS, dims = ff.dimension_scores || {}, dk = Object.keys(dims);
  const facts = [["Buyer", i.buyer], ["Price a month", "$" + fmtN(i.price_usd_month)], ["Serviceable market", money(i.serviceable_usd_b)], ["Customers for $100M ARR", fmtN(i.customers_for_100m_arr)], ["Share needed for $100M ARR", isNil(i.share_of_serviceable_for_100m_arr) ? "n/a" : Math.round(i.share_of_serviceable_for_100m_arr * 100) + "%"]];
  return `<a class="back" href="#/market">← Market-first 100</a>
  <div class="card anim"><div class="hero"><div style="display:flex;gap:14px"><div style="text-align:center">${ring(m.total, 100)}<div class="sub">Market</div></div><div style="text-align:center">${ring(ff.score, 100)}<div class="sub">Founder fit</div></div></div>
   <div style="min-width:0"><h1>${esc(i.title)}</h1><div class="sub" style="margin-bottom:8px">${esc(i.name)}</div>
    <div style="margin-bottom:10px">${pill(`Rank ${i.market_rank}`, "tag")}${pill(i.idea_id, "tag")}${i.rewrites ? pill(`Rewrites ${i.rewrites}`, "tag") : pill("New idea", "tag")}${bt.passes_all ? pill("Passes all four tests", "pass") : pill("Does not pass all four tests", "fail")}${pill("Unvalidated", "tag")}</div>
    <p>${esc(i.agent_does.charAt(0).toUpperCase() + i.agent_does.slice(1))}. Human step: ${esc(i.human_gate)}.</p></div></div></div>
  <div class="g g4" style="margin-top:16px;grid-template-columns:repeat(5,minmax(0,1fr))">${facts.map(([l, v], n) => `<div class="card kpi anim" style="animation-delay:${n * 50}ms"><div class="l">${esc(l)}</div><div style="font-weight:600;font-size:15px;margin-top:4px">${unk(v, "n/a")}</div></div>`).join("")}</div>
  <div class="g g2">${card("How it differs from the analog", `<p>${esc(i.wedge_vs_analog)}</p><h3 style="margin-top:14px">Biggest risk</h3><p>${esc(i.biggest_risk)}</p>`)}
   ${card("Market score breakdown", `<div class="sub" style="margin-bottom:8px">${i.qualifies ? "Qualifies at 90 or higher." : `${i.gap_to_threshold.points_missing} points short of 90.`}${i.crowded ? " Crowded: 10 or more matching companies launched since 2024." : ""}</div>` + Object.keys(maxes).map((k, n) => `<div class="dimrow" style="grid-template-columns:110px 1fr 60px" data-tip="${esc(PART_HELP[k])}"><span>${esc(PART_LABELS[k])}</span><div class="track"><i style="width:${100 * m[k] / maxes[k]}%;animation-delay:${n * 60}ms"></i></div><b class="num">${esc(m[k])} / ${maxes[k]}</b></div>`).join("")
     + `<h3 style="margin-top:16px">Billion-dollar tests</h3>${Object.entries(TEST_LABELS).map(([k, l]) => `<div style="margin:4px 0">${pill(bt[k] ? "Pass" : "Fail", bt[k] ? "pass" : "fail")} ${esc(l)}</div>`).join("")}`)}</div>
  <div class="g g2">${card("Founder fit", `<div class="sub" style="margin-bottom:8px">${esc(ff.basis)}</div>${dk.length ? radar(dk, [{name: "This idea", values: dk.map(k => dims[k]), color: PAL[0], fill: .22}], {size: 300}) : '<div class="empty">Earlier evidence was incomplete, so no founder-fit score exists.</div>'}`)}
   ${card("Assumptions", `<ul class="clean">${i.assumptions.map(a => `<li>${esc(a)}</li>`).join("")}</ul>`)}</div>
  <div class="card anim" style="margin-top:16px"><div class="tabs" id="mtabs">${tabs.map(([v, l]) => `<button data-v="${v}" class="${MT.tab === v ? "on" : ""}">${esc(l)}</button>`).join("")}</div>${tab}</div>`;
}

/* ---------------- Ideas ---------------- */
const IS = {view: "top30", q: "", sort: "rank", mode: "cards", page: 0, tk: null, td: 1};
const VIEWS_I = [["top30", "Top 30"], ["test", "Worth testing"], ["agentic", "Agentic"], ["original", "Original"], ["all", "All"]];
async function Ideas(params) {
  Object.assign(IS, {view: params.view || IS.view, q: params.q ?? IS.q, mode: params.mode || IS.mode});
  const [all, s] = await Promise.all([api("/api/ideas"), api("/api/stats")]);
  const keep = i => IS.view === "all" || (IS.view === "top30" && i.in_top30) || (IS.view === "test" && i.decision === "test") || (IS.view === "watch" && i.decision === "watch")
    || (IS.view === "agentic" && i.origin === "agentic_100") || (IS.view === "original" && i.origin === "original_30");
  const ql = IS.q.toLowerCase();
  let rows = all.filter(keep).filter(i => !ql || (i.name + " " + i.proposition + " " + i.buyer).toLowerCase().includes(ql));
  const sorters = {rank: i => i.rank ?? 9999, score: i => -(i.score_value ?? -1), lookalikes: i => i.lookalike_count ?? 0, hours: i => i.recurring_founder_hours_week ?? 99, name: i => i.name.toLowerCase()};
  rows = rows.slice().sort((a, b) => { const x = sorters[IS.sort](a), y = sorters[IS.sort](b); return x > y ? 1 : x < y ? -1 : 0; });
  const dimKeys = s.ideas.dims_all.map(d => d.label);
  const subset = rows.filter(r => r.dimension_scores), avgDims = dimKeys.map(k => { const v = subset.map(r => r.dimension_scores[k]).filter(x => x != null); return v.length ? +(v.reduce((a, b) => a + b, 0) / v.length).toFixed(1) : 0; });
  const size = IS.mode === "cards" ? 24 : 50, page = Math.min(IS.page, Math.max(0, Math.ceil(rows.length / size) - 1));
  const view = IS.mode === "cards" ? rows.slice(page * size, (page + 1) * size) : sortRows(rows, IDEA_COLS, {k: IS.tk, d: IS.td}).slice(page * size, (page + 1) * size);
  POST.push(() => {
    onSeg("iv", v => { IS.view = v; IS.page = 0; setQuery({view: v, q: IS.q, mode: IS.mode}); route(); });
    onSeg("im", v => { IS.mode = v; IS.page = 0; setQuery({view: IS.view, q: IS.q, mode: v}); route(); });
    onInput("iq", v => { IS.q = v; IS.page = 0; setQuery({view: IS.view, q: v, mode: IS.mode}); route().then(() => { const e = document.getElementById("iq"); e.focus(); e.setSelectionRange(v.length, v.length); }); });
    onChange("is", v => { IS.sort = v; IS.page = 0; route(); });
  });
  const body = IS.mode === "cards"
    ? `<div class="cards">${view.map((i, j) => ideaCard(i, j)).join("") || '<div class="card empty">No ideas match</div>'}</div>`
    : sortableTable(IDEA_COLS, view, {k: IS.tk, d: IS.td}, "ideaSort", r => `#/ideas/${r.idea_id}`);
  return `<div class="ph"><div><h1>Ideas</h1><div class="sub">${fmtN(rows.length)} of ${fmtN(all.length)} ideas</div></div><a href="${exportHref("ideas")}"><button>Export CSV</button></a></div>
  <div class="g g3">${card("Average dimension scores", radar(dimKeys, [{name: "This selection", values: avgDims, color: PAL[0]}], {size: 300}))}
   ${card("Score against crowding", scatter(rows.filter(r => r.score_value != null).map(r => ({x: r.lookalike_count || 0, y: r.score_value, name: r.name, id: r.idea_id, decision: r.decision})),
     {xlabel: "Look-alike companies in YC and Antler", color: p => p.decision === "test" ? "#10b981" : "#ef4444", go: p => `#/ideas/${p.id}`}))}
   ${card("Bands", donut(Object.entries(rows.reduce((a, r) => (a[r.band || "unranked"] = (a[r.band || "unranked"] || 0) + 1, a), {})).sort().map(([label, value]) => ({label, value}))))}</div>
  <div class="toolbar">${seg("iv", IS.view, VIEWS_I)}${searchBox("iq", IS.q, "Search ideas, buyers")}
   ${select("is", IS.sort, [["rank", "Sort by rank"], ["score", "Sort by score"], ["lookalikes", "Fewest look-alikes"], ["hours", "Fewest hours a week"], ["name", "Sort by name"]])}
   <span class="spacer"></span>${seg("im", IS.mode, [["cards", "Cards"], ["table", "Table"]])}</div>
  ${body}${pager(rows.length, page, size, "ideaPage")}`;
}
function ideaCard(i, j) {
  const d = i.dimension_scores || {};
  return `<div class="card icard anim" data-go="#/ideas/${esc(i.idea_id)}" style="animation-delay:${j * 30}ms">
   <div class="top">${ring(i.score_value, 58)}<div style="min-width:0"><div class="ttl">${esc(i.name)}</div>
    <div class="meta">${pill(i.band || "unranked", "band")}${decisionPill(i.decision)}${pill(label(i.origin), "tag")}</div></div></div>
   <div class="prop">${esc(i.proposition)}</div>
   <div class="dbars">${Object.entries(d).map(([k, v], n) => `<i style="height:${(v ?? 0) * 10}%;animation-delay:${200 + n * 40}ms" data-tip="${esc(label(k))}: ${v ?? "n/a"}"></i>`).join("")}</div>
   <div class="foot"><span>${i.rank ? `Rank ${esc(i.rank)}` : "Unranked"}</span><span>${fmtN(i.lookalike_count || 0)} look-alikes</span><span>${esc(trunc(i.price_hypothesis, 28))}</span></div></div>`;
}
const IDEA_COLS = [
  {label: "Rank", num: 1, sort: r => r.rank, html: r => unk(r.rank, "n/a")},
  {label: "Idea", sort: r => r.name, html: r => `<div class="t-name">${esc(r.name)}</div><div class="sub">${esc(r.idea_id)}</div>`},
  {label: "Score", num: 1, sort: r => r.score_value, html: r => unk(r.score_value, "n/a")},
  {label: "Band", sort: r => r.band, html: r => pill(r.band || "unranked", "band")},
  {label: "Decision", sort: r => r.decision, html: r => decisionPill(r.decision)},
  {label: "Failed gates", sort: r => (r.gates_failed || []).length, html: r => (r.gates_failed || []).map(g => pill(label(g), "fail")).join("") || '<span class="unk">None</span>'},
  {label: "Price", sort: r => r.price_hypothesis, html: r => clip(r.price_hypothesis, "s")},
  {label: "Hours/wk", num: 1, sort: r => r.recurring_founder_hours_week, html: r => unk(r.recurring_founder_hours_week, "n/a")},
  {label: "Look-alikes", num: 1, sort: r => r.lookalike_count, html: r => fmtN(r.lookalike_count || 0)},
  {label: "Biggest risk", html: r => clip(r.biggest_risk)},
];
function ideaPage(p) { IS.page = p; route(); window.scrollTo({top: 0, behavior: "smooth"}); }
function ideaSort(i) { IS.td = IS.tk === i ? -IS.td : 1; IS.tk = i; IS.page = 0; route(); }

/* ---------------- Idea detail ---------------- */
const IT = {tab: "dossier", sec: null};
async function IdeaPage(id) {
  const [x, s] = await Promise.all([api(`/api/ideas/${encodeURIComponent(id)}`), api("/api/stats")]), i = x.idea, d = i.dimension_scores || {}, ds = i.dossier || {};
  const keys = Object.keys(d), top30 = s.ideas.dims_top30.map(z => z.value);
  const hist = (i.score_history || []);
  const ini = x.evaluations.filter(e => e.pass === "initial"), rev = Object.fromEntries(x.evaluations.filter(e => e.pass === "revised").map(e => [e.persona_id, e]));
  const secs = Object.keys(ds).filter(k => k !== "16_evaluation_summary");
  if (!IT.sec || !secs.includes(IT.sec)) IT.sec = secs[0];
  const tabs = [["dossier", "Dossier"], ["personas", `Persona ratings (${ini.length})`], ["lookalikes", `Look-alikes (${(i.lookalikes || []).length})`], ["evidence", `Evidence (${x.claims.length + x.sources.length})`]];
  POST.push(() => {
    document.querySelectorAll("#itabs button").forEach(b => b.addEventListener("click", () => { IT.tab = b.dataset.v; route(); }));
    document.querySelectorAll("#isecs button").forEach(b => b.addEventListener("click", () => { IT.sec = b.dataset.v; route(); }));
  });
  let tabBody = "";
  if (IT.tab === "dossier") tabBody = `<div class="tabs" id="isecs">${secs.map(k => `<button data-v="${esc(k)}" class="${IT.sec === k ? "on" : ""}">${esc(label(k))}</button>`).join("")}</div><div class="anim">${renderVal(ds[IT.sec])}</div>`;
  if (IT.tab === "personas") tabBody = ini.length ? `<div class="g g2" style="margin:0"><div>${hbar(ini.map(e => ({label: e.persona_name, value: (rev[e.persona_id] || e).score_0_to_10 ?? 0})), {max: 10, labelW: 200, color: PAL[0]})}</div>
     <div class="tbl" style="max-height:620px"><table><thead><tr><th>Viewpoint</th><th class="num">Score</th><th>Main objection</th></tr></thead><tbody>${ini.map(e => `<tr><td class="nw">${esc(e.persona_name)}</td><td class="num">${unk(e.score_0_to_10, "n/a")}${rev[e.persona_id] ? ` <span class="sub">to ${esc(rev[e.persona_id].score_0_to_10)}</span>` : ""}</td><td>${clip(e.strongest_objection)}</td></tr>`).join("")}</tbody></table></div></div>`
    : '<div class="empty">Persona ratings are produced for the top 30 only.</div>';
  if (IT.tab === "lookalikes") tabBody = (i.lookalikes || []).length ? `<div class="co-grid">${i.lookalikes.map(c => `<div class="co-card" ${c.company_id ? `data-go="#/companies/${esc(c.company_id)}"` : ""}>${avatar(c.name)}<div style="min-width:0"><div class="t-name">${esc(c.name)}</div><div class="sub">${esc(c.cohort)}</div><div class="sub clip">${esc(c.one_liner || "")}</div></div></div>`).join("")}</div>`
    : '<div class="empty">No look-alike companies found in the YC and Antler directories.</div>';
  if (IT.tab === "evidence") tabBody = `<div class="g g2" style="margin:0"><div><h3>Claims</h3><div class="list">${x.claims.map(c => `<div class="it"><div style="min-width:0"><div>${esc(typeof c.value === "object" ? JSON.stringify(c.value) : c.value)}</div><div class="sub">${esc(c.subject)} · ${esc(label(c.evidence_type))} · ${esc(c.confidence)} confidence</div></div></div>`).join("") || '<div class="empty">None</div>'}</div></div>
    <div><h3>Sources</h3><div class="list">${x.sources.map(s2 => `<div class="it"><div style="min-width:0"><a href="${safeUrl(s2.final_url || s2.requested_url)}" target="_blank" rel="noopener noreferrer">${esc(s2.title || s2.publisher || s2.requested_url)}</a><div class="sub">${esc(s2.publisher || "")} · ${esc(label(s2.access_status))}</div></div></div>`).join("") || '<div class="empty">None</div>'}</div></div></div>`;
  const facts = [["Price", i.price_hypothesis], ["Hours a week", i.recurring_founder_hours_week], ["Cost a month", isNil(i.operating_cost_month_inr) ? null : "₹" + fmtN(i.operating_cost_month_inr)], ["Look-alikes", fmtN(i.lookalike_count || 0)], ["Persona average", i.persona_mean]];
  return `<a class="back" href="#/ideas">← All ideas</a>
  <div class="card anim"><div class="hero">${ring(i.score_value, 108)}<div style="min-width:0"><h1>${esc(i.name)}</h1>
    <div style="margin-bottom:10px">${pill(i.band || "unranked", "band")}${decisionPill(i.decision)}${pill(label(i.origin), "tag")}${i.rank ? pill(`Rank ${i.rank}`, "tag") : ""}${pill(i.idea_id, "tag")}</div>
    <p>${esc(i.proposition)}</p></div></div></div>
  <div class="g g4" style="margin-top:16px;grid-template-columns:repeat(5,minmax(0,1fr))">${facts.map(([l, v], n) => `<div class="card kpi anim" style="animation-delay:${n * 50}ms"><div class="l">${esc(l)}</div><div style="font-weight:600;font-size:16px;margin-top:4px">${unk(v, "n/a")}</div></div>`).join("")}</div>
  <div class="g g2">${card("Dimension profile", radar(keys, [{name: "This idea", values: keys.map(k => d[k]), color: PAL[0], fill: .22}, {name: "Top 30 average", values: top30, color: "#94a3b8", fill: .05, dash: 1}], {size: 320}))}
   ${card("Scores and changes", keys.map((k, n) => `<div class="dimrow"><span>${esc(label(k))}</span><div class="track"><i style="width:${(d[k] ?? 0) * 10}%;animation-delay:${n * 60}ms"></i></div><b class="num">${unk(d[k], "n/a")}</b></div>`).join("")
     + (hist.length ? `<h3 style="margin-top:18px">Score changes</h3><ul class="clean">${hist.map(h => `<li><b>${esc(label(h.dimension))}</b> ${esc(h.old)} to ${esc(h.new)}. <span class="muted">${esc(h.rationale)}</span></li>`).join("")}</ul>` : ""))}</div>
  ${card("Gates", Object.entries(i.gates || {}).map(([k, v]) => pill(`${label(k)}: ${v}`, v)).join(""))}
  <div class="card anim" style="margin-top:16px"><div class="tabs" id="itabs">${tabs.map(([v, l]) => `<button data-v="${v}" class="${IT.tab === v ? "on" : ""}">${esc(l)}</button>`).join("")}</div>${tabBody}</div>`;
}

/* ---------------- Companies ---------------- */
const CS = {q: "", source: "", cohort: "", sector: "", status: "", ai: false, sort: "cohort", dir: "desc", page: 0};
async function Companies(params) {
  if (Object.keys(params).length) Object.assign(CS, {q: "", source: "", cohort: "", sector: "", status: "", ai: false, sort: "cohort", dir: "desc"});
  ["q", "source", "cohort", "sector", "status", "sort", "dir"].forEach(k => { if (params[k] !== undefined) CS[k] = params[k]; });
  if (params.ai !== undefined) CS.ai = params.ai === "true";
  if (Object.keys(params).length) CS.page = +params.page || 0;
  const qs = new URLSearchParams({q: CS.q, source: CS.source, cohort: CS.cohort, sector: CS.sector, status: CS.status, ai: CS.ai, sort: CS.sort, dir: CS.dir, offset: CS.page * 50, limit: 50});
  const [res, fc, s] = await Promise.all([api("/api/companies?" + qs), api("/api/companies/facets"), api("/api/stats")]), sc = s.companies;
  const apply = () => { CS.page = 0; setQuery({q: CS.q, source: CS.source, cohort: CS.cohort, sector: CS.sector, status: CS.status, ai: CS.ai || "", sort: CS.sort, dir: CS.dir}); route(); };
  POST.push(() => {
    onInput("cq", v => { CS.q = v; apply(); setTimeout(() => { const e = document.getElementById("cq"); if (e) { e.focus(); e.setSelectionRange(v.length, v.length); } }, 60); });
    onChange("csrc", v => { CS.source = v; apply(); }); onChange("ccoh", v => { CS.cohort = v; apply(); }); onChange("csec", v => { CS.sector = v; apply(); });
    onChange("csta", v => { CS.status = v; apply(); }); onChange("cai", v => { CS.ai = v; apply(); });
    onChange("csort", v => { const [k, d] = v.split(":"); CS.sort = k; CS.dir = d; apply(); });
  });
  const total = sc.ai_share.ai + sc.ai_share.other;
  const cols = [
    {label: "Company", html: r => `<div style="display:flex;gap:12px;align-items:center">${avatar(r.name, 34)}<div style="min-width:0"><div class="t-name">${esc(r.name)}</div><div class="sub clip m">${esc(r.one_liner || "")}</div></div></div>`},
    {label: "Cohort", html: r => `<span class="nw">${unk(r.cohort, "n/a")}</span>`},
    {label: "Sector", html: r => clip((r.sector || "").replace(/^B2B -> /, ""), "s")},
    {label: "Team", num: 1, html: r => unk(r.team_size?.value, "n/a")},
    {label: "Status", html: r => r.status ? pill(r.status, r.status === "Active" ? "pass" : r.status === "Acquired" ? "band" : "fail") : '<span class="unk">n/a</span>'},
    {label: "Location", html: r => clip((Array.isArray(r.locations) ? r.locations.join(", ") : r.locations) || (r.regions || [])[0] || "", "s")},
    {label: "", html: r => (r.ai_related ? pill("AI", "tag") : "") + (r.profiled ? pill("Profiled", "tag") : "")},
  ];
  return `<div class="ph"><div><h1>Companies</h1><div class="sub">${fmtN(res.total)} matching companies</div></div><a href="${exportHref("companies")}"><button>Export CSV</button></a></div>
  <div class="g g4">${kpi("Companies tracked", total, undefined, 0)}${kpi("YC B2B (2020 to 2026)", s.companies.by_source.find(d => d.label === "YC")?.value || 0, undefined, 60)}
   ${kpi("Antler portfolio", s.companies.by_source.filter(d => d.label !== "YC").reduce((a, d) => a + d.value, 0), undefined, 120)}${kpi("AI-related", sc.ai_share.ai, sc.ai_share.ai / Math.max(total, 1), 180)}</div>
  <div class="g g2">${card("YC B2B companies by batch", vbar(sc.yc_by_batch, {color: PAL[0], go: d => `#/companies?cohort=${encodeURIComponent(d.label)}&source=YC`}))}
   ${card("Antler companies by year", line(sc.antler_by_year, {color: PAL[2], go: d => `#/companies?cohort=${encodeURIComponent("Antler " + d.label)}&source=Antler`}))}</div>
  <div class="g g3">${card("YC status", donut(sc.yc_by_status, {go: d => `#/companies?status=${encodeURIComponent(d.label)}&source=YC`}))}
   ${card("YC team size", vbar(sc.yc_team_size, {color: PAL[5], h: 200}))}
   ${card("Antler sectors", hbar(sc.antler_by_sector, {color: PAL[6], labelW: 190, go: d => `#/companies?sector=${encodeURIComponent(d.label)}&source=Antler`}))}</div>
  <div class="toolbar">${searchBox("cq", CS.q, "Search name, description, tags")}
   ${select("csrc", CS.source, [["", "All sources"], ...fc.sources.map(v => [v, v])])}
   ${select("ccoh", CS.cohort, [["", "All cohorts"], ...fc.cohorts.map(v => [v, v])])}
   ${select("csec", CS.sector, [["", "All sectors"], ...fc.sectors.map(v => [v, v])])}
   ${select("csta", CS.status, [["", "Any status"], ...fc.statuses.map(v => [v, v])])}
   <label class="chk"><input type="checkbox" id="cai" ${CS.ai ? "checked" : ""}> AI only</label><span class="spacer"></span>
   ${select("csort", `${CS.sort}:${CS.dir}`, [["cohort:desc", "Newest cohort"], ["cohort:asc", "Oldest cohort"], ["name:asc", "Name A to Z"], ["team:desc", "Largest team"], ["team:asc", "Smallest team"], ["status:asc", "Status"]])}</div>
  ${sortableTable(cols, res.rows, {k: null, d: 1}, "void", r => `#/companies/${r.company_id}`)}
  ${pager(res.total, CS.page, 50, "coPage")}`;
}
function coPage(p) { CS.page = p; const {params} = parseHash(); setQuery({...params, page: p}); route(); window.scrollTo({top: 0, behavior: "smooth"}); }

/* ---------------- Company detail ---------------- */
async function CompanyPage(id) {
  const x = await api(`/api/companies/${encodeURIComponent(id)}`), c = x.company;
  const tags = (c.tags || []).map(t => pill(t, "tag")).join("") || (c.sectors || []).map(t => pill(t, "tag")).join("");
  const loc = Array.isArray(c.locations) ? c.locations.join(", ") : c.locations;
  const facts = [["Cohort", c.cohort], ["Status", c.status], ["Team size", c.team_size?.value ? `${c.team_size.value} (self-reported)` : null], ["Location", loc || (c.regions || [])[0]]];
  const profile = [["Sector", (c.sector || "").replace(/^B2B -> /, "")], ["Industry", c.industry], ["Inferred workflow", (c.cluster_primary_inferred || "").replace(/_/g, " ")],
    ["Likely buyer", c.buyer], ["Workflow", c.workflow_addressed], ["Regions", (c.regions || []).join(", ")], ["Former names", (c.former_names || []).join(", ")],
    ["Funding", (c.funding || []).map(f => `${f.round} ${f.date || ""}: ${fmtN(f.amount)} ${f.currency || ""}`).join("; ") || null],
    ["Valuation", c.valuation], ["Last checked", c.last_verified]].filter(([, v]) => !isNil(v));
  return `<a class="back" href="#/companies">← All companies</a>
  <div class="card anim"><div class="hero">${avatar(c.name, 84)}<div style="min-width:0"><h1>${esc(c.name)}</h1>
    <div style="margin-bottom:10px">${pill(c.source, "band")}${c.status ? pill(c.status, c.status === "Active" ? "pass" : c.status === "Acquired" ? "band" : "fail") : ""}${c.ai_related ? pill("AI", "tag") : ""}${c.profiled ? pill("Profiled", "tag") : ""}</div>
    <p>${unk(c.one_liner, "No description")}</p>
    <div style="margin-top:10px;display:flex;gap:16px;flex-wrap:wrap">${c.domain ? `<a href="${safeUrl("https://" + c.domain)}" target="_blank" rel="noopener noreferrer">${esc(c.domain)}</a>` : ""}${c.yc_url ? `<a href="${safeUrl(c.yc_url)}" target="_blank" rel="noopener noreferrer">YC profile</a>` : ""}</div></div></div></div>
  <div class="g g4" style="margin-top:16px">${facts.map(([l, v], n) => `<div class="card kpi anim" style="animation-delay:${n * 50}ms"><div class="l">${esc(l)}</div><div style="font-weight:600;font-size:16px;margin-top:4px">${unk(v, "n/a")}</div></div>`).join("")}</div>
  <div class="g g21">${card("Profile", `<dl class="kv">${profile.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>${tags ? `<h3 style="margin-top:16px">Tags</h3>${tags}` : ""}`)}
   ${card("Related ideas", x.ideas.length ? `<div class="list">${x.ideas.map(i => `<div class="it" data-go="#/ideas/${esc(i.idea_id)}" style="cursor:pointer">${ring(i.score, 40)}<div style="min-width:0"><div class="t-name">${esc(i.name)}</div><div class="sub">Look-alike for ${esc(i.idea_id)}</div></div></div>`).join("")}</div>` : '<div class="empty">Not a look-alike for any idea</div>')}</div>
  ${(c.acquisition || []).length ? card("Acquisition", c.acquisition.map(a => `<div>${esc(a.target)} to ${esc(a.acquirer)} ${pill(label(a.status), a.status)} <span class="sub">${esc(a.announced_date || "")}</span></div>`).join("")) : ""}
  <div style="margin-top:16px">${card(`Similar companies (${fmtN(x.similar_total)})`, x.similar.length ? `<div class="co-grid">${x.similar.map(s => `<div class="co-card" data-go="#/companies/${esc(s.company_id)}">${avatar(s.name)}<div style="min-width:0"><div class="t-name">${esc(s.name)}</div><div class="sub">${esc(s.cohort || "")}</div><div class="sub clip">${esc(s.one_liner || "")}</div></div></div>`).join("")}</div>` : '<div class="empty">None</div>')}</div>
  <div style="margin-top:16px">${card("Sources", `<div class="list">${x.sources.map(s => `<div class="it"><div><a href="${safeUrl(s.final_url || s.requested_url)}" target="_blank" rel="noopener noreferrer">${esc(s.title || s.publisher || s.requested_url)}</a><div class="sub">${esc(s.publisher || "")} · retrieved ${esc((s.retrieved_at || "").slice(0, 10))}</div></div></div>`).join("") || '<div class="empty">None</div>'}</div>`)}</div>`;
}

/* ---------------- Compare ---------------- */
async function Compare(params) {
  const all = await api("/api/ideas");
  let ids = (params.ids || "").split(",").filter(Boolean);
  if (!ids.length) ids = all.filter(i => i.decision === "test").slice(0, 3).map(i => i.idea_id);
  const sel = ids.map(id => all.find(i => i.idea_id === id)).filter(Boolean).slice(0, 4);
  const keys = Object.keys((sel[0] || all[0] || {}).dimension_scores || {});
  POST.push(() => document.querySelectorAll(".cmpsel").forEach((e, n) => e.addEventListener("change", () => {
    const v = [...document.querySelectorAll(".cmpsel")].map(s => s.value).filter(Boolean); setQuery({ids: v.join(",")}); route();
  })));
  const opts = [["", "None"], ...all.map(i => [i.idea_id, `${i.idea_id} ${trunc(i.name, 48)}`])];
  const rows = [["Score", i => `<b>${unk(i.score_value, "n/a")}</b>`], ["Band", i => pill(i.band || "unranked", "band")], ["Decision", i => decisionPill(i.decision)],
    ...keys.map(k => [label(k), i => `<div class="track" style="width:120px;display:inline-block;vertical-align:middle;margin-right:8px"><i style="width:${(i.dimension_scores[k] ?? 0) * 10}%"></i></div>${unk(i.dimension_scores[k], "n/a")}`]),
    ["Buyer", i => esc(i.buyer)], ["Price", i => esc(i.price_hypothesis)], ["Hours a week", i => unk(i.recurring_founder_hours_week, "n/a")], ["Look-alikes", i => fmtN(i.lookalike_count || 0)], ["Biggest risk", i => esc(i.biggest_risk)]];
  return `<div class="ph"><div><h1>Compare ideas</h1><div class="sub">Pick up to four</div></div></div>
  <div class="toolbar">${[0, 1, 2, 3].map(n => `<select class="cmpsel" style="max-width:320px">${opts.map(([v, l]) => `<option value="${esc(v)}" ${sel[n]?.idea_id === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`).join("")}</div>
  ${sel.length ? `<div class="g g12">${card("Dimension profile", radar(keys, sel.map((i, j) => ({name: i.name, values: keys.map(k => i.dimension_scores[k]), color: PAL[j], fill: .12})), {size: 340}))}
   <div class="tbl" style="max-height:none"><table><thead><tr><th></th>${sel.map((i, j) => `<th style="white-space:normal"><a href="#/ideas/${esc(i.idea_id)}" style="color:${PAL[j]}">${esc(i.name)}</a></th>`).join("")}</tr></thead>
   <tbody>${rows.map(([l, f]) => `<tr><td class="nw muted">${esc(l)}</td>${sel.map(i => `<td>${f(i)}</td>`).join("")}</tr>`).join("")}</tbody></table></div></div>` : '<div class="card empty">Choose ideas to compare</div>'}`;
}

/* ---------------- Evidence ---------------- */
const ES = {tab: "claims", q: "", page: 0, k: null, d: 1};
const CLAIM_COLS = [
  {label: "ID", sort: r => r.claim_id, html: r => `<span class="sub nw">${esc(r.claim_id)}</span>`},
  {label: "About", sort: r => r.subject, html: r => clip(r.subject, "s")},
  {label: "Claim", html: r => clip(typeof r.value === "object" ? JSON.stringify(r.value) : r.value)},
  {label: "Type", sort: r => r.evidence_type, html: r => pill(label(r.evidence_type), "tag")},
  {label: "Confidence", sort: r => ({high: 3, medium: 2, low: 1})[r.confidence], html: r => pill(r.confidence, r.confidence === "high" ? "pass" : r.confidence === "low" ? "fail" : "unknown")},
  {label: "Sources", num: 1, sort: r => (r.source_ids || []).length, html: r => fmtN((r.source_ids || []).length)},
];
const SRC_COLS = [
  {label: "Title", sort: r => r.title || r.publisher, html: r => `<a href="${safeUrl(r.final_url || r.requested_url)}" target="_blank" rel="noopener noreferrer" class="clip m">${esc(r.title || r.publisher || r.requested_url)}</a><div class="sub">${esc(r.source_id)}</div>`},
  {label: "Publisher", sort: r => r.publisher, html: r => clip(r.publisher, "s")},
  {label: "Type", sort: r => r.source_type, html: r => esc((r.source_type || "").replace(/_/g, " "))},
  {label: "Primary", sort: r => r.primary ? 1 : 0, html: r => r.primary ? pill("Primary", "pass") : pill("Secondary", "tag")},
  {label: "Published", sort: r => r.published_date, html: r => `<span class="nw">${unk(r.published_date, "n/a")}</span>`},
  {label: "Access", sort: r => r.access_status, html: r => pill(label(r.access_status), r.access_status === "opened" ? "pass" : r.access_status === "snippet_only" ? "unknown" : "fail")},
];
async function Evidence(params) {
  if (params.tab) ES.tab = params.tab;
  const [s, list] = await Promise.all([api("/api/stats"), api(ES.tab === "sources" ? "/api/sources" : "/api/claims")]), se = s.evidence;
  const cols = ES.tab === "sources" ? SRC_COLS : CLAIM_COLS, ql = ES.q.toLowerCase();
  const rows = sortRows(list.filter(r => !ql || JSON.stringify(r).toLowerCase().includes(ql)), cols, ES), page = Math.min(ES.page, Math.max(0, Math.ceil(rows.length / 50) - 1));
  POST.push(() => {
    onSeg("et", v => { ES.tab = v; ES.page = 0; ES.k = null; setQuery({tab: v}); route(); });
    onInput("eq", v => { ES.q = v; ES.page = 0; route().then(() => { const e = document.getElementById("eq"); e.focus(); e.setSelectionRange(v.length, v.length); }); });
  });
  const opened = se.by_access.find(d => d.label === "opened")?.value || 0, tot = se.by_access.reduce((a, d) => a + d.value, 0);
  return `<div class="ph"><div><h1>Evidence</h1><div class="sub">Every claim links to the sources behind it</div></div><a href="${exportHref(ES.tab)}"><button>Export CSV</button></a></div>
  <div class="g g4">${kpi("Sources", tot, undefined, 0)}${kpi("Read in full", opened, opened / Math.max(tot, 1), 60)}${kpi("Claims", se.claims_by_type.reduce((a, d) => a + d.value, 0), undefined, 120)}
   ${kpi("High-confidence claims", se.claims_by_conf.find(d => d.label === "high")?.value || 0, (se.claims_by_conf.find(d => d.label === "high")?.value || 0) / Math.max(se.claims_by_conf.reduce((a, d) => a + d.value, 0), 1), 180)}</div>
  <div class="g g3">${card("Source access", donut(se.by_access))}${card("Source types", hbar(se.by_type, {color: PAL[1], labelW: 150}))}${card("Claim types", donut(se.claims_by_type.map(d => ({...d, label: d.label}))))}</div>
  <div class="toolbar">${seg("et", ES.tab, [["claims", "Claims"], ["sources", "Sources"]])}${searchBox("eq", ES.q, ES.tab === "sources" ? "Search sources" : "Search claims")}</div>
  ${sortableTable(cols, rows.slice(page * 50, (page + 1) * 50), ES, "evSort")}${pager(rows.length, page, 50, "evPage")}`;
}
function evPage(p) { ES.page = p; route(); window.scrollTo({top: 0, behavior: "smooth"}); }
function evSort(i) { ES.d = ES.k === i ? -ES.d : 1; ES.k = i; ES.page = 0; route(); }

/* ---------------- Acquisitions ---------------- */
const AS = {status: "", q: ""};
async function Acquisitions(params) {
  if (params.status !== undefined) AS.status = params.status;
  const [a, s] = await Promise.all([api("/api/acquisitions"), api("/api/stats")]), ql = AS.q.toLowerCase();
  const rows = a.filter(x => (!AS.status || x.status === AS.status) && (!ql || JSON.stringify(x).toLowerCase().includes(ql)));
  POST.push(() => {
    onChange("as", v => { AS.status = v; setQuery({status: v}); route(); });
    onInput("aq", v => { AS.q = v; route().then(() => { const e = document.getElementById("aq"); e.focus(); e.setSelectionRange(v.length, v.length); }); });
  });
  const sect = (t, v) => isNil(v) ? "" : `<h3 style="margin-top:14px">${t}</h3>${renderVal(v)}`;
  return `<div class="ph"><div><h1>Acquisitions</h1><div class="sub">${fmtN(rows.length)} of ${fmtN(a.length)} cases</div></div><a href="${exportHref("acquisitions")}"><button>Export CSV</button></a></div>
  <div class="g g12">${card("By status", donut(s.acquisitions.by_status, {go: d => `#/acquisitions?status=${d.label}`}))}${card("Announcements by quarter", vbar(s.acquisitions.by_quarter, {color: PAL[5]}))}</div>
  <div class="toolbar">${select("as", AS.status, [["", "Any status"], ...[...new Set(a.map(x => x.status))].map(v => [v, label(v)])])}${searchBox("aq", AS.q, "Search buyer, target, lessons")}</div>
  <div class="g g2">${rows.map((x, n) => `<div class="card anim" style="animation-delay:${n * 40}ms">
    <div style="display:flex;gap:14px;align-items:center;margin-bottom:12px">${avatar(x.target, 42)}<div style="flex:1;min-width:0"><div class="t-name" style="font-size:16px">${esc(x.target)}</div><div class="sub">acquired by ${esc(x.acquirer)}</div></div>${pill(label(x.status), x.status)}</div>
    <dl class="kv"><dt>Announced</dt><dd>${unk(x.announced_date, "n/a")}</dd><dt>Closed</dt><dd>${unk(x.close_date, "Not closed")}</dd>
     <dt>Price</dt><dd>${x.consideration ? esc(x.consideration) : `<span class="unk">${esc(x.consideration_missing_reason || "Not disclosed")}</span>`}</dd><dt>Deal</dt><dd>${unk(x.deal_type, "n/a")}</dd><dt>Buyer wanted</dt><dd>${unk(x.strategic_asset_sought, "n/a")}</dd></dl>
    ${sect("Statements", x.direct_statements)}${sect("Lessons you can use", x.lessons_transferable)}${sect("Lessons that do not apply", x.lessons_not_transferable)}</div>`).join("") || '<div class="card empty">No cases match</div>'}</div>`;
}

/* ---------------- live data ---------------- */
let lastSig = null;
async function poll() {
  if (STATIC) return;
  try {
    const r = await fetch("/api/version"); if (!r.ok) return;
    const {sig} = await r.json();
    if (lastSig !== null && sig !== lastSig) { CACHE = {}; route(); }
    lastSig = sig;
  } catch (e) { /* server not reachable; keep current view */ }
}
route(); poll(); setInterval(poll, 10000);
