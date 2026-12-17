"""Playwright bridge for isolated, frame-seekable hero-card HTML plugins.

Each template is a fixed 960x820 transparent canvas. Playwright is lazy-started
and reused between frame calls; missing browsers or invalid plugins raise to the
caller, whose renderer integration is responsible for falling back to NanoPro's
existing card path.
"""
from __future__ import annotations

import atexit
import json
import re
import threading
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Tuple

from PIL import Image
from hero_card_plugins.plugin_registry import build_registry

PLUGIN_ROOT = Path(__file__).resolve().parent
ICON_ROOT = PLUGIN_ROOT / "icons"
REGISTRY_PATH = PLUGIN_ROOT / "plugin_registry.json"
_FRAME_SIZE = (960, 820)
_ICON_KEY_RE = re.compile(r"^[a-zA-Z0-9_-]{1,48}$")
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

_REGISTRY = build_registry()

_LOCK = threading.RLock()
_PLAYWRIGHT = None
_BROWSER = None
_PAGE = None
_ACTIVE_TEMPLATE: Optional[str] = None


def registry() -> Dict[str, Any]:
    """Return a defensive copy of the plugin registry."""
    return json.loads(json.dumps(_REGISTRY))


def resolve_renderer_id(renderer_id: Optional[str] = None, topic: str = "") -> Optional[str]:
    """Resolve a canonical plugin ID or use topic-keyword routing when omitted."""
    value = str(renderer_id or "").strip().lower()
    aliases = _REGISTRY.get("aliases", {})
    plugins = _REGISTRY.get("plugins", {})
    if value:
        value = str(aliases.get(value, value))
        return value if value in plugins or value in _REGISTRY.get("adapters", {}) else None
    probe = str(topic or "").lower()
    topic_routes = _REGISTRY.get("topic_routes", {})
    routed = [(len(str(key)), str(target)) for key, target in topic_routes.items() if str(key).lower() in probe]
    if routed:
        candidate = max(routed)[1]
        if candidate in plugins:
            return candidate
    matches = []
    for plugin_id, config in plugins.items():
        for keyword in config.get("topic_keywords", []):
            key = str(keyword).lower().strip()
            if key and key in probe:
                matches.append((len(key), plugin_id))
    return max(matches)[1] if matches else None


def _safe_local_icon(icon_key: Any) -> Optional[str]:
    key = str(icon_key or "").strip()
    if not _ICON_KEY_RE.fullmatch(key):
        return None
    path = ICON_ROOT / f"{key}.svg"
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None
    # These are repository-owned SVG files; still deny active content and external refs.
    if not raw.lstrip().startswith("<svg") or re.search(r"<\s*script|<\s*foreignObject|(?:href|src)\s*=|url\s*\(", raw, re.I):
        return None
    if "xmlns=" not in raw[:200]:
        raw = raw.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return raw


def _safe_hex(value: Any, fallback: str) -> str:
    text = str(value or "").strip()
    return text if _HEX_RE.fullmatch(text) else fallback


def _prepare_slots(renderer_id: str, slots: Mapping[str, Any]) -> Dict[str, Any]:
    """Copy and bound dynamic content; inline only local, vetted SVG icons."""
    payload = dict(slots or {})
    payload["title"] = str(payload.get("title") or "")[:240]
    if "nodes" in payload:
        cleaned_nodes = []
        for index, node in enumerate(payload.get("nodes") or []):
            if not isinstance(node, Mapping):
                continue
            item = dict(node)
            item["id"] = str(item.get("id") or index)[:80]
            item["title"] = str(item.get("title") or "")[:240]
            item["subtitle"] = str(item.get("subtitle") or "")[:240]
            item["icon_key"] = str(item.get("icon_key") or "")[:48]
            item["color"] = _safe_hex(item.get("color"), "")
            cleaned_nodes.append(item)
        payload["nodes"] = cleaned_nodes[:12]
    if "edges" in payload:
        payload["edges"] = [dict(e) for e in (payload.get("edges") or []) if isinstance(e, Mapping)][:24]
    # Keep adapter-specific tabular/comparison payloads bounded and JSON-only.
    for key, limit in (("headers", 12), ("rows", 24), ("tradeoffs", 12), ("mask_columns", 24), ("particles", 48)):
        if key in payload and isinstance(payload.get(key), list):
            payload[key] = [item if isinstance(item, (str, int, float, bool)) else dict(item) if isinstance(item, Mapping) else str(item) for item in payload[key][:limit]]
    for key in ("left", "right", "before", "after"):
        if isinstance(payload.get(key), Mapping):
            item = dict(payload[key])
            if isinstance(item.get("bullets"), list):
                item["bullets"] = [str(x)[:240] if not isinstance(x, Mapping) else dict(x) for x in item["bullets"][:12]]
            payload[key] = item
    if renderer_id == "live_typing_terminal":
        payload["code"] = str(payload.get("code") or "")[:24000]
        payload["output_lines"] = [str(x)[:300] for x in (payload.get("output_lines") or [])[:4]]
    payload["word_timestamps"] = [dict(w) for w in (payload.get("word_timestamps") or []) if isinstance(w, Mapping)][:1000]
    payload["animation_beats"] = [dict(b) for b in (payload.get("animation_beats") or []) if isinstance(b, Mapping)][:100]
    if renderer_id == "animated_sla_gauge":
        for key in ("title", "kicker", "status", "gauge_label", "gauge_subtitle", "latency_label", "latency_caption", "latency_unit", "unit", "icon_key"):
            if key in payload:
                payload[key] = str(payload[key])[:240]
    wanted = {str(payload.get("icon_key") or "gauge")}
    wanted.update(str(n.get("icon_key") or "") for n in payload.get("nodes", []) if isinstance(n, Mapping))
    payload["icons"] = {key: svg for key in wanted if (svg := _safe_local_icon(key)) is not None}
    return payload


def _ensure_page(template_path: Path) -> Any:
    global _PLAYWRIGHT, _BROWSER, _PAGE, _ACTIVE_TEMPLATE
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is not installed; plugin render skipped") from exc
    template_key = str(template_path)
    if _PAGE is None:
        _PLAYWRIGHT = sync_playwright().start()
        _BROWSER = _PLAYWRIGHT.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        context = _BROWSER.new_context(viewport={"width": 960, "height": 820}, device_scale_factor=1)
        _PAGE = context.new_page()
        _PAGE.set_viewport_size({"width": 960, "height": 820})
    if _ACTIVE_TEMPLATE != template_key:
        _PAGE.set_content(template_path.read_text(encoding="utf-8"), wait_until="domcontentloaded")
        _ACTIVE_TEMPLATE = template_key
    return _PAGE


def close_browser() -> None:
    """Release the reused browser at application or CLI shutdown."""
    global _PLAYWRIGHT, _BROWSER, _PAGE, _ACTIVE_TEMPLATE
    with _LOCK:
        try:
            if _BROWSER is not None:
                _BROWSER.close()
        except Exception:
            pass
        try:
            if _PLAYWRIGHT is not None:
                _PLAYWRIGHT.stop()
        except Exception:
            pass
        _PLAYWRIGHT = _BROWSER = _PAGE = None
        _ACTIVE_TEMPLATE = None


atexit.register(close_browser)


def render_plugin_frame(
    renderer_id: str,
    slots: Mapping[str, Any],
    current_time_ms: float,
    duration_ms: float,
    theme: Tuple[str, str] = ("#38bdf8", "#34d399"),
    width: int = 960,
    height: int = 820,
    active_word_index: Optional[int] = None,
) -> Image.Image:
    """Render one deterministic transparent RGBA frame for a registered plugin."""
    canonical = resolve_renderer_id(renderer_id)
    if not canonical:
        raise ValueError(f"Unknown hero-card plugin: {renderer_id!r}")
    config = _REGISTRY["plugins"][canonical]
    adapter = _REGISTRY.get("adapters", {}).get(canonical)
    if adapter:
        template_path = Path(adapter["entry_path"]).resolve()
        adapter_root = Path(adapter["adapter_dir"]).resolve()
        if adapter_root not in template_path.parents:
            raise ValueError("Adapter template escaped its package folder")
    else:
        template_path = (PLUGIN_ROOT / str(config["template"])).resolve()
    if not template_path.is_file():
        raise FileNotFoundError(f"Plugin template unavailable for {canonical}")
    payload = _prepare_slots(canonical, slots)
    if active_word_index is None:
        active_word_index = -1
        for index, word in enumerate(payload.get("word_timestamps", [])):
            try:
                start_ms = float(word.get("start_ms", word.get("start", 0.0)))
                end_ms = float(word.get("end_ms", word.get("end", start_ms)))
                if start_ms <= float(current_time_ms) <= end_ms:
                    active_word_index = index
                    break
            except (TypeError, ValueError):
                continue
    accent1 = _safe_hex(theme[0] if len(theme) > 0 else None, "#38bdf8")
    accent2 = _safe_hex(theme[1] if len(theme) > 1 else None, "#34d399")
    with _LOCK:
        page = _ensure_page(template_path)
        page.evaluate(
            "([a,b,data,t,d,w]) => { window.setTheme(a,b); window.setData(data); window.seekToFrame(t,d,w); }",
            [accent1, accent2, payload, float(current_time_ms), float(duration_ms), int(active_word_index)],
        )
        png = page.screenshot(omit_background=True, animations="disabled")
    with Image.open(BytesIO(png)) as rendered:
        image = rendered.convert("RGBA")
        if image.size != _FRAME_SIZE:
            image = image.resize(_FRAME_SIZE, Image.Resampling.LANCZOS)
        return image
