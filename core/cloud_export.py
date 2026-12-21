"""Optional cloud export for a finished reel (Shotstack / Creatomate).

This is an *online-only, opt-in* path that sits beside the deterministic offline
renderer: it hands an already-rendered MP4 to a hosted video API and returns a
permanent CDN URL (plus the provider's own re-encoded copy). Nothing here runs
during a normal render, so the offline pipeline stays CDN-free and
byte-deterministic.

API keys are supplied at runtime from the Studio UI and are only ever held in
memory for the current session — they are never written to disk or committed.

Only the Python standard library is used (``urllib`` honours the sandbox egress
proxy via ``HTTP(S)_PROXY``), so this adds no dependency to the app.
"""
from __future__ import annotations

import json
import mimetypes
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

ProgressFn = Callable[[str], None]

SHOTSTACK_BASE = "https://api.shotstack.io"
CREATOMATE_BASE = "https://api.creatomate.com/v2"

# Provider metadata drives both the client below and the Studio selectors.
PROVIDERS: Dict[str, Dict[str, Any]] = {
    "shotstack": {
        "label": "Shotstack",
        "key_hint": "Shotstack API key (x-api-key) — dashboard.shotstack.io",
        "environments": ("sandbox", "production"),
        "default_env": "sandbox",
        "note": "Sandbox renders are watermarked and short; production needs a paid plan.",
        "upload": "both",
    },
    "creatomate": {
        "label": "Creatomate",
        "key_hint": "Creatomate API key (Bearer) — creatomate.com/api",
        "environments": ("production",),
        "default_env": "production",
        "note": "Free plan is watermarked. Bodies are capped at 2 MB, so the source must be a hosted URL.",
        "upload": "url",
    },
}


class CloudExportError(RuntimeError):
    """Raised when a provider rejects a request or a render fails."""


def _noop(_msg: str) -> None:
    return None


def _proxy_opener() -> urllib.request.OpenerDirector:
    """Build an opener that reaches the sandbox egress proxy when one is present."""
    env = os.environ
    proxies: Dict[str, str] = {}
    http = env.get("HTTP_PROXY") or env.get("http_proxy")
    https = env.get("HTTPS_PROXY") or env.get("https_proxy")
    if http:
        proxies["http"] = http
    if https:
        proxies["https"] = https
    return urllib.request.build_opener(urllib.request.ProxyHandler(proxies or None))


def _extract_error(raw: bytes) -> str:
    try:
        body = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return (raw.decode("utf-8", "replace")[:300] or "(no response body)")
    if isinstance(body, dict):
        for key in ("hint", "message", "error", "detail"):
            val = body.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()[:300]
        errs = body.get("errors")
        if isinstance(errs, list) and errs:
            first = errs[0]
            if isinstance(first, dict):
                return str(first.get("detail") or first.get("title") or first)[:300]
            return str(first)[:300]
        resp = body.get("response")
        if isinstance(resp, dict) and resp.get("error"):
            return str(resp["error"])[:300]
    return json.dumps(body)[:300]


def _request_json(
    opener: urllib.request.OpenerDirector,
    method: str,
    url: str,
    headers: Optional[Dict[str, str]] = None,
    body: Optional[Any] = None,
    timeout: int = 60,
) -> Any:
    data = None
    hdrs = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        raise CloudExportError(f"{method} {url} -> HTTP {exc.code}: {_extract_error(exc.read() or b'')}") from exc
    except urllib.error.URLError as exc:
        raise CloudExportError(f"{method} {url} failed: {exc.reason}") from exc
    if not raw:
        return {}
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise CloudExportError(f"{method} {url} returned non-JSON: {raw[:200]!r}") from exc


def _put_file(opener: urllib.request.OpenerDirector, url: str, file_path: str) -> None:
    path = Path(file_path)
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    with open(path, "rb") as fh:
        payload = fh.read()
    # Content-Type is optional for media on Shotstack's signed URL, but setting
    # it explicitly stops urllib from defaulting to x-www-form-urlencoded.
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": ctype}, method="PUT"
    )
    try:
        with opener.open(req, timeout=1800) as resp:
            resp.read()
    except urllib.error.HTTPError as exc:
        raise CloudExportError(f"signed upload -> HTTP {exc.code}: {_extract_error(exc.read() or b'')}") from exc
    except urllib.error.URLError as exc:
        raise CloudExportError(f"signed upload failed: {exc.reason}") from exc


# --------------------------------------------------------------------------- #
# Shotstack
# --------------------------------------------------------------------------- #

def _shotstack_env(env: str) -> str:
    return "v1" if str(env).lower() in ("production", "v1", "prod", "live") else "stage"


def _shotstack_wait_source(opener, base, headers, source_id, on_progress, timeout):
    deadline = time.monotonic() + timeout
    last = ""
    while time.monotonic() < deadline:
        info = _request_json(opener, "GET", f"{base}/sources/{source_id}", headers=headers)
        attrs = (info.get("data") or {}).get("attributes") or {}
        status = str(attrs.get("status") or "")
        if status and status != last:
            on_progress(f"Shotstack: ingest {status}…")
            last = status
        if status == "ready":
            source = str(attrs.get("source") or "")
            if not source:
                raise CloudExportError("Shotstack ingest finished without a source URL")
            return source, float(attrs.get("duration") or 0.0)
        if status == "failed":
            raise CloudExportError("Shotstack could not ingest the uploaded file")
        time.sleep(3)
    raise CloudExportError("Shotstack ingest timed out")


def _shotstack_upload_local(opener, api_key, file_path, env, on_progress, timeout) -> tuple:
    base = f"{SHOTSTACK_BASE}/ingest/{_shotstack_env(env)}"
    headers = {"x-api-key": api_key, "Accept": "application/json"}
    on_progress("Shotstack: requesting a signed upload URL…")
    info = _request_json(opener, "POST", f"{base}/upload", headers=headers, body={})
    data = info.get("data") or {}
    source_id = str(data.get("id") or "")
    signed = str((data.get("attributes") or {}).get("url") or "")
    if not source_id or not signed:
        raise CloudExportError("Shotstack did not return an upload URL")
    on_progress("Shotstack: uploading the MP4…")
    _put_file(opener, signed, file_path)
    on_progress("Shotstack: ingesting the MP4…")
    return _shotstack_wait_source(opener, base, headers, source_id, on_progress, timeout)


def _shotstack_fetch_url(opener, api_key, source_url, env, on_progress, timeout) -> tuple:
    base = f"{SHOTSTACK_BASE}/ingest/{_shotstack_env(env)}"
    headers = {"x-api-key": api_key, "Accept": "application/json"}
    on_progress("Shotstack: fetching the source URL…")
    info = _request_json(opener, "POST", f"{base}/sources", headers=headers, body={"url": source_url})
    source_id = str((info.get("data") or {}).get("id") or "")
    if not source_id:
        raise CloudExportError("Shotstack did not accept the source URL")
    return _shotstack_wait_source(opener, base, headers, source_id, on_progress, timeout)


def _shotstack_render(opener, api_key, src_url, env, width, height, duration, on_progress, timeout) -> str:
    base = f"{SHOTSTACK_BASE}/edit/{_shotstack_env(env)}"
    headers = {"x-api-key": api_key, "Accept": "application/json"}
    clip: Dict[str, Any] = {"asset": {"type": "video", "src": src_url}, "start": 0}
    if duration and duration > 0:
        clip["length"] = round(float(duration), 3)
    body = {
        "timeline": {"tracks": [{"clips": [clip]}]},
        "output": {"format": "mp4", "size": {"width": int(width), "height": int(height)}},
    }
    on_progress("Shotstack: queueing the render…")
    info = _request_json(opener, "POST", f"{base}/render", headers=headers, body=body)
    render_id = str((info.get("response") or {}).get("id") or "")
    if not render_id:
        raise CloudExportError("Shotstack did not return a render id")
    deadline = time.monotonic() + timeout
    last = ""
    while time.monotonic() < deadline:
        status_info = _request_json(opener, "GET", f"{base}/render/{render_id}", headers=headers)
        resp = status_info.get("response") or {}
        status = str(resp.get("status") or "")
        if status and status != last:
            on_progress(f"Shotstack: render {status}…")
            last = status
        if status == "done":
            url = str(resp.get("url") or "")
            if not url:
                raise CloudExportError("Shotstack finished without an output URL")
            return url
        if status == "failed":
            raise CloudExportError(f"Shotstack render failed: {resp.get('error') or 'unknown error'}")
        time.sleep(4)
    raise CloudExportError("Shotstack render timed out")


# --------------------------------------------------------------------------- #
# Creatomate
# --------------------------------------------------------------------------- #

def _creatomate_render(opener, api_key, src_url, width, height, on_progress, timeout) -> str:
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    body = {
        "output_format": "mp4",
        "width": int(width),
        "height": int(height),
        "elements": [
            {"type": "video", "source": src_url, "track": 1, "time": 0}
        ],
    }
    on_progress("Creatomate: queueing the render…")
    info = _request_json(opener, "POST", f"{CREATOMATE_BASE}/renders", headers=headers, body=body)
    render = info[0] if isinstance(info, list) and info else info
    if not isinstance(render, dict):
        raise CloudExportError("Creatomate did not return a render object")
    if render.get("errors"):
        raise CloudExportError(f"Creatomate rejected the render: {render['errors'][0]}")
    render_id = str(render.get("id") or "")
    if not render_id:
        raise CloudExportError("Creatomate did not return a render id")
    deadline = time.monotonic() + timeout
    last = ""
    while time.monotonic() < deadline:
        status_info = _request_json(opener, "GET", f"{CREATOMATE_BASE}/renders/{render_id}", headers=headers)
        cur = status_info[0] if isinstance(status_info, list) and status_info else status_info
        status = str((cur or {}).get("status") or "")
        if status and status != last:
            on_progress(f"Creatomate: render {status}…")
            last = status
        if status == "succeeded":
            url = str((cur or {}).get("url") or "")
            if not url:
                raise CloudExportError("Creatomate finished without an output URL")
            return url
        if status == "failed":
            errs = (cur or {}).get("errors") or []
            raise CloudExportError(f"Creatomate render failed: {errs[0] if errs else 'unknown error'}")
        time.sleep(4)
    raise CloudExportError("Creatomate render timed out")


# --------------------------------------------------------------------------- #
# Public entry point
# --------------------------------------------------------------------------- #

def export_to_cloud(
    provider: str,
    api_key: str,
    *,
    file_path: Optional[str] = None,
    source_url: str = "",
    env: str = "",
    width: int = 1080,
    height: int = 1920,
    on_progress: Optional[ProgressFn] = None,
    timeout: int = 1200,
) -> Dict[str, Any]:
    """Upload (or fetch) a video and render it in the cloud, returning the URL.

    ``file_path`` is a local MP4 (Shotstack only — signed upload); ``source_url``
    is a public URL reachable by the provider (both providers).
    """
    provider = str(provider or "").strip().lower()
    api_key = str(api_key or "").strip()
    source_url = str(source_url or "").strip()
    if provider not in PROVIDERS:
        raise CloudExportError(f"Unknown provider {provider!r}")
    if not api_key:
        raise CloudExportError("Add an API key first")
    if not file_path and not source_url:
        raise CloudExportError("Provide a local MP4 or a public source URL")
    if file_path and not Path(file_path).is_file():
        raise CloudExportError(f"Local file not found: {file_path}")

    on_progress = on_progress or _noop
    opener = _proxy_opener()
    meta = PROVIDERS[provider]
    env = env or meta["default_env"]

    if provider == "shotstack":
        if file_path:
            src_url, duration = _shotstack_upload_local(opener, api_key, file_path, env, on_progress, timeout)
        else:
            src_url, duration = _shotstack_fetch_url(opener, api_key, source_url, env, on_progress, timeout)
        url = _shotstack_render(opener, api_key, src_url, env, width, height, duration, on_progress, timeout)
    else:  # creatomate
        if not source_url:
            raise CloudExportError(
                "Creatomate renders from a hosted URL (2 MB body limit). "
                "Export via Shotstack first or paste a public MP4 URL."
            )
        url = _creatomate_render(opener, api_key, source_url, width, height, on_progress, timeout)

    on_progress("Done.")
    return {"provider": provider, "environment": env, "url": url}
