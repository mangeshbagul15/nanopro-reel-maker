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
                timeout=8,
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
    title = " ".join(str(hcd.get("title") or vd.get("title") or scene.get("title") or topic or f"Scene {idx+1}").split())[:36]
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
    domain = str(vd.get("domain") or topic).lower()
    accent = str(vd.get("accent") or "").strip()
    if not re.match(r"^#[0-9a-fA-F]{6}$", accent):
        accent = (
            "#38bdf8" if any(k in domain for k in ("data", "sql", "kafka", "spark", "snowflake", "etl", "warehouse"))
            else "#a855f7" if any(k in domain for k in ("ai", "ml", "llm", "rag", "vector", "agent"))
            else "#34d399" if any(k in domain for k in ("security", "auth", "pii", "encrypt", "audit"))
            else "#60a5fa"
        )
    sec = "#a855f7" if accent == "#38bdf8" else "#38bdf8"
    return {"title": title, "blocks": blocks, "accent": accent, "secondary": sec, "idx": idx}


def generate_local_blender_script(
    scene: Mapping[str, Any],
    topic: str = "",
    idx: int = 0,
) -> str:
    """Generate a clean, Blender 5.3-compatible, topic-driven 3D EEVEE script."""
    sp = _scene_spec(scene, topic, idx)
    c1 = _hex_to_linear_rgb(sp["accent"], (0.04, 0.49, 0.92))
    c2 = _hex_to_linear_rgb(sp["secondary"], (0.38, 0.08, 0.91))
    c3 = _hex_to_linear_rgb("#34d399", (0.03, 0.65, 0.25))
    title_lit = json.dumps(sp["title"])
    blocks_lit = json.dumps(sp["blocks"])
    return f'''# NanoPro Blender 5.3 (BLENDER_EEVEE) 3D Scene Script
# Scene {idx + 1}: {sp["title"]}
import math
import os
import bpy

# Reset scene cleanly
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

out_dir = os.environ.get("NANOPRO_BLENDER_OUT", ".")
os.makedirs(out_dir, exist_ok=True)
W = int(os.environ.get("NANOPRO_BLENDER_W", "540"))
H = int(os.environ.get("NANOPRO_BLENDER_H", "960"))
TOTAL = max(1, int(os.environ.get("NANOPRO_BLENDER_FRAMES", "12")))
FPS = max(1, int(os.environ.get("NANOPRO_BLENDER_FPS", "24")))
EXT = os.environ.get("NANOPRO_BLENDER_EXT", "JPG").upper()
SAMPLES = max(4, int(os.environ.get("NANOPRO_BLENDER_SAMPLES", "8")))
SINGLE_P = os.environ.get("NANOPRO_BLENDER_SINGLE_P", "")

# Configure Blender 5.3 EEVEE
engines = [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]
scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else engines[0]
scene.render.resolution_x = W
scene.render.resolution_y = H
scene.render.resolution_percentage = 100
scene.render.fps = FPS
scene.render.image_settings.file_format = "PNG" if EXT == "PNG" else "JPEG"
if hasattr(scene.eevee, "taa_render_samples"):
    scene.eevee.taa_render_samples = SAMPLES
scene.frame_start = 1
scene.frame_end = TOTAL

# Dark Obsidian Studio World
world = bpy.data.worlds.new("NPWorld")
scene.world = world
if getattr(world, "node_tree", None):
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.008, 0.014, 0.032, 1.0)
        bg.inputs[1].default_value = 1.0

def make_mat(name, rgb, emit_strength=0.0, metallic=0.35, roughness=0.28):
    mat = bpy.data.materials.new(name)
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat

def add_label(text, loc, size=0.32, color=(0.95, 0.97, 1.0), emit=2.2):
    curve = bpy.data.curves.new(name="Txt", type="FONT")
    curve.body = str(text)
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.extrude = 0.025
    obj = bpy.data.objects.new("Label", curve)
    scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    obj.data.materials.append(make_mat("TxtMat", color, emit_strength=emit, metallic=0.0, roughness=0.3))
    return obj

TITLE = {title_lit}
BLOCKS = {blocks_lit}
PALETTE = [{c1}, {c2}, {c3}, {c1}]

# Title heading floating in top safe zone
add_label(TITLE, (0.0, -0.1, 3.05), size=0.34, color=(0.92, 0.96, 1.0), emit=2.6)

# Subtle glowing orbital ring framed behind the nodes
bpy.ops.mesh.primitive_torus_add(major_radius=2.65, minor_radius=0.032, location=(0.0, 0.95, 0.15))
ring = bpy.context.active_object
ring.rotation_euler = (1.32, 0.0, 0.0)
ring.data.materials.append(make_mat("RingMat", PALETTE[0], emit_strength=2.4, metallic=0.6, roughness=0.22))

# Build topic-driven 3D node blocks + connecting conduits
n = len(BLOCKS)
nodes = []
y_positions = [1.65 - i * (3.1 / max(1, n - 1)) for i in range(n)] if n > 1 else [0.1]
for i, label in enumerate(BLOCKS):
    x = (-0.72 if i % 2 == 0 else 0.72) if n >= 3 else 0.0
    z = y_positions[i]
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, 0.0, z))
    cube = bpy.context.active_object
    cube.scale = (1.58, 0.36, 0.54)
    bpy.ops.object.modifier_add(type="BEVEL")
    cube.modifiers["Bevel"].width = 0.075
    cube.modifiers["Bevel"].segments = 4
    cube.data.materials.append(make_mat(f"Node{{i}}", PALETTE[i % len(PALETTE)], emit_strength=0.65, metallic=0.35, roughness=0.28))
    lbl_obj = add_label(label, (x, -0.45, z), size=0.19, color=(1.0, 1.0, 1.0), emit=2.6)
    nodes.append((cube, lbl_obj, (x, 0.0, z)))
    if i > 0:
        px, py, pz = nodes[i - 1][2]
        mid = ((px + x) * 0.5, 0.05, (pz + z) * 0.5)
        vec = (x - px, 0.0, z - pz)
        length = math.sqrt(vec[0]**2 + vec[2]**2)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=length, location=mid)
        pipe = bpy.context.active_object
        pipe.rotation_euler = (0.0, math.atan2(vec[0], vec[2]), 0.0)
        pipe.data.materials.append(make_mat(f"Pipe{{i}}", PALETTE[1], emit_strength=2.2, metallic=0.2, roughness=0.2))

# Traveling glowing data packet sphere
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.19, location=(0.0, -0.22, 1.5))
packet = bpy.context.active_object
packet.data.materials.append(make_mat("PacketMat", (1.0, 1.0, 1.0), emit_strength=8.0, metallic=0.0, roughness=0.1))

# Three-point cinematic studio lighting
for lname, loc, energy, col, sz in [
    ("Key", (4.5, -5.5, 5.2), 950, (0.85, 0.94, 1.0), 4.0),
    ("Fill", (-4.8, -3.5, 1.2), 520, PALETTE[0], 3.5),
    ("Rim", (0.2, 4.5, 4.0), 820, PALETTE[1], 4.5),
]:
    ld = bpy.data.lights.new(lname, type="AREA")
    ld.energy = energy
    ld.color = col
    ld.size = sz
    lo = bpy.data.objects.new(lname, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    direction = (0.0 - loc[0], 0.0 - loc[1], 0.2 - loc[2])
    # Point light toward origin
    from mathutils import Vector
    lo.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()

# Camera
cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 38.0
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

from mathutils import Vector

def set_pose(p):
    p = max(0.0, min(1.0, float(p)))
    ang = (p - 0.5) * 0.52
    dist = 9.2 - math.sin(p * math.pi) * 1.15
    cam.location = (math.sin(ang) * dist, -math.cos(ang) * dist, 0.35 + math.sin(p * math.pi) * 0.35)
    look = Vector((0.0, 0.0, 0.25)) - cam.location
    cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    ring.rotation_euler = (1.32, 0.0, p * math.pi * 2.0)
    for i, (cube, lbl_obj, base) in enumerate(nodes):
        dz = math.sin(p * math.pi * 2.0 + i * 1.1) * 0.09
        cube.location = (base[0], base[1], base[2] + dz)
        lbl_obj.location = (base[0], -0.45, base[2] + dz)
    # Move packet along node chain
    if len(nodes) > 1:
        seg = p * (len(nodes) - 1)
        si = min(len(nodes) - 2, int(seg))
        frac = seg - si
        a, b = nodes[si][2], nodes[si + 1][2]
        packet.location = (
            a[0] + (b[0] - a[0]) * frac,
            -0.28,
            a[2] + (b[2] - a[2]) * frac,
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


def _validate_blender_script(code: str) -> bool:
    txt = str(code or "").strip()
    if len(txt) < 120 or "import bpy" not in txt or "render" not in txt:
        return False
    try:
        ast.parse(txt)
        return True
    except SyntaxError:
        return False


def author_blender_script(
    scene: Dict[str, Any],
    topic: str,
    *,
    notes: str = "",
    settings_ctx: Optional[Mapping[str, Any]] = None,
    llm_complete_fn: Optional[Callable[..., str]] = None,
    idx: int = 0,
    allow_local_fallback: bool = True,
) -> Tuple[str, str]:
    """Author a Blender 5.3 ``bpy`` script via AI (with local fallback)."""
    sp = _scene_spec(scene, topic, idx)
    vd = scene.setdefault("visual_data", {})
    hcd = scene.setdefault("html_card_data", {})
    code = ""
    src = ""
    if llm_complete_fn is not None:
        settings_str = json.dumps(dict(settings_ctx or {}), ensure_ascii=False)[:800]
        prompt = (
            "You are a senior Blender 5.3 Technical Director & Python (bpy) artist.\n"
            f"TOPIC: {topic}\n"
            + (f"DIRECTOR NOTES: {notes}\n" if notes else "")
            + (f"SYNCED STUDIO SETTINGS: {settings_str}\n" if settings_ctx else "")
            + f"SCENE {idx + 1}: {sp['title']} | BLOCKS: {json.dumps(sp['blocks'])} | ACCENT: {sp['accent']}\n"
            "Write a COMPLETE self-contained Blender 5.3 Python script returning STRICT JSON ONLY: "
            '{"blender_py": "<python source>"}\n'
            "HARD RULES:\n"
            "- Use Blender 5.3 API: engine 'BLENDER_EEVEE' (never BLENDER_EEVEE_NEXT), avoid deprecated Material.use_nodes=True when node_tree exists.\n"
            "- Read env vars: NANOPRO_BLENDER_OUT (dir), NANOPRO_BLENDER_W, NANOPRO_BLENDER_H, NANOPRO_BLENDER_FRAMES, NANOPRO_BLENDER_FPS, NANOPRO_BLENDER_EXT ('PNG'/'JPG'), NANOPRO_BLENDER_SINGLE_P (if non-empty render 1 frame preview.<ext>).\n"
            "- Build crisp 3D meshes representing THIS scene's exact concept + glowing materials + camera + area lights + clean dark world.\n"
            "- Write frame_{f:04d}.<ext> and print(f'NP_FRAME_DONE {f+1} {TOTAL}', flush=True) after each frame.\n"
            "- No external files or network calls. Return JSON only."
        )
        try:
            raw = llm_complete_fn(prompt, temperature=0.25)
            txt = str(raw or "").strip()
            if txt.startswith("```"):
                txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.IGNORECASE | re.DOTALL).strip()
            s, e = txt.find("{"), txt.rfind("}")
            if s != -1 and e > s:
                obj = json.loads(txt[s : e + 1])
                cand = str(obj.get("blender_py") or "").strip()
                if _validate_blender_script(cand):
                    code = cand
                    src = "ai"
        except Exception:
            pass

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

    cmd = [exe, "--background", "--factory-startup", "--python", str(script_path)]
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
    timeout_sec: float = 90.0,
) -> Dict[str, Any]:
    """Render one live Blender 3D preview still from ``script_text``."""
    info = detect_blender()
    if not info.get("available"):
        return {"ok": False, "error": info.get("detail") or "Blender not available."}
    out_dir = OUTPUT_DIR / "blender_previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "preview.jpg"
    target.unlink(missing_ok=True)
    rc, log_tail = _run_blender_process(
        info["path"],
        script_text,
        out_dir,
        {
            "NANOPRO_BLENDER_W": str(int(width)),
            "NANOPRO_BLENDER_H": str(int(height)),
            "NANOPRO_BLENDER_FRAMES": "1",
            "NANOPRO_BLENDER_FPS": "24",
            "NANOPRO_BLENDER_EXT": "JPG",
            "NANOPRO_BLENDER_SAMPLES": "8",
            "NANOPRO_BLENDER_SINGLE_P": f"{max(0.0, min(1.0, float(progress_p))):.3f}",
        },
        timeout_sec=timeout_sec,
    )
    if rc == 0 and target.is_file() and target.stat().st_size > 1000:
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
    # Render a smooth 3D keyframe sequence (max 18 unique EEVEE frames per scene
    # on laptop hardware) and expand cleanly to exact timeline frame count so
    # Blender renders stay snappy while remaining motion-smooth & voice-synced.
    key_frames = max(4, min(target_frames, max(6, min(18, round(duration * 4)))))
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
        "NANOPRO_BLENDER_SAMPLES": "6",
        "NANOPRO_BLENDER_SINGLE_P": "",
    }
    rc, log_tail = _run_blender_process(
        info["path"], script, render_dir, env_cfg,
        cancel_event=cancel_event, progress_callback=_on_key, timeout_sec=240.0,
    )
    keys = sorted(render_dir.glob(f"frame_*.{ext}"))
    if (rc != 0 or not keys):
        # Retry once with verified local Blender 5.3 scene generator if AI code errored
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

    # Expand rendered keyframes cleanly to exact target_frames matching audio duration.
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
