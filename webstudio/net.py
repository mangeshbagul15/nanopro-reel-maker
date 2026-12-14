"""Egress/network shims for the web studio.

Edge-TTS talks to Microsoft over a WebSocket which does not honour the
``HTTPS_PROXY`` environment variable by default. In sandboxed/CI environments we
therefore inject the egress proxy into every ``edge_tts.Communicate`` call.

This is purely additive and only takes effect when a proxy env var is present —
on a normal local machine (no proxy) the original behaviour is untouched.
"""
from __future__ import annotations

import os


def enable_egress_proxy() -> bool:
    """Route Edge-TTS through the HTTPS/HTTP egress proxy from the environment."""
    proxy = os.getenv("HTTPS_PROXY") or os.getenv("https_proxy") or os.getenv("HTTP_PROXY") or os.getenv("http_proxy")
    if not proxy:
        return False
    try:
        import edge_tts
    except Exception:
        return False
    if getattr(edge_tts, "_nanopro_proxy_patched", False):
        return True

    original = edge_tts.Communicate

    def _communicate(*args, **kwargs):
        kwargs.setdefault("proxy", proxy)
        return original(*args, **kwargs)

    edge_tts.Communicate = _communicate
    edge_tts._nanopro_proxy_patched = True
    return True
