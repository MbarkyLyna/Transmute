const $ = (id) => document.getElementById(id);
let srcEd, outEd, cy, lastCode = "", lastName = "translation";
const COLORS = { paragraph: "#172033", data: "#8a94a6", call: "#a15c00", copy: "#a15c00", file: "#0f8a5f" };

const base = "https://cdn.jsdelivr.net/npm/monaco-editor@0.52.2/min/vs";
require.config({ paths: { vs: base } });
window.MonacoEnvironment = {
  getWorkerUrl: () => URL.createObjectURL(new Blob(
    [`self.MonacoEnvironment={baseUrl:'${base}/../'};importScripts('${base}/base/worker/workerMain.js');`],
    { type: "text/javascript" })),
};
const monacoReady = new Promise((res) => require(["vs/editor/editor.main"], () => {
  const opt = { automaticLayout: true, minimap: { enabled: false }, fontFamily: "IBM Plex Mono", fontSize: 12, scrollBeyondLastLine: false };
  srcEd = monaco.editor.create($("src"), { ...opt, language: "cobol", readOnly: true, value: "" });
  outEd = monaco.editor.create($("out"), { ...opt, language: "python", readOnly: true, value: "# The translation appears here." });
  res();
}));

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const api = (p, o) => fetch(p, o).then((r) => (r.ok ? r.json() : r.json().then((e) => Promise.reject(new Error(e.detail || r.statusText)))));
const banner = (m) => { $("bannertext").textContent = m || ""; $("banner").classList.toggle("hidden", !m); };
const chip = (t, cls = "") => `<span class="chip ${cls}"><span class="dot"></span>${esc(t)}</span>`;

async function init() {
  const [health, samples] = await Promise.all([api("/api/health"), api("/api/samples")]);
  $("chips").innerHTML = (health.mock ? chip("MOCK LLM: canned answers, no real model", "warn") : chip(health.model, "ok"))
    + chip("reference: " + (health.cobc && health.verify_mode !== "golden" ? "GnuCOBOL live" : "recorded outputs"));
  $("sample").innerHTML = samples.map((s) => `<option value="${esc(s.id)}">${esc(s.title)}</option>`).join("");
  await monacoReady;
  await loadSample();
}

async function loadSample() {
  banner("");
  resetResults();
  const s = await api("/api/samples/" + $("sample").value);
  srcEd.setValue(s.source);
  $("meta").textContent = `${s.tests.length} test inputs`;
  await analyze(s.tests.length);
}

function resetResults() {
  $("attempts").innerHTML = '<p class="empty">Press <b>Migrate and verify</b> to see each attempt, its pass rate, and any failing test with the exact output difference.</p>';
  $("report").classList.add("hidden");
  lastCode = "";
  if (outEd) outEd.setValue("# The translation appears here.");
  $("pytitle").textContent = "Python translation";
}

async function analyze(nTests) {
  const g = await api("/api/analyze", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sample: $("sample").value }) });
  drawGraph(g);
  const paras = g.elements.filter((e) => e.data.type === "paragraph").length;
  $("meta").textContent = `${g.program_id}: ${paras} paragraphs, ${g.data_items.length} data items, ${g.source_format} format`
    + (g.unreachable.length ? `, unreachable: ${g.unreachable.join(", ")}` : "") + (nTests ? `, ${nTests} test inputs` : "");
}

function drawGraph(g) {
  cy && cy.destroy();
  cy = cytoscape({
    container: $("cy"), elements: g.elements, layout: { name: "cose", animate: false, padding: 24, nodeRepulsion: 12000, idealEdgeLength: 90 },
    style: [
      { selector: "node", style: { label: "data(label)", "font-size": 9, "font-family": "IBM Plex Mono", "text-valign": "bottom", "text-margin-y": 3,
          "background-color": (n) => COLORS[n.data("type")] || "#999", width: 16, height: 16, "text-background-color": "#fff", "text-background-opacity": 0.8, "text-background-padding": 1 } },
      { selector: 'node[type="data"]', style: { shape: "round-rectangle", width: 12, height: 12 } },
      { selector: 'node[type="file"]', style: { shape: "diamond", width: 18, height: 18 } },
      { selector: "node[?unreachable]", style: { "background-color": "#c2352b", "border-width": 2, "border-color": "#c2352b" } },
      { selector: "edge", style: { width: 1, "line-color": "#b9c0cf", "target-arrow-color": "#b9c0cf", "target-arrow-shape": "triangle", "curve-style": "bezier", "arrow-scale": .7 } },
      { selector: 'edge[kind="perform"]', style: { width: 2, "line-color": "#172033", "target-arrow-color": "#172033" } },
      { selector: 'edge[kind="uses"]', style: { "line-style": "dashed" } },
      { selector: 'edge[kind="goto"]', style: { width: 2, "line-color": "#a15c00", "target-arrow-color": "#a15c00", "line-style": "dotted" } },
      { selector: 'edge[kind="io"]', style: { width: 2, "line-color": "#0f8a5f", "target-arrow-color": "#0f8a5f" } },
    ],
  });
}

function attemptRow(n) {
  if ($("attempts").querySelector(".empty")) $("attempts").innerHTML = "";
  const d = document.createElement("div");
  d.id = "att" + n; d.className = "card";
  d.innerHTML = `<div class="flex justify-between items-center"><b>Attempt ${n}</b><span class="pill" data-s>asking the model...</span></div><div class="bar mt-2"><i></i></div><div data-c class="mt-2 space-y-1"></div>`;
  $("attempts").appendChild(d);
}

function attemptDone(e) {
  const d = $("att" + e.attempt), pct = Math.round(e.pass_rate * 100), ok = pct === 100;
  const pill = d.querySelector("[data-s]");
  pill.textContent = `${e.passed}/${e.total} tests pass`; pill.className = "pill " + (ok ? "ok" : "bad");
  const i = d.querySelector(".bar > i"); i.style.width = pct + "%"; i.className = ok ? "ok" : "part";
  d.querySelector("[data-c]").innerHTML = (ok ? `<span class="text-xs" style="color:var(--muted)">${e.latency_s}s, ${e.prompt_tokens + e.completion_tokens} tokens</span>` : "")
    + e.cases.filter((c) => !c.passed).map((c) =>
    `<details><summary class="cursor-pointer mono text-xs" style="color:var(--bad)">${esc(c.name)}</summary><pre class="diff mono">${esc(c.diff || "")}${c.error ? "\n" + esc(c.error) : ""}</pre></details>`).join("");
}

function unitRow(e, done) {
  if ($("attempts").querySelector(".empty")) $("attempts").innerHTML = "";
  const id = "unit" + (done ? e.name : e.unit);
  let d = $(id);
  if (!d) { d = document.createElement("div"); d.id = id; d.className = "mono text-xs"; d.style.color = "var(--muted)"; $("attempts").appendChild(d); }
  d.textContent = done ? `${e.name} [${e.paragraphs.join(", ")}] wave ${e.wave}: ${e.calls} call(s), ${e.prompt_tokens + e.completion_tokens} tokens`
                       : `${e.unit} [${e.paragraphs.join(", ")}] wave ${e.wave}: translating...`;
}

function showReport(r) {
  const ok = r.converged;
  const mods = (r.modules || []).length > 1 || r.mode === "modular"
    ? `<table class="units"><tr><th>unit</th><th>paragraphs</th><th>wave</th><th>calls</th><th>tokens</th></tr>${r.modules.map((m) =>
        `<tr><td>${esc(m.name)}</td><td>${esc(m.paragraphs.join(", "))}</td><td>${m.wave}</td><td>${m.calls}</td><td>${m.prompt_tokens + m.completion_tokens}</td></tr>`).join("")}</table>` : "";
  $("report").classList.remove("hidden");
  $("report").innerHTML = `<span class="verdict ${ok ? "ok" : "bad"}">${esc(r.verdict.replace(/_/g, " "))}${r.mock ? " (MOCK LLM)" : ""}</span>
    <dl class="metrics">
      <div><dt>Iterations</dt><dd>${r.iterations}</dd></div><div><dt>Tokens</dt><dd>${r.prompt_tokens + r.completion_tokens}</dd></div>
      <div><dt>Cost</dt><dd>${r.cost_eur} EUR</dd></div><div><dt>Wall time</dt><dd>${r.wall_s}s</dd></div>
      <div><dt>Reference</dt><dd>${esc(r.verify_mode)}</dd></div><div><dt>Strategy</dt><dd>${esc(r.mode || "whole")}</dd></div>
    </dl>${mods}
    <p class="text-xs mt-3" style="color:var(--muted)">${esc(r.caveat)} <a class="underline" style="color:var(--accent-dark)" download="report.json" href="data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(r, null, 2))}">Download report.json</a></p>`;
}

function setRunning(on) {
  $("run").disabled = on; $("analyze").disabled = on; $("sample").disabled = on; $("mode").disabled = on;
  $("run").classList.toggle("running", on);
  $("runlabel").textContent = on ? "Working..." : "Migrate and verify";
}

async function migrate() {
  banner(""); resetResults(); setRunning(true);
  $("attempts").innerHTML = '<p class="empty">Sending the program to the model. Reasoning models can take a minute or two.</p>';
  try {
    const r = await fetch("/api/migrate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sample: $("sample").value, mode: $("mode").value || null }) });
    if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
    const reader = r.body.getReader(), dec = new TextDecoder(); let buf = "";
    for (;;) {
      const { value, done } = await reader.read(); if (done) break;
      buf += dec.decode(value, { stream: true });
      let k; while ((k = buf.indexOf("\n\n")) >= 0) { handle(JSON.parse(buf.slice(6, k))); buf = buf.slice(k + 2); }
    }
  } catch (e) { banner(e.message); } finally { setRunning(false); }
}

function handle(e) {
  if (e.type === "analysis") drawGraph(e.graph);
  else if (e.type === "unit_start") unitRow(e, false);
  else if (e.type === "unit_done") unitRow(e, true);
  else if (e.type === "attempt_start") attemptRow(e.attempt);
  else if (e.type === "code") { lastCode = e.code; outEd.setValue(e.code); $("pytitle").textContent = `Python translation (attempt ${e.attempt})`; }
  else if (e.type === "attempt_result") attemptDone(e);
  else if (e.type === "done") { lastName = $("sample").value; showReport(e.report); }
  else if (e.type === "error") banner(e.message);
}

$("sample").onchange = () => loadSample().catch((e) => banner(e.message));
$("analyze").onclick = () => analyze().catch((e) => banner(e.message));
$("run").onclick = migrate;
$("bannerclose").onclick = () => banner("");
$("copy").onclick = async () => { try { await navigator.clipboard.writeText(outEd.getValue()); $("copy").textContent = "Copied"; setTimeout(() => ($("copy").textContent = "Copy"), 1500); } catch { banner("Copy failed: select the code and press Ctrl+C."); } };
$("download").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([outEd.getValue()], { type: "text/x-python" }));
  a.download = lastName + ".py"; a.click(); URL.revokeObjectURL(a.href);
};
init().catch((e) => banner(e.message));
