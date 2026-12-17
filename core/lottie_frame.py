"""Offline Lottie playback bridge for NanoPro's frame renderer.

The runtime and animation JSON are both repository-local.  If the browser or an
animation is unavailable, callers deliberately fall back to the matching SVG.
"""
from __future__ import annotations

import atexit
import json
import threading
from io import BytesIO
from pathlib import Path
from typing import Optional

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path(__file__).resolve().parent / "assets" / "lottie.min.js"
_LOCK = threading.RLock()
_PLAYWRIGHT = None
_BROWSER = None
_PAGE = None
_ANIMATION_PATH: Optional[str] = None


def _page(animation_path: Path):
    global _PLAYWRIGHT, _BROWSER, _PAGE, _ANIMATION_PATH
    from playwright.sync_api import sync_playwright
    if _PAGE is None:
        _PLAYWRIGHT = sync_playwright().start()
        _BROWSER = _PLAYWRIGHT.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        context = _BROWSER.new_context(viewport={"width": 720, "height": 720}, device_scale_factor=1)
        _PAGE = context.new_page()
    key = str(animation_path.resolve())
    if _ANIMATION_PATH != key:
        animation = json.loads(animation_path.read_text(encoding="utf-8"))
        runtime = RUNTIME.read_text(encoding="utf-8")
        html = f'''<!doctype html><html><body style="margin:0;background:transparent;overflow:hidden"><div class="lottie-slot" data-lottie="{key}"><div id="stage" style="width:720px;height:720px"></div></div><script>{runtime}</script><script>
        window.__animation={json.dumps(animation,separators=(",",":"))};
        window.__nanoproLotties = window.__nanoproLotties || {{}};
        window.__player=bodymovin.loadAnimation({{container:document.getElementById("stage"),renderer:"svg",loop:false,autoplay:false,animationData:window.__animation,rendererSettings:{{preserveAspectRatio:"xMidYMid meet",progressiveLoad:false}}}});
        window.__nanoproLotties[{json.dumps(key)}] = window.__player;
        window.seekToFrame = function(frameIdx, fps) {{
            const anim = window.__nanoproLotties[{json.dumps(key)}];
            const sourceFps = Number(window.__animation.fr) || 30;
            const start = Number(window.__animation.ip) || 0;
            const end = Number(window.__animation.op) || (start + 1);
            const requested = Math.max(0, Number(frameIdx) || 0);
            const targetFrame = Math.max(start, Math.min(end - 1, start + requested / (Number(fps) || sourceFps) * sourceFps));
            if (anim) anim.goToAndStop(targetFrame, true);
            return targetFrame;
        }};
        window.__ready=false;window.__player.addEventListener("DOMLoaded",()=>window.__ready=true);</script></body></html>'''
        _PAGE.set_content(html, wait_until="domcontentloaded")
        _PAGE.wait_for_function("window.__ready === true", timeout=5000)
        _ANIMATION_PATH = key
    return _PAGE


def render_lottie_frame(animation_path: str, current_time_ms: float, width: int, height: int) -> Optional[Image.Image]:
    path = Path(str(animation_path))
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_file() or not RUNTIME.is_file():
        return None
    try:
        with _LOCK:
            page = _page(path)
            page.evaluate("([time,fps]) => window.seekToFrame(time/1000*fps, fps)", [float(current_time_ms), float(json.loads(path.read_text(encoding='utf-8')).get('fr') or 30)])
            raw = page.locator("#stage svg").screenshot(type="png", omit_background=True)
            return Image.open(BytesIO(raw)).convert("RGBA").resize((int(width), int(height)), Image.Resampling.LANCZOS)
    except Exception:
        return None


def close() -> None:
    global _PLAYWRIGHT, _BROWSER, _PAGE, _ANIMATION_PATH
    with _LOCK:
        try:
            if _BROWSER is not None:
                _BROWSER.close()
            if _PLAYWRIGHT is not None:
                _PLAYWRIGHT.stop()
        except Exception:
            pass
        _PLAYWRIGHT = _BROWSER = _PAGE = None
        _ANIMATION_PATH = None


atexit.register(close)
