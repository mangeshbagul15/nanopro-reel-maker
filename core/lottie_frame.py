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
        html = f'''<!doctype html><html><body style="margin:0;background:transparent;overflow:hidden"><div id="stage" style="width:720px;height:720px"></div><script>{runtime}</script><script>window.__animation={json.dumps(animation,separators=(",",":"))};window.__player=bodymovin.loadAnimation({{container:document.getElementById("stage"),renderer:"svg",loop:false,autoplay:false,animationData:window.__animation,rendererSettings:{{preserveAspectRatio:"xMidYMid meet",progressiveLoad:false}}}});window.__ready=false;window.__player.addEventListener("DOMLoaded",()=>window.__ready=true);</script></body></html>'''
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
            png = page.evaluate("([time,w,h]) => { const p=window.__player; const fps=Number(window.__animation.fr)||30; const total=Number(window.__animation.op-window.__animation.ip)||1; p.goToAndStop(Math.max(0, Math.min(total-1, time/1000*fps)), true); const svg=document.querySelector('#stage svg'); svg.setAttribute('width', w); svg.setAttribute('height', h); return new XMLSerializer().serializeToString(svg); }", [float(current_time_ms), int(width), int(height)])
            # Playwright's SVG string is not a file, so use a data URI in a tiny page.
            data_uri = "data:image/svg+xml;charset=utf-8," + __import__('urllib.parse').parse.quote(png)
            shot = page.evaluate("(uri) => new Promise((resolve,reject)=>{const img=new Image();img.onload=()=>{const c=document.createElement('canvas');c.width=img.width;c.height=img.height;c.getContext('2d').drawImage(img,0,0);resolve(c.toDataURL('image/png'))};img.onerror=reject;img.src=uri})", data_uri)
            import base64
            raw = base64.b64decode(str(shot).split(",", 1)[1])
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
