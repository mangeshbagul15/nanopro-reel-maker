"""Unified registry, AI multi-engine authoring pass, and topic-driven adapters
for all 45 browser render engines in NanoPro HTML 2.5D mode.

Every engine obeys the deterministic progress contract used by
``core.web_generative_engine``:
- ``canvas``: ``window.__npCanvas(p, ctx, w, h)``
- ``three``: ``window.__npThreeSetup(host, w, h)`` + ``window.__npThree(p)``
- ``gsap``: ``window.__npMotionSetup(host, w, h)`` + ``window.__npMotion(p)``
- ``rive``: ``window.__npRiveSetup(host, w, h, url)`` + ``window.__npRive(p)``
- Extended 41 engines: ``window.__np<Name>Setup(host, w, h)`` + ``window.__np<Name>(p)``

Provenance is tracked honestly per engine key:
- ``engine_source_<k> == "ai"``: returned directly by an LLM provider.
- ``engine_source_<k> == "user"``: edited manually in the studio tab.
- ``engine_source_<k> == "local_adapter"``: generated deterministically from the
  scene's real title/blocks/narration/metrics when an AI call skipped or failed
  that engine (or when populating all 45 tabs offline).
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

CORE_ENGINE_KEYS: Tuple[str, ...] = ("canvas", "three", "gsap", "rive")
EXTRA_ENGINE_KEYS: Tuple[str, ...] = (
    "babylon", "anime", "typed", "particles", "d3", "echarts", "chartjs",
    "mermaid", "cytoscape", "rough", "two", "matter",
    "glsl", "webgpu", "framermotion", "popmotion", "lucide", "simpleicons",
    "skillicons", "paper", "theatre", "sigma", "rapier", "graphviz",
    "r3f", "flow", "tremor", "magicui",
    "p5", "fabric", "konva", "zdog", "pts",
    "plotly", "vis", "oplot",
    "hljs", "svgjs", "autoanimate",
    "litegraph", "regl",
)
ALL_ENGINE_KEYS: Tuple[str, ...] = CORE_ENGINE_KEYS + EXTRA_ENGINE_KEYS

# key -> (Display Label, Setup/Hook Name, Group, Short API Contract Hint)
ENGINE_SPECS: Dict[str, Dict[str, str]] = {
    "canvas": {"label": "Remotion / Canvas", "name": "Canvas", "group": "2D Canvas", "contract": "window.__npCanvas=function(p,ctx,w,h){}"},
    "three": {"label": "Three.js / WebGL", "name": "Three", "group": "3D & Shaders", "contract": "THREE global; window.__npThreeSetup(host,w,h) + window.__npThree(p)"},
    "gsap": {"label": "GSAP / Pixi", "name": "Motion", "group": "Motion", "contract": "gsap + PIXI globals; window.__npMotionSetup(host,w,h) + window.__npMotion(p)"},
    "rive": {"label": "Rive Interactive", "name": "Rive", "group": "Motion", "contract": "rive global; window.__npRiveSetup(host,w,h,url) + window.__npRive(p)"},
    "babylon": {"label": "Babylon.js 3D", "name": "Babylon", "group": "3D & Shaders", "contract": "BABYLON global; __npBabylonSetup/__npBabylon"},
    "anime": {"label": "Anime.js", "name": "Anime", "group": "Motion", "contract": "anime global; __npAnimeSetup/__npAnime"},
    "typed": {"label": "Typed.js", "name": "Typed", "group": "UI & Code", "contract": "Typed global; __npTypedSetup/__npTyped"},
    "particles": {"label": "Particles.js", "name": "Particles", "group": "Creative 2D", "contract": "particlesJS global; __npParticlesSetup/__npParticles"},
    "d3": {"label": "D3.js", "name": "D3", "group": "Data & Charts", "contract": "d3 global; __npD3Setup/__npD3"},
    "echarts": {"label": "ECharts", "name": "Echarts", "group": "Data & Charts", "contract": "echarts global; __npEchartsSetup/__npEcharts"},
    "chartjs": {"label": "Chart.js", "name": "Chartjs", "group": "Data & Charts", "contract": "Chart global; __npChartjsSetup/__npChartjs"},
    "mermaid": {"label": "Mermaid", "name": "Mermaid", "group": "Graphs & Diagrams", "contract": "mermaid global; __npMermaidSetup/__npMermaid"},
    "cytoscape": {"label": "Cytoscape.js", "name": "Cytoscape", "group": "Graphs & Diagrams", "contract": "cytoscape global; __npCytoscapeSetup/__npCytoscape"},
    "rough": {"label": "Rough.js", "name": "Rough", "group": "Creative 2D", "contract": "rough global; __npRoughSetup/__npRough"},
    "two": {"label": "Two.js", "name": "Two", "group": "Creative 2D", "contract": "Two global; __npTwoSetup/__npTwo"},
    "matter": {"label": "Matter.js", "name": "Matter", "group": "Physics", "contract": "Matter global; __npMatterSetup/__npMatter"},
    "glsl": {"label": "GLSL Shader", "name": "Glsl", "group": "3D & Shaders", "contract": "NPShader.create(host,w,h,fragSrc); __npGlslSetup/__npGlsl"},
    "webgpu": {"label": "WebGPU / WGSL", "name": "Webgpu", "group": "3D & Shaders", "contract": "NPWebGPU.create(host,w,h,wgslSrc); __npWebgpuSetup/__npWebgpu"},
    "framermotion": {"label": "Framer Motion", "name": "Framermotion", "group": "Motion", "contract": "Motion global; __npFramermotionSetup/__npFramermotion"},
    "popmotion": {"label": "Popmotion", "name": "Popmotion", "group": "Motion", "contract": "popmotion global; __npPopmotionSetup/__npPopmotion"},
    "lucide": {"label": "Lucide Icons", "name": "Lucide", "group": "UI & Code", "contract": "lucide global; __npLucideSetup/__npLucide"},
    "simpleicons": {"label": "Simple Icons", "name": "Simpleicons", "group": "UI & Code", "contract": "window.SIMPLE_ICONS[slug]={t,d,h}; __npSimpleiconsSetup/__npSimpleicons"},
    "skillicons": {"label": "Skill Icons", "name": "Skillicons", "group": "UI & Code", "contract": "window.SKILL_ICONS[key]=svgString; __npSkilliconsSetup/__npSkillicons"},
    "paper": {"label": "Paper.js", "name": "Paper", "group": "Creative 2D", "contract": "paper global; __npPaperSetup/__npPaper"},
    "theatre": {"label": "Theatre.js", "name": "Theatre", "group": "Motion", "contract": "Theatre.getProject global; __npTheatreSetup/__npTheatre"},
    "sigma": {"label": "Sigma.js", "name": "Sigma", "group": "Graphs & Diagrams", "contract": "sigma global; __npSigmaSetup/__npSigma"},
    "rapier": {"label": "Rapier Physics", "name": "Rapier", "group": "Physics", "contract": "RAPIER global (async init); __npRapierSetup/__npRapier"},
    "graphviz": {"label": "Graphviz", "name": "Graphviz", "group": "Graphs & Diagrams", "contract": "Viz global; __npGraphvizSetup/__npGraphviz"},
    "r3f": {"label": "React Three Fiber", "name": "R3f", "group": "3D & Shaders", "contract": "NPR3F.h / NPR3F.THREE / NPR3F.mount; __npR3fSetup/__npR3f"},
    "flow": {"label": "React Flow", "name": "Flow", "group": "Graphs & Diagrams", "contract": "NPFlow.h / NPFlow.ReactFlow / NPFlow.mount; __npFlowSetup/__npFlow"},
    "tremor": {"label": "Tremor", "name": "Tremor", "group": "UI & Code", "contract": "NPTremor.h / Card / Metric / AreaChart / BarList / Tracker; __npTremorSetup/__npTremor"},
    "magicui": {"label": "MagicUI", "name": "Magicui", "group": "UI & Code", "contract": "NPMagicUI.h / Meteors / ShimmerButton / NumberTicker / BorderBeam; __npMagicuiSetup/__npMagicui"},
    "p5": {"label": "p5.js", "name": "P5", "group": "Creative 2D", "contract": "p5 instance mode; __npP5Setup/__npP5"},
    "fabric": {"label": "Fabric.js", "name": "Fabric", "group": "Creative 2D", "contract": "fabric.StaticCanvas; __npFabricSetup/__npFabric"},
    "konva": {"label": "Konva.js", "name": "Konva", "group": "Creative 2D", "contract": "Konva.Stage; __npKonvaSetup/__npKonva"},
    "zdog": {"label": "Zdog", "name": "Zdog", "group": "3D & Shaders", "contract": "Zdog.Illustration; __npZdogSetup/__npZdog"},
    "pts": {"label": "Pts.js", "name": "Pts", "group": "Creative 2D", "contract": "Pts.CanvasSpace / Pts.CanvasForm; __npPtsSetup/__npPts"},
    "plotly": {"label": "Plotly", "name": "Plotly", "group": "Data & Charts", "contract": "Plotly.newPlot / Plotly.react; __npPlotlySetup/__npPlotly"},
    "vis": {"label": "vis-network", "name": "Vis", "group": "Graphs & Diagrams", "contract": "vis.Network; __npVisSetup/__npVis"},
    "oplot": {"label": "Observable Plot", "name": "Oplot", "group": "Data & Charts", "contract": "Plot.plot (+ d3); __npOplotSetup/__npOplot"},
    "hljs": {"label": "highlight.js", "name": "Hljs", "group": "UI & Code", "contract": "hljs.highlightElement; __npHljsSetup/__npHljs"},
    "svgjs": {"label": "SVG.js", "name": "Svgjs", "group": "Creative 2D", "contract": "SVG().addTo(host).size(w,h); __npSvgjsSetup/__npSvgjs"},
    "autoanimate": {"label": "AutoAnimate", "name": "Autoanimate", "group": "Motion", "contract": "autoAnimate(el); __npAutoanimateSetup/__npAutoanimate"},
    "litegraph": {"label": "LiteGraph", "name": "Litegraph", "group": "Graphs & Diagrams", "contract": "LiteGraph.LGraph + LGraphCanvas; __npLitegraphSetup/__npLitegraph"},
    "regl": {"label": "regl", "name": "Regl", "group": "3D & Shaders", "contract": "createREGL({container:host}); __npReglSetup/__npRegl"},
}

# Tech keyword -> (SimpleIcons slug, SkillIcons key)
_TECH_ICON_MAP: Tuple[Tuple[str, str, str], ...] = (
    ("kafka", "apachekafka", "Kafka"),
    ("airflow", "apacheairflow", "Python-Dark"),
    ("snowflake", "snowflake", "PostgreSQL-Dark"),
    ("spark", "apachespark", "Python-Light"),
    ("python", "python", "Python-Dark"),
    ("sql", "postgresql", "PostgreSQL-Dark"),
    ("postgres", "postgresql", "PostgreSQL-Dark"),
    ("mysql", "mysql", "MySQL-Dark"),
    ("docker", "docker", "Docker"),
    ("kubernetes", "kubernetes", "Kubernetes"),
    ("k8s", "kubernetes", "Kubernetes"),
    ("aws", "amazonwebservices", "AWS-Dark"),
    ("git", "git", "Git"),
    ("github", "github", "Github-Dark"),
    ("react", "react", "React-Dark"),
    ("node", "nodedotjs", "NodeJS-Dark"),
    ("redis", "redis", "Redis-Dark"),
    ("mongo", "mongodb", "MongoDB"),
    ("api", "fastapi", "FastAPI"),
    ("fastapi", "fastapi", "FastAPI"),
    ("linux", "linux", "Linux-Dark"),
)


def _scene_ctx(scene: Mapping[str, Any], topic: str = "", idx: int = 0) -> Dict[str, Any]:
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    hcd = scene.get("html_card_data") if isinstance(scene.get("html_card_data"), Mapping) else {}
    title = " ".join(str(hcd.get("title") or vd.get("title") or scene.get("title") or topic or f"Scene {idx+1}").split())[:46]
    subtitle = " ".join(str(vd.get("subtitle") or scene.get("subtitle") or "").split())[:64]
    narr = " ".join(str(scene.get("narration") or subtitle or title).split())[:180]
    role = str(hcd.get("badge") or scene.get("role") or "content").upper()[:16]
    blocks_raw = vd.get("blocks") or []
    blocks: List[str] = []
    for b in blocks_raw:
        lbl = " ".join(str((b.get("label") if isinstance(b, Mapping) else b) or "").split())
        if lbl and lbl.lower() not in {x.lower() for x in blocks}:
            blocks.append(lbl[:26])
    if not blocks:
        words = [w.strip(".,:;()[]{}") for w in (title + " " + topic).split() if len(w.strip(".,:;()[]{}")) > 2]
        blocks = list(dict.fromkeys(words))[:4] or ["Ingest", "Process", "Validate", "Deliver"]
    while len(blocks) < 4:
        blocks.append(["Input", "Transform", "Verify", "Output"][len(blocks)])
    blocks = blocks[:5]
    domain = str(vd.get("domain") or topic).lower()
    accent = str(vd.get("accent") or "").strip()
    if not re.match(r"^#[0-9a-fA-F]{6}$", accent):
        accent = (
            "#38bdf8" if any(k in domain for k in ("data", "sql", "kafka", "spark", "snowflake", "etl", "warehouse"))
            else "#a855f7" if any(k in domain for k in ("ai", "ml", "llm", "rag", "vector", "agent"))
            else "#34d399" if any(k in domain for k in ("security", "auth", "pii", "encrypt", "audit", "govern"))
            else "#60a5fa"
        )
    secondary = "#a855f7" if accent == "#38bdf8" else ("#38bdf8" if accent in ("#a855f7", "#34d399") else "#22d3ee")
    accent3 = "#34d399" if accent != "#34d399" else "#f59e0b"
    raw_metrics = vd.get("metrics") or []
    metrics: List[Dict[str, Any]] = []
    for m in raw_metrics[:5]:
        if isinstance(m, Mapping):
            try:
                val = float(m.get("value") or 0)
            except (TypeError, ValueError):
                val = 0.0
            lbl = str(m.get("label") or "").strip()[:18]
            if lbl and val > 0:
                metrics.append({"label": lbl, "value": val, "unit": str(m.get("unit") or "")[:6]})
    if len(metrics) < 2:
        defaults = [
            {"label": blocks[0][:14], "value": 82, "unit": "%"},
            {"label": blocks[1][:14], "value": 64, "unit": "%"},
            {"label": blocks[2][:14], "value": 91, "unit": "%"},
            {"label": blocks[3][:14], "value": 73, "unit": "%"},
        ]
        metrics = (metrics + defaults)[:4]
    code_lines = [str(x).strip()[:64] for x in (vd.get("code_lines") or []) if str(x).strip()][:8]
    if not code_lines:
        code_line = str(vd.get("code_line") or "").strip()
        if code_line:
            code_lines = [code_line[:64]]
    if not code_lines:
        slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "pipeline"
        code_lines = [
            f"// {title}",
            f"const stages = {json.dumps(blocks[:4])};",
            f"export function run_{slug[:18]}(input) {{",
            "  return stages.reduce((acc, step) => {",
            "    return { ...acc, step, status: 'OK' };",
            "  }, { data: input, verified: true });",
            "}",
        ]
    probe = f"{topic} {title} {subtitle} {narr} {' '.join(blocks)}".lower()
    si_slugs: List[str] = []
    sk_keys: List[str] = []
    _sk_bases = set()
    for kw, si, sk in _TECH_ICON_MAP:
        if kw in probe:
            if si not in si_slugs:
                si_slugs.append(si)
            _sb = sk.split("-")[0].lower()
            if _sb not in _sk_bases:
                _sk_bases.add(_sb)
                sk_keys.append(sk)
    # Domain-matched fallback icon sets so different topics NEVER show the same 6 logos!
    # Word-boundary regex avoids false substring matches (e.g. "ai" inside "trail").
    if re.search(r"\b(security|pii|encrypt|aes|rbi|audit|compliance|iam|rbac|auth|vault)\b", probe):
        _dom_si = ["letsencrypt", "cloudflare", "vault", "okta", "linux", "postgresql"]
        _dom_sk = ["Linux-Dark", "Cloudflare-Dark", "PostgreSQL-Dark", "AWS-Dark", "Docker", "Nginx"]
        stack_badge = "SECURITY & AUDIT CONTROLS"
        stack_cta = "🔒 PROTECT PII DATA →" if re.search(r"\bpii\b", probe) else "🛡️ APPLY GOVERNANCE RULES →"
        code_fname = "security_policy.sql"
        code_lang = "sql"
        code_badge = "COMPLIANCE POLICY · SQL"
        accent, secondary, accent3 = "#10b981", "#f59e0b", "#38bdf8"
    elif re.search(r"\b(rag|ai|llm|vector|ml|agent|openai|prompt|embedding)\b", probe):
        _dom_si = ["openai", "huggingface", "pytorch", "langchain", "python", "fastapi"]
        _dom_sk = ["PyTorch-Dark", "Python-Dark", "FastAPI", "Docker", "Kubernetes", "Redis-Dark"]
        stack_badge = "AI & RAG STACK · VERIFIED"
        stack_cta = "⚡ DEPLOY AI WORKFLOW →"
        code_fname = "rag_agent.py"
        code_lang = "python"
        code_badge = "LIVE AI PIPELINE · PYTHON"
        accent, secondary, accent3 = "#a855f7", "#ec4899", "#38bdf8"
    elif re.search(r"\b(kubernetes|k8s|docker|devops|helm|terraform|deploy)\b", probe):
        _dom_si = ["kubernetes", "docker", "terraform", "githubactions", "prometheus", "grafana"]
        _dom_sk = ["Kubernetes", "Docker", "Terraform-Dark", "GithubActions-Dark", "Prometheus", "Grafana-Dark"]
        stack_badge = "CLOUD-NATIVE DEVOPS STACK"
        stack_cta = "🚀 SCALE CLUSTER →"
        code_fname = "deployment.yaml"
        code_lang = "yaml"
        code_badge = "LIVE MANIFEST · K8S YAML"
        accent, secondary, accent3 = "#f59e0b", "#38bdf8", "#a855f7"
    elif re.search(r"\b(sql|where|having|join|index|postgres|mysql|query)\b", probe):
        _dom_si = ["postgresql", "mysql", "duckdb", "snowflake", "databricks", "sqlite"]
        _dom_sk = ["PostgreSQL-Dark", "MySQL-Dark", "SQLite", "Python-Dark", "Docker", "Git"]
        stack_badge = "SQL & QUERY ENGINE STACK"
        stack_cta = "📊 MASTER SQL QUERIES →"
        code_fname = "query_optimize.sql"
        code_lang = "sql"
        code_badge = "QUERY EXECUTION · SQL"
        accent, secondary, accent3 = "#f43f5e", "#10b981", "#fbbf24"
    else:
        _dom_si = ["apachekafka", "apachespark", "snowflake", "apacheairflow", "python", "postgresql"]
        _dom_sk = ["Kafka", "Python-Dark", "PostgreSQL-Dark", "Docker", "AWS-Dark", "Git"]
        stack_badge = "DATA ENGINEERING STACK"
        stack_cta = "⚡ BUILD PIPELINE →"
        code_fname = "pipeline_stream.py"
        code_lang = "python"
        code_badge = "LIVE CODE · 2.5D IDE"
    # Per-topic deterministic filename & harmonious palette so EVERY new topic looks genuinely distinct!
    import colorsys as _cs
    import hashlib as _hl
    _topic_slug = re.sub(r"[^a-z0-9]+", "_", str(topic or title or "tech").lower()).strip("_")
    _slug_parts = [w for w in _topic_slug.split("_") if len(w) >= 3 and w not in {"the", "and", "for", "with", "how", "what", "why", "someone", "accidentally", "without", "from", "into"}][:2]
    _ext = ".sql" if code_lang == "sql" else (".yaml" if code_lang == "yaml" else ".py")
    if _slug_parts:
        code_fname = "_".join(_slug_parts)[:24] + _ext
    if not re.match(r"^#[0-9a-fA-F]{6}$", str(vd.get("accent") or "").strip()):
        _seed_int = int(_hl.sha1(f"{topic}".encode("utf-8")).hexdigest()[:8], 16)
        _palette_hues = (196.0, 158.0, 266.0, 36.0, 344.0, 216.0, 140.0, 288.0, 18.0, 178.0, 322.0, 50.0)
        _h0 = _palette_hues[_seed_int % len(_palette_hues)]
        def _hex_h(_hv: float, _l: float = 0.62, _s: float = 0.86) -> str:
            _r, _g, _b = _cs.hls_to_rgb((_hv % 360.0) / 360.0, _l, _s)
            return f"#{int(_r*255):02x}{int(_g*255):02x}{int(_b*255):02x}"
        accent = _hex_h(_h0)
        secondary = _hex_h(_h0 + 122.0)
        accent3 = _hex_h(_h0 + 240.0)
    for si in _dom_si:
        if len(si_slugs) < 6 and si not in si_slugs:
            si_slugs.append(si)
    for sk in _dom_sk:
        _sb = sk.split("-")[0].lower()
        if len(sk_keys) < 6 and _sb not in _sk_bases:
            _sk_bases.add(_sb)
            sk_keys.append(sk)
    return {
        "title": title,
        "subtitle": subtitle or narr[:56],
        "narr": narr,
        "role": role,
        "blocks": blocks,
        "metrics": metrics,
        "code_lines": code_lines,
        "accent": accent,
        "secondary": secondary,
        "accent3": accent3,
        "si_slugs": si_slugs[:6],
        "sk_keys": sk_keys[:6],
        "stack_badge": stack_badge,
        "stack_cta": stack_cta,
        "code_fname": code_fname,
        "code_lang": code_lang,
        "code_badge": code_badge,
        "idx": idx,
    }


def select_recommended_engines(scene: Mapping[str, Any], topic: str = "", idx: int = 0, count: int = 3) -> List[str]:
    """Choose the best-matched engines for one scene based on topic & role."""
    ctx = _scene_ctx(scene, topic, idx)
    probe = f"{topic} {ctx['title']} {ctx['subtitle']} {ctx['narr']} {' '.join(ctx['blocks'])}".lower()
    candidates: List[str] = []

    def add(*keys: str) -> None:
        for k in keys:
            if k in ENGINE_SPECS and k not in candidates:
                candidates.append(k)

    role = ctx["role"].lower()
    if role == "hook" or idx == 0:
        add("glsl", "magicui", "particles", "typed")
    if any(k in probe for k in ("kafka", "airflow", "pipeline", "etl", "cdc", "stream", "dag", "workflow", "orchestrat")):
        add("mermaid", "flow", "litegraph", "canvas", "gsap")
    if any(k in probe for k in ("sql", "query", "python", "code", "script", "schema", "api", "json", "func", "git", "pr")):
        add("hljs", "typed", "autoanimate")
    if any(k in probe for k in ("metric", "latency", "throughput", "speed", "cost", "benchmark", "percent", "ratio", "kpi", "compare", "vs")):
        add("echarts", "tremor", "chartjs", "d3", "plotly", "oplot")
    if any(k in probe for k in ("graph", "network", "mesh", "cluster", "service", "node", "lineage", "dependency", "star", "snowflake")):
        add("cytoscape", "vis", "graphviz", "sigma", "flow")
    if any(k in probe for k in ("3d", "layer", "stack", "warehouse", "architecture", "cloud", "server", "kubernetes", "docker")):
        add("three", "babylon", "r3f", "zdog", "regl")
    if any(k in probe for k in ("security", "pii", "encrypt", "auth", "rbac", "lock", "shield", "compliance", "audit", "governance")):
        add("simpleicons", "skillicons", "lucide", "magicui", "glsl")
    if any(k in probe for k in ("sketch", "diagram", "concept", "draw", "model", "table", "partition", "skew")):
        add("rough", "two", "paper", "svgjs", "p5")
    if any(k in probe for k in ("physics", "collision", "queue", "backpressure", "retry", "drop", "scale", "load")):
        add("matter", "rapier", "pts", "particles")
    if any(k in probe for k in ("step", "timeline", "phase", "release", "rollout", "summary", "takeaway", "recap")):
        add("anime", "framermotion", "popmotion", "theatre", "autoanimate")

    # Rotate across remaining engines so different scenes stay visually fresh.
    pool = list(ALL_ENGINE_KEYS)
    offset = (idx * 5) % len(pool)
    rotated = pool[offset:] + pool[:offset]
    for k in rotated:
        if len(candidates) >= max(count, 6):
            break
        add(k)
    return candidates[: max(1, count)]


def generate_local_engine_code(key: str, scene: Mapping[str, Any], topic: str = "", idx: int = 0) -> str:
    """Return clean, deterministic, topic-driven JS for any of the 45 engines."""
    c = _scene_ctx(scene, topic, idx)
    j = json.dumps
    title_j = j(c["title"])
    sub_j = j(c["subtitle"])
    blocks_j = j(c["blocks"][:4])
    metrics_j = j(c["metrics"][:4])
    code_j = j("\n".join(c["code_lines"]))
    acc = c["accent"]
    sec = c["secondary"]
    ac3 = c["accent3"]
    acc_j, sec_j, ac3_j = j(acc), j(sec), j(ac3)
    si_j = j(c["si_slugs"])
    sk_j = j(c["sk_keys"])

    if key == "canvas":
        return f"""window.__npCanvas = function(p, ctx, w, h) {{
  var nodes = {blocks_j};
  var acc = {acc_j}, sec = {sec_j}, ac3 = {ac3_j};
  var cy = h * 0.48, pad = w * 0.11, span = w - pad * 2;
  var bg = ctx.createRadialGradient(w * 0.5, cy, w * 0.05, w * 0.5, cy, w * 0.72);
  bg.addColorStop(0, acc + '24'); bg.addColorStop(1, 'rgba(5,8,17,0)');
  ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = acc + '44'; ctx.lineWidth = Math.max(2, w * 0.004);
  ctx.beginPath(); ctx.moveTo(pad, cy); ctx.lineTo(pad + span * Math.min(1, p * 1.15), cy); ctx.stroke();
  var count = nodes.length;
  for (var i = 0; i < count; i++) {{
    var nx = pad + (count === 1 ? span * 0.5 : (span * i) / (count - 1));
    var thresh = (i + 0.3) / (count + 0.4);
    var active = p >= thresh;
    var bob = Math.sin(p * Math.PI * 2 + i * 1.1) * (h * 0.008);
    var r = Math.max(24, w * 0.055) * (active ? 1.12 : 0.92);
    ctx.save(); ctx.translate(nx, cy + bob);
    if (active) {{ ctx.shadowColor = acc; ctx.shadowBlur = 24; }}
    ctx.fillStyle = active ? acc + '33' : 'rgba(15,23,42,0.88)';
    ctx.strokeStyle = active ? acc : 'rgba(148,163,184,0.35)';
    ctx.lineWidth = active ? 3 : 1.5;
    ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.fillStyle = '#ffffff'; ctx.font = '700 ' + Math.round(r * 0.45) + 'px Inter, sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('0' + (i + 1), 0, 0);
    ctx.fillStyle = active ? '#e2e8f0' : '#94a3b8';
    ctx.font = '600 ' + Math.max(13, Math.round(w * 0.026)) + 'px Inter, sans-serif';
    ctx.fillText(String(nodes[i]).slice(0, 14), 0, r + 24);
    ctx.restore();
  }}
  var px = pad + span * p;
  ctx.save(); ctx.fillStyle = '#ffffff'; ctx.shadowColor = sec; ctx.shadowBlur = 26;
  ctx.beginPath(); ctx.arc(px, cy, Math.max(8, w * 0.015), 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = ac3; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(px, cy, Math.max(14, w * 0.028) + Math.sin(p * Math.PI * 6) * 4, 0, Math.PI * 2); ctx.stroke();
  ctx.restore();
}};"""

    if key == "three":
        return f"""(function(){{
  var renderer, scene, camera, group, ring;
  window.__npThreeSetup = function(host, w, h) {{
    host.innerHTML = '';
    renderer = new THREE.WebGLRenderer({{ antialias: true, alpha: true }});
    renderer.setSize(w, h); renderer.setPixelRatio(1);
    host.appendChild(renderer.domElement);
    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(44, w / h, 0.1, 100);
    camera.position.set(0, 0.55, 11.4);
    scene.add(new THREE.AmbientLight(0xffffff, 0.65));
    var dir = new THREE.DirectionalLight({acc_j}, 2.0); dir.position.set(4, 6, 5); scene.add(dir);
    var p2 = new THREE.PointLight({sec_j}, 2.2, 20); p2.position.set(-4, -2, 4); scene.add(p2);
    group = new THREE.Group(); scene.add(group);
    var cols = [{acc_j}, {sec_j}, {ac3_j}, '#60a5fa'];
    var labels = {blocks_j};
    for (var i = 0; i < Math.min(4, labels.length); i++) {{
      var ang = (i / Math.min(4, labels.length)) * Math.PI * 2;
      var mat = new THREE.MeshStandardMaterial({{ color: cols[i % 4], emissive: cols[i % 4], emissiveIntensity: 0.25, metalness: 0.45, roughness: 0.25 }});
      var m = new THREE.Mesh(i === 0 ? new THREE.OctahedronGeometry(0.62) : new THREE.BoxGeometry(0.75, 0.75, 0.75), mat);
      m.position.set(Math.cos(ang) * 1.9, Math.sin(ang) * 1.1, Math.sin(ang) * 0.6);
      group.add(m);
    }}
    ring = new THREE.Mesh(new THREE.TorusGeometry(2.35, 0.035, 16, 80), new THREE.MeshBasicMaterial({{ color: {acc_j}, transparent: true, opacity: 0.7 }}));
    ring.rotation.x = 1.15; scene.add(ring);
  }};
  window.__npThree = function(p) {{
    if (!renderer || !scene) return;
    group.rotation.y = p * Math.PI * 2;
    group.rotation.x = Math.sin(p * Math.PI * 2) * 0.28;
    group.children.forEach(function(ch, i) {{ ch.rotation.x = p * 4 + i; ch.rotation.y = p * 3 + i; }});
    ring.rotation.z = p * Math.PI * 2;
    camera.position.z = 11.8 - Math.sin(p * Math.PI) * 1.2;
    renderer.render(scene, camera);
  }};
}})();"""

    if key == "gsap":
        return f"""(function(){{
  var tl, items = [];
  window.__npMotionSetup = function(host, w, h) {{
    host.innerHTML = '';
    var wrap = document.createElement('div');
    wrap.style.cssText = 'position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:12% 9%;';
    host.appendChild(wrap);
    items = [];
    {blocks_j}.forEach(function(lbl, i) {{
      var el = document.createElement('div');
      el.style.cssText = 'width:100%;max-width:780px;padding:18px 24px;border-radius:18px;background:linear-gradient(135deg,' + {acc_j} + '28,rgba(15,23,42,.88));border:1.5px solid ' + {acc_j} + '88;color:#f8fafc;font:700 22px/1.2 Inter,sans-serif;display:flex;align-items:center;justify-content:space-between;box-shadow:0 12px 34px rgba(0,0,0,.45);opacity:0;';
      el.innerHTML = '<span><strong style="color:' + {acc_j} + ';margin-right:12px;">0' + (i+1) + '</strong>' + lbl + '</span><span style="width:12px;height:12px;border-radius:50%;background:' + {ac3_j} + ';box-shadow:0 0 12px ' + {ac3_j} + ';"></span>';
      wrap.appendChild(el); items.push(el);
    }});
    if (window.gsap) {{
      tl = gsap.timeline({{ paused: true }});
      items.forEach(function(el, i) {{
        tl.fromTo(el, {{ opacity: 0.15, x: i % 2 === 0 ? -48 : 48, scale: 0.92 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.35, ease: 'power3.out' }}, i * 0.22);
      }});
    }}
  }};
  window.__npMotion = function(p) {{
    if (tl) {{ tl.progress(p); return; }}
    items.forEach(function(el, i) {{
      var v = Math.max(0, Math.min(1, (p - i * 0.18) / 0.28));
      el.style.opacity = String(0.15 + v * 0.85);
      el.style.transform = 'translateX(' + ((1 - v) * (i % 2 === 0 ? -36 : 36)) + 'px) scale(' + (0.94 + v * 0.06) + ')';
    }});
  }};
}})();"""

    if key == "rive":
        return f"""(function(){{
  var cv, ctx;
  window.__npRiveSetup = function(host, w, h, url) {{
    host.innerHTML = '';
    cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv); ctx = cv.getContext('2d');
  }};
  window.__npRive = function(p) {{
    if (!ctx) return;
    var w = cv.width, h = cv.height, cx = w * 0.5, cy = h * 0.49;
    ctx.clearRect(0, 0, w, h);
    var r = Math.min(w, h) * 0.20;
    for (var i = 0; i < 3; i++) {{
      var rr = r + i * (w * 0.055) + Math.sin(p * Math.PI * 2 + i) * 14;
      ctx.strokeStyle = i === 0 ? {acc_j} : (i === 1 ? {sec_j} + '99' : {ac3_j} + '66');
      ctx.lineWidth = Math.max(3, w * 0.006);
      ctx.beginPath(); ctx.arc(cx, cy, rr, p * Math.PI * 2 + i, p * Math.PI * 2 + i + Math.PI * 1.4); ctx.stroke();
    }}
    ctx.fillStyle = {acc_j} + '22'; ctx.beginPath(); ctx.arc(cx, cy, r * 0.78, 0, Math.PI * 2); ctx.fill();
    var states = {blocks_j};
    var idx = Math.min(states.length - 1, Math.floor(p * states.length));
    ctx.fillStyle = '#fff'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.font = '800 ' + Math.round(w * 0.048) + 'px Inter,sans-serif';
    ctx.fillText(Math.round(p * 100) + '%', cx, cy - 10);
    ctx.fillStyle = {acc_j}; ctx.font = '700 ' + Math.round(w * 0.028) + 'px Inter,sans-serif';
    ctx.fillText(String(states[idx]).slice(0, 18), cx, cy + 28);
  }};
}})();"""

    if key == "babylon":
        return f"""(function(){{
  var engine, scene, boxes = [], torus;
  window.__npBabylonSetup = function(host, w, h) {{
    host.innerHTML = '';
    var cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv);
    engine = new BABYLON.Engine(cv, true, {{ preserveDrawingBuffer: true, alpha: true }});
    scene = new BABYLON.Scene(engine);
    scene.clearColor = new BABYLON.Color4(0, 0, 0, 0);
    var cam = new BABYLON.ArcRotateCamera('cam', -Math.PI / 2, 1.25, 7.6, BABYLON.Vector3.Zero(), scene);
    new BABYLON.HemisphericLight('h', new BABYLON.Vector3(0, 1, 0), scene).intensity = 0.8;
    var pt = new BABYLON.PointLight('p', new BABYLON.Vector3(3, 4, -4), scene);
    pt.diffuse = BABYLON.Color3.FromHexString({acc_j});
    boxes = [];
    for (var i = 0; i < 4; i++) {{
      var b = BABYLON.MeshBuilder.CreateBox('b' + i, {{ size: 0.9 }}, scene);
      var m = new BABYLON.StandardMaterial('m' + i, scene);
      var hx = [ {acc_j}, {sec_j}, {ac3_j}, '#60a5fa' ][i];
      m.diffuseColor = BABYLON.Color3.FromHexString(hx);
      m.emissiveColor = BABYLON.Color3.FromHexString(hx).scale(0.35);
      b.material = m;
      var a = i * Math.PI * 0.5;
      b.position.set(Math.cos(a) * 1.9, Math.sin(a) * 0.9, Math.sin(a) * 0.6);
      boxes.push(b);
    }}
    torus = BABYLON.MeshBuilder.CreateTorus('t', {{ diameter: 4.1, thickness: 0.08, tessellation: 48 }}, scene);
    var tm = new BABYLON.StandardMaterial('tm', scene);
    tm.emissiveColor = BABYLON.Color3.FromHexString({acc_j});
    torus.material = tm; torus.rotation.x = 1.1;
  }};
  window.__npBabylon = function(p) {{
    if (!scene || !engine) return;
    boxes.forEach(function(b, i) {{ b.rotation.y = p * Math.PI * 2 + i; b.rotation.x = p * Math.PI + i * 0.5; b.position.y = Math.sin(p * Math.PI * 2 + i * 1.4) * 1.0; }});
    torus.rotation.z = p * Math.PI * 2;
    scene.render();
  }};
}})();"""

    if key == "anime":
        return f"""(function(){{
  var anim, nodes = [];
  window.__npAnimeSetup = function(host, w, h) {{
    host.innerHTML = '';
    var box = document.createElement('div');
    box.style.cssText = 'position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:20px;padding:12% 10%';
    host.appendChild(box); nodes = [];
    {blocks_j}.forEach(function(lbl, i) {{
      var d = document.createElement('div');
      d.style.cssText = 'width:90%;padding:18px 22px;border-radius:16px;background:rgba(15,23,42,.85);border:1.5px solid ' + {acc_j} + '88;color:#f8fafc;font:700 22px Inter,sans-serif;display:flex;justify-content:space-between;align-items:center;';
      d.innerHTML = '<span>' + lbl + '</span><span style="color:' + {ac3_j} + ';">●</span>';
      box.appendChild(d); nodes.push(d);
    }});
    if (window.anime) {{
      anim = anime({{ targets: nodes, translateX: [-60, 0], scale: [0.85, 1], opacity: [0.1, 1], delay: anime.stagger(180), duration: 700, easing: 'easeOutElastic(1,.7)', autoplay: false }});
    }}
  }};
  window.__npAnime = function(p) {{
    if (anim) anim.seek(p * anim.duration);
  }};
}})();"""

    if key == "typed":
        return f"""(function(){{
  var lines, el, pills = [];
  window.__npTypedSetup = function(host, w, h) {{
    host.innerHTML = '';
    lines = [{title_j}].concat({blocks_j});
    var wrap = document.createElement('div');
    wrap.style.cssText = 'position:absolute;left:5%;right:5%;top:22%;bottom:23%;display:flex;flex-direction:column;justify-content:center;gap:22px;';
    var term = document.createElement('div');
    term.style.cssText = 'width:100%;border-radius:24px;background:rgba(9,14,26,0.96);border:2px solid ' + {acc_j} + '99;overflow:hidden;box-shadow:0 28px 80px rgba(0,0,0,0.68),0 0 38px rgba(56,189,248,0.16);';
    term.innerHTML = '<div style="display:flex;align-items:center;justify-content:space-between;padding:16px 22px;background:rgba(15,23,42,0.95);border-bottom:1px solid rgba(148,163,184,0.22);">'
      + '<div style="display:flex;align-items:center;gap:10px;"><span style="width:14px;height:14px;border-radius:50%;background:#ff5f57;display:inline-block;"></span><span style="width:14px;height:14px;border-radius:50%;background:#febc2e;display:inline-block;"></span><span style="width:14px;height:14px;border-radius:50%;background:#28c840;display:inline-block;"></span>'
      + '<span style="margin-left:10px;color:#cbd5e1;font:700 22px monospace;">nanopro-terminal — zsh</span></div>'
      + '<span style="padding:5px 14px;border-radius:999px;background:rgba(56,189,248,0.18);border:1px solid ' + {acc_j} + ';color:#e0f2fe;font:800 15px Inter,sans-serif;">● LIVE</span></div>'
      + '<div style="padding:32px 30px;font-family:Consolas,monospace;"><div style="color:' + {acc_j} + ';font-size:24px;font-weight:700;margin-bottom:18px;">$ explain --step-by-step</div>'
      + '<div id="np-typed-out" style="color:#f8fafc;font-size:32px;font-weight:700;line-height:1.58;white-space:pre-wrap;min-height:290px;"></div></div>';
    wrap.appendChild(term);
    var prow = document.createElement('div');
    prow.style.cssText = 'display:grid;grid-template-columns:repeat(2,1fr);gap:14px;';
    {blocks_j}.slice(0, 4).forEach(function(b, i){{
      var p = document.createElement('div');
      p.style.cssText = 'padding:16px 18px;border-radius:16px;background:rgba(15,23,42,0.88);border:1.5px solid rgba(148,163,184,0.28);color:#e2e8f0;font:700 21px Inter,sans-serif;text-align:center;';
      p.textContent = (i + 1) + '. ' + b;
      prow.appendChild(p); pills.push(p);
    }});
    wrap.appendChild(prow);
    host.appendChild(wrap);
    el = term.querySelector('#np-typed-out');
  }};
  window.__npTyped = function(p) {{
    if (!el) return;
    var full = lines.map(function(l, i) {{ return (i === 0 ? '> ' : '✓ ') + l; }}).join('\\n');
    var n = Math.floor(full.length * Math.min(1, p * 1.15));
    var cur = Math.floor(p * 12) % 2 === 0 ? '▌' : '';
    el.textContent = full.slice(0, n) + cur;
    pills.forEach(function(pl, i){{
      var on = p >= (i / Math.max(1, pills.length)) * 0.78;
      pl.style.opacity = on ? '1' : '0.32';
      pl.style.borderColor = on ? {acc_j} : 'rgba(148,163,184,0.22)';
      pl.style.transform = on ? 'scale(1)' : 'scale(0.95)';
    }});
  }};
}})();"""

    if key == "particles":
        return f"""(function(){{
  var cv, ctx, pts = [];
  window.__npParticlesSetup = function(host, w, h) {{
    host.innerHTML = '';
    cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv); ctx = cv.getContext('2d'); pts = [];
    for (var i = 0; i < 52; i++) {{
      pts.push({{ x: 0.08 + ((i * 73) % 84) / 100, y: 0.22 + ((i * 41) % 52) / 100, vx: Math.sin(i * 1.7) * 0.14, vy: Math.cos(i * 2.3) * 0.12, r: 4.5 + (i % 4) * 2.6 }});
    }}
  }};
  window.__npParticles = function(p) {{
    if (!ctx) return;
    var w = cv.width, h = cv.height;
    ctx.clearRect(0, 0, w, h);
    var coords = pts.map(function(pt) {{
      return {{ x: ((pt.x + pt.vx * p + 1) % 1) * w, y: ((pt.y + pt.vy * p + 1) % 1) * h, r: pt.r }};
    }});
    for (var i = 0; i < coords.length; i++) {{
      for (var k = i + 1; k < coords.length; k++) {{
        var dx = coords[i].x - coords[k].x, dy = coords[i].y - coords[k].y;
        var d = Math.sqrt(dx * dx + dy * dy);
        if (d < w * 0.29) {{
          ctx.strokeStyle = {acc_j}; ctx.globalAlpha = (1 - d / (w * 0.29)) * 0.78;
          ctx.lineWidth = 2.6; ctx.beginPath(); ctx.moveTo(coords[i].x, coords[i].y); ctx.lineTo(coords[k].x, coords[k].y); ctx.stroke();
        }}
      }}
      ctx.globalAlpha = 0.9; ctx.fillStyle = i % 3 === 0 ? {sec_j} : {acc_j};
      ctx.beginPath(); ctx.arc(coords[i].x, coords[i].y, coords[i].r, 0, Math.PI * 2); ctx.fill();
    }}
    ctx.globalAlpha = 1;
  }};
}})();"""

    if key == "d3":
        return f"""(function(){{
  var svg, bars, labels, data, W, H;
  window.__npD3Setup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    data = {metrics_j};
    svg = d3.select(host).append('svg').attr('viewBox', '0 0 ' + w + ' ' + h).style('width', '100%').style('height', '100%');
    var mx = d3.max(data, function(d){{ return d.value; }}) || 100;
    var padX = w * 0.12, y0 = h * 0.34, rowH = Math.min(92, h * 0.085);
    bars = svg.selectAll('rect.bar').data(data).enter().append('rect').attr('class', 'bar')
      .attr('x', padX).attr('y', function(d, i){{ return y0 + i * rowH + 26; }}).attr('height', 24).attr('rx', 12)
      .attr('fill', function(d, i){{ return [{acc_j},{sec_j},{ac3_j},'#f59e0b'][i % 4]; }}).attr('width', 0);
    svg.selectAll('text.lbl').data(data).enter().append('text').attr('class', 'lbl')
      .attr('x', padX).attr('y', function(d, i){{ return y0 + i * rowH + 16; }})
      .attr('fill', '#e2e8f0').attr('font-size', Math.max(14, Math.round(w * 0.032))).attr('font-weight', '700')
      .text(function(d){{ return d.label; }});
    labels = svg.selectAll('text.val').data(data).enter().append('text').attr('class', 'val')
      .attr('x', w - padX).attr('y', function(d, i){{ return y0 + i * rowH + 16; }})
      .attr('text-anchor', 'end').attr('fill', {acc_j}).attr('font-size', Math.max(14, Math.round(w * 0.03))).attr('font-weight', '800');
    window.__npD3Max = mx; window.__npD3Span = w - padX * 2;
  }};
  window.__npD3 = function(p) {{
    if (!bars) return;
    bars.attr('width', function(d){{ return Math.max(8, (d.value / (window.__npD3Max || 100)) * (window.__npD3Span || 300) * p); }});
    labels.text(function(d){{ return Math.round(d.value * p) + (d.unit || ''); }});
  }};
}})();"""

    if key == "echarts":
        return f"""(function(){{
  var chart, base = {metrics_j};
  window.__npEchartsSetup = function(host, w, h) {{
    host.innerHTML = '';
    var box = document.createElement('div');
    box.style.cssText = 'position:absolute;left:6%;right:6%;top:28%;height:44%;';
    host.appendChild(box);
    chart = echarts.init(box);
    var barCols = [{acc_j}, {sec_j}, {ac3_j}, '#60a5fa'];
    var maxVal = Math.max.apply(null, base.map(function(d){{return Number(d.value)||0;}}).concat([10]));
    chart.setOption({{
      backgroundColor: 'transparent',
      grid: {{ left: 68, right: 30, top: 48, bottom: 78 }},
      xAxis: {{ type: 'category', data: base.map(function(d){{return d.label;}}), axisLabel: {{ color: '#f1f5f9', fontSize: 16, fontWeight: 700, interval: 0, width: 120, overflow: 'break', lineHeight: 20 }} }},
      yAxis: {{ type: 'value', max: Math.ceil(maxVal * 1.18), axisLabel: {{ color: '#94a3b8', fontSize: 13 }}, splitLine: {{ lineStyle: {{ color: 'rgba(148,163,184,0.16)' }} }} }},
      series: [{{ type: 'bar', barMaxWidth: 74, label: {{ show: true, position: 'top', color: '#f8fafc', fontSize: 16, fontWeight: 800 }}, data: base.map(function(d, i){{return {{ value: 0, itemStyle: {{ color: barCols[i % 4], borderRadius: [12,12,0,0] }} }};}}), animation: false }}]
    }});
  }};
  window.__npEcharts = function(p) {{
    if (!chart) return;
    var barCols = [{acc_j}, {sec_j}, {ac3_j}, '#60a5fa'];
    chart.setOption({{ series: [{{ data: base.map(function(d, i){{ var v = Math.max(0, Math.min(1, p * 1.25 - i * 0.1)); return {{ value: Math.round((Number(d.value)||0) * v), itemStyle: {{ color: barCols[i % 4], borderRadius: [12,12,0,0] }} }};}}), animation: false }}] }});
  }};
}})();"""

    if key == "chartjs":
        return f"""(function(){{
  var chart, base = {metrics_j};
  window.__npChartjsSetup = function(host, w, h) {{
    host.innerHTML = '';
    var wrap = document.createElement('div');
    wrap.style.cssText = 'position:absolute;left:7%;right:7%;top:30%;height:40%;';
    var cv = document.createElement('canvas'); wrap.appendChild(cv); host.appendChild(wrap);
    chart = new Chart(cv.getContext('2d'), {{
      type: 'line',
      data: {{ labels: base.map(function(d){{return d.label;}}), datasets: [{{ label: {title_j}, data: base.map(function(){{return 0;}}), borderColor: {acc_j}, backgroundColor: {acc_j} + '33', borderWidth: 4, tension: 0.4, fill: true, pointRadius: 6, pointBackgroundColor: {sec_j} }}] }},
      options: {{ responsive: true, maintainAspectRatio: false, animation: false, plugins: {{ legend: {{ labels: {{ color: '#e2e8f0' }} }} }}, scales: {{ x: {{ ticks: {{ color: '#cbd5e1' }}, grid: {{ color: 'rgba(148,163,184,0.14)' }} }}, y: {{ min: 0, max: 110, ticks: {{ color: '#94a3b8' }}, grid: {{ color: 'rgba(148,163,184,0.14)' }} }} }} }}
    }});
  }};
  window.__npChartjs = function(p) {{
    if (!chart) return;
    chart.data.datasets[0].data = base.map(function(d, i){{ return Math.round(d.value * Math.max(0.05, Math.min(1, p * 1.2 - i * 0.08))); }});
    chart.update('none');
  }};
}})();"""

    if key == "mermaid":
        clean_nodes = [re.sub(r"[^A-Za-z0-9 _-]", "", b)[:18] or f"Step {i+1}" for i, b in enumerate(c["blocks"][:4])]
        lines = ["flowchart TD"]
        for i, lbl in enumerate(clean_nodes):
            lines.append(f'  N{i}["{lbl}"]')
            if i > 0:
                lines.append(f"  N{i-1} --> N{i}")
        def_str = "\n".join(lines)
        return f"""(function(){{
  var nodes = [];
  window.__npMermaidSetup = function(host, w, h) {{
    host.innerHTML = '';
    var box = document.createElement('div');
    box.style.cssText = 'position:absolute;left:7%;right:7%;top:26%;bottom:24%;display:flex;align-items:center;justify-content:center;';
    host.appendChild(box);
    try {{
      mermaid.initialize({{ startOnLoad: false, theme: 'base', securityLevel: 'loose', themeVariables: {{ primaryColor: '#1e293b', primaryTextColor: '#f8fafc', primaryBorderColor: {acc_j}, lineColor: {acc_j}, fontSize: '24px', fontFamily: 'Inter,sans-serif' }}, flowchart: {{ nodeSpacing: 42, rankSpacing: 58, padding: 24, htmlLabels: false }} }});
      return mermaid.render('np_mmd_' + Math.floor(Math.random()*99999), {j(def_str)}).then(function(res){{
        box.innerHTML = res.svg || '';
        var msvg = box.querySelector('svg');
        if (msvg) {{
          msvg.removeAttribute('width'); msvg.removeAttribute('height');
          msvg.style.width = '90%'; msvg.style.maxWidth = '94%'; msvg.style.height = 'auto'; msvg.style.maxHeight = '700px'; msvg.style.display = 'block';
          [].slice.call(msvg.querySelectorAll('text, tspan')).forEach(function(t){{ t.setAttribute('fill', '#f8fafc'); t.style.fontWeight = '700'; }});
          [].slice.call(msvg.querySelectorAll('.node rect, .node polygon')).forEach(function(r){{ r.setAttribute('fill', '#132038'); r.setAttribute('stroke', {acc_j}); r.setAttribute('stroke-width', '2.5'); }});
        }}
        nodes = [].slice.call(box.querySelectorAll('.node'));
      }}).catch(function(){{ box.innerHTML = '<pre style="color:#e2e8f0;font-size:18px">' + {j(def_str)} + '</pre>'; }});
    }} catch(e) {{
      box.innerHTML = '<pre style="color:#e2e8f0;font-size:18px">' + {j(def_str)} + '</pre>';
    }}
  }};
  window.__npMermaid = function(p) {{
    nodes.forEach(function(n, i){{
      var active = p >= i / Math.max(1, nodes.length);
      n.style.opacity = active ? '1' : '0.35';
      n.style.filter = active ? 'drop-shadow(0 0 12px ' + {acc_j} + ')' : 'none';
    }});
  }};
}})();"""

    if key == "cytoscape":
        return f"""(function(){{
  var cy, els = [];
  window.__npCytoscapeSetup = function(host, w, h) {{
    host.innerHTML = '';
    var box = document.createElement('div');
    box.style.cssText = 'position:absolute;left:5%;right:5%;top:24%;bottom:24%;';
    host.appendChild(box);
    var labels = {blocks_j};
    var data = [];
    labels.forEach(function(l, i){{
      data.push({{ data: {{ id: 'n' + i, label: l }} }});
      if (i > 0) data.push({{ data: {{ source: 'n' + (i - 1), target: 'n' + i }} }});
    }});
    if (labels.length > 2) data.push({{ data: {{ source: 'n0', target: 'n' + (labels.length - 1) }} }});
    cy = cytoscape({{
      container: box, elements: data, userZoomingEnabled: false, userPanningEnabled: false,
      style: [
        {{ selector: 'node', style: {{ 'label': 'data(label)', 'color': '#fff', 'background-color': {acc_j}, 'width': 68, 'height': 68, 'font-size': 15, 'font-weight': 700, 'text-valign': 'bottom', 'text-margin-y': 8 }} }},
        {{ selector: 'edge', style: {{ 'width': 4, 'line-color': {sec_j}, 'target-arrow-color': {sec_j}, 'target-arrow-shape': 'triangle', 'curve-style': 'bezier' }} }}
      ],
      layout: {{ name: 'circle', padding: 48 }}
    }});
    els = cy.nodes().toArray();
  }};
  window.__npCytoscape = function(p) {{
    if (!cy) return;
    els.forEach(function(n, i){{ n.style('opacity', p >= i / Math.max(1, els.length) ? 1 : 0.3); }});
  }};
}})();"""

    if key == "rough":
        return f"""(function(){{
  var rc, cv, ctx, W, H;
  window.__npRoughSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv); ctx = cv.getContext('2d'); rc = rough.canvas(cv);
  }};
  window.__npRough = function(p) {{
    if (!rc || !ctx) return;
    ctx.clearRect(0, 0, W, H);
    var labels = {blocks_j};
    var n = Math.min(4, labels.length), bw = W * 0.62, bh = 74, x = (W - bw) * 0.5, startY = H * 0.30, gap = 104;
    for (var i = 0; i < n; i++) {{
      if (p < i / n) continue;
      var y = startY + i * gap;
      rc.rectangle(x, y, bw, bh, {{ stroke: i % 2 === 0 ? {acc_j} : {sec_j}, strokeWidth: 3, fill: {acc_j} + '22', fillStyle: 'hachure', roughness: 2.2, seed: i + 7 }});
      ctx.fillStyle = '#f8fafc'; ctx.font = '700 ' + Math.round(W * 0.036) + 'px Inter,sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(labels[i], W * 0.5, y + bh * 0.5);
      if (i < n - 1 && p >= (i + 0.6) / n) {{
        rc.line(W * 0.5, y + bh, W * 0.5, y + gap, {{ stroke: {ac3_j}, strokeWidth: 3, seed: i + 21 }});
      }}
    }}
  }};
}})();"""

    if key == "two":
        return f"""(function(){{
  var two, shapes = [], W, H;
  window.__npTwoSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    two = new Two({{ width: w, height: h, type: Two.Types.svg }}).appendTo(host);
    shapes = [];
    for (var i = 0; i < 4; i++) {{
      var c = two.makeCircle(w * 0.5, h * 0.48, 66 + i * 44);
      c.fill = i === 0 ? {acc_j} + '22' : 'transparent';
      c.stroke = [ {acc_j}, {sec_j}, {ac3_j}, '#f59e0b' ][i]; c.linewidth = 9 - i;
      c.dashes = i % 2 === 0 ? [34, 16] : [22, 14]; shapes.push(c);
    }}
    var core = two.makeCircle(w * 0.5, h * 0.48, 34);
    core.fill = {acc_j}; core.noStroke(); shapes.push(core);
    two.update();
  }};
  window.__npTwo = function(p) {{
    if (!two) return;
    shapes.forEach(function(s, i){{
      s.rotation = (i % 2 === 0 ? 1 : -1) * p * Math.PI * 2;
      s.scale = 0.72 + 0.35 * Math.sin(p * Math.PI + i * 0.5);
    }});
    two.update();
  }};
}})();"""

    if key == "matter":
        return f"""(function(){{
  var engine, cv, ctx, bodies = [], W, H;
  window.__npMatterSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv); ctx = cv.getContext('2d');
    engine = Matter.Engine.create();
    var floor = Matter.Bodies.rectangle(w * 0.5, h * 0.72, w * 0.85, 22, {{ isStatic: true }});
    bodies = {blocks_j}.map(function(lbl, i){{
      var b = Matter.Bodies.rectangle(w * (0.28 + i * 0.14), h * 0.22 - i * 35, 92, 54, {{ restitution: 0.55, label: lbl }});
      return b;
    }});
    Matter.Composite.add(engine.world, [floor].concat(bodies));
    window.__npMatterSteps = 0;
  }};
  window.__npMatter = function(p) {{
    if (!engine || !ctx) return;
    var target = Math.floor(p * 65);
    if (target < window.__npMatterSteps) {{ window.__npMatterSetup(cv.parentNode, W, H); }}
    while (window.__npMatterSteps < target) {{ Matter.Engine.update(engine, 16.6); window.__npMatterSteps++; }}
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = {acc_j} + '44'; ctx.fillRect(W * 0.075, H * 0.72 - 11, W * 0.85, 22);
    bodies.forEach(function(b, i){{
      ctx.save(); ctx.translate(b.position.x, b.position.y); ctx.rotate(b.angle);
      ctx.fillStyle = [ {acc_j}, {sec_j}, {ac3_j}, '#f59e0b' ][i % 4];
      ctx.fillRect(-46, -27, 92, 54);
      ctx.fillStyle = '#050811'; ctx.font = '700 13px Inter,sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(String(b.label).slice(0, 10), 0, 0);
      ctx.restore();
    }});
  }};
}})();"""

    if key == "glsl":
        frag = (
            "precision mediump float;uniform float u_progress;uniform vec2 u_res;"
            "void main(){vec2 uv=gl_FragCoord.xy/vec2(540.0,960.0);"
            "float d=length(uv-vec2(0.5,0.48));"
            "float w=0.5+0.5*sin(d*14.0-u_progress*6.283);"
            "vec3 c=mix(vec3(0.02,0.035,0.08),vec3(0.08,0.22,0.42),w*0.28);"
            "c+=vec3(0.18,0.09,0.34)*(1.0-smoothstep(0.0,0.62,d))*0.35;"
            "gl_FragColor=vec4(c,0.92);}"
        )
        return f"""(function(){{
  var sh, cards = [];
  window.__npGlslSetup = function(host, w, h) {{
    host.innerHTML = '';
    sh = NPShader.create(host, w, h, {j(frag)});
    var overlay = document.createElement('div');
    overlay.style.cssText = 'position:absolute;left:6%;right:6%;top:22%;bottom:24%;display:flex;flex-direction:column;justify-content:center;gap:18px;pointer-events:none;z-index:2;';
    var badge = document.createElement('div');
    badge.style.cssText = 'align-self:center;max-width:92%;text-align:center;line-height:1.3;padding:9px 22px;border-radius:999px;background:rgba(56,189,248,0.16);border:1.5px solid ' + {acc_j} + ';color:#e0f2fe;font:800 16px Inter,sans-serif;letter-spacing:1.4px;text-transform:uppercase;overflow-wrap:anywhere;';
    badge.textContent = {j(c["subtitle"] or "KEY CONCEPT BREAKDOWN")};
    overlay.appendChild(badge);
    {blocks_j}.slice(0, 4).forEach(function(b, i){{
      var row = document.createElement('div');
      row.style.cssText = 'display:flex;align-items:center;gap:20px;padding:24px 28px;border-radius:20px;background:rgba(9,15,29,0.88);border:2px solid rgba(148,163,184,0.30);box-shadow:0 16px 40px rgba(0,0,0,0.45);';
      row.innerHTML = '<div style="width:48px;height:48px;border-radius:14px;background:' + {acc_j} + '28;border:2px solid ' + {acc_j} + ';display:flex;align-items:center;justify-content:center;color:#f8fafc;font:900 22px Inter,sans-serif;flex-shrink:0;">0' + (i+1) + '</div>'
        + '<div style="color:#f8fafc;font:800 30px Inter,sans-serif;line-height:1.2;">' + b + '</div>';
      overlay.appendChild(row); cards.push(row);
    }});
    host.appendChild(overlay);
  }};
  window.__npGlsl = function(p) {{
    if (sh) {{ sh.set('u_progress', p); sh.draw(p * 6.283); }}
    cards.forEach(function(r, i){{
      var on = p >= (i / Math.max(1, cards.length)) * 0.65;
      r.style.opacity = on ? '1' : '0.32';
      r.style.borderColor = on ? {acc_j} : 'rgba(148,163,184,0.22)';
      r.style.transform = on ? 'translateX(0) scale(1.01)' : 'translateX(-14px) scale(0.97)';
    }});
  }};
}})();"""

    if key == "webgpu":
        wgsl = (
            "struct U{progress:f32;};@group(0) @binding(0) var<uniform> u:U;"
            "@vertex fn vs(@builtin(vertex_index) i:u32)->@builtin(position) vec4f{"
            "var pos=array<vec2f,3>(vec2f(-1,-1),vec2f(3,-1),vec2f(-1,3));return vec4f(pos[i],0,1);}"
            "@fragment fn fs(@builtin(position) p:vec4f)->@location(0) vec4f{"
            "let t=u.progress;return vec4f(0.1+0.4*t,0.55,0.95-0.3*t,0.55);}"
        )
        return f"""(function(){{
  var gpu, fb, fbCtx, W, H;
  window.__npWebgpuSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    if (navigator.gpu && window.NPWebGPU) {{
      gpu = NPWebGPU.create(host, w, h, {j(wgsl)});
    }} else {{
      fb = document.createElement('canvas'); fb.width = w; fb.height = h;
      fb.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
      host.appendChild(fb); fbCtx = fb.getContext('2d');
    }}
  }};
  window.__npWebgpu = function(p) {{
    if (gpu && gpu.ready) {{ gpu.progress = p; gpu.render(); return; }}
    if (!fbCtx) return;
    fbCtx.clearRect(0, 0, W, H);
    var g = fbCtx.createRadialGradient(W * (0.3 + 0.4 * p), H * 0.48, 20, W * 0.5, H * 0.5, W * 0.65);
    g.addColorStop(0, {acc_j} + 'cc'); g.addColorStop(0.5, {sec_j} + '44'); g.addColorStop(1, 'rgba(5,8,17,0)');
    fbCtx.fillStyle = g; fbCtx.fillRect(0, 0, W, H);
  }};
}})();"""

    if key == "framermotion":
        return f"""(function(){{
  var cards = [];
  window.__npFramermotionSetup = function(host, w, h) {{
    host.innerHTML = ''; cards = [];
    var wrap = document.createElement('div');
    wrap.style.cssText = 'position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:18px;padding:10%';
    host.appendChild(wrap);
    {blocks_j}.forEach(function(lbl, i){{
      var el = document.createElement('div');
      el.style.cssText = 'width:88%;padding:20px 24px;border-radius:18px;background:rgba(15,23,42,.88);border:1.5px solid ' + {sec_j} + 'aa;color:#fff;font:700 22px Inter,sans-serif;';
      el.textContent = (i + 1) + '. ' + lbl;
      wrap.appendChild(el); cards.push(el);
    }});
  }};
  window.__npFramermotion = function(p) {{
    cards.forEach(function(el, i){{
      var t = Math.max(0, Math.min(1, (p - i * 0.16) / 0.3));
      var e = window.Motion && Motion.easeOut ? Motion.easeOut(t) : t;
      el.style.opacity = String(0.18 + 0.82 * e);
      el.style.transform = 'translateY(' + ((1 - e) * 34) + 'px) scale(' + (0.9 + 0.1 * e) + ')';
    }});
  }};
}})();"""

    if key == "popmotion":
        return f"""(function(){{
  var ring, label;
  window.__npPopmotionSetup = function(host, w, h) {{
    host.innerHTML = '';
    var wrap = document.createElement('div');
    wrap.style.cssText = 'position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;';
    ring = document.createElement('div');
    ring.style.cssText = 'width:180px;height:180px;border-radius:50%;border:10px solid ' + {acc_j} + ';box-shadow:0 0 40px ' + {acc_j} + '66;display:grid;place-items:center;color:#fff;font:900 38px Inter,sans-serif;';
    label = document.createElement('div');
    label.style.cssText = 'color:#e2e8f0;font:700 24px Inter,sans-serif;';
    label.textContent = {title_j};
    wrap.appendChild(ring); wrap.appendChild(label); host.appendChild(wrap);
  }};
  window.__npPopmotion = function(p) {{
    if (!ring) return;
    var val = window.popmotion && popmotion.interpolate ? popmotion.interpolate([0, 1], [0, 100])(p) : p * 100;
    ring.textContent = Math.round(val) + '%';
    ring.style.transform = 'scale(' + (0.78 + 0.28 * Math.sin(p * Math.PI * 0.5)) + ') rotate(' + (p * 18) + 'deg)';
  }};
}})();"""

    if key == "lucide":
        return f"""(function(){{
  var items = [];
  window.__npLucideSetup = function(host, w, h) {{
    host.innerHTML = ''; items = [];
    var names = ['database','workflow','shield-check','cpu','zap','layers'];
    var labels = {blocks_j}.concat(['Verified','Live']);
    var grid = document.createElement('div');
    grid.style.cssText = 'position:absolute;left:8%;right:8%;top:30%;display:grid;grid-template-columns:1fr 1fr;gap:16px;';
    names.slice(0, 4).forEach(function(nm, i){{
      var card = document.createElement('div');
      card.style.cssText = 'padding:22px 16px;border-radius:20px;background:rgba(15,23,42,.92);border:1.5px solid ' + {acc_j} + '88;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:14px;color:#f8fafc;font:700 19px/1.2 Inter,sans-serif;';
      card.innerHTML = '<div style="width:56px;height:56px;display:flex;align-items:center;justify-content:center;flex-shrink:0"><i data-lucide="' + nm + '" style="width:48px;height:48px;color:' + {acc_j} + '"></i></div><span style="word-break:normal">' + labels[i] + '</span>';
      grid.appendChild(card); items.push(card);
    }});
    host.appendChild(grid);
    if (window.lucide && lucide.createIcons) lucide.createIcons({{ attrs: {{ 'stroke-width': 2.2 }} }});
  }};
  window.__npLucide = function(p) {{
    items.forEach(function(el, i){{
      var on = p >= i / Math.max(1, items.length);
      el.style.opacity = on ? '1' : '0.28';
      el.style.transform = 'scale(' + (on ? 1.02 : 0.94) + ')';
    }});
  }};
}})();"""

    if key == "simpleicons":
        return f"""(function(){{
  var tiles = [], hub, checks = [], stage;
  window.__npSimpleiconsSetup = function(host, w, h) {{
    host.innerHTML = ''; tiles = []; checks = [];
    var slugs = {si_j};
    var labels = {blocks_j};
    stage = document.createElement('div');
    stage.style.cssText = 'position:absolute;left:5%;right:5%;top:19%;bottom:21%;display:flex;flex-direction:column;justify-content:center;gap:clamp(18px,3vh,32px);transform:perspective(1400px) rotateX(4deg);';
    var badge = document.createElement('div');
    badge.style.cssText = 'align-self:center;padding:clamp(7px,1.2vw,12px) clamp(16px,3vw,28px);border-radius:999px;background:rgba(56,189,248,0.14);border:1.5px solid rgba(56,189,248,0.55);color:#7dd3fc;font:800 clamp(11px,1.9vw,19px) Inter,sans-serif;letter-spacing:2.5px;text-transform:uppercase;box-shadow:0 0 28px rgba(56,189,248,0.28);';
    badge.textContent = {j(c['stack_badge'])};
    stage.appendChild(badge);
    var grid = document.createElement('div');
    grid.style.cssText = 'position:relative;display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(12px,2vw,22px);padding:clamp(16px,2.5vw,28px);border-radius:28px;background:linear-gradient(155deg,rgba(15,23,42,0.88),rgba(7,11,22,0.92));border:1.5px solid rgba(148,163,184,0.28);box-shadow:0 28px 80px rgba(0,0,0,0.65),inset 0 1px 0 rgba(255,255,255,0.14),0 0 60px ' + {acc_j} + '22;backdrop-filter:blur(18px);';
    slugs.forEach(function(sl){{
      var ico = (window.SIMPLE_ICONS || {{}})[sl];
      var d = ico ? ico.d : '';
      var col = ico && ico.h ? '#' + ico.h : {acc_j};
      var nm = ico ? ico.t : sl;
      var tile = document.createElement('div');
      tile.style.cssText = 'position:relative;overflow:hidden;padding:clamp(18px,2.8vw,36px) 10px;border-radius:22px;background:linear-gradient(160deg,rgba(30,41,59,0.78),rgba(10,16,30,0.95));border:1.5px solid ' + col + '88;display:flex;flex-direction:column;align-items:center;gap:clamp(10px,1.5vw,18px);color:#f8fafc;font:800 clamp(12px,2vw,22px) Inter,sans-serif;box-shadow:0 14px 32px rgba(0,0,0,0.45),inset 0 1px 0 rgba(255,255,255,0.15);';
      tile.innerHTML = '<div style="position:absolute;top:0;left:0;right:0;height:4px;background:' + col + ';box-shadow:0 0 16px ' + col + '"></div>'
        + '<div style="width:clamp(54px,9vw,100px);height:clamp(54px,9vw,100px);border-radius:20px;background:' + col + '1f;border:1px solid ' + col + '55;display:flex;align-items:center;justify-content:center;box-shadow:0 0 28px ' + col + '33">'
        + '<svg viewBox="0 0 24 24" style="width:clamp(34px,6vw,64px);height:clamp(34px,6vw,64px);fill:' + col + '"><path d="' + d + '"/></svg></div>'
        + '<span style="text-align:center;line-height:1.15">' + nm + '</span>';
      grid.appendChild(tile); tiles.push(tile);
    }});
    stage.appendChild(grid);
    var row = document.createElement('div');
    row.style.cssText = 'display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(10px,1.8vw,18px);';
    labels.slice(0, 3).forEach(function(lbl, i){{
      var pill = document.createElement('div');
      pill.style.cssText = 'padding:clamp(12px,2vw,22px) 12px;border-radius:18px;background:linear-gradient(145deg,rgba(16,185,129,0.18),rgba(15,23,42,0.92));border:1.5px solid rgba(52,211,153,0.65);color:#ecfdf5;font:800 clamp(12px,1.9vw,20px) Inter,sans-serif;text-align:center;box-shadow:0 12px 26px rgba(0,0,0,0.4);';
      pill.textContent = '✓ ' + lbl;
      row.appendChild(pill); checks.push(pill);
    }});
    stage.appendChild(row);
    hub = document.createElement('div');
    hub.style.cssText = 'align-self:center;padding:clamp(10px,1.7vw,18px) clamp(22px,4vw,44px);border-radius:999px;background:linear-gradient(90deg,' + {acc_j} + ',' + {sec_j} + ');color:#04070f;font:900 clamp(13px,2.2vw,24px) Inter,sans-serif;letter-spacing:1px;box-shadow:0 0 38px ' + {acc_j} + '66;';
    hub.textContent = {j(c['stack_cta'])};
    stage.appendChild(hub);
    host.appendChild(stage);
  }};
  window.__npSimpleicons = function(p) {{
    if (stage) {{
      stage.style.transform = 'perspective(1400px) rotateX(' + ((1 - p) * 5).toFixed(2) + 'deg) rotateY(' + ((p - 0.5) * 4).toFixed(2) + 'deg) scale(' + (0.96 + p * 0.04).toFixed(3) + ')';
    }}
    tiles.forEach(function(t, i){{
      var on = p >= i / (tiles.length + 1.2);
      t.style.opacity = on ? '1' : '0.28';
      t.style.transform = 'translateY(' + (on ? 0 : 20) + 'px) scale(' + (on ? 1 : 0.92) + ')';
    }});
    checks.forEach(function(c, i){{
      var on = p >= 0.48 + i * 0.12;
      c.style.opacity = on ? '1' : '0.24';
      c.style.transform = 'scale(' + (on ? 1 : 0.92) + ')';
    }});
  }};
}})();"""

    if key == "skillicons":
        return f"""(function(){{
  var tiles = [];
  window.__npSkilliconsSetup = function(host, w, h) {{
    host.innerHTML = ''; tiles = [];
    var keys = {sk_j};
    var grid = document.createElement('div');
    grid.style.cssText = 'position:absolute;left:8%;right:8%;top:29%;display:grid;grid-template-columns:repeat(3,1fr);gap:16px;';
    keys.forEach(function(k){{
      var svg = (window.SKILL_ICONS || {{}})[k] || '';
      var tile = document.createElement('div');
      tile.style.cssText = 'padding:16px 8px;border-radius:18px;background:rgba(15,23,42,.88);border:1.5px solid ' + {acc_j} + '55;display:flex;flex-direction:column;align-items:center;gap:8px;color:#e2e8f0;font:700 13px Inter,sans-serif;';
      tile.innerHTML = '<div style="width:54px;height:54px;display:flex;align-items:center;justify-content:center">' + svg + '</div><span>' + k.replace(/-Dark|-Light/g,'') + '</span>';
      var innerSvg = tile.querySelector('svg'); if (innerSvg) {{ innerSvg.style.width = '54px'; innerSvg.style.height = '54px'; }}
      grid.appendChild(tile); tiles.push(tile);
    }});
    host.appendChild(grid);
  }};
  window.__npSkillicons = function(p) {{
    tiles.forEach(function(t, i){{
      var on = p >= i / Math.max(1, tiles.length);
      t.style.opacity = on ? '1' : '0.22';
      t.style.transform = 'scale(' + (on ? 1 : 0.85) + ')';
    }});
  }};
}})();"""

    if key == "paper":
        return f"""(function(){{
  var scope, wave, dot, W, H;
  window.__npPaperSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    var cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv);
    scope = new paper.PaperScope(); scope.setup(cv);
    wave = new scope.Path({{ strokeColor: {acc_j}, strokeWidth: 5 }});
    dot = new scope.Path.Circle({{ center: [w * 0.5, h * 0.5], radius: 14, fillColor: {sec_j} }});
  }};
  window.__npPaper = function(p) {{
    if (!scope || !wave) return;
    scope.activate(); wave.removeSegments();
    for (var i = 0; i <= 24; i++) {{
      var u = i / 24, x = W * 0.08 + u * W * 0.84;
      var y = H * 0.5 + Math.sin(u * Math.PI * 3 + p * Math.PI * 4) * (H * 0.08);
      wave.add(new scope.Point(x, y));
    }}
    wave.smooth();
    var dx = W * 0.08 + p * W * 0.84;
    var dy = H * 0.5 + Math.sin(p * Math.PI * 3 + p * Math.PI * 4) * (H * 0.08);
    dot.position = new scope.Point(dx, dy);
    scope.view.draw();
  }};
}})();"""

    if key == "theatre":
        return f"""(function(){{
  var sheet, obj, box, bar;
  window.__npTheatreSetup = function(host, w, h) {{
    host.innerHTML = '';
    var proj = Theatre.getProject('NanoPro');
    sheet = proj.sheet('Scene');
    obj = sheet.object('Hero', {{ progress: 0, glow: 0.4 }});
    var wrap = document.createElement('div');
    wrap.style.cssText = 'position:absolute;left:10%;right:10%;top:36%;padding:28px;border-radius:22px;background:rgba(15,23,42,.9);border:1.5px solid ' + {acc_j} + '88;';
    box = document.createElement('div');
    box.style.cssText = 'color:#fff;font:800 28px Inter,sans-serif;margin-bottom:18px;';
    box.textContent = {title_j};
    var track = document.createElement('div');
    track.style.cssText = 'height:16px;border-radius:999px;background:rgba(255,255,255,.12);overflow:hidden;';
    bar = document.createElement('div');
    bar.style.cssText = 'height:100%;width:0%;background:linear-gradient(90deg,' + {acc_j} + ',' + {sec_j} + ');';
    track.appendChild(bar); wrap.appendChild(box); wrap.appendChild(track); host.appendChild(wrap);
    obj.onValuesChange(function(v){{
      if (bar) bar.style.width = Math.round((v.progress || 0) * 100) + '%';
      if (box) box.style.transform = 'translateY(' + ((1 - (v.progress || 0)) * 20) + 'px)';
    }});
  }};
  window.__npTheatre = function(p) {{
    if (!sheet || !obj) return;
    sheet.sequence.position = p * 4;
    if (obj.setValues) obj.setValues({{ progress: p, glow: 0.3 + 0.7 * p }});
  }};
}})();"""

    if key == "sigma":
        return f"""(function(){{
  var cv, ctx, nodes = [], edges = [], W, H;
  window.__npSigmaSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv); ctx = cv.getContext('2d');
    var labels = {blocks_j};
    nodes = labels.map(function(l, i){{
      var a = (i / labels.length) * Math.PI * 2 - Math.PI / 2;
      return {{ id: i, label: l, x: w * 0.5 + Math.cos(a) * w * 0.28, y: h * 0.49 + Math.sin(a) * h * 0.14 }};
    }});
    edges = [];
    for (var i = 0; i < nodes.length; i++) edges.push([i, (i + 1) % nodes.length]);
    if (window.sigma) {{
      try {{
        var box = document.createElement('div');
        box.style.cssText = 'position:absolute;left:0;top:0;width:1px;height:1px;opacity:0;';
        host.appendChild(box);
        new sigma({{ container: box, graph: {{ nodes: nodes.map(function(n){{return{{id:'n'+n.id,label:n.label,x:n.x,y:n.y,size:8,color:{acc_j}}};}}), edges: edges.map(function(e,i){{return{{id:'e'+i,source:'n'+e[0],target:'n'+e[1],color:{sec_j}}};}}) }} }});
      }} catch(e) {{}}
    }}
  }};
  window.__npSigma = function(p) {{
    if (!ctx) return;
    ctx.clearRect(0, 0, W, H);
    edges.forEach(function(e, i){{
      var a = nodes[e[0]], b = nodes[e[1]];
      ctx.strokeStyle = p >= i / edges.length ? {sec_j} : 'rgba(148,163,184,0.28)';
      ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
    }});
    nodes.forEach(function(n, i){{
      var on = p >= i / nodes.length;
      ctx.fillStyle = on ? {acc_j} : '#334155';
      ctx.beginPath(); ctx.arc(n.x, n.y, on ? 26 : 18, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#fff'; ctx.font = '700 16px Inter,sans-serif'; ctx.textAlign = 'center';
      ctx.fillText(n.label, n.x, n.y + 42);
    }});
  }};
}})();"""

    if key == "rapier":
        return f"""(function(){{
  var world, bodies = [], cv, ctx, W, H, ready = false, steps = 0;
  window.__npRapierSetup = async function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv); ctx = cv.getContext('2d');
    if (window.RAPIER && RAPIER.init) {{
      try {{
        await RAPIER.init();
        world = new RAPIER.World({{ x: 0.0, y: 9.81 }});
        var floor = world.createRigidBody(RAPIER.RigidBodyDesc.fixed().setTranslation(0, 4.5));
        world.createCollider(RAPIER.ColliderDesc.cuboid(8, 0.3), floor);
        bodies = {blocks_j}.map(function(lbl, i){{
          var rb = world.createRigidBody(RAPIER.RigidBodyDesc.dynamic().setTranslation(-1.8 + i * 1.2, -2.5 - i * 0.9));
          world.createCollider(RAPIER.ColliderDesc.ball(0.45).setRestitution(0.6), rb);
          return {{ rb: rb, lbl: lbl }};
        }});
        ready = true; steps = 0;
      }} catch(e) {{ ready = false; }}
    }}
  }};
  window.__npRapier = function(p) {{
    if (!ctx) return;
    ctx.clearRect(0, 0, W, H);
    if (ready && world) {{
      var target = Math.floor(p * 60);
      while (steps < target) {{ world.step(); steps++; }}
      bodies.forEach(function(b, i){{
        var t = b.rb.translation();
        var px = W * 0.5 + t.x * (W * 0.14), py = H * 0.45 + t.y * (H * 0.06);
        ctx.fillStyle = [{acc_j},{sec_j},{ac3_j},'#f59e0b'][i % 4];
        ctx.beginPath(); ctx.arc(px, py, 28, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.font = '700 13px Inter,sans-serif'; ctx.textAlign = 'center';
        ctx.fillText(String(b.lbl).slice(0, 10), px, py + 44);
      }});
    }} else {{
      {blocks_j}.forEach(function(lbl, i){{
        var y = H * 0.25 + Math.abs(Math.sin(p * Math.PI * 2 + i * 0.6)) * H * 0.35;
        var x = W * (0.24 + i * 0.17);
        ctx.fillStyle = [{acc_j},{sec_j},{ac3_j},'#f59e0b'][i % 4];
        ctx.beginPath(); ctx.arc(x, y, 28, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.font = '700 13px Inter,sans-serif'; ctx.textAlign = 'center';
        ctx.fillText(lbl, x, y + 44);
      }});
    }}
  }};
}})();"""

    if key == "graphviz":
        dot_nodes = [re.sub(r"[^A-Za-z0-9 _-]", "", b)[:16] or f"N{i}" for i, b in enumerate(c["blocks"][:4])]
        edges_dot = " -> ".join(f'"{n}"' for n in dot_nodes)
        dot = f'digraph G {{ bgcolor="transparent"; node [shape=box style=filled fillcolor="#0f172a" fontcolor="#f8fafc" color="{acc}" penwidth=2]; edge [color="{sec}" penwidth=2]; {edges_dot}; }}'
        return f"""(function(){{
  var els = [];
  window.__npGraphvizSetup = function(host, w, h) {{
    host.innerHTML = '';
    var box = document.createElement('div');
    box.style.cssText = 'position:absolute;left:6%;right:6%;top:28%;bottom:24%;display:flex;align-items:center;justify-content:center;';
    host.appendChild(box);
    try {{
      var v = new Viz();
      return v.renderSVGElement({j(dot)}).then(function(svg){{
        svg.style.width = '100%'; svg.style.height = 'auto'; svg.style.maxHeight = '100%';
        box.appendChild(svg); els = [].slice.call(svg.querySelectorAll('.node'));
      }}).catch(function(){{ box.textContent = {j(dot)}; }});
    }} catch(e) {{ box.textContent = {j(dot)}; }}
  }};
  window.__npGraphviz = function(p) {{
    els.forEach(function(n, i){{ n.style.opacity = p >= i / Math.max(1, els.length) ? '1' : '0.32'; }});
  }};
}})();"""

    if key == "r3f":
        return f"""(function(){{
  var r3f;
  var fbRenderer, fbScene, fbCam, fbMesh, fbRing;
  window.__npR3fSetup = function(host, w, h) {{
    host.innerHTML = '';
    if (!window.NPR3F) return;
    var T = NPR3F.THREE;
    try {{
      var box = document.createElement('div');
      box.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;';
      host.appendChild(box);
      fbRenderer = new T.WebGLRenderer({{ antialias: true, alpha: true }});
      fbRenderer.setSize(w, h); fbRenderer.setPixelRatio(1);
      box.appendChild(fbRenderer.domElement);
      fbScene = new T.Scene();
      fbCam = new T.PerspectiveCamera(44, w / h, 0.1, 100);
      fbCam.position.set(0, 0.3, 8.8);
      fbScene.add(new T.AmbientLight(0xffffff, 0.75));
      var l1 = new T.PointLight({acc_j}, 2.4, 24); l1.position.set(4, 5, 5); fbScene.add(l1);
      var l2 = new T.PointLight({sec_j}, 2.2, 24); l2.position.set(-4, -3, 4); fbScene.add(l2);
      fbMesh = new T.Mesh(
        new T.TorusKnotGeometry(1.15, 0.32, 96, 16),
        new T.MeshStandardMaterial({{ color: {acc_j}, metalness: 0.55, roughness: 0.25, emissive: {sec_j}, emissiveIntensity: 0.28 }})
      );
      fbScene.add(fbMesh);
      fbRing = new T.Mesh(new T.TorusGeometry(2.1, 0.04, 16, 80), new T.MeshBasicMaterial({{ color: {ac3_j}, transparent: true, opacity: 0.75 }}));
      fbRing.rotation.x = 1.15; fbScene.add(fbRing);
      // Also exercise NPR3F.h element descriptor so R3F scene graph stays intact
      r3f = {{ hEl: NPR3F.h('mesh', {{ name: 'np_r3f_knot' }}) }};
    }} catch(e) {{}}
  }};
  window.__npR3f = function(p) {{
    if (!fbRenderer || !fbScene || !fbMesh) return;
    fbMesh.rotation.y = p * Math.PI * 2;
    fbMesh.rotation.x = p * Math.PI * 1.2;
    if (fbRing) fbRing.rotation.z = -p * Math.PI * 2;
    fbRenderer.render(fbScene, fbCam);
  }};
}})();"""

    if key == "flow":
        return f"""(function(){{
  var fl, labels = {blocks_j};
  function makeEl(p){{
    var nodes = labels.map(function(l, i){{
      var on = p >= i / Math.max(1, labels.length);
      return {{ id: 'n' + i, position: {{ x: 60 + (i % 2) * 180, y: 40 + i * 115 }}, data: {{ label: l }},
        style: {{ background: on ? {acc_j} + '33' : '#0f172a', color: '#fff', border: '2px solid ' + (on ? {acc_j} : '#334155'), borderRadius: 12, padding: 12, fontWeight: 700, width: 170 }} }};
    }});
    var edges = labels.slice(1).map(function(_, i){{
      return {{ id: 'e' + i, source: 'n' + i, target: 'n' + (i + 1), animated: true, style: {{ stroke: p >= (i + 1) / labels.length ? {sec_j} : '#475569', strokeWidth: 3 }} }};
    }});
    return NPFlow.h(NPFlow.ReactFlow, {{ nodes: nodes, edges: edges, fitView: true }});
  }}
  window.__npFlowSetup = function(host, w, h) {{
    host.innerHTML = '';
    var box = document.createElement('div');
    box.style.cssText = 'position:absolute;left:5%;right:5%;top:26%;bottom:24%;';
    host.appendChild(box);
    try {{ fl = NPFlow.mount(box, w, h, makeEl(0.5)); }} catch(e) {{}}
  }};
  window.__npFlow = function(p) {{
    if (fl && fl.rerender) try {{ fl.rerender(makeEl(p)); }} catch(e) {{}}
  }};
}})();"""

    if key == "tremor":
        return f"""(function(){{
  var tr, metrics = {metrics_j}, labels = {blocks_j};
  function makeEl(p){{
    var hEl = NPTremor.h;
    var items = metrics.map(function(m){{ return {{ name: m.label + (m.unit ? ' (' + m.unit + ')' : ''), value: Math.round(m.value * (0.28 + 0.72 * p)) }}; }});
    var pct = Math.max(8, Math.round(p * 100));
    return hEl('div', {{ style: {{ padding: '26px 22px', display: 'flex', flexDirection: 'column', gap: 22, width: '100%', boxSizing: 'border-box' }} }},
      hEl(NPTremor.Card, {{ style: {{ border: '1.5px solid ' + {acc_j} + '66', background: 'linear-gradient(155deg,rgba(15,23,42,0.95),rgba(7,11,22,0.98))', borderRadius: 22, padding: '26px 24px', boxShadow: '0 22px 58px rgba(0,0,0,0.58),0 0 42px ' + {acc_j} + '1f' }} }},
        hEl('div', {{ style: {{ color: {acc_j}, fontSize: 15, fontWeight: 800, letterSpacing: 2, textTransform: 'uppercase', marginBottom: 8 }} }}, 'LIVE TELEMETRY BENCHMARK'),
        hEl(NPTremor.Title, {{ style: {{ color: '#f8fafc', fontSize: 28, fontWeight: 800 }} }}, {title_j}),
        hEl(NPTremor.Metric, {{ style: {{ color: '#ffffff', fontSize: 54, fontWeight: 900, marginTop: 10 }} }}, pct + '% Complete'),
        hEl('div', {{ style: {{ marginTop: 14, height: 14, borderRadius: 999, background: 'rgba(148,163,184,0.18)', overflow: 'hidden' }} }},
          hEl('div', {{ style: {{ height: '100%', width: pct + '%', borderRadius: 999, background: 'linear-gradient(90deg,' + {acc_j} + ',' + {sec_j} + ')', boxShadow: '0 0 18px ' + {acc_j} + '88' }} }})
        )
      ),
      hEl(NPTremor.Card, {{ style: {{ border: '1.5px solid rgba(148,163,184,0.28)', background: 'linear-gradient(155deg,rgba(15,23,42,0.94),rgba(7,11,22,0.98))', borderRadius: 22, padding: '24px 22px', overflow: 'hidden', width: '100%', boxShadow: '0 20px 52px rgba(0,0,0,0.55)' }} }},
        hEl('div', {{ style: {{ color: '#cbd5e1', fontSize: 15, fontWeight: 800, letterSpacing: 1.6, textTransform: 'uppercase', marginBottom: 14 }} }}, 'COMPARED METRICS'),
        hEl(NPTremor.BarList, {{ data: items, style: {{ width: '100%', fontSize: 20 }} }})
      )
    );
  }}
  window.__npTremorSetup = function(host, w, h) {{
    host.innerHTML = '';
    var box = document.createElement('div');
    box.style.cssText = 'position:absolute;left:5%;right:5%;top:22%;overflow:hidden;box-sizing:border-box;';
    host.appendChild(box);
    try {{ tr = NPTremor.mount(box, w, h, makeEl(0.55)); }} catch(e) {{}}
  }};
  window.__npTremor = function(p) {{
    if (tr && tr.rerender) try {{ tr.rerender(makeEl(p)); }} catch(e) {{}}
  }};
}})();"""

    if key == "magicui":
        return f"""(function(){{
  var mu, labels = {blocks_j};
  function makeEl(p){{
    var hEl = NPMagicUI.h;
    var active = Math.min(labels.length - 1, Math.floor(p * labels.length));
    return hEl('div', {{ style: {{ position: 'relative', width: '100%', height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 28, padding: '24px 30px', boxSizing: 'border-box' }} }},
      hEl(NPMagicUI.Meteors, {{ number: 18, progress: p }}),
      hEl('div', {{ style: {{ fontSize: 32, fontWeight: 900, textAlign: 'center', padding: '20px 28px', borderRadius: 22, border: '2px solid ' + {acc_j} + '88', background: 'linear-gradient(155deg,rgba(15,23,42,0.92),rgba(7,11,22,0.96))', width: '92%', boxShadow: '0 22px 60px rgba(0,0,0,0.6),0 0 42px ' + {acc_j} + '22' }} }},
        hEl(NPMagicUI.AnimatedGradientText, {{ progress: p }}, {title_j})
      ),
      hEl('div', {{ style: {{ padding: '18px 42px', borderRadius: 28, background: 'radial-gradient(circle,' + {acc_j} + '2e 0%,rgba(7,11,22,0.0) 70%)', fontSize: 72, fontWeight: 900, color: '#f8fafc', textShadow: '0 0 34px ' + {acc_j} }} }},
        hEl(NPMagicUI.NumberTicker, {{ value: 100, progress: p }}), '%'
      ),
      hEl('div', {{ style: {{ transform: 'scale(1.45)', marginBottom: 8 }} }},
        hEl(NPMagicUI.ShimmerButton, {{ progress: p }}, labels[0])
      ),
      hEl('div', {{ style: {{ display: 'grid', gridTemplateColumns: 'repeat(2,1fr)', gap: 14, width: '92%', marginTop: 8 }} }},
        labels.slice(0, 4).map(function(lb, i){{
          var on = i <= active;
          return hEl('div', {{ style: {{ padding: '16px 14px', borderRadius: 16, textAlign: 'center', fontSize: 19, fontWeight: 800, color: on ? '#f8fafc' : '#94a3b8', background: on ? 'rgba(15,23,42,0.94)' : 'rgba(15,23,42,0.55)', border: '1.5px solid ' + (on ? {acc_j} : 'rgba(148,163,184,0.22)'), boxShadow: on ? '0 0 22px ' + {acc_j} + '33' : 'none', wordBreak: 'break-word' }} }}, '0' + (i + 1) + ' · ' + lb);
        }})
      )
    );
  }}
  window.__npMagicuiSetup = function(host, w, h) {{
    host.innerHTML = '';
    try {{ mu = NPMagicUI.mount(host, w, h, makeEl(0.5)); }} catch(e) {{}}
  }};
  window.__npMagicui = function(p) {{
    if (mu && mu.rerender) try {{ mu.rerender(makeEl(p)); }} catch(e) {{}}
  }};
}})();"""

    if key == "p5":
        return f"""(function(){{
  var sk, curP = 0;
  window.__npP5Setup = function(host, w, h) {{
    host.innerHTML = '';
    sk = new p5(function(s){{
      s.setup = function(){{ s.createCanvas(w, h); s.noLoop(); }};
      s.draw = function(){{
        s.clear();
        s.translate(w * 0.5, h * 0.5);
        for (var i = 0; i < 18; i++) {{
          var a = (i / 18) * Math.PI * 2 + curP * Math.PI * 2;
          var r = w * 0.14 + Math.sin(curP * Math.PI * 4 + i * 0.7) * w * 0.09;
          s.noFill(); s.stroke(i % 2 === 0 ? {acc_j} : {sec_j}); s.strokeWeight(3);
          s.circle(Math.cos(a) * r, Math.sin(a) * r, 38 + i * 2);
        }}
      }};
    }}, host);
  }};
  window.__npP5 = function(p) {{ curP = p; if (sk && sk.redraw) sk.redraw(); }};
}})();"""

    if key == "fabric":
        return f"""(function(){{
  var fc, objs = [], W, H;
  window.__npFabricSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    var cv = document.createElement('canvas'); cv.width = w; cv.height = h; host.appendChild(cv);
    fc = new fabric.StaticCanvas(cv, {{ width: w, height: h, backgroundColor: 'transparent' }});
    objs = {blocks_j}.map(function(lbl, i){{
      var r = new fabric.Rect({{ left: w * 0.14, top: h * (0.28 + i * 0.1), width: w * 0.72, height: 58, rx: 14, ry: 14, fill: i % 2 === 0 ? {acc_j} + '33' : {sec_j} + '33', stroke: {acc_j}, strokeWidth: 2 }});
      var t = new fabric.Text(lbl, {{ left: w * 0.2, top: h * (0.28 + i * 0.1) + 16, fontSize: 22, fill: '#f8fafc', fontWeight: 'bold' }});
      fc.add(r); fc.add(t); return {{ r: r, t: t, baseX: w * 0.14 }};
    }});
  }};
  window.__npFabric = function(p) {{
    if (!fc) return;
    objs.forEach(function(o, i){{
      var v = Math.max(0, Math.min(1, p * 1.4 - i * 0.18));
      o.r.set({{ opacity: 0.2 + 0.8 * v, left: o.baseX + (1 - v) * 40 }});
      o.t.set({{ opacity: 0.2 + 0.8 * v, left: o.baseX + 26 + (1 - v) * 40 }});
    }});
    fc.requestRenderAll();
  }};
}})();"""

    if key == "konva":
        return f"""(function(){{
  var stage, nodes = [];
  window.__npKonvaSetup = function(host, w, h) {{
    host.innerHTML = '';
    stage = new Konva.Stage({{ container: host, width: w, height: h }});
    var layer = new Konva.Layer(); stage.add(layer); nodes = [];
    {blocks_j}.forEach(function(lbl, i){{
      var x = w * 0.5, y = h * (0.31 + i * 0.11);
      var rect = new Konva.Rect({{ x: w * 0.14, y: y - 28, width: w * 0.72, height: 56, cornerRadius: 16, fill: 'rgba(15,23,42,0.9)', stroke: {acc_j}, strokeWidth: 2.5 }});
      var txt = new Konva.Text({{ x: w * 0.18, y: y - 12, text: lbl, fontSize: 22, fontStyle: 'bold', fill: '#f8fafc' }});
      layer.add(rect); layer.add(txt); nodes.push({{ rect: rect, txt: txt }});
    }});
    stage.draw();
  }};
  window.__npKonva = function(p) {{
    if (!stage) return;
    nodes.forEach(function(n, i){{
      var on = p >= i / Math.max(1, nodes.length);
      n.rect.opacity(on ? 1 : 0.3); n.rect.stroke(on ? {acc_j} : '#475569');
      n.txt.opacity(on ? 1 : 0.4);
    }});
    stage.draw();
  }};
}})();"""

    if key == "zdog":
        return f"""(function(){{
  var illo, grp;
  window.__npZdogSetup = function(host, w, h) {{
    host.innerHTML = '';
    var cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv);
    illo = new Zdog.Illustration({{ element: cv, zoom: Math.min(w, h) / 260 }});
    grp = new Zdog.Group({{ addTo: illo }});
    new Zdog.Box({{ addTo: grp, width: 64, height: 64, depth: 64, stroke: false, color: {acc_j}, leftFace: {sec_j}, rightFace: {ac3_j}, topFace: '#e0f2fe' }});
    new Zdog.Ellipse({{ addTo: grp, diameter: 120, stroke: 8, color: {sec_j}, rotate: {{ x: Zdog.TAU / 4 }} }});
  }};
  window.__npZdog = function(p) {{
    if (!illo || !grp) return;
    grp.rotate.y = p * Zdog.TAU; grp.rotate.x = Math.sin(p * Zdog.TAU) * 0.45;
    illo.updateRenderGraph();
  }};
}})();"""

    if key == "pts":
        return f"""(function(){{
  var cv, ctx, W, H;
  window.__npPtsSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    host.appendChild(cv); ctx = cv.getContext('2d');
  }};
  window.__npPts = function(p) {{
    if (!ctx) return;
    ctx.clearRect(0, 0, W, H);
    var n = 20, cx = W * 0.5, cy = H * 0.49;
    var pts = [];
    for (var i = 0; i < n; i++) {{
      var a = (i / n) * Math.PI * 2 + p * Math.PI * 2;
      var rad = W * (0.2 + 0.12 * Math.sin(i * 0.9 + p * Math.PI * 4));
      var x = cx + Math.cos(a) * rad, y = cy + Math.sin(a) * rad;
      pts.push([x, y]);
    }}
    ctx.strokeStyle = {acc_j}; ctx.lineWidth = 2.5;
    ctx.beginPath(); pts.forEach(function(pt, i){{ if (i === 0) ctx.moveTo(pt[0], pt[1]); else ctx.lineTo(pt[0], pt[1]); }}); ctx.closePath(); ctx.stroke();
    pts.forEach(function(pt, i){{ ctx.fillStyle = i % 2 === 0 ? {sec_j} : {ac3_j}; ctx.beginPath(); ctx.arc(pt[0], pt[1], 7, 0, Math.PI * 2); ctx.fill(); }});
  }};
}})();"""

    if key == "plotly":
        return f"""(function(){{
  var box, base = {metrics_j};
  window.__npPlotlySetup = function(host, w, h) {{
    host.innerHTML = '';
    box = document.createElement('div');
    box.style.cssText = 'position:absolute;left:5%;right:5%;top:28%;height:42%;';
    host.appendChild(box);
    var pMax = Math.ceil(Math.max.apply(null, base.map(function(d){{return Number(d.value)||0;}}).concat([10])) * 1.18);
    Plotly.newPlot(box, [{{ type: 'bar', x: base.map(function(d){{return d.label;}}), y: base.map(function(d){{return d.value * 0.2;}}), marker: {{ color: [{acc_j},{sec_j},{ac3_j},'#f59e0b'] }} }}],
      {{ paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', font: {{ color: '#e2e8f0' }}, margin: {{ l: 52, r: 18, t: 24, b: 64 }}, yaxis: {{ range: [0, pMax] }} }}, {{ displayModeBar: false, staticPlot: true }});
  }};
  window.__npPlotly = function(p) {{
    if (!box) return;
    var pMax = Math.ceil(Math.max.apply(null, base.map(function(d){{return Number(d.value)||0;}}).concat([10])) * 1.18);
    Plotly.react(box, [{{ type: 'bar', x: base.map(function(d){{return d.label;}}), y: base.map(function(d){{return Math.round(d.value * (0.15 + 0.85 * p));}}), marker: {{ color: [{acc_j},{sec_j},{ac3_j},'#f59e0b'] }} }}],
      {{ paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', font: {{ color: '#e2e8f0' }}, margin: {{ l: 52, r: 18, t: 24, b: 64 }}, yaxis: {{ range: [0, pMax] }} }}, {{ displayModeBar: false, staticPlot: true }});
  }};
}})();"""

    if key == "vis":
        return f"""(function(){{
  var net, nds, labels = {blocks_j};
  window.__npVisSetup = function(host, w, h) {{
    host.innerHTML = '';
    var box = document.createElement('div');
    box.style.cssText = 'position:absolute;left:5%;right:5%;top:26%;bottom:24%;';
    host.appendChild(box);
    nds = new vis.DataSet(labels.map(function(l, i){{ return {{ id: i + 1, label: l, color: {{ background: '#0f172a', border: {acc_j} }}, font: {{ color: '#f8fafc', size: 18 }} }}; }}));
    var eds = new vis.DataSet(labels.slice(1).map(function(_, i){{ return {{ from: i + 1, to: i + 2, arrows: 'to', color: {sec_j} }}; }}));
    net = new vis.Network(box, {{ nodes: nds, edges: eds }}, {{ physics: false, layout: {{ hierarchical: {{ direction: 'UD', levelSeparation: 95 }} }} }});
  }};
  window.__npVis = function(p) {{
    if (!nds) return;
    labels.forEach(function(_, i){{
      var on = p >= i / Math.max(1, labels.length);
      nds.update({{ id: i + 1, color: {{ background: on ? {acc_j} + '44' : '#0f172a', border: on ? {acc_j} : '#475569' }} }});
    }});
  }};
}})();"""

    if key == "oplot":
        return f"""(function(){{
  var box, base = {metrics_j}, W;
  window.__npOplotSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w;
    box = document.createElement('div');
    box.style.cssText = 'position:absolute;left:6%;right:6%;top:30%;display:flex;justify-content:center;color:#e2e8f0;';
    host.appendChild(box);
  }};
  window.__npOplot = function(p) {{
    if (!box || !window.Plot) return;
    box.innerHTML = '';
    var data = base.map(function(d){{ return {{ label: d.label, val: Math.round(d.value * (0.1 + 0.9 * p)) }}; }});
    var oMax = Math.ceil(Math.max.apply(null, base.map(function(d){{return Number(d.value)||0;}}).concat([10])) * 1.18);
    var el = Plot.plot({{ width: Math.min(480, Math.round(W * 0.88)), height: 320, style: {{ background: 'transparent', color: '#e2e8f0' }},
      y: {{ domain: [0, oMax], grid: true }}, marks: [Plot.barY(data, {{ x: 'label', y: 'val', fill: {acc_j}, rx: 6 }}), Plot.ruleY([0])] }});
    box.appendChild(el);
  }};
}})();"""

    if key == "hljs":
        return f"""(function(){{
  var stage, lineEls = [], pBar, statusTxt, lines = {j(c['code_lines'])}, chips = [];
  window.__npHljsSetup = function(host, w, h) {{
    host.innerHTML = ''; lineEls = []; chips = [];
    stage = document.createElement('div');
    stage.style.cssText = 'position:absolute;left:5%;right:5%;top:19%;bottom:21%;display:flex;flex-direction:column;justify-content:center;gap:clamp(16px,2.6vh,28px);transform:perspective(1400px) rotateX(4deg) rotateY(-2deg);';
    var badge = document.createElement('div');
    badge.style.cssText = 'align-self:center;max-width:92%;text-align:center;line-height:1.3;padding:clamp(7px,1.2vw,12px) clamp(16px,3vw,28px);border-radius:999px;background:rgba(168,85,247,0.16);border:1.5px solid rgba(168,85,247,0.6);color:#d8b4fe;font:800 clamp(11px,1.9vw,19px) Inter,sans-serif;letter-spacing:2.4px;text-transform:uppercase;box-shadow:0 0 28px rgba(168,85,247,0.3);';
    badge.textContent = {j(c['code_badge'])};
    stage.appendChild(badge);
    var win = document.createElement('div');
    win.style.cssText = 'border-radius:26px;background:linear-gradient(160deg,rgba(13,17,28,0.97),rgba(8,12,22,0.98));border:2px solid ' + {acc_j} + '88;box-shadow:0 32px 86px rgba(0,0,0,0.75),0 0 65px ' + {acc_j} + '26,inset 0 1px 0 rgba(255,255,255,0.14);overflow:hidden;';
    var bar = document.createElement('div');
    bar.style.cssText = 'display:flex;align-items:center;justify-content:space-between;padding:clamp(12px,2vw,20px) clamp(16px,2.6vw,26px);background:rgba(30,41,59,0.72);border-bottom:1px solid rgba(148,163,184,0.22);';
    bar.innerHTML = '<div style="display:flex;gap:10px;align-items:center">'
      + '<span style="width:14px;height:14px;border-radius:50%;background:#ef4444;box-shadow:0 0 8px #ef4444"></span>'
      + '<span style="width:14px;height:14px;border-radius:50%;background:#facc15;box-shadow:0 0 8px #facc15"></span>'
      + '<span style="width:14px;height:14px;border-radius:50%;background:#34d399;box-shadow:0 0 8px #34d399"></span>'
      + '<span style="margin-left:10px;color:#cbd5e1;font:700 clamp(12px,2vw,20px) monospace">{c['code_fname']}</span></div>'
      + '<span style="padding:5px 14px;border-radius:999px;background:rgba(16,185,129,0.2);border:1px solid #34d399;color:#6ee7b7;font:800 clamp(10px,1.6vw,16px) Inter,sans-serif">● RUNNING</span>';
    win.appendChild(bar);
    var body = document.createElement('div');
    body.style.cssText = 'padding:clamp(18px,3vw,34px) clamp(14px,2.4vw,26px);display:flex;flex-direction:column;gap:clamp(8px,1.4vw,14px);font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:clamp(14px,2.45vw,27px);line-height:1.45;';
    lines.forEach(function(ln, i){{
      var row = document.createElement('div');
      row.style.cssText = 'display:flex;align-items:flex-start;gap:16px;padding:clamp(8px,1.3vw,14px) 14px;border-radius:12px;border-left:4px solid transparent;transition:none;';
      var num = document.createElement('span');
      num.style.cssText = 'color:#64748b;min-width:28px;text-align:right;user-select:none;font-weight:700;';
      num.textContent = String(i + 1).padStart(2, '0');
      var codeEl = document.createElement('code');
      codeEl.className = 'language-{c["code_lang"]}';
      codeEl.style.cssText = 'background:transparent;padding:0;white-space:pre-wrap;word-break:break-word;flex:1;';
      codeEl.textContent = ln;
      if (window.hljs && hljs.highlightElement) hljs.highlightElement(codeEl);
      row.appendChild(num); row.appendChild(codeEl);
      body.appendChild(row); lineEls.push(row);
    }});
    win.appendChild(body);
    var foot = document.createElement('div');
    foot.style.cssText = 'padding:clamp(12px,2vw,20px) clamp(16px,2.6vw,26px);background:rgba(15,23,42,0.88);border-top:1px solid rgba(148,163,184,0.2);';
    statusTxt = document.createElement('div');
    statusTxt.style.cssText = 'color:#6ee7b7;font:700 clamp(11px,1.8vw,19px) monospace;margin-bottom:10px;';
    statusTxt.textContent = '✓ Streaming healthy · 0 errors';
    var track = document.createElement('div');
    track.style.cssText = 'height:10px;border-radius:999px;background:rgba(255,255,255,0.12);overflow:hidden;';
    pBar = document.createElement('div');
    pBar.style.cssText = 'height:100%;width:0%;background:linear-gradient(90deg,' + {acc_j} + ',' + {sec_j} + ',' + {ac3_j} + ');';
    track.appendChild(pBar); foot.appendChild(statusTxt); foot.appendChild(track);
    win.appendChild(foot);
    stage.appendChild(win);
    var kpiRow = document.createElement('div');
    kpiRow.style.cssText = 'display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(10px,2vw,20px);';
    [{metrics_j}][0].slice(0, 3).forEach(function(m, i){{
      var card = document.createElement('div');
      card.style.cssText = 'padding:clamp(12px,2vw,20px) 8px;border-radius:20px;background:linear-gradient(155deg,rgba(15,23,42,0.92),rgba(7,11,22,0.96));border:1.5px solid ' + [{acc_j},{sec_j},{ac3_j}][i % 3] + '88;text-align:center;box-shadow:0 16px 36px rgba(0,0,0,0.48);min-width:0;';
      card.innerHTML = '<div style="color:' + [{acc_j},{sec_j},{ac3_j}][i % 3] + ';font:900 clamp(17px,3vw,34px) Inter,sans-serif">' + m.value + (m.unit || '') + '</div>'
        + '<div style="color:#cbd5e1;font:700 clamp(9px,1.5vw,16px) Inter,sans-serif;margin-top:5px;text-transform:uppercase;letter-spacing:0.6px;line-height:1.25;overflow-wrap:anywhere;word-break:break-word">' + m.label + '</div>';
      kpiRow.appendChild(card); chips.push(card);
    }});
    stage.appendChild(kpiRow);
    host.appendChild(stage);
  }};
  window.__npHljs = function(p) {{
    if (stage) {{
      stage.style.transform = 'perspective(1400px) rotateX(' + ((1 - p) * 5).toFixed(2) + 'deg) rotateY(' + ((p - 0.5) * 4).toFixed(2) + 'deg) scale(' + (0.96 + p * 0.04).toFixed(3) + ')';
    }}
    var active = Math.min(lineEls.length - 1, Math.floor(p * lineEls.length));
    lineEls.forEach(function(row, i){{
      var isCur = i === active;
      var seen = i <= active;
      row.style.opacity = seen ? '1' : '0.32';
      row.style.background = isCur ? {acc_j} + '28' : 'transparent';
      row.style.borderLeftColor = isCur ? {acc_j} : 'transparent';
      row.style.boxShadow = isCur ? '0 0 22px ' + {acc_j} + '33' : 'none';
    }});
    if (pBar) pBar.style.width = Math.round(p * 100) + '%';
    if (statusTxt) statusTxt.textContent = '✓ Executed ' + (active + 1) + '/' + lineEls.length + ' stages · ' + Math.round(28 + p * 18) + 'k evt/s · 0 errors';
    chips.forEach(function(c, i){{
      var on = p >= 0.15 + i * 0.2;
      c.style.opacity = on ? '1' : '0.28';
      c.style.transform = 'translateY(' + (on ? 0 : 14) + 'px)';
    }});
  }};
}})();"""

    if key == "svgjs":
        return f"""(function(){{
  var draw, rects = [], labels = {blocks_j}, W, H;
  window.__npSvgjsSetup = function(host, w, h) {{
    host.innerHTML = ''; W = w; H = h;
    draw = SVG().addTo(host).size(w, h); rects = [];
    labels.forEach(function(l, i){{
      var y = h * (0.29 + i * 0.11);
      var r = draw.rect(w * 0.72, 58).move(w * 0.14, y).radius(16).fill({acc_j} + '22').stroke({{ color: {acc_j}, width: 2.5 }});
      draw.text(l).move(w * 0.19, y + 17).font({{ fill: '#f8fafc', size: 22, weight: 'bold', family: 'Inter,sans-serif' }});
      rects.push(r);
    }});
  }};
  window.__npSvgjs = function(p) {{
    rects.forEach(function(r, i){{
      var on = p >= i / Math.max(1, rects.length);
      r.opacity(on ? 1 : 0.28).fill(on ? {acc_j} + '44' : '#0f172a');
    }});
  }};
}})();"""

    if key == "autoanimate":
        return f"""(function(){{
  var list, labels = {blocks_j}, activeIdx = -1;
  window.__npAutoanimateSetup = function(host, w, h) {{
    host.innerHTML = ''; activeIdx = -1;
    list = document.createElement('div');
    list.style.cssText = 'position:absolute;left:7%;right:7%;top:24%;display:flex;flex-direction:column;gap:clamp(14px,2.4vw,24px);';
    host.appendChild(list);
    if (window.autoAnimate) autoAnimate(list, {{ duration: 1 }});
    window.__npAutoanimate(0.5);
  }};
  window.__npAutoanimate = function(p) {{
    if (!list) return;
    var act = Math.max(0, Math.min(labels.length - 1, Math.floor(p * labels.length)));
    if (act === activeIdx) return; activeIdx = act;
    list.innerHTML = '';
    labels.forEach(function(l, i){{
      var seen = i <= act, isCur = i === act;
      var d = document.createElement('div');
      d.style.cssText = 'display:flex;align-items:center;gap:16px;padding:clamp(18px,3vw,28px) clamp(18px,3vw,28px);border-radius:20px;'
        + 'background:' + (isCur ? 'linear-gradient(135deg,' + {acc_j} + '40,rgba(15,23,42,.96))' : (seen ? 'rgba(15,23,42,.90)' : 'rgba(15,23,42,.48)')) + ';'
        + 'border:2px solid ' + (isCur ? {acc_j} : (seen ? {sec_j} + '99' : 'rgba(148,163,184,.22)')) + ';'
        + 'color:' + (seen ? '#f8fafc' : '#94a3b8') + ';font:800 clamp(17px,2.7vw,28px) Inter,sans-serif;'
        + 'box-shadow:' + (isCur ? '0 14px 36px rgba(0,0,0,.55),0 0 28px ' + {acc_j} + '44' : '0 8px 22px rgba(0,0,0,.38)') + ';'
        + 'opacity:' + (seen ? '1' : '0.52') + ';transform:scale(' + (isCur ? '1.03' : '1.0') + ');';
      var badge = document.createElement('span');
      badge.style.cssText = 'min-width:42px;height:42px;border-radius:12px;display:inline-flex;align-items:center;justify-content:center;font:900 18px Inter,sans-serif;background:' + (isCur ? {acc_j} : (seen ? {sec_j} + '33' : 'rgba(30,41,59,.9)')) + ';color:' + (isCur ? '#050811' : '#e2e8f0') + ';';
      badge.textContent = String(i + 1).padStart(2, '0');
      var txt = document.createElement('span');
      txt.style.cssText = 'flex:1;line-height:1.25;word-break:break-word;';
      txt.textContent = l;
      var st = document.createElement('span');
      st.style.cssText = 'font:800 clamp(11px,1.8vw,16px) Inter,sans-serif;letter-spacing:1.2px;color:' + (isCur ? {acc_j} : (seen ? '#34d399' : '#64748b')) + ';';
      st.textContent = isCur ? 'ACTIVE' : (seen ? 'DONE' : 'NEXT');
      d.appendChild(badge); d.appendChild(txt); d.appendChild(st);
      list.appendChild(d);
    }});
  }};
}})();"""

    if key == "litegraph":
        return f"""(function(){{
  var graph, gcanvas, nodes = [], labels = {blocks_j};
  window.__npLitegraphSetup = function(host, w, h) {{
    host.innerHTML = '';
    var cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;background:transparent;';
    host.appendChild(cv);
    graph = new LiteGraph.LGraph();
    gcanvas = new LiteGraph.LGraphCanvas(cv, graph);
    gcanvas.clear_background = true;
    gcanvas.background_image = null;
    gcanvas.background_color = '#050811';
    gcanvas.render_canvas_border = false;
    gcanvas.show_info = false;
    gcanvas.render_shadows = true;
    gcanvas.links_render_mode = LiteGraph.SPLINE_LINK || 2;
    gcanvas.default_link_color = {sec_j};
    gcanvas.title_text_font = 'bold ' + Math.max(15, Math.round(w * 0.032)) + 'px Inter,sans-serif';
    gcanvas.node_title_color = '#f8fafc';
    gcanvas.onDrawBackground = function(ctx) {{
      ctx.fillStyle = '#050811';
      ctx.fillRect(0, 0, w, h);
      var g = ctx.createRadialGradient(w * 0.5, h * 0.45, w * 0.04, w * 0.5, h * 0.45, w * 0.52);
      g.addColorStop(0, {acc_j} + '16');
      g.addColorStop(1, '#050811');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
      // Clean glowing Bezier flow conduits between staggered nodes (since basic/const has no input slot)
      for (var ci = 0; ci < nodes.length - 1; ci++) {{
        var a = nodes[ci], b = nodes[ci + 1];
        var x1 = a.pos[0] + a.size[0] * 0.5, y1 = a.pos[1] + a.size[1] + 4;
        var x2 = b.pos[0] + b.size[0] * 0.5, y2 = b.pos[1] - 34;
        var ym = (y1 + y2) * 0.5;
        ctx.save();
        ctx.strokeStyle = ci < 2 ? {sec_j} : {acc_j};
        ctx.lineWidth = 3;
        ctx.globalAlpha = 0.82;
        ctx.shadowColor = ctx.strokeStyle;
        ctx.shadowBlur = 12;
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.bezierCurveTo(x1, ym, x2, ym, x2, y2);
        ctx.stroke();
        ctx.fillStyle = ctx.strokeStyle;
        ctx.beginPath();
        ctx.moveTo(x2, y2 + 4);
        ctx.lineTo(x2 - 7, y2 - 8);
        ctx.lineTo(x2 + 7, y2 - 8);
        ctx.closePath();
        ctx.fill();
        ctx.restore();
      }}
    }};
    nodes = [];
    var nw = Math.round(w * 0.62), nh = Math.max(54, Math.round(h * 0.062));
    var gap = Math.max(128, Math.round(h * 0.152));
    var y0 = Math.round(h * 0.25);
    labels.slice(0, 4).forEach(function(l, i){{
      var n = LiteGraph.createNode('basic/const') || new LiteGraph.LGraphNode(l);
      n.title = '0' + (i + 1) + ' · ' + l;
      n.pos = [Math.round((w - nw) * 0.5 + (i % 2 === 0 ? -w * 0.05 : w * 0.05)), y0 + i * gap];
      n.size = [nw, nh];
      n.color = '#0f172a';
      n.bgcolor = '#0b1222';
      graph.add(n); nodes.push(n);
      if (i > 0) try {{ nodes[i - 1].connect(0, n, 0); }} catch(e) {{}}
    }});
    window.__npLitegraph(0.5);
  }};
  window.__npLitegraph = function(p) {{
    if (!gcanvas) return;
    var act = Math.min(nodes.length - 1, Math.floor(p * nodes.length));
    nodes.forEach(function(n, i){{
      n.color = i === act ? {acc_j} : (i < act ? {sec_j} : '#1e293b');
      n.bgcolor = i <= act ? '#0f172a' : '#090f1d';
      n.boxcolor = i === act ? '#f8fafc' : (i < act ? {sec_j} : '#475569');
    }});
    gcanvas.draw(true, true);
  }};
}})();"""

    if key == "regl":
        return f"""(function(){{
  var regl, drawFn;
  window.__npReglSetup = function(host, w, h) {{
    host.innerHTML = '';
    regl = createREGL({{ container: host, attributes: {{ alpha: true, antialias: true }} }});
    drawFn = regl({{
      frag: 'precision mediump float;varying vec2 vUv;uniform float u_progress;void main(){{float r=length(vUv-0.5);float ring=smoothstep(0.05,0.0,abs(r-(0.12+0.3*u_progress)));vec3 col=mix(vec3(0.02,0.04,0.09),vec3(0.22,0.74,0.97),ring+0.25*(1.0-r));col+=vec3(0.66,0.33,0.97)*0.4*smoothstep(0.45,0.0,r);gl_FragColor=vec4(col,0.72);}}',
      vert: 'precision mediump float;attribute vec2 position;varying vec2 vUv;void main(){{vUv=0.5*position+0.5;gl_Position=vec4(position,0.0,1.0);}}',
      attributes: {{ position: [[-1,-1],[3,-1],[-1,3]] }},
      uniforms: {{ u_progress: regl.prop('p') }},
      count: 3
    }});
  }};
  window.__npRegl = function(p) {{
    if (!regl || !drawFn) return;
    regl.clear({{ color: [0, 0, 0, 0] }});
    drawFn({{ p: p }});
  }};
}})();"""

    return f"window.__np{ENGINE_SPECS.get(key, {}).get('name', key.title())}Setup=function(){{}};window.__np{ENGINE_SPECS.get(key, {}).get('name', key.title())}=function(){{}};"


def _parse_json_dict(raw: str) -> Optional[Dict[str, Any]]:
    txt = str(raw or "").strip()
    if not txt:
        return None
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.IGNORECASE | re.DOTALL).strip()
    start = txt.find("{")
    end = txt.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        obj = json.loads(txt[start : end + 1])
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


_ENGINE_RUNTIME_HINTS: Dict[str, str] = {
    "mermaid": "Call mermaid.initialize({startOnLoad:false,theme:'dark',themeVariables:{fontSize:'22px',primaryColor:'#0f172a',primaryTextColor:'#f8fafc',lineColor:'#38bdf8'},flowchart:{htmlLabels:false,curve:'basis'}}); render SVG via async mermaid.render('np-mmd-1', def) inside try/catch — AND ALWAYS paint a crisp synchronous inline SVG/DOM node fallback BEFORE await so frame 0 is NEVER blank! Always use document.createElementNS (NEVER el.createElementNS).",
    "echarts": "Mount echarts.init(el) inside host (left:4%,right:4%,top:6%,height:82%), MUST set animation:false in setOption, dark transparent background, dynamic yAxis.max (NEVER hardcode 110), BIG crisp white axis & data labels (fontSize:16+), update via chart.setOption() inside __npEcharts(p).",
    "d3": "Use d3.select(host).append('svg').attr('viewBox','0 0 '+w+' '+h) with bold, full-width topic-specific geometry (scales, paths, arcs, nodes, or animated chart), dark high-contrast palette, BIG legible text (>=16px at w=540), update attributes deterministically from p.",
    "chartjs": "Create <canvas> inside host, new Chart(ctx,{type:..., options:{animation:false, responsive:false}}) with dynamic max scale, update dataset values deterministically from p.",
    "plotly": "Use Plotly.react(div, traces, layout, {displayModeBar:false}) with paper_bgcolor:'rgba(0,0,0,0)', plot_bgcolor:'rgba(0,0,0,0)', font:{color:'#f8fafc'}, dynamic yaxis range.",
    "oplot": "Render Plot.plot({...}) inside host div (clear innerHTML on redraw) with transparent background and '#f8fafc' foreground.",
    "tremor": "Use NPTremor.h / Card / Title / Metric / ProgressBar / BarList mounted via NPTremor.mount(box,w,h,el), dark obsidian card borders, update via tr.rerender(makeEl(p)).",
    "magicui": "Use NPMagicUI.h / Meteors / AnimatedGradientText / NumberTicker / ShimmerButton mounted via NPMagicUI.mount(host,w,h,el), bespoke visual layout for this exact scene.",
    "three": "Use THREE.WebGLRenderer({alpha:true,antialias:true}), camera.position.z=11.8 (keep ALL 3D objects inside vertical 9:16 frustum!), 3-point neon lighting, update rotations/positions from p.",
    "babylon": "Use BABYLON.Engine/Scene with clearColor=(0,0,0,0), crisp beveled meshes/lights, deterministic camera & mesh transforms from p.",
    "glsl": "Build a vivid luminous NPShader.create(host,w,h,fragSrc) backdrop PLUS crisp, bold, high-contrast frosted-glass foreground HTML/CSS matte concept cards/KPI bars directly executing DIRECTOR_CUT, vertically centered (display:flex; flex-direction:column; justify-content:center; gap:14px; background:transparent; height:100%; — NEVER an opaque/empty full-height slab!).",
    "hljs": "Build a bespoke dark macOS IDE/SQL/diff/inspector UI displaying the scene's REAL code_line/snippet, highlight lines via hljs.highlightElement(codeEl), active-line sweep driven by p, responsive clamp() typography.",
    "typed": "Build a bespoke macOS terminal / live log / prompt runner revealing headline, real command/code_line, and step outputs progressively from p with blinking cursor (no Typed loop timers!).",
    "litegraph": "Use LiteGraph.LGraph + LGraphCanvas sized to EXACT (w, h) passed into Setup (do NOT multiply coordinates by 2 or zoom out!). Set clear_background=true, background_color='rgba(0,0,0,0)', show_info=false, render_canvas_border=false, custom onDrawBackground with transparent fill + glowing Bezier flow conduits. Place 3-4 BIG nodes (width=Math.round(w*0.58), height=Math.max(54,Math.round(h*0.10)), title_text_font='bold 16px Inter,sans-serif') centered vertically across y=h*0.08..h*0.84. NEVER call ds.scale<0.9 or paint solid opaque #050811 over the canvas!",
    "vis": "Use new vis.Network(div, {nodes, edges}, options) with crisp vertically stacked box nodes (NO cramped flex boxes!), shape:'box', margin:16, font:{size:24, color:'#f8fafc', face:'Inter,sans-serif'}, widthConstraint:{minimum:200, maximum:420}, explicit x/y vertical positions spanning y=-h*0.32..+h*0.32 OR hierarchical direction:'UD', plus network.fit({animation:false}). NEVER render tiny 'Dat a' clipped text or empty middle canvas!",
    "simpleicons": "Read window.SIMPLE_ICONS[slug] ({t,d,h}) to render real crisp SVG brand logos using <svg viewBox='0 0 24 24' width='52' height='52'><path fill='currentColor' d='...'/></svg> inside a bespoke scene layout (stack diagram, comparison, or checklist CTA) revealed progressively by p. Keep each icon + bright #f8fafc label + check badge TOGETHER inside the same card (never separate disconnected checkboxes into a bottom row!).",
    "skillicons": "Read window.SKILL_ICONS[key] inline SVG strings and ALWAYS wrap each inside <div style='width:68px;height:68px;overflow:hidden;flex-shrink:0'> with svg forced to width='100%' height='100%' (NEVER inject un-sized raw SVG!). Arrange in a bespoke 9:16 dark glass layout driven by p.",
    "autoanimate": "Build a crisp ByteByteGo-style progressive reveal layout (show ALL steps from frame 1: active step bright & scaled, past steps checked, upcoming steps softly dimmed) driven by p.",
}


def validate_engine_code(key: str, code: str, *, strict: bool = False) -> Tuple[bool, str]:
    """Validate deterministic JS engine code. In strict mode (AI authoring),
    also blocks infinite timers/external URLs and runs ``node --check`` when available."""
    txt = str(code or "").strip()
    min_len = 180 if strict else 40
    if len(txt) < min_len:
        return False, f"code too short ({len(txt)} chars < {min_len})"
    spec = ENGINE_SPECS.get(key)
    if not spec:
        return False, f"unknown engine key '{key}'"
    name = spec["name"]
    if key == "canvas":
        if "__npCanvas" not in txt:
            return False, "missing window.__npCanvas hook"
    else:
        has_setup = f"__np{name}Setup" in txt
        has_draw = (f"__np{name}(" in txt or f"__np{name} =" in txt or f"__np{name}=" in txt)
        if strict and not (has_setup and has_draw):
            return False, f"missing __np{name}Setup and/or __np{name} hook"
        if not strict and not (has_setup or has_draw):
            return False, f"missing __np{name}Setup/__np{name} hook"
    if strict and key == "glsl":
        if len(txt) < 900 or ("createElement" not in txt and "innerHTML" not in txt):
            return False, "glsl must include bold foreground HTML/CSS cards or diagram alongside ambient shader (>=900 chars)"
    if strict:
        if re.search(r"(?<!document)\.createElementNS\s*\(", txt):
            return False, "invalid createElementNS call — always use document.createElementNS('http://www.w3.org/2000/svg', tag)"
        forbidden = (
            (r"\brequestAnimationFrame\s*\(", "requestAnimationFrame is forbidden (use progress p)"),
            (r"\bsetInterval\s*\(", "setInterval is forbidden"),
            (r"\bsetTimeout\s*\(", "setTimeout is forbidden"),
            (r"\bDate\.now\s*\(", "Date.now is forbidden (must be deterministic)"),
            (r"\bperformance\.now\s*\(", "performance.now is forbidden"),
            (r"\bfetch\s*\(", "fetch() is forbidden (no network)"),
            (r"\bXMLHttpRequest\b", "XMLHttpRequest is forbidden"),
            (r"<\s*script\b", "<script> tag is forbidden inside JS code"),
            (r"\bdocument\.write\s*\(", "document.write is forbidden"),
            (r"<\s*h1\b|createElement\(\s*['\"]h1['\"]\s*\)", "Do NOT render <h1> duplicate headline (outer studio frame already draws scene title)"),
            (r"<\s*img\b|createElement\(\s*['\"]img['\"]\s*\)|data:image/|new\s+Image\s*\(", "NO static raster images allowed inside video scenes (use pure HTML/CSS/SVG/Canvas/WebGL/3D)"),
        )
        for pat, msg in forbidden:
            if re.search(pat, txt):
                return False, msg
        sanitized_ns = re.sub(r"http://www\.w3\.org/[0-9a-zA-Z/\-_]+", "", txt)
        if re.search(r"https?://", sanitized_ns):
            return False, "external http(s) URL is forbidden"
        node_exe = shutil.which("node")
        if node_exe:
            tmp_path = ""
            try:
                with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
                    tf.write(txt)
                    tmp_path = tf.name
                proc = subprocess.run(
                    [node_exe, "--check", tmp_path],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=8,
                )
                if proc.returncode != 0:
                    err_line = ((proc.stderr or proc.stdout or "").strip().splitlines() or ["syntax error"])[0][:160]
                    return False, f"JS syntax error: {err_line}"
            except Exception:
                pass
            finally:
                if tmp_path:
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass
    return True, "ok"


def _looks_valid_engine_code(key: str, code: str) -> bool:
    return validate_engine_code(key, code, strict=False)[0]


def _sync_engine_fields_into_scene(scene: Dict[str, Any], engine_key: str, code: str, source: str, error: str = "") -> None:
    vd = scene.setdefault("visual_data", {})
    hcd = scene.setdefault("html_card_data", {})
    clean = str(code or "").strip()
    vd[engine_key] = clean
    hcd[engine_key] = clean
    vd[f"ai_authored_{engine_key}"] = bool(clean)
    hcd[f"ai_authored_{engine_key}"] = bool(clean)
    vd[f"engine_source_{engine_key}"] = source if clean else ""
    hcd[f"engine_source_{engine_key}"] = source if clean else ""
    if error:
        vd[f"engine_author_error_{engine_key}"] = str(error)[:220]
        hcd[f"engine_author_error_{engine_key}"] = str(error)[:220]
    else:
        vd.pop(f"engine_author_error_{engine_key}", None)
        hcd.pop(f"engine_author_error_{engine_key}", None)


def author_scene_engines_batch(
    scene: Dict[str, Any],
    topic: str,
    engine_keys: Sequence[str],
    llm_complete_fn: Callable[..., str],
    idx: int = 0,
    allow_local_fallback: bool = True,
    strict_validation: bool = False,
    stage_tag: str = "",
) -> Dict[str, str]:
    """Ask the AI provider chain to write BESPOKE, deterministic code for `engine_keys`
    for ONE scene (retrying once on validation/syntax error), returning {engine_key: source_tag}."""
    ctx = _scene_ctx(scene, topic, idx)
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    director_cut = " ".join(str(vd.get("director_cut") or vd.get("semantic_visual_brief") or "").split())[:360]
    code_line = " ".join(str(vd.get("code_line") or "").split())[:180]
    keys = [k for k in engine_keys if k in ENGINE_SPECS]
    if not keys:
        return {}
    specs_txt = "\n".join(
        f'- "{k}": {ENGINE_SPECS[k]["contract"]}'
        + (f"\n  RUNTIME GUIDE: {_ENGINE_RUNTIME_HINTS[k]}" if k in _ENGINE_RUNTIME_HINTS else "")
        for k in keys
    )

    def _build_prompt(retry_note: str = "") -> str:
        return (
            "You are a world-class Motion Graphics Director & Creative Frontend Engineer crafting "
            "a UNIQUE, bespoke 9:16 vertical tech explainer visual for NanoPro.\n"
            f"TOPIC: {topic}\n"
            f"SCENE {idx+1} ({ctx['role']}): {ctx['title']}\n"
            f"SUBTITLE: {ctx['subtitle']}\n"
            f"NARRATION: {ctx['narr']}\n"
            + (f"DIRECTOR CUT (EXECUTE THIS VISUAL STORY EXACTLY): {director_cut}\n" if director_cut else "")
            + f"KEY LABELS: {json.dumps(ctx['blocks'], ensure_ascii=False)}\n"
            + (f"REAL CODE LINE ({ctx['code_fname']} / {ctx['code_lang']}): {code_line}\n" if code_line else "")
            + (f"NUMERIC METRICS: {json.dumps(ctx['metrics'], ensure_ascii=False)}\n" if vd.get("metrics") else "")
            + f"BRAND ICONS AVAILABLE: {json.dumps(ctx['si_slugs'][:6])}\n"
            + f"THEME COLORS: primary={ctx['accent']}, secondary={ctx['secondary']}, highlight={ctx['accent3']}\n"
            + (f"DYNAMIC EMOTIONAL MOOD: {vd['mood_profile'].get('name')} (energy={vd['mood_profile'].get('energy')}, weight={vd['mood_profile'].get('font_weight')})\n" if isinstance(vd.get("mood_profile"), Mapping) else "")
            + (f"MOTION CHOREOGRAPHY CURVE: {vd['motion_curve'].get('name')} ({vd['motion_curve'].get('bezier')}, stagger={vd['motion_curve'].get('stagger')}) — use window.__npEase(k) for progress curves!\n" if isinstance(vd.get("motion_curve"), Mapping) else "")
            + (f"CODE DIFF ANIMATOR (MANDATORY!): BEFORE (red buggy, p<0.45): `{vd['code_diff'].get('before')}` -> AFTER (emerald fixed, p>=0.45): `{vd['code_diff'].get('after')}` ({vd['code_diff'].get('reason')}). Morph smoothly from red buggy code into emerald safe code as p goes 0..1!\n" if isinstance(vd.get("code_diff"), Mapping) and vd["code_diff"].get("before") and vd["code_diff"].get("after") else "")
            + (f"WORD-TRIGGERED PULSE KEYWORDS: {json.dumps([t.get('word') for t in (vd.get('word_triggers') or [])[:5]])} — include these EXACT labels in cards/code so window.__npWordPulse(p) pulses them on the spoken millisecond!\n" if vd.get("word_triggers") else "")
            + (
                f"MANDATORY VISUAL TOPOLOGY (UNIQUE FOR THIS SCENE!): {vd['visual_plan'].get('topology')} — {vd['visual_plan'].get('topology_spec')}\n"
                f"MOTION STYLE: {vd['visual_plan'].get('motion_style')} | ENTRY TRANSITION: {vd['visual_plan'].get('entry_transition')} | EFFECT: {vd['visual_plan'].get('visual_effect')}\n"
                f"VECTOR OBJECTS & ICONS TO INCLUDE (PURE INLINE SVG / SIMPLE_ICONS / SKILL_ICONS — ZERO <img>!): {json.dumps(vd['visual_plan'].get('svg_objects') or [])}\n"
                "ANTI-DUPLICATE & ALIGNMENT CONTRACT (CRITICAL!):\n"
                "  - NEVER repeat the same node label, card text, or metric twice inside a scene!\n"
                "  - Keep the outer host wrapper background TRANSPARENT (NEVER `#000`/`#050811` opaque full-band box!) so NanoPro's obsidian ambient glow + dot grid shine seamlessly without rectangular seams!\n"
                "  - Center the primary visual VERTICALLY inside `(w, h)` (`display:flex; flex-direction:column; justify-content:center; gap:14px; height:100%;`) — `(w, h)` ALREADY represents the exact safe content band below the title and above karaoke captions!\n"
                "  - NEVER draw a giant `height:100%` empty bordered box with 1 item floating at the top! Always use `height:auto; align-self:center;` and fill `metric_dashboard` with 1 hero KPI + 3-4 filled horizontal comparison bars + summary pills.\n"
                "  - For full-bleed shader/canvas engines (`glsl`, `webgpu`, `regl`, `three`, `babylon`, `particles`, `p5`), paint a vivid luminous animated shader/scene on the canvas and layer compact translucent frosted glass cards centered vertically (`margin:auto; height:auto;`, NEVER an opaque/empty full-height slab!).\n"
                "  - Keep ALL cards and text BRIGHT & readable (`opacity >= 0.72` on inactive/before-diff items, `opacity: 1` on active items, bright `#e2e8f0`/`#f8fafc` text — NEVER dark `#475569`/`#64748b` grey-on-dark or dim barely-visible cards!).\n"
                "  - Pair every icon + label + status check INSIDE its own card row/tile (NEVER detach checkboxes/badges into a floating separate row!). Every node in a flow MUST connect via visible SVG arrow/connector lines.\n"
                "  - ALWAYS set explicit `width='36' height='36'` (or `48` on brand cards) on inline `<svg>` icons (shields, DB cylinders, locks, bolts) so they stay crisp and NEVER blow up to fill the screen!\n"
                "  - Use REAL CSS Flexbox or CSS Grid (`display:flex`/`display:grid`, `gap:14px..22px`, `align-items:center`, `min-width:0`, `box-sizing:border-box`, `overflow:hidden`) — NEVER manually stack overlapping `position:absolute` sibling boxes!\n"
                "  - Every box MUST have crisp balanced padding, aligned left/center edges, and generous whitespace — ZERO clipping, ZERO crowding, ZERO collision!\n"
                "  - Include at least 1 real brand icon (`window.SIMPLE_ICONS[slug]`) OR crisp inline `<svg>` tech object matching the scene concept!\n"
                if isinstance(vd.get("visual_plan"), Mapping) else ""
            )
            + "SVG DRAW-ON HINT: For flow/architecture/pipeline/security diagrams, draw inline <svg> connector paths and call window.__npDrawPath(pathEl, p, startP, endP) for silky stroke-dashoffset draw-on!\n"
            "LAYOUT & QUALITY RULES (CRITICAL):\n"
            "1. Design a BESPOKE visual composition that uniquely explains THIS scene — NEVER emit a generic 4-box template!\n"
            "2. DO NOT render the scene title/headline or any <h1> again — NanoPro's outer frame ALREADY renders the glowing scene title above the host! Focus 100% on rich diagrams, code, charts, cards, icons, metrics, and motion.\n"
            "3. Safe zone: The `(w, h)` passed to Setup ALREADY sits cleanly below the title and above karaoke captions with left/right margins! Fill `(w, h)` harmoniously with vertically centered flex/grid layout (`justify-content:center; height:100%; background:transparent;`) — ZERO top crowding, ZERO blank bottom half, ZERO edge clipping!\n"
            "4. Transparent/obsidian dark background (NEVER solid white!), crisp #f8fafc text, ZERO overlapping labels.\n"
            "5. MOBILE 9:16 BIG TYPOGRAPHY (CRITICAL — TRUE `w` IS ~1015px, `h` IS ~1171px, preview scales 0.5x!): Scale ALL sizes proportionally to `w` so text reads BIG & crisp on a phone: hero KPI `Math.round(w*0.092)+'px'` (~92px), card titles `Math.round(w*0.033)+'px'` (~33px), body/code/labels `Math.round(w*0.025)+'px'` (~25px) — NEVER hardcode tiny 12px–16px CSS fonts! Use `height:auto` compact cards centered with `gap:Math.round(w*0.02)+'px'`.\n"
            "6. Wrap JS in (function(){ ... })();. In window.__np<Name>Setup(host, w, h), start with `if (!host) return;`, clear host.innerHTML='', save `var _host=host;` if needed later, build everything, AND call window.__np<Name>(0.55) so frame 0 is immediately rich. NEVER reference `host` outside Setup!\n"
            "7. Deterministic ONLY: drive ALL animations/reveals from progress p in [0..1]. NO requestAnimationFrame, NO setTimeout, NO setInterval, NO Date.now, NO fetch, NO external URLs, NO <script> tags.\n"
            "8. Return STRICT JSON ONLY: {\"engines\": {\"<key>\": \"<self-contained JS code>\"}}\n"
            "REQUIRED ENGINES:\n"
            f"{specs_txt}\n"
            + (f"FIX PREVIOUS VALIDATION ERROR: {retry_note}\n" if retry_note else "")
            + "Output STRICT valid JSON only."
        )

    outcomes: Dict[str, str] = {}
    returned: Dict[str, str] = {}
    errors: Dict[str, str] = {}
    max_attempts = 2 if strict_validation else 1
    retry_msg = ""

    def _extract_engine_code(obj: Dict[str, Any], k: str, multi: bool) -> str:
        eng_map = (obj.get("engines") if isinstance(obj.get("engines"), dict) else obj) or {}
        val = str(eng_map.get(k) or "").strip()
        if not val and not multi and isinstance(eng_map, dict):
            for _alt in ("code", "js", "script"):
                _cand = str(eng_map.get(_alt) or "").strip()
                if _cand:
                    return _cand
        return val

    def _call_llm_validated(prompt_txt: str, temp: float, pending_keys: Sequence[str], strong: bool) -> str:
        def _resp_ok(raw_txt: str) -> bool:
            parsed = _parse_json_dict(raw_txt)
            if not isinstance(parsed, dict):
                return False
            for pk in pending_keys:
                cand_v = _extract_engine_code(parsed, pk, len(keys) > 1)
                if not validate_engine_code(pk, cand_v, strict=strict_validation)[0]:
                    return False
            return True

        try:
            return llm_complete_fn(prompt_txt, temperature=temp, validator=_resp_ok, prefer_strong=strong)
        except TypeError:
            return llm_complete_fn(prompt_txt, temperature=temp)

    for attempt in range(max_attempts):
        pending = [k for k in keys if k not in returned]
        if not pending:
            break
        try:
            try:
                from core.ai_prompt_log import clear_prompt_stage, set_prompt_stage
                _stg = stage_tag or f"engine_author:S{idx+1}[{','.join(pending)}]"
                if attempt >= 1:
                    _stg += f":retry{attempt}"
                set_prompt_stage(_stg, {"scene": idx + 1, "engines": list(pending), "attempt": attempt + 1})
            except Exception:
                clear_prompt_stage = None
            raw = _call_llm_validated(_build_prompt(retry_msg), 0.35 if attempt == 0 else 0.15, pending, strong=(attempt >= 1))
            if clear_prompt_stage:
                clear_prompt_stage()
            obj = _parse_json_dict(raw)
            if not isinstance(obj, dict):
                retry_msg = "Response was not valid JSON object with 'engines' map."
                for k in pending:
                    errors[k] = retry_msg
                continue
            attempt_errs: List[str] = []
            for k in pending:
                val = _extract_engine_code(obj, k, len(keys) > 1)
                ok, reason = validate_engine_code(k, val, strict=strict_validation)
                if ok:
                    returned[k] = val
                    errors.pop(k, None)
                else:
                    errors[k] = reason
                    attempt_errs.append(f"{k}: {reason}")
            retry_msg = "; ".join(attempt_errs)[:260]
        except Exception as exc:
            retry_msg = f"LLM call failed: {str(exc)[:180]}"
            for k in pending:
                errors[k] = retry_msg

    for k in keys:
        if k in returned:
            _sync_engine_fields_into_scene(scene, k, returned[k], "ai", "")
            outcomes[k] = "ai"
        elif allow_local_fallback:
            local_code = generate_local_engine_code(k, scene, topic, idx)
            _sync_engine_fields_into_scene(scene, k, local_code, "local_adapter", errors.get(k, "AI omitted engine"))
            outcomes[k] = "local_adapter"
        else:
            vd_err = scene.setdefault("visual_data", {})
            hcd_err = scene.setdefault("html_card_data", {})
            vd_err[f"engine_author_error_{k}"] = str(errors.get(k) or "AI failed validation")[:220]
            hcd_err[f"engine_author_error_{k}"] = str(errors.get(k) or "AI failed validation")[:220]
            outcomes[k] = "failed"
    return outcomes


def author_active_engines_for_timeline(
    scenes: List[Dict[str, Any]],
    topic: str,
    llm_complete_fn: Optional[Callable[..., str]] = None,
    *,
    notes: str = "",
    settings_ctx: Optional[Mapping[str, Any]] = None,
    blender_available: bool = False,
    blender_mode: str = "balanced",
    overwrite_ai: bool = False,
    allow_local_fallback: bool = True,
    allow_engine_escalation: bool = True,
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """Route-First Step 2: For every scene's ALREADY-ROUTED exact final engine
    (``blender_py`` or ``active_engines[0]``), author fresh AI code directly tailored
    to ``director_cut`` — running concurrently across up to 4 worker threads for speed,
    escalating across providers AND alternate high-craft engines if a niche engine fails.

    When ``blender_mode == "full"`` and ``blender_available``, scenes stay strictly on
    Blender 5.3 EEVEE (3-attempt AI ``bpy`` escalation instead of downgrading to 2D JS).
    When ``allow_local_fallback=False`` (strict 100% AI mode), raises ``RuntimeError``
    if any scene still cannot obtain valid AI-authored (or user-edited) code.
    """
    _bmode = str(blender_mode or "balanced").strip().lower()
    _keep_blender_only = bool(blender_available and _bmode == "full")
    ai_count = 0
    fallback_count = 0
    user_count = 0
    failed_scenes: List[str] = []
    per_scene: List[Optional[Dict[str, Any]]] = [None] * len(scenes)
    n = len(scenes)
    lock = threading.Lock()
    done_count = [0]
    _ESC_POOL: Tuple[str, ...] = ("autoanimate", "rough", "hljs", "typed", "magicui", "d3")

    def _work(idx: int, sc: Dict[str, Any]) -> Tuple[int, str, str]:
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        act = list(hcd.get("active_engines") or vd.get("active_engines") or [])
        use_bl = bool(blender_available and (hcd.get("use_blender_3d") or vd.get("use_blender_3d") or sc.get("use_blender_3d") or ("blender_py" in act)))
        ek = "blender_py" if use_bl else (str(act[0]).lower() if act else "glsl")
        if ek != "blender_py" and ek not in ENGINE_SPECS:
            ek = "glsl"
        cur_src = str(hcd.get(f"engine_source_{ek}") or vd.get(f"engine_source_{ek}") or "").strip().lower()
        cur_code = str(hcd.get(ek) or vd.get(ek) or "").strip()

        if cur_src == "user" and cur_code:
            final_src = "user"
        elif cur_src in {"ai", "ai_directed_3d"} and cur_code and not overwrite_ai:
            final_src = cur_src
        elif llm_complete_fn is None:
            if allow_local_fallback:
                if ek == "blender_py":
                    from core.blender_engine import generate_local_blender_script
                    _sync_engine_fields_into_scene(sc, "blender_py", generate_local_blender_script(sc, topic, idx), "local_adapter", "No live AI provider configured")
                else:
                    _sync_engine_fields_into_scene(sc, ek, generate_local_engine_code(ek, sc, topic, idx), "local_adapter", "No live AI provider configured")
                final_src = "local_adapter"
            else:
                final_src = "failed"
        elif ek == "blender_py":
            from core.blender_engine import author_blender_script
            sc_ctx = dict(settings_ctx or {})
            dc = str(vd.get("director_cut") or "").strip()
            if dc:
                sc_ctx["director_cut"] = dc[:320]
            sc_ctx["blender_layout"] = str(sc.get("blender_layout") or vd.get("blender_layout") or "")
            sc_ctx["blender_camera"] = str(sc.get("blender_camera") or vd.get("blender_camera") or "")
            _, final_src = author_blender_script(
                sc, topic, notes=notes, settings_ctx=sc_ctx,
                llm_complete_fn=llm_complete_fn, idx=idx,
                allow_local_fallback=(allow_local_fallback and (_keep_blender_only or not allow_engine_escalation)),
            )
            if final_src not in {"ai", "ai_directed_3d"} and _keep_blender_only:
                if allow_local_fallback:
                    from core.blender_engine import generate_local_blender_script
                    _sync_engine_fields_into_scene(sc, "blender_py", generate_local_blender_script(sc, topic, idx), "local_adapter", str(vd.get("engine_author_error_blender_py") or "Blender AI authoring failed"))
                    final_src = "local_adapter"
                else:
                    final_src = "failed"
            elif final_src not in {"ai", "ai_directed_3d"} and allow_engine_escalation:
                alt_ek = _ESC_POOL[idx % len(_ESC_POOL)]
                alt_res = author_scene_engines_batch(
                    sc, topic, [alt_ek], llm_complete_fn, idx=idx,
                    allow_local_fallback=False, strict_validation=True,
                )
                if alt_res.get(alt_ek) == "ai":
                    ek = alt_ek
                    final_src = "ai"
                    vd["active_engines"] = [alt_ek]
                    hcd["active_engines"] = [alt_ek]
                    vd["use_blender_3d"] = False
                    hcd["use_blender_3d"] = False
                    sc["use_blender_3d"] = False
                elif allow_local_fallback:
                    from core.blender_engine import generate_local_blender_script
                    _sync_engine_fields_into_scene(sc, "blender_py", generate_local_blender_script(sc, topic, idx), "local_adapter", str(vd.get("engine_author_error_blender_py") or "Blender AI authoring failed"))
                    final_src = "local_adapter"
                else:
                    final_src = "failed"
        else:
            res = author_scene_engines_batch(
                sc, topic, [ek], llm_complete_fn, idx=idx,
                allow_local_fallback=False, strict_validation=True,
            )
            final_src = res.get(ek, "failed")
            if final_src != "ai" and allow_engine_escalation:
                # Escalate across up to 2 high-craft engines so a niche engine never forces a template!
                alt_candidates = [a for a in _ESC_POOL[idx % len(_ESC_POOL):] + _ESC_POOL[:idx % len(_ESC_POOL)] if a != ek][:2]
                for alt_ek in alt_candidates:
                    alt_res = author_scene_engines_batch(
                        sc, topic, [alt_ek], llm_complete_fn, idx=idx,
                        allow_local_fallback=False, strict_validation=True,
                    )
                    if alt_res.get(alt_ek) == "ai":
                        ek = alt_ek
                        final_src = "ai"
                        vd["active_engines"] = [alt_ek]
                        hcd["active_engines"] = [alt_ek]
                        break
            if final_src != "ai":
                if allow_local_fallback:
                    reason = str(hcd.get(f"engine_author_error_{ek}") or vd.get(f"engine_author_error_{ek}") or "All AI providers failed validation")
                    _sync_engine_fields_into_scene(sc, ek, generate_local_engine_code(ek, sc, topic, idx), "local_adapter", reason)
                    final_src = "local_adapter"
                else:
                    final_src = "failed"

        with lock:
            done_count[0] += 1
            if progress_cb:
                badge = "AI-Authored" if final_src == "ai" else ("User Edited" if final_src == "user" else ("Failed" if final_src == "failed" else "Template Fallback"))
                progress_cb(done_count[0], n, f"Scene {idx+1}/{n} · {ek} → {badge}")
        return idx, ek, final_src

    workers = 1 if (llm_complete_fn is None or n <= 1) else min(4, n)
    if workers == 1:
        results = [_work(idx, sc) for idx, sc in enumerate(scenes)]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_work, idx, sc) for idx, sc in enumerate(scenes)]
            results = [f.result() for f in concurrent.futures.as_completed(futs)]

    for idx, ek, final_src in sorted(results, key=lambda t: t[0]):
        if final_src in {"ai", "ai_directed_3d"}:
            ai_count += 1
        elif final_src == "user":
            user_count += 1
        elif final_src == "failed":
            failed_scenes.append(f"S{idx+1}[{ek}]")
        else:
            fallback_count += 1
        per_scene[idx] = {"scene": idx + 1, "engine": ek, "source": final_src}

    if not allow_local_fallback and failed_scenes:
        raise RuntimeError(
            f"Strict 100% AI Visuals blocked template fallback on {len(failed_scenes)}/{n} scene(s): "
            + ", ".join(failed_scenes)
            + ". Retry AI authoring or disable 'Strict 100% AI Visuals' to allow template fallback."
        )

    return {
        "total": n,
        "ai_count": ai_count,
        "fallback_count": fallback_count,
        "user_count": user_count,
        "per_scene": [p for p in per_scene if p is not None],
    }


def enrich_scene_engines(
    scene: Dict[str, Any],
    topic: str,
    llm_complete_fn: Optional[Callable[..., str]] = None,
    idx: int = 0,
    target_keys: Optional[Sequence[str]] = None,
    batch_size: int = 5,
    allow_local_fallback: bool = True,
    overwrite_existing: bool = False,
) -> Dict[str, str]:
    """Populate `target_keys` (defaults to scene's recommended 3 engines) using
    AI batching first and topic-driven local adapters only for gaps."""
    vd = scene.setdefault("visual_data", {})
    hcd = scene.setdefault("html_card_data", {})
    keys = list(dict.fromkeys(target_keys or select_recommended_engines(scene, topic, idx, count=3)))
    missing: List[str] = []
    outcomes: Dict[str, str] = {}
    for k in keys:
        existing = str(hcd.get(k) or vd.get(k) or "").strip()
        if existing and not overwrite_existing:
            src = str(hcd.get(f"engine_source_{k}") or vd.get(f"engine_source_{k}") or "ai")
            _sync_engine_fields_into_scene(scene, k, existing, src)
            outcomes[k] = src
        else:
            missing.append(k)

    if missing:
        for start in range(0, len(missing), max(1, batch_size)):
            chunk = missing[start : start + max(1, batch_size)]
            if llm_complete_fn is not None:
                res = author_scene_engines_batch(
                    scene, topic, chunk, llm_complete_fn, idx=idx,
                    allow_local_fallback=allow_local_fallback,
                )
                outcomes.update(res)
            elif allow_local_fallback:
                for k in chunk:
                    _sync_engine_fields_into_scene(scene, k, generate_local_engine_code(k, scene, topic, idx), "local_adapter")
                    outcomes[k] = "local_adapter"

    # Keep active_engines concise (1-3 layers) so MP4 video stays crisp & readable.
    existing_active = hcd.get("active_engines") or vd.get("active_engines")
    if not existing_active:
        ai_keys = [k for k in ALL_ENGINE_KEYS if str(hcd.get(k) or vd.get(k) or "").strip()]
        preferred = [k for k in select_recommended_engines(scene, topic, idx, count=6) if k in ai_keys]
        chosen = (preferred or ai_keys)[:2]
        vd["active_engines"] = list(chosen)
        hcd["active_engines"] = list(chosen)
    return outcomes


def enrich_timeline_engines(
    scenes: List[Dict[str, Any]],
    topic: str,
    llm_complete_fn: Optional[Callable[..., str]] = None,
    mode: str = "required",
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """Enrich HTML 2.5D engines across a timeline.

    - ``mode == "required"``: ensure each scene has 2-3 rich topic-matched
      engines (AI-authored first; gap-filled cleanly with local adapters if AI
      omits them), and distribute distinct engines across scenes so the reel
      uses a wide variety of engines cleanly instead of repeating one trio.
    - ``mode == "all"``: populate ALL 45 engine keys on every scene (AI writes
      the scene's required batch; topic-adaptive local adapters fill the rest
      so every single tab has runnable code with zero blanks!).
    """
    summary = {"ai_count": 0, "local_count": 0, "scenes": len(scenes)}
    used_in_reel: List[str] = []
    for idx, scene in enumerate(scenes):
        vd = scene.setdefault("visual_data", {})
        hcd = scene.setdefault("html_card_data", {})
        already = [k for k in ALL_ENGINE_KEYS if str(hcd.get(k) or vd.get(k) or "").strip()]
        # Prefer topic-matched engines not yet heavily used in earlier scenes.
        pool = select_recommended_engines(scene, topic, idx, count=14)
        fresh = [k for k in pool if k not in used_in_reel]
        if len(fresh) < 3:
            # Rotate across the full 45-engine catalog to keep every scene distinct.
            offset = (idx * 4) % len(ALL_ENGINE_KEYS)
            rot = list(ALL_ENGINE_KEYS[offset:]) + list(ALL_ENGINE_KEYS[:offset])
            for k in rot:
                if k not in fresh and k not in used_in_reel:
                    fresh.append(k)
                if len(fresh) >= 6:
                    break
        req = (fresh or pool)[:3]
        used_in_reel.extend([k for k in req if k not in used_in_reel])
        if mode == "all":
            res = enrich_scene_engines(
                scene, topic, llm_complete_fn=llm_complete_fn, idx=idx,
                target_keys=[k for k in req if k not in already], batch_size=3,
                allow_local_fallback=True,
            )
            rem = [k for k in ALL_ENGINE_KEYS if not str(hcd.get(k) or vd.get(k) or "").strip()]
            res.update(enrich_scene_engines(
                scene, topic, llm_complete_fn=None, idx=idx,
                target_keys=rem, allow_local_fallback=True,
            ))
        else:
            targets = list(dict.fromkeys(already + req))[:4]
            res = enrich_scene_engines(
                scene, topic, llm_complete_fn=llm_complete_fn, idx=idx,
                target_keys=targets, batch_size=3, allow_local_fallback=True,
            )
            # Ensure active_engines matches the distinct scene trio (1-2 crisp layers).
            chosen_active = [k for k in targets if str(hcd.get(k) or "").strip()][:2]
            if chosen_active:
                vd["active_engines"] = chosen_active
                hcd["active_engines"] = chosen_active
        for v in res.values():
            if v == "ai":
                summary["ai_count"] += 1
            elif v == "local_adapter":
                summary["local_count"] += 1
        if progress_cb:
            progress_cb(idx + 1, len(scenes), f"Scene {idx+1}: {len([k for k in ALL_ENGINE_KEYS if str((scene.get('html_card_data') or {}).get(k) or '').strip()])}/45 engines ready")
    return summary


def scrub_3d_from_scenes(scenes: Sequence[Dict[str, Any]]) -> int:
    """Remove ALL stale Blender / 3D engine state from scenes when running 2D or 2.5D mode."""
    scrubbed = 0
    _THREE_D_ONLY = {"three", "babylon", "r3f", "zdog", "blender_py"}
    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        changed = False
        if sc.get("use_blender_3d") or vd.get("use_blender_3d") or hcd.get("use_blender_3d"):
            changed = True
        sc["use_blender_3d"] = False
        sc["host_blender_enabled"] = False
        vd["use_blender_3d"] = False
        hcd["use_blender_3d"] = False
        for k in ("blender_py", "ai_authored_blender_py", "engine_source_blender_py", "engine_author_error_blender_py", "blender_layout", "blender_camera"):
            r1 = sc.pop(k, None)
            r2 = vd.pop(k, None)
            r3 = hcd.pop(k, None)
            if r1 is not None or r2 is not None or r3 is not None:
                changed = True
        act = [str(e).lower() for e in (hcd.get("active_engines") or vd.get("active_engines") or []) if str(e).strip()]
        clean_act = [e for e in act if e not in _THREE_D_ONLY]
        if len(clean_act) != len(act):
            changed = True
            vd["active_engines"] = clean_act
            hcd["active_engines"] = clean_act
        if changed:
            scrubbed += 1
    return scrubbed


def apply_auto_mix_routing(
    scenes: List[Dict[str, Any]],
    topic: str = "",
    *,
    blender_available: bool = False,
    blender_mode: str = "balanced",
    max_blender_scenes: int = 2,
    variation_seed: int = 0,
    visual_dimension: str = "",
) -> Dict[str, Any]:
    """Assign every scene a DISTINCT, semantically accurate engine with strict numeric gating:
    - ``visual_dimension == "2d"``: ZERO Blender / Three / Babylon / R3F / Zdog / WebGL shaders.
    - ``visual_dimension == "2.5d"``: ZERO Blender / Three / Babylon / R3F / Zdog (pure crisp 2.5D UI/charts/diagrams).
    - ``visual_dimension == "3d"``: enables Blender 5.3 EEVEE per ``blender_mode`` (balanced/heavy/full).
    """
    import hashlib as _rhl
    _vdim = str(visual_dimension or ("3d" if blender_available and str(blender_mode or "").lower() not in {"", "off"} else "2.5d")).strip().lower()
    if _vdim not in {"2d", "2.5d", "3d"}:
        _vdim = "2.5d"
    _bmode = str(blender_mode or "balanced").strip().lower()
    if _vdim != "3d" or not blender_available or _bmode == "off":
        blender_available = False
        _bmode = "off"
        scrub_3d_from_scenes(scenes)
    elif _bmode not in {"balanced", "heavy", "full"}:
        _bmode = "balanced"
    _THREE_D_ENGINES = {"three", "babylon", "r3f", "zdog", "blender_py"}
    _SHADER_ENGINES = {"glsl", "webgpu", "regl"}
    _BLOCKED_ENGINES = (
        (_THREE_D_ENGINES | _SHADER_ENGINES) if _vdim == "2d"
        else (_THREE_D_ENGINES if _vdim == "2.5d" else set())
    )
    _CHART_ENGINES = {"echarts", "d3", "chartjs", "plotly", "tremor", "oplot"}
    _rot_seed = (int(_rhl.sha1(str(topic or "").encode("utf-8")).hexdigest()[:6], 16) + int(variation_seed or 0)) % 7
    blender_used = 0
    used_engines: List[str] = []
    used_2d_count = 0
    used_bl_combos: List[Tuple[str, str]] = []
    assignments: List[Dict[str, Any]] = []
    n = len(scenes)
    if _bmode == "full":
        eff_bl_cap = n
        max_2d_in_heavy = 0
    elif _bmode == "heavy":
        eff_bl_cap = max(1, n - 2) if n >= 4 else n
        max_2d_in_heavy = max(0, n - eff_bl_cap)
    else:
        eff_bl_cap = int(max_blender_scenes)
        max_2d_in_heavy = n

    def _has_real_metrics(sc_obj: Mapping[str, Any]) -> bool:
        _vd = sc_obj.get("visual_data") if isinstance(sc_obj.get("visual_data"), Mapping) else {}
        _ms = _vd.get("metrics") or _vd.get("bars") or []
        if not isinstance(_ms, list):
            return False
        good = 0
        for _m in _ms:
            if isinstance(_m, Mapping):
                try:
                    if float(_m.get("value") or 0) > 0:
                        good += 1
                except (TypeError, ValueError):
                    pass
        return good >= 2

    def _rotate(seq: Sequence[str]) -> List[str]:
        if not seq:
            return []
        off = _rot_seed % len(seq)
        return list(seq[off:]) + list(seq[:off])

    def _pick_unused(candidates: Sequence[str], fallback_pool: Sequence[str], allow_charts: bool = False) -> str:
        def _ok(k: str) -> bool:
            return (k not in _BLOCKED_ENGINES) and (allow_charts or (k not in _CHART_ENGINES))
        for ck in candidates:
            if ck not in used_engines and _ok(ck):
                return ck
        for ck in fallback_pool:
            if ck not in used_engines and _ok(ck):
                return ck
        for ck in candidates:
            if _ok(ck):
                return ck
        return "autoanimate" if _vdim == "2d" else "mermaid"

    _NON_CHART_FALLBACK = [k for k in ALL_ENGINE_KEYS if k not in _CHART_ENGINES and k not in _BLOCKED_ENGINES]
    for idx, sc in enumerate(scenes):
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        role = str(sc.get("role") or hcd.get("badge") or "content").strip().lower()
        title = str(hcd.get("title") or vd.get("title") or sc.get("title") or "").lower()
        narr = str(sc.get("narration") or "").lower()
        code_ln = str(vd.get("code_line") or "").strip()
        probe = f"{title} {narr}".strip().lower() or str(topic or "").lower()
        has_metrics = _has_real_metrics(sc)

        chosen: List[str] = []
        use_bl = False

        if blender_available and _bmode == "full":
            chosen = ["blender_py"]
            use_bl = True
            blender_used += 1
        elif idx == 0 or role == "hook":
            if blender_available and blender_used < eff_bl_cap:
                chosen = ["blender_py"]
                use_bl = True
                blender_used += 1
            else:
                chosen = [_pick_unused(_rotate(["glsl", "typed", "hljs", "magicui"]), _NON_CHART_FALLBACK, allow_charts=False)]
        elif _bmode == "heavy" and blender_available:
            _is_explicit_code = bool(code_ln or re.search(r"\b(sql|query|undrop|drop table|delete|select|python|code|script|yaml|kubectl|command)\b", probe))
            if has_metrics and used_2d_count < max_2d_in_heavy:
                chosen = [_pick_unused(_rotate(["echarts", "d3", "chartjs", "plotly", "tremor", "oplot"]), ALL_ENGINE_KEYS, allow_charts=True)]
                used_2d_count += 1
            elif _is_explicit_code and used_2d_count < max_2d_in_heavy:
                chosen = [_pick_unused(_rotate(["hljs", "typed"]), _NON_CHART_FALLBACK, allow_charts=False)]
                used_2d_count += 1
            elif blender_used < eff_bl_cap:
                chosen = ["blender_py"]
                use_bl = True
                blender_used += 1
            elif has_metrics:
                chosen = [_pick_unused(_rotate(["echarts", "d3", "chartjs", "plotly", "tremor", "oplot"]), ALL_ENGINE_KEYS, allow_charts=True)]
                used_2d_count += 1
            else:
                chosen = [_pick_unused(_rotate(["hljs", "typed", "simpleicons", "autoanimate"]), _NON_CHART_FALLBACK, allow_charts=False)]
                used_2d_count += 1
        elif idx == n - 1 or role in ("summary", "cta"):
            chosen = [_pick_unused(["simpleicons", "skillicons", "lucide", "glsl"], _NON_CHART_FALLBACK, allow_charts=False)]
        elif code_ln or re.search(r"\b(sql|query|undrop|drop table|delete|select|clone|offset|python|code|script|config|yaml|kubectl|docker|api|json|func|git|pr|pandas|polars|duckdb|command)\b", probe):
            chosen = [_pick_unused(_rotate(["hljs", "typed", "magicui", "autoanimate", "rough"]), _NON_CHART_FALLBACK, allow_charts=False)]
        elif has_metrics:
            chosen = [_pick_unused(_rotate(["echarts", "d3", "chartjs", "plotly", "tremor", "oplot"]), ALL_ENGINE_KEYS, allow_charts=True)]
        elif re.search(r"\b(pipeline|architecture|warehouse|layer|layers|partition|snapshot|kafka|spark|airflow|etl|cdc|schema|mesh|cluster|flow|stream|lineage|consumer|lag|rebalance|rag|vector|chunk|immutable|protection)\b", probe):
            if blender_available and blender_used < eff_bl_cap:
                chosen = ["blender_py"]
                use_bl = True
                blender_used += 1
            else:
                chosen = [_pick_unused(_rotate(["mermaid", "flow", "cytoscape", "graphviz", "vis", "sigma", "litegraph"]), _NON_CHART_FALLBACK, allow_charts=False)]
        elif re.search(r"\b(rbac|mfa|audit|governance|policy|access control|security|pii|fail-safe|time travel|window|retention|prevent|safety|lock|encrypt|backup|recovery)\b", probe):
            chosen = [_pick_unused(_rotate(["glsl", "simpleicons", "magicui", "autoanimate", "mermaid"]), _NON_CHART_FALLBACK, allow_charts=False)]
        else:
            rec_pool = select_recommended_engines(sc, topic, idx, count=14)
            chosen = [_pick_unused(_rotate(rec_pool), _NON_CHART_FALLBACK, allow_charts=has_metrics)]

        if chosen and chosen[0] != "blender_py":
            used_engines.append(chosen[0])

        # Ensure runnable code exists for every chosen browser JS engine so the MP4 & UI always have real code.
        for ek in chosen:
            if ek == "blender_py":
                continue
            existing = str(hcd.get(ek) or vd.get(ek) or "").strip()
            if not existing:
                _sync_engine_fields_into_scene(sc, ek, generate_local_engine_code(ek, sc, topic, idx), "local_adapter", "pending AI authoring")

        vd["active_engines"] = list(chosen)
        hcd["active_engines"] = list(chosen)
        vd["use_blender_3d"] = bool(use_bl)
        hcd["use_blender_3d"] = bool(use_bl)
        sc["use_blender_3d"] = bool(use_bl)
        if use_bl:
            try:
                from core.blender_engine import choose_blender_camera_move, choose_blender_layout
                _bl_layouts_all = ("radial_3d_flythrough", "stack_hero", "vs_split_3d", "pipeline_ring_3d", "bar_chart_3d")
                _bl_cams_all = ("fly_through_tunnel", "crane_drop", "fpv_swoop", "turntable", "whip_pan", "layer_explode", "rack_focus", "dutch_impact")
                _bl_l = choose_blender_layout(sc, idx)
                _bl_c = choose_blender_camera_move(sc, idx)
                # Ensure Heavy/Full Blender reels rotate DISTINCT 3D layout + camera pairs across scenes!
                if (_bl_l, _bl_c) in used_bl_combos or (used_bl_combos and _bl_l == used_bl_combos[-1][0]):
                    for _off in range(len(_bl_layouts_all)):
                        _cand_l = _bl_layouts_all[(idx + _rot_seed + _off) % len(_bl_layouts_all)]
                        _cand_c = _bl_cams_all[(idx + _rot_seed + _off) % len(_bl_cams_all)]
                        if (_cand_l, _cand_c) not in used_bl_combos and (not used_bl_combos or _cand_l != used_bl_combos[-1][0]):
                            _bl_l, _bl_c = _cand_l, _cand_c
                            break
                used_bl_combos.append((_bl_l, _bl_c))
                sc["blender_layout"] = _bl_l
                vd["blender_layout"] = _bl_l
                sc["blender_camera"] = _bl_c
                vd["blender_camera"] = _bl_c
            except Exception:
                pass
        assignments.append({"scene": idx + 1, "role": role, "active_engines": list(chosen), "blender": use_bl, "metrics_gate": has_metrics, "blender_mode": _bmode})

    return {"blender_scenes": blender_used, "total_scenes": n, "blender_mode": _bmode, "assignments": assignments}

