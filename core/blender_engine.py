"""Local Blender 3D (bpy) detection, AI script authoring, preview & frame rendering.

Designed for Blender 5.3+ (``BLENDER_EEVEE``) on local workstations while
failing gracefully on cloud hosts where Blender is not installed. Supports
cooperative cancellation via ``core.render_control`` so clicking Stop Render
terminates the ``blender.exe`` subprocess cleanly within ~0.5s.
"""
from __future__ import annotations

import ast
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from queue import Empty, Queue
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from core.config import OUTPUT_DIR
from core.render_control import RenderCancelled, is_cancelled

_DETECT_CACHE: Dict[str, Any] = {}
_DETECT_CACHE_TTL_SEC = 60.0
_DETECT_LOCK = threading.Lock()


def _candidate_blender_paths() -> List[str]:
    paths: List[str] = []
    env_p = str(os.environ.get("BLENDER_PATH") or os.environ.get("NANOPRO_BLENDER_EXE") or "").strip().strip('"')
    if env_p:
        paths.append(env_p)
    which_p = shutil.which("blender") or shutil.which("blender.exe")
    if which_p:
        paths.append(which_p)
    if os.name == "nt":
        for root in (
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"),
        ):
            if not root:
                continue
            matches = sorted(
                glob.glob(os.path.join(root, "Blender Foundation", "Blender *", "blender.exe")),
                reverse=True,
            )
            paths.extend(matches)
    else:
        paths.extend([
            "/Applications/Blender.app/Contents/MacOS/Blender",
            "/usr/bin/blender",
            "/usr/local/bin/blender",
            "/snap/bin/blender",
        ])
    seen = set()
    uniq: List[str] = []
    for p in paths:
        norm = os.path.normcase(os.path.abspath(p)) if p else ""
        if p and norm not in seen:
            seen.add(norm)
            uniq.append(p)
    return uniq


def detect_blender(force_refresh: bool = False) -> Dict[str, Any]:
    """Dynamically probe the host for a runnable Blender executable."""
    now = time.time()
    with _DETECT_LOCK:
        if (
            not force_refresh
            and _DETECT_CACHE
            and (now - float(_DETECT_CACHE.get("checked_at") or 0.0)) < _DETECT_CACHE_TTL_SEC
        ):
            return dict(_DETECT_CACHE)

    result: Dict[str, Any] = {
        "available": False,
        "path": "",
        "version": "",
        "build_date": "",
        "engine": "BLENDER_EEVEE",
        "detail": "Blender executable not found on this host (cloud hosts use Playwright HTML 2.5D).",
        "checked_at": now,
    }
    for cand in _candidate_blender_paths():
        if not os.path.isfile(cand):
            continue
        try:
            proc = subprocess.run(
                [cand, "--version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=20,
            )
            out = (proc.stdout or "") + "\n" + (proc.stderr or "")
            if proc.returncode == 0 and "Blender" in out:
                m_ver = re.search(r"Blender\s+([0-9]+\.[0-9]+(?:\.[0-9]+)?)", out)
                m_dt = re.search(r"build date:\s*([0-9\-]+)", out)
                ver = m_ver.group(1) if m_ver else "unknown"
                bdate = m_dt.group(1) if m_dt else ""
                result = {
                    "available": True,
                    "path": cand,
                    "version": ver,
                    "build_date": bdate,
                    "engine": "BLENDER_EEVEE",
                    "detail": f"Connected · Blender {ver} ({cand})",
                    "checked_at": now,
                }
                break
        except Exception as exc:
            result["detail"] = f"Found {cand} but failed version probe: {exc}"

    with _DETECT_LOCK:
        _DETECT_CACHE.clear()
        _DETECT_CACHE.update(result)
    return dict(result)


def _hex_to_linear_rgb(hx: str, fallback: Tuple[float, float, float] = (0.22, 0.74, 0.97)) -> Tuple[float, float, float]:
    s = str(hx or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return fallback
    try:
        vals = [int(s[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    except ValueError:
        return fallback

    def _lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (round(_lin(vals[0]), 4), round(_lin(vals[1]), 4), round(_lin(vals[2]), 4))


def _scene_spec(scene: Mapping[str, Any], topic: str = "", idx: int = 0) -> Dict[str, Any]:
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    hcd = scene.get("html_card_data") if isinstance(scene.get("html_card_data"), Mapping) else {}
    title = " ".join(str(hcd.get("title") or vd.get("title") or scene.get("title") or topic or f"Scene {idx+1}").split())[:34]
    role = str(hcd.get("badge") or scene.get("role") or "CONTENT").upper()[:16]
    blocks_raw = vd.get("blocks") or []
    blocks: List[str] = []
    for b in blocks_raw:
        lbl = " ".join(str((b.get("label") if isinstance(b, Mapping) else b) or "").split())
        if lbl and lbl.lower() not in {x.lower() for x in blocks}:
            blocks.append(lbl[:18])
    if not blocks:
        words = [w.strip(".,:;()[]{}") for w in (title + " " + topic).split() if len(w.strip(".,:;()[]{}")) > 2]
        blocks = list(dict.fromkeys(words))[:4] or ["Ingest", "Process", "Verify", "Serve"]
    blocks = blocks[:4]
    while len(blocks) < 3:
        blocks.append(["Input", "Core", "Output"][len(blocks)])
    meta = vd.get("palette_meta") if isinstance(vd.get("palette_meta"), Mapping) else {}
    pal = [str(c).strip() for c in (vd.get("palette") or []) if re.match(r"^#[0-9a-fA-F]{6}$", str(c or "").strip())]
    accent = str(meta.get("primary") or vd.get("accent") or (pal[2] if len(pal) >= 3 else "")).strip()
    sec = str(meta.get("secondary") or (pal[3] if len(pal) >= 4 else "")).strip()
    if not re.match(r"^#[0-9a-fA-F]{6}$", accent) or not re.match(r"^#[0-9a-fA-F]{6}$", sec):
        import colorsys
        import hashlib
        seed = int(hashlib.sha1(f"{topic} {title}".encode("utf-8")).hexdigest()[:8], 16)
        hue = float(seed % 360)
        def _h(hv: float) -> str:
            r, g, b = colorsys.hls_to_rgb((hv % 360.0) / 360.0, 0.56, 0.78)
            return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"
        if not re.match(r"^#[0-9a-fA-F]{6}$", accent):
            accent = _h(hue)
        if not re.match(r"^#[0-9a-fA-F]{6}$", sec):
            sec = _h(hue + 137.5)
    raw_metrics = []
    for m in (vd.get("metrics") or vd.get("bars") or [])[:4]:
        if isinstance(m, Mapping) and m.get("value") is not None:
            try:
                raw_metrics.append({"label": str(m.get("label") or "")[:12], "value": max(0.0, float(m.get("value"))), "unit": str(m.get("unit") or "")[:4]})
            except (TypeError, ValueError):
                pass
    return {"title": title, "role": role, "blocks": blocks, "accent": accent, "secondary": sec, "metrics": raw_metrics, "idx": idx}


def choose_blender_layout(scene: Mapping[str, Any], idx: int = 0) -> str:
    """Pick a distinct 3D EEVEE layout strictly from scene structure & role."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    forced = str(vd.get("blender_layout") or scene.get("blender_layout") or "").strip().lower()
    if forced in {"stack_hero", "vs_split_3d", "bar_chart_3d", "pipeline_ring_3d", "radial_3d_flythrough"}:
        return forced
    grammar = str(vd.get("visual_grammar") or scene.get("visual_grammar") or "").lower()
    role = str(scene.get("role") or "").lower()
    if idx == 0 or role == "hook":
        return "radial_3d_flythrough"
    if vd.get("metrics") or vd.get("bars"):
        return "bar_chart_3d"
    if grammar == "comparison":
        return "vs_split_3d"
    if grammar in {"architecture", "flow", "pipeline"} or role in {"summary", "cta"}:
        return "radial_3d_flythrough"
    cycle = ["radial_3d_flythrough", "stack_hero", "vs_split_3d", "pipeline_ring_3d"]
    return cycle[idx % len(cycle)]


def choose_blender_camera_move(scene: Mapping[str, Any], idx: int = 0) -> str:
    """Select one of 8 true 3D cinema camera moves strictly from scene role/grammar/state."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    forced = str(vd.get("blender_camera") or scene.get("blender_camera") or "").strip().lower()
    valid = {
        "fly_through_tunnel", "rack_focus", "whip_pan", "crane_drop",
        "layer_explode", "fpv_swoop", "turntable", "dutch_impact",
    }
    if forced in valid:
        return forced
    role = str(scene.get("role") or "").lower()
    grammar = str(vd.get("visual_grammar") or scene.get("visual_grammar") or "").lower()
    intent = str(vd.get("scene_intent") or scene.get("scene_intent") or "").lower()
    has_alert = bool(str(vd.get("alert_badge") or scene.get("risk_alert") or "").strip())
    if has_alert or intent in {"failure", "warning", "risk"}:
        return "dutch_impact"
    if idx == 0 or role == "hook":
        return "fly_through_tunnel"
    if role in {"summary", "cta"}:
        return "turntable"
    if grammar == "comparison":
        return "whip_pan"
    if grammar in {"flow", "pipeline"}:
        return "fpv_swoop"
    if grammar in {"architecture", "spatial"}:
        return "crane_drop"
    if grammar in {"table", "terminal"}:
        return "rack_focus"
    cycle = ["fly_through_tunnel", "crane_drop", "layer_explode", "fpv_swoop", "whip_pan", "rack_focus", "turntable", "dutch_impact"]
    return cycle[idx % len(cycle)]


def generate_local_blender_script(
    scene: Mapping[str, Any],
    topic: str = "",
    idx: int = 0,
) -> str:
    """Generate a cinematic Blender 5.3 EEVEE 3D Matte-Clay + Neon Studio script.

    Automatically combines 5 sculpted 3D layouts (``radial_3d_flythrough``,
    ``stack_hero``, ``vs_split_3d``, ``bar_chart_3d``, ``pipeline_ring_3d``)
    with 8 true 3D cinema camera moves (``fly_through_tunnel``, ``rack_focus``,
    ``whip_pan``, ``crane_drop``, ``layer_explode``, ``fpv_swoop``,
    ``turntable``, ``dutch_impact``).
    """
    sp = _scene_spec(scene, topic, idx)
    bl_layout = choose_blender_layout(scene, idx)
    bl_cam = choose_blender_camera_move(scene, idx)
    c1 = _hex_to_linear_rgb(sp["accent"], (0.04, 0.49, 0.92))
    c2 = _hex_to_linear_rgb(sp["secondary"], (0.38, 0.08, 0.91))
    c3 = _hex_to_linear_rgb("#34d399", (0.03, 0.65, 0.25))
    c4 = _hex_to_linear_rgb("#f59e0b", (0.91, 0.34, 0.01))
    title_lit = json.dumps(sp["title"])
    role_lit = json.dumps(f"BLENDER 5.3 · 3D {sp['role']}")
    blocks_lit = json.dumps(sp["blocks"])
    metrics_lit = json.dumps(sp.get("metrics") or [])
    layout_lit = json.dumps(bl_layout)
    cam_lit = json.dumps(bl_cam)
    return f'''# NanoPro Blender 5.3 (BLENDER_EEVEE) Cinematic 3D Matte-Clay Studio [{bl_layout} | cam={bl_cam}]
# Scene {idx + 1}: {sp["title"]}
import math
import os
import bpy
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

out_dir = os.environ.get("NANOPRO_BLENDER_OUT", ".")
os.makedirs(out_dir, exist_ok=True)
W = int(os.environ.get("NANOPRO_BLENDER_W", "540"))
H = int(os.environ.get("NANOPRO_BLENDER_H", "960"))
TOTAL = max(1, int(os.environ.get("NANOPRO_BLENDER_FRAMES", "12")))
FPS = max(1, int(os.environ.get("NANOPRO_BLENDER_FPS", "24")))
EXT = os.environ.get("NANOPRO_BLENDER_EXT", "JPG").upper()
SAMPLES = max(4, int(os.environ.get("NANOPRO_BLENDER_SAMPLES", "12")))
SINGLE_P = os.environ.get("NANOPRO_BLENDER_SINGLE_P", "")

# Blender 5.3 EEVEE + filmic AgX High Contrast color management
engines = [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]
scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else engines[0]
scene.render.resolution_x = W
scene.render.resolution_y = H
scene.render.resolution_percentage = 100
scene.render.fps = FPS
scene.render.image_settings.file_format = "PNG" if EXT == "PNG" else "JPEG"
if hasattr(scene.eevee, "taa_render_samples"):
    scene.eevee.taa_render_samples = SAMPLES
if hasattr(scene.eevee, "use_raytracing"):
    try:
        scene.eevee.use_raytracing = False
    except Exception:
        pass
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.14
except Exception:
    pass
scene.frame_start = 1
scene.frame_end = TOTAL

# Calm deep graphite-obsidian studio world (70% quiet negative space)
world = bpy.data.worlds.new("NPStudioWorld")
scene.world = world
if getattr(world, "node_tree", None):
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.004, 0.006, 0.012, 1.0)
        bg.inputs[1].default_value = 0.72

def make_mat(name, rgb, emit_strength=0.0, metallic=0.18, roughness=0.42, coat=0.25, alpha=1.0):
    mat = bpy.data.materials.new(name)
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = 0.18
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emit_strength
        if alpha < 1.0 and "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
    return mat

def add_bevel(obj, width=0.06, segs=4):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segs
    mod.limit_method = "ANGLE"

def add_text(text, loc, size=0.20, color=(0.98, 0.99, 1.0), emit=2.6, extrude=0.025):
    curve = bpy.data.curves.new(name="Txt", type="FONT")
    curve.body = str(text)
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.extrude = extrude
    obj = bpy.data.objects.new("Text3D", curve)
    scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    obj.data.materials.append(make_mat("TxtMat", color, emit_strength=emit, metallic=0.0, roughness=0.25, coat=0.0))
    return obj

def parent_to(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()

TITLE = {title_lit}
ROLE = {role_lit}
BLOCKS = {blocks_lit}
PALETTE = [{c1}, {c2}, {c3}, {c4}]

# ---------------------------------------------------------------------------
# 1. Precision Industrial Studio Stage: Clean Brushed Obsidian Floor (No Grid)
# ---------------------------------------------------------------------------
bpy.ops.mesh.primitive_plane_add(size=36.0, location=(0.0, 2.0, -2.55))
floor = bpy.context.active_object
floor.data.materials.append(make_mat("FloorMat", (0.009, 0.012, 0.020), emit_strength=0.0, metallic=0.62, roughness=0.30, coat=0.50))

# Soft matte obsidian cyclorama backdrop disc for clean shadow falloff
bpy.ops.mesh.primitive_circle_add(vertices=72, radius=7.0, fill_type="NGON", location=(0.0, 4.4, 0.35))
halo = bpy.context.active_object
halo.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
halo.data.materials.append(make_mat("HaloMat", (0.007, 0.010, 0.018), emit_strength=0.0, metallic=0.0, roughness=0.96, coat=0.0))

LAYOUT = {layout_lit}
# Machined brushed anodized aluminum rings ONLY on radial/ring layouts (70% calm space elsewhere)
bg_ring_1 = None
bg_ring_2 = None
if LAYOUT in ("radial_3d_flythrough", "pipeline_ring_3d"):
    bpy.ops.mesh.primitive_torus_add(major_radius=2.25, minor_radius=0.018, location=(0.0, 3.25, 0.15))
    bg_ring_1 = bpy.context.active_object
    bg_ring_1.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    bg_ring_1.data.materials.append(make_mat("BgRing1", (0.30, 0.34, 0.42), emit_strength=0.22, metallic=0.90, roughness=0.24, coat=0.4))

    bpy.ops.mesh.primitive_torus_add(major_radius=1.78, minor_radius=0.013, location=(0.0, 3.65, 0.15))
    bg_ring_2 = bpy.context.active_object
    bg_ring_2.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    bg_ring_2.data.materials.append(make_mat("BgRing2", PALETTE[0], emit_strength=0.45, metallic=0.82, roughness=0.22, coat=0.5))

# ---------------------------------------------------------------------------
# 2. Floating Top Title Plaque & Role Eyebrow (Optical Studio Balance)
# ---------------------------------------------------------------------------
add_text(ROLE, (0.0, -0.1, 3.24), size=0.125, color=PALETTE[0], emit=1.9, extrude=0.008)
add_text(TITLE, (0.0, -0.1, 2.86), size=0.232, color=(0.94, 0.96, 0.99), emit=1.35, extrude=0.024)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.05, 2.64))
tbar = bpy.context.active_object
tbar.scale = (1.65, 0.025, 0.016)
tbar.data.materials.append(make_mat("TBar", PALETTE[0], emit_strength=1.45, metallic=0.7, roughness=0.2))

# ---------------------------------------------------------------------------
# 3. Sculpted 3D Matte-Clay + Glowing Hardware Assets per Semantic Node
# ---------------------------------------------------------------------------
def build_clay_prop(kind, loc, col_rgb, idx_i):
    root = bpy.data.objects.new(f"NodeRoot_{{idx_i}}", None)
    scene.collection.objects.link(root)
    root.location = loc

    clay_body = make_mat(f"ClayBody_{{idx_i}}", col_rgb, emit_strength=0.10, metallic=0.42, roughness=0.30, coat=0.68)
    clay_dark = make_mat(f"ClayDark_{{idx_i}}", (0.028, 0.036, 0.054), emit_strength=0.0, metallic=0.70, roughness=0.26, coat=0.75)
    glow_trim = make_mat(f"GlowTrim_{{idx_i}}", col_rgb, emit_strength=1.45, metallic=0.82, roughness=0.18)

    # Machined anodized-aluminum & dark smoked-glass pedestal slab
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(loc[0], loc[1] + 0.14, loc[2]))
    card = bpy.context.active_object
    card.scale = (2.15, 0.20, 0.78)
    add_bevel(card, width=0.09, segs=5)
    card.data.materials.append(clay_dark)
    parent_to(card, root)

    # Precision 1px chamfered rim-light edge hairline along top bevel
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(loc[0], loc[1] + 0.03, loc[2] + 0.375))
    strip = bpy.context.active_object
    strip.scale = (1.76, 0.028, 0.018)
    add_bevel(strip, width=0.008, segs=2)
    strip.data.materials.append(glow_trim)
    parent_to(strip, root)

    # Sculpted 3D hardware icon anchored on the LEFT side of the matte-clay card
    ix = loc[0] - 0.72
    iy = loc[1] - 0.14
    iz = loc[2]
    if kind == "database":
        # 3-tier matte-clay Database Cylinder stack with glowing separator rings
        for tier in (-0.17, 0.0, 0.17):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.23, depth=0.13, location=(ix, iy, iz + tier))
            cyl = bpy.context.active_object
            add_bevel(cyl, width=0.028, segs=3)
            cyl.data.materials.append(clay_body)
            parent_to(cyl, root)
        for ring_z in (-0.085, 0.085):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.225, minor_radius=0.018, location=(ix, iy, iz + ring_z))
            rg = bpy.context.active_object
            rg.data.materials.append(glow_trim)
            parent_to(rg, root)
    elif kind == "shield":
        # Faceted 3D crystal security octahedron inside a glowing neon ring
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.23, location=(ix, iy, iz))
        gem = bpy.context.active_object
        gem.scale = (0.95, 0.75, 1.15)
        gem.data.materials.append(clay_body)
        parent_to(gem, root)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.29, minor_radius=0.022, location=(ix, iy, iz))
        rg = bpy.context.active_object
        rg.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
        rg.data.materials.append(glow_trim)
        parent_to(rg, root)
    elif kind == "server":
        # 3-blade matte-clay server rack tower with glowing LED indicator dots
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ix, iy, iz))
        rack = bpy.context.active_object
        rack.scale = (0.42, 0.30, 0.50)
        add_bevel(rack, width=0.045, segs=3)
        rack.data.materials.append(clay_body)
        parent_to(rack, root)
        for lz in (-0.13, 0.0, 0.13):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.032, location=(ix + 0.11, iy - 0.16, iz + lz))
            led = bpy.context.active_object
            led.data.materials.append(make_mat(f"Led_{{idx_i}}_{{lz}}", (1.0, 1.0, 1.0), emit_strength=9.0))
            parent_to(led, root)
    else:
        # Rounded matte-clay compute/stream core with diagonal orbital ring
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ix, iy, iz))
        core = bpy.context.active_object
        core.scale = (0.36, 0.36, 0.36)
        core.rotation_euler = (0.45, 0.55, 0.3)
        add_bevel(core, width=0.055, segs=4)
        core.data.materials.append(clay_body)
        parent_to(core, root)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.31, minor_radius=0.02, location=(ix, iy, iz))
        rg = bpy.context.active_object
        rg.rotation_euler = (1.1, 0.45, 0.0)
        rg.data.materials.append(glow_trim)
        parent_to(rg, root)

    return root

def detect_kind(lbl):
    s = lbl.lower()
    if any(k in s for k in ("db", "sql", "snowflake", "warehouse", "table", "postgres", "dw", "store", "lake")):
        return "database"
    if any(k in s for k in ("check", "schema", "security", "pii", "auth", "audit", "lock", "verify", "shield", "guard")):
        return "shield"
    if any(k in s for k in ("kafka", "broker", "server", "api", "cloud", "aws", "node", "host", "gateway")):
        return "server"
    return "core"

n = len(BLOCKS)
nodes = []
if LAYOUT == "radial_3d_flythrough":
    # Industrial dark-ceramic central hub + machined metallic rim ring + crisp smoked plaque
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=28, radius=0.58, location=(0.0, 0.0, 0.15))
    core_hub = bpy.context.active_object
    core_hub.data.materials.append(make_mat("CoreHub", (0.06, 0.075, 0.105), emit_strength=0.08, metallic=0.72, roughness=0.24, coat=0.85))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.82, minor_radius=0.024, location=(0.0, 0.0, 0.15))
    hub_eq = bpy.context.active_object
    hub_eq.rotation_euler = (1.18, 0.25, 0.0)
    hub_eq.data.materials.append(make_mat("HubEq", PALETTE[0], emit_strength=1.65, metallic=0.85, roughness=0.18, coat=0.6))
    short_hub = TITLE[:18]
    # Machined smoked-glass bezel plaque behind hub text
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.58, 0.15))
    hub_plaque = bpy.context.active_object
    hub_plaque.scale = (1.76, 0.055, 0.36)
    add_bevel(hub_plaque, width=0.06, segs=4)
    hub_plaque.data.materials.append(make_mat("HubPlaque", (0.015, 0.022, 0.035), emit_strength=0.02, metallic=0.55, roughness=0.22, coat=0.8))
    add_text(short_hub, (0.0, -0.64, 0.15), size=0.132, color=(0.96, 0.98, 1.0), emit=2.4, extrude=0.012)

    cnt = max(4, min(6, len(BLOCKS) if len(BLOCKS) >= 4 else 4))
    rad_x, rad_z = 1.62, 1.72
    spoke_targets = []
    for i in range(cnt):
        lbl = BLOCKS[i % len(BLOCKS)]
        ang = math.pi * 0.5 - (i / cnt) * math.pi * 2.0
        nx = math.cos(ang) * rad_x
        nz = 0.15 + math.sin(ang) * rad_z
        col = PALETTE[0] if i % 2 == 0 else (0.58, 0.64, 0.74)
        # Machined brushed aluminum conduit spoke
        vec = Vector((nx, 0.0, nz - 0.15))
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.022, depth=vec.length, location=(nx * 0.5, 0.14, 0.15 + (nz - 0.15) * 0.5))
        sp = bpy.context.active_object
        sp.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()
        sp.data.materials.append(make_mat(f"RadSpoke_{{i}}", col, emit_strength=0.55, metallic=0.86, roughness=0.22))

        # Sculpted chamfered smoked-glass + anodized aluminum bezel node
        root = bpy.data.objects.new(f"NodeRoot_{{i}}", None)
        scene.collection.objects.link(root)
        root.location = (nx, 0.0, nz)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(nx, 0.05, nz))
        box = bpy.context.active_object
        box.scale = (0.78, 0.22, 0.72)
        add_bevel(box, width=0.11, segs=5)
        box.data.materials.append(make_mat(f"RadBox_{{i}}", (0.032, 0.042, 0.062), emit_strength=0.02, metallic=0.62, roughness=0.24, coat=0.78))
        parent_to(box, root)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(nx, -0.075, nz + 0.34))
        rim = bpy.context.active_object
        rim.scale = (0.62, 0.028, 0.022)
        rim.data.materials.append(make_mat(f"RadRim_{{i}}", PALETTE[0], emit_strength=2.2, metallic=0.8, roughness=0.16))
        parent_to(rim, root)
        # Tactile matte-ceramic core prism inside smoked bezel
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.16, location=(nx, -0.12, nz + 0.06))
        ico = bpy.context.active_object
        ico.data.materials.append(make_mat(f"RadIco_{{i}}", PALETTE[0] if i % 2 == 0 else PALETTE[1], emit_strength=0.65, metallic=0.42, roughness=0.28, coat=0.65))
        parent_to(ico, root)
        # Smoked-glass backing pill behind label so text stays razor-sharp over aluminum spokes
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(nx, -0.14, nz - 0.50))
        lbl_bg = bpy.context.active_object
        lbl_bg.scale = (1.18, 0.04, 0.24)
        add_bevel(lbl_bg, width=0.04, segs=3)
        lbl_bg.data.materials.append(make_mat(f"RadLblBg_{{i}}", (0.015, 0.022, 0.035), emit_strength=0.02, metallic=0.55, roughness=0.24, coat=0.75))
        parent_to(lbl_bg, root)
        t_lbl = add_text(lbl[:14], (nx, -0.22, nz - 0.50), size=0.145, color=(0.94, 0.96, 0.99), emit=2.0, extrude=0.012)
        parent_to(t_lbl, root)
        nodes.append((root, (nx, 0.0, nz)))
        spoke_targets.append((nx, 0.0, nz))
elif LAYOUT == "vs_split_3d":
    # Two sculpted 3D monolith towers side by side with a glowing VS crystal core
    left_lbl = BLOCKS[0] if n >= 1 else "Option A"
    right_lbl = BLOCKS[1] if n >= 2 else "Option B"
    for side_i, (lbl, x_pos, col) in enumerate(((left_lbl, -1.08, PALETTE[0]), (right_lbl, 1.08, PALETTE[1]))):
        root = bpy.data.objects.new(f"NodeRoot_{{side_i}}", None)
        scene.collection.objects.link(root)
        root.location = (x_pos, 0.0, 0.15)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_pos, 0.15, 0.15))
        tower = bpy.context.active_object
        tower.scale = (1.58, 0.34, 2.55)
        add_bevel(tower, width=0.10, segs=4)
        tower.data.materials.append(make_mat(f"TowerDark_{{side_i}}", (0.045, 0.062, 0.12), emit_strength=0.05, metallic=0.25, roughness=0.35, coat=0.5))
        parent_to(tower, root)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_pos, -0.02, 1.38))
        bar = bpy.context.active_object
        bar.scale = (1.35, 0.06, 0.06)
        bar.data.materials.append(make_mat(f"TowerTrim_{{side_i}}", col, emit_strength=5.0))
        parent_to(bar, root)
        tag = add_text(f"PATH 0{{side_i+1}}", (x_pos, -0.08, 1.02), size=0.125, color=col, emit=4.2, extrude=0.01)
        nm = add_text(lbl, (x_pos, -0.08, 0.56), size=0.162, color=(0.98, 0.99, 1.0), emit=3.0, extrude=0.02)
        sub_lbl = BLOCKS[side_i + 2] if n > side_i + 2 else ("Low Ops" if side_i == 0 else "Full Control")
        sb = add_text(sub_lbl, (x_pos, -0.08, -0.50), size=0.125, color=(0.82, 0.89, 0.98), emit=2.2, extrude=0.01)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.28, location=(x_pos, -0.18, 0.05))
        gem = bpy.context.active_object
        gem.data.materials.append(make_mat(f"VSGem_{{side_i}}", col, emit_strength=1.4, metallic=0.3, roughness=0.22, coat=0.6))
        parent_to(tag, root); parent_to(nm, root); parent_to(sb, root); parent_to(gem, root)
        nodes.append((root, (x_pos, 0.0, 0.15)))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.26, location=(0.0, -0.25, 0.15))
    vs_orb = bpy.context.active_object
    vs_orb.data.materials.append(make_mat("VSOrb", (0.035, 0.045, 0.065), emit_strength=0.05, metallic=0.78, roughness=0.22, coat=0.82))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.275, minor_radius=0.018, location=(0.0, -0.25, 0.15))
    vs_ring = bpy.context.active_object
    vs_ring.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    vs_ring.data.materials.append(make_mat("VSRing", PALETTE[0], emit_strength=1.45, metallic=0.86, roughness=0.18))
    add_text("VS", (0.0, -0.54, 0.15), size=0.22, color=(0.95, 0.97, 1.0), emit=2.2, extrude=0.016)
elif LAYOUT == "bar_chart_3d":
    # Machined anodized-aluminum & matte-ceramic 3D pillars (strictly AI metrics)
    METRICS = {metrics_lit}
    max_m = max([m["value"] for m in METRICS] + [0.001])
    cnt = max(2, min(4, len(METRICS) if METRICS else n))
    span = 2.85
    for i in range(cnt):
        m_item = METRICS[i] if i < len(METRICS) else None
        lbl = (m_item["label"] if m_item and m_item["label"] else BLOCKS[i % len(BLOCKS)])[:11]
        is_hero_bar = (i == cnt - 1 or (m_item and m_item["value"] == max_m))
        col = PALETTE[0] if is_hero_bar else (0.30, 0.36, 0.45)
        x_pos = -span * 0.5 + (i / max(1, cnt - 1)) * span
        ratio = max(0.18, (m_item["value"] / max_m)) if m_item else ((i + 1) / (cnt + 0.5))
        h_val = 0.85 + ratio * 2.10
        z_center = -1.25 + h_val * 0.5
        root = bpy.data.objects.new(f"NodeRoot_{{i}}", None)
        scene.collection.objects.link(root)
        root.location = (x_pos, 0.0, z_center)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_pos, 0.0, z_center))
        pillar = bpy.context.active_object
        pillar.scale = (0.60, 0.52, h_val)
        add_bevel(pillar, width=0.06, segs=4)
        pillar.data.materials.append(make_mat(f"BarMat_{{i}}", (0.045, 0.058, 0.082) if not is_hero_bar else col, emit_strength=0.14 if is_hero_bar else 0.03, metallic=0.68, roughness=0.26, coat=0.72))
        parent_to(pillar, root)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_pos, -0.02, -1.25 + h_val + 0.04))
        cap = bpy.context.active_object
        cap.scale = (0.62, 0.54, 0.05)
        cap.data.materials.append(make_mat(f"BarCap_{{i}}", PALETTE[0] if is_hero_bar else (0.52, 0.58, 0.68), emit_strength=1.4 if is_hero_bar else 0.18, metallic=0.88, roughness=0.18))
        parent_to(cap, root)
        if m_item:
            v_str = f"{{int(m_item['value']) if m_item['value'].is_integer() else round(m_item['value'], 1)}}{{m_item['unit']}}"
            pct = add_text(v_str, (x_pos, -0.32, -1.25 + h_val + 0.34), size=0.185, color=(0.95, 0.97, 1.0) if not is_hero_bar else PALETTE[0], emit=2.2, extrude=0.012)
            parent_to(pct, root)
        nm = add_text(lbl, (x_pos, -0.36, -1.54), size=0.14, color=(0.86, 0.90, 0.96), emit=1.6, extrude=0.010)
        parent_to(nm, root)
        nodes.append((root, (x_pos, 0.0, z_center)))
elif LAYOUT == "pipeline_ring_3d":
    # Smoked-glass machined core hub + anodized aluminum orbital ring
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.46, location=(0.0, 0.0, 0.15))
    hub = bpy.context.active_object
    hub.data.materials.append(make_mat("HubCore", (0.05, 0.065, 0.095), emit_strength=0.10, metallic=0.76, roughness=0.22, coat=0.85))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.72, minor_radius=0.020, location=(0.0, 0.0, 0.15))
    h_ring = bpy.context.active_object
    h_ring.rotation_euler = (1.15, 0.35, 0.0)
    h_ring.data.materials.append(make_mat("HubRing", PALETTE[0], emit_strength=1.25, metallic=0.86, roughness=0.18))
    cnt = max(3, min(4, n))
    rad = 1.62
    for i in range(cnt):
        lbl = BLOCKS[i]
        ang = math.pi * 0.5 + (i / cnt) * math.pi * 2.0 + (math.pi / 4.0)
        x_pos = math.cos(ang) * rad * 0.92
        z_pos = 0.15 + math.sin(ang) * rad * 0.88
        col = PALETTE[0] if i % 2 == 0 else (0.52, 0.58, 0.68)
        root = build_clay_prop(detect_kind(lbl), (x_pos, 0.0, z_pos), col, i)
        root.scale = (0.76, 0.76, 0.76)
        idx_txt = add_text(f"0{{i+1}}", (x_pos + 0.16, -0.14, z_pos + 0.14), size=0.105, color=PALETTE[0], emit=2.0, extrude=0.008)
        lbl_txt = add_text(lbl[:13], (x_pos + 0.22, -0.14, z_pos - 0.05), size=0.148, color=(0.94, 0.96, 0.99), emit=1.6, extrude=0.012)
        parent_to(idx_txt, root); parent_to(lbl_txt, root)
        nodes.append((root, (x_pos, 0.0, z_pos)))
        vec = Vector((x_pos, 0.0, z_pos - 0.15))
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.018, depth=vec.length, location=(x_pos * 0.5, 0.22, 0.15 + (z_pos - 0.15) * 0.5))
        sp_c = bpy.context.active_object
        sp_c.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()
        sp_c.data.materials.append(make_mat(f"Spoke_{{i}}", (0.42, 0.48, 0.58), emit_strength=0.35, metallic=0.88, roughness=0.22))
else:
    z_positions = [1.72 - i * (3.15 / max(1, n - 1)) for i in range(n)] if n > 1 else [0.15]
    for i, label in enumerate(BLOCKS):
        x = (-0.62 if i % 2 == 0 else 0.62) if n >= 3 else 0.0
        z = z_positions[i]
        y = -0.15 if i % 2 == 0 else 0.15
        col = PALETTE[0] if i == 0 else (0.42, 0.48, 0.58)
        root = build_clay_prop(detect_kind(label), (x, y, z), col, i)
        idx_txt = add_text(f"0{{i+1}}", (x + 0.16, y - 0.12, z + 0.16), size=0.115, color=PALETTE[0], emit=2.0, extrude=0.008)
        lbl_txt = add_text(label[:14], (x + 0.24, y - 0.12, z - 0.06), size=0.155, color=(0.94, 0.96, 0.99), emit=1.8, extrude=0.014)
        parent_to(idx_txt, root)
        parent_to(lbl_txt, root)
        nodes.append((root, (x, y, z)))

# ---------------------------------------------------------------------------
# 4. Brushed Aluminum Busbars + Restrained Specular Signal Packets
# ---------------------------------------------------------------------------
pipe_mat = make_mat("PipeMat", (0.42, 0.48, 0.58), emit_strength=0.28, metallic=0.90, roughness=0.22)
waypoints = []
if LAYOUT == "stack_hero":
    for i in range(n):
        waypoints.append(nodes[i][1])
        if i > 0:
            ax, ay, az = nodes[i - 1][1]
            bx, by, bz = nodes[i][1]
            # Route conduit cleanly BEHIND pedestal cards so text stays 100% readable
            mid = ((ax + bx) * 0.5, (ay + by) * 0.5 + 0.42, (az + bz) * 0.5)
            vec = Vector((bx - ax, by - ay, bz - az))
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.052, depth=vec.length, location=mid)
            pipe = bpy.context.active_object
            pipe.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()
            pipe.data.materials.append(pipe_mat)
else:
    for i in range(len(nodes)):
        waypoints.append(nodes[i][1])

packets = []
if LAYOUT in ("stack_hero", "pipeline_ring_3d"):
    for pi in range(3):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=0.125 - pi * 0.022, location=(0.0, -0.35, 1.5))
        pkt = bpy.context.active_object
        pcol = (1.0, 1.0, 1.0) if pi == 0 else (PALETTE[0] if pi == 1 else PALETTE[1])
        pkt.data.materials.append(make_mat(f"Pkt{{pi}}", pcol, emit_strength=9.0 - pi * 2.0))
        packets.append(pkt)

# Ambient 3D floating bokeh orbs kept strictly BEHIND foreground cards/text (y >= 1.9)
dust_objs = []
for di in range(18):
    ang = di * 1.9
    rad = 2.6 + (di % 4) * 0.65
    dx = math.cos(ang) * rad
    dy = 2.0 + abs(math.sin(ang * 1.3)) * 1.8
    dz = -1.6 + (di / 17.0) * 4.8
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.036 + (di % 3) * 0.018, location=(dx, dy, dz))
    orb = bpy.context.active_object
    orb.data.materials.append(make_mat(f"Orb{{di}}", PALETTE[di % len(PALETTE)], emit_strength=3.6))
    dust_objs.append((orb, (dx, dy, dz), di))

# ---------------------------------------------------------------------------
# 5. Dramatic 3-Point + Dual-Color Neon Rim Studio Lighting
# ---------------------------------------------------------------------------
def add_area(name, loc, target, energy, col, sz):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy
    ld.color = col
    ld.size = sz
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    direction = Vector(target) - Vector(loc)
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

add_area("Key", (4.8, -6.2, 5.4), (0.0, 0.0, 0.2), 760, (0.94, 0.97, 1.0), 4.0)
add_area("FillCyan", (-5.4, -4.0, 1.6), (0.0, 0.0, 0.2), 620, PALETTE[0], 3.8)
add_area("RimViolet", (2.6, 4.6, 3.8), (0.0, 0.0, 0.1), 980, PALETTE[1], 4.6)
add_area("FloorBounce", (0.0, -2.5, -2.0), (0.0, 0.0, 0.6), 340, PALETTE[2], 3.4)

# ---------------------------------------------------------------------------
# 6. Camera Rig + Smooth Crane/Dolly Orbit Motion
# ---------------------------------------------------------------------------
CAM_MOVE = {cam_lit}
cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 38.0
if CAM_MOVE == "rack_focus":
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 2.0
    cam_data.dof.focus_distance = 9.0
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

# Extra tunnel portal rings only when flying through a tunnel
tunnel_rings = []
if CAM_MOVE == "fly_through_tunnel":
    for ti in range(4):
        bpy.ops.mesh.primitive_torus_add(major_radius=3.55 - ti * 0.18, minor_radius=0.022, location=(0.0, -5.8 + ti * 1.9, 0.15))
        tr = bpy.context.active_object
        tr.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
        tr.data.materials.append(make_mat(f"TunRing_{{ti}}", PALETTE[ti % len(PALETTE)], emit_strength=1.5))
        tunnel_rings.append(tr)

def set_pose(p):
    p = max(0.0, min(1.0, float(p)))
    ease = 0.5 - 0.5 * math.cos(p * math.pi)
    roll = 0.0
    tx, tz = 0.0, 0.22

    if CAM_MOVE == "fly_through_tunnel":
        dist = 14.2 - 5.4 * ease
        ang = math.sin(p * math.pi * 2.0) * 0.12
        cam.location = (math.sin(ang) * dist, -math.cos(ang) * dist, 0.15 + math.cos(p * math.pi) * 0.35)
        for ti, tr in enumerate(tunnel_rings):
            tr.rotation_euler = (math.pi / 2.0, p * (0.4 + ti * 0.15), 0.0)
    elif CAM_MOVE == "crane_drop":
        dist = 10.6 - 1.4 * ease
        z_cam = 5.4 * (1.0 - ease) + 0.15 * ease
        ang = (p - 0.5) * 0.34
        cam.location = (math.sin(ang) * dist, -math.cos(ang) * dist, z_cam)
    elif CAM_MOVE == "whip_pan":
        sw = math.tanh((p - 0.5) * 5.2)
        ang = sw * 0.62
        dist = 9.0 - math.exp(-((p - 0.5) * 6.0) ** 2) * 1.1
        cam.location = (math.sin(ang) * dist, -math.cos(ang) * dist, 0.22)
        tx = sw * 0.55
    elif CAM_MOVE == "fpv_swoop":
        ang = -0.68 + 1.36 * ease
        dist = 8.4 - math.sin(p * math.pi) * 1.45
        cam.location = (math.sin(ang) * dist, -math.cos(ang) * dist, -0.55 + math.sin(p * math.pi) * 1.45)
        roll = math.sin(p * math.pi * 2.0) * 0.14
    elif CAM_MOVE == "turntable":
        ang = -0.95 + 1.90 * ease
        dist = 9.6
        cam.location = (math.sin(ang) * dist, -math.cos(ang) * dist, 0.45)
    elif CAM_MOVE == "dutch_impact":
        punch = 1.6 * math.sin(min(1.0, p / 0.28) * math.pi * 0.5)
        shake = math.sin(p * 42.0) * 0.12 * max(0.0, 1.0 - p * 2.2)
        dist = 9.6 - punch
        cam.location = (shake, -dist, 0.25 + shake * 0.6)
        roll = 0.19 - 0.06 * ease
    elif CAM_MOVE == "rack_focus":
        ang = (p - 0.5) * 0.28
        dist = 9.4 - 0.8 * ease
        cam.location = (math.sin(ang) * dist, -math.cos(ang) * dist, 0.25)
        cam_data.dof.focus_distance = 7.4 + 3.2 * ease
    elif CAM_MOVE == "layer_explode":
        ang = (p - 0.5) * 0.55
        dist = 9.9 - 0.9 * math.sin(p * math.pi)
        cam.location = (math.sin(ang) * dist, -math.cos(ang) * dist, 0.35)
    elif LAYOUT == "radial_3d_flythrough" and nodes:
        if p < 0.28:
            t = p / 0.28
            dist = 10.6 - 2.3 * math.sin(t * math.pi * 0.5)
            ang = (t - 0.5) * 0.32
            tx, tz = 0.0, 0.15
        elif p < 0.78:
            t = (p - 0.28) / 0.50
            bi = min(len(nodes) - 1, int(t * len(nodes)))
            bx, _, bz = nodes[bi][1]
            dist = 7.6
            ang = math.sin(t * math.pi * 2.0) * 0.36
            tx, tz = bx * 0.52, bz * 0.52 + 0.12
        else:
            t = (p - 0.78) / 0.22
            dist = 7.6 + 3.1 * t
            ang = 0.22 * (1.0 - t)
            tx, tz = 0.0, 0.15
        cam.location = (tx + math.sin(ang) * dist, -math.cos(ang) * dist, tz + math.sin(p * math.pi) * 0.55)
    else:
        ang = (p - 0.5) * 0.58
        dist = 9.85 - math.sin(p * math.pi) * 1.25
        cam.location = (math.sin(ang) * dist, -math.cos(ang) * dist, -0.1 + math.sin(p * math.pi) * 0.65)

    look = Vector((tx, 0.0, tz)) - cam.location
    eul = look.to_track_quat("-Z", "Y").to_euler()
    eul.rotate_axis("Z", roll)
    cam.rotation_euler = eul

    if bg_ring_1 is not None:
        bg_ring_1.rotation_euler = (math.pi / 2.0 + math.sin(p * math.pi * 2.0) * 0.08, p * 0.18, 0.0)
    if bg_ring_2 is not None:
        bg_ring_2.rotation_euler = (math.pi / 2.0 - math.sin(p * math.pi * 2.0) * 0.10, -p * 0.22, 0.0)

    explode_k = (0.45 * math.sin(p * math.pi)) if CAM_MOVE == "layer_explode" else 0.0
    for i, (root, base) in enumerate(nodes):
        dz = math.sin(p * math.pi * 2.0 + i * 1.1) * 0.08 + (i - (len(nodes) - 1) * 0.5) * explode_k * 0.35
        dy = -abs(i - (len(nodes) - 1) * 0.5) * explode_k * 0.45
        root.location = (base[0], base[1] + dy, base[2] + dz)
        root.rotation_euler = (0.0, 0.0, math.sin(p * math.pi * 2.0 + i) * 0.04)

    if len(waypoints) > 1 and packets:
        for pi, pkt in enumerate(packets):
            pp = (p * 1.35 - pi * 0.09) % 1.0
            seg = pp * (len(waypoints) - 1)
            si = min(len(waypoints) - 2, int(seg))
            frac = seg - si
            a, b = waypoints[si], waypoints[si + 1]
            pkt.location = (
                a[0] + (b[0] - a[0]) * frac,
                a[1] + (b[1] - a[1]) * frac + 0.42,
                a[2] + (b[2] - a[2]) * frac,
            )

    for orb, base, di in dust_objs:
        orb.location = (
            base[0] + math.sin(p * math.pi * 2.0 + di) * 0.18,
            base[1],
            base[2] + math.cos(p * math.pi * 2.0 + di * 0.7) * 0.26,
        )

ext_l = "png" if EXT == "PNG" else "jpg"
if SINGLE_P != "":
    set_pose(float(SINGLE_P))
    scene.render.filepath = os.path.join(out_dir, f"preview.{{ext_l}}")
    bpy.ops.render.render(write_still=True)
    print("NP_FRAME_DONE 1 1", flush=True)
else:
    for f in range(TOTAL):
        p = 0.0 if TOTAL <= 1 else f / float(TOTAL - 1)
        set_pose(p)
        scene.render.filepath = os.path.join(out_dir, f"frame_{{f:04d}}.{{ext_l}}")
        bpy.ops.render.render(write_still=True)
        print(f"NP_FRAME_DONE {{f + 1}} {{TOTAL}}", flush=True)
'''


def _validate_blender_script_reason(code: str) -> Tuple[bool, str]:
    txt = str(code or "").strip()
    if len(txt) < 160:
        return False, f"script too short ({len(txt)} chars)"
    if "import bpy" not in txt or "render" not in txt:
        return False, "missing 'import bpy' or render call"
    # Reject known broken AI-generated Blender 5.3 patterns before launching Blender.
    if "BLENDER_EEVEE_NEXT" in txt:
        return False, "uses deprecated BLENDER_EEVEE_NEXT (must use BLENDER_EEVEE)"
    if re.search(r"bpy\.ops\.mesh\.primitive_[a-z_]+_size\s*=", txt):
        return False, "invalid primitive_*_size attribute assignment"
    if "material_slots[0]" in txt and ".data.materials.append(" not in txt:
        return False, "uses material_slots[0] without .data.materials.append()"
    if re.search(r"^\s*mat\.use_nodes\s*=\s*True", txt, flags=re.MULTILINE) and "node_tree" not in txt:
        return False, "sets mat.use_nodes=True without guarding node_tree"
    if re.search(r"\.eevee\.(?:use_bloom|use_gtao|use_ssr|shadow_method)\b", txt):
        return False, "uses removed Blender 3.x/4.1 EEVEE attribute (removed in Blender 5.3)"
    if re.search(r"inputs\[\s*['\"](?:Specular|Clearcoat|Subsurface)['\"]\s*\]", txt):
        return False, "uses deprecated Principled BSDF input (use Specular IOR Level / Coat Weight / Subsurface Weight)"
    if re.search(r"^\s*(?:import|from)\s+(?:requests|urllib|socket|http\.client)\b", txt, flags=re.MULTILINE):
        return False, "network imports are forbidden inside Blender scripts"
    try:
        ast.parse(txt)
        return True, "ok"
    except SyntaxError as exc:
        return False, f"Python SyntaxError: {exc.msg} (line {exc.lineno})"


def _validate_blender_script(code: str) -> bool:
    return _validate_blender_script_reason(code)[0]


def author_blender_script(
    scene: Dict[str, Any],
    topic: str,
    *,
    notes: str = "",
    settings_ctx: Optional[Mapping[str, Any]] = None,
    llm_complete_fn: Optional[Callable[..., str]] = None,
    idx: int = 0,
    allow_local_fallback: bool = True,
    allow_raw_ai_bpy: bool = False,
) -> Tuple[str, str]:
    """Author a cinematic Blender 5.3 ``bpy`` script for ``scene``.

    Default mode (``allow_raw_ai_bpy=False``): **AI-Directed Pro-Studio 3D** — asks
    AI to direct the scene's bespoke ``blender_layout``, ``blender_camera``,
    ``accent``/``secondary`` colors, and concise 3D node labels, then compiles those
    AI choices onto the verified Blender 5.3 EEVEE AgX studio rig (zero grey bricks,
    zero intersecting meshes, zero ``file_format='JPG'`` crashes!).
    Set ``allow_raw_ai_bpy=True`` only for explicit raw freeform ``bpy`` experiments.
    """
    sp = _scene_spec(scene, topic, idx)
    vd = scene.setdefault("visual_data", {})
    hcd = scene.setdefault("html_card_data", {})
    role_low = str(scene.get("role") or sp.get("role") or "content").strip().lower()
    director_cut = str((settings_ctx or {}).get("director_cut") or vd.get("director_cut") or "").strip()[:320]
    narration = " ".join(str(scene.get("narration") or "").split())[:200]
    code_line = " ".join(str(vd.get("code_line") or "").split())[:140]
    bl_layout = str((settings_ctx or {}).get("blender_layout") or scene.get("blender_layout") or vd.get("blender_layout") or choose_blender_layout(scene, idx))
    bl_cam = str((settings_ctx or {}).get("blender_camera") or scene.get("blender_camera") or vd.get("blender_camera") or choose_blender_camera_move(scene, idx))

    if not allow_raw_ai_bpy:
        _VALID_LAYOUTS = {"radial_3d_flythrough", "stack_hero", "vs_split_3d", "pipeline_ring_3d", "bar_chart_3d"}
        _VALID_CAMS = {"fly_through_tunnel", "rack_focus", "whip_pan", "crane_drop", "layer_explode", "fpv_swoop", "turntable", "dutch_impact"}
        if llm_complete_fn is not None:
            dir_prompt = (
                "You are a 3D Creative Director configuring a Blender 5.3 EEVEE Matte-Clay Studio scene.\n"
                f"TOPIC: {topic}\n"
                + (f"DIRECTOR CUT: {director_cut}\n" if director_cut else "")
                + f"SCENE {idx + 1} ({role_low}): {sp['title']} | NARRATION: {narration} | CURRENT BLOCKS: {json.dumps(sp['blocks'])}\n"
                "Choose the BEST, visually distinct 3D studio configuration as STRICT JSON ONLY:\n"
                '{"blender_layout":"radial_3d_flythrough|stack_hero|vs_split_3d|pipeline_ring_3d|bar_chart_3d",'
                '"blender_camera":"fly_through_tunnel|rack_focus|whip_pan|crane_drop|layer_explode|fpv_swoop|turntable|dutch_impact",'
                '"accent":"#RRGGBB","secondary":"#RRGGBB",'
                '"blocks":["short1","short2","short3","short4"]}\n'
                "Keep each block <= 16 chars and pick vivid high-contrast neon accents on obsidian dark studio. JSON only."
            )
            try:
                raw_dir = llm_complete_fn(dir_prompt, temperature=0.45)
                tx = str(raw_dir or "").strip()
                if tx.startswith("```"):
                    tx = re.sub(r"^```(?:json)?\s*|\s*```$", "", tx, flags=re.IGNORECASE | re.DOTALL).strip()
                si, ei = tx.find("{"), tx.rfind("}")
                if si != -1 and ei > si:
                    d_obj = json.loads(tx[si : ei + 1])
                    ly = str(d_obj.get("blender_layout") or "").strip().lower()
                    cm = str(d_obj.get("blender_camera") or "").strip().lower()
                    ac = str(d_obj.get("accent") or "").strip()
                    sc_col = str(d_obj.get("secondary") or "").strip()
                    blks = [str(x).strip()[:18] for x in (d_obj.get("blocks") or []) if str(x).strip()][:4]
                    if ly in _VALID_LAYOUTS:
                        scene["blender_layout"] = ly
                        vd["blender_layout"] = ly
                    if cm in _VALID_CAMS:
                        scene["blender_camera"] = cm
                        vd["blender_camera"] = cm
                    if re.match(r"^#[0-9a-fA-F]{6}$", ac):
                        vd["accent"] = ac
                    if re.match(r"^#[0-9a-fA-F]{6}$", sc_col):
                        vd.setdefault("palette_meta", {})["secondary"] = sc_col
                    if len(blks) >= 3:
                        vd["blocks"] = blks
            except Exception:
                pass
        code = generate_local_blender_script(scene, topic, idx)
        src = "ai_directed_3d" if llm_complete_fn is not None else "studio_5layout"
        vd["blender_py"] = code
        hcd["blender_py"] = code
        vd["ai_authored_blender_py"] = (src == "ai_directed_3d")
        hcd["ai_authored_blender_py"] = (src == "ai_directed_3d")
        vd["engine_source_blender_py"] = src
        hcd["engine_source_blender_py"] = src
        vd.pop("engine_author_error_blender_py", None)
        hcd.pop("engine_author_error_blender_py", None)
        return code, src
    if role_low == "hook":
        art_dir = "DRAMATIC 3D HOOK: giant floating beveled alert monolith / glowing split warning ring / broken vault core with pulsing rim lights."
    elif code_line:
        art_dir = f"3D CODE TABLET: floating tilted frosted obsidian tablet with glowing embossed 3D text `{code_line}` + illuminated server cylinder behind it."
    elif sp.get("metrics"):
        art_dir = f"3D BAR CHART STUDIO: sculpted beveled matte-clay rising 3D bars with glowing top caps & floating value labels for {json.dumps(sp['metrics'])}."
    elif role_low in ("summary", "cta"):
        art_dir = "3D RECAP PEDESTAL: circular tiered obsidian stage with 3-4 glowing matte-clay floating badges/pillars arranged in semicircle + golden rim lighting."
    elif any(k in f"{sp['title']} {narration}".lower() for k in ("security", "rbac", "audit", "pii", "encrypt", "lock", "shield", "safe")):
        art_dir = "3D SECURITY VAULT: faceted crystal/glass hexagonal shield monolith, glowing padlock torus rings, emerald laser rim lighting."
    else:
        art_dir = f"3D ARCHITECTURE STUDIO ({bl_layout}): sculpted multi-tier DB cylinders, matte-clay server racks, curved glowing Bezier conduits, and animated data packet spheres."
    code = ""
    src = ""
    last_err = ""
    if llm_complete_fn is not None:
        settings_str = json.dumps(dict(settings_ctx or {}), ensure_ascii=False)[:800]

        def _build_bl_prompt(retry_note: str = "") -> str:
            return (
                "You are a senior Blender 5.3 Technical Director & Claymorphism 3D Artist.\n"
                f"TOPIC: {topic}\n"
                + (f"DIRECTOR NOTES: {notes}\n" if notes else "")
                + (f"DIRECTOR CUT (EXECUTE THIS 3D STORY): {director_cut}\n" if director_cut else "")
                + (f"NARRATION: {narration}\n" if narration else "")
                + f"3D ART DIRECTION: {art_dir}\n"
                + (f"SYNCED STUDIO SETTINGS: {settings_str}\n" if settings_ctx else "")
                + f"SCENE {idx + 1} ({role_low}): {sp['title']} | BLOCKS: {json.dumps(sp['blocks'])} | LAYOUT: {bl_layout} | CAMERA: {bl_cam} | ACCENT: {sp['accent']} / {sp['secondary']}\n"
                "Write a COMPLETE, UNIQUE self-contained Blender 5.3 Python script returning STRICT JSON ONLY: "
                '{"blender_py": "<python source>"}\n'
                "HARD BLENDER 5.3 RULES:\n"
                "- Engine: 'BLENDER_EEVEE' (NEVER BLENDER_EEVEE_NEXT, NEVER scene.eevee.use_bloom / use_gtao / use_ssr / shadow_method!).\n"
                "- Principled BSDF names ONLY: 'Base Color', 'Metallic', 'Roughness', 'Coat Weight', 'Specular IOR Level', 'Subsurface Weight', 'Emission Color', 'Emission Strength' (NEVER legacy 'Clearcoat', 'Specular', 'Subsurface'!).\n"
                "- ALWAYS guard material nodes: `if getattr(mat, 'node_tree', None) is None: mat.use_nodes = True` and assign materials with `obj.data.materials.append(mat)` (NEVER `material_slots[0]`!).\n"
                "- NEVER invent `bpy.ops.mesh.primitive_plane_size =` or pass invalid kwargs.\n"
                "- Stage: dark reflective obsidian floor (ZERO grid lines!), 3-point + neon rim area lights, sculpted matte-clay beveled 3D objects, smooth camera motion.\n"
                "- Read env vars: NANOPRO_BLENDER_OUT (dir), NANOPRO_BLENDER_W, NANOPRO_BLENDER_H, NANOPRO_BLENDER_FRAMES, NANOPRO_BLENDER_FPS, NANOPRO_BLENDER_EXT ('PNG'/'JPG'), NANOPRO_BLENDER_SINGLE_P (if non-empty render 1 frame preview.png or preview.jpg).\n"
                "- CRITICAL file_format mapping: Blender expects 'JPEG' (NOT 'JPG'!) -> ALWAYS write `scene.render.image_settings.file_format = 'PNG' if EXT.upper() == 'PNG' else 'JPEG'` (NEVER `file_format = EXT`!).\n"
                "- Write frame_{f:04d}.<ext> and print(f'NP_FRAME_DONE {f+1} {TOTAL}', flush=True) after each frame.\n"
                "- No external files or network calls. Return JSON only.\n"
                + (f"FIX PREVIOUS VALIDATION ERROR: {retry_note}\n" if retry_note else "")
            )

        for attempt in range(3):
            try:
                def _bl_ok(raw_txt: str) -> bool:
                    t = str(raw_txt or "").strip()
                    if t.startswith("```"):
                        t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.IGNORECASE | re.DOTALL).strip()
                    si, ei = t.find("{"), t.rfind("}")
                    if si == -1 or ei <= si:
                        return False
                    try:
                        c = str(json.loads(t[si : ei + 1]).get("blender_py") or "").strip()
                    except Exception:
                        return False
                    return _validate_blender_script_reason(c)[0]

                try:
                    raw = llm_complete_fn(
                        _build_bl_prompt(last_err),
                        temperature=0.3 if attempt == 0 else 0.15,
                        validator=_bl_ok,
                        prefer_strong=(attempt >= 1),
                    )
                except TypeError:
                    raw = llm_complete_fn(_build_bl_prompt(last_err), temperature=0.3 if attempt == 0 else 0.15)
                txt = str(raw or "").strip()
                if txt.startswith("```"):
                    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.IGNORECASE | re.DOTALL).strip()
                s, e = txt.find("{"), txt.rfind("}")
                if s != -1 and e > s:
                    obj = json.loads(txt[s : e + 1])
                    cand = str(obj.get("blender_py") or "").strip()
                    ok, reason = _validate_blender_script_reason(cand)
                    if ok:
                        code = cand
                        src = "ai"
                        last_err = ""
                        break
                    last_err = reason
                else:
                    last_err = "Response did not contain valid JSON object"
            except Exception as exc:
                last_err = str(exc)[:180]

    if not code and allow_local_fallback:
        code = generate_local_blender_script(scene, topic, idx)
        src = "local_adapter"

    if code:
        vd["blender_py"] = code
        hcd["blender_py"] = code
        vd["ai_authored_blender_py"] = True
        hcd["ai_authored_blender_py"] = True
        vd["engine_source_blender_py"] = src
        hcd["engine_source_blender_py"] = src
        if src == "ai":
            vd.pop("engine_author_error_blender_py", None)
            hcd.pop("engine_author_error_blender_py", None)
        elif last_err:
            vd["engine_author_error_blender_py"] = last_err[:220]
            hcd["engine_author_error_blender_py"] = last_err[:220]
    return code, src


def _run_blender_process(
    exe: str,
    script_text: str,
    out_dir: Path,
    env_extra: Dict[str, str],
    *,
    cancel_event: Optional[threading.Event] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    timeout_sec: float = 180.0,
) -> Tuple[int, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(script_text)
        script_path = Path(tf.name)
    env = dict(os.environ)
    env.update(env_extra)
    env["NANOPRO_BLENDER_OUT"] = str(out_dir)

    cmd = [exe, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(script_path)]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=env,
    )
    q: Queue[Optional[str]] = Queue()
    tail: List[str] = []

    def _reader() -> None:
        try:
            if proc.stdout is not None:
                for line in proc.stdout:
                    q.put(line)
        finally:
            q.put(None)

    threading.Thread(target=_reader, name="nanopro-blender-log", daemon=True).start()
    started = time.monotonic()
    try:
        while True:
            if is_cancelled(cancel_event):
                proc.kill()
                proc.wait()
                raise RenderCancelled("Render stopped by user during Blender 3D render.")
            if (time.monotonic() - started) > timeout_sec:
                proc.kill()
                proc.wait()
                return -1, "Blender render timed out.\n" + "\n".join(tail[-12:])
            try:
                line = q.get(timeout=0.4)
            except Empty:
                if proc.poll() is not None:
                    break
                continue
            if line is None:
                break
            s = line.strip()
            if s:
                tail.append(s)
                tail = tail[-40:]
            if s.startswith("NP_FRAME_DONE"):
                parts = s.split()
                if len(parts) >= 3 and progress_callback:
                    try:
                        progress_callback(int(parts[1]), int(parts[2]))
                    except RenderCancelled:
                        proc.kill()
                        proc.wait()
                        raise
                    except Exception:
                        pass
        rc = proc.wait(timeout=10)
        return rc, "\n".join(tail[-20:])
    finally:
        try:
            script_path.unlink(missing_ok=True)
        except Exception:
            pass


def render_blender_preview_frame(
    script_text: str,
    *,
    width: int = 540,
    height: int = 960,
    progress_p: float = 0.55,
    samples: int = 8,
    timeout_sec: float = 90.0,
) -> Dict[str, Any]:
    """Render one live Blender 3D preview still from ``script_text``."""
    info = detect_blender()
    if not info.get("available"):
        return {"ok": False, "error": info.get("detail") or "Blender not available."}
    out_dir = OUTPUT_DIR / "blender_previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    for _old in out_dir.iterdir():
        if _old.is_file() and _old.suffix.lower() in {".jpg", ".jpeg", ".png"}:
            try:
                _old.unlink(missing_ok=True)
            except OSError:
                pass
    target = out_dir / "preview.jpg"
    # Pass 'JPEG' (never 'JPG') so AI scripts assigning EXT straight to file_format succeed 100%!
    rc, log_tail = _run_blender_process(
        info["path"],
        script_text,
        out_dir,
        {
            "NANOPRO_BLENDER_W": str(int(width)),
            "NANOPRO_BLENDER_H": str(int(height)),
            "NANOPRO_BLENDER_FRAMES": "1",
            "NANOPRO_BLENDER_FPS": "24",
            "NANOPRO_BLENDER_EXT": "JPEG",
            "NANOPRO_BLENDER_SAMPLES": str(max(4, int(samples))),
            "NANOPRO_BLENDER_SINGLE_P": f"{max(0.0, min(1.0, float(progress_p))):.3f}",
        },
        timeout_sec=timeout_sec,
    )
    found: Optional[Path] = None
    for cand_name in ("preview.jpg", "preview.jpeg", "preview.png", "frame_0000.jpg", "frame_0000.jpeg", "frame_0000.png", "frame_0001.jpg", "frame_0001.png"):
        cp = out_dir / cand_name
        if cp.is_file() and cp.stat().st_size > 1000:
            found = cp
            break
    if found is None:
        fresh_imgs = sorted(
            [p for p in out_dir.iterdir() if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"} and p.stat().st_size > 1000],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if fresh_imgs:
            found = fresh_imgs[0]
    if rc == 0 and found is not None:
        if found != target:
            try:
                from PIL import Image as _PILImg
                _PILImg.open(found).convert("RGB").save(target, format="JPEG", quality=92)
                return {"ok": True, "path": str(target), "version": info["version"], "log": log_tail}
            except Exception:
                return {"ok": True, "path": str(found), "version": info["version"], "log": log_tail}
        return {"ok": True, "path": str(target), "version": info["version"], "log": log_tail}
    return {"ok": False, "error": f"Blender exited with code {rc}", "log": log_tail}


def render_blender_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int = 4,
    *,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    frame_ext: str = "jpg",
    cancel_event: Optional[threading.Event] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> List[Path]:
    """Render deterministic Blender 3D frames for one scene into ``scene_XX_frames``."""
    info = detect_blender()
    if not info.get("available"):
        raise RuntimeError(info.get("detail") or "Blender is not installed on this host.")

    duration = max(0.2, float(scene.get("audio_duration_sec") or scene.get("duration") or 2.5))
    target_frames = max(1, round(duration * max(1, int(fps))))
    key_frames = max(4, min(target_frames, min(8, max(4, round(duration * 1.5)))))
    ext = "png" if str(frame_ext).lower() == "png" else "jpg"
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    if out_dir.exists():
        for old_f in out_dir.glob("frame_*.*"):
            old_f.unlink(missing_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    render_dir = out_dir / "_blender_keys"
    if render_dir.exists():
        shutil.rmtree(render_dir, ignore_errors=True)
    render_dir.mkdir(parents=True, exist_ok=True)

    vd = scene.get("visual_data") or {}
    hcd = scene.get("html_card_data") or {}
    script = str(hcd.get("blender_py") or vd.get("blender_py") or "").strip()
    if not _validate_blender_script(script):
        script = generate_local_blender_script(scene, str(vd.get("title") or ""), scene_idx - 1)

    def _on_key(cur: int, tot: int) -> None:
        if progress_callback:
            mapped = max(1, min(target_frames, int(round((cur / max(1, tot)) * target_frames))))
            progress_callback(mapped, target_frames)

    env_cfg = {
        "NANOPRO_BLENDER_W": str(min(720, int(width))),
        "NANOPRO_BLENDER_H": str(min(1280, int(height))),
        "NANOPRO_BLENDER_FRAMES": str(key_frames),
        "NANOPRO_BLENDER_FPS": str(max(1, int(fps))),
        "NANOPRO_BLENDER_EXT": "PNG" if ext == "png" else "JPG",
        "NANOPRO_BLENDER_SAMPLES": "8",
        "NANOPRO_BLENDER_SINGLE_P": "",
    }
    rc, log_tail = _run_blender_process(
        info["path"], script, render_dir, env_cfg,
        cancel_event=cancel_event, progress_callback=_on_key, timeout_sec=240.0,
    )
    keys = sorted(render_dir.glob(f"frame_*.{ext}"))
    if rc != 0 or not keys:
        safe_script = generate_local_blender_script(scene, str(vd.get("title") or ""), scene_idx - 1)
        if safe_script != script:
            for f in render_dir.glob("*"):
                f.unlink(missing_ok=True)
            rc, log_tail = _run_blender_process(
                info["path"], safe_script, render_dir, env_cfg,
                cancel_event=cancel_event, progress_callback=_on_key, timeout_sec=240.0,
            )
            keys = sorted(render_dir.glob(f"frame_*.{ext}"))
    if not keys:
        raise RuntimeError(f"Blender 3D failed for scene {scene_idx} (rc={rc}):\n{log_tail}")

    from PIL import Image
    out_paths: List[Path] = []
    for f in range(target_frames):
        if is_cancelled(cancel_event):
            raise RenderCancelled("Render stopped by user during Blender frame expansion.")
        k_idx = min(len(keys) - 1, int(round((f / max(1, target_frames - 1)) * (len(keys) - 1))))
        dst = out_dir / f"frame_{f:04d}.{ext}"
        src = keys[k_idx]
        if int(width) != min(720, int(width)) or int(height) != min(1280, int(height)):
            with Image.open(src) as im:
                resized = im.resize((int(width), int(height)), Image.Resampling.LANCZOS)
                resized.save(dst, quality=92 if ext == "jpg" else None)
        else:
            shutil.copy2(src, dst)
        out_paths.append(dst)
    shutil.rmtree(render_dir, ignore_errors=True)
    return out_paths
