"""Auto-growing 3D stylized sprite generator, alpha-keyer, and R2 sync.

When ``generate_new_timeline`` prepares a reel whose topic lacks a close match in
``assets/clay_3d/``, this module can optionally generate up to ONE new clean 3D
sprite via Gemini Image generation (respecting the active 3D style family),
key out the exterior dark studio background to a transparent RGBA PNG, register
it into ``manifest_selector.json`` (and ``manifest.json`` on local hosts), and
back it up to Cloudflare R2 so Cloud deployments share newly created sprites.
"""
from __future__ import annotations

from collections import deque
import io
import json
import os
from pathlib import Path
import re
import threading
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from PIL import Image, ImageFilter

from core import asset_embed

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
CLAY_DIR = ASSETS_DIR / "clay_3d"
MANIFEST_SELECTOR_PATH = ASSETS_DIR / "manifest_selector.json"
MANIFEST_RUNTIME_PATH = ASSETS_DIR / "manifest_runtime.json"
MANIFEST_FULL_PATH = ASSETS_DIR / "manifest.json"
MANIFEST_COMPACT_PATH = ASSETS_DIR / "manifest_compact.json"

_MANIFEST_LOCK = threading.Lock()
_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "into", "your", "how", "what", "why",
    "when", "which", "does", "work", "works", "explain", "explained", "use",
    "using", "vs", "versus", "between", "difference", "real", "time", "data",
    "system", "architecture", "basics", "guide", "tutorial", "production",
    "interview", "question", "style", "look", "claymorphism", "vinyl", "toy",
    "cyberpunk", "glassmorphism", "dark", "neon", "isometric", "matte",
})
_MATCH_THRESHOLD = 0.45


def _slugify(text: str, max_len: int = 38) -> str:
    tokens = [t for t in re.findall(r"[a-z0-9]+", str(text or "").lower()) if len(t) >= 2 and t not in _STOPWORDS]
    slug = "_".join(tokens[:4])[:max_len].strip("_")
    return slug or "tech_concept"


def _query_tokens(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+", str(text or "").lower()) if len(t) >= 3 and t not in _STOPWORDS]


def best_clay_match(
    query: str,
    clay_assets: Sequence[Mapping[str, Any]],
    style_family: str = "claymorphism",
) -> Tuple[Optional[Dict[str, Any]], float]:
    """Return ``(best_asset, score)`` from existing ``clay_3d`` assets (`0.0..1.0`)."""
    if not clay_assets:
        return None, 0.0
    q_toks = set(_query_tokens(query))
    style_tags = {
        "vinyl_toy": {"vinyl", "toy", "robot"},
        "cyberpunk_3d": {"cyberpunk", "neon", "isometric"},
        "glassmorphism": {"glassmorphism", "glass", "frosted"},
        "claymorphism": {"claymorphism", "clay"},
    }.get(style_family, set())

    items = [(str(a.get("asset_id")), asset_embed.asset_text(dict(a))) for a in clay_assets if a.get("asset_id")]
    emb_scores: Dict[str, float] = {}
    if items and str(query or "").strip():
        embedder = asset_embed.AssetEmbedder(items)
        emb_scores = dict(embedder.similarities(query, [aid for aid, _ in items]))

    best_asset: Optional[Dict[str, Any]] = None
    best_score = 0.0
    for asset in clay_assets:
        aid = str(asset.get("asset_id") or "")
        tags = {str(t).lower() for t in (asset.get("semantic_tags") or [])}
        stem_toks = set(_query_tokens(Path(str(asset.get("path") or "")).stem.replace("_", " ")))
        vocab = tags | stem_toks
        hits = len(q_toks & vocab)
        emb = float(emb_scores.get(aid, 0.0))
        tag_bonus = min(0.55, 0.28 * hits)
        style_bonus = 0.10 if (style_tags & tags) else 0.0
        score = max(0.0, min(1.0, emb * 0.65 + tag_bonus + style_bonus))
        if score > best_score:
            best_score = score
            best_asset = dict(asset)
    return best_asset, round(best_score, 4)


def key_exterior_rgba(source: Any, tol: int = 38, max_dim: int = 540) -> Image.Image:
    """Flood-fill only the exterior dark backdrop to transparent RGBA, keeping interior eyes/screens opaque."""
    im = Image.open(io.BytesIO(source)) if isinstance(source, (bytes, bytearray)) else source
    im = im.convert("RGBA")
    im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    w, h = im.size
    px = im.load()
    corners = [px[4, 4][:3], px[max(0, w - 5), 4][:3], px[4, max(0, h - 5)][:3], px[max(0, w - 5), max(0, h - 5)][:3]]
    bg = tuple(sum(c[i] for c in corners) // 4 for i in range(3))

    visited = bytearray(w * h)
    q = deque(
        [(x, 0) for x in range(w)]
        + [(x, h - 1) for x in range(w)]
        + [(0, y) for y in range(h)]
        + [(w - 1, y) for y in range(h)]
    )
    while q:
        cx, cy = q.popleft()
        idx = cy * w + cx
        if visited[idx]:
            continue
        r, g, b, _ = px[cx, cy]
        if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > tol:
            continue
        visited[idx] = 1
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny * w + nx]:
                q.append((nx, ny))

    alpha = Image.new("L", (w, h), 255)
    ap = alpha.load()
    for y in range(h):
        for x in range(w):
            if visited[y * w + x]:
                ap[x, y] = 0
    alpha = alpha.filter(ImageFilter.GaussianBlur(1.2))
    rc, gc, bc, _ = im.split()
    out = Image.merge("RGBA", (rc, gc, bc, alpha))
    bb = out.getbbox()
    if bb:
        pad = 6
        out = out.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), min(w, bb[2] + pad), min(h, bb[3] + pad)))
    return out


def _craft_sprite_prompt(topic: str, domain: str, style_family: str) -> Tuple[str, List[str]]:
    style_desc = {
        "vinyl_toy": "cute glossy 3D vinyl toy collectible character/object with specular highlights and smooth rounded edges",
        "cyberpunk_3d": "dark 3D isometric cyberpunk obsidian hardware node with glowing neon cyan & emerald circuit traces",
        "glassmorphism": "translucent frosted 3D glassmorphism server & shield cube with soft ice-cyan glass bevels",
        "claymorphism": "soft matte pastel 3D claymorphism object with puffy rounded edges and gentle tactile studio lighting",
    }.get(style_family, "soft matte pastel 3D claymorphism icon with puffy rounded edges")
    subject = " ".join(str(topic or "").split())[:90] or "data engineering node"
    prompt = (
        f"Generate a square 1:1 3D stylized icon representing the technical concept '{subject}' ({domain}). "
        f"Style: {style_desc}. Centered hero object only on a solid uniform very dark navy-black #070B14 background "
        "with generous empty dark margins on all four sides and a tiny soft shadow underneath. "
        "NO text, NO letters, NO numbers, NO watermarks."
    )
    style_tag = {
        "vinyl_toy": "vinyl",
        "cyberpunk_3d": "cyberpunk",
        "glassmorphism": "glassmorphism",
        "claymorphism": "claymorphism",
    }.get(style_family, "claymorphism")
    tags = list(dict.fromkeys([style_tag, domain.lower()] + _query_tokens(topic)))[:10]
    return prompt, tags


def _generate_gemini_image_bytes(prompt: str, gemini_key: str) -> Optional[bytes]:
    """Generate a single 3D PNG/JPEG sprite via Gemini Image API, returning None on error/quota."""
    key = str(gemini_key or "").strip()
    if not key:
        return None
    try:
        from google import genai
        from google.genai import types
    except Exception:
        return None

    try:
        client = genai.Client(api_key=key)
        # Prefer Imagen 3 / fast Gemini native image generation
        for model_name in ("imagen-3.0-generate-002",):
            try:
                res = client.models.generate_images(
                    model=model_name,
                    prompt=prompt,
                    config=types.GenerateImagesConfig(number_of_images=1, aspect_ratio="1:1"),
                )
                imgs = getattr(res, "generated_images", None) or []
                if imgs and getattr(imgs[0], "image", None) and getattr(imgs[0].image, "image_bytes", None):
                    return bytes(imgs[0].image.image_bytes)
            except Exception:
                pass
        for model_name in ("gemini-2.5-flash-image", "gemini-2.0-flash-exp-image-generation"):
            try:
                res = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
                )
                for cand in getattr(res, "candidates", None) or []:
                    content = getattr(cand, "content", None)
                    for part in getattr(content, "parts", None) or []:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            return bytes(inline.data)
            except Exception:
                continue
    except Exception:
        return None
    return None


def _atomic_write_json(path: Path, payload: Any) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def register_clay_asset(
    filename: str,
    semantic_tags: Sequence[str],
    *,
    sync_full_manifest: bool = False,
) -> Dict[str, Any]:
    """Register one PNG inside ``assets/clay_3d/`` into selector & optionally full manifests."""
    stem = Path(filename).stem
    tags = [str(t).lower() for t in semantic_tags if str(t).strip()][:10]
    rel_path = f"clay_3d/{filename}"
    with _MANIFEST_LOCK:
        # 1. Update lightweight runtime selector manifest (<3MB)
        sel = json.loads(MANIFEST_SELECTOR_PATH.read_text(encoding="utf-8")) if MANIFEST_SELECTOR_PATH.exists() else {"assets": [], "categories": {}}
        sel_assets = [a for a in sel.get("assets", []) if str(a.get("path") or "") != rel_path]
        clay_count = sum(1 for a in sel_assets if a.get("category") == "clay_3d") + 1
        entry = {
            "asset_id": f"clay_3d_{clay_count:04d}_{stem}",
            "category": "clay_3d",
            "path": rel_path,
            "role": "node",
            "layer_fit": [4],
            "intent": "visual",
            "semantic_tags": tags,
        }
        sel_assets.append(entry)
        sel["assets"] = sel_assets
        sel.setdefault("categories", {})["clay_3d"] = {
            "count_expected": clay_count,
            "default_role": "node",
            "default_layers": [4],
        }
        _atomic_write_json(MANIFEST_SELECTOR_PATH, sel)

        # 1b. Always sync lightweight manifest_runtime.json so UI tree/counter refreshes in <50ms
        if MANIFEST_RUNTIME_PATH.exists():
            rt = json.loads(MANIFEST_RUNTIME_PATH.read_text(encoding="utf-8"))
            if isinstance(rt, dict):
                rt_assets = [a for a in rt.get("assets", []) if str(a.get("path") or "") != rel_path]
                clay_samples = [a for a in rt_assets if a.get("category") == "clay_3d"]
                if len(clay_samples) < 40:
                    rt_assets.append(entry)
                rt["assets"] = rt_assets
                rt.setdefault("categories", {})["clay_3d"] = {
                    "count_expected": clay_count,
                    "default_role": "node",
                    "default_layers": [4],
                }
                base_indexed = int(rt.get("total_indexed") or 254883)
                rt["total_indexed"] = max(base_indexed, 254883 + clay_count)
                _atomic_write_json(MANIFEST_RUNTIME_PATH, rt)

        # 2. Optionally update canonical 88MB manifest.json + manifest_compact.json (local studio)
        if sync_full_manifest and MANIFEST_FULL_PATH.exists() and MANIFEST_COMPACT_PATH.exists():
            full = json.loads(MANIFEST_FULL_PATH.read_text(encoding="utf-8"))
            full_assets = [a for a in full.get("assets", []) if str(a.get("path") or "") != rel_path]
            full_clay = sum(1 for a in full_assets if a.get("category") == "clay_3d") + 1
            full_entry = dict(entry, asset_id=f"clay_3d_{full_clay:04d}_{stem}")
            full_assets.append(full_entry)
            full["assets"] = full_assets
            full["total_indexed"] = len(full_assets)
            full.setdefault("categories", {})["clay_3d"] = {
                "count_expected": full_clay,
                "default_role": "node",
                "default_layers": [4],
            }
            _atomic_write_json(MANIFEST_FULL_PATH, full)

            compact = json.loads(MANIFEST_COMPACT_PATH.read_text(encoding="utf-8"))
            if isinstance(compact, list):
                compact = [c for c in compact if c.get("id") != full_entry["asset_id"]]
                compact.append({
                    "id": full_entry["asset_id"],
                    "cat": "clay_3d",
                    "role": "node",
                    "intent": "visual",
                    "tags": tags,
                })
                _atomic_write_json(MANIFEST_COMPACT_PATH, compact)
            elif isinstance(compact, dict) and isinstance(compact.get("assets"), list):
                compact_assets = [a for a in compact["assets"] if str(a.get("path") or "") != rel_path]
                compact_assets.append(full_entry)
                compact["assets"] = compact_assets
                compact["total_indexed"] = len(compact_assets)
                _atomic_write_json(MANIFEST_COMPACT_PATH, compact)

        return entry


def sync_all_disk_clay_to_manifests(*, sync_full_manifest: bool = True) -> int:
    """Register every PNG currently sitting in ``assets/clay_3d/`` into manifests (single-pass)."""
    CLAY_DIR.mkdir(parents=True, exist_ok=True)
    sel = json.loads(MANIFEST_SELECTOR_PATH.read_text(encoding="utf-8")) if MANIFEST_SELECTOR_PATH.exists() else {"assets": []}
    tag_lookup = {
        str(a.get("path") or ""): list(a.get("semantic_tags") or [])
        for a in sel.get("assets", [])
        if a.get("category") == "clay_3d"
    }
    files = sorted(CLAY_DIR.glob("*.png"))
    for fp in files:
        rel = f"clay_3d/{fp.name}"
        tags = tag_lookup.get(rel) or _query_tokens(fp.stem.replace("_", " "))
        register_clay_asset(fp.name, tags, sync_full_manifest=False)
    if sync_full_manifest and files:
        for fp in files[:-1]:
            pass  # lightweight manifests already synced above; sync 88MB canonical manifests once
        last = files[-1]
        with _MANIFEST_LOCK:
            sel_now = json.loads(MANIFEST_SELECTOR_PATH.read_text(encoding="utf-8"))
            clay_entries = [a for a in sel_now.get("assets", []) if a.get("category") == "clay_3d"]
            if MANIFEST_FULL_PATH.exists() and MANIFEST_COMPACT_PATH.exists():
                full = json.loads(MANIFEST_FULL_PATH.read_text(encoding="utf-8"))
                full_assets = [a for a in full.get("assets", []) if a.get("category") != "clay_3d"]
                full_assets.extend(clay_entries)
                full["assets"] = full_assets
                full["total_indexed"] = len(full_assets)
                full.setdefault("categories", {})["clay_3d"] = {
                    "count_expected": len(clay_entries),
                    "default_role": "node",
                    "default_layers": [4],
                }
                _atomic_write_json(MANIFEST_FULL_PATH, full)
                compact = json.loads(MANIFEST_COMPACT_PATH.read_text(encoding="utf-8"))
                if isinstance(compact, list):
                    compact = [c for c in compact if c.get("cat") != "clay_3d"]
                    compact.extend({
                        "id": e["asset_id"], "cat": "clay_3d", "role": "node",
                        "intent": "visual", "tags": e.get("semantic_tags") or [],
                    } for e in clay_entries)
                    _atomic_write_json(MANIFEST_COMPACT_PATH, compact)
        _ = last
    return len(files)


def backup_clay_to_r2(local_png: Path, meta: Mapping[str, Any]) -> bool:
    """Upload a newly generated 3D sprite PNG and its metadata JSON to Cloudflare R2."""
    try:
        from core.config import CF_R2_BUCKET
        from core.uploader import _get_s3_client
    except Exception:
        return False
    s3 = _get_s3_client()
    if not s3 or not local_png.exists():
        return False
    try:
        s3.upload_file(
            Filename=str(local_png.resolve()),
            Bucket=CF_R2_BUCKET,
            Key=f"clay_3d/{local_png.name}",
            ExtraArgs={"ContentType": "image/png"},
        )
        s3.put_object(
            Bucket=CF_R2_BUCKET,
            Key=f"clay_3d/_meta/{local_png.stem}.json",
            Body=json.dumps(dict(meta), ensure_ascii=False).encode("utf-8"),
            ContentType="application/json",
        )
        return True
    except Exception:
        return False


def sync_clay_from_r2(*, max_downloads: int = 24) -> int:
    """Pull any R2-backed ``clay_3d/*.png`` sprites missing on local/Cloud disk."""
    try:
        from core.config import CF_R2_BUCKET
        from core.uploader import _get_s3_client
    except Exception:
        return 0
    s3 = _get_s3_client()
    if not s3:
        return 0
    CLAY_DIR.mkdir(parents=True, exist_ok=True)
    pulled = 0
    try:
        resp = s3.list_objects_v2(Bucket=CF_R2_BUCKET, Prefix="clay_3d/")
        for item in resp.get("Contents", []) or []:
            key = str(item.get("Key") or "")
            if not key.endswith(".png") or "/_meta/" in key:
                continue
            fname = Path(key).name
            dest = CLAY_DIR / fname
            if dest.exists():
                continue
            s3.download_file(CF_R2_BUCKET, key, str(dest))
            tags = _query_tokens(dest.stem.replace("_", " "))
            try:
                meta_obj = s3.get_object(Bucket=CF_R2_BUCKET, Key=f"clay_3d/_meta/{dest.stem}.json")
                meta = json.loads(meta_obj["Body"].read().decode("utf-8"))
                if isinstance(meta.get("semantic_tags"), list):
                    tags = [str(t) for t in meta["semantic_tags"]]
            except Exception:
                pass
            register_clay_asset(fname, tags, sync_full_manifest=False)
            pulled += 1
            if pulled >= max_downloads:
                break
    except Exception:
        return pulled
    return pulled


def ensure_topic_clay_sprite(
    topic: str,
    domain: str = "general",
    style_family: str = "claymorphism",
    *,
    auto_generate: bool = True,
    sync_full_manifest: bool = False,
    upload_r2: bool = True,
) -> Dict[str, Any]:
    """Return existing matching ``clay_3d`` sprite, or generate + store max 1 new sprite if missing."""
    from core import config as _cfg
    from core import asset_selector

    clay_pool = asset_selector._indexed().get("clay_3d", [])
    best, score = best_clay_match(f"{topic} {domain} {style_family}", clay_pool, style_family=style_family)
    if best and score >= _MATCH_THRESHOLD:
        return {"status": "matched", "score": score, "asset": best}

    gemini_key = str(os.getenv("GEMINI_API_KEY") or getattr(_cfg, "GEMINI_API_KEY", "") or "").strip()
    if not auto_generate or not gemini_key:
        return {"status": "fallback_existing", "score": score, "asset": best}

    prompt, tags = _craft_sprite_prompt(topic, domain, style_family)
    raw_bytes = _generate_gemini_image_bytes(prompt, gemini_key)
    if not raw_bytes:
        return {"status": "fallback_api_unavailable", "score": score, "asset": best}

    rgba = key_exterior_rgba(raw_bytes)
    CLAY_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"{style_family}_{_slugify(topic)}.png"
    dest = CLAY_DIR / fname
    rgba.save(dest, optimize=True)

    entry = register_clay_asset(fname, tags, sync_full_manifest=sync_full_manifest)
    backed_up = backup_clay_to_r2(dest, {"filename": fname, "semantic_tags": tags, "style_family": style_family}) if upload_r2 else False
    return {"status": "generated", "score": score, "asset": entry, "r2_backup": backed_up}
