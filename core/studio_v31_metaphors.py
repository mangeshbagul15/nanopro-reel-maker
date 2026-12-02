"""
Studio V31 — Phase 2 Expansion: 32 Specialized 2.5D Cyber Hologram Metaphors.

Provides parameterized, zero-blur-CSS, 4K-ready inline SVG/HTML builders for the 32
Phase 2 archetypes across SQL Internals, Python Internals, AI/LLM/Agents,
Data Engineering, Distributed Systems, Algorithms, Security & Architecture Blueprints.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List


def _safe_items(vd: Dict[str, Any], default_list: List[str], limit: int = 6) -> List[str]:
    slabs = [str(s).strip() for s in (vd.get("slabs") or []) if str(s).strip()]
    return (slabs if slabs else default_list)[:limit]


def _safe_rows(vd: Dict[str, Any], default_rows: List[Dict[str, str]], limit: int = 5) -> List[Dict[str, str]]:
    rows = [r for r in (vd.get("rows") or []) if isinstance(r, dict)]
    return (rows if rows else default_rows)[:limit]


# ---------------------------------------------------------------------------
# Family 1: SQL Sliding Frame, CTE Vault, MVCC Timeline, ACID Vault, Airlock
# ---------------------------------------------------------------------------

def _render_sliding_and_vault(
    arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str],
    l_lbl: str, r_lbl: str, gate_lbl: str,
) -> str:
    if arch == "sql_window_sliding_frame":
        rows = _safe_rows(vd, [
            {"id": "#1", "k": "IT • Emp1", "v": "50k -> rank 1", "status": "pass"},
            {"id": "#2", "k": "IT • Emp2", "v": "64k -> rank 2", "status": "pass"},
            {"id": "#3", "k": "HR • Emp3", "v": "38k -> rank 1", "status": "pass"},
            {"id": "#4", "k": "HR • Emp4", "v": "45k -> rank 2", "status": "pass"},
        ], 4)
        cards = []
        for i, r in enumerate(rows):
            y = 145 + i * 145
            in_win = i in (1, 2)
            col = "#FBBF24" if in_win else "#22D3EE"
            bg = "rgba(251,191,36,0.16)" if in_win else "rgba(12,28,56,0.9)"
            cards.append(
                f'<g data-rev="{0.10 + i * 0.12:.2f}">'
                f'<rect x="70" y="{y}" width="800" height="94" rx="14" fill="{bg}" stroke="{col}" stroke-width="2.5"/>'
                f'<text x="108" y="{y+56}" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(r.get("id",""))}  {esc(str(r.get("k",""))[:20])}</text>'
                f'<text x="835" y="{y+56}" text-anchor="end" fill="{col}" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(str(r.get("v",""))[:22])}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="44" y="42" width="852" height="58" rx="12" fill="#0A1B38" stroke="{acc}" stroke-width="2.2"/>
            <text x="470" y="79" text-anchor="middle" fill="{acc}" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(gate_lbl or "OVER (PARTITION BY dept ORDER BY salary)")}</text>
            {"".join(cards)}
            <rect x="48" y="275" width="844" height="270" rx="22" fill="none" stroke="#FBBF24" stroke-width="4" stroke-dasharray="14 8" data-rev="0.35"/>
            <rect x="330" y="720" width="280" height="44" rx="11" fill="#1F1605" stroke="#FBBF24" stroke-width="2" data-rev="0.45"/>
            <text x="470" y="749" text-anchor="middle" fill="#FDE68A" font-size="19" font-weight="900" font-family="Consolas,monospace">SLIDING WINDOW FRAME</text>
          </svg>
        </div>"""

    if arch == "sql_cte_temp_vault":
        slabs = _safe_items(vd, ["WITH ranked_cte AS (...)", "Materialized / Inlined Scope", "SELECT * FROM ranked_cte", "Scoped & Disappears cleanly"], 4)
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <g data-rev="0.08">
              <rect x="110" y="60" width="720" height="230" rx="22" fill="rgba(16,38,76,0.92)" stroke="#22D3EE" stroke-width="3.5"/>
              <rect x="150" y="38" width="290" height="44" rx="10" fill="#082038" stroke="#22D3EE" stroke-width="2.5"/>
              <text x="295" y="67" text-anchor="middle" fill="#67E8F9" font-size="20" font-weight="900" font-family="Consolas,monospace">1. TEMP CTE VAULT</text>
              <text x="470" y="158" text-anchor="middle" fill="#F8FAFC" font-size="25" font-weight="900" font-family="Consolas,monospace">{esc(slabs[0][:34])}</text>
              <text x="470" y="220" text-anchor="middle" fill="#94A3B8" font-size="21" font-weight="700" font-family="Consolas,monospace">{esc(slabs[1][:38])}</text>
            </g>
            <g data-rev="0.28">
              <line x1="340" y1="290" x2="340" y2="455" stroke="{acc}" stroke-width="6" stroke-dasharray="10 6"/>
              <line x1="600" y1="290" x2="600" y2="455" stroke="#A855F7" stroke-width="6" stroke-dasharray="10 6"/>
              <polygon points="340,475 322,445 358,445" fill="{acc}"/>
              <polygon points="600,475 582,445 618,445" fill="#A855F7"/>
            </g>
            <g data-rev="0.40">
              <rect x="110" y="485" width="720" height="235" rx="22" fill="rgba(22,14,52,0.92)" stroke="#A855F7" stroke-width="3.5"/>
              <rect x="150" y="462" width="290" height="44" rx="10" fill="#1C0E3A" stroke="#A855F7" stroke-width="2.5"/>
              <text x="295" y="491" text-anchor="middle" fill="#D8B4FE" font-size="20" font-weight="900" font-family="Consolas,monospace">2. MAIN CONSUMER QUERY</text>
              <text x="470" y="585" text-anchor="middle" fill="#F8FAFC" font-size="25" font-weight="900" font-family="Consolas,monospace">{esc(slabs[2][:34])}</text>
              <text x="470" y="648" text-anchor="middle" fill="#6EE7B7" font-size="21" font-weight="800" font-family="Consolas,monospace">✓ {esc(slabs[3][:34])}</text>
            </g>
          </svg>
        </div>"""

    if arch == "sql_mvcc_snapshot_timeline":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="68" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">MVCC SNAPSHOT ISOLATION</text>
            <line x1="80" y1="230" x2="860" y2="230" stroke="#22D3EE" stroke-width="5" data-rev="0.08"/>
            <line x1="80" y1="530" x2="860" y2="530" stroke="#A855F7" stroke-width="5" data-rev="0.12"/>
            <line x1="360" y1="115" x2="360" y2="690" stroke="#10B981" stroke-width="4" stroke-dasharray="10 7" data-rev="0.22"/>
            <rect x="245" y="695" width="230" height="42" rx="10" fill="#06261B" stroke="#10B981" stroke-width="2" data-rev="0.24"/>
            <text x="360" y="722" text-anchor="middle" fill="#6EE7B7" font-size="18" font-weight="900" font-family="Consolas,monospace">SNAPSHOT T0 LOCK</text>
            <g data-rev="0.18">
              <rect x="95" y="150" width="230" height="72" rx="14" fill="#0A2240" stroke="#22D3EE" stroke-width="2.5"/>
              <text x="210" y="195" text-anchor="middle" fill="#F8FAFC" font-size="20" font-weight="900" font-family="Consolas,monospace">TX-A: BEGIN READ</text>
            </g>
            <g data-rev="0.34">
              <rect x="430" y="450" width="270" height="72" rx="14" fill="rgba(244,63,94,0.22)" stroke="#F43F5E" stroke-width="2.5"/>
              <text x="565" y="495" text-anchor="middle" fill="#FDA4AF" font-size="20" font-weight="900" font-family="Consolas,monospace">TX-B: UNCOMMITTED</text>
            </g>
            <g data-rev="0.52">
              <rect x="460" y="150" width="360" height="72" rx="14" fill="rgba(16,185,129,0.2)" stroke="#10B981" stroke-width="2.5"/>
              <text x="640" y="195" text-anchor="middle" fill="#A7F3D0" font-size="20" font-weight="900" font-family="Consolas,monospace">READS CLEAN V1 (NO DIRTY!)</text>
            </g>
          </svg>
        </div>"""

    if arch == "sql_acid_vault_commit":
        shields = _safe_items(vd, ["ATOMICITY (All/None)", "CONSISTENCY (Rules)", "ISOLATION (Concurrent)", "DURABILITY (WAL Disk)"], 4)
        coords = [(235, 220), (705, 220), (235, 580), (705, 580)]
        cols = ["#22D3EE", "#10B981", "#A855F7", "#FBBF24"]
        nodes = []
        for i, (cx, cy) in enumerate(coords):
            c = cols[i]
            nodes.append(
                f'<g data-rev="{0.10 + i * 0.13:.2f}">'
                f'<line x1="470" y1="400" x2="{cx}" y2="{cy}" stroke="{c}" stroke-width="3.5" stroke-dasharray="8 6"/>'
                f'<rect x="{cx-175}" y="{cy-55}" width="350" height="110" rx="18" fill="#0B1B38" stroke="{c}" stroke-width="3"/>'
                f'<text x="{cx}" y="{cy+8}" text-anchor="middle" fill="#F8FAFC" font-size="21" font-weight="900" font-family="Consolas,monospace">{esc(shields[i][:24])}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            {"".join(nodes)}
            <g data-rev="0.06">
              <circle cx="470" cy="400" r="102" fill="#071329" stroke="{acc}" stroke-width="4.5"/>
              <text x="470" y="395" text-anchor="middle" fill="{acc}" font-size="23" font-weight="900" font-family="Consolas,monospace">ACID WAL</text>
              <text x="470" y="425" text-anchor="middle" fill="#6EE7B7" font-size="18" font-weight="800" font-family="Consolas,monospace">COMMIT ✓</text>
            </g>
          </svg>
        </div>"""

    # py_context_manager_airlock
    slabs = _safe_items(vd, ["1. __enter__() OPEN", "2. EXECUTE WORK", "3. ERROR / NORMAL", "4. __exit__() SEAL ✓"], 4)
    return f"""
    <div class="stage-svg-box">
      <svg viewBox="0 0 940 800">
        <g data-rev="0.08">
          <rect x="65" y="130" width="220" height="520" rx="18" fill="rgba(34,211,238,0.14)" stroke="#22D3EE" stroke-width="3"/>
          <text x="175" y="385" text-anchor="middle" fill="#67E8F9" font-size="20" font-weight="900" font-family="Consolas,monospace">{esc(slabs[0][:18])}</text>
        </g>
        <g data-rev="0.24">
          <rect x="330" y="185" width="280" height="190" rx="18" fill="#0D2244" stroke="#A855F7" stroke-width="3"/>
          <text x="470" y="285" text-anchor="middle" fill="#F8FAFC" font-size="21" font-weight="900" font-family="Consolas,monospace">{esc(slabs[1][:20])}</text>
          <rect x="330" y="420" width="280" height="175" rx="18" fill="rgba(244,63,94,0.15)" stroke="#F43F5E" stroke-width="3"/>
          <text x="470" y="515" text-anchor="middle" fill="#FDA4AF" font-size="20" font-weight="900" font-family="Consolas,monospace">{esc(slabs[2][:20])}</text>
        </g>
        <g data-rev="0.44">
          <rect x="655" y="130" width="220" height="520" rx="18" fill="rgba(16,185,129,0.16)" stroke="#10B981" stroke-width="3.5"/>
          <text x="765" y="385" text-anchor="middle" fill="#A7F3D0" font-size="20" font-weight="900" font-family="Consolas,monospace">{esc(slabs[3][:18])}</text>
        </g>
        <line x1="285" y1="390" x2="330" y2="280" stroke="{acc}" stroke-width="4"/>
        <line x1="610" y1="280" x2="655" y2="390" stroke="#10B981" stroke-width="4"/>
        <line x1="610" y1="505" x2="655" y2="410" stroke="#10B981" stroke-width="4"/>
      </svg>
    </div>"""


# ---------------------------------------------------------------------------
# Family 2: Python Generators, Decorators, Hash Buckets, GC Sweep, Async Lanes
# ---------------------------------------------------------------------------

def _render_python_internals(arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    if arch == "py_generator_lazy_dispenser":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <g data-rev="0.08">
              <rect x="75" y="80" width="790" height="250" rx="20" fill="rgba(244,63,94,0.14)" stroke="#F43F5E" stroke-width="3"/>
              <text x="115" y="135" fill="#FDA4AF" font-size="24" font-weight="900" font-family="Consolas,monospace">✕ LIST [x for x in 10M] — EAGER RAM SPIKE</text>
              <rect x="115" y="175" width="710" height="95" rx="14" fill="#2A0F1B" stroke="#F43F5E" stroke-width="2"/>
              <rect x="122" y="182" width="640" height="81" rx="10" fill="rgba(244,63,94,0.45)"/>
              <text x="470" y="232" text-anchor="middle" fill="#FFF" font-size="24" font-weight="900" font-family="Consolas,monospace">4.8 GB RAM ALLOCATED UPFRONT</text>
            </g>
            <g data-rev="0.30">
              <rect x="75" y="420" width="790" height="295" rx="20" fill="rgba(16,185,129,0.14)" stroke="#10B981" stroke-width="3"/>
              <text x="115" y="475" fill="#6EE7B7" font-size="24" font-weight="900" font-family="Consolas,monospace">⚡ GENERATOR (yield) — LAZY O(1) DISPENSER</text>
              <rect x="115" y="520" width="230" height="115" rx="16" fill="#0B2239" stroke="#22D3EE" stroke-width="2.5"/>
              <text x="230" y="586" text-anchor="middle" fill="#67E8F9" font-size="22" font-weight="900" font-family="Consolas,monospace">next(gen)</text>
              <line x1="345" y1="578" x2="545" y2="578" stroke="#10B981" stroke-width="6" stroke-dasharray="10 6"/>
              <circle cx="445" cy="578" r="24" fill="#10B981"/><text x="445" y="586" text-anchor="middle" fill="#021810" font-size="19" font-weight="900">1</text>
              <rect x="550" y="520" width="275" height="115" rx="16" fill="#08241C" stroke="#10B981" stroke-width="2.5"/>
              <text x="687" y="586" text-anchor="middle" fill="#A7F3D0" font-size="22" font-weight="900" font-family="Consolas,monospace">128 BYTES RAM ✓</text>
            </g>
          </svg>
        </div>"""

    if arch == "py_decorator_onion_rings":
        rings = _safe_items(vd, ["@auth_guard (Outer)", "@timer_log (Middle)", "core_fn() (Center)"], 3)
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="70" y="75" width="800" height="640" rx="46" fill="rgba(168,85,247,0.12)" stroke="#A855F7" stroke-width="3.5" data-rev="0.10"/>
            <text x="470" y="135" text-anchor="middle" fill="#D8B4FE" font-size="25" font-weight="900" font-family="Consolas,monospace">{esc(rings[0][:28])}</text>
            <rect x="175" y="185" width="590" height="440" rx="36" fill="rgba(34,211,238,0.12)" stroke="#22D3EE" stroke-width="3.5" data-rev="0.24"/>
            <text x="470" y="245" text-anchor="middle" fill="#67E8F9" font-size="25" font-weight="900" font-family="Consolas,monospace">{esc(rings[1][:26])}</text>
            <rect x="295" y="305" width="350" height="210" rx="26" fill="rgba(16,185,129,0.22)" stroke="#10B981" stroke-width="4" data-rev="0.38"/>
            <text x="470" y="418" text-anchor="middle" fill="#FFF" font-size="26" font-weight="900" font-family="Consolas,monospace">{esc(rings[2][:20])}</text>
            <line x1="25" y1="410" x2="290" y2="410" stroke="#FBBF24" stroke-width="5" data-rev="0.48"/>
            <line x1="645" y1="410" x2="915" y2="410" stroke="#10B981" stroke-width="5" data-rev="0.55"/>
          </svg>
        </div>"""

    if arch == "py_dict_hash_buckets":
        rows = _safe_rows(vd, [
            {"id": "'user_id'", "k": "slot[2]", "v": "1042", "status": "pass"},
            {"id": "'role'", "k": "slot[5]", "v": "'admin'", "status": "pass"},
            {"id": "'token'", "k": "slot[1]", "v": "0x9F (collision)", "status": "drop"},
            {"id": "'active'", "k": "slot[4]", "v": "True", "status": "pass"},
        ], 4)
        bars = []
        for i, r in enumerate(rows):
            y = 145 + i * 145
            is_c = str(r.get("status", "")).lower() in ("drop", "fail")
            c = "#FBBF24" if is_c else "#10B981"
            bars.append(
                f'<g data-rev="{0.10 + i * 0.13:.2f}">'
                f'<rect x="52" y="{y}" width="245" height="84" rx="14" fill="#0B1F3F" stroke="#22D3EE" stroke-width="2.5"/>'
                f'<text x="174" y="{y+50}" text-anchor="middle" fill="#67E8F9" font-size="21" font-weight="900" font-family="Consolas,monospace">{esc(str(r.get("id","k"))[:16])}</text>'
                f'<line x1="297" y1="{y+42}" x2="545" y2="{y+42}" stroke="{c}" stroke-width="4.5" stroke-dasharray="9 5"/>'
                f'<rect x="365" y="{y+18}" width="110" height="46" rx="10" fill="#151034" stroke="#A855F7" stroke-width="2"/>'
                f'<text x="420" y="{y+48}" text-anchor="middle" fill="#D8B4FE" font-size="17" font-weight="900" font-family="Consolas,monospace">{esc(str(r.get("k","hash"))[:9])}</text>'
                f'<rect x="548" y="{y}" width="340" height="84" rx="14" fill="rgba(10,28,44,0.92)" stroke="{c}" stroke-width="2.5"/>'
                f'<text x="718" y="{y+50}" text-anchor="middle" fill="{c}" font-size="21" font-weight="900" font-family="Consolas,monospace">{esc(str(r.get("v","val"))[:20])}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="174" y="88" text-anchor="middle" fill="#22D3EE" font-size="22" font-weight="900" font-family="Consolas,monospace">KEY INPUT</text>
            <text x="420" y="88" text-anchor="middle" fill="#A855F7" font-size="22" font-weight="900" font-family="Consolas,monospace">hash()</text>
            <text x="718" y="88" text-anchor="middle" fill="#34D399" font-size="22" font-weight="900" font-family="Consolas,monospace">O(1) BUCKET SLOT</text>
            {"".join(bars)}
          </svg>
        </div>"""

    if arch == "py_gc_refcount_sweep":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <g data-rev="0.08">
              <rect x="44" y="55" width="420" height="690" rx="22" fill="rgba(16,185,129,0.08)" stroke="#10B981" stroke-width="2.5"/>
              <text x="254" y="108" text-anchor="middle" fill="#6EE7B7" font-size="22" font-weight="900" font-family="Consolas,monospace">LIVE GRAPH (ref &gt; 0)</text>
              <circle cx="170" cy="250" r="62" fill="#0B2239" stroke="#22D3EE" stroke-width="3.5"/>
              <text x="170" y="256" text-anchor="middle" fill="#FFF" font-size="20" font-weight="900">ROOT</text>
              <line x1="215" y1="295" x2="305" y2="420" stroke="#10B981" stroke-width="4.5"/>
              <circle cx="330" cy="470" r="66" fill="#082820" stroke="#10B981" stroke-width="3.5"/>
              <text x="330" y="476" text-anchor="middle" fill="#A7F3D0" font-size="20" font-weight="900">ref = 2 ✓</text>
            </g>
            <g data-rev="0.28">
              <rect x="500" y="55" width="396" height="690" rx="22" fill="rgba(244,63,94,0.10)" stroke="#F43F5E" stroke-width="2.5"/>
              <text x="698" y="108" text-anchor="middle" fill="#FDA4AF" font-size="22" font-weight="900" font-family="Consolas,monospace">CYCLIC ORPHANS (GC)</text>
              <circle cx="620" cy="310" r="56" fill="#281020" stroke="#F43F5E" stroke-width="3" stroke-dasharray="7 5"/>
              <circle cx="785" cy="450" r="56" fill="#281020" stroke="#F43F5E" stroke-width="3" stroke-dasharray="7 5"/>
              <path d="M675 310 Q770 315 785 390" fill="none" stroke="#F43F5E" stroke-width="4"/>
              <path d="M730 460 Q630 460 620 370" fill="none" stroke="#F43F5E" stroke-width="4"/>
              <rect x="555" y="585" width="286" height="58" rx="12" fill="#450A1E" stroke="#F43F5E" stroke-width="2.5"/>
              <text x="698" y="622" text-anchor="middle" fill="#FECDD3" font-size="20" font-weight="900" font-family="Consolas,monospace">GC GEN-2 RECLAIMED ✓</text>
            </g>
          </svg>
        </div>"""

    # py_async_coro_lanes
    lanes = _safe_items(vd, ["Coroutine A (await DB)", "Coroutine B (await API)", "Coroutine C (CPU Parse)"], 3)
    svg_lanes = []
    for i, lbl in enumerate(lanes):
        y = 140 + i * 200
        svg_lanes.append(
            f'<g data-rev="{0.10 + i * 0.14:.2f}">'
            f'<text x="60" y="{y-16}" fill="#BAE6FD" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(lbl[:34])}</text>'
            f'<rect x="60" y="{y}" width="820" height="72" rx="14" fill="#091830" stroke="#234066" stroke-width="2"/>'
            f'<rect x="{75 + i*190}" y="{y+10}" width="175" height="52" rx="10" fill="{acc}"/>'
            f'<rect x="{510 + (i%2)*140}" y="{y+10}" width="165" height="52" rx="10" fill="#10B981"/>'
            f'<text x="470" y="{y+112}" text-anchor="middle" fill="#64748B" font-size="18" font-weight="800" font-family="Consolas,monospace">--- non-blocking yield on await ---</text>'
            f'</g>'
        )
    return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="72" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">1 THREAD • CONCURRENT EVENT LOOP LANES</text>{"".join(svg_lanes)}</svg></div>'


# ---------------------------------------------------------------------------
# Family 3 & 4: AI Attention Matrix, KV Cache, Vectors, LoRA, MoE, Shield, Supervisor
# ---------------------------------------------------------------------------

def _render_ai_architectures(arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    if arch == "ai_attention_heatmap_matrix":
        toks = _safe_items(vd, ["The", "server", "crashed", "at", "3AM"], 5)
        cells = []
        weights = [[0.9, 0.2, 0.1, 0.1, 0.1], [0.2, 0.9, 0.85, 0.1, 0.3], [0.1, 0.85, 0.95, 0.2, 0.7], [0.1, 0.1, 0.2, 0.8, 0.5], [0.1, 0.3, 0.8, 0.4, 0.95]]
        for r in range(5):
            cells.append(f'<text x="155" y="{218 + r*102}" text-anchor="end" fill="#BAE6FD" font-size="20" font-weight="800" font-family="Consolas,monospace">{esc(toks[r % len(toks)][:9])}</text>')
            cells.append(f'<text x="{225 + r*122}" y="138" text-anchor="middle" fill="#D8B4FE" font-size="20" font-weight="800" font-family="Consolas,monospace">{esc(toks[r % len(toks)][:9])}</text>')
            for c in range(5):
                w = weights[r][c]
                x, y = 175 + c * 122, 165 + r * 102
                fill = f"rgba(34,211,238,{w:.2f})" if w < 0.8 else f"rgba(168,85,247,{w:.2f})"
                cells.append(
                    f'<rect x="{x}" y="{y}" width="102" height="84" rx="12" fill="{fill}" stroke="#38BDF8" stroke-width="1.5" data-rev="{0.08 + (r+c)*0.04:.2f}"/>'
                    f'<text x="{x+51}" y="{y+50}" text-anchor="middle" fill="#FFF" font-size="19" font-weight="900" font-family="Consolas,monospace">{w:.2f}</text>'
                )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="72" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">SELF-ATTENTION WEIGHT MATRIX (Q × Kᵀ)</text>{"".join(cells)}</svg></div>'

    if arch == "ai_kv_cache_sliding_shelf":
        blocks = []
        for i in range(6):
            x = 75 + i * 135
            cached = i < 4
            c = "#10B981" if cached else "#22D3EE"
            blocks.append(
                f'<g data-rev="{0.10 + i * 0.09:.2f}">'
                f'<rect x="{x}" y="250" width="118" height="230" rx="14" fill="{"rgba(16,185,129,0.2)" if cached else "rgba(34,211,238,0.22)"}" stroke="{c}" stroke-width="3"/>'
                f'<text x="{x+59}" y="355" text-anchor="middle" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">K/V {i+1}</text>'
                f'<text x="{x+59}" y="405" text-anchor="middle" fill="{c}" font-size="17" font-weight="800" font-family="Consolas,monospace">{"CACHED" if cached else "NEW"}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="105" text-anchor="middle" fill="{acc}" font-size="25" font-weight="900" font-family="Consolas,monospace">AUTOREGRESSIVE KV-CACHE SHELF</text>
            <rect x="52" y="210" width="836" height="310" rx="22" fill="rgba(9,20,42,0.85)" stroke="#38BDF8" stroke-width="2.5"/>
            {"".join(blocks)}
            <rect x="130" y="590" width="680" height="82" rx="16" fill="#08261B" stroke="#10B981" stroke-width="2.5" data-rev="0.58"/>
            <text x="470" y="640" text-anchor="middle" fill="#A7F3D0" font-size="23" font-weight="900" font-family="Consolas,monospace">⚡ REUSE PREVIOUS KEYS/VALUES -> O(1) PER TOKEN</text>
          </svg>
        </div>"""

    if arch == "ai_embedding_vector_constellation":
        slabs = _safe_items(vd, ["Query Vector", "Chunk #14 (0.94)", "Chunk #08 (0.89)", "Off-topic (0.12)"], 4)
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="55" y="65" width="830" height="660" rx="26" fill="rgba(7,16,36,0.88)" stroke="#38BDF8" stroke-width="2.5"/>
            <ellipse cx="620" cy="270" rx="195" ry="135" fill="rgba(16,185,129,0.10)" stroke="#10B981" stroke-width="2" stroke-dasharray="9 6" data-rev="0.12"/>
            <ellipse cx="260" cy="560" rx="165" ry="105" fill="rgba(244,63,94,0.08)" stroke="#F43F5E" stroke-width="2" stroke-dasharray="9 6" data-rev="0.16"/>
            <line x1="250" y1="260" x2="575" y2="235" stroke="#10B981" stroke-width="5" data-rev="0.32"/>
            <line x1="250" y1="260" x2="645" y2="330" stroke="#22D3EE" stroke-width="4" stroke-dasharray="8 6" data-rev="0.38"/>
            <g data-rev="0.10">
              <circle cx="250" cy="260" r="36" fill="#1D123B" stroke="#A855F7" stroke-width="4"/>
              <text x="250" y="205" text-anchor="middle" fill="#D8B4FE" font-size="21" font-weight="900" font-family="Consolas,monospace">{esc(slabs[0][:18])}</text>
            </g>
            <g data-rev="0.35">
              <circle cx="575" cy="235" r="24" fill="#10B981"/>
              <text x="615" y="205" fill="#A7F3D0" font-size="20" font-weight="900" font-family="Consolas,monospace">{esc(slabs[1][:20])}</text>
              <circle cx="645" cy="330" r="20" fill="#22D3EE"/>
              <text x="645" y="382" text-anchor="middle" fill="#67E8F9" font-size="20" font-weight="900" font-family="Consolas,monospace">{esc(slabs[2][:20])}</text>
              <circle cx="260" cy="560" r="18" fill="#F43F5E"/>
              <text x="260" y="610" text-anchor="middle" fill="#FDA4AF" font-size="19" font-weight="900" font-family="Consolas,monospace">{esc(slabs[3][:20])}</text>
            </g>
          </svg>
        </div>"""

    if arch == "ai_lora_adapter_ribbon":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <g data-rev="0.08">
              <rect x="130" y="130" width="380" height="440" rx="22" fill="#0E1E3A" stroke="#64748B" stroke-width="3.5"/>
              <text x="320" y="325" text-anchor="middle" fill="#94A3B8" font-size="28" font-weight="900" font-family="Consolas,monospace">FROZEN W₀</text>
              <text x="320" y="370" text-anchor="middle" fill="#64748B" font-size="20" font-weight="800" font-family="Consolas,monospace">100% LOCKED WEIGHTS</text>
            </g>
            <g data-rev="0.28">
              <path d="M 320 95 L 320 60 L 690 60 L 690 220" fill="none" stroke="{acc}" stroke-width="5" stroke-dasharray="10 6"/>
              <polygon points="620,235 760,295 760,425 620,485" fill="rgba(168,85,247,0.22)" stroke="#A855F7" stroke-width="3.5"/>
              <text x="690" y="355" text-anchor="middle" fill="#F8FAFC" font-size="24" font-weight="900" font-family="Consolas,monospace">A × B</text>
              <text x="690" y="392" text-anchor="middle" fill="#D8B4FE" font-size="17" font-weight="800" font-family="Consolas,monospace">0.2% RANK r</text>
            </g>
            <g data-rev="0.48">
              <rect x="210" y="635" width="520" height="86" rx="18" fill="rgba(16,185,129,0.18)" stroke="#10B981" stroke-width="3"/>
              <text x="470" y="688" text-anchor="middle" fill="#A7F3D0" font-size="24" font-weight="900" font-family="Consolas,monospace">OUTPUT = W₀(x) + ΔW_LoRA(x) ✓</text>
            </g>
          </svg>
        </div>"""

    if arch == "ai_moe_router_switchboard":
        experts = []
        for i in range(6):
            x = 70 + (i % 3) * 285
            y = 355 + (i // 3) * 195
            on = i in (1, 3)
            c = "#10B981" if on else "#334155"
            experts.append(
                f'<g data-rev="{0.18 + i * 0.07:.2f}">'
                + (f'<line x1="470" y1="220" x2="{x+115}" y2="{y}" stroke="#10B981" stroke-width="4.5"/>' if on else f'<line x1="470" y1="220" x2="{x+115}" y2="{y}" stroke="#1E293B" stroke-width="2" stroke-dasharray="6 6"/>')
                + f'<rect x="{x}" y="{y}" width="230" height="125" rx="16" fill="{"rgba(16,185,129,0.22)" if on else "rgba(15,23,42,0.75)"}" stroke="{c}" stroke-width="3"/>'
                f'<text x="{x+115}" y="{y+58}" text-anchor="middle" fill="{"#FFF" if on else "#64748B"}" font-size="22" font-weight="900" font-family="Consolas,monospace">EXPERT #{i+1}</text>'
                f'<text x="{x+115}" y="{y+94}" text-anchor="middle" fill="{c}" font-size="18" font-weight="800" font-family="Consolas,monospace">{"ACTIVE (TOP-2)" if on else "DORMANT (0 GPU)"}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <g data-rev="0.08">
              <rect x="295" y="75" width="350" height="130" rx="20" fill="#12183A" stroke="{acc}" stroke-width="3.5"/>
              <text x="470" y="135" text-anchor="middle" fill="{acc}" font-size="25" font-weight="900" font-family="Consolas,monospace">MoE ROUTER GATE</text>
              <text x="470" y="172" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="800" font-family="Consolas,monospace">Activates 2 / 6 Experts</text>
            </g>
            {"".join(experts)}
          </svg>
        </div>"""

    if arch == "ai_hallucination_grounded_shield":
        rows = _safe_rows(vd, [
            {"id": "#1", "k": "Claim matches Doc #4", "v": "CITED ✓", "status": "pass"},
            {"id": "#2", "k": "Invented fake API", "v": "BLOCKED ✕", "status": "drop"},
            {"id": "#3", "k": "Verified SQL metric", "v": "CITED ✓", "status": "pass"},
        ], 3)
        lanes = []
        for i, r in enumerate(rows):
            y = 180 + i * 175
            bad = str(r.get("status", "")).lower() in ("drop", "fail")
            c = "#F43F5E" if bad else "#10B981"
            lanes.append(
                f'<g data-rev="{0.14 + i * 0.14:.2f}">'
                f'<rect x="45" y="{y}" width="320" height="92" rx="14" fill="#0B1F3F" stroke="#38BDF8" stroke-width="2.5"/>'
                f'<text x="205" y="{y+54}" text-anchor="middle" fill="#F8FAFC" font-size="19" font-weight="800" font-family="Consolas,monospace">{esc(str(r.get("k",""))[:24])}</text>'
                f'<line x1="365" y1="{y+46}" x2="570" y2="{y+46}" stroke="{c}" stroke-width="5"/>'
                f'<rect x="572" y="{y}" width="320" height="92" rx="14" fill="{"rgba(244,63,94,0.2)" if bad else "rgba(16,185,129,0.2)"}" stroke="{c}" stroke-width="2.5"/>'
                f'<text x="732" y="{y+54}" text-anchor="middle" fill="{c}" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(str(r.get("v",""))[:18])}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="425" y="75" width="90" height="640" rx="18" fill="rgba(168,85,247,0.22)" stroke="#A855F7" stroke-width="3.5" data-rev="0.08"/>
            <text x="470" y="60" text-anchor="middle" fill="#D8B4FE" font-size="22" font-weight="900" font-family="Consolas,monospace">GROUNDING SHIELD</text>
            {"".join(lanes)}
          </svg>
        </div>"""

    # ai_multi_agent_supervisor_mesh
    agents = _safe_items(vd, ["PLANNER", "CODER", "TOOL MCP", "VERIFIER"], 4)
    coords = [(210, 170), (730, 170), (210, 620), (730, 620)]
    nodes = []
    for i, (cx, cy) in enumerate(coords):
        c = "#22D3EE" if i % 2 == 0 else "#10B981"
        nodes.append(
            f'<g data-rev="{0.14 + i * 0.12:.2f}">'
            f'<line x1="470" y1="395" x2="{cx}" y2="{cy}" stroke="{c}" stroke-width="4" stroke-dasharray="9 6"/>'
            f'<rect x="{cx-150}" y="{cy-52}" width="300" height="104" rx="16" fill="#0B1D3B" stroke="{c}" stroke-width="3"/>'
            f'<text x="{cx}" y="{cy+8}" text-anchor="middle" fill="#FFF" font-size="22" font-weight="900" font-family="Consolas,monospace">{esc(agents[i][:20])}</text>'
            f'</g>'
        )
    return f"""
    <div class="stage-svg-box">
      <svg viewBox="0 0 940 800">
        {"".join(nodes)}
        <g data-rev="0.06">
          <polygon points="470,290 595,395 470,500 345,395" fill="rgba(168,85,247,0.28)" stroke="{acc}" stroke-width="4"/>
          <text x="470" y="403" text-anchor="middle" fill="#FFF" font-size="21" font-weight="900" font-family="Consolas,monospace">SUPERVISOR</text>
        </g>
      </svg>
    </div>"""


# ---------------------------------------------------------------------------
# Family 5 & 6: Data Engineering & Distributed Cloud Topologies
# ---------------------------------------------------------------------------

def _render_de_and_cloud(arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    if arch == "de_spark_shuffle_mesh":
        lines = []
        for l in range(3):
            y1 = 175 + l * 195
            for r in range(3):
                y2 = 175 + r * 195
                skew = r == 1
                lines.append(f'<line x1="275" y1="{y1+42}" x2="665" y2="{y2+42}" stroke="{"#F43F5E" if skew else "#22D3EE"}" stroke-width="{"3.5" if skew else "2"}" opacity="0.72" data-rev="0.24"/>')
        boxes = []
        for i in range(3):
            y = 175 + i * 195
            skew = i == 1
            boxes.append(
                f'<rect x="55" y="{y}" width="220" height="84" rx="14" fill="#0B1E3D" stroke="#22D3EE" stroke-width="2.5" data-rev="{0.08+i*0.08:.2f}"/>'
                f'<text x="165" y="{y+50}" text-anchor="middle" fill="#67E8F9" font-size="20" font-weight="900" font-family="Consolas,monospace">MAP TASK {i+1}</text>'
                f'<rect x="665" y="{y}" width="220" height="84" rx="14" fill="{"rgba(244,63,94,0.25)" if skew else "rgba(16,185,129,0.18)"}" stroke="{"#F43F5E" if skew else "#10B981"}" stroke-width="3" data-rev="{0.36+i*0.08:.2f}"/>'
                f'<text x="775" y="{y+50}" text-anchor="middle" fill="{"#FDA4AF" if skew else "#A7F3D0"}" font-size="19" font-weight="900" font-family="Consolas,monospace">{"HOT SKEW ⚠" if skew else f"REDUCE {i+1} ✓"}</text>'
            )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="76" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">SPARK NETWORK SHUFFLE & SKEW X-RAY</text>{"".join(lines)}{"".join(boxes)}</svg></div>'

    if arch == "de_delta_iceberg_time_travel":
        snaps = []
        for i in range(4):
            x = 75 + i * 210
            target = i == 1
            c = "#FBBF24" if target else "#22D3EE"
            snaps.append(
                f'<g data-rev="{0.10 + i * 0.12:.2f}">'
                f'<rect x="{x}" y="160" width="170" height="120" rx="16" fill="#0B1E3D" stroke="{c}" stroke-width="3"/>'
                f'<text x="{x+85}" y="216" text-anchor="middle" fill="#FFF" font-size="24" font-weight="900" font-family="Consolas,monospace">v{i+1}.json</text>'
                f'<text x="{x+85}" y="254" text-anchor="middle" fill="{c}" font-size="16" font-weight="800" font-family="Consolas,monospace">{"TIME TRAVEL ★" if target else "SNAPSHOT"}</text>'
                f'<line x1="{x+85}" y1="280" x2="{x+85}" y2="470" stroke="{c}" stroke-width="3.5" stroke-dasharray="7 5"/>'
                f'<rect x="{x}" y="470" width="170" height="140" rx="14" fill="rgba(16,185,129,0.16)" stroke="#10B981" stroke-width="2.5"/>'
                f'<text x="{x+85}" y="546" text-anchor="middle" fill="#A7F3D0" font-size="19" font-weight="900" font-family="Consolas,monospace">part_{i+1}.parquet</text>'
                f'</g>'
            )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="88" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">IMMUTABLE PARQUET + TIME-TRAVEL LOG</text><path d="M 790 140 Q 515 70 370 150" fill="none" stroke="#FBBF24" stroke-width="4" stroke-dasharray="8 6" data-rev="0.52"/>{"".join(snaps)}</svg></div>'

    if arch == "de_bloom_filter_bitarray":
        bits = [0, 1, 0, 1, 1, 0, 0, 1]
        cells = []
        for i, b in enumerate(bits):
            x = 70 + i * 100
            c = "#10B981" if b else "#334155"
            cells.append(
                f'<rect x="{x}" y="340" width="84" height="110" rx="12" fill="{"rgba(16,185,129,0.28)" if b else "#0B162C"}" stroke="{c}" stroke-width="2.5" data-rev="{0.15+i*0.04:.2f}"/>'
                f'<text x="{x+42}" y="406" text-anchor="middle" fill="#FFF" font-size="28" font-weight="900" font-family="Consolas,monospace">{b}</text>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="280" y="75" width="380" height="84" rx="16" fill="#0B1F3F" stroke="#22D3EE" stroke-width="3" data-rev="0.08"/>
            <text x="470" y="126" text-anchor="middle" fill="#67E8F9" font-size="23" font-weight="900" font-family="Consolas,monospace">h₁(key), h₂(key), h₃(key)</text>
            <line x1="360" y1="159" x2="212" y2="340" stroke="#10B981" stroke-width="4" data-rev="0.22"/>
            <line x1="470" y1="159" x2="412" y2="340" stroke="#10B981" stroke-width="4" data-rev="0.26"/>
            <line x1="580" y1="159" x2="712" y2="340" stroke="#F43F5E" stroke-width="4" stroke-dasharray="8 6" data-rev="0.30"/>
            {"".join(cells)}
            <rect x="140" y="560" width="660" height="96" rx="18" fill="rgba(244,63,94,0.16)" stroke="#F43F5E" stroke-width="3" data-rev="0.48"/>
            <text x="470" y="618" text-anchor="middle" fill="#FDA4AF" font-size="23" font-weight="900" font-family="Consolas,monospace">BIT = 0 FOUND -> 100% NOT IN FILE (SKIP I/O!)</text>
          </svg>
        </div>"""

    if arch == "de_dag_orchestrator_graph":
        tasks = _safe_items(vd, ["EXTRACT API", "SPARK CLEAN", "JOIN ENRICH", "GOLD PUBLISH"], 4)
        xs = [55, 290, 525, 760]
        nodes = []
        for i, t in enumerate(tasks):
            x = xs[i]
            c = "#10B981" if i < 3 else acc
            nodes.append(
                f'<g data-rev="{0.10 + i * 0.14:.2f}">'
                + (f'<line x1="{xs[i-1]+150}" y1="390" x2="{x}" y2="390" stroke="{acc}" stroke-width="5"/>' if i > 0 else "")
                + f'<rect x="{x}" y="310" width="150" height="160" rx="18" fill="#0B1E3D" stroke="{c}" stroke-width="3"/>'
                f'<text x="{x+75}" y="385" text-anchor="middle" fill="#FFF" font-size="18" font-weight="900" font-family="Consolas,monospace">{esc(t[:13])}</text>'
                f'<text x="{x+75}" y="435" text-anchor="middle" fill="{c}" font-size="17" font-weight="900" font-family="Consolas,monospace">TASK 0{i+1} ✓</text>'
                f'</g>'
            )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="110" text-anchor="middle" fill="{acc}" font-size="25" font-weight="900" font-family="Consolas,monospace">AIRFLOW / DAG ORCHESTRATION GRAPH</text>{"".join(nodes)}</svg></div>'

    if arch == "de_backpressure_buffer_tank":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="50" y="250" width="220" height="150" rx="18" fill="#180F30" stroke="#F43F5E" stroke-width="3" data-rev="0.08"/>
            <text x="160" y="320" text-anchor="middle" fill="#FDA4AF" font-size="22" font-weight="900" font-family="Consolas,monospace">PRODUCER</text>
            <text x="160" y="356" text-anchor="middle" fill="#F43F5E" font-size="19" font-weight="800">50K msg/s ⚡</text>
            <line x1="270" y1="325" x2="355" y2="325" stroke="#F43F5E" stroke-width="8" data-rev="0.18"/>
            <rect x="355" y="150" width="230" height="440" rx="22" fill="#091934" stroke="{acc}" stroke-width="3.5" data-rev="0.22"/>
            <rect x="369" y="290" width="202" height="286" rx="14" fill="rgba(251,191,36,0.34)" stroke="#FBBF24" stroke-width="2" data-rev="0.34"/>
            <text x="470" y="220" text-anchor="middle" fill="{acc}" font-size="21" font-weight="900" font-family="Consolas,monospace">RING BUFFER</text>
            <text x="470" y="450" text-anchor="middle" fill="#FDE68A" font-size="24" font-weight="900">78% FULL</text>
            <line x1="585" y1="325" x2="670" y2="325" stroke="#10B981" stroke-width="5" data-rev="0.42"/>
            <rect x="670" y="250" width="220" height="150" rx="18" fill="#07221B" stroke="#10B981" stroke-width="3" data-rev="0.46"/>
            <text x="780" y="320" text-anchor="middle" fill="#A7F3D0" font-size="22" font-weight="900" font-family="Consolas,monospace">CONSUMER</text>
            <text x="780" y="356" text-anchor="middle" fill="#10B981" font-size="19" font-weight="800">STEADY 12K/s ✓</text>
          </svg>
        </div>"""

    if arch == "sys_consistent_hash_ring":
        nodes_svg = []
        labels = ["NODE A", "NODE B", "NODE C", "KEY-42"]
        angs = [-math.pi / 2, math.pi / 6, 5 * math.pi / 6, -math.pi / 5]
        for i, ang in enumerate(angs):
            cx = 470 + int(245 * math.cos(ang))
            cy = 400 + int(245 * math.sin(ang))
            c = "#FBBF24" if i == 3 else "#22D3EE"
            nodes_svg.append(
                f'<g data-rev="{0.14 + i * 0.12:.2f}">'
                f'<circle cx="{cx}" cy="{cy}" r="{"34" if i==3 else "54"}" fill="#0B1F3F" stroke="{c}" stroke-width="3.5"/>'
                f'<text x="{cx}" y="{cy+7}" text-anchor="middle" fill="#FFF" font-size="18" font-weight="900" font-family="Consolas,monospace">{labels[i]}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="65" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">CONSISTENT HASH RING (0° - 360°)</text>
            <circle cx="470" cy="400" r="245" fill="none" stroke="#38BDF8" stroke-width="5" stroke-dasharray="14 8" data-rev="0.06"/>
            {"".join(nodes_svg)}
            <text x="470" y="406" text-anchor="middle" fill="#BAE6FD" font-size="21" font-weight="900" font-family="Consolas,monospace">CLOCKWISE ROUTING ✓</text>
          </svg>
        </div>"""

    if arch == "sys_cdn_cache_hit_shield":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="45" y="290" width="210" height="190" rx="18" fill="#0B1F3F" stroke="#22D3EE" stroke-width="3" data-rev="0.08"/>
            <text x="150" y="392" text-anchor="middle" fill="#FFF" font-size="23" font-weight="900" font-family="Consolas,monospace">USER REQ</text>
            <polygon points="395,120 495,165 495,625 395,670" fill="rgba(16,185,129,0.18)" stroke="#10B981" stroke-width="3.5" data-rev="0.16"/>
            <text x="445" y="88" text-anchor="middle" fill="#6EE7B7" font-size="22" font-weight="900" font-family="Consolas,monospace">EDGE CDN</text>
            <g data-rev="0.28">
              <line x1="255" y1="310" x2="585" y2="210" stroke="#10B981" stroke-width="6"/>
              <rect x="590" y="145" width="300" height="130" rx="18" fill="rgba(16,185,129,0.22)" stroke="#10B981" stroke-width="3"/>
              <text x="740" y="205" text-anchor="middle" fill="#A7F3D0" font-size="24" font-weight="900" font-family="Consolas,monospace">CACHE HIT ⚡</text>
              <text x="740" y="245" text-anchor="middle" fill="#FFF" font-size="21" font-weight="800">2 ms (96% traffic)</text>
            </g>
            <g data-rev="0.44">
              <line x1="255" y1="450" x2="585" y2="565" stroke="#F43F5E" stroke-width="5" stroke-dasharray="10 6"/>
              <rect x="590" y="495" width="300" height="130" rx="18" fill="rgba(244,63,94,0.18)" stroke="#F43F5E" stroke-width="3"/>
              <text x="740" y="555" text-anchor="middle" fill="#FDA4AF" font-size="23" font-weight="900" font-family="Consolas,monospace">ORIGIN DB MISS</text>
              <text x="740" y="595" text-anchor="middle" fill="#FFF" font-size="21" font-weight="800">180 ms cold read</text>
            </g>
          </svg>
        </div>"""

    if arch == "sys_load_balancer_health_mesh":
        pods = []
        for i in range(4):
            y = 115 + i * 165
            dead = i == 2
            c = "#F43F5E" if dead else "#10B981"
            dash = 'stroke-dasharray="8 6"' if dead else ""
            bg = "rgba(244,63,94,0.18)" if dead else "rgba(16,185,129,0.18)"
            pods.append(
                f'<g data-rev="{0.15 + i * 0.12:.2f}">'
                + f'<line x1="300" y1="395" x2="575" y2="{y+55}" stroke="{c}" stroke-width="{"3" if dead else "5"}" {dash}/>'
                + f'<rect x="575" y="{y}" width="315" height="110" rx="16" fill="{bg}" stroke="{c}" stroke-width="3"/>'
                f'<text x="732" y="{y+52}" text-anchor="middle" fill="#FFF" font-size="22" font-weight="900" font-family="Consolas,monospace">POD-0{i+1}</text>'
                f'<text x="732" y="{y+86}" text-anchor="middle" fill="{c}" font-size="18" font-weight="900" font-family="Consolas,monospace">{"503 QUARANTINED ✕" if dead else "200 HEALTHY ✓"}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="50" y="305" width="250" height="180" rx="22" fill="#0D2244" stroke="{acc}" stroke-width="3.5" data-rev="0.06"/>
            <text x="175" y="388" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">L7 BALANCER</text>
            <text x="175" y="426" text-anchor="middle" fill="#BAE6FD" font-size="17" font-weight="800">AUTO HEALTH CHECK</text>
            {"".join(pods)}
          </svg>
        </div>"""

    if arch == "sys_dlq_quarantine_chute":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="55" y="190" width="265" height="145" rx="18" fill="#0B1F3F" stroke="#22D3EE" stroke-width="3" data-rev="0.08"/>
            <text x="187" y="270" text-anchor="middle" fill="#67E8F9" font-size="22" font-weight="900" font-family="Consolas,monospace">MAIN QUEUE</text>
            <line x1="320" y1="262" x2="625" y2="262" stroke="#10B981" stroke-width="6" data-rev="0.18"/>
            <rect x="625" y="190" width="265" height="145" rx="18" fill="rgba(16,185,129,0.18)" stroke="#10B981" stroke-width="3" data-rev="0.28"/>
            <text x="757" y="270" text-anchor="middle" fill="#A7F3D0" font-size="22" font-weight="900" font-family="Consolas,monospace">CLEAN WORKER ✓</text>
            <path d="M 450 262 Q 470 430 470 510" fill="none" stroke="#F43F5E" stroke-width="5" stroke-dasharray="10 6" data-rev="0.38"/>
            <rect x="270" y="515" width="400" height="165" rx="20" fill="rgba(244,63,94,0.18)" stroke="#F43F5E" stroke-width="3.5" data-rev="0.46"/>
            <text x="470" y="588" text-anchor="middle" fill="#FDA4AF" font-size="24" font-weight="900" font-family="Consolas,monospace">☠ DLQ QUARANTINE VAULT</text>
            <text x="470" y="632" text-anchor="middle" fill="#FECDD3" font-size="18" font-weight="800">Poison pills isolated without crash!</text>
          </svg>
        </div>"""

    # sys_cap_theorem_triangle
    return f"""
    <div class="stage-svg-box">
      <svg viewBox="0 0 940 800">
        <line x1="470" y1="140" x2="170" y2="620" stroke="#22D3EE" stroke-width="6" data-rev="0.12"/>
        <line x1="470" y1="140" x2="770" y2="620" stroke="#A855F7" stroke-width="6" data-rev="0.18"/>
        <line x1="170" y1="620" x2="770" y2="620" stroke="#334155" stroke-width="4" stroke-dasharray="10 7" data-rev="0.24"/>
        <g data-rev="0.10">
          <circle cx="470" cy="140" r="82" fill="#0B1F3F" stroke="#22D3EE" stroke-width="4"/>
          <text x="470" y="135" text-anchor="middle" fill="#67E8F9" font-size="22" font-weight="900">PARTITION</text>
          <text x="470" y="166" text-anchor="middle" fill="#FFF" font-size="18" font-weight="800">TOLERANCE (P)</text>
        </g>
        <g data-rev="0.28">
          <circle cx="170" cy="620" r="82" fill="#08241E" stroke="#10B981" stroke-width="4"/>
          <text x="170" y="618" text-anchor="middle" fill="#A7F3D0" font-size="20" font-weight="900">CONSISTENCY</text>
          <text x="170" y="646" text-anchor="middle" fill="#FFF" font-size="18" font-weight="800">(CP = Exact)</text>
        </g>
        <g data-rev="0.36">
          <circle cx="770" cy="620" r="82" fill="#1E1036" stroke="#A855F7" stroke-width="4"/>
          <text x="770" y="618" text-anchor="middle" fill="#D8B4FE" font-size="20" font-weight="900">AVAILABILITY</text>
          <text x="770" y="646" text-anchor="middle" fill="#FFF" font-size="18" font-weight="800">(AP = Always On)</text>
        </g>
        <text x="470" y="465" text-anchor="middle" fill="#FBBF24" font-size="24" font-weight="900" font-family="Consolas,monospace" data-rev="0.48">NETWORK SPLITS -> PICK CP OR AP!</text>
      </svg>
    </div>"""


# ---------------------------------------------------------------------------
# Family 7: Algorithms, Zero-Trust Security & Architecture Blueprints
# ---------------------------------------------------------------------------

def _render_algo_security_blueprint(arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    if arch == "algo_two_pointer_pincer":
        rows = _safe_rows(vd, [{"k": "2"}, {"k": "7"}, {"k": "11"}, {"k": "15"}, {"k": "19"}, {"k": "24"}], 6)
        slabs = _safe_items(vd, ["arr[L] + arr[R] == TARGET ✓"], 4)
        vals = [str(r.get("k") or r.get("v") or i) for i, r in enumerate(rows[:6])]
        if len(vals) < 4:
            vals = ["2", "7", "11", "15", "19", "24"]
        n = len(vals)
        cw = min(118, 780 // max(1, n))
        sx = (940 - n * (cw + 16)) // 2
        hi_indices = [i for i, r in enumerate(rows[:n]) if str(r.get("status", "")).lower() == "pass"]
        l_idx, r_idx = (hi_indices[0], hi_indices[-1]) if len(hi_indices) >= 2 else (1 if n > 2 else 0, max(1, n - 2))
        cells = []
        for i, v in enumerate(vals):
            x = sx + i * (cw + 16)
            hi = i in (l_idx, r_idx)
            c = "#10B981" if hi else "#38BDF8"
            fill = "rgba(16,185,129,0.22)" if hi else "#0B1E3D"
            cells.append(
                f'<rect x="{x}" y="310" width="{cw}" height="125" rx="16" fill="{fill}" stroke="{c}" stroke-width="3" data-rev="{0.08+i*0.05:.2f}"/>'
                f'<text x="{x+cw//2}" y="384" text-anchor="middle" fill="#FFF" font-size="26" font-weight="900" font-family="Consolas,monospace">{esc(v[:7])}</text>'
            )
        lx = sx + l_idx * (cw + 16) + cw // 2
        rx = sx + r_idx * (cw + 16) + cw // 2
        verdict = esc((vd.get("gate_label") or slabs[-1])[:38])
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="95" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">TWO-POINTER PINCER — O(N) CONVERGENCE</text>
            {"".join(cells)}
            <g data-rev="0.34">
              <text x="{lx}" y="245" text-anchor="middle" fill="#22D3EE" font-size="27" font-weight="900" font-family="Consolas,monospace">L ↓</text>
              <text x="{rx}" y="245" text-anchor="middle" fill="#A855F7" font-size="27" font-weight="900" font-family="Consolas,monospace">↓ R</text>
              <rect x="135" y="550" width="670" height="84" rx="16" fill="#08241C" stroke="#10B981" stroke-width="3"/>
              <text x="470" y="602" text-anchor="middle" fill="#A7F3D0" font-size="22" font-weight="900" font-family="Consolas,monospace">{verdict}</text>
            </g>
          </svg>
        </div>"""

    if arch == "algo_dp_memo_grid":
        grid = []
        for r in range(3):
            for c in range(4):
                x, y = 140 + c * 170, 170 + r * 165
                hi = (r == 2 and c == 3)
                col = "#10B981" if hi else acc
                grid.append(
                    f'<rect x="{x}" y="{y}" width="145" height="125" rx="14" fill="{"rgba(16,185,129,0.28)" if hi else "rgba(12,28,56,0.9)"}" stroke="{col}" stroke-width="2.5" data-rev="{0.08+(r*4+c)*0.04:.2f}"/>'
                    f'<text x="{x+72}" y="{y+72}" text-anchor="middle" fill="#FFF" font-size="22" font-weight="900" font-family="Consolas,monospace">dp[{r},{c}]</text>'
                )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="88" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">DYNAMIC PROGRAMMING MEMO TABLE</text>{"".join(grid)}</svg></div>'

    if arch == "algo_bfs_dfs_wavefront":
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="72" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">BFS LEVEL WAVEFRONT vs DFS LASER PATH</text>
            <ellipse cx="470" cy="360" rx="220" ry="48" fill="none" stroke="#22D3EE" stroke-width="3" stroke-dasharray="10 6" data-rev="0.18"/>
            <ellipse cx="470" cy="560" rx="340" ry="60" fill="none" stroke="#A855F7" stroke-width="3" stroke-dasharray="10 6" data-rev="0.32"/>
            <line x1="470" y1="165" x2="290" y2="360" stroke="#10B981" stroke-width="5" data-rev="0.16"/>
            <line x1="470" y1="165" x2="650" y2="360" stroke="#38BDF8" stroke-width="4" data-rev="0.16"/>
            <line x1="290" y1="360" x2="180" y2="560" stroke="#10B981" stroke-width="5" data-rev="0.30"/>
            <line x1="290" y1="360" x2="395" y2="560" stroke="#38BDF8" stroke-width="4" data-rev="0.30"/>
            <circle cx="470" cy="165" r="42" fill="#0B1F3F" stroke="#10B981" stroke-width="4" data-rev="0.06"/>
            <text x="470" y="173" text-anchor="middle" fill="#FFF" font-size="22" font-weight="900">L0</text>
            <circle cx="290" cy="360" r="38" fill="#0B1F3F" stroke="#10B981" stroke-width="4" data-rev="0.18"/>
            <text x="290" y="368" text-anchor="middle" fill="#FFF" font-size="20" font-weight="900">L1a</text>
            <circle cx="650" cy="360" r="38" fill="#0B1F3F" stroke="#22D3EE" stroke-width="4" data-rev="0.18"/>
            <text x="650" y="368" text-anchor="middle" fill="#FFF" font-size="20" font-weight="900">L1b</text>
            <circle cx="180" cy="560" r="38" fill="#082820" stroke="#10B981" stroke-width="4" data-rev="0.32"/>
            <text x="180" y="568" text-anchor="middle" fill="#A7F3D0" font-size="20" font-weight="900">L2</text>
            <circle cx="395" cy="560" r="38" fill="#0B1F3F" stroke="#A855F7" stroke-width="4" data-rev="0.32"/>
            <text x="395" y="568" text-anchor="middle" fill="#FFF" font-size="20" font-weight="900">L2</text>
          </svg>
        </div>"""

    if arch == "sec_zero_trust_jwt_gateway":
        parts = [("HEADER", "#22D3EE"), ("PAYLOAD (RBAC)", "#A855F7"), ("HMAC SIG ✓", "#10B981")]
        segs = []
        for i, (lbl, c) in enumerate(parts):
            x = 65 + i * 285
            segs.append(
                f'<rect x="{x}" y="190" width="245" height="120" rx="16" fill="#0B1F3F" stroke="{c}" stroke-width="3" data-rev="{0.10+i*0.12:.2f}"/>'
                f'<text x="{x+122}" y="258" text-anchor="middle" fill="{c}" font-size="22" font-weight="900" font-family="Consolas,monospace">{lbl}</text>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="470" y="95" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">ZERO-TRUST JWT + CRYPTO VERIFICATION</text>
            {"".join(segs)}
            <rect x="155" y="455" width="630" height="150" rx="20" fill="rgba(16,185,129,0.16)" stroke="#10B981" stroke-width="3.5" data-rev="0.44"/>
            <text x="470" y="520" text-anchor="middle" fill="#A7F3D0" font-size="25" font-weight="900" font-family="Consolas,monospace">✓ SIGNATURE VALID &amp; SCOPE AUTHORIZED</text>
            <text x="470" y="565" text-anchor="middle" fill="#94A3B8" font-size="19" font-weight="800">Tampered payload rejected immediately at gateway</text>
          </svg>
        </div>"""

    # arch_cheat_blueprint_board
    slabs = _safe_items(vd, ["Step 1: Know the core rule", "Step 2: Watch the edge trap", "Step 3: Pick O(1) / indexed path", "Step 4: Verify in production"], 4)
    takes = [str(t) for t in (vd.get("takeaway_points") or slabs[:3])][:3]
    rows_html = "".join(
        f'<div data-rev="{0.10 + i * 0.11:.2f}" style="display:flex;justify-content:space-between;align-items:center;padding:16px 20px;border-radius:14px;background:rgba(11,24,48,0.94);border:1.8px solid rgba(56,189,248,0.35)">'
        f'<span style="font:900 22px Consolas,monospace;color:{acc}">0{i+1}</span>'
        f'<span style="flex:1;margin-left:16px;font:800 23px Segoe UI,sans-serif;color:#F8FAFC">{esc(s)}</span>'
        f'<span style="font:800 18px Consolas,monospace;color:#34D399">VERIFIED ✓</span></div>'
        for i, s in enumerate(slabs)
    )
    tk_html = "".join(f'<div style="font:800 21px Segoe UI,sans-serif;color:#BAE6FD" data-rev="{0.48 + i*0.07:.2f}">★ {esc(t)}</div>' for i, t in enumerate(takes))
    return f"""
    <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;justify-content:space-evenly;gap:12px">
      {rows_html}
      <div style="padding:16px 20px;border-radius:16px;background:rgba(16,185,129,0.12);border:1.8px solid rgba(16,185,129,0.45);display:flex;flex-direction:column;gap:6px">{tk_html}</div>
    </div>"""


def render_phase2_archetype(
    arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str],
    l_lbl: str, r_lbl: str, gate_lbl: str,
) -> str | None:
    """Dispatch any of the 32 Phase 2 archetypes cleanly; returns None for Phase 1 core ones."""
    if arch in (
        "sql_window_sliding_frame", "sql_cte_temp_vault", "sql_mvcc_snapshot_timeline",
        "sql_acid_vault_commit", "py_context_manager_airlock",
    ):
        return _render_sliding_and_vault(arch, vd, acc, esc, l_lbl, r_lbl, gate_lbl)
    if arch in (
        "py_generator_lazy_dispenser", "py_decorator_onion_rings", "py_dict_hash_buckets",
        "py_gc_refcount_sweep", "py_async_coro_lanes",
    ):
        return _render_python_internals(arch, vd, acc, esc)
    if arch in (
        "ai_attention_heatmap_matrix", "ai_kv_cache_sliding_shelf", "ai_embedding_vector_constellation",
        "ai_lora_adapter_ribbon", "ai_moe_router_switchboard", "ai_hallucination_grounded_shield",
        "ai_multi_agent_supervisor_mesh",
    ):
        return _render_ai_architectures(arch, vd, acc, esc)
    if arch in (
        "de_spark_shuffle_mesh", "de_delta_iceberg_time_travel", "de_bloom_filter_bitarray",
        "de_dag_orchestrator_graph", "de_backpressure_buffer_tank", "sys_consistent_hash_ring",
        "sys_cdn_cache_hit_shield", "sys_load_balancer_health_mesh", "sys_dlq_quarantine_chute",
        "sys_cap_theorem_triangle",
    ):
        return _render_de_and_cloud(arch, vd, acc, esc)
    if arch in (
        "algo_two_pointer_pincer", "algo_dp_memo_grid", "algo_bfs_dfs_wavefront",
        "sec_zero_trust_jwt_gateway", "arch_cheat_blueprint_board",
    ):
        return _render_algo_security_blueprint(arch, vd, acc, esc)
    return None
