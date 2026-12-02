"""
Studio V31 — Phase 3 Expansion: 56 Additional 2.5D Cyber Hologram Metaphors (Total = 110).

Covers:
  * ML / Deep Learning & MLOps (10)
  * Cloud, Kubernetes, Containers & DevOps (12)
  * Algorithms & Data Structures (9)
  * Cyber Security & Networking (7)
  * SQL / Python / AI / DE / Distributed Systems / Postmortem (18)

All builders are 100% data-driven from `visual_data` (`rows`, `slabs`, `left_label`,
`right_label`, `gate_label`, `source_label`), use zero blur filters (fast 4K),
and include `data-rev` + `data-bar` / `data-scan` hooks for live frame-by-frame motion.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List


def _slabs(vd: Dict[str, Any], default: List[str], limit: int = 6) -> List[str]:
    items = [str(s).strip() for s in (vd.get("slabs") or []) if str(s).strip()]
    return (items if items else default)[:limit]


def _rows(vd: Dict[str, Any], default: List[Dict[str, str]], limit: int = 5) -> List[Dict[str, str]]:
    items = [r for r in (vd.get("rows") or []) if isinstance(r, dict)]
    return (items if items else default)[:limit]


# ---------------------------------------------------------------------------
# 1. ML / Deep Learning & MLOps (10 archetypes)
# ---------------------------------------------------------------------------

def _render_ml_mlops(
    arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str],
    l_lbl: str, r_lbl: str, gate_lbl: str,
) -> str:
    if arch == "ml_gradient_descent_valley":
        pts = [(130, 190, "Epoch 1 • high loss"), (240, 390, "LR α step"), (355, 535, "Converging"), (470, 595, "Global Min ✓")]
        dots = "".join(
            f'<g data-rev="{0.15 + i * 0.14:.2f}">'
            f'<circle cx="{x}" cy="{y}" r="{"24" if i==3 else "16"}" fill="{"#10B981" if i==3 else acc}" stroke="#FFF" stroke-width="2.5"/>'
            f'<text x="{x + (0 if i==3 else 18)}" y="{y + (48 if i==3 else -18)}" text-anchor="{"middle" if i==3 else "start"}" fill="{"#A7F3D0" if i==3 else "#BAE6FD"}" font-size="19" font-weight="900" font-family="Consolas,monospace">{lbl}</text>'
            f'</g>'
            for i, (x, y, lbl) in enumerate(pts)
        )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="75" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">{esc(gate_lbl or "GRADIENT DESCENT LOSS CURVE")}</text>
            <path d="M 90 150 Q 470 920 850 150" fill="none" stroke="#38BDF8" stroke-width="5" data-rev="0.06"/>
            <path d="M 130 190 L 240 390 L 355 535 L 470 595" fill="none" stroke="#FBBF24" stroke-width="4" stroke-dasharray="10 6" data-scan="line" data-rev="0.18"/>
            {dots}
            <rect x="200" y="685" width="540" height="58" rx="14" fill="rgba(16,185,129,0.18)" stroke="#10B981" stroke-width="2.5" data-rev="0.62"/>
            <text x="470" y="722" text-anchor="middle" fill="#A7F3D0" font-size="21" font-weight="900" font-family="Consolas,monospace">θ_new = θ_old - α · ∇L(θ) ✓</text>
          </svg>
        </div>"""

    if arch == "ml_bias_variance_dartboard":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="72" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">BIAS vs VARIANCE SWEET SPOT</text>
            <g data-rev="0.10">
              <circle cx="245" cy="360" r="155" fill="rgba(244,63,94,0.12)" stroke="#F43F5E" stroke-width="3"/>
              <circle cx="245" cy="360" r="90" fill="none" stroke="#F43F5E" stroke-width="2"/>
              <circle cx="325" cy="275" r="11" fill="#FDA4AF"/><circle cx="345" cy="295" r="11" fill="#FDA4AF"/><circle cx="310" cy="300" r="11" fill="#FDA4AF"/>
              <text x="245" y="565" text-anchor="middle" fill="#FDA4AF" font-size="22" font-weight="900" font-family="Consolas,monospace">UNDERFIT (HIGH BIAS)</text>
            </g>
            <g data-rev="0.34">
              <circle cx="695" cy="360" r="155" fill="rgba(16,185,129,0.12)" stroke="#10B981" stroke-width="3.5"/>
              <circle cx="695" cy="360" r="90" fill="none" stroke="#10B981" stroke-width="2"/>
              <circle cx="695" cy="360" r="14" fill="#10B981"/><circle cx="680" cy="350" r="10" fill="#6EE7B7"/><circle cx="710" cy="372" r="10" fill="#6EE7B7"/>
              <text x="695" y="565" text-anchor="middle" fill="#A7F3D0" font-size="22" font-weight="900" font-family="Consolas,monospace">BALANCED SWEET SPOT ✓</text>
            </g>
          </svg>
        </div>"""

    if arch == "ml_quantization_fp16_int4_press":
        tiers = _slabs(vd, ["FP32 Baseline (140 GB)", "FP16 Half (70 GB)", "INT8 Quant (35 GB)", "INT4 NF4 (18 GB ✓)"], 4)
        bars = []
        widths = [740, 580, 440, 340]
        cols = ["#F43F5E", "#FBBF24", "#22D3EE", "#10B981"]
        for i, t in enumerate(tiers):
            y = 145 + i * 145
            bars.append(
                f'<g data-rev="{0.10 + i * 0.13:.2f}">'
                f'<rect x="95" y="{y}" width="{widths[i]}" height="88" rx="16" fill="rgba(12,28,56,0.94)" stroke="{cols[i]}" stroke-width="3" data-bar="{widths[i]}"/>'
                f'<text x="128" y="{y+53}" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(t[:28])}</text>'
                f'</g>'
            )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="82" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">MODEL WEIGHT QUANTIZATION PRESS</text>{"".join(bars)}</svg></div>'

    if arch in ("ml_overfit_regularization_damper", "ml_roc_auc_threshold_slider", "ml_batch_norm_stabilizer"):
        slabs = _slabs(vd, ["Raw Complex Curve", "Apply Penalty / Norm", "Stable Generalization", "Optimal Val Metric ✓"], 4)
        col = "#10B981"
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="75" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">{esc(gate_lbl or arch.upper().replace("_", " "))}</text>
            <path d="M 90 540 C 170 180, 260 660, 380 230 C 490 610, 620 190, 840 310" fill="none" stroke="#F43F5E" stroke-width="4" stroke-dasharray="10 6" data-rev="0.12"/>
            <path d="M 90 540 C 260 440, 520 320, 840 245" fill="none" stroke="{col}" stroke-width="6" data-rev="0.34"/>
            <rect x="85" y="135" width="365" height="58" rx="12" fill="rgba(244,63,94,0.16)" stroke="#F43F5E" stroke-width="2" data-rev="0.18"/>
            <text x="267" y="171" text-anchor="middle" fill="#FDA4AF" font-size="19" font-weight="900">{esc(slabs[0][:24])}</text>
            <rect x="485" y="135" width="365" height="58" rx="12" fill="rgba(16,185,129,0.18)" stroke="#10B981" stroke-width="2" data-rev="0.38"/>
            <text x="667" y="171" text-anchor="middle" fill="#A7F3D0" font-size="19" font-weight="900">{esc(slabs[2][:24])}</text>
            <rect x="145" y="635" width="650" height="78" rx="16" fill="#0B1E3D" stroke="{acc}" stroke-width="2.5" data-rev="0.52"/>
            <text x="470" y="683" text-anchor="middle" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">✓ {esc(slabs[3][:38])}</text>
          </svg>
        </div>"""

    # ml_feature_store_sync_bridge, ml_drift_detector_radar, ml_rlhf_reward_loop, ml_ab_shadow_deployment_split
    slabs = _slabs(vd, ["Stage 1 Input", "Reward / Sync Gate", "Policy / Model Update", "Production Verified ✓"], 4)
    rows = _rows(vd, [{"k": l_lbl or "OFFLINE", "v": "SYNC OK ✓", "status": "pass"}, {"k": r_lbl or "ONLINE", "v": "LOW LATENCY", "status": "pass"}], 4)
    coords = [(470, 140), (760, 395), (470, 645), (180, 395)]
    nodes = []
    for i, (cx, cy) in enumerate(coords):
        nx, ny = coords[(i + 1) % 4]
        c = "#22D3EE" if i % 2 == 0 else "#10B981"
        nodes.append(
            f'<g data-rev="{0.10 + i * 0.14:.2f}">'
            f'<line x1="{cx}" y1="{cy}" x2="{nx}" y2="{ny}" stroke="{c}" stroke-width="4.5" stroke-dasharray="10 6"/>'
            f'<rect x="{cx-145}" y="{cy-52}" width="290" height="104" rx="18" fill="#0B1D3B" stroke="{c}" stroke-width="3"/>'
            f'<text x="{cx}" y="{cy+8}" text-anchor="middle" fill="#FFF" font-size="20" font-weight="900" font-family="Consolas,monospace">{esc(slabs[i % len(slabs)][:22])}</text>'
            f'</g>'
        )
    center = esc(str(rows[0].get("v") or "CLOSED LOOP")[:16])
    return f"""
    <div class="stage-svg-box">
      <svg viewBox="0 0 940 800">
        {"".join(nodes)}
        <circle cx="470" cy="395" r="90" fill="#071329" stroke="{acc}" stroke-width="4" data-rev="0.06"/>
        <text x="470" y="403" text-anchor="middle" fill="{acc}" font-size="20" font-weight="900" font-family="Consolas,monospace">{center}</text>
      </svg>
    </div>"""


# ---------------------------------------------------------------------------
# 2. Cloud, Kubernetes, Containers & DevOps (12 archetypes)
# ---------------------------------------------------------------------------

def _render_cloud_devops(
    arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str],
    l_lbl: str, r_lbl: str, gate_lbl: str,
) -> str:
    rows = _rows(vd, [
        {"id": "01", "k": "pod-alpha", "v": "READY • 4ms", "status": "pass"},
        {"id": "02", "k": "pod-beta", "v": "SCALED +2 ✓", "status": "pass"},
        {"id": "03", "k": "pod-old", "v": "DRAINING", "status": "drop"},
        {"id": "04", "k": "hpa-ctrl", "v": "CPU < 70%", "status": "pass"},
    ], 4)
    slabs = _slabs(vd, ["Build Image", "Security Scan", "Canary 10%", "100% Live ✓"], 4)

    if arch in ("cloud_k8s_pod_autoscale_hpa", "cloud_service_mesh_sidecar", "cloud_blue_green_canary_switch"):
        pods = []
        for i, r in enumerate(rows):
            x = 75 + (i % 2) * 435
            y = 265 + (i // 2) * 215
            bad = str(r.get("status", "")).lower() in ("drop", "fail")
            c = "#FBBF24" if bad else "#10B981"
            dash = 'stroke-dasharray="8 6"' if bad else ""
            pods.append(
                f'<g data-rev="{0.15 + i * 0.12:.2f}">'
                f'<line x1="470" y1="175" x2="{x+180}" y2="{y}" stroke="{c}" stroke-width="4" {dash}/>'
                f'<rect x="{x}" y="{y}" width="360" height="145" rx="18" fill="rgba(11,26,52,0.94)" stroke="{c}" stroke-width="3"/>'
                f'<text x="{x+180}" y="{y+62}" text-anchor="middle" fill="#FFF" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(str(r.get("k","POD"))[:20])}</text>'
                f'<text x="{x+180}" y="{y+104}" text-anchor="middle" fill="{c}" font-size="19" font-weight="900" font-family="Consolas,monospace">{esc(str(r.get("v","OK"))[:20])}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="245" y="55" width="450" height="120" rx="20" fill="#0B1E3D" stroke="{acc}" stroke-width="3.5" data-rev="0.06"/>
            <text x="470" y="110" text-anchor="middle" fill="{acc}" font-size="23" font-weight="900" font-family="Consolas,monospace">{esc(gate_lbl or arch.upper().replace("_"," ")[:24])}</text>
            <text x="470" y="148" text-anchor="middle" fill="#BAE6FD" font-size="17" font-weight="800">{esc(l_lbl)} -> {esc(r_lbl)}</text>
            {"".join(pods)}
          </svg>
        </div>"""

    if arch in ("cloud_container_namespace_sandbox", "cloud_helm_manifest_layers", "cloud_iam_least_privilege_matrix"):
        cols = ["#A855F7", "#22D3EE", "#10B981", "#FBBF24"]
        layers = []
        for i, s in enumerate(slabs):
            inset = i * 48
            ry = 48 + i * 64
            rh = max(210, 690 - i * 96)
            layers.append(
                f'<rect x="{55+inset}" y="{ry}" width="{830-2*inset}" height="{rh}" rx="24" fill="rgba(11,24,48,0.68)" stroke="{cols[i%4]}" stroke-width="3" data-rev="{0.08+i*0.14:.2f}"/>'
                f'<text x="470" y="{ry+40}" text-anchor="middle" fill="{cols[i%4]}" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(s[:28])}</text>'
            )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800">{"".join(layers)}</svg></div>'

    # CI/CD conveyor, Terraform state diff, Serverless cold/warm, VPC NAT, Ingress TLS, Observability 3 pillars
    cards = []
    for i, s in enumerate(slabs):
        y = 95 + i * 168
        c = "#10B981" if i == len(slabs) - 1 else ("#22D3EE" if i % 2 == 0 else "#A855F7")
        v_txt = esc(str(rows[i].get("v") or f"PASS ✓")[:18]) if i < len(rows) else "PASS ✓"
        cards.append(
            f'<g data-rev="{0.08 + i * 0.14:.2f}">'
            + (f'<line x1="470" y1="{y-48}" x2="470" y2="{y}" stroke="{acc}" stroke-width="5"/>' if i > 0 else "")
            + f'<rect x="75" y="{y}" width="790" height="110" rx="18" fill="#0B1D3B" stroke="{c}" stroke-width="3"/>'
            f'<text x="115" y="{y+64}" fill="#F8FAFC" font-size="23" font-weight="900" font-family="Consolas,monospace">0{i+1}. {esc(s[:26])}</text>'
            f'<rect x="625" y="{y+26}" width="212" height="54" rx="12" fill="rgba(16,185,129,0.18)" stroke="{c}" stroke-width="2"/>'
            f'<text x="731" y="{y+61}" text-anchor="middle" fill="{c}" font-size="18" font-weight="900" font-family="Consolas,monospace">{v_txt}</text>'
            f'</g>'
        )
    return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800">{"".join(cards)}</svg></div>'


# ---------------------------------------------------------------------------
# 3. Algorithms, Data Structures & Complexity (9 new archetypes)
# ---------------------------------------------------------------------------

def _render_algo_new(
    arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str], gate_lbl: str,
) -> str:
    rows = _rows(vd, [
        {"id": "0", "k": "4", "v": "in win"},
        {"id": "1", "k": "2", "v": "in win"},
        {"id": "2", "k": "7", "v": "MAX!"},
        {"id": "3", "k": "5", "v": "shift"},
        {"id": "4", "k": "9", "v": "done"},
    ], 5)
    slabs = _slabs(vd, ["Step 1: Mid Split", "Step 2: Discard Half", "Step 3: Narrow [L..R]", "Step 4: Found O(log N) ✓"], 4)

    if arch in ("algo_sliding_window_bracket", "algo_binary_search_halving", "algo_monotonic_stack_bars", "algo_heap_priority_sift"):
        is_bars = arch in ("algo_monotonic_stack_bars", "algo_heap_priority_sift")
        cells = []
        n = len(rows)
        cw = min(150, 780 // max(1, n))
        start_x = (940 - n * (cw + 16)) // 2
        for i, r in enumerate(rows):
            x = start_x + i * (cw + 16)
            val = esc(str(r.get("k") or r.get("v") or i + 1)[:8])
            bad = str(r.get("status", "")).lower() in ("drop", "fail")
            c = "#F43F5E" if bad else ("#FBBF24" if i in (1, 2) else "#22D3EE")
            if is_bars:
                bh = 120 + (i % 4) * 75
                cells.append(
                    f'<rect x="{x}" y="{540-bh}" width="{cw}" height="{bh}" rx="12" fill="rgba(34,211,238,0.22)" stroke="{c}" stroke-width="3" data-rev="{0.10+i*0.09:.2f}"/>'
                    f'<text x="{x+cw//2}" y="{520-bh}" text-anchor="middle" fill="#FFF" font-size="23" font-weight="900" font-family="Consolas,monospace">{val}</text>'
                )
            else:
                cells.append(
                    f'<rect x="{x}" y="290" width="{cw}" height="145" rx="16" fill="{"rgba(251,191,36,0.2)" if i in (1,2) else "#0B1E3D"}" stroke="{c}" stroke-width="3" data-rev="{0.10+i*0.09:.2f}"/>'
                    f'<text x="{x+cw//2}" y="366" text-anchor="middle" fill="#FFF" font-size="26" font-weight="900" font-family="Consolas,monospace">{val}</text>'
                    f'<text x="{x+cw//2}" y="410" text-anchor="middle" fill="{c}" font-size="16" font-weight="800" font-family="Consolas,monospace">{esc(str(r.get("v",""))[:10])}</text>'
                )
        bracket = (
            f'<rect x="{start_x + (cw+16) - 10}" y="265" width="{2*(cw+16)+10}" height="195" rx="22" fill="none" stroke="#FBBF24" stroke-width="4.5" stroke-dasharray="12 6" data-rev="0.34"/>'
            if not is_bars else ""
        )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="95" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">{esc(gate_lbl or arch.upper().replace("_"," "))}</text>
            {"".join(cells)}{bracket}
            <rect x="135" y="610" width="670" height="82" rx="16" fill="#08241C" stroke="#10B981" stroke-width="2.5" data-rev="0.54"/>
            <text x="470" y="660" text-anchor="middle" fill="#A7F3D0" font-size="22" font-weight="900" font-family="Consolas,monospace">✓ {esc(slabs[-1][:36])}</text>
          </svg>
        </div>"""

    if arch == "algo_lru_cache_dll_hashmap":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="65" y="100" width="810" height="195" rx="20" fill="#0B1F3F" stroke="#22D3EE" stroke-width="3" data-rev="0.08"/>
            <text x="470" y="155" text-anchor="middle" fill="#67E8F9" font-size="23" font-weight="900" font-family="Consolas,monospace">1. O(1) HASH MAP (key -> Node*)</text>
            <text x="470" y="235" text-anchor="middle" fill="#F8FAFC" font-size="24" font-weight="900" font-family="Consolas,monospace">map["A"] ──▶ [MRU Node A]</text>
            <line x1="470" y1="295" x2="470" y2="415" stroke="#10B981" stroke-width="5" data-rev="0.24"/>
            <rect x="65" y="420" width="810" height="255" rx="20" fill="rgba(168,85,247,0.14)" stroke="#A855F7" stroke-width="3" data-rev="0.32"/>
            <text x="470" y="475" text-anchor="middle" fill="#D8B4FE" font-size="23" font-weight="900" font-family="Consolas,monospace">2. DOUBLY LINKED LIST (HEAD=MRU ⇄ TAIL=LRU)</text>
            <rect x="115" y="530" width="195" height="90" rx="14" fill="#082820" stroke="#10B981" stroke-width="2.5"/>
            <text x="212" y="584" text-anchor="middle" fill="#A7F3D0" font-size="21" font-weight="900">MRU: A ✓</text>
            <rect x="372" y="530" width="195" height="90" rx="14" fill="#0B1F3F" stroke="#38BDF8" stroke-width="2.5"/>
            <text x="470" y="584" text-anchor="middle" fill="#BAE6FD" font-size="21" font-weight="900">MID: B</text>
            <rect x="630" y="530" width="195" height="90" rx="14" fill="rgba(244,63,94,0.22)" stroke="#F43F5E" stroke-width="2.5"/>
            <text x="727" y="584" text-anchor="middle" fill="#FDA4AF" font-size="21" font-weight="900">EVICT LRU ✕</text>
          </svg>
        </div>"""

    # algo_trie_prefix_cascade, algo_union_find_disjoint_islands, algo_topological_kahn_sort, algo_backtracking_pruning_tree
    nodes_pos = [(470, 155), (275, 365), (665, 365), (165, 585), (390, 585), (725, 585)]
    edges = [(0, 1, "#10B981"), (0, 2, "#22D3EE"), (1, 3, "#10B981"), (1, 4, "#F43F5E"), (2, 5, "#A855F7")]
    e_svg = "".join(
        f'<line x1="{nodes_pos[a][0]}" y1="{nodes_pos[a][1]}" x2="{nodes_pos[b][0]}" y2="{nodes_pos[b][1]}" stroke="{c}" stroke-width="4.5" {("stroke-dasharray=" + chr(34) + "8 6" + chr(34)) if c == "#F43F5E" else ""} data-rev="{0.15+idx*0.08:.2f}"/>'
        for idx, (a, b, c) in enumerate(edges)
    )
    n_svg = "".join(
        f'<g data-rev="{0.10+i*0.09:.2f}">'
        f'<circle cx="{x}" cy="{y}" r="48" fill="{"rgba(244,63,94,0.25)" if i==4 else "#0B1E3D"}" stroke="{"#F43F5E" if i==4 else acc}" stroke-width="3.5"/>'
        f'<text x="{x}" y="{y+7}" text-anchor="middle" fill="#FFF" font-size="18" font-weight="900" font-family="Consolas,monospace">{esc(slabs[i % len(slabs)][:9])}</text>'
        f'</g>'
        for i, (x, y) in enumerate(nodes_pos)
    )
    return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="72" text-anchor="middle" fill="{acc}" font-size="23" font-weight="900" font-family="Consolas,monospace">{esc(gate_lbl or arch.upper().replace("_"," "))}</text>{e_svg}{n_svg}</svg></div>'


# ---------------------------------------------------------------------------
# 4. Security, Protocol & Remaining System/SQL/Python/DE/Postmortem Archetypes
# ---------------------------------------------------------------------------

_SEC_SYS_DEFAULTS: Dict[str, List[str]] = {
    "de_columnar_parquet_stripes": ["Row Group 64MB Block", "Column Chunk: price[]", "RLE + Dict Compression", "90% Disk I/O Skipped ✓"],
    "de_schema_evolution_guard": ["Check Column Contract", "Safe Nullable Add Only", "Block Breaking Drop", "Registry Version Bump ✓"],
    "de_watermark_late_event_gate": ["Event Time Tracked", "Watermark Cutoff 5m", "Late Drop vs Sideout", "Window Emitted ✓"],
    "de_exactly_once_idempotent_sink": ["Assign Event UUID", "Transactional Two-Phase", "Upsert Dedupe Check", "Zero Duplicate Rows ✓"],
    "sec_sql_injection_param_shield": ["Raw Input Received", "Reject String Concat", "Bind Param Placeholder ?", "Safe AST Execution ✓"],
    "sec_ddos_waf_scrubbing_wall": ["Edge Flood Detected", "SYN / Bot Fingerprint", "Rate Drop Bad ASN", "Clean Traffic Passes ✓"],
    "sec_cors_preflight_inspector": ["OPTIONS Preflight Sent", "Check Allow-Origin Header", "Verify Allowed Methods", "Browser Unblocked ✓"],
    "sec_secret_vault_dynamic_lease": ["App Requests DB Cred", "Vault Mints Temp Token", "Short 15m TTL Lease", "Auto Revoke on Expiry ✓"],
    "sql_sharding_partition_wheel": ["Hash(tenant_id) Key", "Modulus Shard Map", "Route Only Shard #2", "Parallel Scale ✓"],
    "sql_query_optimizer_cost_tree": ["Parse Logical AST", "Read Table Histograms", "Compare Join Cost Plan", "Pick Index Scan ✓"],
    "py_mro_c3_linearizer": ["Inspect Child Class", "C3 Merge Parents Order", "Preserve Local Precedence", "super() Next Resolved ✓"],
    "py_descriptor_protocol_valve": ["Access obj.attr", "Check __get__ Protocol", "Enforce Type Validator", "Clean Value Returned ✓"],
    "py_multiprocessing_ipc_pipes": ["Fork Isolated Worker", "Serialize Task via Pipe", "Parallel Multi-Core CPU", "Join Clean Result ✓"],
    "ai_mcp_tool_protocol_bus": ["Agent Lists MCP Tools", "Validate JSON Arguments", "Execute Tool Safely", "Return Typed Context ✓"],
    "ai_context_window_compactor": ["Measure Token Budget", "Summarize Stale Turns", "Pin Core Instructions", "Zero Context Overflow ✓"],
    "sys_write_through_vs_behind_cache": ["Write Arrives at API", "Update Redis Cache Sync", "Async Flush to DB", "Consistent Fast Reads ✓"],
    "sys_two_phase_saga_orchestrator": ["Step 1 Reserve Inventory", "Step 2 Charge Payment", "Failure -> Compensate", "Consistent Distributed State ✓"],
    "sys_bloom_read_repair_ring": ["Coordinator Queries Replicas", "Compare Version Vectors", "Async Read-Repair Sync", "Eventual Consistency ✓"],
    "sys_outbox_pattern_relay": ["Same DB Tx Write+Outbox", "CDC Polls Outbox Table", "Publish Kafka Event", "Guaranteed Delivery ✓"],
    "scenario_incident_postmortem_timeline": ["T+00m Alert Triggered", "T+04m Mitigate & Rollback", "T+18m Root Cause Isolated", "Permanent Guardrail Added ✓"],
}


def _render_security_and_systems(
    arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str],
    l_lbl: str, r_lbl: str, gate_lbl: str,
) -> str:
    default_slabs = _SEC_SYS_DEFAULTS.get(
        arch,
        ["Step 1: Handshake / Guard", "Step 2: Verify Payload", "Step 3: Enforce Rule", "Step 4: Verified Commit ✓"],
    )
    slabs = _slabs(vd, default_slabs, 4)
    rows = _rows(vd, [
        {"id": "01", "k": "Client / T1", "v": "ACK ✓", "status": "pass"},
        {"id": "02", "k": "Verify Guard", "v": "SIGNED ✓", "status": "pass"},
        {"id": "03", "k": "Bad Actor", "v": "BLOCKED ✕", "status": "drop"},
        {"id": "04", "k": "Audit Log", "v": "IMMUTABLE", "status": "pass"},
    ], 4)

    if arch in ("sql_deadlock_cycle_detector", "sec_tls_handshake_key_exchange", "sec_oauth2_pkce_token_flow", "sec_mtls_cert_chain_verify", "sys_raft_leader_election_quorum"):
        left_x, right_x = 185, 755
        arrows = []
        for i, r in enumerate(rows):
            y = 185 + i * 140
            bad = str(r.get("status", "")).lower() in ("drop", "fail")
            c = "#F43F5E" if bad else ("#22D3EE" if i % 2 == 0 else "#10B981")
            dash = 'stroke-dasharray="9 6"' if i % 2 == 1 else ""
            arrows.append(
                f'<g data-rev="{0.14 + i * 0.13:.2f}">'
                f'<line x1="{left_x}" y1="{y}" x2="{right_x}" y2="{y}" stroke="{c}" stroke-width="5" {dash}/>'
                f'<rect x="305" y="{y-28}" width="330" height="52" rx="12" fill="#091834" stroke="{c}" stroke-width="2.2"/>'
                f'<text x="470" y="{y+6}" text-anchor="middle" fill="{c}" font-size="19" font-weight="900" font-family="Consolas,monospace">{esc(str(r.get("k",""))[:16])}: {esc(str(r.get("v",""))[:12])}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="{left_x}" y="82" text-anchor="middle" fill="#22D3EE" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(l_lbl)}</text>
            <text x="{right_x}" y="82" text-anchor="middle" fill="#10B981" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(r_lbl)}</text>
            <line x1="{left_x}" y1="115" x2="{left_x}" y2="710" stroke="#22D3EE" stroke-width="5" data-rev="0.06"/>
            <line x1="{right_x}" y1="115" x2="{right_x}" y2="710" stroke="#10B981" stroke-width="5" data-rev="0.06"/>
            {"".join(arrows)}
          </svg>
        </div>"""

    # Columnar stripes, schema evolution, sharding wheel, query cost tree, MRO, IPC pipes, MCP bus, context compactor, SAGA, postmortem timeline
    vd_rows = [r for r in (vd.get("rows") or []) if isinstance(r, dict)]
    steps = []
    for i, s in enumerate(slabs):
        y = 105 + i * 165
        c = ["#22D3EE", "#A855F7", "#FBBF24", "#10B981"][i % 4]
        meta = esc(str(vd_rows[i].get("v") or f"STAGE 0{i+1}")[:18]) if i < len(vd_rows) else ("VERIFIED ✓" if i == len(slabs) - 1 else f"STAGE 0{i+1}")
        steps.append(
            f'<g data-rev="{0.10 + i * 0.13:.2f}">'
            + (f'<line x1="210" y1="{y-45}" x2="210" y2="{y}" stroke="{acc}" stroke-width="4.5"/>' if i > 0 else "")
            + f'<rect x="75" y="{y}" width="790" height="106" rx="18" fill="rgba(11,24,48,0.92)" stroke="{c}" stroke-width="3"/>'
            f'<circle cx="132" cy="{y+53}" r="24" fill="{c}"/><text x="132" y="{y+61}" text-anchor="middle" fill="#041020" font-size="21" font-weight="900">{i+1}</text>'
            f'<text x="180" y="{y+62}" fill="#F8FAFC" font-size="23" font-weight="900" font-family="Consolas,monospace">{esc(s[:26])}</text>'
            f'<rect x="640" y="{y+26}" width="198" height="52" rx="11" fill="#071329" stroke="{c}" stroke-width="2"/>'
            f'<text x="739" y="{y+60}" text-anchor="middle" fill="{c}" font-size="18" font-weight="900" font-family="Consolas,monospace">{meta}</text>'
            f'</g>'
        )
    return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="65" text-anchor="middle" fill="{acc}" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(gate_lbl or arch.upper().replace("_"," "))}</text>{"".join(steps)}</svg></div>'


_PHASE3_CLOUD_ARCHS = {
    "cloud_k8s_pod_autoscale_hpa", "cloud_container_namespace_sandbox", "cloud_service_mesh_sidecar",
    "cloud_blue_green_canary_switch", "cloud_ci_cd_pipeline_conveyor", "cloud_terraform_state_diff_vault",
    "cloud_serverless_cold_warm_start", "cloud_vpc_subnet_nat_gateway", "cloud_ingress_tls_router",
    "cloud_iam_least_privilege_matrix", "cloud_helm_manifest_layers", "cloud_observability_traces_logs_metrics",
}


def render_phase3_archetype(
    arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str],
    l_lbl: str, r_lbl: str, gate_lbl: str,
) -> str | None:
    """Dispatch all 56 new Phase 3 archetypes cleanly; returns None if handled by Phase 1/2/4."""
    if arch.startswith("ml_") and arch in {
        "ml_gradient_descent_valley", "ml_bias_variance_dartboard", "ml_overfit_regularization_damper",
        "ml_feature_store_sync_bridge", "ml_drift_detector_radar", "ml_roc_auc_threshold_slider",
        "ml_quantization_fp16_int4_press", "ml_rlhf_reward_loop", "ml_batch_norm_stabilizer",
        "ml_ab_shadow_deployment_split",
    }:
        return _render_ml_mlops(arch, vd, acc, esc, l_lbl, r_lbl, gate_lbl)
    if arch in _PHASE3_CLOUD_ARCHS:
        return _render_cloud_devops(arch, vd, acc, esc, l_lbl, r_lbl, gate_lbl)
    if arch in (
        "algo_sliding_window_bracket", "algo_binary_search_halving", "algo_monotonic_stack_bars",
        "algo_trie_prefix_cascade", "algo_union_find_disjoint_islands", "algo_heap_priority_sift",
        "algo_topological_kahn_sort", "algo_backtracking_pruning_tree", "algo_lru_cache_dll_hashmap",
    ):
        return _render_algo_new(arch, vd, acc, esc, gate_lbl)
    if arch in (
        "sql_sharding_partition_wheel", "sql_query_optimizer_cost_tree", "sql_deadlock_cycle_detector",
        "py_mro_c3_linearizer", "py_descriptor_protocol_valve", "py_multiprocessing_ipc_pipes",
        "ai_mcp_tool_protocol_bus", "ai_context_window_compactor",
        "de_columnar_parquet_stripes", "de_schema_evolution_guard", "de_watermark_late_event_gate",
        "de_exactly_once_idempotent_sink", "sys_write_through_vs_behind_cache",
        "sys_raft_leader_election_quorum", "sys_two_phase_saga_orchestrator",
        "sys_bloom_read_repair_ring", "sys_outbox_pattern_relay",
        "sec_tls_handshake_key_exchange", "sec_sql_injection_param_shield",
        "sec_oauth2_pkce_token_flow", "sec_ddos_waf_scrubbing_wall",
        "sec_cors_preflight_inspector", "sec_mtls_cert_chain_verify",
        "sec_secret_vault_dynamic_lease", "scenario_incident_postmortem_timeline",
    ):
        return _render_security_and_systems(arch, vd, acc, esc, l_lbl, r_lbl, gate_lbl)
    return None
