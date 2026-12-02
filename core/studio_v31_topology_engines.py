"""
Studio V31 — High-Detail 2.5D Topology Engines with Live Communication Nodes & Packets.

Renders the remaining 112+ specialized archetypes in our 222-archetype 14-pillar library
via 9 distinct, richly annotated 2.5D isometric SVG topologies:
  1. `comm_mesh`: Hub-and-spoke / peer-to-peer communication nodes with traveling packets
  2. `sequence_bus`: Bi-directional protocol handshake timelines with animated packet orbs
  3. `ring_cycle`: 360-degree distributed / lifecycle ring with node telemetry & rotating pulse
  4. `matrix`: 4x4 / 3x3 cyber matrix (cost/cache/table/heatmap) with cell status badges
  5. `hierarchy_tree`: Multi-level parent->branch->leaf cascade tree with pruned/hot branches
  6. `concentric`: Layered isometric defense / isolation rings with inward/outward beam
  7. `gate_shield`: Cylinder/source -> holographic shield wall -> pass vs quarantine lanes
  8. `split_compare`: Left bottleneck/legacy vs right optimized architecture race bars
  9. `isometric_pipe`: 3D beveled vertical pipeline slabs with traveling data packets & formula bar

Zero heavy CSS blur filters (fast 4K rendering), full data-driven labels from `visual_data`.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List

from core.studio_v31_catalog_220 import infer_topology_spec


def _pkt(x1: int, y1: int, x2: int, y2: int, col: str, phase: float = 0.0) -> str:
    return (
        f'<circle cx="{x1}" cy="{y1}" r="8" fill="{col}" stroke="#FFF" stroke-width="1.8" '
        f'data-pkt="{x1},{y1},{x2},{y2},{phase:.2f}"/>'
    )


def render_topology_archetype(
    arch: str,
    vd: Dict[str, Any],
    acc: str,
    esc: Callable[[Any], str],
    l_lbl: str,
    r_lbl: str,
    gate_lbl: str,
) -> str:
    """Render any archetype in the 220+ catalog via its mapped 2.5D isometric topology."""
    spec = infer_topology_spec(arch)
    topo = str(vd.get("morph_style") or spec["topology"])
    title = esc(str(vd.get("gate_label") or spec["title"])[:28])
    formula = esc(str(vd.get("formula") or spec["formula"])[:46])

    raw_slabs = [str(s).strip() for s in (vd.get("slabs") or []) if str(s).strip()]
    slabs = (raw_slabs if len(raw_slabs) >= 3 else spec["default_slabs"])[:5]
    raw_rows = [r for r in (vd.get("rows") or []) if isinstance(r, dict)]
    rows = raw_rows[:4] if raw_rows else [
        {"id": "01", "k": slabs[0][:16], "v": "ACTIVE ✓", "status": "pass"},
        {"id": "02", "k": slabs[1][:16], "v": "VERIFIED ✓", "status": "pass"},
        {"id": "03", "k": slabs[2][:16], "v": "GUARDED", "status": "drop"},
        {"id": "04", "k": slabs[-1][:16], "v": "OPTIMAL ✓", "status": "pass"},
    ]

    # 1. COMMUNICATION MESH (Multi-node hub + traveling live packets strictly on connector lines behind cards)
    if topo == "comm_mesh":
        coords = [(185, 185), (755, 185), (185, 585), (755, 585)]
        lines, cards, pkts = [], [], []
        for i, (cx, cy) in enumerate(coords):
            r = rows[i % len(rows)]
            bad = str(r.get("status", "")).lower() in ("drop", "fail")
            c = "#F43F5E" if bad else ("#22D3EE" if i % 2 == 0 else "#10B981")
            k_txt = esc(str(r.get("k") or slabs[i % len(slabs)])[:18])
            v_txt = esc(str(r.get("v") or "SYNC ✓")[:18])
            lines.append(f'<line x1="470" y1="385" x2="{cx}" y2="{cy}" stroke="{c}" stroke-width="4" stroke-dasharray="10 6" data-scan="line" data-rev="{0.10+i*0.10:.2f}"/>')
            pkts.append(_pkt(470, 385, cx, cy, c, i * 0.22))
            cards.append(
                f'<g data-rev="{0.12 + i * 0.12:.2f}">'
                f'<polygon points="{cx-140},{cy+56} {cx+150},{cy+56} {cx+138},{cy+68} {cx-152},{cy+68}" fill="#040D1E" stroke="{c}" stroke-width="1.8"/>'
                f'<rect x="{cx-150}" y="{cy-56}" width="300" height="112" rx="18" fill="#0B1E3D" stroke="{c}" stroke-width="3"/>'
                f'<text x="{cx}" y="{cy-6}" text-anchor="middle" fill="#F8FAFC" font-size="20" font-weight="900" font-family="Consolas,monospace">{k_txt}</text>'
                f'<text x="{cx}" y="{cy+32}" text-anchor="middle" fill="{c}" font-size="18" font-weight="800" font-family="Consolas,monospace">{v_txt}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="64" text-anchor="middle" fill="{acc}" font-size="22" font-weight="900" font-family="Consolas,monospace">{title}</text>
            {"".join(lines)}{"".join(pkts)}{"".join(cards)}
            <g data-rev="0.06">
              <polygon points="470,285 590,385 470,485 350,385" fill="#130E36" stroke="{acc}" stroke-width="4"/>
              <text x="470" y="382" text-anchor="middle" fill="#FFF" font-size="19" font-weight="900" font-family="Consolas,monospace">{esc(l_lbl[:14])}</text>
              <text x="470" y="410" text-anchor="middle" fill="{acc}" font-size="16" font-weight="800" font-family="Consolas,monospace">COMM HUB</text>
            </g>
            <rect x="135" y="705" width="670" height="52" rx="12" fill="#071329" stroke="#38BDF8" stroke-width="2" data-rev="0.58"/>
            <text x="470" y="739" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">{formula}</text>
          </svg>
        </div>"""

    # 2. SEQUENCE PROTOCOL BUS (Label pills cleanly above dedicated packet bus line -> zero text overlap)
    if topo == "sequence_bus":
        lanes, pkts = [], []
        for i, r in enumerate(rows[:4]):
            y = 175 + i * 135
            bad = str(r.get("status", "")).lower() in ("drop", "fail")
            c = "#F43F5E" if bad else ("#22D3EE" if i % 2 == 0 else "#10B981")
            x_a, x_b = (185, 755) if i % 2 == 0 else (755, 185)
            msg = esc(f"{str(r.get('k',''))[:16]} • {str(r.get('v',''))[:12]}")
            lanes.append(
                f'<g data-rev="{0.12 + i * 0.13:.2f}">'
                f'<rect x="275" y="{y-42}" width="390" height="44" rx="11" fill="#091834" stroke="{c}" stroke-width="2.2"/>'
                f'<text x="470" y="{y-14}" text-anchor="middle" fill="{c}" font-size="18" font-weight="900" font-family="Consolas,monospace">{msg}</text>'
                f'<line x1="185" y1="{y+20}" x2="755" y2="{y+20}" stroke="{c}" stroke-width="4.5" data-scan="line"/>'
                f'</g>'
            )
            pkts.append(_pkt(x_a, y + 20, x_b, y + 20, c, i * 0.2))
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="180" y="82" text-anchor="middle" fill="#22D3EE" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(l_lbl)}</text>
            <text x="760" y="82" text-anchor="middle" fill="#10B981" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(r_lbl)}</text>
            <line x1="180" y1="112" x2="180" y2="660" stroke="#22D3EE" stroke-width="5" data-rev="0.05"/>
            <line x1="760" y1="112" x2="760" y2="660" stroke="#10B981" stroke-width="5" data-rev="0.05"/>
            {"".join(lanes)}{"".join(pkts)}
            <rect x="135" y="702" width="670" height="54" rx="12" fill="#071329" stroke="{acc}" stroke-width="2" data-rev="0.60"/>
            <text x="470" y="737" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">{formula}</text>
          </svg>
        </div>"""

    # 3. DISTRIBUTED RING / CYCLE WITH LIVE PACKETS
    if topo == "ring_cycle":
        n = min(5, max(4, len(slabs)))
        nodes, pkts = [], []
        pts = []
        for i in range(n):
            ang = -math.pi / 2 + (2 * math.pi * i) / n
            pts.append((470 + int(245 * math.cos(ang)), 385 + int(225 * math.sin(ang))))
        for i, (cx, cy) in enumerate(pts):
            nx, ny = pts[(i + 1) % n]
            c = "#10B981" if i == n - 1 else ("#22D3EE" if i % 2 == 0 else "#A855F7")
            nodes.append(
                f'<g data-rev="{0.10 + i * 0.12:.2f}">'
                f'<line x1="{cx}" y1="{cy}" x2="{nx}" y2="{ny}" stroke="{c}" stroke-width="3.5" stroke-dasharray="10 6" data-scan="line"/>'
                f'<rect x="{cx-125}" y="{cy-40}" width="250" height="80" rx="16" fill="#0B1D3B" stroke="{c}" stroke-width="3"/>'
                f'<text x="{cx}" y="{cy+7}" text-anchor="middle" fill="#FFF" font-size="19" font-weight="900" font-family="Consolas,monospace">{esc(slabs[i % len(slabs)][:20])}</text>'
                f'</g>'
            )
            pkts.append(_pkt(cx, cy, nx, ny, c, i * 0.2))
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="56" text-anchor="middle" fill="{acc}" font-size="22" font-weight="900" font-family="Consolas,monospace">{title}</text>
            <circle cx="470" cy="385" r="235" fill="none" stroke="rgba(56,189,248,0.22)" stroke-width="3"/>
            {"".join(pkts)}{"".join(nodes)}
            <circle cx="470" cy="385" r="82" fill="#071329" stroke="{acc}" stroke-width="4" data-rev="0.05"/>
            <text x="470" y="392" text-anchor="middle" fill="{acc}" font-size="19" font-weight="900" font-family="Consolas,monospace">{esc(spec["packet_label"])}</text>
            <rect x="135" y="712" width="670" height="50" rx="12" fill="#071329" stroke="#38BDF8" stroke-width="2" data-rev="0.60"/>
            <text x="470" y="744" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">{formula}</text>
          </svg>
        </div>"""

    # 4. CYBER MATRIX / TABLE / CACHELINE GRID
    if topo == "matrix":
        cells = []
        for idx in range(9):
            r_i, c_i = divmod(idx, 3)
            x, y = 90 + c_i * 265, 130 + r_i * 182
            row = rows[idx % len(rows)]
            bad = str(row.get("status", "")).lower() in ("drop", "fail") and idx % 3 == 2
            col = "#F43F5E" if bad else ("#10B981" if idx in (0, 4, 8) else "#22D3EE")
            fill = "rgba(244,63,94,0.18)" if bad else ("rgba(16,185,129,0.20)" if idx in (0, 4, 8) else "rgba(11,26,52,0.92)")
            cells.append(
                f'<g data-rev="{0.08 + idx * 0.06:.2f}">'
                f'<polygon points="{x+10},{y+145} {x+235},{y+145} {x+223},{y+157} {x-2},{y+157}" fill="#040D1E" stroke="{col}" stroke-width="1.6"/>'
                f'<rect x="{x}" y="{y}" width="235" height="145" rx="16" fill="{fill}" stroke="{col}" stroke-width="3"/>'
                f'<text x="{x+117}" y="{y+64}" text-anchor="middle" fill="#FFF" font-size="20" font-weight="900" font-family="Consolas,monospace">{esc(str(row.get("k","CELL"))[:16])}</text>'
                f'<text x="{x+117}" y="{y+105}" text-anchor="middle" fill="{col}" font-size="18" font-weight="800" font-family="Consolas,monospace">{esc(str(row.get("v","OK"))[:16])}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="76" text-anchor="middle" fill="{acc}" font-size="23" font-weight="900" font-family="Consolas,monospace">{title}</text>
            {"".join(cells)}
            <rect x="135" y="702" width="670" height="52" rx="12" fill="#071329" stroke="{acc}" stroke-width="2" data-rev="0.58"/>
            <text x="470" y="736" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">{formula}</text>
          </svg>
        </div>"""

    # 5. HIERARCHY / TREE CASCADE
    if topo == "hierarchy_tree":
        pos = [(470, 145), (270, 355), (670, 355), (160, 565), (385, 565), (710, 565)]
        links = [(0, 1, "#10B981"), (0, 2, "#22D3EE"), (1, 3, "#10B981"), (1, 4, "#F43F5E"), (2, 5, "#A855F7")]
        l_svg = "".join(
            f'<line x1="{pos[a][0]}" y1="{pos[a][1]}" x2="{pos[b][0]}" y2="{pos[b][1]}" stroke="{c}" stroke-width="4.5" data-scan="line" data-rev="{0.14+idx*0.09:.2f}"/>'
            + _pkt(pos[a][0], pos[a][1], pos[b][0], pos[b][1], c, idx * 0.18)
            for idx, (a, b, c) in enumerate(links)
        )
        n_svg = "".join(
            f'<g data-rev="{0.08+i*0.09:.2f}">'
            f'<polygon points="{x-95},{y+42} {x+105},{y+42} {x+95},{y+53} {x-105},{y+53}" fill="#040D1E" stroke="{"#F43F5E" if i==4 else acc}" stroke-width="1.6"/>'
            f'<rect x="{x-105}" y="{y-42}" width="210" height="84" rx="16" fill="#0B1E3D" stroke="{"#F43F5E" if i==4 else acc}" stroke-width="3"/>'
            f'<text x="{x}" y="{y+7}" text-anchor="middle" fill="#FFF" font-size="18" font-weight="900" font-family="Consolas,monospace">{esc(slabs[i % len(slabs)][:16])}</text>'
            f'</g>'
            for i, (x, y) in enumerate(pos)
        )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="66" text-anchor="middle" fill="{acc}" font-size="22" font-weight="900" font-family="Consolas,monospace">{title}</text>{l_svg}{n_svg}<rect x="135" y="690" width="670" height="52" rx="12" fill="#071329" stroke="{acc}" stroke-width="2" data-rev="0.58"/><text x="470" y="724" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">{formula}</text></svg></div>'

    # 6. CONCENTRIC LAYER ISOLATION
    if topo == "concentric":
        cols = ["#A855F7", "#22D3EE", "#10B981", "#FBBF24"]
        layers = []
        for i, s in enumerate(slabs[:4]):
            inset = i * 48
            ry = 48 + i * 62
            rh = max(205, 675 - i * 94)
            layers.append(
                f'<rect x="{55+inset}" y="{ry}" width="{830-2*inset}" height="{rh}" rx="24" fill="rgba(11,24,48,0.68)" stroke="{cols[i%4]}" stroke-width="3" data-rev="{0.08+i*0.13:.2f}"/>'
                f'<text x="470" y="{ry+40}" text-anchor="middle" fill="{cols[i%4]}" font-size="21" font-weight="900" font-family="Consolas,monospace">{esc(s[:28])}</text>'
            )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800">{"".join(layers)}<rect x="135" y="728" width="670" height="48" rx="12" fill="#071329" stroke="{acc}" stroke-width="2" data-rev="0.58"/><text x="470" y="759" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">{formula}</text></svg></div>'

    # 7. HOLOGRAPHIC GATE SHIELD (Source -> Shield -> Pass vs Quarantine + live packets)
    if topo == "gate_shield":
        lanes, pkts = [], []
        for i, r in enumerate(rows[:4]):
            y = 145 + i * 138
            bad = str(r.get("status", "")).lower() in ("drop", "fail")
            c = "#F43F5E" if bad else "#10B981"
            k_txt = esc(str(r.get("k") or f"ITEM {i+1}")[:18])
            v_txt = esc(str(r.get("v") or ("BLOCK" if bad else "ALLOW ✓"))[:16])
            lanes.append(
                f'<g data-rev="{0.10 + i * 0.12:.2f}">'
                f'<rect x="44" y="{y}" width="275" height="84" rx="14" fill="#0B1F3F" stroke="#38BDF8" stroke-width="2.5"/>'
                f'<text x="181" y="{y+50}" text-anchor="middle" fill="#F8FAFC" font-size="20" font-weight="900" font-family="Consolas,monospace">{k_txt}</text>'
                f'<line x1="319" y1="{y+42}" x2="618" y2="{y+42}" stroke="{c}" stroke-width="5" data-scan="line"/>'
                f'<rect x="620" y="{y}" width="275" height="84" rx="14" fill="{"rgba(244,63,94,0.20)" if bad else "rgba(16,185,129,0.20)"}" stroke="{c}" stroke-width="2.5"/>'
                f'<text x="757" y="{y+50}" text-anchor="middle" fill="{c}" font-size="20" font-weight="900" font-family="Consolas,monospace">{v_txt}</text>'
                f'</g>'
            )
            pkts.append(_pkt(319, y + 42, 465 if bad else 618, y + 42, c, i * 0.2))
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="425" y="75" width="90" height="590" rx="18" fill="rgba(168,85,247,0.20)" stroke="#A855F7" stroke-width="3.5" data-rev="0.06"/>
            <text x="470" y="54" text-anchor="middle" fill="#D8B4FE" font-size="22" font-weight="900" font-family="Consolas,monospace">{title}</text>
            {"".join(lanes)}{"".join(pkts)}
            <rect x="135" y="698" width="670" height="52" rx="12" fill="#071329" stroke="{acc}" stroke-width="2" data-rev="0.58"/>
            <text x="470" y="732" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">{formula}</text>
          </svg>
        </div>"""

    # 8. SPLIT COMPARE / ANIMATED GAUGE BARS
    if topo == "split_compare":
        bars = []
        for i, r in enumerate(rows[:4]):
            y = 135 + i * 138
            bad = str(r.get("status", "")).lower() in ("drop", "fail")
            c = "#F43F5E" if bad else "#10B981"
            bw = 740 if bad else 290
            bars.append(
                f'<g data-rev="{0.10 + i * 0.13:.2f}">'
                f'<text x="75" y="{y}" fill="#F8FAFC" font-size="21" font-weight="900" font-family="Consolas,monospace">{esc(str(r.get("k",""))[:24])} — {esc(str(r.get("v",""))[:18])}</text>'
                f'<rect x="75" y="{y+18}" width="790" height="44" rx="12" fill="#0B1830" stroke="#1E3A5F" stroke-width="2"/>'
                f'<rect x="75" y="{y+18}" width="{bw}" height="44" rx="12" fill="{c}" data-bar="{bw}"/>'
                f'</g>'
            )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="72" text-anchor="middle" fill="{acc}" font-size="23" font-weight="900" font-family="Consolas,monospace">{title}</text>{"".join(bars)}<rect x="135" y="698" width="670" height="52" rx="12" fill="#071329" stroke="{acc}" stroke-width="2" data-rev="0.58"/><text x="470" y="732" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">{formula}</text></svg></div>'

    # 9. ISOMETRIC 2.5D BEVELED PIPELINE SLABS + TRAVELING PACKETS
    cards, pkts = [], []
    n = len(slabs)
    step_y = min(132, 540 // max(1, n))
    y_start = 100
    for i, s in enumerate(slabs):
        y = y_start + i * step_y
        c = ["#22D3EE", "#A855F7", "#FBBF24", "#10B981", "#38BDF8"][i % 5]
        meta = esc(str(rows[i].get("v") or ("VERIFIED ✓" if i == n - 1 else f"STAGE 0{i+1}"))[:16]) if i < len(rows) else f"STAGE 0{i+1}"
        conn = ""
        if i < n - 1:
            conn = f'<line x1="470" y1="{y+86}" x2="470" y2="{y+step_y}" stroke="{acc}" stroke-width="4.5" data-scan="line"/>'
            pkts.append(_pkt(470, y + 86, 470, y + step_y, c, i * 0.22))
        cards.append(
            f'<g data-rev="{0.08 + i * 0.13:.2f}">'
            f'{conn}'
            f'<polygon points="88,{y+74} 842,{y+74} 828,{y+88} 74,{y+88}" fill="#050F22" stroke="{c}" stroke-width="2"/>'
            f'<rect x="74" y="{y}" width="768" height="74" rx="16" fill="rgba(11,24,48,0.95)" stroke="{c}" stroke-width="3"/>'
            f'<circle cx="122" cy="{y+37}" r="20" fill="{c}"/><text x="122" y="{y+44}" text-anchor="middle" fill="#041020" font-size="19" font-weight="900">{i+1}</text>'
            f'<text x="160" y="{y+45}" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(s[:28])}</text>'
            f'<rect x="645" y="{y+16}" width="178" height="42" rx="10" fill="#071329" stroke="{c}" stroke-width="2"/>'
            f'<text x="734" y="{y+43}" text-anchor="middle" fill="{c}" font-size="17" font-weight="900" font-family="Consolas,monospace">{meta}</text>'
            f'</g>'
        )
    return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="60" text-anchor="middle" fill="{acc}" font-size="22" font-weight="900" font-family="Consolas,monospace">{title}</text>{"".join(cards)}{"".join(pkts)}<rect x="135" y="704" width="670" height="52" rx="12" fill="#071329" stroke="{acc}" stroke-width="2" data-rev="0.58"/><text x="470" y="738" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">{formula}</text></svg></div>'
