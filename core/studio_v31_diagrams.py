"""
Studio V31 — Canonical Technical Diagram Engines (Architecture, Flowchart, ER Schema).

Implements 3 publication-grade 2.5D Cyber Hologram diagram builders covering all 9 core
diagram primitives:
  1. Architecture Diagrams: Dashed Green/Blue Containers/Boundaries (Region/VPC/Subnet),
     Service Nodes with custom inline icons (ALB, Containers, S3 Bucket, Transit Gateway,
     Secrets Manager, DB), and Animated Directional Connectors (S3 CRR, TGW Peering, Secrets CCR).
  2. Flowcharts: Start/End Terminators, Rectangular Process Boxes, Decision Diamonds (If/Else
     conditions), YES/NO Branching Arrows with live flow packets.
  3. ER / Schema Diagrams (Chen Notation): Rectangular Entities, Oval Attributes (PK badges),
     Relationship Diamonds, and explicit 1 / N / M Cardinality labels on edges.

Uses zero CSS blur filters for crisp, ultra-fast 4K 60fps rendering.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from core.studio_v31_brand_icons import brand_glyph_svg, svg_fit_text


def _pkt(x1: int, y1: int, x2: int, y2: int, col: str, phase: float = 0.0) -> str:
    return (
        f'<circle cx="{x1}" cy="{y1}" r="7.5" fill="{col}" stroke="#FFF" stroke-width="1.6" '
        f'data-pkt="{x1},{y1},{x2},{y2},{phase:.2f}"/>'
    )


def _service_icon(kind: str, cx: int, cy: int, col: str) -> str:
    """Crisp inline SVG icon glyphs for Cloud/Infra service nodes (zero external assets)."""
    k = str(kind or "").lower()
    if any(w in k for w in ("s3", "bucket", "storage", "blob")):
        return (
            f'<ellipse cx="{cx}" cy="{cy-10}" rx="18" ry="6" fill="#0B2239" stroke="{col}" stroke-width="2.2"/>'
            f'<path d="M{cx-18} {cy-10} L{cx-16} {cy+12} A16 5 0 0 0 {cx+16} {cy+12} L{cx+18} {cy-10}" fill="rgba(16,185,129,0.22)" stroke="{col}" stroke-width="2.2"/>'
        )
    if any(w in k for w in ("alb", "load", "balancer", "elb", "gateway")):
        return (
            f'<circle cx="{cx}" cy="{cy}" r="18" fill="#0D2244" stroke="{col}" stroke-width="2.2"/>'
            f'<line x1="{cx-10}" y1="{cy}" x2="{cx+10}" y2="{cy-8}" stroke="{col}" stroke-width="2.2"/>'
            f'<line x1="{cx-10}" y1="{cy}" x2="{cx+10}" y2="{cy+8}" stroke="{col}" stroke-width="2.2"/>'
            f'<circle cx="{cx+10}" cy="{cy-8}" r="3" fill="{col}"/><circle cx="{cx+10}" cy="{cy+8}" r="3" fill="{col}"/>'
        )
    if any(w in k for w in ("secret", "vault", "kms", "lock", "auth")):
        return (
            f'<rect x="{cx-13}" y="{cy-3}" width="26" height="19" rx="4" fill="#180D36" stroke="{col}" stroke-width="2.2"/>'
            f'<path d="M{cx-8} {cy-3} V{cy-10} A8 8 0 0 1 {cx+8} {cy-10} V{cy-3}" fill="none" stroke="{col}" stroke-width="2.2"/>'
        )
    if any(w in k for w in ("transit", "tgw", "router", "mesh", "peering")):
        return (
            f'<polygon points="{cx},{cy-18} {cx+18},{cy} {cx},{cy+18} {cx-18},{cy}" fill="#101C3E" stroke="{col}" stroke-width="2.2"/>'
            f'<circle cx="{cx}" cy="{cy}" r="5" fill="{col}"/>'
        )
    # Default Containers / Compute / Pods stacked cubes
    return (
        f'<rect x="{cx-16}" y="{cy-12}" width="16" height="16" rx="3" fill="#0B2239" stroke="{col}" stroke-width="2"/>'
        f'<rect x="{cx-1}" y="{cy-4}" width="16" height="16" rx="3" fill="rgba(56,189,248,0.22)" stroke="{col}" stroke-width="2"/>'
    )


# ---------------------------------------------------------------------------
# 1. ARCHITECTURE DIAGRAM (Dashed Region/VPC Boundaries + Service Nodes + Flows)
# ---------------------------------------------------------------------------

def _render_architecture_diagram(arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    gate = str(vd.get("gate_label") or "").strip()
    bounds = [b for b in (vd.get("boundaries") or []) if isinstance(b, dict)]
    nodes = [n for n in (vd.get("service_nodes") or []) if isinstance(n, dict)]
    conns = [c for c in (vd.get("connectors") or []) if isinstance(c, dict)]

    # Topic-faithful default Multi-Region AWS Architecture when custom specs aren't provided
    if not bounds or not nodes:
        if arch == "arch_vpc_subnet_zones":
            b1_lbl, b2_lbl = "PUBLIC SUBNET (10.0.1.0/24)", "PRIVATE SUBNET (10.0.2.0/24)"
            outer_lbl = gate or "AWS VPC BOUNDARY (10.0.0.0/16)"
            n_defs = [
                ("App Load Balancer", "alb", 240, 235, "#38BDF8"),
                ("NAT Gateway", "transit", 240, 420, "#FBBF24"),
                ("App Containers", "container", 700, 235, "#10B981"),
                ("Secrets Manager", "secret", 700, 405, "#A855F7"),
                ("S3 / Primary DB", "s3", 700, 575, "#22D3EE"),
            ]
            c_defs = [
                (0, 2, "HTTPS :443", "#38BDF8"),
                (2, 3, "Fetch Secret", "#A855F7"),
                (3, 4, "IAM Read/Write", "#10B981"),
            ]
        else:
            b1_lbl = str(bounds[0].get("label", "REGION 1 (Primary)") if len(bounds) > 0 else "REGION 1 (Primary)")
            b2_lbl = str(bounds[1].get("label", "REGION 2 (DR / Standby)") if len(bounds) > 1 else "REGION 2 (DR / Standby)")
            outer_lbl = gate or "GLOBAL CLOUD ARCHITECTURE BOUNDARY"
            n_defs = [
                ("App Load Balancer", "alb", 225, 225, "#38BDF8"),
                ("Containers Cluster", "container", 225, 360, "#10B981"),
                ("S3 Bucket (Primary)", "s3", 225, 495, "#22D3EE"),
                ("Secrets Manager", "secret", 225, 630, "#A855F7"),
                ("ALB (Region 2)", "alb", 715, 225, "#38BDF8"),
                ("Containers (DR)", "container", 715, 360, "#10B981"),
                ("S3 Bucket (Replica)", "s3", 715, 495, "#22D3EE"),
                ("Secrets Replica", "secret", 715, 630, "#A855F7"),
            ]
            c_defs = [
                (1, 5, "TGW Peering", "#FBBF24"),
                (2, 6, "S3 CRR (Async)", "#22D3EE"),
                (3, 7, "Secrets CCR", "#A855F7"),
            ]
    else:
        outer_lbl = gate or str(vd.get("source_label") or "VPC / CLOUD BOUNDARY")
        b1_lbl = str(bounds[0].get("label") or "ZONE A / REGION 1")
        b2_lbl = str(bounds[1].get("label") or "ZONE B / REGION 2") if len(bounds) > 1 else "ZONE B / SUBNET 2"
        n_defs = []
        for idx, nd in enumerate(nodes[:8]):
            col_side = 225 if idx < 4 else 715
            row_i = idx if idx < 4 else idx - 4
            n_defs.append((
                str(nd.get("label") or nd.get("name") or f"Service {idx+1}")[:22],
                str(nd.get("icon") or nd.get("kind") or "container"),
                col_side, 225 + row_i * 135,
                ["#38BDF8", "#10B981", "#22D3EE", "#A855F7"][row_i % 4],
            ))
        c_defs = []
        for cn in conns[:4]:
            c_defs.append((
                max(0, min(len(n_defs) - 1, int(cn.get("from", 0)))),
                max(0, min(len(n_defs) - 1, int(cn.get("to", min(len(n_defs) - 1, 1))))),
                str(cn.get("label") or "DATA FLOW")[:18],
                "#FBBF24" if "tgw" in str(cn.get("label", "")).lower() else "#22D3EE",
            ))

    node_svg, conn_svg, pkt_svg = [], [], []
    # Optional central Transit Gateway hub for cross-region mesh
    has_tgw = any("tgw" in lbl.lower() or "peering" in lbl.lower() for _, _, lbl, _ in c_defs)
    for idx, (s_i, t_i, fl_lbl, col) in enumerate(c_defs):
        sx, sy = n_defs[s_i][2], n_defs[s_i][3]
        tx, ty = n_defs[t_i][2], n_defs[t_i][3]
        same_col = abs(sx - tx) < 40
        if same_col:
            # Vertical connector between vertically stacked nodes in the same subnet/zone
            x1, y1, x2, y2 = sx, sy + 44, tx, ty - 44
            mid_x, mid_y = sx + 88, (y1 + y2) // 2
            conn_svg.append(
                f'<g data-rev="{0.26 + idx * 0.12:.2f}">'
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="4" data-scan="line"/>'
                f'<polygon points="{x2},{y2} {x2-7},{y2-12} {x2+7},{y2-12}" fill="{col}"/>'
                f'<rect x="{mid_x-70}" y="{mid_y-16}" width="140" height="30" rx="8" fill="#071329" stroke="{col}" stroke-width="1.8"/>'
                f'<text x="{mid_x}" y="{mid_y+4}" text-anchor="middle" fill="{col}" font-size="14" font-weight="900" font-family="Consolas,monospace">{esc(fl_lbl[:15])}</text>'
                f'</g>'
            )
            pkt_svg.append(_pkt(x1, y1, x2, y2, col, idx * 0.24))
            continue

        mid_x, mid_y = (sx + tx) // 2, (sy + ty) // 2
        is_tgw_line = ("tgw" in fl_lbl.lower() or "peering" in fl_lbl.lower()) and has_tgw
        pill_html = "" if is_tgw_line else (
            f'<rect x="{mid_x-92}" y="{mid_y-44}" width="184" height="32" rx="8" fill="#071329" stroke="{col}" stroke-width="1.8"/>'
            f'<text x="{mid_x}" y="{mid_y-22}" text-anchor="middle" fill="{col}" font-size="16" font-weight="900" font-family="Consolas,monospace">{esc(fl_lbl)}</text>'
        )
        conn_svg.append(
            f'<g data-rev="{0.26 + idx * 0.12:.2f}">'
            f'<line x1="{sx+135}" y1="{sy}" x2="{tx-135}" y2="{ty}" stroke="{col}" stroke-width="4" stroke-dasharray="10 6" data-scan="line"/>'
            f'<polygon points="{tx-135},{ty} {tx-148},{ty-8} {tx-148},{ty+8}" fill="{col}"/>'
            f'{pill_html}'
            f'</g>'
        )
        pkt_svg.append(_pkt(sx + 135, sy, tx - 135, ty, col, idx * 0.24))

    for i, (nm, kind, cx, cy, col) in enumerate(n_defs):
        kl = str(kind or "").lower()
        ic_svg = (
            brand_glyph_svg(kl, cx - 100, cy, scale=0.68)
            if any(b in kl for b in ("claude", "chatgpt", "gemini", "aws", "gcp", "sap", "snowflake", "oracle", "python", "airflow"))
            else _service_icon(kind, cx - 102, cy, col)
        )
        node_svg.append(
            f'<g data-rev="{0.10 + i * 0.07:.2f}">'
            f'<polygon points="{cx-125},{cy+44} {cx+135},{cy+44} {cx+123},{cy+54} {cx-135},{cy+54}" fill="#040D1E" stroke="{col}" stroke-width="1.6"/>'
            f'<rect x="{cx-135}" y="{cy-44}" width="270" height="88" rx="14" fill="rgba(10,23,46,0.96)" stroke="{col}" stroke-width="2.5"/>'
            f'{ic_svg}'
            f'{svg_fit_text(cx + 22, cy + 6, nm, max_w=192, base_fs=17, min_fs=12, fill="#F8FAFC", max_lines=2)}'
            f'</g>'
        )

    tgw_badge = (
        '<g data-rev="0.32"><polygon points="470,310 548,360 470,410 392,360" fill="#181238" stroke="#FBBF24" stroke-width="3"/>'
        '<text x="470" y="357" text-anchor="middle" fill="#FDE68A" font-size="14" font-weight="900" font-family="Consolas,monospace">TGW</text>'
        '<text x="470" y="376" text-anchor="middle" fill="#FDE68A" font-size="13" font-weight="800" font-family="Consolas,monospace">PEERING</text></g>'
        if has_tgw else ""
    )

    return f"""
    <div class="stage-svg-box">
      <svg viewBox="0 0 940 800">
        <!-- Outer VPC / Cloud Dashed Boundary (Blue) -->
        <rect x="26" y="28" width="888" height="726" rx="26" fill="rgba(8,20,42,0.45)" stroke="#38BDF8" stroke-width="3" stroke-dasharray="14 8" data-rev="0.03"/>
        <rect x="52" y="14" width="385" height="32" rx="8" fill="#071934" stroke="#38BDF8" stroke-width="2" data-rev="0.03"/>
        <text x="244" y="36" text-anchor="middle" fill="#67E8F9" font-size="16" font-weight="900" font-family="Consolas,monospace">{esc(outer_lbl[:34])}</text>
        <!-- Left Region / VPC Dashed Boundary (Green) -->
        <rect x="54" y="92" width="342" height="625" rx="22" fill="rgba(16,185,129,0.06)" stroke="#10B981" stroke-width="3" stroke-dasharray="12 8" data-rev="0.06"/>
        {svg_fit_text(225, 132, b1_lbl, max_w=310, base_fs=18, min_fs=13, fill="#6EE7B7", max_lines=1)}
        <!-- Right Region / VPC Dashed Boundary (Blue/Cyan) -->
        <rect x="544" y="92" width="342" height="625" rx="22" fill="rgba(56,189,248,0.06)" stroke="#38BDF8" stroke-width="3" stroke-dasharray="12 8" data-rev="0.08"/>
        {svg_fit_text(715, 132, b2_lbl, max_w=310, base_fs=18, min_fs=13, fill="#BAE6FD", max_lines=1)}
        {"".join(conn_svg)}{"".join(pkt_svg)}{"".join(node_svg)}{tgw_badge}
      </svg>
    </div>"""


# ---------------------------------------------------------------------------
# 2. FLOWCHART ENGINE (Terminator + Process Boxes + Decision Diamond + YES/NO)
# ---------------------------------------------------------------------------

def _render_flowchart_diagram(arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    slabs = [str(s).strip() for s in (vd.get("slabs") or []) if str(s).strip()]
    step_in = slabs[0] if len(slabs) > 0 else "Receive Request / Input"
    cond = str(vd.get("gate_label") or (slabs[1] if len(slabs) > 1 else "Condition Valid?"))[:22]
    yes_act = slabs[2] if len(slabs) > 2 else "Execute Optimal Path"
    no_act = slabs[3] if len(slabs) > 3 else "Fallback / Alert Guard"

    return f"""
    <div class="stage-svg-box">
      <svg viewBox="0 0 940 800">
        <!-- Start Terminator (Pill) -->
        <g data-rev="0.06">
          <rect x="305" y="42" width="330" height="66" rx="33" fill="rgba(34,211,238,0.18)" stroke="#22D3EE" stroke-width="3"/>
          <text x="470" y="83" text-anchor="middle" fill="#67E8F9" font-size="22" font-weight="900" font-family="Consolas,monospace">START FLOW</text>
        </g>
        <!-- Connector 1 -->
        <line x1="470" y1="108" x2="470" y2="162" stroke="#22D3EE" stroke-width="4.5" data-scan="line" data-rev="0.12"/>
        {_pkt(470, 108, 470, 162, "#22D3EE", 0.0)}
        <!-- Process Box 1 (Rectangle) -->
        <g data-rev="0.16">
          <rect x="215" y="164" width="510" height="86" rx="14" fill="#0B1F3F" stroke="#38BDF8" stroke-width="3"/>
          <text x="470" y="216" text-anchor="middle" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(step_in[:30])}</text>
        </g>
        <!-- Connector 2 -->
        <line x1="470" y1="250" x2="470" y2="302" stroke="#A855F7" stroke-width="4.5" data-scan="line" data-rev="0.24"/>
        {_pkt(470, 250, 470, 302, "#A855F7", 0.2)}
        <!-- Decision Diamond (If / Else) -->
        <g data-rev="0.28">
          <polygon points="470,304 660,410 470,516 280,410" fill="rgba(251,191,36,0.16)" stroke="#FBBF24" stroke-width="3.5"/>
          <text x="470" y="405" text-anchor="middle" fill="#FDE68A" font-size="20" font-weight="900" font-family="Consolas,monospace">IF / DECISION</text>
          <text x="470" y="434" text-anchor="middle" fill="#FFF" font-size="19" font-weight="800" font-family="Consolas,monospace">{esc(cond)}</text>
        </g>
        <!-- Left YES Arrow + Process Box -->
        <g data-rev="0.42">
          <path d="M 280 410 L 185 410 L 185 552" fill="none" stroke="#10B981" stroke-width="4.5"/>
          <polygon points="185,565 175,548 195,548" fill="#10B981"/>
          <rect x="148" y="388" width="76" height="32" rx="8" fill="#06261B" stroke="#10B981" stroke-width="2"/>
          <text x="186" y="410" text-anchor="middle" fill="#6EE7B7" font-size="17" font-weight="900">YES ✓</text>
          <rect x="44" y="568" width="335" height="94" rx="14" fill="rgba(16,185,129,0.18)" stroke="#10B981" stroke-width="3"/>
          {svg_fit_text(211, 620, yes_act, max_w=305, base_fs=20, min_fs=13, fill="#A7F3D0", max_lines=2)}
        </g>
        {_pkt(280, 410, 185, 560, "#10B981", 0.45)}
        <!-- Right NO Arrow + Process Box -->
        <g data-rev="0.48">
          <path d="M 660 410 L 755 410 L 755 552" fill="none" stroke="#F43F5E" stroke-width="4.5"/>
          <polygon points="755,565 745,548 765,548" fill="#F43F5E"/>
          <rect x="717" y="388" width="76" height="32" rx="8" fill="#3B0B1A" stroke="#F43F5E" stroke-width="2"/>
          <text x="755" y="410" text-anchor="middle" fill="#FDA4AF" font-size="17" font-weight="900">NO ✕</text>
          <rect x="560" y="568" width="335" height="94" rx="14" fill="rgba(244,63,94,0.16)" stroke="#F43F5E" stroke-width="3"/>
          {svg_fit_text(727, 620, no_act, max_w=305, base_fs=20, min_fs=13, fill="#FDA4AF", max_lines=2)}
        </g>
        {_pkt(660, 410, 755, 560, "#F43F5E", 0.55)}
        <!-- End Output Bar -->
        <g data-rev="0.62">
          <rect x="260" y="696" width="420" height="62" rx="31" fill="#0B1E3D" stroke="{acc}" stroke-width="3"/>
          <text x="470" y="735" text-anchor="middle" fill="{acc}" font-size="20" font-weight="900" font-family="Consolas,monospace">RETURN DETERMINISTIC RESULT ✓</text>
        </g>
      </svg>
    </div>"""


# ---------------------------------------------------------------------------
# 3. ER / SCHEMA DIAGRAM ENGINE (Entities + Oval Attributes + Diamond Relationships + 1/N/M)
# ---------------------------------------------------------------------------

def _render_er_diagram(arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    raw_ents = [str(e) for e in (vd.get("entities") or []) if str(e).strip()]
    if len(raw_ents) < 2:
        ents = ["EMPLOYEE", "DEPARTMENT", "PROJECT", "DEPENDENT"]
    elif len(raw_ents) == 2:
        ents = [raw_ents[0], raw_ents[1], "AUDIT_LOG", "METADATA"]
    elif len(raw_ents) == 3:
        ents = [raw_ents[0], raw_ents[1], raw_ents[2], "DETAIL_LINE"]
    else:
        ents = raw_ents[:6]
    extra_ents = "".join(
        f'<g data-rev="0.54"><line x1="712" y1="298" x2="712" y2="395" stroke="#22D3EE" stroke-width="3" data-scan="line"/>'
        f'<rect x="615" y="395" width="194" height="58" rx="10" fill="#0B1E3D" stroke="#22D3EE" stroke-width="2.5"/>'
        f'{svg_fit_text(712, 430, ex_nm, max_w=174, base_fs=17, min_fs=12, fill="#67E8F9", max_lines=1)}</g>'
        for ex_nm in ents[4:5]
    )
    rels = [r for r in (vd.get("relationships") or []) if isinstance(r, dict)]
    if len(rels) < 2:
        rels = [
            {"label": "WORKS_FOR", "left_card": "N", "right_card": "1"},
            {"label": "WORKS_ON", "left_card": "M", "right_card": "N"},
            {"label": "HAS_MANY", "left_card": "1", "right_card": "N"},
        ]
    attrs = [str(a) for a in (vd.get("attributes") or []) if str(a).strip()]
    if len(attrs) < 4:
        attrs = ["Emp_ID (PK)", "Name", "Salary", "Start_date", "Location", "Dept_ID (PK)"]

    # Primary Entities placed cleanly with Relationship Diamonds & Cardinality 1, N, M between them
    r1 = rels[0]
    r2 = rels[1]
    r3 = rels[2] if len(rels) > 2 else {"label": "OWNS", "left_card": "1", "right_card": "N"}

    return f"""
    <div class="stage-svg-box">
      <svg viewBox="0 0 940 800">
        <!-- Oval Attributes for EMPLOYEE (Top-Left) -->
        <g data-rev="0.16">
          <line x1="215" y1="215" x2="115" y2="105" stroke="#38BDF8" stroke-width="2.5"/>
          <ellipse cx="115" cy="92" rx="82" ry="30" fill="#0B1E3D" stroke="#FBBF24" stroke-width="2.5"/>
          <text x="115" y="99" text-anchor="middle" fill="#FDE68A" font-size="16" font-weight="900" text-decoration="underline">{esc(attrs[0][:14])}</text>
          <line x1="250" y1="215" x2="295" y2="105" stroke="#38BDF8" stroke-width="2.5"/>
          <ellipse cx="295" cy="92" rx="68" ry="28" fill="#0B1E3D" stroke="#38BDF8" stroke-width="2.2"/>
          <text x="295" y="99" text-anchor="middle" fill="#BAE6FD" font-size="16" font-weight="800">{esc(attrs[1][:12])}</text>
          <line x1="140" y1="260" x2="88" y2="365" stroke="#38BDF8" stroke-width="2.5"/>
          <ellipse cx="88" cy="382" rx="68" ry="28" fill="#0B1E3D" stroke="#38BDF8" stroke-width="2.2"/>
          <text x="88" y="389" text-anchor="middle" fill="#BAE6FD" font-size="16" font-weight="800">{esc(attrs[2][:12])}</text>
        </g>

        <!-- Oval Attributes for DEPARTMENT (Top-Right) -->
        <g data-rev="0.22">
          <line x1="725" y1="215" x2="670" y2="105" stroke="#10B981" stroke-width="2.5"/>
          <ellipse cx="670" cy="92" rx="76" ry="28" fill="#08241C" stroke="#FBBF24" stroke-width="2.2"/>
          <text x="670" y="99" text-anchor="middle" fill="#FDE68A" font-size="15" font-weight="900">{esc(attrs[5][:14])}</text>
          <line x1="775" y1="215" x2="840" y2="105" stroke="#10B981" stroke-width="2.5"/>
          <ellipse cx="840" cy="92" rx="68" ry="28" fill="#08241C" stroke="#10B981" stroke-width="2.2"/>
          <text x="840" y="99" text-anchor="middle" fill="#A7F3D0" font-size="16" font-weight="800">{esc(attrs[4][:12])}</text>
        </g>

        <!-- Relationship 1: EMPLOYEE (N) <-> WORKS_FOR <-> (1) DEPARTMENT -->
        <g data-rev="0.28">
          <line x1="340" y1="255" x2="600" y2="255" stroke="#A855F7" stroke-width="4" data-scan="line"/>
          <polygon points="470,205 550,255 470,305 390,255" fill="#1A1038" stroke="#A855F7" stroke-width="3"/>
          <text x="470" y="261" text-anchor="middle" fill="#E9D5FF" font-size="15" font-weight="900" font-family="Consolas,monospace">{esc(str(r1.get("label","WORKS_FOR"))[:11])}</text>
          <circle cx="362" cy="230" r="16" fill="#22D3EE"/><text x="362" y="236" text-anchor="middle" fill="#041020" font-size="17" font-weight="900">{esc(r1.get("left_card","N"))}</text>
          <circle cx="578" cy="230" r="16" fill="#10B981"/><text x="578" y="236" text-anchor="middle" fill="#041020" font-size="17" font-weight="900">{esc(r1.get("right_card","1"))}</text>
        </g>
        {_pkt(340, 255, 600, 255, "#A855F7", 0.1)}

        <!-- Relationship 2: EMPLOYEE (M) <-> WORKS_ON <-> (N) PROJECT -->
        <g data-rev="0.38">
          <line x1="230" y1="298" x2="230" y2="575" stroke="#22D3EE" stroke-width="4" data-scan="line"/>
          <polygon points="230,395 315,438 230,481 145,438" fill="#0D203E" stroke="#22D3EE" stroke-width="3"/>
          <text x="230" y="444" text-anchor="middle" fill="#67E8F9" font-size="15" font-weight="900" font-family="Consolas,monospace">{esc(str(r2.get("label","WORKS_ON"))[:11])}</text>
          <circle cx="258" cy="332" r="16" fill="#22D3EE"/><text x="258" y="338" text-anchor="middle" fill="#041020" font-size="17" font-weight="900">{esc(r2.get("left_card","M"))}</text>
          <circle cx="258" cy="542" r="16" fill="#FBBF24"/><text x="258" y="548" text-anchor="middle" fill="#041020" font-size="17" font-weight="900">{esc(r2.get("right_card","N"))}</text>
        </g>

        <!-- Relationship 3: PROJECT <-> HAS_MANY / MANAGES <-> DEPENDENT -->
        <g data-rev="0.46">
          <line x1="340" y1="620" x2="600" y2="620" stroke="#FBBF24" stroke-width="4" data-scan="line"/>
          <polygon points="470,572 550,620 470,668 390,620" fill="#231908" stroke="#FBBF24" stroke-width="3"/>
          <text x="470" y="626" text-anchor="middle" fill="#FDE68A" font-size="15" font-weight="900" font-family="Consolas,monospace">{esc(str(r3.get("label","HAS_MANY"))[:11])}</text>
          <circle cx="362" cy="596" r="16" fill="#FBBF24"/><text x="362" y="602" text-anchor="middle" fill="#041020" font-size="17" font-weight="900">{esc(r3.get("left_card","1"))}</text>
          <circle cx="578" cy="596" r="16" fill="#F43F5E"/><text x="578" y="602" text-anchor="middle" fill="#FFF" font-size="17" font-weight="900">{esc(r3.get("right_card","N"))}</text>
        </g>

        <!-- Entity Rectangles (EMPLOYEE, DEPARTMENT, PROJECT, DEPENDENT + optional 5th Entity) -->
        <g data-rev="0.08">
          <rect x="115" y="212" width="225" height="86" rx="10" fill="#0E274D" stroke="#22D3EE" stroke-width="3.5"/>
          {svg_fit_text(227, 263, ents[0], max_w=204, base_fs=22, min_fs=13, fill="#FFF", max_lines=1)}
        </g>
        <g data-rev="0.12">
          <rect x="600" y="212" width="225" height="86" rx="10" fill="#092B24" stroke="#10B981" stroke-width="3.5"/>
          {svg_fit_text(712, 263, ents[1], max_w=204, base_fs=22, min_fs=13, fill="#A7F3D0", max_lines=1)}
        </g>
        <g data-rev="0.32">
          <rect x="115" y="576" width="225" height="86" rx="10" fill="#171038" stroke="#A855F7" stroke-width="3.5"/>
          {svg_fit_text(227, 627, ents[2], max_w=204, base_fs=22, min_fs=13, fill="#E9D5FF", max_lines=1)}
        </g>
        <g data-rev="0.40">
          <rect x="600" y="576" width="225" height="86" rx="10" fill="#2A1220" stroke="#F43F5E" stroke-width="3.5"/>
          {svg_fit_text(712, 627, ents[3], max_w=204, base_fs=22, min_fs=13, fill="#FDA4AF", max_lines=1)}
          <line x1="712" y1="662" x2="780" y2="715" stroke="#F43F5E" stroke-width="2.5"/>
          <ellipse cx="780" cy="732" rx="82" ry="26" fill="#2A1220" stroke="#F43F5E" stroke-width="2"/>
          {svg_fit_text(780, 738, attrs[3], max_w=140, base_fs=15, min_fs=11, fill="#FECDD3", max_lines=1)}
        </g>
        {extra_ents}
      </svg>
    </div>"""


def render_diagram_archetype(
    arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str],
) -> Optional[str]:
    """Dispatch the 9 canonical Architecture, Flowchart, and ER Schema diagram archetypes."""
    if arch in ("cloud_multi_region_architecture", "arch_vpc_subnet_zones", "arch_microservice_boundary_map"):
        return _render_architecture_diagram(arch, vd, acc, esc)
    if arch in ("logic_decision_flowchart", "algo_branch_flowchart", "sre_incident_triage_flowchart"):
        return _render_flowchart_diagram(arch, vd, acc, esc)
    if arch in ("sql_er_chen_diagram", "sql_er_one_to_many_schema", "de_lakehouse_entity_er_map"):
        return _render_er_diagram(arch, vd, acc, esc)
    return None
