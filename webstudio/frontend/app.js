/* ================= NanoPro Reel Maker v2.4 — Web Studio front-end ================= */
const API = "";
let STATE = {
  options: null,
  manifest: { assets: [], categories: {} },
  config: {},
  blueprint: null,        // current timeline
  blueprintId: null,
  activeScene: 0,
  playing: false,
  playPos: 0,
  playTimer: null,
  renderJobId: null,
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function toast(msg, kind = "") {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast " + kind;
  t.hidden = false;
  clearTimeout(t._h);
  t._h = setTimeout(() => (t.hidden = true), 3600);
}

async function api(path, opts) {
  const res = await fetch(API + path, opts);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

/* ------------------------------ boot ------------------------------ */
(async function boot() {
  await checkHealth();
  await Promise.all([loadOptions(), loadManifest(), loadConfig()]);
  await loadSample();
  bindEvents();
  renderAssetsTree();
  renderAssetGrid();
  updateChipsFromBlueprint();
  setInterval(checkHealth, 20000);
})();

async function checkHealth() {
  const dot = $("#connDot"), txt = $("#connText");
  try {
    await api("/api/health");
    dot.className = "conn-dot online"; txt.textContent = "server online";
  } catch (e) {
    dot.className = "conn-dot offline"; txt.textContent = "server offline";
  }
}

async function loadOptions() {
  const o = await api("/api/options");
  STATE.options = o;
  fillSelect("#formatSel", o.formats, (o.defaults && o.defaults.format_ratio) || "9:16");
  fillSelect("#durationSel", o.durations, "standard");
  fillSelect("#languageSel", o.languages, "hi");
  fillSelect("#modelSel", o.models, "auto_topic_matched");
  fillSelect("#exportSel", o.export_qualities || [], (o.defaults && o.defaults.export_key) || "auto_hardware");
  updateStatusFps();
}

function fillSelect(sel, items, selectedId) {
  const el = $(sel);
  el.innerHTML = items.map((it) => `<option value="${it.id}">${it.label}</option>`).join("");
  if (selectedId) el.value = selectedId;
}

/* Report the FPS/resolution of the active export quality so the render status
   always matches the mode that will actually be used. */
function updateStatusFps() {
  const el = $("#statusFps");
  if (!el) return;
  const opts = (STATE.options && STATE.options.export_qualities) || [];
  const exportSel = $("#exportSel");
  const chosen = opts.find((o) => o.id === (exportSel ? exportSel.value : "")) || opts[0];
  const formats = (STATE.options && STATE.options.formats) || [];
  const formatSel = $("#formatSel");
  const fmt = formats.find((f) => f.id === (formatSel ? formatSel.value : "")) || { width: 1080, height: 1920 };
  const scale = chosen ? (Number(chosen.res_scale) || 1) : 1;
  const fps = chosen ? chosen.fps : 30;
  el.textContent = `${fps} | Target: ${Math.round(fmt.width * scale)}x${Math.round(fmt.height * scale)}`;
}

async function loadManifest() {
  STATE.manifest = await api("/api/assets/manifest");
}

async function loadConfig() {
  STATE.config = await api("/api/config");
  if (STATE.config.project) $("#projectName").textContent = STATE.config.project.name || "Untitled_Reel";
}

async function loadSample() {
  const sample = await api("/api/sample");
  // convert the static sample into a timeline-shaped object for the UI
  const timeline = { ...sample, storyboard: sample.scenes.map((s, i) => normalizeScene(s, i)) };
  STATE.blueprint = timeline;
  applyBlueprint(timeline);
}

function normalizeScene(sc, i) {
  const vd = sc.visual_data || {};
  const startT = typeof sc.start_time === "number" ? sc.start_time : (sc.start_time ?? 0);
  return {
    scene_id: sc.scene_id || i + 1,
    index: i + 1,
    title: vd.title || sc.title || `Scene ${i + 1}`,
    role: sc.role || "content",
    start_time: Number(startT) || 0,
    end_time: Number(sc.end_time) || 0,
    duration: Number(sc.duration) || 7,
    narration: sc.narration || "",
    engine: sc.engine || "Auto (Topic-Matched)",
    visual_type: sc.visual_type || (vd.layout || "topic_block"),
    sfx_cue: sc.sfx_cue || "whoosh",
    subtitle: vd.subtitle || "",
    code_line: vd.code_line || "",
    blocks: (vd.blocks || []).map((b) => (typeof b === "object" ? b.label : b)),
  };
}

/* ------------------------------ blueprint apply ------------------------------ */
function applyBlueprint(timeline) {
  STATE.blueprint = timeline;
  const scenes = (timeline.storyboard && timeline.storyboard.length
    ? timeline.storyboard
    : (timeline.scenes || []).map(normalizeScene));
  STATE.scenes = scenes;
  STATE.activeScene = 0;
  renderStoryboard(scenes);
  renderTimeline(scenes, timeline);
  renderJson(timeline);
  renderPreview(scenes[0]);
  updateChipsFromBlueprint();
}

function updateChipsFromBlueprint() {
  const sc = STATE.scenes || [];
  const total = sc.reduce((a, s) => a + (Number(s.duration) || 0), 0) ||
    (STATE.blueprint && STATE.blueprint.total_duration_sec) || 0;
  $("#chipScenes").textContent = `${sc.length} Scenes`;
  $("#chipDuration").textContent = `${total.toFixed(1)}s`;
  $("#tabSceneBadge").textContent = sc.length;
  const res = $("#formatSel").value === "9:16" ? "1080x1920" : ($("#formatSel").value === "16:9" ? "1920x1080" : "1080x1080");
  $("#chipRes").textContent = res;
  $("#chipAssets").textContent = `Manifest: ${STATE.manifest.assets.length} Assets Loaded`;
  $("#assetCount").textContent = STATE.manifest.assets.length;
  $("#timecode").textContent = `00:00.00 / ${fmt(total)}`;
}

/* ------------------------------ storyboard ------------------------------ */
function renderStoryboard(scenes) {
  const wrap = $("#storyboardList");
  wrap.innerHTML = scenes.map((s, i) => {
    const end = s.end_time || (s.start_time + Number(s.duration || 0));
    return `
      <div class="scene-card ${i === STATE.activeScene ? "active" : ""}" data-idx="${i}">
        <div class="scene-thumb">${iconForScene(s)}</div>
        <div class="scene-info">
          <div class="scene-title">SCENE ${s.scene_id} (${fmt(s.start_time)}-${fmt(end)}s): ${esc(s.title)}
            <span class="role ${s.role}">${s.role}</span></div>
          <div class="scene-line"><span class="k">⏱ ${fmt(s.start_time)}-${fmt(end)}s, (${fmt(s.start_time)}-${fmt(end)}s)</span>
            <span class="k">🎙 Voiceover: Text:</span> <span>${esc(truncate(s.narration, 96))}</span></div>
        </div>
      </div>`;
  }).join("");
  $$(".scene-card").forEach((c) =>
    c.addEventListener("click", () => selectScene(Number(c.dataset.idx))));
}

function selectScene(i) {
  STATE.activeScene = i;
  $$(".scene-card").forEach((c, idx) => c.classList.toggle("active", idx === i));
  renderPreview((STATE.scenes || [])[i]);
  updatePlayhead((STATE.scenes || [])[i]);
}

function iconForScene(s) {
  const t = (s.title + " " + s.visual_type).toLowerCase();
  if (t.includes("hook") || t.includes("overview")) return "🪝";
  if (t.includes("test") || t.includes("lint")) return "🧪";
  if (t.includes("schema") || t.includes("contract")) return "🗂";
  if (t.includes("staging") || t.includes("deploy")) return "🚀";
  if (t.includes("production") || t.includes("release")) return "🏭";
  if (t.includes("drift") || t.includes("trap")) return "⚠";
  if (t.includes("rollback") || t.includes("quality")) return "🛡";
  if (t.includes("summary") || t.includes("checklist")) return "✅";
  return "◆";
}

/* ------------------------------ timeline ------------------------------ */
function renderTimeline(scenes, timeline) {
  const total = scenes.reduce((a, s) => a + (Number(s.duration) || 0), 0) || 1;
  const ruler = $("#tlRuler");
  const step = total <= 30 ? 5 : total <= 90 ? 10 : 20;
  let ticks = "";
  for (let t = 0; t <= total + 0.001; t += step) {
    const left = (t / total) * 100;
    ticks += `<div class="tick" style="left:${left}%"></div><div class="tlabel" style="left:${left}%">${t}s</div>`;
  }
  ruler.innerHTML = ticks;

  const labels = ["Layer 1: Ambient BG", "Layer 2: 3D Data Assets", "Layer 3: Motion & VFX",
    "Layer 4: Code & Callouts", "Layer 5: Word-Sync Captions", "Audio: TTS Voiceover", "Audio: SFX & Ducking"];
  const icons = ["▤", "▦", "✧", "</>", "T", "♪", "♫"];
  $("#tlLabels").innerHTML = labels.map((l, i) =>
    `<div class="tl-row"><div class="tl-label"><span class="lic">${icons[i]}</span>${l}</div></div>`).join("");

  const tracks = $("#tlTracks");
  const lane = (inner, cls = "") => `<div class="tl-row"><div class="tl-lane ${cls}" style="width:100%">${inner}</div></div>`;
  const blk = (scene, cls, label) => {
    const l = (scene.start_time / total) * 100;
    const w = ((scene.end_time - scene.start_time) / total) * 100;
    return `<div class="tl-block ${cls}" style="left:${l}%;width:${Math.max(w, 3)}%" data-idx="${scene.index - 1}">${esc(label || "")}</div>`;
  };

  let html = "";
  html += lane(`<div class="tl-block b-bg" style="left:0;width:100%">Continuous 9:16 Canvas</div>`);
  html += lane(scenes.map((s) => blk(s, "b-assets", (s.blocks && s.blocks[0]) || s.title)).join(""));
  html += lane(scenes.map((s) => blk(s, "b-motion", "✦")).join(""));
  html += lane(scenes.map((s) => blk(s, "b-code", s.code_line || "</>")).join(""));
  html += lane(scenes.map((s) => blk(s, "b-caption", s.subtitle || s.title)).join(""));
  html += lane(`<div class="tl-wave voice" style="left:0;width:100%"></div>`);
  html += lane(scenes.map((s) => {
    const l = (s.start_time / total) * 100;
    const w = ((s.end_time - s.start_time) / total) * 100;
    return `<div class="tl-wave sfx" style="left:${l}%;width:${Math.max(w, 3)}%"></div>`;
  }).join(""));
  tracks.innerHTML = html + `<div class="playhead" id="playhead" style="left:0%"></div>`;

  $$(".tl-block", ).forEach((b) => b.addEventListener("click", () => selectScene(Number(b.dataset.idx))));
}

function updatePlayhead(scene) {
  const scenes = STATE.scenes || [];
  const total = scenes.reduce((a, s) => a + (Number(s.duration) || 0), 0) || 1;
  const ph = $("#playhead");
  if (ph && scene) ph.style.left = ((scene.start_time / total) * 100) + "%";
  if (scene) $("#timecode").textContent = `${fmt(scene.start_time)} / ${fmt(total)}`;
}

/* ------------------------------ JSON view ------------------------------ */
function renderJson(timeline) {
  const cfg = STATE.config || {};
  const payload = { config: cfg, timeline };
  const text = JSON.stringify(payload, null, 2);
  $("#jsonView").innerHTML = highlightJson(text);
}

function highlightJson(text) {
  return esc(text)
    .replace(/&quot;([^&]*?)&quot;(\s*:)/g, '<span class="jk">"$1"</span>$2')
    .replace(/:\s&quot;([^&]*?)&quot;/g, ': <span class="js">"$1"</span>')
    .replace(/\b(-?\d+\.?\d*)\b/g, '<span class="jn">$1</span>')
    .replace(/\b(true|false|null)\b/g, '<span class="jb">$1</span>');
}

/* ------------------------------ assets ------------------------------ */
/* Manifest v3.0 (categories dict + category/semantic_tags/asset_id) with
   fallback to the legacy folders/kind/tags/name schema. */
const FOLDER_ICONS = { icons: "◈", "3d_motion": "❖", sfx: "♪", fonts: "T",
  theme_palettes: "◐", captions_ui: "▭", backgrounds: "▦" };
const KIND_GLYPHS = { sfx: "♪", fonts: "T", theme_palettes: "◐", "3d_motion": "❖",
  icons: "▦", captions_ui: "▭", backgrounds: "▧" };

function manifestFolders() {
  const cats = STATE.manifest.categories;
  if (cats && typeof cats === "object" && Object.keys(cats).length) {
    return Object.keys(cats).map((c) => ({ id: c, label: c + "/", kind: c, icon: FOLDER_ICONS[c] || "▸" }));
  }
  return STATE.manifest.folders || [];
}
function assetKind(a) { return a.category || a.kind || ""; }
function assetTags(a) { return a.semantic_tags || a.tags || []; }
function assetName(a) {
  if (a.name) return a.name;
  const stem = (a.path || "").split("/").pop().split(".")[0];
  return stem.replace(/[_-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()).trim();
}

function renderAssetsTree() {
  const folders = manifestFolders();
  const byKind = {};
  STATE.manifest.assets.forEach((a) => {
    const kind = assetKind(a);
    (byKind[kind] = byKind[kind] || []).push(a);
  });
  $("#assetsTree").innerHTML = folders.map((f) => {
    const items = byKind[f.kind] || byKind[f.id] || [];
    return `
      <div class="tree-folder" data-folder="${f.id}">
        <div class="tree-folder-head"><span class="caret">▶</span><span class="ic">${f.icon || "▸"}</span>${f.label}
          <span class="chip-mini" style="margin-left:auto">${items.length}</span></div>
        <div class="tree-items">${items.slice(0, 40).map((a) =>
          `<div class="tree-item"><span class="ic">${assetKind(a) === "fonts" ? "T" : "•"}</span>${esc(assetName(a))}</div>`).join("")}</div>
      </div>`;
  }).join("");
  $$(".tree-folder-head").forEach((h) =>
    h.addEventListener("click", () => h.parentElement.classList.toggle("open")));
  $$(".tree-folder").forEach((f, i) => { if (i < 2) f.classList.add("open"); });
}

let assetFilter = "all", assetQuery = "";
function renderAssetGrid() {
  const kinds = ["all", ...new Set(STATE.manifest.assets.map((a) => assetKind(a)))];
  $("#assetFilters").innerHTML = kinds.map((k) =>
    `<button class="filter-btn ${k === assetFilter ? "active" : ""}" data-kind="${k}">${k}</button>`).join("");
  $$(".filter-btn").forEach((b) => b.addEventListener("click", () => {
    assetFilter = b.dataset.kind; renderAssetGrid();
  }));
  const list = STATE.manifest.assets.filter((a) =>
    (assetFilter === "all" || assetKind(a) === assetFilter) &&
    (!assetQuery || (assetName(a) + " " + assetTags(a).join(" ") + " " + a.path).toLowerCase().includes(assetQuery)));
  $("#assetGrid").innerHTML = list.map((a) => {
    const kind = assetKind(a);
    const isSvg = a.path.endsWith(".svg");
    const thumb = isSvg
      ? `<img src="/api/assets/file?path=${encodeURIComponent(a.path)}" alt="${esc(assetName(a))}" loading="lazy"/>`
      : `<span class="ph">${KIND_GLYPHS[kind] || "▦"}</span>`;
    return `<div class="asset-tile"><div class="thumb">${thumb}</div>
      <div class="name">${esc(assetName(a))}</div>
      <div class="tags">${assetTags(a).slice(0, 3).map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>
      <div class="path">${esc(a.path)}</div></div>`;
  }).join("") || `<div class="qempty">No assets match the search.</div>`;
}

/* ------------------------------ preview canvas ------------------------------ */
function renderPreview(scene) {
  const frame = $("#previewFrame");
  const canvas = $("#previewCanvas");
  if (frame) { frame.hidden = true; }
  canvas.hidden = false;
  const ctx = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, "#0a1730"); g.addColorStop(0.5, "#0a1120"); g.addColorStop(1, "#060a14");
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  if (!scene) return;

  // grid
  ctx.strokeStyle = "rgba(56,189,248,0.06)"; ctx.lineWidth = 1;
  for (let x = 0; x < W; x += 30) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
  for (let y = 0; y < H; y += 30) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }

  // title pill
  ctx.fillStyle = "rgba(255,255,255,0.95)";
  ctx.font = "700 20px Inter, sans-serif";
  const title = (scene.title || "").toUpperCase();
  const tw = ctx.measureText(title).width;
  roundRect(ctx, (W - tw) / 2 - 16, 46, tw + 32, 40, 12);
  ctx.fillStyle = "#0f1a2e"; ctx.fill();
  ctx.strokeStyle = "rgba(56,189,248,0.5)"; ctx.stroke();
  ctx.fillStyle = "#eaf2ff"; ctx.textAlign = "center";
  ctx.fillText(title, W / 2, 72);

  // isometric blocks
  const blocks = (scene.blocks && scene.blocks.length ? scene.blocks : ["DB", "Transform", "Warehouse"]).slice(0, 4);
  const colors = ["#178de0", "#a45cff", "#16bfae", "#3475b7"];
  const bw = 66, gap = 10, totalW = blocks.length * bw + (blocks.length - 1) * gap;
  let bx = (W - totalW) / 2; const by = 180;
  blocks.forEach((b, i) => drawIso(ctx, bx, by + (i % 2 ? 14 : 0), bw, 74, colors[i % colors.length], String(b).slice(0, 12), `Step ${i + 1}`));
  bx += bw + gap;

  // wave bottom
  ctx.strokeStyle = "rgba(160,190,255,0.5)"; ctx.lineWidth = 2; ctx.beginPath();
  for (let x = 0; x <= W; x += 8) {
    const y = H - 150 + Math.sin(x / 26) * 12 + Math.sin(x / 9) * 3;
    x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  }
  ctx.stroke();

  // caption
  const cap = scene.subtitle || scene.narration || "";
  ctx.font = "600 14px Inter, sans-serif";
  const capT = truncate(cap, 42);
  const cw = ctx.measureText(capT).width;
  roundRect(ctx, (W - cw) / 2 - 14, H - 96, cw + 28, 34, 10);
  ctx.fillStyle = "rgba(6,12,24,0.85)"; ctx.fill();
  ctx.strokeStyle = "rgba(255,255,255,0.15)"; ctx.stroke();
  ctx.fillStyle = "#eaf2ff"; ctx.textAlign = "center";
  ctx.fillText(capT, W / 2, H - 73);

  // kicker
  ctx.font = "600 10px Inter, sans-serif"; ctx.fillStyle = "#7dd3fc"; ctx.textAlign = "left";
  ctx.fillText("AUTO TOPIC-MATCHED · 9:16", 16, 22);
  ctx.fillText(`SCENE ${scene.scene_id} · ${scene.role}`, 16, H - 16);
  ctx.textAlign = "right";
  ctx.fillText(scene.sfx_cue ? `♪ ${scene.sfx_cue}` : "", W - 16, H - 16);
  ctx.textAlign = "left";
}

function drawIso(ctx, x, y, w, h, color, label, sub) {
  ctx.save();
  ctx.fillStyle = hexA(color, 0.22);
  ctx.strokeStyle = color; ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(x + w / 2, y); ctx.lineTo(x + w, y + h * 0.28);
  ctx.lineTo(x + w / 2, y + h * 0.56); ctx.lineTo(x, y + h * 0.28); ctx.closePath();
  ctx.fill(); ctx.stroke();
  ctx.fillStyle = hexA(color, 0.12);
  ctx.beginPath();
  ctx.moveTo(x, y + h * 0.28); ctx.lineTo(x + w / 2, y + h * 0.56);
  ctx.lineTo(x + w / 2, y + h); ctx.lineTo(x, y + h * 0.72); ctx.closePath();
  ctx.fill(); ctx.stroke();
  ctx.fillStyle = hexA(color, 0.12);
  ctx.beginPath();
  ctx.moveTo(x + w, y + h * 0.28); ctx.lineTo(x + w / 2, y + h * 0.56);
  ctx.lineTo(x + w / 2, y + h); ctx.lineTo(x + w, y + h * 0.72); ctx.closePath();
  ctx.fill(); ctx.stroke();
  ctx.fillStyle = "#e8f2ff"; ctx.font = "600 10px Inter, sans-serif"; ctx.textAlign = "center";
  ctx.fillText(label, x + w / 2, y + h * 0.42);
  ctx.fillStyle = "#a9bfd9"; ctx.font = "500 8px Inter, sans-serif";
  ctx.fillText(sub, x + w / 2, y + h * 0.56);
  ctx.restore();
}

function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}
function hexA(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

/* ------------------------------ generate + render ------------------------------ */
function bindEvents() {
  $$(".tab").forEach((t) => t.addEventListener("click", () => {
    $$(".tab").forEach((x) => x.classList.remove("active"));
    t.classList.add("active");
    $$(".panel").forEach((p) => p.classList.remove("active"));
    $("#panel-" + t.dataset.tab).classList.add("active");
  }));
  $("#generateBtn").addEventListener("click", generateBlueprint);
  $("#renderBtn").addEventListener("click", renderReel);
  $("#copyJsonBtn").addEventListener("click", () => {
    navigator.clipboard.writeText($("#jsonView").innerText).then(() => toast("JSON copied", "ok"));
  });
  $("#assetSearch").addEventListener("input", (e) => { assetQuery = e.target.value.toLowerCase().trim(); renderAssetGrid(); });
  $("#playBtn").addEventListener("click", togglePlay);
  const exportSel = $("#exportSel");
  if (exportSel) exportSel.addEventListener("change", updateStatusFps);
  const formatSel = $("#formatSel");
  if (formatSel) formatSel.addEventListener("change", () => { updateStatusFps(); updateChipsFromBlueprint(); });
}

function voiceForLanguage() {
  const lang = $("#languageSel").value;
  const voices = (STATE.options && STATE.options.voices) || [];
  const pick = (pref) => (voices.find((v) => v.id === pref) || voices.find((v) => (v.lang || "").startsWith(lang)) || voices[0] || {}).id;
  if (lang === "hi") return pick("hi-IN-MadhurNeural");
  if (lang === "mr") return pick("mr-IN-ManoharNeural");
  return pick("en-US-ChristopherNeural");
}

async function generateBlueprint() {
  const topic = $("#topicInput").value.trim();
  if (!topic) { toast("Enter a topic first", "error"); return; }
  const btn = $("#generateBtn"); btn.disabled = true; $("#genSpinner").hidden = false;
  setProgress(4, "Generating blueprint…");
  try {
    const body = {
      topic,
      duration_mode: $("#durationSel").value,
      voice: voiceForLanguage(),
      format_ratio: $("#formatSel").value,
      model: $("#modelSel").value,
    };
    const { job_id } = await api("/api/blueprint", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    STATE.blueprintId = job_id;
    const job = await poll(job_id, (j) => setProgress(mapBlue(j.progress), j.message || j.stage));
    if (job.status === "error") throw new Error(job.error);
    applyBlueprint(job.result.timeline);
    appendLog(job.logs);
    setProgress(0, "Blueprint ready — configure & render.");
    toast(`Blueprint ready · ${job.result.scene_count} scenes`, "ok");
  } catch (e) {
    toast("Blueprint failed: " + e.message, "error");
  } finally {
    btn.disabled = false; $("#genSpinner").hidden = true;
  }
}

async function renderReel() {
  const btn = $("#renderBtn"); btn.disabled = true; $("#renderSpinner").hidden = false;
  setProgress(2, "Starting render pipeline…");
  $("#resultCard").hidden = true;
  try {
    const body = {
      blueprint_id: STATE.blueprintId,
      topic: $("#topicInput").value.trim(),
      voice: voiceForLanguage(),
      format_ratio: $("#formatSel").value,
      export_key: ($("#exportSel") && $("#exportSel").value) || "auto_hardware",
      caption_style: "clean_minimal",
      platform_safe_zone: "instagram_reels",
    };
    const { job_id } = await api("/api/render", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    STATE.renderJobId = job_id;
    switchTab("queue");
    const job = await poll(job_id, (j) => {
      setProgress(j.progress || 0, j.message || j.stage);
      $("#renderProgressLabel").textContent = renderLabel(j);
    });
    appendLog(job.logs);
    if (job.status === "error") throw new Error(job.error);
    showResult(job.result);
    toast("Reel rendered successfully 🎉", "ok");
  } catch (e) {
    toast("Render failed: " + e.message, "error");
    setProgress(0, "Render failed — " + e.message);
  } finally {
    btn.disabled = false; $("#renderSpinner").hidden = true;
  }
}

function renderLabel(j) {
  if (j.status === "error") return "Error: " + (j.error || "").slice(0, 80);
  if (j.status === "done") return "Render complete.";
  if (j.stage === "frames") return j.message || "Rendering frames…";
  return `${j.stage || "working"} · ${j.progress || 0}%`;
}

async function poll(jobId, onTick) {
  let last = null;
  for (;;) {
    const j = await api(`/api/jobs/${jobId}?log_tail=60`);
    if (onTick) onTick(j);
    appendLog(j.logs);
    if (j.status === "done" || j.status === "error") return j;
    await sleep(700);
  }
}

function appendLog(logs) {
  if (!logs || !logs.length) return;
  const lines = logs.map((l) => `[${new Date(l.t * 1000).toLocaleTimeString()}] ${l.level === "error" ? "✖" : "›"} ${l.message}`);
  $("#logView").textContent = lines.join("\n");
  const q = $("#queueList");
  if (STATE.renderJobId) {
    q.innerHTML = `<div class="qrow"><span class="qid">${STATE.renderJobId}</span><span class="qkind">render</span>
      <span class="qstatus running">in progress</span></div>`;
  }
}

function showResult(r) {
  const card = $("#resultCard");
  card.hidden = false;
  const v = $("#resultVideo");
  v.src = r.video_url; v.load();
  $("#downloadLink").href = r.video_url;
  $("#downloadLink").setAttribute("download", r.video_filename);
  const qa = r.visual_qa || (r.timeline && r.timeline.visual_qa) || {};
  const qaLabel = qa.status === "reviewed"
    ? `Visual QA: ${qa.provider || "vision"} ${qa.verdict || "reviewed"} · ${qa.corrections_applied || 0} correction(s)`
    : `Visual QA: ${qa.reason || qa.status || "not reported"}`;
  $("#resultMeta").innerHTML =
    `◉ ${r.video_filename}<br>${r.resolution} @ ${r.fps} FPS · ${r.duration_sec}s · ${r.scenes} scenes · ${r.words} words<br>Encoded in ${r.elapsed_sec}s · ${esc(qaLabel)}`;
  const fpsRow = $("#statusFps");
  if (fpsRow && r.fps) fpsRow.textContent = `${r.fps} | Target: ${r.resolution}`;
  setProgress(100, `Rendered ${r.video_filename} (${r.elapsed_sec}s)`);
  if (r.timeline) applyBlueprint(r.timeline);
  // show a rendered frame inside the phone preview if available
  loadSceneFrame(STATE.activeScene + 1);
}

async function loadSceneFrame(sceneIdx) {
  try {
    const r = await api(`/api/frames/${sceneIdx}`);
    if (r && r.url) {
      const img = $("#previewFrame");
      img.src = r.url; img.hidden = false;
      $("#previewCanvas").hidden = true;
    }
  } catch (e) { /* no frames yet — keep the vector preview */ }
}

/* ------------------------------ playback ------------------------------ */
function togglePlay() {
  STATE.playing = !STATE.playing;
  $("#playBtn").textContent = STATE.playing ? "⏸" : "▶";
  if (STATE.playing) {
    STATE.playTimer = setInterval(() => {
      STATE.playPos += 0.1;
      const scenes = STATE.scenes || [];
      const total = scenes.reduce((a, s) => a + (Number(s.duration) || 0), 0) || 1;
      if (STATE.playPos > total) STATE.playPos = 0;
      const idx = scenes.findIndex((s) => STATE.playPos >= s.start_time && STATE.playPos < s.end_time);
      if (idx >= 0 && idx !== STATE.activeScene) selectScene(idx);
      const ph = $("#playhead");
      if (ph) ph.style.left = ((STATE.playPos / total) * 100) + "%";
      $("#timecode").textContent = `${fmt(STATE.playPos)} / ${fmt(total)}`;
    }, 100);
  } else clearInterval(STATE.playTimer);
}

/* ------------------------------ helpers ------------------------------ */
function setProgress(pct, label) {
  $("#renderProgressBar").style.width = Math.max(0, Math.min(100, pct)) + "%";
  if (label) $("#renderProgressLabel").textContent = label;
}
function mapBlue(p) { return Math.round((p || 0) * 0.9) + 6; }
function switchTab(name) { $(`.tab[data-tab="${name}"]`)?.click(); }
function sleep(ms) { return new Promise((r) => setTimeout(r, ms)); }
function fmt(n) { n = Number(n) || 0; return n.toFixed(2); }
function truncate(s, n) { s = String(s || ""); return s.length > n ? s.slice(0, n - 1) + "…" : s; }
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }
