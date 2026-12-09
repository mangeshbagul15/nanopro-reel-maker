"""
Studio V41 — 4K Dual-Character Mock Interview Engine (Theory / MCQ / Process / Code)
====================================================================================
Unified single-stage 1-on-1 Interview Simulation (Interviewer vs Candidate):
- Center-Origin Progressive Chat Flow: Beat 1 starts dead-center vertically, gliding
  smoothly upward as Beat 2 (Answer) -> Beat 3 (Follow-up Q) -> Beat 4 (Follow-up A +
  Interview Verdict) pop in seamlessly with a 0.3s ease-out transition.
- Inline 3D Stylized Avatars beside every chat bubble with Active Speaker Glow Rings &
  a subtle Thinking... pulse before Candidate answers.
- Auto-adapts Answer formatting per question:
  1) MCQ: Suspense options on Beat 1 -> Correct green highlight + reason on Beat 2.
  2) Theory: Concise bullet points + Brain Memory Mapping Keywords (3 shortcut cards).
  3) Process Flow: Visual Step 1 -> Step 2 -> Step 3 pipeline + Recovery Keywords.
  4) Code: Human Hinglish comment + Dark VS Code syntax window.
- Supports manual Dual Voice (Interviewer Voice 1 + Candidate Voice 2) or Single Voice.
"""

from __future__ import annotations

import base64
import html
import json
import os
import re
import shutil
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.config import (
    ASSETS_DIR,
    DEFAULT_WATERMARK,
    FORMAT_SPECS,
    GEMINI_API_KEY,
    GROQ_API_KEY,
    OUTPUT_DIR,
    VIDEO_FPS,
)
from core.tone_engine import compute_synced_visual_progress, is_dual_tone
from core.safe_zone_layout import SAFE_FIT_JS, get_platform_poster_geometry
from core.studio_mock_svg_widgets import (
    WIDGET_CSS,
    build_domain_svg_fallback,
    highlight_code_html,
    render_center_widget_html,
    sanitize_custom_svg,
)

MOCK_INTERVIEW_4K_MODE = "v41_mock_interview_4k"
MOCK_INTERVIEW_4K_OPTION: Tuple[str, str] = (
    MOCK_INTERVIEW_4K_MODE,
    "🎭 Studio V41 — 4K Dual-Character Mock Interview (Theory / MCQ / Code / Flow)",
)
LATEST_4K_MOCK_PNG = OUTPUT_DIR / "mock_interview_4k_latest.png"

_INT_AVATAR_PATH = ASSETS_DIR / "icons" / "v41_interviewer_3d.png"
_CAND_AVATAR_PATH = ASSETS_DIR / "icons" / "v41_candidate_3d.png"
_INT_FEM_AVATAR_PATH = ASSETS_DIR / "icons" / "v41_interviewer_female_3d.png"
_CAND_FEM_AVATAR_PATH = ASSETS_DIR / "icons" / "v41_candidate_female_3d.png"

_CODE_KW = {
    "SELECT", "FROM", "WHERE", "GROUP", "BY", "HAVING", "ORDER", "LIMIT", "JOIN", "LEFT",
    "RIGHT", "INNER", "ON", "AS", "AND", "OR", "NOT", "IS", "NULL", "IN", "EXISTS",
    "CASE", "WHEN", "THEN", "ELSE", "END", "WITH", "OVER", "PARTITION", "MERGE", "USING",
    "def", "class", "return", "yield", "for", "while", "if", "elif", "else", "in", "not",
    "and", "or", "is", "None", "True", "False", "with", "as", "try", "except", "raise",
    "import", "from", "async", "await",
}
_CODE_FN = {
    "COUNT", "SUM", "AVG", "MIN", "MAX", "ROW_NUMBER", "RANK", "DENSE_RANK", "COALESCE",
    "CURRENT_DATE", "DATEADD", "len", "range", "open", "print", "next", "set", "dict",
    "list", "S3KeySensor", "PythonOperator", "SparkSession", "spark",
}


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""))


@lru_cache(maxsize=6)
def _load_avatar_b64(role: str) -> str:
    path_map = {
        "interviewer": _INT_AVATAR_PATH,
        "interviewer_female": _INT_FEM_AVATAR_PATH,
        "candidate": _CAND_AVATAR_PATH,
        "candidate_female": _CAND_FEM_AVATAR_PATH,
    }
    p = path_map.get(role, _CAND_AVATAR_PATH)
    if not p.exists():
        p = _INT_AVATAR_PATH if role.startswith("interviewer") else _CAND_AVATAR_PATH
    if p.exists():
        return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
    fill = "%231E3A8A" if role.startswith("interviewer") else "%230F766E"
    txt = "INT" if role.startswith("interviewer") else "CAND"
    return (
        f"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'>"
        f"<rect width='120' height='120' rx='24' fill='{fill}'/>"
        f"<text x='60' y='68' text-anchor='middle' fill='white' font-size='26' font-family='Arial' font-weight='bold'>{txt}</text></svg>"
    )


def _voice_is_female(voice_id: str) -> bool:
    v = str(voice_id or "").strip().lower()
    if not v:
        return False
    return any(tok in v for tok in (
        "swara", "neerja", "jenny", "aria", "ava", "emma", "sonia", "libby", "natasha",
        "clara", "female", "woman", "girl", "ananya", "kavana", "sapna", "rachel", "sarah",
    ))


def _resolve_avatar_genders(voice: str = "", tone: str = "") -> Tuple[str, str]:
    """Returns `(interviewer_gender, candidate_gender)` aligned with the active Dual or Single Voice setup."""
    v = str(voice or "").strip()
    if v.lower().startswith("dual:") and "+" in v:
        v_first, v_second = v.split(":", 1)[1].split("+", 1)
        return ("female" if _voice_is_female(v_first) else "male", "female" if _voice_is_female(v_second) else "male")
    if is_dual_tone(tone):
        return ("female", "male")
    if _voice_is_female(v):
        return ("female", "female")
    return ("male", "male")


def _extract_json_obj(text: str) -> Optional[Dict[str, Any]]:
    raw = str(text or "").strip()
    if "```" in raw:
        m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
        if m:
            raw = m.group(1).strip()
    s, e = raw.find("{"), raw.rfind("}")
    if s != -1 and e > s:
        try:
            obj = json.loads(raw[s : e + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            return None
    return None


def _extract_round_number(topic: str) -> Tuple[str, bool]:
    src = str(topic or "").strip()
    patterns = (
        r"(?:round|mcq|notebook|nb|case|sc?e?nario|sc[ea]n|scen|part|day|episode|ep|q|question|problem)\s*(?:no\.?|number|#|:|-|_)?\s*0*(\d{1,3})\b",
        r"\b0*(\d{1,3})\s*[\.\)\-:]?\s*(?:round|mcq|sc?e?nario|scen)\b",
        r"#\s*0*(\d{1,3})\b",
        r"^\s*0*(\d{1,3})\s*[\.\)\-:]\s+",
    )
    for pat in patterns:
        m = re.search(pat, src, re.IGNORECASE)
        if m:
            return f"ROUND {int(m.group(1)):02d}", True
    return "ROUND 01", False


def _resolve_domain_theme(topic: str) -> Dict[str, str]:
    low = f" {str(topic or '').lower()} "
    if any(k in low for k in ("snowflake", "micro-partition", "time travel", "fail-safe", "warehouse")):
        return {"domain": "Snowflake Cloud DWH", "accent": "#29B5E8", "accent_fg": "#061224", "bg_top": "#102A43"}
    if any(k in low for k in ("aws", "s3", "glue", "athena", "redshift", "lambda", "kinesis", "emr")):
        return {"domain": "AWS Data Engineering", "accent": "#FF9900", "accent_fg": "#090D16", "bg_top": "#231B12"}
    if any(k in low for k in ("airflow", "dag", "sensor", "xcom", "triggerer", "orchestr")):
        return {"domain": "Apache Airflow Pipelines", "accent": "#06B6D4", "accent_fg": "#051923", "bg_top": "#0E2936"}
    if any(k in low for k in ("python", "pandas", "pyspark", "generator", "decorator", "gil", "async")):
        return {"domain": "Python / PySpark", "accent": "#F97316", "accent_fg": "#FFFFFF", "bg_top": "#1E1B3A"}
    if any(k in low for k in ("sql", "join", "window", "cte", "index", "having", "group by")):
        return {"domain": "SQL & Query Engine", "accent": "#FACC15", "accent_fg": "#090D16", "bg_top": "#142347"}
    if any(k in low for k in ("schema", "star", "scd", "olap", "oltp", "etl", "batch", "eod", "bod", "sla", "kafka", "iceberg")):
        return {"domain": "Data Warehouse & Architecture", "accent": "#A78BFA", "accent_fg": "#090D16", "bg_top": "#1B1638"}
    return {"domain": "Data Engineering Interview", "accent": "#38BDF8", "accent_fg": "#061224", "bg_top": "#142240"}


def _split_brand_html(watermark: str) -> Tuple[str, str]:
    wm = str(watermark or DEFAULT_WATERMARK).strip().lstrip("@") or "MangeshDataAI"
    if "DataAI" in wm:
        return _esc(wm.split("DataAI")[0]), "DataAI"
    m = re.match(r"^([A-Za-z]+?)([A-Z][A-Za-z0-9_]*)$", wm)
    if m and len(m.group(1)) >= 3:
        return _esc(m.group(1)), _esc(m.group(2))
    return _esc(wm), ""


def _watermark_handle(watermark: str) -> str:
    wm = str(watermark or DEFAULT_WATERMARK).strip().lstrip("@") or "MangeshDataAI"
    return f"@{wm}"


def _highlight_any_code(code_text: str) -> str:
    src = str(code_text or "").strip()
    if not src:
        return ""
    token_re = re.compile(r"(#[^\n]*|--[^\n]*|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)")
    out: List[str] = []
    pos = 0
    for m in token_re.finditer(src):
        if m.start() > pos:
            out.append(_esc(src[pos : m.start()]))
        tok = m.group(0)
        if tok.startswith("#") or tok.startswith("--"):
            out.append(f'<span class="cm">{_esc(tok)}</span>')
        elif tok.startswith("'") or tok.startswith('"'):
            out.append(f'<span class="st">{_esc(tok)}</span>')
        elif tok[0].isdigit():
            out.append(f'<span class="nm">{_esc(tok)}</span>')
        elif tok in _CODE_KW or tok.upper() in _CODE_KW:
            out.append(f'<span class="kw">{_esc(tok)}</span>')
        elif tok in _CODE_FN or tok.upper() in _CODE_FN:
            out.append(f'<span class="fn">{_esc(tok)}</span>')
        else:
            out.append(_esc(tok))
        pos = m.end()
    if pos < len(src):
        out.append(_esc(src[pos:]))
    return "".join(out)


def _infer_answer_mode(topic: str) -> str:
    low = f" {str(topic or '').lower()} "
    if any(k in low for k in ("mcq", "quiz", "option", "a/b/c", "choose", "which of", "order of execution", "execution order")):
        return "mcq"
    if any(k in low for k in (" vs ", "versus", "difference", "compare", "comparison", "better than")):
        return "versus_matrix"
    if any(k in low for k in ("oom", "skew", "slow", "optimize", "bug", "broken", "fix", "before after", "anti-pattern")):
        return "code_diff"
    if any(k in low for k in ("issue", "error", "outage", "fail", "crash", "deadlock", "troubleshoot", "sla breach", "alert")):
        return "incident_trace"
    if any(k in low for k in ("benchmark", "speedup", "latency vs", "cost comparison", "metrics")):
        return "metric_bars"
    if any(k in low for k in ("table", "rows", "expected output", "sample input", "analyst", "window function")) and "sql" in low:
        return "data_table"
    if any(k in low for k in ("code", "query", "sql", "python", "pyspark", "write a", "script", "likh", "sensor", "decorator")):
        return "code"
    if any(k in low for k in ("aws", "s3", "ec2", "glue", "athena", "redshift", "snowflake", "airflow", "dag", "orchestr", "datalake", "data lake", "warehouse", "ingestion", "pipeline", "dataflow", "architecture", "kafka", "etl", "medallion")):
        return "custom_svg"
    return "theory"


def _build_dynamic_mock_fallback(topic: str, watermark: str, cta_style: str, cta_keyword: str, duration_mode: str = "auto") -> Dict[str, Any]:
    round_lbl, _ = _extract_round_number(topic)
    theme = _resolve_domain_theme(topic)
    mode = _infer_answer_mode(topic)
    low = f" {str(topic or '').lower()} "
    wm_handle = _watermark_handle(watermark)
    cta_tail = f"Comment '{cta_keyword.strip().upper()}' for notes!" if cta_style == "comment_keyword" and cta_keyword.strip() else f"Follow {wm_handle}!"

    if mode == "mcq":
        card = {
            "round_label": round_lbl,
            "domain_label": theme["domain"],
            "answer_mode": "mcq",
            "mode_badge": "MCQ",
            "q_text": "SQL query chalate waqt engine sabse pehle kaunsa clause execute karta hai — SELECT, WHERE, ya FROM?",
            "mcq_options": [
                "SELECT (kyunki query ki first line hai)",
                "FROM / JOIN (pehle source table load hoti hai)",
                "WHERE (row filtering sabse pehle)",
                "GROUP BY (data buckets pehle bante)",
            ],
            "mcq_correct_idx": 1,
            "why_selected": "Bina table (FROM) load kiye engine filter ya columns pick nahi kar sakta — Order: FROM -> WHERE -> GROUP BY -> HAVING -> SELECT -> ORDER BY.",
            "followup_q": "Isi wajah se SELECT ka column alias WHERE mein kyun nahi chalta?",
            "followup_a": "Kyunki WHERE, SELECT se pehle execute hota hai — us waqt alias bana hi nahi hota! ORDER BY mein chalta hai kyunki woh aakhir mein run hota hai.",
            "verdict_hook": "Order: FROM -> WHERE -> GROUP BY -> SELECT -> ORDER BY",
            "beat_spoken": [
                "SQL query chalate waqt engine sabse pehle kaunsa clause execute karta hai — SELECT, WHERE, ya FROM?",
                "Correct option hai B, FROM ya JOIN! Kyunki bina table load kiye WHERE filter ya SELECT run hi nahi ho sakta.",
                "Follow-up: Isi reason se SELECT ka column alias WHERE clause mein kyun nahi chalta?",
                f"Kyunki WHERE, SELECT se pehle chalta hai tab alias exist nahi karta, par ORDER BY mein chalta hai! {cta_tail}",
            ],
        }
    elif mode == "versus_matrix":
        card = {
            "round_label": round_lbl,
            "domain_label": theme["domain"],
            "answer_mode": "versus_matrix",
            "layout_mode": "stage_spotlight",
            "header_subtitle": "Trade-off & Architecture Comparison",
            "dialogue_labels": ["1. CONFUSION", "2. A vs B BREAKDOWN", "3. SCALE TRAP", "4. DECISION RULE"],
            "mode_badge": "VS MATRIX",
            "q_text": f"Topic ({topic.strip()[:62]}): Production mein dono options mein se kaunsa kab choose karna chahiye?",
            "answer_intro": "Har workload ke hisaab se storage aur compute semantics alag hote hain — yeh comparison dekho:",
            "versus_headers": ["Criteria", "Warehouse / Structured", "Data Lake / Raw"],
            "versus_rows": [
                ["Schema", "Schema-on-Write (Strict)", "Schema-on-Read (Flexible)"],
                ["Data Type", "Cleaned SQL / BI Tables", "Logs, Parquet, JSON, Video"],
                ["Best For", "Executive Dashboards & SLA", "ML, Ingestion & Low Cost"],
            ],
            "versus_winner": "Lakehouse (Bronze -> Gold) combines low-cost S3 Lake + ACID SQL Warehouse!",
            "followup_q": "Agar sirf low cost ke liye sab raw format mein daal dein toh kya problem aayegi?",
            "followup_a": "Small-files problem aur missing ACID locks se BI queries 10x slow aur inconsistent ho jati hain!",
            "verdict_hook": "Raw Ingestion -> Lake | Governed BI & SLA -> Warehouse",
            "beat_spoken": [
                f"Interview mein aksar poochha jata hai — {topic.strip()[:68]} mein sahi option kab aur kaise choose karein?",
                "Seedhi comparison dekho... structured BI aur strict schema ke liye Warehouse fast hota hai, jabki raw streaming aur ML workloads ke liye S3 Data Lake sasta aur flexible hai.",
                "Follow-up trap: Par agar cost bachane ke liye sab kuch raw files mein hi rakhein toh kya fail hoga?",
                f"Small-files explosion aur ACID transactions na hone se queries slow aur data inconsistent ho jata hai! Isliye Medallion Lakehouse best hai. {cta_tail}",
            ],
        }
    elif mode == "code_diff":
        card = {
            "round_label": round_lbl,
            "domain_label": theme["domain"],
            "answer_mode": "code_diff",
            "layout_mode": "stage_spotlight",
            "header_subtitle": "Performance & Bug Fix Diff",
            "dialogue_labels": ["1. SLOW BUG", "2. BEFORE vs AFTER", "3. MEMORY CHECK", "4. OPTIMIZATION RULE"],
            "mode_badge": "CODE FIX",
            "q_text": f"Topic ({topic.strip()[:64]}): Production job OOM crash ya high latency de raha hai — root cause aur optimized fix kya hai?",
            "answer_intro": "Full shuffle / unpruned collect hatakar broadcast ya streaming fix lagane se OOM zero ho jata hai:",
            "bad_code": "# Broken: Massive shuffle + skew OOM\ndf_big.join(df_dim, 'cust_id').collect()",
            "good_code": "# Fixed: Broadcast small table (No Shuffle)\nfrom pyspark.sql.functions import broadcast\ndf_big.join(broadcast(df_dim), 'cust_id').write.parquet(out)",
            "speedup_badge": "18s -> 1.4s | ZERO OOM",
            "followup_q": "Par agar lookup table 500MB se badi ho jaye toh kya broadcast join safe rahega?",
            "followup_a": "Nahi! Tab broadcast driver OOM dega — tab Sort-Merge Join + Salting ya AQE skewJoin ON karte hain.",
            "verdict_hook": "Small Dim (<50MB) -> Broadcast | Large -> AQE + Salting",
            "beat_spoken": [
                f"Production issue dekho — {topic.strip()[:68]} mein pipeline slow ya out-of-memory kyun hoti hai?",
                "Broken code mein full shuffle aur collect driver par saara data la deta hai... jabki Broadcast join ya streaming lagane se zero shuffle mein execution 10x fast ho jata hai.",
                "Follow-up check: Agar dimension table khud 1GB ki ho toh kya tab bhi broadcast use karoge?",
                f"Bilkul nahi! Tab driver crash hoga, isliye AQE skewJoin aur key salting se Sort-Merge join use karte hain. {cta_tail}",
            ],
        }
    elif mode == "incident_trace":
        card = {
            "round_label": round_lbl,
            "domain_label": theme["domain"],
            "answer_mode": "incident_trace",
            "layout_mode": "stage_spotlight",
            "header_subtitle": "Production Incident War Room",
            "dialogue_labels": ["1. P1 ALERT", "2. ROOT CAUSE & FIX", "3. VERIFICATION", "4. GUARDRAIL"],
            "mode_badge": "INCIDENT FIX",
            "q_text": f"Topic ({topic.strip()[:64]}): Pipeline mid-run fail hui ya SLA breach ho raha hai — recovery kaise karoge?",
            "answer_intro": "Blind rerun se duplicate rows aate hain — logs inspect karke Run-ID atomic rollback chalate hain:",
            "alert_title": "P1 SLA BREACH: Partial Write / Missing Upstream",
            "trace_lines": [
                "WARN: Upstream partition dt=2025-11-25 missing",
                "SAFE: Quarantine bad run_id + Hold BOD publish",
                "FIX:  Delete partial run_id slice -> Resume checkpoint",
            ],
            "theory_points": [
                {"title": "Idempotent Replay", "desc": "Sirf failed run_id slice DELETE ya MERGE karke zero duplicates maintain karo."},
                {"title": "BOD Circuit Breaker", "desc": "Corrupt load aage BI dashboards mein jaane se pehle publish gate par roko."},
            ],
            "followup_q": "Agar target table mein 50% rows pehle hi append ho chuki thin toh TRUNCATE karoge?",
            "followup_a": "Nahi! Run-ID partition swap ya MERGE upsert lagate hain taaki clean committed data untouched rahe.",
            "verdict_hook": "Quarantine Bad Run-ID -> Atomic Rollback -> Safe Resume",
            "beat_spoken": [
                f"Socho raat 2 baje {topic.strip()[:64]} par P1 alert aaya — pipeline aadhe mein atak gayi, kya step loge?",
                "Hum blind rerun kabhi nahi karte... pehle downstream BOD publish hold karke failed run ID ko isolate karte hain aur clean checkpoint se idempotent replay chalate hain.",
                "Follow-up trap: Agar 50 percent rows pehle hi append ho chuki hon toh kya poori table truncate kar doge?",
                f"Nahi! Har batch par run ID tag rehta hai, isliye sirf corrupted slice rollback ya atomic partition swap karte hain. {cta_tail}",
            ],
        }
    elif mode == "data_table":
        card = {
            "round_label": round_lbl,
            "domain_label": theme["domain"],
            "answer_mode": "data_table",
            "layout_mode": "stage_spotlight",
            "header_subtitle": "Live Query & Output Walkthrough",
            "dialogue_labels": ["1. DATA PROBLEM", "2. TABLE + QUERY", "3. EDGE CASE", "4. TAKEAWAY"],
            "mode_badge": "QUERY LAB",
            "q_text": f"Topic ({topic.strip()[:64]}): Har customer ka top transaction nikaalne ke liye best query pattern kya hoga?",
            "answer_intro": "Sample table par ROW_NUMBER() window function bina GROUP BY ke exact row preserve karta hai:",
            "table_headers": ["CUST_ID", "TXN_DT", "AMOUNT"],
            "table_rows": [["1001", "Nov 20", "5000"], ["1001", "Nov 22", "3000"], ["1002", "Nov 24", "4200"]],
            "code_snippet": "SELECT cust_id, amount FROM (\n  SELECT *, ROW_NUMBER() OVER(\n    PARTITION BY cust_id ORDER BY amount DESC) rn\n  FROM txns\n) t WHERE rn = 1;",
            "code_output": "-> Output: (1001, 5000) | (1002, 4200)",
            "followup_q": "Agar do transactions ka amount exact same (tie) ho toh ROW_NUMBER vs DENSE_RANK mein kya farak aayega?",
            "followup_a": "ROW_NUMBER random 1 row dega, jabki DENSE_RANK dono tied top transactions return karega!",
            "verdict_hook": "Strictly 1 row -> ROW_NUMBER | Keep ties -> RANK / DENSE_RANK",
            "beat_spoken": [
                f"{topic.strip()[:68]} solve karte waqt har customer ki top single record kaise nikaaloge?",
                "Table mein dekho... hum customer ID par PARTITION BY aur amount DESC par ROW_NUMBER lagate hain, phir bahar rn equal 1 filter kar lete hain.",
                "Follow-up: Agar do transactions ka amount bilkul equal ho jaye toh kya behavior badlega?",
                f"ROW_NUMBER sirf ek row chunta hai, jabki ties rakhne ke liye DENSE_RANK use karna zaroori hai! {cta_tail}",
            ],
        }
    elif mode == "metric_bars":
        card = {
            "round_label": round_lbl,
            "domain_label": theme["domain"],
            "answer_mode": "metric_bars",
            "layout_mode": "stage_spotlight",
            "header_subtitle": "Benchmark & Cost Optimization",
            "dialogue_labels": ["1. BOTTLENECK", "2. BENCHMARK PROOF", "3. COST TRADE-OFF", "4. RULE OF THUMB"],
            "mode_badge": "BENCHMARK",
            "q_text": f"Topic ({topic.strip()[:64]}): Query speed aur cloud compute cost dono 80% tak kaise kam karein?",
            "answer_intro": "Row-based CSV scan aur columnar Parquet + Partition Pruning mein massive gap aata hai:",
            "metric_bars": [
                {"label": "Unpartitioned CSV Full Scan", "value_text": "18.4 sec · 4.2 TB Scanned", "pct": 95, "tone": "warn"},
                {"label": "Partitioned Parquet + Pruning", "value_text": "1.1 sec · 140 GB Scanned", "pct": 18, "tone": "ok"},
            ],
            "followup_q": "Par har chhote column par partition banane se ulta nuksan kab hota hai?",
            "followup_a": "High-cardinality key (jaise user_id) par partition karne se lakho tiny files banti hain jo metadata load explode kar deti hain!",
            "verdict_hook": "Columnar Parquet + Coarse Date Partition = 15x Faster & Cheaper",
            "beat_spoken": [
                f"{topic.strip()[:68]} mein cloud bill aur query latency dono ko 10x kaise reduce kar sakte hain?",
                "Benchmark dekho... unpartitioned raw files par poora 4 terabyte scan hota hai, jabki columnar Parquet aur date partition pruning se sirf 140 GB scan hokar result 1 second mein aa jata hai.",
                "Follow-up trap: Kya har column par partition banana hamesha achha hota hai?",
                f"Bilkul nahi! High cardinality ID par partition banane se small-files problem aa jati hai, isliye hamesha coarse date ya region chuno. {cta_tail}",
            ],
        }
    elif mode == "custom_svg":
        card = {
            "round_label": round_lbl,
            "domain_label": theme["domain"],
            "answer_mode": "custom_svg",
            "layout_mode": "stage_spotlight",
            "header_subtitle": "Live Architecture & Dataflow",
            "dialogue_labels": ["1. SCENARIO", "2. SYSTEM DIAGRAM", "3. PRODUCTION CHECK", "4. ARCHITECT RULE"],
            "mode_badge": "ARCHITECTURE",
            "svg_title": f"{theme['domain'].upper()} BLUEPRINT",
            "custom_svg": build_domain_svg_fallback(topic),
            "q_text": f"Topic ({topic.strip()[:65]}): Is system ka end-to-end dataflow aur scaling architecture kaise design karoge?",
            "answer_intro": "Decoupled storage, schema validation aur pruned compute layers ek saath high throughput dete hain:",
            "memory_keywords": [
                {"key": "Decoupled", "note": "Storage vs Compute"},
                {"key": "Pruned Scan", "note": "Skip cold partitions"},
                {"key": "Atomic", "note": "Zero partial writes"},
            ],
            "followup_q": "Traffic 10x badhne ya upstream schema change hone par pipeline break na ho iske liye kya guard lagayenge?",
            "followup_a": "Schema evolution + dead-letter queue aur auto-scaling warehouses lagate hain taaki zero downtime rahe.",
            "verdict_hook": "Decoupled Storage + Partition Pruning + Schema Guard = Scale Ready",
            "beat_spoken": [
                f"Interview question: {topic.strip()[:70]} ko end-to-end production scale ke liye kaise architect karoge?",
                "Diagram dekho... pehle clean ingestion aur metadata layer unwanted data prune karti hai, phir parallel compute bina storage lock ke atomic writes commit karta hai.",
                "Follow-up: Agar achanak traffic 10x ho jaye ya source schema badal jaye toh kya pipeline crash hogi?",
                f"Nahi! Schema registry checks, dead-letter queue aur decoupled compute scaling zero downtime guarantee karte hain. {cta_tail}",
            ],
        }
    elif mode == "process_flow":
        card = {
            "round_label": round_lbl,
            "domain_label": theme["domain"],
            "answer_mode": "process_flow",
            "mode_badge": "PROCESS FLOW",
            "q_text": f"Topic ({topic.strip()[:65]}): Production pipeline fail hone ya upstream dependency rukne par safe restart & rollback kaise handle karoge?",
            "answer_intro": "Blind rerun se duplicate rows aate hain — hum Checkpoint + Run-ID Idempotent Recovery chalate hain:",
            "flow_steps": [
                {"title": "1. Fail & Hold", "desc": "Bad file quarantine + Hold BOD", "state": "warn"},
                {"title": "2. Run-ID Clean", "desc": "Delete bad run_id / rollback", "state": "info"},
                {"title": "3. Resume Safe", "desc": "Restart from clean checkpoint", "state": "ok"},
            ],
            "memory_keywords": [
                {"key": "Quarantine", "note": "Gate corrupt input"},
                {"key": "Run-ID Tag", "note": "Zero duplicates"},
                {"key": "BOD Hold", "note": "Protect downstream"},
            ],
            "followup_q": "Agar target table 50% load ho chuka tha fail hone se pehle, toh full TRUNCATE karoge ya kuch aur?",
            "followup_a": "TRUNCATE nahi! Har batch ko run_id se tag karke sirf failed slice DELETE karte hain ya MERGE (Upsert) lagakar checkpoint se resume karte hain.",
            "verdict_hook": "Idempotent Run-ID Rollback + Checkpoint Resume = Zero Dupes",
            "beat_spoken": [
                f"Interview question: {topic.strip()[:70]} — production pipeline fail hone par restart aur rollback kaise karte hain?",
                "Hum blind rerun nahi karte. Pehle bad input quarantine karke downstream BOD hold karte hain, bad run ID rollback karke checkpoint se resume karte hain.",
                "Follow-up: Agar table 50 percent load ho chuka ho fail hone se pehle, toh kya poora truncate karoge?",
                f"Bilkul nahi! Run ID se failed batch partition delete ya MERGE upsert karke hi safe resume karte hain. {cta_tail}",
            ],
        }
    elif mode == "code":
        is_sql = any(k in low for k in ("sql", "join", "where", "having", "window", "group by", "table"))
        if is_sql:
            card = {
                "round_label": round_lbl,
                "domain_label": theme["domain"],
                "answer_mode": "code",
                "mode_badge": "LIVE CODE",
                "q_text": "LEFT JOIN lagane ke baad bhi unmatched customers missing dikh rahe hain — date filter kahan galat hua aur fix kya hai?",
                "answer_intro": "Right table ka filter WHERE mein lagane se NULL rows drop ho jati hain — date filter ON clause mein lagao:",
                "code_filename": "dormant_customers.sql",
                "code_lang": "SQL",
                "code_snippet": (
                    "SELECT c.cust_id\n"
                    "FROM customers c\n"
                    "LEFT JOIN txns t ON c.cust_id = t.cust_id\n"
                    "    AND t.txn_date >= CURRENT_DATE - 30\n"
                    "WHERE t.txn_id IS NULL;"
                ),
                "followup_q": "Agar NOT IN subquery use karte toh production mein kya trap aa sakta tha?",
                "followup_a": "NULL Trap! Subquery mein ek bhi NULL aate hi NOT IN poora result 0 rows return kar deta hai — hamesha LEFT JOIN ya NOT EXISTS use karo.",
                "verdict_hook": "Right-table filter -> ON clause | Anti-join -> LEFT JOIN / NOT EXISTS",
                "beat_spoken": [
                    "LEFT JOIN lagane ke baad bhi unmatched customers missing kyun ho jaate hain jab date filter lage?",
                    "Kyunki right table ka date filter WHERE mein lagane se NULL rows drop ho jati hain. Use ON clause mein lagana chahiye.",
                    "Follow-up: Yahan NOT IN use karte toh kya production trap aa sakta tha?",
                    f"Subquery mein ek bhi NULL value aate hi NOT IN zero rows deta hai, isliye LEFT JOIN plus IS NULL safe hai! {cta_tail}",
                ],
            }
        else:
            card = {
                "round_label": round_lbl,
                "domain_label": theme["domain"],
                "answer_mode": "code",
                "mode_badge": "LIVE CODE",
                "q_text": f"Topic ({topic.strip()[:62]}): 10GB file se ERROR lines nikaalni hain bina RAM crash hue — Python code likho.",
                "answer_intro": "Poori file RAM mein load karne ke bajay yield generator likho jo ek baar mein sirf 1 line stream kare:",
                "code_filename": "stream_errors.py",
                "code_lang": "Python",
                "code_snippet": (
                    "def stream_errors(path):\n"
                    "    with open(path, 'r') as f:\n"
                    "        for line in f:\n"
                    "            if 'ERROR' in line:\n"
                    "                yield line.strip()  # O(1) RAM!"
                ),
                "followup_q": "Ek baar generator iterate karne ke baad dubara loop chalayenge toh kya milega?",
                "followup_a": "Empty (0 items)! Generator single-use iterator hota hai — dubara iterate karne ke liye function firse call karna padta hai.",
                "verdict_hook": "Large stream = yield generator (O(1) RAM, single-pass iterator)",
                "beat_spoken": [
                    "10GB ki server log file se ERROR lines nikaalni hain bina RAM crash hue — Python code kaise likhoge?",
                    "Hum list ki jagah yield generator likhenge jo ek waqt par sirf ek line stream karega aur RAM constant rakhega.",
                    "Follow-up: Ek baar generator par loop chalane ke baad dubara loop chalayenge toh kya print hoga?",
                    f"Empty zero items! Kyunki generator ek hi baar iterate hota hai, dubara ke liye function firse call karo! {cta_tail}",
                ],
            }
    else:
        card = {
            "round_label": round_lbl,
            "domain_label": theme["domain"],
            "answer_mode": "theory",
            "mode_badge": "THEORY",
            "q_text": f"Interview Question ({topic.strip()[:68]}): Is concept ka core mechanism aur production advantage kya hai?",
            "theory_points": [
                {"title": "Core Concept", "desc": "Metadata aur columnar storage scan overhead 80-95% tak kam karta hai."},
                {"title": "Reliability", "desc": "Snapshots aur atomic commits se partial failures mein bhi clean state milti hai."},
            ],
            "memory_keywords": [
                {"key": "Metadata First", "note": "Skip unwanted blocks"},
                {"key": "Atomic State", "note": "Zero partial writes"},
                {"key": "Cost Control", "note": "Pay per active scan"},
            ],
            "followup_q": "Production scale badhne par is architecture mein kaunsa trade-off dhyan rakhna padta hai?",
            "followup_a": "Small-files ya skewed partition avoid karna zaroori hai — clustering aur proper batch sizing se query latency aur cost dono control mein rehte hain.",
            "verdict_hook": "Prune via Metadata + Atomic State + Watch Partition Skew",
            "beat_spoken": [
                f"Interview question: {topic.strip()[:72]} — iska core mechanism aur real production benefit kya hai?",
                "Iska main advantage hai metadata-driven pruning aur atomic state management, jisse unnecessary scan aur partial failures nahi hote.",
                "Follow-up: Scale badhne par kaunsa production trade-off yaad rakhna chahiye?",
                f"Small files aur partition skew avoid karna zaroori hai taaki speed aur compute cost dono optimal rahein! {cta_tail}",
            ],
        }

    card["theme"] = theme
    card["watermark"] = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    dm = str(duration_mode or "auto").lower().strip()
    if dm in ("standard", "deep_dive") and isinstance(card.get("beat_spoken"), list) and len(card["beat_spoken"]) >= 4:
        b = list(card["beat_spoken"])
        extra_context = " Real production pipelines mein yeh pattern tab sabse zyada help karta hai jab traffic spikes aur partial failures ek saath aate hain."
        extra_deep = " Yaad rakhna, blind retries ya unguarded full-table operations se latency aur duplicate records dono badh sakte hain, isliye step-by-step verification aur clean state transition zaroori hai."
        b[1] = f"{b[1].rstrip('.!')} ...{extra_context}"
        if dm == "deep_dive":
            b[3] = f"{b[3].rstrip('.!')} ...{extra_deep}"
        card["beat_spoken"] = b
    return {"title": f"{round_lbl} — {theme['domain']}", "card": card}


def _generate_mock_interview_llm(topic: str, watermark: str, tone: str, audience_level: str, cta_style: str, cta_keyword: str, duration_mode: str = "auto") -> Optional[Dict[str, Any]]:
    round_hint, round_explicit = _extract_round_number(topic)
    theme = _resolve_domain_theme(topic)
    wm_handle = _watermark_handle(watermark)
    cta_tail = f"End beat 4 spoken text with: comment '{cta_keyword.strip().upper()}'!" if cta_style == "comment_keyword" and cta_keyword.strip() else f"End beat 4 spoken text with short Follow {wm_handle} CTA."
    dm = str(duration_mode or "auto").lower().strip()
    if dm == "short":
        depth_rule = "SHORT (~35-45s total): Keep beat_spoken concise (16-22 words per beat)."
    elif dm == "standard":
        depth_rule = "STANDARD (~70-95s total at calm natural human pace): Beat 0 ~24-30 words with practical scenario context, Beat 1 ~50-68 words calmly explaining why + internal steps + concrete example (use ' ... ' breath cues), Beat 2 ~22-28 words, Beat 3 ~42-55 words with production trade-off + CTA."
    elif dm == "deep_dive":
        depth_rule = "DEEP-DIVE (~100-140s total at unhurried human pace): Beat 0 ~28-38 words setting deep real-world scenario, Beat 1 ~72-95 words walking step-by-step through architecture, edge case & numbers (use ' ... ' breath cues), Beat 2 ~26-34 words trap check, Beat 3 ~58-75 words covering alternatives, best practices + CTA."
    else:
        depth_rule = "NATURAL HUMAN PACE (~55-75s total — NEVER rush!): Beat 0 ~20-28 words asking clearly, Beat 1 ~38-55 words explaining intuition, mechanism & a quick real example calmly (use ' ... ' breath cues), Beat 2 ~20-26 words, Beat 3 ~32-45 words + CTA."

    prompt = f"""You are a Creative Director & Principal Data Engineering Tech Interviewer designing a UNIQUE, non-repetitive 4-beat 4K visual reel on ONE unified 9:16 screen.
User Topic / Scenario: "{topic}"
Round Hint: "{round_hint}" | Audience: "{audience_level}" | Video Depth: {depth_rule} | {cta_tail}

CREATIVE DIRECTOR RULES (NEVER make every video look identical!):
1. Choose BOTH `layout_mode` and `answer_mode` intentionally to fit the topic (avoid repeating one template!):
   - `layout_mode`:
     * `"stage_spotlight"` when a big center visual diagram/table/matrix/diff/code deserves hero space (compact Question header + large visual centerpiece + Follow-up + Verdict). Ideal for Architecture SVGs, Versus Matrices, Code Diffs, Query Result Tables, Metric Benchmarks, Incident Traces, Live Code.
     * `"dialogue_bubbles"` when conversational ping-pong, MCQ A/B/C/D options, or quick theory Q&A feels strongest.
   - `answer_mode` (pick the richest, sharpest match — do NOT default to `process_flow` unless it is literally a sequential lifecycle/restart pipeline!):
     * `"custom_svg"`: Cloud/Snowflake/AWS/Airflow/Lakehouse/Ingestion/EC2/Glue/S3 architecture, micro-partition pruning, dataflow, DAGs, orchestration! Generate a crisp custom `<svg viewBox='0 0 860 300'>` (rect/circle/path/line/polygon/text ONLY, dark node fills `#0F2744`/`#064E3B`/`#1E293B`, neon strokes `#38BDF8`/`#22C55E`/`#FACC15`, bold readable SVG labels `font-size >= 15`, directional arrows, NO overlapping boxes).
     * `"versus_matrix"`: Comparisons / trade-offs (e.g., Data Warehouse vs Data Lake, Snowpipe vs COPY INTO, Redshift vs Snowflake, RDD vs DataFrame, Batch vs Streaming). Populate `versus_headers`, `versus_rows` (3 rows), `versus_winner`.
     * `"code_diff"`: Optimization / bug fix / PySpark skew / Python or SQL refactoring / anti-pattern vs best-practice. Populate `bad_code`, `good_code`, `speedup_badge`, `code_lang`.
     * `"data_table"`: SQL query output, window function ranking (`ROW_NUMBER`/`RANK`/`DENSE_RANK`), joins, deduplication, ETL schema mapping. Populate `table_headers`, `table_rows` (2-4 compact rows), `code_snippet`.
     * `"metric_bars"`: SLA / cost / latency / throughput / warehouse sizing benchmarks. Populate `metric_bars` (2-4 bars with `label`, `value_text`, `pct` 10..98, `tone` `warn|info|ok`).
     * `"incident_trace"`: Production outage, OOM, S3 access denied, Glue bookmark fail, DAG SLA breach, job rollback. Populate `alert_title`, `trace_lines`, `memory_keywords`.
     * `"code"`: Pure Python / SQL / PySpark write-from-scratch coding problem. Populate `code_filename`, `code_lang`, `code_snippet`, `code_output`.
     * `"mcq"`: Quiz, A/B/C/D riddle, execution order puzzle. Populate `mcq_options` (4 short choices), `mcq_correct_idx`, `why_selected`.
     * `"theory"`: Pure conceptual principles + `memory_keywords` (ACID, CAP, normalization, Slowly Changing Dimensions).
     * `"process_flow"`: Only for linear multi-stage checkpoint/restart pipelines.
2. Contextual Headers & Labels: NEVER repeat generic headings! Craft `header_subtitle` (e.g., `"S3 -> Glue -> Athena Blueprint"`) and `dialogue_labels` (e.g., `["INTERVIEW HOOK", "BEFORE VS AFTER FIX", "SCALE TRAP", "PRO RULE"]`) matching the exact topic.
3. Choose `voice_mood_style`: `"steady_interview"`, `"incident_focused"` (urgent prod issue), `"analytical_debate"` (trade-offs/comparison), or `"quiz_playful"` (MCQ).
4. ALL TEXT MUST BE IN ENGLISH ROMAN ALPHABET ONLY (NO Devanagari script anywhere!). Conversational, natural human Hinglish spoken style (never robotic!).
5. Keep ON-SCREEN card text concise (`<= 140 chars` per bubble/intro) so 9:16 4K text is huge & razor-sharp, while putting full calm human conversation & examples into `beat_spoken` matching Video Depth!
6. Provide EXACTLY 4 `beat_spoken` lines (`Interviewer Q` -> `Candidate natural Answer describing the exact visual widget on screen` -> `Interviewer Follow-up Q` -> `Candidate Follow-up A + CTA`). Include natural `, ... ` breath cues so the voice pauses organically.

Return ONLY valid JSON matching:
{{
  "title": "Short Reel Title",
  "card": {{
    "round_label": "{round_hint}",
    "domain_label": "{theme['domain']}",
    "layout_mode": "stage_spotlight|dialogue_bubbles",
    "answer_mode": "custom_svg|versus_matrix|code_diff|data_table|metric_bars|incident_trace|code|mcq|theory|process_flow",
    "mode_badge": "ARCHITECTURE|VS MATRIX|CODE FIX|QUERY LAB|BENCHMARK|INCIDENT|LIVE CODE|MCQ|THEORY",
    "header_subtitle": "Contextual 3-5 word subtitle",
    "dialogue_labels": ["1. HOOK LABEL", "2. VISUAL ANSWER LABEL", "3. TRAP / FOLLOW-UP", "4. FINAL RULE"],
    "voice_mood_style": "steady_interview|incident_focused|analytical_debate|quiz_playful",
    "q_text": "Short Interviewer Hinglish question (<=140 chars)",
    "answer_intro": "1-line Candidate transition comment (<=105 chars)",
    "svg_title": "For custom_svg: crisp diagram title",
    "custom_svg": "For custom_svg: clean <svg viewBox='0 0 860 300'>...</svg> using dark fills (#0F2744, #064E3B, #1E293B), bright strokes (#38BDF8, #22C55E, #FACC15), readable text font-size >= 15, arrows, NO overlap",
    "versus_headers": ["Criteria", "Option A", "Option B"],
    "versus_rows": [["Row1", "ValA", "ValB"], ["Row2", "ValA", "ValB"]],
    "versus_winner": "1-line crisp winner summary",
    "bad_code": "For code_diff: 2-4 lines broken/slow code",
    "good_code": "For code_diff: 2-4 lines optimized code",
    "speedup_badge": "e.g. 12s -> 0.8s",
    "table_headers": ["COL1", "COL2", "COL3"],
    "table_rows": [["v1", "v2", "v3"], ["v4", "v5", "v6"]],
    "metric_bars": [{{"label": "Before", "value_text": "18s", "pct": 92, "tone": "warn"}}, {{"label": "After", "value_text": "1.2s", "pct": 20, "tone": "ok"}}],
    "alert_title": "For incident_trace",
    "trace_lines": ["ERR line 1", "FIX line 2"],
    "mcq_options": ["Option A", "Option B", "Option C", "Option D"],
    "mcq_correct_idx": 1,
    "why_selected": "Concise 1-2 line reason why chosen (<=135 chars)",
    "theory_points": [{{"title": "Point 1", "desc": "Short point"}}, {{"title": "Point 2", "desc": "Short point"}}],
    "flow_steps": [{{"title": "1. Step", "desc": "Short desc", "state": "warn|info|ok"}}],
    "memory_keywords": [{{"key": "Keyword1", "note": "3-word hook"}}, {{"key": "Keyword2", "note": "3-word hook"}}, {{"key": "Keyword3", "note": "3-word hook"}}],
    "code_filename": "solution.py",
    "code_lang": "Python|SQL",
    "code_snippet": "4 to 6 short lines max (<=44 chars/line)",
    "code_output": "1-line expected output (optional)",
    "followup_q": "Short Interviewer follow-up trap question (<=125 chars)",
    "followup_a": "Short Candidate crisp follow-up answer (<=150 chars)",
    "verdict_hook": "1-line ultra-short memory hook formula (<=58 chars)",
    "beat_spoken": ["Interviewer Q spoken", "Candidate natural Answer walking through the exact visual shown", "Interviewer Follow-up Q spoken", "Candidate Follow-up A + CTA spoken"]
  }}
}}"""

    raw_txt = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            cl = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-flash-latest", "gemini-3.1-flash-lite"):
                try:
                    resp = cl.models.generate_content(model=m, contents=prompt)
                    if resp and getattr(resp, "text", None):
                        raw_txt = resp.text
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_txt and GROQ_API_KEY:
        try:
            from groq import Groq
            gcl = Groq(api_key=GROQ_API_KEY)
            for gm in ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"):
                try:
                    r = gcl.chat.completions.create(model=gm, messages=[{"role": "user", "content": prompt}], temperature=0.45, max_tokens=3000)
                    cand = r.choices[0].message.content or ""
                    if _extract_json_obj(cand):
                        raw_txt = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass

    parsed = _extract_json_obj(raw_txt)
    if parsed and isinstance(parsed.get("card"), dict):
        card = parsed["card"]
        spoken = card.get("beat_spoken")
        if isinstance(spoken, list) and len(spoken) == 4 and card.get("q_text"):
            if round_explicit or not str(card.get("round_label") or "").strip():
                card["round_label"] = round_hint
            card["theme"] = theme
            card["watermark"] = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
            return parsed
    return None


def generate_mock_interview_4k_timeline(
    topic: str,
    mode_key: str = MOCK_INTERVIEW_4K_MODE,
    tone: str = "hinglish_tech",
    duration_mode: str = "auto",
    voice: str = "",
    watermark: str = DEFAULT_WATERMARK,
    audience_level: str = "mid_senior",
    hook_style: str = "ai_auto",
    cta_style: str = "save_share",
    cta_keyword: str = "",
) -> Dict[str, Any]:
    """Generates a 4-beat cohesive Mock Interview timeline synced cleanly across Dual or Single voices."""
    res = _generate_mock_interview_llm(topic, watermark, tone, audience_level, cta_style, cta_keyword, duration_mode=duration_mode)
    if not res:
        res = _build_dynamic_mock_fallback(topic, watermark, cta_style, cta_keyword, duration_mode=duration_mode)

    card = dict(res["card"])
    round_hint, round_explicit = _extract_round_number(topic)
    if round_explicit or not str(card.get("round_label") or "").strip():
        card["round_label"] = round_hint
    card["watermark"] = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    int_g, cand_g = _resolve_avatar_genders(voice=voice, tone=tone)
    card["int_gender"] = int_g
    card["cand_gender"] = cand_g
    if "theme" not in card:
        card["theme"] = _resolve_domain_theme(topic)

    spoken = [str(s).strip() for s in (card.get("beat_spoken") or []) if str(s).strip()]
    while len(spoken) < 4:
        spoken.append(card.get("followup_a") or "Checkpoint aur clean design zaroori hai.")
    spoken = spoken[:4]

    roles = ["hook", "solution", "problem", "cta"]
    sfx_map = ["alert_ping", "switch_pop", "click_snap", "success_chime"]
    want_dual = is_dual_tone(tone) or str(voice or "").startswith("dual:")

    scenes: List[Dict[str, Any]] = []
    ans_mode_est = str(card.get("answer_mode") or "theory").lower()
    v_mood = str(card.get("voice_mood_style") or "steady_interview").lower()
    beat_moods = (
        ["urgent", "steady", "curious", "confident"]
        if v_mood == "incident_focused"
        else (["curious", "energetic", "curious", "confident"] if v_mood == "quiz_playful" else ["curious", "steady", "analytical", "confident"])
    )
    for idx, nar in enumerate(spoken):
        wc = max(8, len(nar.split()))
        extra_s = 2.0 if (idx == 0 and ans_mode_est == "mcq") else 0.6
        dur = max(4.2, min(48.0, round(wc / 2.15 + extra_s, 2)))
        spk_role = "female" if idx in (0, 2) else "male"
        sc_obj: Dict[str, Any] = {
            "scene_id": idx + 1,
            "role": roles[idx],
            "mood": beat_moods[idx],
            "duration": dur,
            "narration": nar,
            "sfx_cue": sfx_map[idx],
            "routed_engine": f"4K AI Director ({card.get('mode_badge', 'INTERVIEW')})",
            "visual_type": MOCK_INTERVIEW_4K_MODE,
            "visual_data": {
                "style_key": MOCK_INTERVIEW_4K_MODE,
                "card": card,
                "watermark": card["watermark"],
                "_beat_idx": idx,
                "_total_scenes": 4,
                "headline": card.get("round_label", "ROUND 01"),
                "sub_text": card.get("q_text", ""),
            },
        }
        if want_dual:
            sc_obj["dialogue"] = [{"speaker": spk_role, "text": nar}]
        scenes.append(sc_obj)

    return {
        "title": str(res.get("title") or card.get("round_label") or "Mock Interview 4K"),
        "visual_style": MOCK_INTERVIEW_4K_MODE,
        "scenes": scenes,
    }


def _avatar_html(role: str, speaking: bool, label: str, gender: str = "male") -> str:
    key = f"{role}_female" if gender == "female" else role
    uri = _load_avatar_b64(key)
    if role == "interviewer":
        ring_cls = "av-ring av-int spk" if speaking else "av-ring av-int"
        lbl_cls = "av-lbl lbl-i"
        spk_tag = '<span class="spk-badge sb-i">&#9679; SPEAKING</span>' if speaking else ""
    else:
        ring_cls = "av-ring av-cand spk" if speaking else "av-ring av-cand"
        lbl_cls = "av-lbl lbl-c"
        spk_tag = '<span class="spk-badge sb-c">&#9679; SPEAKING</span>' if speaking else ""
    return f'<div class="av-col"><div class="{ring_cls}"><img src="{uri}"/></div><span class="{lbl_cls}">{_esc(label)}</span>{spk_tag}</div>'


def _anim_style(is_new: bool, anim_eased: float) -> str:
    if not is_new or anim_eased >= 0.995:
        return ""
    op = 0.15 + 0.85 * anim_eased
    # Pure integer translateY + opacity avoids fractional CSS scale() subpixel flicker on text/code
    ty = round((1.0 - anim_eased) * 20)
    return f' style="opacity:{op:.3f};transform:translateY({ty}px);"'


def _build_mock_interview_4k_html(
    card: Dict[str, Any],
    w: int,
    h: int,
    beat_idx: int = 3,
    anim_eased: float = 1.0,
    show_thinking: bool = False,
    hide_subs: bool = False,
    platform_safe_zone: str = "instagram_reels",
    mcq_countdown_step: int = -1,
) -> str:
    theme = dict(card.get("theme") or _resolve_domain_theme(card.get("domain_label") or ""))
    acc = theme.get("accent", "#38BDF8")
    acc_fg = theme.get("accent_fg", "#061224")
    bg_top = theme.get("bg_top", "#142240")

    brand_a, brand_b = _split_brand_html(card.get("watermark") or DEFAULT_WATERMARK)
    round_lbl = _esc(card.get("round_label") or "ROUND 01")
    domain_lbl = _esc(card.get("domain_label") or theme.get("domain", "Data Engineering"))
    mode_badge = _esc(card.get("mode_badge") or "THEORY")
    ans_mode = str(card.get("answer_mode") or "theory").lower().strip()

    q_txt = _esc(card.get("q_text") or "")
    fq_txt = _esc(card.get("followup_q") or "")
    fa_txt = _esc(card.get("followup_a") or "")
    verdict = _esc(card.get("verdict_hook") or "Clear, Production-Ready Answer")
    hdr_sub = _esc(card.get("header_subtitle") or "Q -> Visual -> Trap -> Verdict")

    d_lbls = [str(x) for x in (card.get("dialogue_labels") or []) if str(x).strip()]
    while len(d_lbls) < 4:
        d_lbls.extend(["1. Question", "2. Candidate Answer", "3. Follow-up Trap", "4. Final Takeaway"][len(d_lbls) : 4])
    lbl_q, lbl_a, lbl_fq, lbl_fa = (_esc(d_lbls[0]), _esc(d_lbls[1]), _esc(d_lbls[2]), _esc(d_lbls[3]))

    layout_mode = str(card.get("layout_mode") or "").lower().strip()
    if not layout_mode:
        layout_mode = "stage_spotlight" if ans_mode in ("custom_svg", "versus_matrix", "code_diff", "data_table", "metric_bars", "incident_trace") else "dialogue_bubbles"

    is_b0, is_b1, is_b2, is_b3 = beat_idx == 0, beat_idx == 1, beat_idx == 2, beat_idx >= 3
    dim_cls = lambda cur: "" if cur else " row-dim"
    int_g = str(card.get("int_gender") or "male").lower()
    cand_g = str(card.get("cand_gender") or "male").lower()

    # --- BUILD ADAPTIVE VISUAL CONTENT (MCQ OR ANY OF THE 9 CREATIVE WIDGETS) ---
    def _build_ans_inner() -> Tuple[str, str]:
        if ans_mode == "mcq":
            opts = list(card.get("mcq_options") or ["Option A", "Option B", "Option C", "Option D"])[:4]
            c_idx = min(len(opts) - 1, max(0, int(card.get("mcq_correct_idx") or 0)))
            letters = ["A", "B", "C", "D"]
            if beat_idx == 1:
                show_indices = [i for i in range(len(opts)) if i == c_idx or i == (0 if c_idx != 0 else 1)][:2]
                opt_html = "".join(
                    f'<div class="opt win"><div class="opt-l"><span class="key">{letters[i]}</span><span>{_esc(opts[i])}</span></div><span class="win-pill">&#10003; CORRECT</span></div>'
                    if i == c_idx
                    else f'<div class="opt"><div class="opt-l"><span class="key">{letters[i]}</span><span>{_esc(opts[i])}</span></div></div>'
                    for i in sorted(show_indices)
                )
                inner = f'<div class="mcq">{opt_html}</div><div class="why-box"><b>Why {letters[c_idx]} Selected:</b> {_esc(card.get("why_selected") or "")}</div>'
            else:
                inner = f'<div class="why-box"><b>Selected {letters[c_idx]} ({_esc(opts[c_idx][:42])}):</b> {_esc(card.get("why_selected") or "")}</div>'
            return inner, f'<span>&#10003; Option {letters[c_idx]}</span>'
        inner = render_center_widget_html(card, beat_idx, topic_hint=card.get("domain_label") or "")
        return inner, "<span>&#10003; Answer</span>"

    # --- LAYOUT A: HERO STAGE SPOTLIGHT (Diagram / Diff / Table / Comparison / Incident / Benchmark Showcase) ---
    if layout_mode == "stage_spotlight" and ans_mode != "mcq":
        if beat_idx == 0:
            stage_body = (
                f'<div class="row-l"{_anim_style(True, anim_eased)}>'
                f'{_avatar_html("interviewer", True, "Interviewer", gender=int_g)}'
                f'<div class="bbl b-int"><div class="b-head bh-i"><span>{lbl_q}</span><span>Interviewer</span></div>'
                f'<div class="msg big">{q_txt}</div></div></div>'
            )
        else:
            q_strip = (
                f'<div class="stage-q{dim_cls(False)}">'
                f'<div class="sq-l"><span class="sq-tag">{lbl_q}</span><span class="sq-txt">{q_txt}</span></div>'
                f'</div>'
            )
            ans_inner, ans_tag = _build_ans_inner()
            think_tag = '<span class="think-pill"><span class="tdots"><span></span><span></span><span></span></span>Thinking...</span>' if (is_b1 and show_thinking) else ans_tag
            hero_stage = (
                f'<div class="hero-stage{dim_cls(is_b1)}"{_anim_style(is_b1, anim_eased)}>'
                f'<div class="hs-head"><div class="hs-l">{_avatar_html("candidate", is_b1, "Candidate", gender=cand_g)}<span class="hs-lbl">{lbl_a}</span></div>{think_tag}</div>'
                f'<div class="hs-body">{ans_inner}</div>'
                f'</div>'
            )
            row_fq = (
                f'<div class="row-l{dim_cls(is_b2)}"{_anim_style(is_b2, anim_eased)}>'
                f'{_avatar_html("interviewer", is_b2, "Interviewer", gender=int_g)}'
                f'<div class="bbl b-fq"><div class="b-head bh-fq"><span>{lbl_fq}</span><span>Trap Check</span></div>'
                f'<div class="msg">{fq_txt}</div></div></div>'
            ) if beat_idx >= 2 else ""
            row_fa = (
                f'<div class="row-r"{_anim_style(is_b3, anim_eased)}>'
                f'{_avatar_html("candidate", True, "Candidate", gender=cand_g)}'
                f'<div class="bbl b-fa"><div class="b-head bh-fa"><span>{lbl_fa}</span><span>Verdict</span></div>'
                f'<div class="msg">{fa_txt}</div></div></div>'
            ) if beat_idx >= 3 else ""
            verdict_html = (
                f'<div class="verdict"{_anim_style(is_b3, anim_eased)}>'
                f'<div><div class="v-lbl">&#127919; Key Takeaway</div><div class="v-txt">{verdict}</div></div>'
                f'<div class="v-badge">SAVE REEL</div></div>'
            ) if beat_idx >= 3 else ""
            stage_body = f"{q_strip}{hero_stage}{row_fq}{row_fa}{verdict_html}"
    else:
        # --- LAYOUT B: CONVERSATIONAL 3D AVATAR DIALOGUE THREAD ---
        q_extra = ""
        if ans_mode == "mcq" and beat_idx == 0:
            opts = list(card.get("mcq_options") or ["Option A", "Option B", "Option C", "Option D"])[:4]
            letters = ["A", "B", "C", "D"]
            opt_divs = "".join(
                f'<div class="opt"><div class="opt-l"><span class="key">{letters[i]}</span><span>{_esc(o)}</span></div></div>'
                for i, o in enumerate(opts)
            )
            cd_html = ""
            if mcq_countdown_step >= 0:
                cd_labels = ["3s", "2s", "1s", "ANSWER!"]
                cd_pcts = [100, 68, 35, 10]
                ci = min(3, max(0, mcq_countdown_step))
                cd_html = (
                    f'<div class="cd-box">'
                    f'<div class="cd-top"><span>&#9201; PAUSE &amp; COMMENT A / B / C / D</span><span class="cd-num">{cd_labels[ci]}</span></div>'
                    f'<div class="cd-track"><div class="cd-fill" style="width:{cd_pcts[ci]}%"></div></div>'
                    f'</div>'
                )
            q_extra = f'<div class="mcq">{opt_divs}</div>{cd_html}'
        q_msg_cls = "msg big" if beat_idx == 0 else "msg"
        q_sub_hdr = "PAUSE &amp; GUESS!" if (ans_mode == "mcq" and beat_idx == 0) else "Interviewer"
        row_q = (
            f'<div class="row-l{dim_cls(is_b0)}"{_anim_style(is_b0, anim_eased)}>'
            f'{_avatar_html("interviewer", is_b0, "Interviewer", gender=int_g)}'
            f'<div class="bbl b-int"><div class="b-head bh-i"><span>{lbl_q}</span><span>{q_sub_hdr}</span></div>'
            f'<div class="{q_msg_cls}">{q_txt}</div>{q_extra}</div></div>'
        )
        row_a = ""
        if beat_idx >= 1:
            ans_inner, ans_tag = _build_ans_inner()
            think_tag = '<span class="think-pill"><span class="tdots"><span></span><span></span><span></span></span>Thinking...</span>' if (is_b1 and show_thinking) else ans_tag
            row_a = (
                f'<div class="row-r{dim_cls(is_b1)}"{_anim_style(is_b1, anim_eased)}>'
                f'{_avatar_html("candidate", is_b1, "Candidate", gender=cand_g)}'
                f'<div class="bbl b-cand"><div class="b-head bh-c"><span>{lbl_a}</span>{think_tag}</div>'
                f'{ans_inner}</div></div>'
            )
        row_fq = (
            f'<div class="row-l{dim_cls(is_b2)}"{_anim_style(is_b2, anim_eased)}>'
            f'{_avatar_html("interviewer", is_b2, "Interviewer", gender=int_g)}'
            f'<div class="bbl b-fq"><div class="b-head bh-fq"><span>{lbl_fq}</span><span>Trap Check</span></div>'
            f'<div class="msg">{fq_txt}</div></div></div>'
        ) if beat_idx >= 2 else ""
        row_fa = (
            f'<div class="row-r"{_anim_style(is_b3, anim_eased)}>'
            f'{_avatar_html("candidate", True, "Candidate", gender=cand_g)}'
            f'<div class="bbl b-fa"><div class="b-head bh-fa"><span>{lbl_fa}</span><span>Verdict</span></div>'
            f'<div class="msg">{fa_txt}</div></div></div>'
        ) if beat_idx >= 3 else ""
        verdict_html = (
            f'<div class="verdict"{_anim_style(is_b3, anim_eased)}>'
            f'<div><div class="v-lbl">&#127919; Key Takeaway &amp; Memory Hook</div><div class="v-txt">{verdict}</div></div>'
            f'<div class="v-badge">SAVE REEL</div></div>'
        ) if beat_idx >= 3 else ""
        stage_body = f"{row_q}{row_a}{row_fq}{row_fa}{verdict_html}"

    kara_block = "" if hide_subs else '<div class="kara"><div class="kpill" id="kara"></div></div>'
    geo = get_platform_poster_geometry(w, h, platform_safe_zone=platform_safe_zone, hide_subs=hide_subs)
    pad_css = geo["pad_css"]
    sz_init = geo["scale_init"]
    kara_h = max(84, int(geo["kara_h"] or 104))

    return f"""<!DOCTYPE html>
<html style="--sz:{sz_init};"><head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;font-family:'Segoe UI','Roboto','Arial',sans-serif;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;background:radial-gradient(circle at 50% 18%,{bg_top} 0%,#090F1E 52%,#04060C 100%);color:#0F172A}}
.poster{{width:{w}px;height:{h}px;padding:{pad_css};display:flex;flex-direction:column;gap:10px;overflow:hidden}}
.hdr{{display:flex;justify-content:space-between;align-items:center;padding-bottom:10px;border-bottom:2.5px solid {acc};flex-shrink:0}}
.bl{{display:flex;align-items:center;gap:12px}}
.at{{width:46px;height:46px;border-radius:12px;background:{acc};color:{acc_fg};font-size:28px;font-weight:800;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.btitle{{font-size:32px;font-weight:800;color:#FFF;line-height:1.05}}.btitle span{{color:{acc}}}
.bsub{{font-size:15px;font-weight:500;color:#CBD5E1;margin-top:2px}}
.hr{{text-align:right}}
.tt{{font-size:31px;font-weight:800;color:{acc};line-height:1.05}}
.ts{{font-size:15px;font-weight:500;color:#CBD5E1;margin-top:2px}}
.pills{{display:flex;align-items:center;gap:9px;flex-wrap:wrap;flex-shrink:0}}
.p1{{background:{acc};color:{acc_fg};font-size:19px;font-weight:700;padding:6px 18px;border-radius:999px}}
.p2{{background:#111827;border:1.5px solid #475569;color:#E2E8F0;font-size:19px;font-weight:500;padding:6px 17px;border-radius:999px}}
.p3{{background:#064E3B;border:1.5px solid #10B981;color:#A7F3D0;font-size:18.5px;font-weight:600;padding:6px 17px;border-radius:999px}}

/* Center-Origin Growing Dialogue Area — Clear Interviewer (Left) vs Candidate (Right) separation */
.chat{{display:flex;flex-direction:column;gap:22px;flex:1;min-height:0;justify-content:center;overflow-y:auto;scrollbar-width:none;padding:6px 0}}
.chat::-webkit-scrollbar{{display:none}}
.row-l{{display:flex;align-items:flex-start;gap:20px;padding-right:44px}}
.row-r{{display:flex;align-items:flex-start;gap:20px;flex-direction:row-reverse;padding-left:28px}}
.row-l + .row-r,.row-r + .row-l,.stage-q + .hero-stage,.hero-stage + .row-l{{margin-top:6px}}
.row-dim{{opacity:0.86}}
.av-col{{display:flex;flex-direction:column;align-items:center;gap:5px;flex-shrink:0;width:116px}}
.av-ring{{width:106px;height:106px;border-radius:22px;overflow:hidden;background:#0B1220;padding:2px}}
.av-ring img{{width:100%;height:100%;object-fit:cover;border-radius:18px;display:block}}
.av-int,.av-cand{{border:2px solid #475569}}
.av-int.spk{{border:3.5px solid #38BDF8;box-shadow:0 0 22px rgba(56,189,248,.65)}}
.av-cand.spk{{border:3.5px solid #22C55E;box-shadow:0 0 22px rgba(34,197,94,.65)}}
.av-lbl{{font-size:14.5px;font-weight:700;padding:3px 11px;border-radius:999px;letter-spacing:.3px}}
.lbl-i{{background:#1E3A8A;color:#DBEAFE}}.lbl-c{{background:#065F46;color:#D1FAE5}}
.spk-badge{{font-size:13px;font-weight:700;padding:2.5px 9px;border-radius:999px;letter-spacing:.3px}}
.sb-i{{background:#38BDF8;color:#061224}}.sb-c{{background:#22C55E;color:#052E16}}

.bbl{{flex:1;border-radius:18px;padding:16px 21px;display:flex;flex-direction:column;gap:10px;min-width:0}}
.b-int{{background:#EFF6FF;border:2px solid #3B82F6}}
.b-fq{{background:#FFFBEB;border:2px solid #F59E0B}}
.b-cand{{background:#FFFFFF;border:2px solid #10B981}}
.b-fa{{background:#F5F3FF;border:2px solid #8B5CF6}}
.b-head{{display:flex;justify-content:space-between;align-items:center;font-size:17px;font-weight:700;text-transform:uppercase;letter-spacing:.4px}}
.bh-i{{color:#1D4ED8}}.bh-fq{{color:#B45309}}.bh-c{{color:#047857}}.bh-fa{{color:#6D28D9}}
.msg{{font-size:26.5px;font-weight:500;color:#0F172A;line-height:1.38;word-break:break-word}}
.msg.big{{font-size:30px;line-height:1.38}}

.mcq{{display:flex;flex-direction:column;gap:9px}}
.opt{{background:#FFFFFF;border:1.5px solid #CBD5E1;border-radius:11px;padding:11px 16px;font-size:23.5px;font-weight:500;display:flex;align-items:center;justify-content:space-between;gap:10px;color:#0F172A}}
.opt-l{{display:flex;align-items:center;gap:12px}}
.key{{width:38px;height:38px;border-radius:8px;background:#E2E8F0;color:#0F172A;font-weight:700;font-size:19px;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.opt.win{{background:#ECFDF5;border:2px solid #10B981;color:#065F46;font-weight:600}}
.opt.win .key{{background:#10B981;color:#FFF}}
.win-pill{{background:#10B981;color:#FFF;font-size:15.5px;font-weight:700;padding:4px 12px;border-radius:999px;flex-shrink:0}}
.why-box{{background:#F0FDF4;border-left:4px solid #10B981;border-radius:8px;padding:11px 15px;font-size:22.5px;font-weight:500;color:#0F172A;line-height:1.36}}
.why-box b{{font-weight:700;color:#065F46}}
.cd-box{{margin-top:8px;background:#0F172A;border:1.5px solid #F59E0B;border-radius:11px;padding:10px 14px;display:flex;flex-direction:column;gap:7px}}
.cd-top{{display:flex;justify-content:space-between;align-items:center;font-size:16.5px;font-weight:700;color:#FDE68A;letter-spacing:.3px}}
.cd-num{{background:#F59E0B;color:#0F172A;padding:3px 11px;border-radius:999px;font-size:16px;font-weight:800}}
.cd-track{{height:10px;border-radius:999px;background:#1E293B;overflow:hidden}}
.cd-fill{{height:100%;border-radius:999px;background:linear-gradient(90deg,#10B981,#F59E0B)}}

.pts{{display:flex;flex-direction:column;gap:8px}}
.pt{{background:#F8FAFC;border-left:4px solid #0EA5E9;border-radius:8px;padding:11px 15px;font-size:23px;font-weight:500;color:#0F172A;line-height:1.36}}
.pt b{{font-weight:700;color:#0369A1}}
.mem{{background:#F0FDF4;border:1.5px dashed #10B981;border-radius:11px;padding:11px 13px;display:flex;flex-direction:column;gap:8px}}
.mem-t{{font-size:17.5px;font-weight:700;color:#047857}}
.mem-g{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px}}
.mnode{{background:#FFF;border:1px solid #86EFAC;border-radius:9px;padding:9px 11px;font-size:19px;font-weight:500;color:#1E293B;line-height:1.3}}
.mnode b{{display:block;color:#065F46;font-size:19.5px;font-weight:700;margin-bottom:3px}}

.flow{{background:#0B1324;border-radius:12px;padding:14px}}
.frow{{display:flex;align-items:center;gap:8px}}
.fbox{{flex:1;background:#162238;border:2px solid #38BDF8;border-radius:10px;padding:12px 10px;text-align:center}}
.fbox.ok{{background:#064E3B;border-color:#22C55E}}.fbox.warn{{background:#2A1215;border-color:#F43F5E}}
.ft{{font-size:20px;font-weight:700;color:#38BDF8;margin-bottom:4px}}.fbox.ok .ft{{color:#4ADE80}}.fbox.warn .ft{{color:#FB7185}}
.fd{{font-size:18.5px;font-weight:500;color:#F8FAFC;line-height:1.3}}
.farr{{font-size:28px;font-weight:700;color:#FACC15;flex-shrink:0}}

.code-w{{background:#0D1117;border:1.5px solid #30363D;border-radius:12px;overflow:hidden}}
.cw-bar{{background:#161B22;padding:8px 15px;font-family:'Consolas',monospace;font-size:17.5px;font-weight:600;color:#FACC15;display:flex;justify-content:space-between;border-bottom:1px solid #30363D}}
.cw-pre{{padding:13px 17px;font-family:'Consolas','Courier New',monospace;font-size:21px;line-height:1.45;font-weight:400;color:#F1F5F9;white-space:pre-wrap;word-break:break-word}}
.kw{{color:#FF7B72;font-weight:500}}.fn{{color:#D2A8FF;font-weight:500}}.st{{color:#A5D6FF}}.nm{{color:#79C0FF}}.cm{{color:#94A3B8;font-style:italic}}

.think-pill{{display:inline-flex;align-items:center;gap:5px;background:#064E3B;border:1px solid #34D399;color:#A7F3D0;font-size:15.5px;font-weight:600;padding:3px 11px;border-radius:999px}}
.tdots span{{display:inline-block;width:6px;height:6px;border-radius:50%;background:#34D399;margin-right:2px}}

.verdict{{background:linear-gradient(90deg,#0F172A,#1E293B);border:2px solid {acc};border-radius:16px;padding:15px 21px;display:flex;justify-content:space-between;align-items:center;gap:12px;color:#F8FAFC;flex-shrink:0}}
.v-lbl{{font-size:16.5px;font-weight:700;color:{acc};text-transform:uppercase;letter-spacing:.4px;margin-bottom:3px}}
.v-txt{{font-size:22.5px;font-weight:500;color:#F8FAFC;line-height:1.32}}
.v-badge{{background:{acc};color:{acc_fg};font-size:17px;font-weight:700;padding:9px 17px;border-radius:10px;flex-shrink:0}}

.kara{{height:{kara_h}px;min-height:{kara_h}px;max-height:{kara_h}px;display:flex;justify-content:center;align-items:center;overflow:hidden;flex-shrink:0}}
.kpill{{max-width:96%;max-height:{max(76, kara_h - 6)}px;overflow:hidden;padding:10px 24px;border-radius:15px;background:#080B12;border:2px solid #FACC15;color:#F8FAFC;font-size:29px;line-height:1.24;font-weight:500;text-align:center}}
.kpill:empty{{display:none}}
.khi{{background:#FACC15;color:#0F172A;padding:1px 10px;border-radius:6px;font-weight:700}}
.stage-q{{background:#0F1E38;border:1.5px solid #3B82F6;border-radius:14px;padding:11px 16px;flex-shrink:0}}
.sq-l{{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}}
.sq-tag{{background:#1D4ED8;color:#DBEAFE;font-size:13.5px;font-weight:700;padding:3px 10px;border-radius:999px;flex-shrink:0;text-transform:uppercase}}
.sq-txt{{font-size:21px;font-weight:500;color:#EFF6FF;line-height:1.3}}
.hero-stage{{background:#FFFFFF;border:2px solid #10B981;border-radius:18px;padding:14px 18px;display:flex;flex-direction:column;gap:10px;min-width:0}}
.hs-head{{display:flex;justify-content:space-between;align-items:center;gap:12px}}
.hs-l{{display:flex;align-items:center;gap:12px}}
.hs-l .av-col{{flex-direction:row;width:auto;gap:10px}}
.hs-l .av-ring{{width:66px;height:66px;border-radius:16px}}
.hs-lbl{{font-size:17px;font-weight:700;color:#047857;text-transform:uppercase;letter-spacing:.4px}}
.hs-body{{display:flex;flex-direction:column;gap:10px}}
{WIDGET_CSS}
</style></head>
<body>
<div class="poster">
  <div class="hdr">
    <div class="bl"><div class="at">@</div><div><div class="btitle">{brand_a}<span>{brand_b}</span></div><div class="bsub">Live 1-on-1 Mock Interview</div></div></div>
    <div class="hr"><div class="tt">Interview Dialogue</div><div class="ts">{hdr_sub}</div></div>
  </div>
  <div class="pills"><span class="p1">{round_lbl}</span><span class="p2">{domain_lbl}</span><span class="p3">{mode_badge}</span></div>
  <div class="chat" id="chat">{stage_body}</div>
  {kara_block}
</div>
<script>
{SAFE_FIT_JS}
(function(){{
  var ch = document.getElementById('chat');
  if(ch && ch.scrollHeight > ch.clientHeight + 6){{
    ch.style.justifyContent = 'flex-start';
    ch.scrollTop = ch.scrollHeight - ch.clientHeight;
  }}
  window.__setKaraoke = function(htmlStr){{
    var el = document.getElementById('kara');
    if(el) el.innerHTML = htmlStr || '';
  }};
}})();
</script>
</body></html>"""


def render_mock_interview_4k_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    format_ratio: str = "9:16",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    tone: str = "hinglish_tech",
    fps: int = VIDEO_FPS,
    res_scale: float = 2.0,
    frame_ext: str = "png",
    platform_safe_zone: str = "instagram_reels",
) -> Path:
    """Renders lossless 4K Mock Interview frames with smooth 0.3s beat pop-in and word-synced karaoke."""
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    w, h = spec["width"], spec["height"]
    eff_scale = max(2.0, float(res_scale or 2.0))
    eff_fps = max(15, int(fps or VIDEO_FPS))
    duration = max(1.5, float(scene.get("duration", 4.5)))
    total_frames = max(18, int(round(duration * eff_fps)))
    ext = "png" if str(frame_ext or "png").lower() in ("png", "jpg", "jpeg") else "png"

    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        try:
            old.unlink()
        except Exception:
            pass

    vd = dict(scene.get("visual_data") or {})
    card = dict(vd.get("card") or {})
    if not card:
        card = _build_dynamic_mock_fallback(str(scene.get("narration") or "Data Engineering"), vd.get("watermark") or DEFAULT_WATERMARK, "save_share", "")["card"]
    if not card.get("int_gender") or not card.get("cand_gender"):
        dlg = scene.get("dialogue") or []
        if isinstance(dlg, list) and dlg and str(dlg[0].get("speaker") or "").lower() == "female":
            card.setdefault("int_gender", "female")
            card.setdefault("cand_gender", "male")
        else:
            ig, cg = _resolve_avatar_genders(tone=tone)
            card.setdefault("int_gender", ig)
            card.setdefault("cand_gender", cg)
    beat_idx = int(vd.get("_beat_idx", max(0, scene_idx - 1)))
    hide_subs = bool(vd.get("_hide_internal_subs", False))
    nar_words = [w_s for w_s in str(scene.get("narration") or "").split() if w_s]

    from core.web_generative_engine import detect_web_engine
    pw_ok, exe_path = detect_web_engine()
    if pw_ok:
        import sys
        from playwright.sync_api import sync_playwright

        args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu-vsync"]
        if sys.platform != "win32":
            args.extend(["--disable-gpu", "--disable-extensions"])
        launch_kw: Dict[str, Any] = {"headless": True, "args": args}
        if exe_path:
            launch_kw["executable_path"] = exe_path

        try:
            with sync_playwright() as p:
                br = p.chromium.launch(**launch_kw)
                ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=eff_scale)
                pg = ctx.new_page()

                # Save complete Beat 4 standalone clean 4K poster once per generation (scene 1)
                if scene_idx == 1:
                    raw_html = _build_mock_interview_4k_html(card, w, h, beat_idx=3, anim_eased=1.0, show_thinking=False, hide_subs=True, platform_safe_zone=platform_safe_zone)
                    pg.set_content(raw_html, wait_until="domcontentloaded", timeout=45000)
                    pg.screenshot(path=str(LATEST_4K_MOCK_PNG), type="png")

                sc_start = float(scene.get("start_time", 0.0))
                words_ts = list(scene_words or [])
                cache_frames: Dict[str, Path] = {}
                last_geom_key = ""

                for f in range(total_frames):
                    lin_p = f / max(1, total_frames - 1)
                    el_t = lin_p * duration
                    cur_t = sc_start + el_t
                    wb = compute_synced_visual_progress(lin_p, cur_t, words_ts, tone=tone)
                    out_file = out_dir / f"frame_{f:04d}.{ext}"

                    # Smooth 0.3s ease-out pop-in quantized cleanly to <=8 frames so settled frames hardlink
                    anim_raw = min(1.0, el_t / 0.30)
                    anim_eased = 1.0 - (1.0 - anim_raw) ** 3
                    anim_step = 8 if anim_raw >= 0.99 else min(7, max(0, int(round(anim_eased * 8))))
                    show_thinking = (beat_idx == 1 and el_t <= 0.48)
                    cd_step = -1
                    if beat_idx == 0 and str(card.get("answer_mode") or "").lower() == "mcq":
                        rem_t = max(0.0, duration - el_t)
                        if el_t >= max(1.2, duration - 2.35):
                            cd_step = 3 if rem_t <= 0.35 else (2 if rem_t <= 1.0 else (1 if rem_t <= 1.65 else 0))
                    geom_key = f"{anim_step}:{int(show_thinking)}:{cd_step}"

                    if hide_subs or not nar_words:
                        kara_html = ""
                        word_key = "STATIC"
                    else:
                        hi = min(len(nar_words) - 1, max(0, int(wb * len(nar_words))))
                        start_i = (hi // 8) * 8
                        chunk = nar_words[start_i : start_i + 8]
                        word_key = f"{start_i}:{hi}"
                        kara_html = " ".join(
                            (f'<span class="khi">{_esc(wd)}</span>' if start_i + k == hi else _esc(wd))
                            for k, wd in enumerate(chunk)
                        )
                    state_key = f"{geom_key}:{word_key}"

                    if state_key in cache_frames and cache_frames[state_key].exists():
                        try:
                            os.link(cache_frames[state_key], out_file)
                        except Exception:
                            shutil.copyfile(cache_frames[state_key], out_file)
                        continue

                    if geom_key != last_geom_key:
                        e_val = 1.0 if anim_step == 8 else (anim_step / 8.0)
                        html_doc = _build_mock_interview_4k_html(
                            card, w, h, beat_idx=beat_idx, anim_eased=e_val, show_thinking=show_thinking, hide_subs=hide_subs, platform_safe_zone=platform_safe_zone, mcq_countdown_step=cd_step
                        )
                        pg.set_content(html_doc, wait_until="domcontentloaded", timeout=45000)
                        last_geom_key = geom_key

                    if not hide_subs:
                        pg.evaluate(
                            "(h) => new Promise((res) => { if (window.__setKaraoke) window.__setKaraoke(h); requestAnimationFrame(() => requestAnimationFrame(res)); })",
                            kara_html,
                        )

                    pg.screenshot(path=str(out_file), type="png", timeout=90000)
                    cache_frames[state_key] = out_file

                ctx.close()
                br.close()
                return out_dir
        except Exception as exc:
            print(f"[MockInterview4K] Playwright render fallback due to: {exc}")

    from PIL import Image, ImageDraw
    img = Image.new("RGB", (int(w * eff_scale), int(h * eff_scale)), (9, 15, 30))
    dr = ImageDraw.Draw(img)
    dr.text((120, 220), f"{card.get('round_label', 'ROUND 01')}\n{card.get('q_text', '')}", fill=(56, 189, 248))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.{ext}")
    return out_dir


def generate_mock_interview_portrait_thumbnail(
    topic: str,
    poster: Optional[Dict[str, Any]] = None,
    watermark: str = DEFAULT_WATERMARK,
    variant_idx: int = 0,
    tone: str = "hinglish_tech",
    voice: str = "",
) -> Tuple[Path, str]:
    """
    Generates an IG-Reels-list & Profile-Grid crop-safe 9:16 portrait PNG thumbnail
    from Scene 1's Mock Interview dialogue card. Re-clicking cycles across 4 cover styles.
    """
    v_idx = int(variant_idx or 0) % 4
    wm_clean = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    if not poster or not isinstance(poster, dict) or not poster.get("q_text"):
        built = _generate_mock_interview_llm(topic, wm_clean, tone, "mid_senior", "save_share", "")
        if not built:
            built = _build_dynamic_mock_fallback(topic, wm_clean, "save_share", "")
        c_data = dict(built["card"])
    else:
        c_data = dict(poster)

    round_hint, round_explicit = _extract_round_number(topic)
    if round_explicit:
        c_data["round_label"] = round_hint
    theme = dict(c_data.get("theme") or _resolve_domain_theme(topic))
    acc = theme.get("accent", "#38BDF8")
    acc_fg = theme.get("accent_fg", "#061224")

    wm_handle = _watermark_handle(wm_clean)
    brand_a, brand_b = _split_brand_html(wm_clean)
    r_lbl = _esc(c_data.get("round_label") or round_hint)
    d_lbl = _esc(c_data.get("domain_label") or theme["domain"])
    m_bdg = _esc(c_data.get("mode_badge") or "INTERVIEW")
    q_txt = _esc(c_data.get("q_text") or "")
    v_hook = _esc(c_data.get("verdict_hook") or "Full Q&A Inside")
    _ig_def, _cg_def = _resolve_avatar_genders(voice=voice, tone=tone)
    _ig = str(c_data.get("int_gender") or _ig_def).lower()
    _cg = str(c_data.get("cand_gender") or _cg_def).lower()
    int_uri = _load_avatar_b64("interviewer_female" if _ig == "female" else "interviewer")
    cand_uri = _load_avatar_b64("candidate_female" if _cg == "female" else "candidate")

    style_names = [
        "IG Safe Dual-Avatar Dialogue Cover",
        "Bold Interview Question Spotlight",
        "Candidate Thinking Teaser Cover",
        "High-CTR Mock Challenge Card",
    ]
    style_name = style_names[v_idx]

    if v_idx == 0:
        inner = f"""
        <div class="hdr"><div class="wl"><span class="at">@</span><span class="wt">{brand_a}<span>{brand_b}</span></span></div><span class="tg">MOCK INTERVIEW</span></div>
        <div class="pr"><span class="p1">{r_lbl}</span><span class="p2">{d_lbl}</span><span class="p3">{m_bdg}</span></div>
        <div class="duo-row">
          <div class="avbox blue"><img src="{int_uri}"/><span>INTERVIEWER</span></div>
          <div class="vs-m">VS</div>
          <div class="avbox green"><img src="{cand_uri}"/><span>CANDIDATE</span></div>
        </div>
        <div class="qcard"><div class="qt-h">1. INTERVIEWER ASKS</div><div class="qt-b">{q_txt}</div></div>
        <div class="cta"><span>Answer + Follow-up Inside</span><span class="btn">WATCH REEL &#9654;</span></div>
        """
    elif v_idx == 1:
        inner = f"""
        <div class="pr"><span class="p1 big">{r_lbl}</span><span class="p2 big">{d_lbl}</span></div>
        <div class="hero">CAN YOU CRACK THIS <span>INTERVIEW</span> QUESTION?</div>
        <div class="qcard big-q">
          <div class="inline-av"><img src="{int_uri}"/><div><div class="qt-h">INTERVIEWER QUESTION</div><div class="qt-b big">{q_txt}</div></div></div>
        </div>
        <div class="cta amber"><span>{_esc(wm_handle)} &bull; {m_bdg}</span><span class="btn dk">ANSWER INSIDE &#9654;</span></div>
        """
    elif v_idx == 2:
        inner = f"""
        <div class="hdr"><div class="wl"><span class="at">@</span><span class="wt">{brand_a}<span>{brand_b}</span></span></div><span class="p1">{r_lbl}</span></div>
        <div class="qcard"><div class="qt-h">{d_lbl} &bull; QUESTION</div><div class="qt-b">{q_txt}</div></div>
        <div class="cand-think"><img src="{cand_uri}"/><div><div class="th-lbl">&#128173; THINKING + VERDICT PREVIEW</div><div class="th-txt">{v_hook}</div></div></div>
        <div class="cta"><span>Full Dialogue + Follow-up Trap</span><span class="btn">PLAY &#9654;</span></div>
        """
    else:
        inner = f"""
        <div class="pr"><span class="wchip">{_esc(wm_handle)}</span><span class="p1 big">{r_lbl}</span></div>
        <div class="ed">{d_lbl.upper()}<br/><span>1-ON-1 INTERVIEW</span></div>
        <div class="qcard"><div class="qt-h">CHALLENGE QUESTION</div><div class="qt-b">{q_txt}</div></div>
        <div class="cta amber"><span>Theory + Memory Hook + Follow-up</span><span class="btn dk">SAVE REEL</span></div>
        """

    html_doc = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:1080px;height:1920px;overflow:hidden;font-family:'Segoe UI','Roboto','Arial',sans-serif;-webkit-font-smoothing:antialiased;background:radial-gradient(circle at 50% 22%,{theme['bg_top']} 0%,#090F1E 50%,#04060C 100%);color:#0F172A}}
.safe{{width:1080px;height:1920px;padding:245px 72px 245px 72px;display:flex;flex-direction:column;justify-content:center;gap:18px}}
.hdr{{display:flex;justify-content:space-between;align-items:center;border-bottom:2.5px solid {acc};padding-bottom:12px}}
.wl{{display:flex;align-items:center;gap:10px}}
.at{{width:48px;height:48px;border-radius:12px;background:{acc};color:{acc_fg};font-size:30px;font-weight:800;display:flex;align-items:center;justify-content:center}}
.wt{{font-size:34px;font-weight:800;color:#FFF}}.wt span{{color:{acc}}}
.tg{{font-size:25px;font-weight:800;color:{acc}}}
.pr{{display:flex;align-items:center;gap:10px;flex-wrap:wrap}}
.p1{{background:{acc};color:{acc_fg};font-size:20px;font-weight:700;padding:7px 18px;border-radius:999px}}.p1.big{{font-size:24px;padding:9px 22px}}
.p2{{background:#111827;border:1.5px solid #475569;color:#E2E8F0;font-size:20px;font-weight:500;padding:7px 18px;border-radius:999px}}.p2.big{{font-size:22px}}
.p3{{background:#064E3B;border:1.5px solid #10B981;color:#A7F3D0;font-size:19px;font-weight:600;padding:7px 16px;border-radius:999px}}
.wchip{{background:#1E293B;border:2px solid {acc};color:{acc};font-size:24px;font-weight:800;padding:8px 20px;border-radius:999px}}
.hero{{font-size:44px;font-weight:800;line-height:1.15;color:#FFF}}.hero span{{color:{acc}}}
.ed{{font-size:46px;font-weight:800;line-height:1.12;color:#FFF}}.ed span{{color:{acc}}}
.duo-row{{display:flex;align-items:center;justify-content:center;gap:24px;padding:10px 0}}
.avbox{{display:flex;flex-direction:column;align-items:center;gap:8px}}
.avbox img{{width:165px;height:165px;border-radius:28px;object-fit:cover}}
.avbox.blue img{{border:3px solid #38BDF8;box-shadow:0 0 26px rgba(56,189,248,.4)}}
.avbox.green img{{border:3px solid #22C55E;box-shadow:0 0 26px rgba(34,197,94,.4)}}
.avbox span{{font-size:16px;font-weight:800;color:#E2E8F0;letter-spacing:.5px}}
.vs-m{{font-size:26px;font-weight:900;color:{acc};background:#111827;border:2px solid {acc};padding:8px 16px;border-radius:999px}}
.qcard{{background:#EFF6FF;border:2px solid #3B82F6;border-radius:18px;padding:18px 22px}}
.inline-av{{display:flex;align-items:center;gap:16px}}
.inline-av img{{width:98px;height:98px;border-radius:20px;border:2.5px solid #3B82F6;flex-shrink:0;object-fit:cover}}
.qt-h{{font-size:15px;font-weight:800;color:#1D4ED8;letter-spacing:.4px;margin-bottom:6px}}
.qt-b{{font-size:23px;font-weight:500;color:#0F172A;line-height:1.38}}.qt-b.big{{font-size:25px}}
.cand-think{{background:#064E3B;border:2px solid #22C55E;border-radius:18px;padding:16px 20px;display:flex;align-items:center;gap:16px;color:#ECFDF5}}
.cand-think img{{width:96px;height:96px;border-radius:20px;border:2.5px solid #22C55E;flex-shrink:0;object-fit:cover}}
.th-lbl{{font-size:14.5px;font-weight:800;color:#6EE7B7;margin-bottom:5px}}
.th-txt{{font-size:22px;font-weight:600;line-height:1.35}}
.cta{{background:#111827;border:2px solid {acc};border-radius:16px;padding:15px 22px;display:flex;justify-content:space-between;align-items:center;color:#FFF;font-size:21px;font-weight:700}}
.cta.amber{{background:{acc};color:{acc_fg};border-color:#FFF}}
.btn{{background:{acc};color:{acc_fg};padding:8px 18px;border-radius:10px;font-size:19px;font-weight:800}}
.btn.dk{{background:#090D16;color:{acc}}}
</style></head>
<body><div class="safe">{inner}</div></body></html>"""

    out_path = OUTPUT_DIR / f"mock_interview_thumb_v{v_idx + 1}_{int(time.time())}.png"
    from core.web_generative_engine import detect_web_engine
    pw_ok, exe_path = detect_web_engine()
    if pw_ok:
        import sys
        from playwright.sync_api import sync_playwright
        args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu-vsync"]
        if sys.platform != "win32":
            args.extend(["--disable-gpu", "--disable-extensions"])
        launch_kw: Dict[str, Any] = {"headless": True, "args": args}
        if exe_path:
            launch_kw["executable_path"] = exe_path
        try:
            with sync_playwright() as p:
                br = p.chromium.launch(**launch_kw)
                ctx = br.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=1.0)
                pg = ctx.new_page()
                pg.set_content(html_doc, wait_until="domcontentloaded", timeout=45000)
                pg.screenshot(path=str(out_path), type="png", timeout=60000)
                ctx.close()
                br.close()
            return out_path, style_name
        except Exception as exc:
            print(f"[MockInterviewThumb] Playwright fallback due to: {exc}")

    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1080, 1920), (9, 15, 30))
    dr = ImageDraw.Draw(img)
    dr.text((90, 360), f"{wm_handle} | {c_data.get('round_label', 'ROUND 01')}\n{c_data.get('q_text', '')}", fill=(56, 189, 248))
    img.save(out_path)
    return out_path, style_name
