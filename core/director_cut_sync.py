"""Structured Director Cut / Visual Script parser, cache-scrubber & preview helpers.

Ensures edits inside NanoPro's ``🎬 Director Cut / Visual Script`` tab actually
mutate scene fields (``director_cut``, ``title``, ``subtitle``, ``blocks``,
``code_line``, ``active_engines``, ``visual_plan``, ``accent``/``secondary``),
invalidate stale engine code & preview files, and respect the active Visual
Dimension (``2d`` / ``2.5d`` / ``3d``).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_THREE_D_ENGINES = {"three", "babylon", "r3f", "zdog", "blender_py"}
_KNOWN_ENGINES = {
    "glsl", "webgpu", "regl", "three", "babylon", "r3f", "zdog",
    "d3", "echarts", "chartjs", "plotly", "oplot", "tremor",
    "mermaid", "cytoscape", "flow", "graphviz", "vis", "sigma", "litegraph",
    "canvas", "gsap", "framermotion", "anime", "popmotion", "theatre", "autoanimate",
    "rive", "typed", "particles", "rough", "two", "matter", "rapier",
    "p5", "fabric", "konva", "pts", "paper", "svgjs", "hljs",
    "lucide", "simpleicons", "skillicons", "magicui", "blender_py",
}


def scene_preview_signature(scene: Mapping[str, Any], visual_dimension: str = "2.5d") -> str:
    """Stable hash of every visual property that affects a scene's rendered preview."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    hcd = scene.get("html_card_data") if isinstance(scene.get("html_card_data"), Mapping) else {}
    act = list(hcd.get("active_engines") or vd.get("active_engines") or [])
    ek = "blender_py" if bool(scene.get("use_blender_3d") or vd.get("use_blender_3d")) else (str(act[0]).lower() if act else "")
    code_snip = str(hcd.get(ek) or vd.get(ek) or "")
    payload = {
        "dim": str(visual_dimension or "2.5d"),
        "rev": int(scene.get("director_cut_rev") or 0),
        "title": str(vd.get("title") or scene.get("title") or ""),
        "subtitle": str(vd.get("subtitle") or ""),
        "blocks": vd.get("blocks") or [],
        "code_line": str(vd.get("code_line") or ""),
        "director_cut": str(vd.get("director_cut") or ""),
        "active": act,
        "use_bl": bool(scene.get("use_blender_3d") or vd.get("use_blender_3d")),
        "bl_layout": str(scene.get("blender_layout") or vd.get("blender_layout") or ""),
        "bl_camera": str(scene.get("blender_camera") or vd.get("blender_camera") or ""),
        "accent": str(vd.get("accent") or ""),
        "vp": vd.get("visual_plan") or {},
        "code_hash": hashlib.sha1(code_snip.encode("utf-8")).hexdigest()[:12],
    }
    return hashlib.sha1(json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:12]


def purge_scene_preview_files(preview_dir: Path, scene_idx: Optional[int] = None) -> int:
    """Delete cached single-scene preview JPEGs/PNGs from disk."""
    if not preview_dir or not preview_dir.is_dir():
        return 0
    removed = 0
    patterns = (
        [f"*scene_{scene_idx + 1:02d}*.*"]
        if scene_idx is not None
        else ["*.jpg", "*.jpeg", "*.png"]
    )
    for pat in patterns:
        for fp in preview_dir.glob(pat):
            try:
                if fp.is_file():
                    fp.unlink()
                    removed += 1
            except OSError:
                pass
    return removed


def apply_director_cut_edits(
    scenes: List[Dict[str, Any]],
    edited_text: str,
    *,
    visual_dimension: str = "2.5d",
    blender_connected: bool = False,
    preview_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Parse edited Director Cut blocks and apply ALL real changes back onto ``scenes``.

    Invalidates cached engine code + preview files on every modified scene so the
    very next Preview / Render reflects the edit instead of stale cached code.
    """
    _vdim = str(visual_dimension or "2.5d").strip().lower()
    if _vdim not in {"2d", "2.5d", "3d"}:
        _vdim = "2.5d"
    allow_bl = (_vdim == "3d") and bool(blender_connected)
    updated: List[int] = []
    changed_engines: Dict[int, str] = {}
    blocked_3d_notes: List[str] = []

    raw_blocks = re.split(r"(?=\[D\d+\s*\|)", str(edited_text or "").strip())
    for blk in raw_blocks:
        blk = blk.strip()
        if not blk:
            continue
        m_hdr = re.match(r"^\[D(\d+)\s*\|[^\]]*\]", blk)
        if not m_hdr:
            continue
        idx = int(m_hdr.group(1)) - 1
        if not (0 <= idx < len(scenes)):
            continue
        sc = scenes[idx]
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        before_sig = scene_preview_signature(sc, _vdim)

        # 1) Multi-line DIRECTOR CUT (reads from "DIRECTOR CUT:" through end of block)
        m_dc = re.search(r"DIRECTOR CUT:\s*(.+)$", blk, flags=re.DOTALL)
        if m_dc:
            new_dc = " ".join(line.strip() for line in m_dc.group(1).splitlines() if line.strip())
            if new_dc:
                vd["director_cut"] = new_dc
                vd["semantic_visual_brief"] = new_dc

        # 2) ON-SCREEN ELEMENTS: Headline / Subtitle / Boxes / Code
        m_el = re.search(r"^ON-SCREEN ELEMENTS:\s*(.+)$", blk, flags=re.MULTILINE)
        if m_el:
            el_line = m_el.group(1).strip()
            m_t = re.search(r"Headline:\s*'([^']*)'", el_line)
            if m_t and m_t.group(1).strip():
                nt = m_t.group(1).strip()
                vd["title"] = nt
                sc["title"] = nt
                hcd["title"] = nt
            m_s = re.search(r"Subtitle:\s*'([^']*)'", el_line)
            if m_s:
                vd["subtitle"] = m_s.group(1).strip()
            m_b = re.search(r"Boxes:\s*([^|\n]+)", el_line)
            if m_b:
                new_boxes = [x.strip() for x in m_b.group(1).split(",") if x.strip()][:4]
                if new_boxes:
                    vd["blocks"] = new_boxes
            m_c = re.search(r"Code:\s*`([^`]*)`", el_line)
            if m_c:
                vd["code_line"] = m_c.group(1).strip()

        # 3) COLOR PALETTE hex colors
        m_cp = re.search(r"^COLOR PALETTE:\s*(.+)$", blk, flags=re.MULTILINE)
        if m_cp:
            hexes = re.findall(r"#[0-9a-fA-F]{6}", m_cp.group(1))
            if len(hexes) >= 1:
                vd["accent"] = hexes[0]
            if len(hexes) >= 2:
                vd["secondary"] = hexes[1]
            if len(hexes) >= 3:
                vd["accent3"] = hexes[2]

        # 4) TOPOLOGY & FX
        m_tf = re.search(r"^TOPOLOGY & FX:\s*(.+)$", blk, flags=re.MULTILINE)
        if m_tf:
            tf_line = m_tf.group(1).strip()
            vp = dict(vd.get("visual_plan") or {})
            parts = [p.strip() for p in tf_line.split("|")]
            if parts and parts[0] and ":" not in parts[0]:
                vp["topology"] = parts[0]
            for part in parts[1:]:
                if part.lower().startswith("motion:"):
                    vp["motion_style"] = part.split(":", 1)[1].strip()
                elif part.lower().startswith("transition:"):
                    vp["entry_transition"] = part.split(":", 1)[1].strip()
                    vd["entry_transition"] = vp["entry_transition"]
                elif part.lower().startswith("effect:"):
                    vp["visual_effect"] = part.split(":", 1)[1].strip()
                    vd["visual_effect"] = vp["visual_effect"]
            vd["visual_plan"] = vp

        # 5) ENGINE & CAMERA (explicit engine swap or Blender layout/cam update)
        m_eng = re.search(r"^ENGINE & CAMERA:\s*(.+)$", blk, flags=re.MULTILINE)
        if m_eng:
            eng_line = m_eng.group(1).strip()
            low_eng = eng_line.lower()
            cur_act = list(hcd.get("active_engines") or vd.get("active_engines") or [])
            cur_ek = "blender_py" if bool(sc.get("use_blender_3d") or vd.get("use_blender_3d")) else (str(cur_act[0]).lower() if cur_act else "glsl")
            new_ek = cur_ek
            m_adv = re.search(r"advance engine:\s*([a-z0-9_]+)", low_eng)
            if "blender" in low_eng:
                if allow_bl:
                    new_ek = "blender_py"
                    m_bl_p = re.search(r"\(([^/)]+)/([^)]+)\)", eng_line)
                    if m_bl_p:
                        bl_l = m_bl_p.group(1).strip()
                        bl_c = m_bl_p.group(2).strip()
                        sc["blender_layout"] = bl_l
                        vd["blender_layout"] = bl_l
                        sc["blender_camera"] = bl_c
                        vd["blender_camera"] = bl_c
                else:
                    blocked_3d_notes.append(f"S{idx+1}: Blender blocked in {_vdim.upper()} mode")
                    new_ek = "mermaid" if cur_ek in _THREE_D_ENGINES else cur_ek
            elif m_adv and m_adv.group(1) in _KNOWN_ENGINES:
                cand = m_adv.group(1)
                if _vdim in {"2d", "2.5d"} and cand in _THREE_D_ENGINES:
                    blocked_3d_notes.append(f"S{idx+1}: {cand} blocked in {_vdim.upper()} mode")
                    new_ek = "mermaid"
                else:
                    new_ek = cand
            if new_ek == "blender_py" and allow_bl:
                sc["use_blender_3d"] = True
                vd["use_blender_3d"] = True
                hcd["use_blender_3d"] = True
                vd["active_engines"] = ["blender_py"]
                hcd["active_engines"] = ["blender_py"]
            elif new_ek != "blender_py":
                sc["use_blender_3d"] = False
                vd["use_blender_3d"] = False
                hcd["use_blender_3d"] = False
                vd["active_engines"] = [new_ek]
                hcd["active_engines"] = [new_ek]
                for k in ("blender_py", "ai_authored_blender_py", "engine_source_blender_py", "engine_author_error_blender_py"):
                    sc.pop(k, None)
                    vd.pop(k, None)
                    hcd.pop(k, None)
            if new_ek != cur_ek:
                changed_engines[idx] = new_ek

        after_sig = scene_preview_signature(sc, _vdim)
        if after_sig != before_sig:
            sc["director_cut_rev"] = int(sc.get("director_cut_rev") or 0) + 1
            # Invalidate old authored code for the active engine so stale code NEVER lingers!
            cur_act_u = list(hcd.get("active_engines") or vd.get("active_engines") or [])
            ek_u = "blender_py" if bool(sc.get("use_blender_3d") or vd.get("use_blender_3d")) else (str(cur_act_u[0]).lower() if cur_act_u else "")
            if ek_u:
                for store in (vd, hcd):
                    store.pop(ek_u, None)
                    store.pop(f"ai_authored_{ek_u}", None)
                    store.pop(f"engine_source_{ek_u}", None)
                    store.pop(f"engine_author_error_{ek_u}", None)
                changed_engines[idx] = ek_u
            if preview_dir is not None:
                purge_scene_preview_files(preview_dir, scene_idx=idx)
            updated.append(idx)

    return {
        "updated_indices": updated,
        "updated_count": len(updated),
        "changed_engines": changed_engines,
        "blocked_3d_notes": blocked_3d_notes,
    }
