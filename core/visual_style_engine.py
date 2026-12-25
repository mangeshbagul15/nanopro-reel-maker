"""
Visual Style Engine v1 (NanoPro Reel Maker)

Additive module — does not modify any existing engine. Provides:
1. Style Token Registry   -> colors, radius, multi box-shadow (clay/glass), fonts, glow
2. Asset Sprite Library   -> resolves transparent PNG/SVG sprites from assets/
3. Layout Slots           -> style-independent 9:16 HTML/CSS flex/grid skeletons
4. Progressive Motion Controller -> seekToFrame(t) step reveal + SVG line draw + karaoke highlight
"""

from __future__ import annotations

import html as _html
import re
from pathlib import Path
from typing import Dict, List, Optional

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = _PROJECT_ROOT / "assets"

# ---------------------------------------------------------------------------
# 1. Style Token Registry
# ---------------------------------------------------------------------------
STYLE_TOKEN_REGISTRY: Dict[str, Dict] = {
    "clay_soft_3d": {
        "label": "\ud83e\uddf8 Clay Soft 3D",
        "tokens": {
            "--vs-bg": "#101426",
            "--vs-surface": "#1B2238",
            "--vs-primary": "#38BDF8",
            "--vs-accent": "#F59E0B",
            "--vs-text": "#F1F5F9",
            "--vs-muted": "#94A3B8",
            "--vs-radius": "28px",
            "--vs-font": "'Segoe UI', system-ui, sans-serif",
            "--vs-glow": "0 0 24px rgba(56, 189, 248, 0.35)",
            "--vs-shadow": "0 18px 0 rgba(0,0,0,0.35), 0 24px 40px rgba(0,0,0,0.45), inset 0 2px 0 rgba(255,255,255,0.12)",
            "--vs-border": "2px solid rgba(255,255,255,0.08)",
        },
        "sprite_dir": "clay_3d",
        "sprite_glob": "*.png",
    },
    "glass_frosted": {
        "label": "\ud83e\uddca Frosted Glass",
        "tokens": {
            "--vs-bg": "linear-gradient(160deg, #0B1220 0%, #101B33 100%)",
            "--vs-surface": "rgba(255,255,255,0.08)",
            "--vs-primary": "#7DD3FC",
            "--vs-accent": "#34D399",
            "--vs-text": "#F8FAFC",
            "--vs-muted": "#A5B4CB",
            "--vs-radius": "20px",
            "--vs-font": "'Inter', 'Segoe UI', system-ui, sans-serif",
            "--vs-glow": "0 0 18px rgba(125, 211, 252, 0.25)",
            "--vs-shadow": "0 8px 32px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.25), inset 0 -1px 0 rgba(255,255,255,0.06)",
            "--vs-border": "1px solid rgba(255,255,255,0.18)",
        },
        "sprite_dir": "glassmorphism_cards",
        "sprite_glob": "*.svg",
    },
    "neon_cyber": {
        "label": "\ud83c\udf10 Neon Cyber",
        "tokens": {
            "--vs-bg": "#05070F",
            "--vs-surface": "#0C1322",
            "--vs-primary": "#22D3EE",
            "--vs-accent": "#F43F5E",
            "--vs-text": "#E2E8F0",
            "--vs-muted": "#64748B",
            "--vs-radius": "10px",
            "--vs-font": "'JetBrains Mono', 'Cascadia Code', Consolas, monospace",
            "--vs-glow": "0 0 12px rgba(34, 211, 238, 0.65), 0 0 42px rgba(34, 211, 238, 0.2)",
            "--vs-shadow": "0 0 0 1px rgba(34,211,238,0.4), 0 10px 30px rgba(0,0,0,0.6)",
            "--vs-border": "1px solid rgba(34,211,238,0.45)",
        },
        "sprite_dir": "icons",
        "sprite_glob": "*.png",
    },
    "clean_paper": {
        "label": "\ud83d\udcc4 Clean Paper (Whiteboard)",
        "tokens": {
            "--vs-bg": "#F8FAFC",
            "--vs-surface": "#FFFFFF",
            "--vs-primary": "#0EA5E9",
            "--vs-accent": "#F97316",
            "--vs-text": "#0F172A",
            "--vs-muted": "#475569",
            "--vs-radius": "16px",
            "--vs-font": "'Segoe UI', system-ui, sans-serif",
            "--vs-glow": "0 2px 10px rgba(15, 23, 42, 0.10)",
            "--vs-shadow": "0 6px 18px rgba(15, 23, 42, 0.12)",
            "--vs-border": "1.5px solid rgba(15,23,42,0.10)",
        },
        "sprite_dir": "diagrams",
        "sprite_glob": "*.svg",
    },
    "dark_pro": {
        "label": "\ud83c\udfdb\ufe0f Dark Pro Executive",
        "tokens": {
            "--vs-bg": "#0A0A0B",
            "--vs-surface": "#16181D",
            "--vs-primary": "#EAB308",
            "--vs-accent": "#FFFFFF",
            "--vs-text": "#FAFAFA",
            "--vs-muted": "#9CA3AF",
            "--vs-radius": "14px",
            "--vs-font": "'Georgia', 'Times New Roman', serif",
            "--vs-glow": "0 0 20px rgba(234, 179, 8, 0.18)",
            "--vs-shadow": "0 12px 28px rgba(0,0,0,0.55), inset 0 1px 0 rgba(255,255,255,0.06)",
            "--vs-border": "1px solid rgba(255,255,255,0.10)",
        },
        "sprite_dir": "kpi_cards",
        "sprite_glob": "*.svg",
    },
}

DEFAULT_STYLE_KEY = "clay_soft_3d"


def get_style_tokens(style_key: str) -> Dict:
    entry = STYLE_TOKEN_REGISTRY.get(style_key) or STYLE_TOKEN_REGISTRY[DEFAULT_STYLE_KEY]
    return dict(entry["tokens"])


def style_css_vars(style_key: str) -> str:
    tokens = get_style_tokens(style_key)
    return " ".join(f"{k}:{v};" for k, v in tokens.items())


# ---------------------------------------------------------------------------
# 2. Asset Sprite Library (resolver over existing assets/ folders)
# ---------------------------------------------------------------------------
_SPRITE_CACHE: Dict[str, List[str]] = {}


def list_sprites(style_key: str, limit: int = 60) -> List[str]:
    """Return relative paths of sprite assets for a style's sprite folder."""
    entry = STYLE_TOKEN_REGISTRY.get(style_key) or STYLE_TOKEN_REGISTRY[DEFAULT_STYLE_KEY]
    cache_key = f"{style_key}:{limit}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]
    folder = ASSETS_DIR / entry["sprite_dir"]
    sprites: List[str] = []
    if folder.is_dir():
        for p in sorted(folder.glob(entry["sprite_glob"]))[:limit]:
            sprites.append(str(p.relative_to(_PROJECT_ROOT)).replace("\\", "/"))
    _SPRITE_CACHE[cache_key] = sprites
    return sprites


def resolve_sprite(style_key: str, topic: str) -> Optional[str]:
    """Best-effort keyword match of topic words against sprite filenames."""
    sprites = list_sprites(style_key, limit=500)
    if not sprites:
        return None
    words = [w for w in re.findall(r"[a-z]{3,}", topic.lower()) if len(w) > 3]
    for w in words:
        for s in sprites:
            if w in s.lower():
                return s
    return sprites[0]


def sprite_uri(rel_path: Optional[str]) -> str:
    if not rel_path:
        return ""
    p = _PROJECT_ROOT / rel_path
    if not p.is_file():
        return ""
    return p.resolve().as_uri()


# ---------------------------------------------------------------------------
# 3. Layout Slots (style-independent HTML/CSS skeletons for 9:16)
# ---------------------------------------------------------------------------
LAYOUT_SLOTS: Dict[str, Dict] = {
    "vertical_cycle_3step": {
        "label": "\ud83e\udefc Vertical Cycle 3-Step",
        "description": "3 stacked step cards reveal top-to-bottom with a progress rail.",
    },
    "code_diff_split": {
        "label": "\ud83d\udcbb Code Diff Split",
        "description": "Left: code block; Right: result/benefit card with connector arrow.",
    },
    "hero_stat_showcase": {
        "label": "\ud83d\udcca Hero Stat Showcase",
        "description": "Big headline hero on top, wide stat bar + sprite mascot below.",
    },
    "progress_flow_4node": {
        "label": "\ud83d\udd17 Progressive Flow 4-Node",
        "description": "4 nodes connected by an SVG line that draws itself step by step.",
    },
}


def layout_slot_html(layout_key: str, steps: List[Dict], style_key: str) -> str:
    """Build the inner HTML for a layout slot. steps: [{title, body, sprite_uri}]"""
    sprite = steps[0]["sprite_uri"] if steps else ""

    def card(i: int, s: Dict) -> str:
        img = (
            f'<img class="vs-sprite" src="{s["sprite_uri"]}" alt="">'
            if s.get("sprite_uri")
            else ""
        )
        return (
            f'<div class="vs-card vs-step" data-step="{i}">'
            f'<div class="vs-step-num">{i + 1}</div>'
            f'<div class="vs-step-txt"><h3>{_html.escape(s.get("title", ""))}</h3>'
            f"<p>{_html.escape(s.get('body', ''))}</p></div>{img}</div>"
        )

    if layout_key == "code_diff_split":
        left = "\n".join(card(i, s) for i, s in enumerate(steps[:1]))
        right = "\n".join(card(i, s) for i, s in enumerate(steps[1:3], start=1))
        return (
            f'<div class="vs-split">{left}<div class="vs-connector">\u279c</div>{right}</div>'
            f'<img class="vs-sprite vs-mascot" src="{sprite}" alt="">'
        )
    if layout_key == "hero_stat_showcase":
        stat_cards = "\n".join(card(i, s) for i, s in enumerate(steps[:3], start=1))
        return (
            f'<div class="vs-hero vs-step" data-step="0"><h2>{_html.escape(steps[0].get("title", "") if steps else "")}</h2>'
            f"<p>{_html.escape(steps[0].get('body', '') if steps else '')}</p></div>"
            f'<img class="vs-sprite vs-mascot" src="{sprite}" alt="">'
            f'<div class="vs-statrow">{stat_cards}</div>'
        )
    if layout_key == "progress_flow_4node":
        nodes = "\n".join(
            f'<div class="vs-node vs-step" data-step="{i}"><div class="vs-step-num">{i + 1}</div>'
            f"<h4>{_html.escape(s.get('title', ''))}</h4></div>"
            for i, s in enumerate(steps[:4])
        )
        return (
            f'<div class="vs-flow"><svg class="vs-flowline" viewBox="0 0 100 240" preserveAspectRatio="none">'
            f'<path d="M50 10 L50 230" /></svg>{nodes}</div>'
            f'<img class="vs-sprite vs-mascot" src="{sprite}" alt="">'
        )
    # default: vertical_cycle_3step
    cards = "\n".join(card(i, s) for i, s in enumerate(steps[:3]))
    return f'<div class="vs-stack">{cards}</div>'


# ---------------------------------------------------------------------------
# 4. Progressive Motion Controller (seekToFrame(t) + CSS transitions)
# ---------------------------------------------------------------------------
_PREVIEW_TMPL = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
:root { __VARS__ }
* { box-sizing: border-box; margin: 0; }
html, body { width: 100%; height: 100%; overflow: hidden; }
body {
  background: var(--vs-bg);
  font-family: var(--vs-font);
  color: var(--vs-text);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 18px;
}
.vs-stage { width: 100%; max-width: 560px; display: flex; flex-direction: column; gap: 16px; }
.vs-card, .vs-hero, .vs-node {
  background: var(--vs-surface);
  border: var(--vs-border);
  border-radius: var(--vs-radius);
  box-shadow: var(--vs-shadow);
  padding: 18px 20px;
  display: flex; align-items: center; gap: 14px;
  opacity: 0; transform: translateY(26px) scale(0.97);
  transition: opacity 0.55s ease, transform 0.55s cubic-bezier(.2,.9,.25,1.2), box-shadow 0.3s ease;
}
.vs-step.revealed { opacity: 1; transform: translateY(0) scale(1); }
.vs-step.active { box-shadow: var(--vs-shadow), var(--vs-glow); border-color: var(--vs-primary); }
h2, h3, h4 { font-size: 1.05rem; line-height: 1.2; margin-bottom: 4px; font-weight: 700; }
p { font-size: 0.85rem; color: var(--vs-muted); line-height: 1.5; }
.vs-step-num {
  min-width: 34px; height: 34px; border-radius: 50%;
  background: var(--vs-primary); color: var(--vs-bg);
  display: flex; align-items: center; justify-content: center; font-weight: 800;
  flex-shrink: 0;
}
.vs-sprite { width: 74px; height: 74px; object-fit: contain; flex-shrink: 0;
  filter: drop-shadow(0 6px 14px rgba(0,0,0,0.4)); }
.vs-mascot { width: 110px; height: 110px; align-self: center;
  opacity: 0; transform: scale(0.6); transition: opacity .5s ease .2s, transform .5s cubic-bezier(.2,.9,.3,1.4) .2s; }
.vs-mascot.revealed { opacity: 1; transform: scale(1); }
.vs-stack { display: flex; flex-direction: column; gap: 14px; }
.vs-split { display: flex; align-items: center; gap: 10px; }
.vs-split .vs-card { flex: 1; flex-direction: column; text-align: center; }
.vs-connector { color: var(--vs-accent); font-size: 1.4rem; opacity: 0; transition: opacity .4s ease .3s; }
.vs-connector.revealed { opacity: 1; }
.vs-statrow { display: flex; gap: 10px; }
.vs-statrow .vs-card { flex: 1; flex-direction: column; text-align: center; padding: 12px 8px; }
.vs-flow { position: relative; display: flex; flex-direction: column; gap: 26px; padding: 10px 0; }
.vs-flowline { position: absolute; left: 30px; top: 10px; width: 6px; height: calc(100% - 20px); }
.vs-flowline path { stroke: var(--vs-primary); stroke-width: 6; stroke-linecap: round;
  fill: none; stroke-dasharray: 240; stroke-dashoffset: 240;
  transition: stroke-dashoffset 1.6s ease; filter: drop-shadow(0 0 6px var(--vs-primary)); }
.vs-flowline.drawn path { stroke-dashoffset: 0; }
.vs-bar { width: 100%; max-width: 560px; display: flex; align-items: center; gap: 10px; margin-top: 14px; }
.vs-bar input[type=range] { flex: 1; accent-color: var(--vs-primary); }
.vs-time { font-size: 0.75rem; color: var(--vs-muted); font-family: monospace; min-width: 74px; text-align: right; }
.vs-karaoke .w { opacity: 0.35; transition: opacity .25s ease, color .25s ease; display: inline-block; margin-right: 5px; }
.vs-karaoke .w.lit { opacity: 1; color: var(--vs-accent); text-shadow: var(--vs-glow); }
</style></head>
<body>
<div class="vs-stage" id="stage">__BODY__</div>
<div class="vs-bar">
  <input type="range" id="scrub" min="0" max="100" value="0">
  <div class="vs-time" id="time">0.0s / 8.0s</div>
</div>
<script>
const DURATION = 8.0;
const stage = document.getElementById('stage');
const scrub = document.getElementById('scrub');
const timeEl = document.getElementById('time');
const steps = [...stage.querySelectorAll('.vs-step, .vs-connector, .vs-mascot')];
const n = Math.max(steps.length, 1);

// karaoke words injected on first step paragraph if present
const firstP = stage.querySelector('.vs-step p, .vs-hero p');
if (firstP) {
  const words = firstP.textContent.split(/\\s+/).filter(Boolean);
  firstP.innerHTML = words.map(w => `<span class="w">${w}</span>`).join(' ');
  firstP.classList.add('vs-karaoke');
}
const karaokeWords = [...stage.querySelectorAll('.vs-karaoke .w')];

window.seekToFrame = function(t) {
  const p = Math.min(Math.max(t / DURATION, 0), 1);
  const head = p * n;
  steps.forEach((el, i) => {
    const revealed = i < head;
    el.classList.toggle('revealed', revealed);
    el.classList.toggle('active', revealed && (i >= head - 1));
  });
  const line = stage.querySelector('.vs-flowline');
  if (line) line.classList.toggle('drawn', p > 0.55);
  karaokeWords.forEach((w, i) => w.classList.toggle('lit', karaokeWords.length * p > i));
  timeEl.textContent = (p * DURATION).toFixed(1) + 's / ' + DURATION.toFixed(1) + 's';
};
scrub.addEventListener('input', () => window.seekToFrame(scrub.value / 100 * DURATION));
// gentle auto-play loop for the preview strip
let t0 = null;
function loop(ts) {
  if (t0 === null) t0 = ts;
  const t = ((ts - t0) / 1000) % (DURATION + 1.5);
  scrub.value = Math.min(t / DURATION, 1) * 100;
  window.seekToFrame(Math.min(t, DURATION));
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
</script>
</body></html>"""


def build_style_preview_html(
    style_key: str,
    layout_key: str,
    steps: List[Dict],
) -> str:
    """Compose full standalone HTML (style tokens + layout slot + motion controller)."""
    body = layout_slot_html(layout_key, steps, style_key)
    return (
        _PREVIEW_TMPL.replace("__VARS__", style_css_vars(style_key))
        .replace("__BODY__", body)
    )


def default_preview_steps(style_key: str, topic: str = "Apache Airflow ETL + Snowflake Pipeline") -> List[Dict]:
    """3-4 demo steps wired to the real sprite library for the chosen style."""
    uri = sprite_uri(resolve_sprite(style_key, topic))
    return [
        {"title": "Step 1 \u00b7 The Hook", "body": "Why this pipeline matters in 2 seconds.", "sprite_uri": ""},
        {"title": "Step 2 \u00b7 The Build", "body": "Airflow DAG orchestrates the extraction.", "sprite_uri": uri},
        {"title": "Step 3 \u00b7 The Payoff", "body": "Clean tables land in Snowflake on time.", "sprite_uri": ""},
        {"title": "Step 4 \u00b7 The Verdict", "body": "Zero manual refreshes. Ever.", "sprite_uri": ""},
    ]


def style_engine_summary() -> str:
    n_styles = len(STYLE_TOKEN_REGISTRY)
    n_layouts = len(LAYOUT_SLOTS)
    n_sprites = sum(len(list_sprites(k, limit=500)) for k in STYLE_TOKEN_REGISTRY)
    return f"{n_styles} style token sets \u00b7 {n_layouts} layout slots \u00b7 {n_sprites}+ sprites indexed"


# ---------------------------------------------------------------------------
# Streamlit UI (additive — rendered by pages/Visual_Style_Engine_Studio.py)
# ---------------------------------------------------------------------------
def render_style_engine_ui(default_style_key: str = DEFAULT_STYLE_KEY) -> None:
    import streamlit as st

    st.caption(
        "Mix any style with any layout \u2014 tokens, sprites, layout slots and motion are fully independent. "
        f"Indexed: {style_engine_summary()}"
    )

    c1, c2 = st.columns(2)
    with c1:
        style_key = st.selectbox(
            "Style Token Set",
            list(STYLE_TOKEN_REGISTRY.keys()),
            index=list(STYLE_TOKEN_REGISTRY.keys()).index(default_style_key)
            if default_style_key in STYLE_TOKEN_REGISTRY
            else 0,
            format_func=lambda k: STYLE_TOKEN_REGISTRY[k]["label"],
            key="vse_style_select",
        )
    with c2:
        layout_key = st.selectbox(
            "Layout Slot (style-independent)",
            list(LAYOUT_SLOTS.keys()),
            format_func=lambda k: LAYOUT_SLOTS[k]["label"],
            key="vse_layout_select",
        )
    st.caption(LAYOUT_SLOTS[layout_key]["description"])

    topic = st.text_input(
        "Sprite Match Topic (keywords pick a sprite from the asset vault)",
        value="Apache Airflow ETL + Snowflake Pipeline",
        key="vse_sprite_topic",
    )

    if st.button("\u25b6\ufe0f Generate Live Motion Preview (seekToFrame)", key="vse_preview_btn"):
        st.session_state["vse_preview_html"] = build_style_preview_html(
            style_key, layout_key, default_preview_steps(style_key, topic)
        )
        st.session_state["vse_preview_meta"] = {
            "style": style_key,
            "layout": layout_key,
            "tokens": get_style_tokens(style_key),
        }

    preview_html = st.session_state.get("vse_preview_html")
    if preview_html:
        import streamlit.components.v1 as components

        components.html(preview_html, height=620, scrolling=False)
        meta = st.session_state.get("vse_preview_meta", {})
        st.caption(
            f"Active tokens \u2192 `{meta.get('style', '?')}` on `{meta.get('layout', '?')}` \u00b7 "
            f"radius {meta.get('tokens', {}).get('--vs-radius', '?')}"
        )
        with st.expander("\ud83e\uddec Style Token JSON (for renderer handoff)"):
            st.json(
                {
                    "style_key": meta.get("style"),
                    "layout_slot": meta.get("layout"),
                    "tokens": meta.get("tokens", {}),
                    "sprites": list_sprites(meta.get("style", DEFAULT_STYLE_KEY), limit=10),
                }
            )
    else:
        st.info("Pick a style + layout, then generate the preview to scrub the 8s progressive reveal.")
