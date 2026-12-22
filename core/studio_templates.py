"""Studio-grade, topic-distinct 9:16 HTML5 motion templates (Option A).

Every topic is deterministically mapped to one of **6 completely distinct
Visual Theme Worlds** (color polarity light vs dark, background geometry, card
silhouette, border style, typography feel, and layout order) so two different
topics NEVER look like the same template with swapped text.

Each template exposes ``window.__setStudioProgress(p)`` (0.0 -> 1.0) for
deterministic Playwright frame capture with zero duplicate watermarks
(FFmpeg applies the single ``@MangeshDataAI`` watermark at encode time).
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple


# ---------------------------------------------------------------------------
# 6 Distinct Visual Theme Worlds (light + dark, distinct geometry & framing)
# ---------------------------------------------------------------------------
THEME_WORLDS: Dict[str, Dict[str, Any]] = {
    "editorial_light": {
        "name": "Editorial Light (AWS / Cloud)",
        "bg0": "#f8fafc",
        "bg_css": "radial-gradient(ellipse 80% 45% at 18% 8%, rgba(249,115,22,0.16), transparent 62%), radial-gradient(ellipse 75% 45% at 88% 80%, rgba(14,165,233,0.14), transparent 60%), linear-gradient(170deg, #ffffff 0%, #f1f5f9 100%)",
        "overlay": "background-image:linear-gradient(rgba(15,23,42,0.05) 1px,transparent 1px),linear-gradient(90deg,rgba(15,23,42,0.05) 1px,transparent 1px);background-size:48px 48px;",
        "show_floor": False,
        "text": "#0f172a",
        "muted": "#475569",
        "card_bg": "#ffffff",
        "card_border": "#0f172a",
        "card_shadow": "10px 10px 0px #0f172a",
        "radius": "14px",
        "primary": "#ea580c",
        "secondary": "#0284c7",
        "glow": "#f97316",
        "font": "'Inter','Segoe UI','Noto Sans Devanagari',system-ui,sans-serif",
        "title_grad": "linear-gradient(110deg, #0f172a 15%, #ea580c 90%)",
        "term_bg": "#0f172a",
        "term_fg": "#fdba74",
        "chip_bg": "#ffffff",
        "chip_fg": "#0f172a",
        "pill_bg": "#0f172a",
        "pill_fg": "#ffffff",
    },
    "blueprint_architect": {
        "name": "Engineering Blueprint (Architecture / SQL)",
        "bg0": "#0b2545",
        "bg_css": "radial-gradient(ellipse 75% 50% at 80% 15%, rgba(56,189,248,0.22), transparent 60%), linear-gradient(180deg, #0b2545 0%, #07192f 100%)",
        "overlay": "background-image:linear-gradient(rgba(186,230,253,0.12) 1.5px,transparent 1.5px),linear-gradient(90deg,rgba(186,230,253,0.12) 1.5px,transparent 1.5px),linear-gradient(rgba(186,230,253,0.05) 1px,transparent 1px),linear-gradient(90deg,rgba(186,230,253,0.05) 1px,transparent 1px);background-size:96px 96px,96px 96px,24px 24px,24px 24px;",
        "show_floor": False,
        "text": "#f0f9ff",
        "muted": "#bae6fd",
        "card_bg": "rgba(7,25,47,0.82)",
        "card_border": "rgba(125,211,252,0.72)",
        "card_shadow": "0 0 0 4px rgba(56,189,248,0.12)",
        "radius": "4px",
        "primary": "#38bdf8",
        "secondary": "#facc15",
        "glow": "#7dd3fc",
        "font": "'JetBrains Mono','Cascadia Code','Segoe UI','Noto Sans Devanagari',monospace",
        "title_grad": "linear-gradient(90deg, #ffffff 10%, #7dd3fc 85%)",
        "term_bg": "#04101f",
        "term_fg": "#fde047",
        "chip_bg": "rgba(14,116,144,0.35)",
        "chip_fg": "#e0f2fe",
        "pill_bg": "rgba(12,74,110,0.88)",
        "pill_fg": "#7dd3fc",
    },
    "fintech_emerald": {
        "name": "Luxury Vault (Banking / Security / Compliance)",
        "bg0": "#051914",
        "bg_css": "radial-gradient(ellipse 80% 50% at 50% 0%, rgba(245,158,11,0.22), transparent 60%), radial-gradient(ellipse 75% 45% at 10% 80%, rgba(16,185,129,0.24), transparent 62%), linear-gradient(175deg, #06211a 0%, #03110d 100%)",
        "overlay": "background-image:repeating-linear-gradient(135deg,rgba(251,191,36,0.04) 0 2px,transparent 2px 34px);",
        "show_floor": False,
        "text": "#fefce8",
        "muted": "#a7f3d0",
        "card_bg": "rgba(6,33,26,0.88)",
        "card_border": "rgba(251,191,36,0.68)",
        "card_shadow": "inset 0 0 0 2px rgba(16,185,129,0.28), 0 22px 54px rgba(0,0,0,0.55)",
        "radius": "20px",
        "primary": "#10b981",
        "secondary": "#fbbf24",
        "glow": "#fcd34d",
        "font": "'Georgia','Segoe UI','Noto Sans Devanagari',serif",
        "title_grad": "linear-gradient(110deg, #fef3c7 10%, #fbbf24 55%, #34d399 100%)",
        "term_bg": "#03110d",
        "term_fg": "#6ee7b7",
        "chip_bg": "rgba(6,78,59,0.62)",
        "chip_fg": "#fef3c7",
        "pill_bg": "rgba(6,78,59,0.92)",
        "pill_fg": "#fcd34d",
    },
    "sunset_creator": {
        "name": "Warm Creator Studio (AI / Career / Strategy)",
        "bg0": "#1a0b24",
        "bg_css": "radial-gradient(ellipse 75% 55% at 85% 15%, rgba(251,113,133,0.34), transparent 60%), radial-gradient(ellipse 70% 50% at 15% 75%, rgba(251,191,36,0.26), transparent 60%), linear-gradient(165deg, #210d2e 0%, #100718 100%)",
        "overlay": "background-image:radial-gradient(circle at 22% 28%, rgba(251,113,133,0.16) 0 120px, transparent 122px), radial-gradient(circle at 82% 62%, rgba(251,191,36,0.14) 0 150px, transparent 152px);",
        "show_floor": False,
        "text": "#fff7ed",
        "muted": "#fed7aa",
        "card_bg": "rgba(42,16,56,0.72)",
        "card_border": "rgba(251,113,133,0.58)",
        "card_shadow": "0 24px 64px rgba(244,63,94,0.18), 0 18px 40px rgba(0,0,0,0.45)",
        "radius": "38px",
        "primary": "#fb7185",
        "secondary": "#fbbf24",
        "glow": "#fda4af",
        "font": "'Inter','Segoe UI','Noto Sans Devanagari',system-ui,sans-serif",
        "title_grad": "linear-gradient(100deg, #fff7ed 10%, #fb7185 55%, #fbbf24 100%)",
        "term_bg": "#15091e",
        "term_fg": "#fda4af",
        "chip_bg": "rgba(251,113,133,0.18)",
        "chip_fg": "#ffedd5",
        "pill_bg": "rgba(190,18,60,0.78)",
        "pill_fg": "#fff7ed",
    },
    "terminal_matrix": {
        "name": "DevOps Carbon CLI (Docker / Linux / CI-CD / Kafka)",
        "bg0": "#050705",
        "bg_css": "radial-gradient(ellipse 75% 42% at 50% 0%, rgba(34,197,94,0.22), transparent 62%), linear-gradient(180deg, #060a06 0%, #020302 100%)",
        "overlay": "background-image:repeating-linear-gradient(0deg,rgba(34,197,94,0.06) 0 1px,transparent 1px 6px);",
        "show_floor": False,
        "text": "#ecfdf5",
        "muted": "#86efac",
        "card_bg": "rgba(5,12,7,0.92)",
        "card_border": "rgba(74,222,128,0.72)",
        "card_shadow": "0 0 28px rgba(34,197,94,0.18)",
        "radius": "8px",
        "primary": "#22c55e",
        "secondary": "#a3e635",
        "glow": "#4ade80",
        "font": "'JetBrains Mono','Cascadia Code',Consolas,'Noto Sans Devanagari',monospace",
        "title_grad": "linear-gradient(90deg, #4ade80 0%, #bef264 100%)",
        "term_bg": "#020502",
        "term_fg": "#4ade80",
        "chip_bg": "rgba(20,83,45,0.45)",
        "chip_fg": "#bbf7d0",
        "pill_bg": "rgba(20,83,45,0.92)",
        "pill_fg": "#86efac",
    },
    "cyber_obsidian": {
        "name": "Cyber Obsidian (Default Tech / Streaming)",
        "bg0": "#050812",
        "bg_css": "radial-gradient(ellipse 85% 48% at 22% 10%, rgba(56,189,248,0.28), transparent 62%), radial-gradient(ellipse 75% 44% at 86% 68%, rgba(167,139,250,0.24), transparent 65%), linear-gradient(172deg, #070d1e 0%, #040711 100%)",
        "overlay": "background-image:radial-gradient(rgba(226,232,240,0.22) 1.5px,transparent 1.5px);background-size:42px 42px;",
        "show_floor": True,
        "text": "#f8fafc",
        "muted": "#9fb2cc",
        "card_bg": "rgba(15,23,42,0.80)",
        "card_border": "rgba(56,189,248,0.55)",
        "card_shadow": "0 24px 60px rgba(0,0,0,0.48), inset 0 1px 0 rgba(255,255,255,0.08)",
        "radius": "28px",
        "primary": "#38bdf8",
        "secondary": "#a78bfa",
        "glow": "#22d3ee",
        "font": "'Inter','Segoe UI','Noto Sans Devanagari',system-ui,sans-serif",
        "title_grad": "linear-gradient(110deg, #ffffff 10%, #22d3ee 75%, #a78bfa 100%)",
        "term_bg": "#070c17",
        "term_fg": "#7dd3fc",
        "chip_bg": "rgba(15,23,42,0.82)",
        "chip_fg": "#e2e8f0",
        "pill_bg": "rgba(15,23,42,0.86)",
        "pill_fg": "#22d3ee",
    },
}

_WORLD_KEYS = list(THEME_WORLDS.keys())


def pick_theme_world(topic: str, scene_title: str = "") -> Tuple[str, Dict[str, Any]]:
    """Deterministically map each topic to a distinct Visual Theme World."""
    hay = f"{topic} {scene_title}".lower()
    if any(k in hay for k in ("bank", "rbi", "pii", "audit", "compliance", "finance", "fintech", "encrypt", "aes", "gdpr")):
        key = "fintech_emerald"
    elif any(k in hay for k in ("docker", "kubernetes", "k8s", "linux", "ci/cd", "cicd", "github actions", "devops", "bash", "cli", "git")):
        key = "terminal_matrix"
    elif any(k in hay for k in ("sql", "postgres", "snowflake", "window function", "query", "schema", "index", "database", "dbt", "airflow")):
        key = "blueprint_architect"
    elif any(k in hay for k in ("ai", "llm", "agent", "claude", "gpt", "rag", "prompt", "viral", "career", "secret", "skill")):
        key = "sunset_creator"
    elif any(k in hay for k in ("s3", "iceberg", "parquet", "bronze", "silver", "gold", "lakehouse", "aws", "glue", "emr")):
        key = "editorial_light" if "s3" in hay or "bronze" in hay or "iceberg" in hay else "cyber_obsidian"
    else:
        digest = int(hashlib.sha1(hay.encode("utf-8")).hexdigest()[:8], 16)
        key = _WORLD_KEYS[digest % len(_WORLD_KEYS)]
    return key, THEME_WORLDS[key]


def _clean_text(value: Any, limit: int = 80) -> str:
    return " ".join(str(value or "").replace("\r", " ").replace("\n", " ").split())[:limit]


def _extract_blocks(scene: Mapping[str, Any], vd: Mapping[str, Any], limit: int = 4) -> List[str]:
    out: List[str] = []
    for raw in (vd.get("blocks") or vd.get("nodes") or vd.get("bullets") or vd.get("items") or []):
        lbl = _clean_text(raw.get("label") or raw.get("title") or raw.get("name") if isinstance(raw, Mapping) else raw, 34)
        if lbl and lbl.lower() not in {x.lower() for x in out}:
            out.append(lbl)
        if len(out) >= limit:
            break
    if not out:
        title = _clean_text(vd.get("title") or scene.get("title") or "Topic", 48)
        words = [w.strip(".,:;()[]{}") for w in title.split() if len(w.strip(".,:;()[]{}")) > 2]
        out = words[:3] or ["Input", "Engine", "Output"]
    return out[:limit]


def _extract_code(vd: Mapping[str, Any]) -> str:
    raw = str(vd.get("code_line") or vd.get("command") or vd.get("sql") or "").strip()
    if not raw:
        cs = str(vd.get("code_snippet") or "").strip()
        if cs and not re.search(r"^(code_snippets|assets|charts_graphs|scene_visuals)/|\.(svg|png|jpe?g|webp|json)$", cs, re.I):
            raw = cs
    if re.search(r"^(code_snippets|assets|charts_graphs|scene_visuals)/|\.(svg|png|jpe?g|webp|json)$", raw, re.I):
        return ""
    return raw[:220]


def _extract_metrics(vd: Mapping[str, Any], blocks: List[str]) -> List[Dict[str, Any]]:
    raw_m = vd.get("metrics") or vd.get("bars") or []
    out: List[Dict[str, Any]] = []
    for item in raw_m[:4]:
        if isinstance(item, Mapping):
            lbl = _clean_text(item.get("label") or item.get("name") or item.get("title"), 24)
            try:
                val = float(item.get("value") or item.get("score") or item.get("pct") or 70)
            except (TypeError, ValueError):
                val = 70.0
            unit = _clean_text(item.get("unit") or "", 10)
            if lbl:
                out.append({"label": lbl, "value": max(1.0, val), "unit": unit})
    if not out:
        defaults = [88, 72, 95, 64]
        for i, b in enumerate(blocks[:4]):
            out.append({"label": b[:22], "value": float(defaults[i % len(defaults)]), "unit": "%"})
    return out


def choose_studio_template(scene: Mapping[str, Any], scene_idx: int, total_scenes: int, topic: str = "") -> str:
    """Pick a diverse template per scene AND shift cycle order per topic."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    role = str(scene.get("role") or "").strip().lower()
    title = f"{vd.get('title') or scene.get('title') or ''}".lower()
    vmode = str(vd.get("visual_mode") or scene.get("visual_mode") or "").lower()
    code = _extract_code(vd)
    has_metrics = bool(vd.get("metrics") or vd.get("bars"))

    if scene_idx == 1 or role == "hook":
        return "hook_hero"
    if scene_idx == total_scenes or role in {"summary", "cta"} or any(k in title for k in ("summary", "takeaway", "wrap", "verdict", "final")):
        return "summary_checklist"
    if code and not has_metrics:
        return "code_terminal"
    if has_metrics or any(k in title + " " + vmode for k in ("cost", "price", "metric", "speed", "bench", "chart", "scale", "performance", "tuning")):
        return "metric_bars"
    if any(k in title + " " + vmode for k in (" vs ", "vs.", "compare", "comparison", "difference", "tradeoff", "choose", "which")):
        return "vs_split"
    if any(k in title + " " + vmode for k in ("pipeline", "flow", "arch", "stream", "etl", "process", "step", "journey", "trigger")):
        return "pipeline_flow"

    base_cycle = ["pipeline_flow", "vs_split", "kpi_grid", "metric_bars", "code_terminal"]
    shift = int(hashlib.sha1(str(topic or title).encode("utf-8")).hexdigest()[:4], 16) % len(base_cycle)
    return base_cycle[(scene_idx - 2 + shift) % len(base_cycle)]


def build_studio_template_html(
    scene: Mapping[str, Any],
    scene_idx: int,
    total_scenes: int = 7,
    width: int = 1080,
    height: int = 1920,
    watermark: str = "@MangeshDataAI",
    template_override: Optional[str] = None,
    topic: str = "",
    world_override: Optional[str] = None,
) -> str:
    """Return a complete, self-contained 9:16 HTML5 document styled by topic world."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    eff_topic = str(topic or scene.get("topic") or vd.get("domain") or vd.get("title") or scene.get("title") or "").strip()
    if world_override and world_override in THEME_WORLDS:
        world_key, w = world_override, THEME_WORLDS[world_override]
    else:
        world_key, w = pick_theme_world(eff_topic, str(vd.get("title") or scene.get("title") or ""))

    tpl = template_override or choose_studio_template(scene, scene_idx, total_scenes, topic=eff_topic)
    title = _clean_text(vd.get("title") or scene.get("title") or f"Scene {scene_idx}", 44)
    subtitle = _clean_text(vd.get("subtitle") or scene.get("narration") or "", 78)
    role = _clean_text(scene.get("role") or "KEY POINT", 16).upper()
    blocks = _extract_blocks(scene, vd, limit=4)
    code_text = _extract_code(vd)
    metrics = _extract_metrics(vd, blocks)
    sub_safe = 400 if height >= 1600 else 190
    pad_x = max(36, int(width * 0.056))
    floor_css = (
        f".grid-floor{{position:fixed;left:-20%;right:-20%;bottom:-6%;height:34%;z-index:0;opacity:0.32;"
        f"background-image:linear-gradient({w['primary']}66 1.5px,transparent 1.5px),linear-gradient(90deg,{w['secondary']}55 1.5px,transparent 1.5px);"
        f"background-size:64px 64px;transform:perspective(560px) rotateX(68deg);transform-origin:bottom center;"
        f"mask-image:linear-gradient(to top,rgba(0,0,0,0.9),transparent 88%);-webkit-mask-image:linear-gradient(to top,rgba(0,0,0,0.9),transparent 88%);}}"
        if w.get("show_floor")
        else ".grid-floor{display:none;}"
    )

    payload = {
        "tpl": tpl,
        "world": world_key,
        "sceneIdx": scene_idx,
        "totalScenes": total_scenes,
        "title": title,
        "subtitle": subtitle,
        "role": role,
        "blocks": blocks,
        "code": code_text,
        "metrics": metrics,
        "primary": w["primary"],
        "secondary": w["secondary"],
        "glow": w["glow"],
        "text": w["text"],
        "muted": w["muted"],
    }
    payload_json = json.dumps(payload, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width={width},initial-scale=1"/>
<style>
  :root {{
    --p:{w['primary']}; --s:{w['secondary']}; --g:{w['glow']};
    --text:{w['text']}; --muted:{w['muted']};
    --card:{w['card_bg']}; --border:{w['card_border']};
    --shadow:{w['card_shadow']}; --r:{w['radius']};
  }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  html, body {{
    width:{width}px; height:{height}px; overflow:hidden;
    background:{w['bg0']}; color:var(--text);
    font-family:{w['font']};
  }}
  .bg {{ position:fixed; inset:0; z-index:0; background:{w['bg_css']}; }}
  .overlay {{ position:fixed; inset:0; z-index:0; {w['overlay']} }}
  {floor_css}
  .progress-rail {{
    position:fixed; top:0; left:0; right:0; height:10px; z-index:12;
    background:rgba(128,128,128,0.18);
  }}
  .progress-fill {{
    height:100%; width:100%; transform-origin:left center; transform:scaleX(0.15);
    background:linear-gradient(90deg, var(--p), var(--s));
  }}
  .hud-top {{
    position:fixed; top:56px; left:{pad_x}px; right:{pad_x}px; z-index:10;
    display:flex; align-items:center; justify-content:flex-start;
  }}
  .step-pill {{
    display:inline-flex; align-items:center; gap:12px;
    padding:10px 24px; border-radius:var(--r);
    background:{w['pill_bg']}; color:{w['pill_fg']};
    border:2px solid var(--p);
    font-size:21px; font-weight:800; letter-spacing:0.08em;
    box-shadow:0 8px 24px rgba(0,0,0,0.18);
  }}
  .step-dot {{ width:11px; height:11px; border-radius:50%; background:var(--p); }}
  .stage {{
    position:relative; z-index:3; width:100%; height:100%;
    padding:152px {pad_x}px {sub_safe}px;
    display:flex; flex-direction:column; justify-content:space-between; gap:26px;
  }}
  .hdr {{ display:flex; flex-direction:column; gap:16px; }}
  .accent-bar {{
    width:168px; height:10px; border-radius:var(--r);
    background:linear-gradient(90deg, var(--p), var(--s));
  }}
  .title {{
    font-size:74px; line-height:1.06; font-weight:900; letter-spacing:-0.025em;
    background:{w['title_grad']};
    -webkit-background-clip:text; -webkit-text-fill-color:transparent;
  }}
  .subtitle {{ font-size:31px; line-height:1.34; font-weight:500; color:var(--muted); max-width:96%; }}
  #body {{ flex:1; display:flex; flex-direction:column; justify-content:center; gap:24px; min-height:0; }}

  .card, .hero-item, .pipe-node, .kpi-tile, .chk-row, .vs-card {{
    background:var(--card); border:2.5px solid var(--border);
    border-radius:var(--r); box-shadow:var(--shadow);
    will-change:transform, opacity;
  }}
  .hero-stack {{ display:flex; flex-direction:column; gap:24px; }}
  .hero-item {{ display:flex; align-items:center; gap:26px; padding:30px 34px; }}
  .hero-num {{
    min-width:80px; height:80px; border-radius:var(--r);
    display:grid; place-items:center; font-size:34px; font-weight:900; color:#fff;
    background:linear-gradient(135deg, var(--p), var(--s));
  }}
  .hero-lbl {{ font-size:38px; font-weight:800; color:var(--text); line-height:1.18; }}
  .hero-sub {{ font-size:23px; color:var(--muted); margin-top:4px; }}

  .vs-wrap {{ display:grid; grid-template-columns:1fr 1fr; gap:22px; }}
  .vs-card {{ display:flex; flex-direction:column; gap:18px; padding:34px 28px; min-height:420px; border-color:var(--c, var(--p)); }}
  .vs-tag {{ font-size:21px; font-weight:900; letter-spacing:0.1em; color:var(--c, var(--p)); }}
  .vs-name {{ font-size:40px; font-weight:900; line-height:1.12; color:var(--text); }}
  .vs-pill {{
    margin-top:auto; padding:14px 18px; border-radius:var(--r);
    background:color-mix(in srgb, var(--c, var(--p)) 16%, transparent);
    border:2px solid var(--c, var(--p));
    font-size:24px; font-weight:700; color:var(--text);
  }}
  .vs-badge {{
    align-self:center; padding:12px 36px; border-radius:var(--r);
    background:var(--p); color:#fff; font-size:26px; font-weight:900; letter-spacing:0.12em;
  }}

  .term {{
    border-radius:var(--r); overflow:hidden; background:{w['term_bg']};
    border:3px solid var(--p); box-shadow:var(--shadow);
  }}
  .term-bar {{
    display:flex; align-items:center; gap:12px; padding:22px 28px;
    background:rgba(255,255,255,0.06); border-bottom:1.5px solid rgba(255,255,255,0.14);
  }}
  .tl {{ width:16px; height:16px; border-radius:50%; }}
  .term-title {{ margin-left:12px; font-family:'JetBrains Mono',Consolas,monospace; font-size:23px; color:#e2e8f0; font-weight:700; }}
  .term-body {{
    padding:34px 32px; font-family:'JetBrains Mono','Cascadia Code',Consolas,monospace;
    font-size:30px; line-height:1.55; color:{w['term_fg']};
    white-space:pre-wrap; overflow-wrap:anywhere; word-break:break-word; min-height:240px;
  }}
  .cursor {{ display:inline-block; width:14px; height:32px; background:var(--p); vertical-align:middle; margin-left:4px; }}

  .chart-card {{ display:flex; flex-direction:column; gap:26px; padding:38px 34px; }}
  .bar-row {{ display:flex; flex-direction:column; gap:12px; }}
  .bar-meta {{ display:flex; justify-content:space-between; align-items:baseline; }}
  .bar-lbl {{ font-size:33px; font-weight:800; color:var(--text); }}
  .bar-val {{ font-size:36px; font-weight:900; color:var(--p); font-variant-numeric:tabular-nums; }}
  .bar-track {{ width:100%; height:36px; border-radius:var(--r); background:rgba(128,128,128,0.20); overflow:hidden; }}
  .bar-fill {{ height:100%; width:0%; border-radius:var(--r); background:linear-gradient(90deg, var(--p), var(--s)); }}
  .win-tag {{
    display:inline-block; margin-left:12px; padding:3px 12px; border-radius:999px;
    background:var(--p); color:#fff; font-size:18px; font-weight:900; vertical-align:middle;
    opacity:0; transform:scale(0.5);
  }}
  .exec-toast {{
    margin-top:20px; align-self:flex-start; padding:12px 24px; border-radius:var(--r);
    background:#10b981; color:#042016; font-size:24px; font-weight:900;
    opacity:0; transform:translateY(16px) scale(0.92);
  }}

  .pipe-wrap {{ display:flex; flex-direction:column; align-items:stretch; }}
  .pipe-node {{ display:flex; align-items:center; gap:24px; padding:26px 32px; }}
  .pipe-badge {{
    min-width:68px; height:68px; border-radius:var(--r); display:grid; place-items:center;
    background:linear-gradient(135deg, var(--p), var(--s)); color:#fff; font-size:28px; font-weight:900;
  }}
  .pipe-txt {{ font-size:36px; font-weight:800; color:var(--text); }}
  .pipe-conn {{ height:44px; display:flex; justify-content:center; align-items:center; }}
  .pipe-line {{ width:6px; height:100%; background:linear-gradient(180deg, var(--p), var(--s)); position:relative; transform-origin:top center; transform:scaleY(0); }}
  .pipe-dot {{ position:absolute; left:50%; transform:translateX(-50%); width:18px; height:18px; border-radius:50%; background:var(--p); box-shadow:0 0 18px var(--p); opacity:0; }}

  .kpi-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:22px; }}
  .kpi-tile {{ padding:34px 28px; min-height:240px; display:flex; flex-direction:column; justify-content:space-between; }}
  .kpi-idx {{ font-size:22px; font-weight:900; color:var(--p); letter-spacing:0.08em; }}
  .kpi-val {{ font-size:36px; font-weight:900; color:var(--text); line-height:1.15; }}

  .chk-list {{ display:flex; flex-direction:column; gap:22px; }}
  .chk-row {{ display:flex; align-items:center; gap:24px; padding:30px 32px; }}
  .chk-icon {{
    min-width:64px; height:64px; border-radius:var(--r);
    display:grid; place-items:center; font-size:32px; font-weight:900;
    background:var(--p); color:#fff;
  }}
  .chk-txt {{ font-size:36px; font-weight:800; color:var(--text); }}

  .chip-row {{ display:flex; flex-wrap:wrap; gap:14px; }}
  .chip {{
    padding:12px 24px; border-radius:var(--r); font-size:23px; font-weight:700;
    background:{w['chip_bg']}; color:{w['chip_fg']};
    border:2px solid var(--border);
  }}
</style>
</head>
<body>
  <div class="bg"></div>
  <div class="overlay"></div>
  <div class="grid-floor"></div>
  <div class="progress-rail"><div class="progress-fill" id="pFill"></div></div>
  <div class="hud-top">
    <div class="step-pill"><span class="step-dot"></span><span id="roleTxt"></span></div>
  </div>
  <div class="stage">
    <div class="hdr">
      <div class="accent-bar"></div>
      <div class="title" id="titleTxt"></div>
      <div class="subtitle" id="subTxt"></div>
    </div>
    <div id="body"></div>
    <div class="chip-row" id="chipRow"></div>
  </div>

<script>
const P = {payload_json};
document.getElementById('roleTxt').textContent = `${{P.role}} · ${{P.sceneIdx}}/${{P.totalScenes}}`;
document.getElementById('titleTxt').textContent = P.title;
document.getElementById('subTxt').textContent = P.subtitle;

const body = document.getElementById('body');
const chipRow = document.getElementById('chipRow');
const items = [];
const bars = [];
const lines = [];
const dots = [];
let termEl = null;
let execToast = null;
let vsBadge = null;
let vsCards = [];
let fullCode = '';

function addChip(txt) {{
  const c = document.createElement('div');
  c.className = 'chip';
  c.textContent = txt;
  chipRow.appendChild(c);
}}

if (P.tpl === 'hook_hero') {{
  const wrap = document.createElement('div'); wrap.className = 'hero-stack';
  P.blocks.slice(0, 3).forEach((b, i) => {{
    const el = document.createElement('div'); el.className = 'hero-item';
    el.innerHTML = `<div class="hero-num">0${{i+1}}</div><div><div class="hero-lbl">${{b}}</div><div class="hero-sub">Core pillar #${{i+1}}</div></div>`;
    wrap.appendChild(el); items.push(el);
  }});
  body.appendChild(wrap);
  addChip(P.world.replace('_', ' ').toUpperCase());
}} else if (P.tpl === 'vs_split') {{
  const wrap = document.createElement('div'); wrap.className = 'vs-wrap';
  const colors = [P.primary, P.secondary];
  const pair = P.blocks.slice(0, 2);
  if (pair.length < 2) pair.push('Alternative');
  pair.forEach((b, i) => {{
    const el = document.createElement('div'); el.className = 'vs-card';
    el.style.setProperty('--c', colors[i]);
    const sub = P.blocks[i + 2] || (i === 0 ? 'Fast & Managed' : 'Custom & Tuned');
    el.innerHTML = `<div class="vs-tag">PATH ${{i+1}}</div><div class="vs-name">${{b}}</div><div class="vs-pill">${{sub}}</div>`;
    wrap.appendChild(el); items.push(el); vsCards.push(el);
  }});
  body.appendChild(wrap);
  const vsb = document.createElement('div'); vsb.className = 'vs-badge'; vsb.textContent = 'VS';
  body.appendChild(vsb); vsBadge = vsb;
}} else if (P.tpl === 'code_terminal') {{
  const t = document.createElement('div'); t.className = 'term';
  t.innerHTML = `<div class="term-bar"><span class="tl" style="background:#fb7185"></span><span class="tl" style="background:#fbbf24"></span><span class="tl" style="background:#34d399"></span><span class="term-title">run_pipeline.py</span></div><div class="term-body" id="termBody"></div>`;
  body.appendChild(t); items.push(t);
  termEl = t.querySelector('#termBody');
  fullCode = P.code || P.blocks.map((b, i) => `# Step ${{i+1}}: ${{b}}`).join('\\n');
  execToast = document.createElement('div'); execToast.className = 'exec-toast'; execToast.textContent = '✓ Executed cleanly · Zero errors';
  body.appendChild(execToast);
  P.blocks.slice(0, 3).forEach(addChip);
}} else if (P.tpl === 'metric_bars') {{
  const card = document.createElement('div'); card.className = 'card chart-card';
  const maxV = Math.max(100, ...P.metrics.map(m => m.value));
  const topVal = Math.max(...P.metrics.slice(0, 4).map(m => m.value));
  P.metrics.slice(0, 4).forEach((m) => {{
    const isWin = m.value === topVal;
    const row = document.createElement('div'); row.className = 'bar-row';
    const pct = Math.max(14, Math.min(100, (m.value / maxV) * 100));
    row.innerHTML = `<div class="bar-meta"><span class="bar-lbl">${{m.label}}${{isWin ? '<span class="win-tag">★ TOP</span>' : ''}}</span><span class="bar-val">0${{m.unit}}</span></div><div class="bar-track"><div class="bar-fill"></div></div>`;
    card.appendChild(row); items.push(row);
    bars.push({{
      el: row.querySelector('.bar-fill'),
      valEl: row.querySelector('.bar-val'),
      winEl: row.querySelector('.win-tag'),
      pct, target: m.value, unit: m.unit, isWin
    }});
  }});
  body.appendChild(card);
  addChip('Benchmark Breakdown');
}} else if (P.tpl === 'pipeline_flow') {{
  const wrap = document.createElement('div'); wrap.className = 'pipe-wrap';
  P.blocks.slice(0, 4).forEach((b, i) => {{
    const n = document.createElement('div'); n.className = 'pipe-node';
    n.innerHTML = `<div class="pipe-badge">${{i+1}}</div><div class="pipe-txt">${{b}}</div>`;
    wrap.appendChild(n); items.push(n);
    if (i < Math.min(4, P.blocks.length) - 1) {{
      const conn = document.createElement('div'); conn.className = 'pipe-conn';
      conn.innerHTML = `<div class="pipe-line"><span class="pipe-dot"></span></div>`;
      wrap.appendChild(conn);
      lines.push(conn.querySelector('.pipe-line'));
      dots.push(conn.querySelector('.pipe-dot'));
    }}
  }});
  body.appendChild(wrap);
  addChip('Step-by-Step Flow');
}} else if (P.tpl === 'kpi_grid') {{
  const grid = document.createElement('div'); grid.className = 'kpi-grid';
  P.blocks.slice(0, 4).forEach((b, i) => {{
    const tile = document.createElement('div'); tile.className = 'kpi-tile';
    tile.innerHTML = `<div class="kpi-idx">0${{i+1}}</div><div class="kpi-val">${{b}}</div>`;
    grid.appendChild(tile); items.push(tile);
  }});
  body.appendChild(grid);
  addChip('Key Components');
}} else {{
  const wrap = document.createElement('div'); wrap.className = 'chk-list';
  P.blocks.slice(0, 4).forEach((b) => {{
    const row = document.createElement('div'); row.className = 'chk-row';
    row.innerHTML = `<div class="chk-icon">✓</div><div class="chk-txt">${{b}}</div>`;
    wrap.appendChild(row); items.push(row);
  }});
  body.appendChild(wrap);
  addChip('Final Takeaway');
  addChip('Save for Reference');
}}

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOutBack(t) {{
  t = clamp(t, 0, 1);
  const c1 = 1.45, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}}
function easeOutCubic(t) {{ return 1 - Math.pow(1 - clamp(t, 0, 1), 3); }}

const hdrEl = document.querySelector('.hdr');
const chipEl = document.getElementById('chipRow');

window.__setStudioProgress = function(p) {{
  p = clamp(Number(p) || 0, 0, 1);
  const pf = document.getElementById('pFill');
  if (pf) pf.style.transform = `scaleX(${{Math.max(0.02, p)}})`;

  // 1. Headline slams in crisp & fast (0% -> 14%)
  const ht = easeOutBack(p / 0.14);
  if (hdrEl) {{
    hdrEl.style.opacity = String(clamp(p / 0.10, 0, 1));
    hdrEl.style.transform = `translateY(${{(1 - ht) * -28}}px)`;
  }}

  // 2. Sequential step-by-step item choreography (HIDDEN -> SPRING POP -> SPOTLIGHT)
  const n = Math.max(1, items.length);
  const stepSpan = 0.68 / n;
  const activeIdx = Math.min(n - 1, Math.max(0, Math.floor((p - 0.10) / Math.max(0.08, stepSpan))));

  if (P.tpl === 'vs_split' && vsCards.length >= 2) {{
    const tL = easeOutBack((p - 0.12) / 0.22);
    vsCards[0].style.opacity = String(clamp((p - 0.12) / 0.10, 0, 1));
    vsCards[0].style.transform = `translateX(${{(1 - tL) * -180}}px) scale(${{0.92 + 0.08 * tL}})`;
    const tV = easeOutBack((p - 0.30) / 0.18);
    if (vsBadge) {{
      vsBadge.style.opacity = String(clamp((p - 0.30) / 0.08, 0, 1));
      vsBadge.style.transform = `scale(${{2.1 - 1.1 * tV}})`;
    }}
    const tR = easeOutBack((p - 0.42) / 0.22);
    vsCards[1].style.opacity = String(clamp((p - 0.42) / 0.10, 0, 1));
    vsCards[1].style.transform = `translateX(${{(1 - tR) * 180}}px) scale(${{0.92 + 0.08 * tR}})`;
  }} else {{
    items.forEach((el, i) => {{
      const start = 0.10 + i * stepSpan;
      const enter = easeOutBack((p - start) / 0.20);
      const vis = clamp((p - start) / 0.08, 0, 1);
      const isActive = (p >= start && i === activeIdx && p < 0.88);
      el.style.opacity = String(vis);
      el.style.transform = `translateY(${{(1 - enter) * 48}}px) scale(${{isActive ? 1.03 : (0.94 + 0.06 * enter)}})`;
      if (isActive) {{
        el.style.filter = 'brightness(1.08)';
      }} else {{
        el.style.filter = vis > 0.9 ? 'brightness(0.95)' : 'none';
      }}
    }});
  }}

  // 3. Draw pipeline connectors ONLY after the parent node pops in
  lines.forEach((ln, i) => {{
    const lStart = 0.16 + i * stepSpan + stepSpan * 0.32;
    const lt = easeOutCubic((p - lStart) / 0.16);
    ln.style.transform = `scaleY(${{lt.toFixed(3)}})`;
  }});
  dots.forEach((d, i) => {{
    const lStart = 0.16 + i * stepSpan + stepSpan * 0.38;
    const active = p >= lStart;
    d.style.opacity = active ? '1' : '0';
    if (active) {{
      const dp = ((p - lStart) * 2.8) % 1;
      d.style.top = `${{(dp * 80).toFixed(1)}}%`;
    }}
  }});

  // 4. Grow metric bars + LIVE NUMBER COUNT-UP (0 -> target) + TOP badge pop
  bars.forEach((b, i) => {{
    const start = 0.12 + i * stepSpan;
    const t = easeOutCubic((p - start) / 0.36);
    b.el.style.width = `${{(b.pct * t).toFixed(1)}}%`;
    const curVal = b.target * t;
    b.valEl.textContent = `${{Number.isInteger(b.target) ? Math.round(curVal) : curVal.toFixed(1)}}${{b.unit}}`;
    if (b.winEl) {{
      const wt = easeOutBack((p - (start + 0.30)) / 0.18);
      b.winEl.style.opacity = String(clamp((p - (start + 0.30)) / 0.08, 0, 1));
      b.winEl.style.transform = `scale(${{Math.max(0.5, wt)}})`;
    }}
  }});

  // 5. Typewriter code reveal + execution toast pop
  if (termEl && fullCode) {{
    const tCode = clamp((p - 0.14) / 0.58, 0, 1);
    const count = Math.max(0, Math.round(fullCode.length * tCode));
    termEl.textContent = fullCode.slice(0, count);
    const cur = document.createElement('span');
    cur.className = 'cursor';
    cur.style.opacity = (Math.floor(p * 16) % 2 === 0) ? '1' : '0.15';
    termEl.appendChild(cur);
    if (execToast) {{
      const et = easeOutBack((p - 0.76) / 0.16);
      execToast.style.opacity = String(clamp((p - 0.76) / 0.08, 0, 1));
      execToast.style.transform = `translateY(${{(1 - et) * 20}}px) scale(${{0.92 + 0.08 * et}})`;
    }}
  }}

  // 6. Bottom chips fade in cleanly at the end
  if (chipEl) {{
    const ct = easeOutCubic((p - 0.72) / 0.18);
    chipEl.style.opacity = String(ct);
    chipEl.style.transform = `translateY(${{(1 - ct) * 16}}px)`;
  }}
}};

window.__setStudioProgress(0.8);
</script>
</body>
</html>
"""
