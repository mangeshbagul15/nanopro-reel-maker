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
import random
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
from core.tone_engine import compute_synced_visual_progress, get_tone_directive, is_dual_tone
from core.mood_voice_engine import assign_mood_arc, mood_prompt_directive
from core.safe_zone_layout import SAFE_FIT_JS, get_platform_poster_geometry
from core.caption_focus_engine import CAPTION_FOCUS_CSS, DEFAULT_CAPTION_STYLE, build_caption_html
from core.studio_mock_svg_widgets import (
    WIDGET_CSS,
    _detect_hook_candidates,
    build_domain_svg_fallback,
    highlight_code_html,
    render_center_widget_html,
    render_opening_hook_visual_html,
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
        f"<text x='60' y='68' text-anchor='middle' fill='#D2D9E3' font-size='26' font-family='Arial' font-weight='400'>{txt}</text></svg>"
    )


def _voice_is_female(voice_id: str) -> bool:
    v = str(voice_id or "").strip().lower()
    if not v:
        return False
    return any(tok in v for tok in (
        "swara", "neerja", "aarohi", "vivienne", "jenny", "aria", "ava", "emma", "sonia",
        "libby", "natasha", "clara", "female", "woman", "girl", "ananya", "kavana",
        "sapna", "rachel", "sarah", "alice", "lily", "matilda", "bella", "laura", "jessica",
    ))


def _resolve_avatar_genders(voice: str = "", tone: str = "") -> Tuple[str, str]:
    """Returns `(interviewer_gender, candidate_gender)` aligned with the active Dual or Single Voice setup."""
    v = str(voice or "").strip()
    if v.lower().startswith("dual:") and "+" in v:
        v_first, v_second = v.split(":", 1)[1].split("+", 1)
        return ("female" if _voice_is_female(v_first) else "male", "female" if _voice_is_female(v_second) else "male")
    if v:
        g_single = "female" if _voice_is_female(v) else "male"
        return (g_single, g_single)
    if is_dual_tone(tone):
        return ("female", "male")
    return ("male", "male")


def _strip_honorifics(text: str) -> str:
    """Removes 'sir', 'ma'am', 'maa'am', 'maam', 'madam' cleanly while preserving punctuation."""
    s = str(text or "")
    if not s:
        return ""
    s = re.sub(r"\b(?:sir|ma+['’]a*m|ma+am|madam)\b(?:\s*,\s*)?", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+([,.!?])", r"\1", s)
    s = re.sub(r"^\s*[,;:\s]+|\s{2,}", " ", s)
    return s.strip()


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
        return {"domain": "Snowflake Cloud DWH", "accent": "#6FB3D2", "accent_fg": "#0D1016", "bg_top": "#121B26"}
    if any(k in low for k in ("aws", "s3", "glue", "athena", "redshift", "lambda", "kinesis", "emr")):
        return {"domain": "AWS Data Engineering", "accent": "#D49859", "accent_fg": "#0D1016", "bg_top": "#1B1612"}
    if any(k in low for k in ("airflow", "dag", "sensor", "xcom", "triggerer", "orchestr")):
        return {"domain": "Apache Airflow Pipelines", "accent": "#5BB3C2", "accent_fg": "#0D1016", "bg_top": "#111D24"}
    if any(k in low for k in ("python", "pandas", "pyspark", "generator", "decorator", "gil", "async")):
        return {"domain": "Python / PySpark", "accent": "#D48A5E", "accent_fg": "#D2D9E3", "bg_top": "#1A1826"}
    if any(k in low for k in ("sql", "join", "window", "cte", "index", "having", "group by")):
        return {"domain": "SQL & Query Engine", "accent": "#D2BC72", "accent_fg": "#0D1016", "bg_top": "#141A26"}
    if any(k in low for k in ("schema", "star", "scd", "olap", "oltp", "etl", "batch", "eod", "bod", "sla", "kafka", "iceberg")):
        return {"domain": "Data Warehouse & Architecture", "accent": "#A99AD9", "accent_fg": "#0D1016", "bg_top": "#171524"}
    return {"domain": "Data Engineering Interview", "accent": "#73B3D6", "accent_fg": "#0D1016", "bg_top": "#131924"}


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
    if any(k in low for k in (" vs ", "v/s", "versus", "difference", "diff between", "compare", "comparison", "better than", "distinguish", "pros and cons", "trade-off", "tradeoff", "which is better", "when to use")):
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
            "q_text": "SQL Execution Order: Which clause does the query engine execute first — SELECT, WHERE, or FROM?",
            "mcq_options": [
                "SELECT (written on the first line)",
                "FROM / JOIN (loads source tables first)",
                "WHERE (filters rows immediately)",
                "GROUP BY (buckets groups first)",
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
            "q_text": f"Topic ({topic.strip()[:62]}): Which option fits best for production workloads and when should you pick each?",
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
            "q_text": f"Scenario ({topic.strip()[:64]}): Production job fails with OOM crashes or high latency — what is the root cause and optimal fix?",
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
            "q_text": f"Scenario ({topic.strip()[:64]}): Pipeline fails mid-run and risks an SLA breach — how do you execute safe recovery and rollback?",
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
            "q_text": f"SQL Scenario ({topic.strip()[:62]}): How do you retrieve each customer's highest-value transaction without GROUP BY errors?",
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
            "q_text": f"Performance Scenario ({topic.strip()[:56]}): How can you cut both query latency and cloud compute spend by 80%+?",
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
            "q_text": f"Architecture Scenario ({topic.strip()[:56]}): How would you design an end-to-end scalable dataflow for production?",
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
            "q_text": f"Recovery Scenario ({topic.strip()[:58]}): How do you handle safe restart, checkpointing, and rollback when dependencies fail?",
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
                "q_text": "SQL Scenario: Why does filtering transactions by date inside WHERE silently drop unmatched customers in a LEFT JOIN?",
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
                "q_text": f"Python Coding ({topic.strip()[:52]}): Extract ERROR lines from a 10GB server log file without crashing RAM.",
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
            "q_text": f"Interview Question ({topic.strip()[:62]}): Explain the core mechanism and real-world production advantage.",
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


_V41_HISTORY_FILE = OUTPUT_DIR / "v41_visual_history.json"
_ALL_12_HOOK_ARCHS = [
    "sql_audit_vault",
    "sql_window_rank",
    "sql_btree_index",
    "snowflake_pruning",
    "snowflake_timetravel",
    "airflow_retry_dlq",
    "cicd_bluegreen",
    "ai_agent_orbit",
    "aws_lakehouse_stream",
    "security_firewall",
    "python_stream_ram",
    "ab_split_compare",
]
_HOOK_ALIAS_MAP = {
    "pruning": "snowflake_pruning",
    "pipeline": "airflow_retry_dlq",
    "sql": "sql_window_rank",
    "lakehouse": "aws_lakehouse_stream",
    "code": "python_stream_ram",
}


def _load_visual_history() -> List[Dict[str, Any]]:
    try:
        if _V41_HISTORY_FILE.exists():
            data = json.loads(_V41_HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [x for x in data if isinstance(x, dict)][-6:]
    except Exception:
        pass
    return []


def _save_visual_history(items: List[Dict[str, Any]]) -> None:
    try:
        _V41_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        _V41_HISTORY_FILE.write_text(json.dumps(items[-6:], ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _pick_non_repeating_visuals(
    topic: str,
    card: Dict[str, Any],
    seed_override: Optional[int] = None,
) -> Tuple[str, int, int]:
    """Selects a scenario-appropriate Beat-0 topology, glass palette index, and motion seed that never repeats recent runs."""
    hv = card.get("hook_visual") if isinstance(card.get("hook_visual"), dict) else {}
    hint = " ".join([
        str(topic or ""),
        str(card.get("domain_label") or ""),
        str(card.get("q_text") or ""),
        str(hv.get("title") or ""),
        str(hv.get("subtitle") or ""),
    ])
    candidates = [a for a in _detect_hook_candidates(hint) if a in _ALL_12_HOOK_ARCHS]
    raw_llm = str(hv.get("archetype") or "").strip().lower()
    llm_arch = _HOOK_ALIAS_MAP.get(raw_llm, raw_llm)
    ordered: List[str] = []
    for a in ([llm_arch] + candidates):
        if a in _ALL_12_HOOK_ARCHS and a not in ordered:
            ordered.append(a)
    if not ordered:
        ordered = list(_ALL_12_HOOK_ARCHS[:4])

    hist = _load_visual_history()
    recent_archs = [str(h.get("arch") or "") for h in hist[-3:] if h.get("arch")]
    recent_glasses = [int(h["glass_idx"]) for h in hist[-2:] if isinstance(h.get("glass_idx"), int)]
    var_seed = int(seed_override) if seed_override is not None else ((time.time_ns() ^ random.getrandbits(24)) & 0xFFFFFF)

    fresh_cands = [a for a in ordered if a not in recent_archs[-2:]]
    if not fresh_cands:
        fresh_cands = [a for a in ordered if a != (recent_archs[-1] if recent_archs else "")]
    if not fresh_cands:
        fresh_cands = [a for a in _ALL_12_HOOK_ARCHS if a not in recent_archs[-2:]] or list(_ALL_12_HOOK_ARCHS)
    resolved_arch = fresh_cands[var_seed % min(len(fresh_cands), 3)]

    glass_pool = [i for i in range(4) if i not in recent_glasses]
    if not glass_pool:
        last_g = recent_glasses[-1] if recent_glasses else -1
        glass_pool = [i for i in range(4) if i != last_g]
    glass_idx = glass_pool[(var_seed >> 3) % len(glass_pool)]

    hist.append({
        "topic": str(topic or "")[:64],
        "arch": resolved_arch,
        "glass_idx": glass_idx,
        "seed": var_seed,
    })
    _save_visual_history(hist)
    return resolved_arch, glass_idx, var_seed


def _generate_mock_interview_llm(
    topic: str,
    watermark: str,
    tone: str,
    audience_level: str,
    cta_style: str,
    cta_keyword: str,
    duration_mode: str = "auto",
    int_gender: str = "male",
    hook_style: str = "ai_auto",
    mood_arc: str = "",
    allow_secret_whisper: bool = False,
) -> Optional[Dict[str, Any]]:
    round_hint, round_explicit = _extract_round_number(topic)
    theme = _resolve_domain_theme(topic)
    wm_handle = _watermark_handle(watermark)
    cta_tail = f"End beat 4 spoken text with: comment '{cta_keyword.strip().upper()}'!" if cta_style == "comment_keyword" and cta_keyword.strip() else f"End beat 4 spoken text with short natural Hinglish CTA mentioning {wm_handle}."
    gender_rule = (
        'PEER DIALOGUE RULE: NEVER use honorifics like "Sir", "Ma\'am", "Maa\'am", "Maam", or "Madam" '
        'anywhere in q_text, answer_intro, followup_q, followup_a, or beat_spoken! Both engineers talk naturally as modern peers ("Haan dekho", "Bilkul", "Good question").'
    )
    tone_dir = get_tone_directive(tone)
    mood_dir = mood_prompt_directive(mood_arc or "Curiosity Hook + Calm Breakdown", allow_secret_whisper=allow_secret_whisper) if mood_arc else ""
    hook_angles = [
        "Open MID-PROBLEM inside a 2AM outage or broken production deploy without any 'Accha socho' cliché",
        "Open with a shocking real production metric / latency disaster directly tied to the topic",
        "Open by challenging a very common wrong interview habit engineers make on this topic",
        "Open with a crisp direct architecture dilemma asking why simple approaches fail at scale",
    ]
    ang_idx = sum(ord(ch) for ch in str(topic or "de")) % len(hook_angles)
    eff_hook_guide = hook_angles[ang_idx] if str(hook_style or "ai_auto") == "ai_auto" else f"Opening Hook Style MUST follow `{hook_style}` authentically without clichéd templates."
    dm = str(duration_mode or "auto").lower().strip()
    if dm == "short":
        depth_rule = "SHORT (~35-45s total): Keep beat_spoken natural and crisp (16-24 words per beat)."
    elif dm == "standard":
        depth_rule = "STANDARD (~65-90s total at warm human conversational pace): Beat 0 ~24-30 words opening casually mid-problem, Beat 1 ~48-65 words reacting naturally to the interviewer + explaining the core fix clearly in flowing Hinglish, Beat 2 ~22-28 words acknowledging Beat 1 + probing an edge case, Beat 3 ~40-52 words wrapping the rule + natural CTA."
    elif dm == "deep_dive":
        depth_rule = "DEEP-DIVE (~95-130s total at unhurried mentor pace): Beat 0 ~28-36 words setting a concrete prod situation, Beat 1 ~70-90 words breaking down internals cleanly in flowing sentences, Beat 2 ~25-32 words reacting + testing a real edge case, Beat 3 ~55-70 words covering trade-off + CTA."
    else:
        depth_rule = "NATURAL HUMAN PACE (~55-72s total — lively two-way conversation, zero lecture stiffness!): Beat 0 ~22-28 words asking straight like a teammate, Beat 1 ~38-52 words reacting first ('Haan, default mein yahi dikkat aati hai...') + walking smoothly through the solution, Beat 2 ~20-26 words acknowledging ('Theek hai, par agar...') + follow-up trap, Beat 3 ~32-44 words + natural CTA."

    recent_hist = _load_visual_history()
    recent_archs = [str(h.get("arch") or "") for h in recent_hist[-3:] if h.get("arch")]
    anti_repeat_note = f"AVOID REPEATING RECENT VISUAL ARCHETYPES: {', '.join(recent_archs)}. Choose a fresh scenario-matched archetype." if recent_archs else ""

    prompt = f"""You are a Creative Director & Principal Data Engineering Tech Interviewer designing a UNIQUE, natural human 1-on-1 Hinglish Mock Interview reel on ONE unified Pure-Black screen.
User Topic / Scenario: "{topic}"
Round Hint: "{round_hint}" | Audience: "{audience_level}" | Video Depth: {depth_rule}
{anti_repeat_note}
GENDER RULE: {gender_rule}
HOOK ANGLE: {eff_hook_guide}
SCRIPT TONE & VOICE PERSONA: {tone_dir}
{mood_dir}
CTA: {cta_tail}

CREATIVE DIRECTOR RULES (NEVER make every video look identical!):
1. Choose BOTH `layout_mode` and `answer_mode` intentionally to fit the topic:
   - `layout_mode`:
     * `"timeline_spine"` for sequential pipelines, EOD batch restarts, incident debugging timelines, CI/CD or Airflow orchestration flows (renders glowing vertical timeline thread on the left).
     * `"stage_spotlight"` when a big hero Architecture diagram, Versus Matrix, Simple Code Diff, Query Table, or Metric Benchmark needs wide focus.
     * `"dialogue_bubbles"` for conversational alternating Left/Right Q&A, MCQ A/B/C/D options, or clean Theory.
   - `answer_mode` (pick the richest fit — NEVER crowd the screen!):
     * `"custom_svg"`: Cloud/Snowflake/AWS/Airflow/Lakehouse/Ingestion/CI-CD dataflow! ALWAYS populate `"svg_nodes"` with EXACTLY 3 concise stages (each: `title` <= 14 chars, `sub1` <= 18 chars, `sub2` <= 18 chars) so boxes stay huge, readable, and NEVER clip!
     * `"versus_matrix"`: ALWAYS choose this for ANY theory Difference / VS / Comparison / Trade-off / "When to use A vs B" topic! (3 short rows, short cell words <= 22 chars + `versus_winner`).
     * `"code_diff"`: Slow/Broken vs Optimized/Simple Fix (`bad_code` and `good_code` STRICTLY 2 short lines each, <= 38 chars/line, ultra simple!).
     * `"data_table"`: SQL output table (max 3 columns, 3 rows) + 2-3 line simple SQL query.
     * `"metric_bars"`: Latency / Cost / Memory comparison bars (2-3 bars).
     * `"incident_trace"`: Outage alert + 2 short fix lines + 2 short points.
     * `"code"`: Simple Python / SQL / PySpark solution (STRICTLY 3 to 4 ultra-simple lines max, <= 38 chars/line) + 1-line output.
     * `"mcq"`: 4 short MCQ choices (<= 34 chars each) + `mcq_correct_idx` + `why_selected`.
     * `"theory"`: 2 concise bullet points + 3 short `memory_keywords`.
     * `"process_flow"`: Only 3 sequential checkpoint stages.
2. Contextual Headers & Hook: Craft `header_subtitle` (3-4 words), `hook_badge` (punchy 2-3 word scroll-stopper like `"90% FAIL THIS"`, `"PROD OUTAGE"`, `"FAANG TRAP"`, `"TOP ASKED"`), and `dialogue_labels` (4 short labels matching this exact topic).
3. Choose `voice_mood_style`: `"steady_interview"`, `"incident_focused"`, `"analytical_debate"`, or `"quiz_playful"`.
4. ALL TEXT MUST BE IN ENGLISH ROMAN ALPHABET ONLY (NO Devanagari script anywhere!).
   - BEAT-0 OPENING DISPLAY LANGUAGE (PURE ENGLISH): `q_text`, `header_subtitle`, `domain_label`, `dialogue_labels`, `hook_visual` (`title`, `subtitle`, `alert_text`, `shock_stat`, `shapes`), and `mcq_options` (shown on Beat 0) MUST be written in crisp, scannable, professional ENGLISH ONLY (NO Hindi words like "kaise", "kyun", "kya", "mein", "karoge" on Beat-0 cards!) so the Topic, Scenario & Opening Question look globally clear!
5. AUTHENTIC HUMAN CONVERSATION VOICE (`beat_spoken` — ZERO TELEPROMPTER SOUND):
   - EVERY `beat_spoken` line MUST sound like TWO real Indian engineers talking face-to-face in smooth natural Roman HINGLISH (everyday Hindi verbs + crisp English tech nouns — e.g. `"raat ko agar ek row corrupt ho jaye, toh poori pipeline kyun rukti hai?"` or `"Haan, default mein yahi dikkat aati hai, isliye hum..."`).
   - TWO-WAY HUMAN CONTINUITY: Beat 1 MUST naturally react to Beat 0 before explaining; Beat 2 MUST acknowledge what Candidate just said (`"Sahi hai par..."`, `"Theek hai, magar ek minute..."`, `"Woh toh samjha, lekin agar..."`) before dropping the trap question; Beat 3 MUST acknowledge the trap (`"Badiya point pakda —"`, `"Haan woh edge case miss ho jata hai, isliye..."`) before solving + CTA.
   - SPEAKABLE FLOWING PHRASING: Use natural smooth commas (`, `) instead of choppy `...`, `[pause]`, `=>`, `->`, `()`, or underscore-heavy identifiers inside `beat_spoken` so Edge-TTS never stutters or breaks mid-sentence! Write `"ON ERROR equals CONTINUE"`, `"equals"`, `"versus"` smoothly when spoken.
   - NEVER include speaker labels (`"Swara:"`, `"Interviewer:"`) or fixed robotic clichés (`"Accha, ek real scenario socho"`, `"use karte hain"` on every sentence, `"Sir"`, `"Ma'am"`, `"Madam"`).
6. MANDATORY NON-EMPTY ON-SCREEN CARDS (`<= 115 chars` each):
   - EVERY card field (`q_text`, `answer_intro`, `followup_q`, `followup_a`, `verdict_hook`) MUST be non-empty (`>= 20 chars`). NEVER leave `followup_q` or `followup_a` blank!
7. Provide EXACTLY 4 `beat_spoken` lines matching the 4 beats, written cleanly for effortless human speech (smooth commas, ZERO `...` breaks).

Return ONLY valid JSON matching:
{{
  "title": "Short Reel Title",
  "card": {{
    "round_label": "{round_hint}",
    "domain_label": "{theme['domain']}",
    "layout_mode": "timeline_spine|stage_spotlight|dialogue_bubbles",
    "answer_mode": "custom_svg|versus_matrix|code_diff|data_table|metric_bars|incident_trace|code|mcq|theory|process_flow",
    "mode_badge": "ARCHITECTURE|VS MATRIX|CODE FIX|QUERY LAB|BENCHMARK|INCIDENT|SIMPLE CODE|MCQ|THEORY",
    "hook_badge": "90% FAIL THIS|PROD OUTAGE|FAANG TRAP|INTERVIEW FAVORITE",
    "header_subtitle": "Contextual 3-4 word subtitle",
    "dialogue_labels": ["1. HOOK LABEL", "2. VISUAL ANSWER LABEL", "3. TRAP CHECK", "4. FINAL RULE"],
    "voice_mood_style": "steady_interview|incident_focused|analytical_debate|quiz_playful",
    "q_text": "Crisp pure ENGLISH Interview Question / Topic Scenario (<=125 chars, NO Hindi words)",
    "hook_visual": {{"archetype": "sql_audit_vault|sql_window_rank|sql_btree_index|snowflake_pruning|snowflake_timetravel|airflow_retry_dlq|cicd_bluegreen|ai_agent_orbit|aws_lakehouse_stream|security_firewall|python_stream_ram|ab_split_compare", "alert_text": "Short 3-4 word shocking issue risk", "shock_stat": "e.g. -92% SCAN or 10x FAST", "title": "Opening visual hook title (<=42 chars)", "subtitle": "1-line visual concept teaser for Beat 1 (<=75 chars)", "shapes": ["Shape Concept 1", "Shape Concept 2", "Shape Concept 3"]}},
    "answer_intro": "1-line Candidate transition comment (<=95 chars)",
    "svg_title": "For custom_svg: crisp 3-4 word diagram title",
    "svg_nodes": [{{"title": "NODE 1", "sub1": "Short line 1", "sub2": "Short line 2"}}, {{"title": "NODE 2", "sub1": "Short line 1", "sub2": "Short line 2"}}, {{"title": "NODE 3", "sub1": "Short line 1", "sub2": "Short line 2"}}],
    "versus_headers": ["Criteria", "Option A", "Option B"],
    "versus_rows": [["Row1", "ValA", "ValB"], ["Row2", "ValA", "ValB"], ["Row3", "ValA", "ValB"]],
    "versus_winner": "1-line crisp winner rule (<=85 chars)",
    "bad_code": "2 simple lines slow/broken code (<=38 chars/line)",
    "good_code": "2 simple lines clean fixed code (<=38 chars/line)",
    "speedup_badge": "e.g. 12s -> 0.8s",
    "table_headers": ["COL1", "COL2", "COL3"],
    "table_rows": [["v1", "v2", "v3"], ["v4", "v5", "v6"]],
    "metric_bars": [{{"label": "Before", "value_text": "18s", "pct": 92, "tone": "warn"}}, {{"label": "After", "value_text": "1.2s", "pct": 20, "tone": "ok"}}],
    "alert_title": "For incident_trace",
    "trace_lines": ["ERR short line 1", "FIX short line 2"],
    "mcq_options": ["Option A", "Option B", "Option C", "Option D"],
    "mcq_correct_idx": 1,
    "why_selected": "Concise 1-2 line reason why chosen (<=120 chars)",
    "theory_points": [{{"title": "Point 1", "desc": "Short point"}}, {{"title": "Point 2", "desc": "Short point"}}],
    "flow_steps": [{{"title": "1. Step", "desc": "Short desc", "state": "warn|info|ok"}}],
    "memory_keywords": [{{"key": "Keyword1", "note": "3-word hook"}}, {{"key": "Keyword2", "note": "3-word hook"}}, {{"key": "Keyword3", "note": "3-word hook"}}],
    "code_filename": "solution.py",
    "code_lang": "Python|SQL",
    "code_snippet": "3 to 4 ultra-simple lines max (<=38 chars/line)",
    "code_output": "1-line expected output (optional)",
    "followup_q": "MANDATORY non-empty Interviewer follow-up trap question (25 to 115 chars)",
    "followup_a": "MANDATORY non-empty Candidate crisp follow-up answer (30 to 120 chars)",
    "verdict_hook": "MANDATORY non-empty 1-line memory hook formula (20 to 52 chars)",
    "beat_spoken": ["Interviewer Q spoken", "Candidate natural Answer walking through the exact visual shown", "Interviewer Follow-up Q spoken", "Candidate Follow-up A + CTA spoken"]
  }}
}}"""

    raw_txt = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            from google.genai import types
            cl = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=20000))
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
            gcl = Groq(api_key=GROQ_API_KEY, timeout=20.0)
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


def _summarize_beat_for_card(text: str, max_len: int = 115) -> str:
    """Derives a crisp non-empty on-screen card line from spoken narration when LLM omitted a card field."""
    s = re.sub(r"\s*\.\.\.+\s*", ", ", str(text or "").strip())
    s = re.sub(r"\s*\[pause\]\s*", ", ", s, flags=re.I)
    # Strip trailing follow/comment CTA sentence if present so card Beat 4 stays purely technical
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", s) if p.strip()]
    kept = [p for p in parts if not any(c in p.lower() for c in ("follow ", "comment ", "@", "share ", "subscribe"))]
    cleaned = " ".join(kept or parts).strip(" ,")
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3].rsplit(" ", 1)[0].rstrip(" ,;:") + "..."
    return cleaned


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
    mood_arc: str = "",
    allow_secret_whisper: bool = False,
) -> Dict[str, Any]:
    """Generates a 4-beat cohesive Mock Interview timeline synced cleanly across Dual or Single voices."""
    int_g, cand_g = _resolve_avatar_genders(voice=voice, tone=tone)
    res = _generate_mock_interview_llm(
        topic, watermark, tone, audience_level, cta_style, cta_keyword,
        duration_mode=duration_mode, int_gender=int_g,
        hook_style=hook_style, mood_arc=mood_arc, allow_secret_whisper=allow_secret_whisper,
    )
    if not res:
        res = _build_dynamic_mock_fallback(topic, watermark, cta_style, cta_keyword, duration_mode=duration_mode)

    card = dict(res["card"])
    spoken_raw = [
        re.sub(r"^\s*(?:swara|madhur|interviewer|candidate)\s*:\s*", "", str(s).strip(), flags=re.IGNORECASE)
        for s in (card.get("beat_spoken") or [])
        if str(s).strip()
    ]
    while len(spoken_raw) < 4:
        spoken_raw.append(card.get("followup_a") or "Checkpoint aur idempotent design se production safe rehta hai.")
    card["beat_spoken"] = spoken_raw[:4]

    # Auto-heal blank card fields so Beat 3 (Follow-up Q) & Beat 4 (Follow-up A) NEVER appear empty!
    if len(str(card.get("q_text") or "").strip()) < 8:
        card["q_text"] = f"Interview Scenario ({topic.strip()[:68]}): How would you solve and scale this cleanly in production?"
    if len(str(card.get("followup_q") or "").strip()) < 8:
        card["followup_q"] = _summarize_beat_for_card(card["beat_spoken"][2], 115) or "Scale ya failure ke time zero data corruption kaise ensure karoge?"
    if len(str(card.get("followup_a") or "").strip()) < 8:
        card["followup_a"] = _summarize_beat_for_card(card["beat_spoken"][3], 120) or "Idempotent merge, audit trail aur automated rollback gates se pipeline safe rehti hai."
    if len(str(card.get("verdict_hook") or "").strip()) < 6:
        card["verdict_hook"] = _summarize_beat_for_card(card["followup_a"], 52) or "Validate Early + Idempotent State + Fast Rollback"

    for _fk in ("q_text", "answer_intro", "followup_q", "followup_a", "verdict_hook", "why_selected", "versus_winner"):
        if card.get(_fk):
            card[_fk] = _strip_honorifics(str(card[_fk]))
    for _lk in ("theory_points", "flow_steps", "memory_keywords"):
        _arr = card.get(_lk)
        if isinstance(_arr, list):
            for _item in _arr:
                if isinstance(_item, dict):
                    for _subk in ("title", "desc", "key", "note"):
                        if _item.get(_subk):
                            _item[_subk] = _strip_honorifics(str(_item[_subk]))
    if isinstance(card.get("mcq_options"), list):
        card["mcq_options"] = [_strip_honorifics(str(o)) for o in card["mcq_options"]]
    if isinstance(card.get("hook_visual"), dict):
        for _hk in ("title", "subtitle", "alert_text", "shock_stat"):
            if card["hook_visual"].get(_hk):
                card["hook_visual"][_hk] = _strip_honorifics(str(card["hook_visual"][_hk]))
        if isinstance(card["hook_visual"].get("shapes"), list):
            card["hook_visual"]["shapes"] = [_strip_honorifics(str(s)) for s in card["hook_visual"]["shapes"]]
    card["beat_spoken"] = [_strip_honorifics(str(b)) for b in card["beat_spoken"]]
    round_hint, round_explicit = _extract_round_number(topic)
    if round_explicit or not str(card.get("round_label") or "").strip():
        card["round_label"] = round_hint
    card["watermark"] = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    card["int_gender"] = int_g
    card["cand_gender"] = cand_g
    if "theme" not in card:
        card["theme"] = _resolve_domain_theme(topic)
    resolved_arch, glass_idx, var_seed = _pick_non_repeating_visuals(topic, card)
    card["_resolved_hook_arch"] = resolved_arch
    card["_glass_palette_idx"] = glass_idx
    card["_variation_seed"] = var_seed
    hv_meta = dict(card.get("hook_visual") or {}) if isinstance(card.get("hook_visual"), dict) else {}
    hv_meta["archetype"] = resolved_arch
    card["hook_visual"] = hv_meta

    spoken = [str(s).strip() for s in (card.get("beat_spoken") or []) if str(s).strip()]
    while len(spoken) < 4:
        spoken.append(card.get("followup_a") or "Checkpoint aur clean design zaroori hai.")
    spoken = spoken[:4]

    roles = ["hook", "solution", "problem", "cta"]
    sfx_map = ["alert_ping", "pop_snap", "key_tick", "success_chime"]
    _v_str = str(voice or "").strip()
    want_dual = _v_str.startswith("dual:") or (not _v_str and is_dual_tone(tone))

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
        spk_role = "interviewer" if idx in (0, 2) else "candidate"
        sc_obj: Dict[str, Any] = {
            "scene_id": idx + 1,
            "role": roles[idx],
            "mood": beat_moods[idx],
            "duration": dur,
            "narration": nar,
            "speaker_role": spk_role,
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

    out_tl = {
        "title": str(res.get("title") or card.get("round_label") or "Mock Interview 4K"),
        "visual_style": MOCK_INTERVIEW_4K_MODE,
        "scenes": scenes,
    }
    if mood_arc:
        assign_mood_arc(out_tl, mood_arc, allow_secret_whisper=allow_secret_whisper)
    return out_tl


def _avatar_html(role: str, speaking: bool, label: str, gender: str = "male", circular: bool = False) -> str:
    key = f"{role}_female" if gender == "female" else role
    uri = _load_avatar_b64(key)
    shape_cls = " av-circle" if circular else ""
    if role == "interviewer":
        ring_cls = f"av-ring av-int spk{shape_cls}" if speaking else f"av-ring av-int{shape_cls}"
        lbl_cls = "av-lbl lbl-i"
        wave_cls = "wave-pill wp-i"
    else:
        ring_cls = f"av-ring av-cand spk{shape_cls}" if speaking else f"av-ring av-cand{shape_cls}"
        lbl_cls = "av-lbl lbl-c"
        wave_cls = "wave-pill wp-c"
    spk_tag = (
        f'<span class="{wave_cls}"><span class="wbars"><span style="height:6px"></span>'
        f'<span style="height:13px"></span><span style="height:8px"></span>'
        f'<span style="height:12px"></span></span>SPEAKING</span>'
        if speaking
        else ""
    )
    return f'<div class="av-col"><div class="{ring_cls}"><img src="{uri}"/></div><span class="{lbl_cls}">{_esc(label)}</span>{spk_tag}</div>'


def _anim_style(is_new: bool, anim_eased: float, curve: str = "ease") -> str:
    if not is_new or anim_eased >= 0.995:
        return ""
    t = max(0.0, min(1.0, float(anim_eased)))
    if curve == "spring_bounce":
        # Smooth spring overshoot: glide upward + gentle pop scale 0.92 -> 1.022 -> 1.000
        if t < 0.65:
            u = t / 0.65
            u_e = 1.0 - (1.0 - u) ** 2
            sc = 0.92 + 0.102 * u_e
            ty = 24.0 - 28.0 * u_e
        else:
            u = (t - 0.65) / 0.35
            sc = 1.022 - 0.022 * u
            ty = -4.0 + 4.0 * u
        op = min(1.0, 0.20 + 0.80 * min(1.0, t / 0.50))
        return f' style="opacity:{op:.3f};transform:translateY({ty:.1f}px) scale({sc:.3f});transform-origin:center top;"'
    sc = 0.97 + 0.03 * t
    ty = 12.0 * (1.0 - t)
    op = 0.25 + 0.75 * t
    return f' style="opacity:{op:.3f};transform:translateY({ty:.1f}px) scale({sc:.3f});transform-origin:center center;"'


def _conn_bridge_html(label: str, prog: float = 1.0) -> str:
    p = max(0.0, min(1.0, float(prog)))
    w_pct = int(round(100 * p))
    op = 0.22 + 0.78 * p
    return (
        f'<div class="conn-bridge" style="opacity:{op:.3f};transform:scaleY({0.65 + 0.35 * p:.3f});">'
        f'<div class="conn-line" style="clip-path:inset(0 {100 - w_pct}% 0 0);"></div>'
        f'<span class="conn-tag">&#9889; {_esc(label)}</span>'
        f'<div class="conn-line" style="clip-path:inset(0 0 0 {100 - w_pct}%);"></div>'
        f'</div>'
    )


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
    caption_style: str = DEFAULT_CAPTION_STYLE,
    hook_phase: float = 0.62,
    hook_exit: float = 0.0,
    tether_p: float = 1.0,
    b1_phase: float = 0.65,
) -> str:
    theme = dict(card.get("theme") or _resolve_domain_theme(card.get("domain_label") or ""))
    acc = theme.get("accent", "#38BDF8")
    acc_fg = theme.get("accent_fg", "#061224")

    brand_a, brand_b = _split_brand_html(card.get("watermark") or DEFAULT_WATERMARK)
    round_lbl = _esc(card.get("round_label") or "ROUND 01")
    domain_lbl = _esc(card.get("domain_label") or theme.get("domain", "Data Engineering"))
    mode_badge = _esc(card.get("mode_badge") or "THEORY")
    hook_badge = _esc(card.get("hook_badge") or "")
    ans_mode = str(card.get("answer_mode") or "theory").lower().strip()

    q_txt = _esc(card.get("q_text") or "")
    fq_txt = _esc(card.get("followup_q") or "")
    fa_txt = _esc(card.get("followup_a") or "")
    verdict = _esc(card.get("verdict_hook") or "Clear, Production-Ready Answer")
    hdr_sub = _esc(card.get("header_subtitle") or "Q -> Visual -> Trap -> Verdict")

    d_lbls = [str(x) for x in (card.get("dialogue_labels") or []) if str(x).strip()]
    while len(d_lbls) < 4:
        d_lbls.extend(["1. Question", "2. Candidate Answer", "3. Follow-up Trap", "4. Final Takeaway"][len(d_lbls) : 4])
    if d_lbls[0].strip().lower() in ("interviewer", "interviewer:", "1. interviewer", "q"):
        d_lbls[0] = "1. QUESTION"
    if d_lbls[1].strip().lower() in ("candidate", "candidate:", "answer"):
        d_lbls[1] = "2. VISUAL ANSWER"
    lbl_q, lbl_a, lbl_fq, lbl_fa = (_esc(d_lbls[0]), _esc(d_lbls[1]), _esc(d_lbls[2]), _esc(d_lbls[3]))

    layout_mode = str(card.get("layout_mode") or "").lower().strip()
    if not layout_mode:
        if ans_mode in ("incident_trace", "process_flow"):
            layout_mode = "timeline_spine"
        elif ans_mode in ("custom_svg", "versus_matrix", "code_diff", "data_table", "metric_bars"):
            layout_mode = "stage_spotlight"
        else:
            layout_mode = "dialogue_bubbles"

    is_b0, is_b1, is_b2, is_b3 = beat_idx == 0, beat_idx == 1, beat_idx == 2, beat_idx >= 3
    dim_cls = lambda cur: "" if cur else " row-dim"
    act_cls = lambda cur: " is-active" if cur else ""
    int_g = str(card.get("int_gender") or "male").lower()
    cand_g = str(card.get("cand_gender") or "male").lower()

    def _wave_inline(speaking: bool, tone_cls: str = "wp-c") -> str:
        if not speaking:
            return ""
        return (
            f'<span class="wave-pill {tone_cls}"><span class="wbars"><span style="height:6px"></span>'
            f'<span style="height:13px"></span><span style="height:8px"></span>'
            f'<span style="height:12px"></span></span>SPEAKING</span>'
        )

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
                inner = f'<div class="why-box"><b>Selected {letters[c_idx]} ({_esc(opts[c_idx][:38])}):</b> {_esc(card.get("why_selected") or "")}</div>'
            return inner, f'<span class="ok-pill">&#10003; Option {letters[c_idx]}</span>'
        inner = render_center_widget_html(card, beat_idx, topic_hint=card.get("domain_label") or "", phase=b1_phase)
        if is_b1:
            return f'<div id="b1-live-host" style="display:contents;">{inner}</div>', '<span class="ok-pill">&#10003; Answer</span>'
        return inner, '<span class="ok-pill">&#10003; Answer</span>'

    # --- LAYOUT A: LIQUID CRYSTAL TIMELINE SPINE (Style 2 + Style 1 + Style 4) ---
    if layout_mode == "timeline_spine" and ans_mode != "mcq":
        ans_inner, ans_tag = _build_ans_inner()
        think_tag = '<span class="think-pill"><span class="tdots"><span></span><span></span><span></span></span>Thinking...</span>' if (is_b1 and show_thinking) else (
            _wave_inline(True, "wp-c") if is_b1 else ans_tag
        )
        n_q = (
            f'<div class="t-row{dim_cls(is_b0)}"{_anim_style(is_b0, anim_eased)}>'
            f'<div class="t-dot d-i"></div>'
            f'{_avatar_html("interviewer", is_b0, "Interviewer", gender=int_g, circular=True)}'
            f'<div class="glass-tile gt-i{act_cls(is_b0)}">'
            f'<div class="glint"></div>'
            f'<div class="b-head bh-i"><span>{lbl_q}</span><span>Interviewer</span></div>'
            f'<div class="msg{" big" if beat_idx == 0 else ""}">{q_txt}</div></div></div>'
        )
        _raw_hook0 = render_opening_hook_visual_html(card, phase=hook_phase, anim_eased=anim_eased, hook_exit=hook_exit) if beat_idx == 0 else ""
        open_hook_html = f'<div id="b0-hook-host" style="display:contents;">{_raw_hook0}</div>' if _raw_hook0 else ""
        bridge_html = _conn_bridge_html("SOLUTION FLOW", tether_p if is_b1 else 1.0) if beat_idx >= 1 else ""
        n_a = (
            f'<div class="t-row{dim_cls(is_b1)}"{_anim_style(is_b1, anim_eased, "spring_bounce")}>'
            f'<div class="t-dot d-c"></div>'
            f'<div class="glass-tile gt-c{act_cls(is_b1)}">'
            f'<div class="glint"></div>'
            f'<div class="hs-head"><div class="hs-l"><img class="mini-av" src="{_load_avatar_b64("candidate_female" if cand_g == "female" else "candidate")}"/><span class="hs-lbl">{lbl_a}</span></div>{think_tag}</div>'
            f'<div class="hs-body">{ans_inner}</div></div></div>'
        ) if beat_idx >= 1 else ""
        n_fq = (
            f'<div class="t-row{dim_cls(is_b2)}"{_anim_style(is_b2, anim_eased)}>'
            f'<div class="t-dot d-y"></div>'
            f'{_avatar_html("interviewer", is_b2, "Interviewer", gender=int_g, circular=True)}'
            f'<div class="glass-tile gt-fq{act_cls(is_b2)}">'
            f'<div class="glint"></div>'
            f'<div class="b-head bh-fq"><span>{lbl_fq}</span><span>Trap Check</span></div>'
            f'<div class="msg">{fq_txt}</div></div></div>'
        ) if beat_idx >= 2 else ""
        n_fa = (
            f'<div class="t-row"{_anim_style(is_b3, anim_eased, "spring_bounce")}>'
            f'<div class="t-dot d-v"></div>'
            f'<div class="glass-tile gt-fa is-active">'
            f'<div class="glint"></div>'
            f'<div class="b-head bh-fa"><span>{lbl_fa}</span>{_wave_inline(True, "wp-c")}</div>'
            f'<div class="msg">{fa_txt}</div></div>'
            f'{_avatar_html("candidate", False, "Candidate", gender=cand_g, circular=True)}'
            f'</div>'
        ) if beat_idx >= 3 else ""
        verdict_html = (
            f'<div class="verdict"{_anim_style(is_b3, anim_eased)}>'
            f'<div><div class="v-lbl">&#127919; Key Takeaway</div><div class="v-txt">{verdict}</div></div>'
            f'<div class="v-badge">SAVE REEL</div></div>'
        ) if beat_idx >= 3 else ""
        stage_body = f'<div class="timeline">{n_q}{open_hook_html}{bridge_html}{n_a}{n_fq}{n_fa}</div>{verdict_html}'

    # --- LAYOUT B: HERO STAGE SPOTLIGHT (Architecture SVG / Diff / Matrix / Table / Benchmark) ---
    elif layout_mode == "stage_spotlight" and ans_mode != "mcq":
        if beat_idx == 0:
            _raw_hook_b = render_opening_hook_visual_html(card, phase=hook_phase, anim_eased=anim_eased, hook_exit=hook_exit)
            open_hook_html = f'<div id="b0-hook-host" style="display:contents;">{_raw_hook_b}</div>'
            stage_body = (
                f'<div class="row-l"{_anim_style(True, anim_eased)}>'
                f'{_avatar_html("interviewer", True, "Interviewer", gender=int_g)}'
                f'<div class="glass-tile gt-i is-active"><div class="glint"></div>'
                f'<div class="b-head bh-i"><span>{lbl_q}</span><span>Interviewer</span></div>'
                f'<div class="msg big">{q_txt}</div></div></div>'
                f'{open_hook_html}'
            )
        else:
            q_strip = (
                f'<div class="stage-q row-dim">'
                f'<div class="sq-l"><span class="sq-tag">{lbl_q}</span><span class="sq-txt">{q_txt}</span></div>'
                f'</div>'
            )
            bridge_html = _conn_bridge_html("VISUAL BREAKDOWN", tether_p if is_b1 else 1.0)
            ans_inner, ans_tag = _build_ans_inner()
            think_tag = '<span class="think-pill"><span class="tdots"><span></span><span></span><span></span></span>Thinking...</span>' if (is_b1 and show_thinking) else (
                _wave_inline(True, "wp-c") if is_b1 else ans_tag
            )
            hero_stage = (
                f'<div class="hero-stage gt-c{dim_cls(is_b1)}{act_cls(is_b1)}"{_anim_style(is_b1, anim_eased, "spring_bounce")}>'
                f'<div class="glint"></div>'
                f'<div class="hs-head"><div class="hs-l">{_avatar_html("candidate", False, "Candidate", gender=cand_g)}<span class="hs-lbl">{lbl_a}</span></div>{think_tag}</div>'
                f'<div class="hs-body">{ans_inner}</div>'
                f'</div>'
            )
            row_fq = (
                f'<div class="row-l{dim_cls(is_b2)}"{_anim_style(is_b2, anim_eased)}>'
                f'{_avatar_html("interviewer", is_b2, "Interviewer", gender=int_g)}'
                f'<div class="glass-tile gt-fq{act_cls(is_b2)}"><div class="glint"></div>'
                f'<div class="b-head bh-fq"><span>{lbl_fq}</span><span>Trap Check</span></div>'
                f'<div class="msg">{fq_txt}</div></div></div>'
            ) if beat_idx >= 2 else ""
            row_fa = (
                f'<div class="row-r"{_anim_style(is_b3, anim_eased, "spring_bounce")}>'
                f'{_avatar_html("candidate", True, "Candidate", gender=cand_g)}'
                f'<div class="glass-tile gt-fa is-active"><div class="glint"></div>'
                f'<div class="b-head bh-fa"><span>{lbl_fa}</span><span>Verdict</span></div>'
                f'<div class="msg">{fa_txt}</div></div></div>'
            ) if beat_idx >= 3 else ""
            verdict_html = (
                f'<div class="verdict"{_anim_style(is_b3, anim_eased)}>'
                f'<div><div class="v-lbl">&#127919; Key Takeaway</div><div class="v-txt">{verdict}</div></div>'
                f'<div class="v-badge">SAVE REEL</div></div>'
            ) if beat_idx >= 3 else ""
            stage_body = f"{q_strip}{bridge_html}{hero_stage}{row_fq}{row_fa}{verdict_html}"

    # --- LAYOUT C: CRYSTAL LEFT / RIGHT ALTERNATING DIALOGUE (MCQ / Theory / Code) ---
    else:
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
            f'<div class="glass-tile gt-i{act_cls(is_b0)}"><div class="glint"></div>'
            f'<div class="b-head bh-i"><span>{lbl_q}</span><span>{q_sub_hdr}</span></div>'
            f'<div class="{q_msg_cls}">{q_txt}</div>{q_extra}</div></div>'
        )
        _raw_hook_c = render_opening_hook_visual_html(card, phase=hook_phase, anim_eased=anim_eased, hook_exit=hook_exit) if (beat_idx == 0 and ans_mode != "mcq") else ""
        open_hook_html = f'<div id="b0-hook-host" style="display:contents;">{_raw_hook_c}</div>' if _raw_hook_c else ""
        bridge_html = _conn_bridge_html("VERIFIED ANSWER" if ans_mode == "mcq" else "CANDIDATE BREAKDOWN", tether_p if is_b1 else 1.0) if beat_idx >= 1 else ""
        row_a = ""
        if beat_idx >= 1:
            ans_inner, ans_tag = _build_ans_inner()
            think_tag = '<span class="think-pill"><span class="tdots"><span></span><span></span><span></span></span>Thinking...</span>' if (is_b1 and show_thinking) else ans_tag
            row_a = (
                f'<div class="row-r{dim_cls(is_b1)}"{_anim_style(is_b1, anim_eased, "spring_bounce")}>'
                f'{_avatar_html("candidate", is_b1, "Candidate", gender=cand_g)}'
                f'<div class="glass-tile gt-c{act_cls(is_b1)}"><div class="glint"></div>'
                f'<div class="b-head bh-c"><span>{lbl_a}</span>{think_tag}</div>'
                f'{ans_inner}</div></div>'
            )
        row_fq = (
            f'<div class="row-l{dim_cls(is_b2)}"{_anim_style(is_b2, anim_eased)}>'
            f'{_avatar_html("interviewer", is_b2, "Interviewer", gender=int_g)}'
            f'<div class="glass-tile gt-fq{act_cls(is_b2)}"><div class="glint"></div>'
            f'<div class="b-head bh-fq"><span>{lbl_fq}</span><span>Trap Check</span></div>'
            f'<div class="msg">{fq_txt}</div></div></div>'
        ) if beat_idx >= 2 else ""
        row_fa = (
            f'<div class="row-r"{_anim_style(is_b3, anim_eased, "spring_bounce")}>'
            f'{_avatar_html("candidate", True, "Candidate", gender=cand_g)}'
            f'<div class="glass-tile gt-fa is-active"><div class="glint"></div>'
            f'<div class="b-head bh-fa"><span>{lbl_fa}</span><span>Verdict</span></div>'
            f'<div class="msg">{fa_txt}</div></div></div>'
        ) if beat_idx >= 3 else ""
        verdict_html = (
            f'<div class="verdict"{_anim_style(is_b3, anim_eased)}>'
            f'<div><div class="v-lbl">&#127919; Key Takeaway &amp; Memory Hook</div><div class="v-txt">{verdict}</div></div>'
            f'<div class="v-badge">SAVE REEL</div></div>'
        ) if beat_idx >= 3 else ""
        stage_body = f"{row_q}{open_hook_html}{bridge_html}{row_a}{row_fq}{row_fa}{verdict_html}"

    hook_pill_html = f'<span class="phook">&#128293; {hook_badge}</span>' if hook_badge else ""
    c_style = str(caption_style or DEFAULT_CAPTION_STYLE).lower().strip()
    eff_hide_subs = bool(hide_subs or c_style == "off")
    kara_block = "" if eff_hide_subs else f'<div class="kara"><div class="kpill ks-{c_style}" id="kara"></div></div>'
    geo = get_platform_poster_geometry(w, h, platform_safe_zone=platform_safe_zone, hide_subs=eff_hide_subs)
    pad_css = geo["pad_css"]
    sz_init = geo["scale_init"]
    kara_h = max(88, int(geo["kara_h"] or 104))

    _glass_sets = [
        {
            "amb": "radial-gradient(circle at 18% 20%, rgba(42,102,162,0.14), transparent 52%), radial-gradient(circle at 82% 76%, rgba(36,124,96,0.12), transparent 52%)",
            "i_bg": "linear-gradient(145deg, rgba(32,96,154,0.26), rgba(14,26,42,0.70))",
            "i_bd": "rgba(92,168,224,0.42)",
            "i_hdr": "#9CC7E6",
            "i_txt": "#DCE8F5",
            "c_bg": "linear-gradient(145deg, rgba(24,112,86,0.25), rgba(13,28,24,0.70))",
            "c_bd": "rgba(74,182,142,0.42)",
            "c_hdr": "#95D4BC",
            "c_txt": "#DAF0E6",
            "fq_bg": "linear-gradient(145deg, rgba(152,98,24,0.25), rgba(32,22,13,0.70))",
            "fq_bd": "rgba(214,154,68,0.42)",
            "fq_hdr": "#DEC288",
            "fq_txt": "#EFE5D2",
            "fa_bg": "linear-gradient(145deg, rgba(96,62,168,0.26), rgba(24,18,40,0.70))",
            "fa_bd": "rgba(154,124,228,0.44)",
            "fa_hdr": "#C0B2E8",
            "fa_txt": "#E4DEF2",
            "v_bg": "linear-gradient(95deg, rgba(26,76,116,0.32), rgba(22,86,70,0.28))",
            "v_txt": "#DCE8F5",
        },
        {
            "amb": "radial-gradient(circle at 80% 18%, rgba(112,68,176,0.13), transparent 52%), radial-gradient(circle at 20% 80%, rgba(34,116,128,0.12), transparent 52%)",
            "i_bg": "linear-gradient(145deg, rgba(64,82,172,0.26), rgba(17,22,42,0.70))",
            "i_bd": "rgba(122,146,232,0.42)",
            "i_hdr": "#B0C0F0",
            "i_txt": "#DEE6F7",
            "c_bg": "linear-gradient(145deg, rgba(22,108,118,0.26), rgba(13,27,31,0.70))",
            "c_bd": "rgba(72,178,192,0.42)",
            "c_hdr": "#94D4DC",
            "c_txt": "#D8EFF0",
            "fq_bg": "linear-gradient(145deg, rgba(162,64,88,0.25), rgba(34,16,22,0.70))",
            "fq_bd": "rgba(218,112,138,0.42)",
            "fq_hdr": "#E4AAB8",
            "fq_txt": "#F2DEE4",
            "fa_bg": "linear-gradient(145deg, rgba(36,114,76,0.25), rgba(14,29,21,0.70))",
            "fa_bd": "rgba(86,184,132,0.42)",
            "fa_hdr": "#9CD6B8",
            "fa_txt": "#DCF0E2",
            "v_bg": "linear-gradient(95deg, rgba(58,76,148,0.30), rgba(24,92,102,0.28))",
            "v_txt": "#DEE6F7",
        },
        {
            "amb": "radial-gradient(circle at 22% 24%, rgba(36,122,136,0.14), transparent 52%), radial-gradient(circle at 78% 74%, rgba(148,92,34,0.12), transparent 52%)",
            "i_bg": "linear-gradient(145deg, rgba(24,104,132,0.26), rgba(13,26,34,0.70))",
            "i_bd": "rgba(82,174,206,0.42)",
            "i_hdr": "#9ACDE0",
            "i_txt": "#D9EDF4",
            "c_bg": "linear-gradient(145deg, rgba(38,112,72,0.25), rgba(15,28,21,0.70))",
            "c_bd": "rgba(88,182,126,0.42)",
            "c_hdr": "#9FD6B4",
            "c_txt": "#DCF0E0",
            "fq_bg": "linear-gradient(145deg, rgba(132,74,158,0.25), rgba(28,18,35,0.70))",
            "fq_bd": "rgba(182,124,212,0.42)",
            "fq_hdr": "#CEB0E2",
            "fq_txt": "#E8DEF2",
            "fa_bg": "linear-gradient(145deg, rgba(156,104,34,0.25), rgba(32,23,14,0.70))",
            "fa_bd": "rgba(212,158,78,0.42)",
            "fa_hdr": "#DEC494",
            "fa_txt": "#F0E4CE",
            "v_bg": "linear-gradient(95deg, rgba(24,88,108,0.32), rgba(44,96,68,0.28))",
            "v_txt": "#D9EDF4",
        },
        {
            "amb": "radial-gradient(circle at 76% 22%, rgba(44,104,158,0.14), transparent 52%), radial-gradient(circle at 24% 78%, rgba(164,84,66,0.12), transparent 52%)",
            "i_bg": "linear-gradient(145deg, rgba(34,88,144,0.26), rgba(15,24,38,0.70))",
            "i_bd": "rgba(96,158,218,0.42)",
            "i_hdr": "#A4CBEB",
            "i_txt": "#DDE7F2",
            "c_bg": "linear-gradient(145deg, rgba(24,116,96,0.25), rgba(13,29,26,0.70))",
            "c_bd": "rgba(74,186,158,0.42)",
            "c_hdr": "#94D9C6",
            "c_txt": "#D8EFE7",
            "fq_bg": "linear-gradient(145deg, rgba(164,84,66,0.25), rgba(34,19,16,0.70))",
            "fq_bd": "rgba(222,128,108,0.42)",
            "fq_hdr": "#E8B8AC",
            "fq_txt": "#F2E0DA",
            "fa_bg": "linear-gradient(145deg, rgba(84,76,174,0.26), rgba(20,19,40,0.70))",
            "fa_bd": "rgba(142,136,228,0.44)",
            "fa_hdr": "#B8B4EE",
            "fa_txt": "#E2E0F5",
            "v_bg": "linear-gradient(95deg, rgba(28,84,126,0.32), rgba(84,76,154,0.28))",
            "v_txt": "#DDE7F2",
        },
    ]
    _gp_idx = card.get("_glass_palette_idx")
    if _gp_idx is not None:
        _gp = _glass_sets[int(_gp_idx) % len(_glass_sets)]
    else:
        _gp = _glass_sets[sum(ord(c) for c in f"{domain_lbl}:{q_txt[:36]}") % len(_glass_sets)]

    return f"""<!DOCTYPE html>
<html style="--sz:{sz_init};"><head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0;font-weight:400}}
b,strong{{font-weight:400;color:#DCE2EC}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;font-family:'Arial','Roboto','Segoe UI',sans-serif;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;background:#0C0F16;color:#D2D9E3}}
.poster{{width:{w}px;height:{h}px;padding:{pad_css};display:flex;flex-direction:column;gap:12px;overflow:hidden;background:#0C0F16;background-image:{_gp['amb']};position:relative}}
.hdr{{display:flex;justify-content:space-between;align-items:center;padding-bottom:12px;border-bottom:1px solid rgba(148,163,184,0.20);flex-shrink:0}}
.bl{{display:flex;align-items:center;gap:14px}}
.at{{width:52px;height:52px;border-radius:14px;background:#151B26;border:1px solid rgba(148,163,184,0.28);color:{acc};font-size:30px;font-weight:400;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.btitle{{font-size:35px;font-weight:400;color:#DCE2EC;line-height:1.05}}.btitle span{{color:{acc}}}
.bsub{{font-size:20.5px;font-weight:400;color:#9AA9BF;margin-top:4px}}
.hr{{text-align:right}}
.tt{{font-size:33px;font-weight:400;color:#DCE2EC;line-height:1.05}}
.ts{{font-size:19.5px;font-weight:400;color:#9AA9BF;margin-top:4px}}
.pills{{display:flex;align-items:center;gap:10px;flex-wrap:wrap;flex-shrink:0}}
.p1{{background:#13202E;border:1px solid #2E5878;color:#B8CEE0;font-size:19px;font-weight:400;padding:5px 17px;border-radius:999px}}
.p2{{background:#161B24;border:1px solid rgba(148,163,184,0.22);color:#B8C4D4;font-size:19px;font-weight:400;padding:5px 17px;border-radius:999px}}
.p3{{background:#12231E;border:1px solid #2A5E4D;color:#B0D4C6;font-size:19px;font-weight:400;padding:5px 17px;border-radius:999px}}
.phook{{background:#21151B;border:1px solid #693542;color:#D6B2BA;font-size:19px;font-weight:400;padding:5px 16px;border-radius:999px}}

/* Center-Origin Growing Dialogue Area (Matte Layered Charcoal — Soft Clear Readability, Zero Bold/Glare) */
.chat{{display:flex;flex-direction:column;gap:14px;flex:1;min-height:0;justify-content:center;overflow-y:auto;scrollbar-width:none;padding:2px 0}}
.chat::-webkit-scrollbar{{display:none}}
.row-l{{display:flex;align-items:flex-start;gap:16px;padding-right:28px}}
.row-r{{display:flex;align-items:flex-start;gap:14px;flex-direction:row-reverse;padding-left:16px;padding-right:6px}}
.row-l + .row-r,.row-r + .row-l,.stage-q + .hero-stage,.hero-stage + .row-l{{margin-top:4px}}
.row-dim{{opacity:0.90}}

.av-col{{display:flex;flex-direction:column;align-items:center;gap:6px;flex-shrink:0;width:124px;max-width:124px;overflow:visible}}
.av-ring{{width:98px;height:98px;border-radius:22px;overflow:hidden;background:#161B24;padding:2px}}
.av-ring.av-circle{{width:86px;height:86px;border-radius:50%}}
.av-ring img{{width:100%;height:100%;object-fit:cover;border-radius:18px;display:block}}
.av-ring.av-circle img{{border-radius:50%}}
.mini-av{{width:52px;height:52px;border-radius:50%;border:1.5px solid #3C7A65;object-fit:cover;flex-shrink:0}}
.av-int{{border:1.5px solid #355870}}
.av-cand{{border:1.5px solid #2E5C4E}}
.av-int.spk{{border:2px solid #5D9EC4}}
.av-cand.spk{{border:2px solid #52A889}}
.av-lbl{{font-size:19.5px;font-weight:400;padding:4px 10px;border-radius:999px;background:#161B24;border:1px solid rgba(148,163,184,0.22);color:#B8C4D4}}
.lbl-i,.lbl-c{{color:#B8C4D4}}

.wave-pill{{display:inline-flex;align-items:center;gap:5px;padding:3.5px 9px;border-radius:999px;font-size:16.5px;font-weight:400;letter-spacing:.2px;white-space:nowrap;max-width:124px;color:#C8D3E0}}
.wp-c{{background:#12231E;border:1px solid #3A7A64;color:#BDD9CE}}
.wp-i{{background:#13202E;border:1px solid #3C6E91;color:#BFD3E3}}
.wbars{{display:inline-flex;align-items:center;gap:2.5px;height:13px}}
.wbars span{{width:3px;border-radius:2px;background:currentColor;display:block}}
.ok-pill{{font-size:19.5px;font-weight:400;color:#8AC4AD}}

/* Auto-Colored Transparent Frosted Glass Tiles (Distinct Per Beat + Adaptive Tinted Text, Zero Glare) */
.glass-tile,.hero-stage{{
  flex:1;border-radius:20px;padding:12px 18px;position:relative;min-width:0;max-width:100%;overflow:hidden;box-sizing:border-box;
  background:rgba(20,27,38,0.68);
  border:1px solid rgba(148,163,184,0.26);
  box-shadow:inset 0 1px 0 rgba(255,255,255,0.12);
  display:flex;flex-direction:column;gap:8px;
}}
.hero-stage{{flex:0 0 auto;}}
.gt-i{{background:{_gp['i_bg']};border-color:{_gp['i_bd']};color:{_gp['i_txt']}}}
.gt-c{{background:{_gp['c_bg']};border-color:{_gp['c_bd']};color:{_gp['c_txt']}}}
.gt-fq{{background:{_gp['fq_bg']};border-color:{_gp['fq_bd']};color:{_gp['fq_txt']}}}
.gt-fa{{background:{_gp['fa_bg']};border-color:{_gp['fa_bd']};color:{_gp['fa_txt']}}}
.gt-i .msg,.stage-q .sq-txt{{color:{_gp['i_txt']}}}
.gt-c .msg,.gt-c .pt,.gt-c .opt,.gt-c .why-box,.gt-c .fd,.gt-c .mnode{{color:{_gp['c_txt']}}}
.gt-fq .msg{{color:{_gp['fq_txt']}}}
.gt-fa .msg{{color:{_gp['fa_txt']}}}
.is-active{{
  box-shadow:inset 0 1px 0 rgba(255,255,255,0.18),0 8px 24px rgba(0,0,0,0.32);
  border-width:1.5px;
}}
.glint{{display:none !important}}

.b-head{{display:flex;justify-content:space-between;align-items:center;font-size:19.5px;font-weight:400;text-transform:uppercase;letter-spacing:.4px;gap:8px;color:#9AA9BF}}
.bh-i{{color:{_gp['i_hdr']}}}.bh-fq{{color:{_gp['fq_hdr']}}}.bh-c{{color:{_gp['c_hdr']}}}.bh-fa{{color:{_gp['fa_hdr']}}}
.msg{{font-size:32px;font-weight:400;color:#D2D9E3;line-height:1.34;min-width:0;overflow-wrap:anywhere;word-break:break-word}}
.msg.big{{font-size:34px;line-height:1.33}}

/* Timeline Spine Layout */
.timeline{{display:flex;flex-direction:column;gap:14px;position:relative;padding-left:28px}}
.timeline::before{{content:'';position:absolute;left:9px;top:40px;bottom:48px;width:2px;background:linear-gradient(180deg,#3C6E91,#3A7A64,#7D6D3A,#615387);opacity:0.75}}
.t-row{{position:relative;display:flex;align-items:flex-start;gap:14px;padding-right:6px}}
.t-dot{{position:absolute;left:-26px;top:30px;width:14px;height:14px;border-radius:50%;background:#0D1016;border:2.5px solid #4D88AD}}
.t-dot.d-c{{border-color:#458C72}}.t-dot.d-y{{border-color:#9E8947}}.t-dot.d-v{{border-color:#7867A3}}

/* MCQ & Theory & Flow & Simple Code — Clean Regular Weight */
.mcq{{display:flex;flex-direction:column;gap:9px}}
.opt{{background:#19202B;border:1px solid rgba(148,163,184,0.20);border-radius:12px;padding:11px 16px;font-size:29px;font-weight:400;display:flex;align-items:center;justify-content:space-between;gap:12px;color:#D2D9E3;min-width:0;overflow:hidden;overflow-wrap:anywhere;word-break:break-word}}
.opt-l{{display:flex;align-items:center;gap:13px;min-width:0;flex:1}}
.opt-l span{{min-width:0;overflow-wrap:anywhere;word-break:break-word}}
.key{{width:42px;height:42px;border-radius:9px;background:#222B3A;color:#C8D3E0;font-weight:400;font-size:22px;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.opt.win{{background:#13231E;border:1.5px solid #3A7A64;color:#DCE4EA;font-weight:400}}
.opt.win .key{{background:#245947;color:#DCE4EA}}
.win-pill{{background:#245947;color:#D2E6DE;font-size:18.5px;font-weight:400;padding:4px 12px;border-radius:999px;flex-shrink:0}}
.why-box{{background:#13211D;border-left:3px solid #3A7A64;border-radius:10px;padding:11px 16px;font-size:27px;font-weight:400;color:#D2D9E3;line-height:1.35;min-width:0;overflow:hidden;overflow-wrap:anywhere;word-break:break-word}}
.why-box b{{font-weight:400;color:#8AC4AD}}
.cd-box{{margin-top:8px;background:#19202B;border:1px solid #6E5B2E;border-radius:12px;padding:11px 15px;display:flex;flex-direction:column;gap:7px}}
.cd-top{{display:flex;justify-content:space-between;align-items:center;font-size:18.5px;font-weight:400;color:#C7B882}}
.cd-num{{background:#735F2E;color:#E5DEC8;padding:3px 12px;border-radius:999px;font-size:18.5px;font-weight:400}}
.cd-track{{height:12px;border-radius:999px;background:#222B3A;overflow:hidden}}
.cd-fill{{height:100%;border-radius:999px;background:linear-gradient(90deg,#3F8F73,#B3974D)}}

.pts{{display:flex;flex-direction:column;gap:8px}}
.pt{{background:#19202B;border-left:3px solid #3C6E91;border-radius:10px;padding:10px 15px;font-size:28.5px;font-weight:400;color:#D2D9E3;line-height:1.34;min-width:0;overflow:hidden;overflow-wrap:anywhere;word-break:break-word}}
.pt b{{font-weight:400;color:#9AC2DC}}
.mem{{background:#121E1A;border:1px solid #2A5B4B;border-radius:12px;padding:10px 14px;display:flex;flex-direction:column;gap:8px}}
.mem-t{{font-size:18.5px;font-weight:400;color:#8AC4AD}}
.mem-g{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:9px}}
.mnode{{background:#18202B;border:1px solid #295245;border-radius:10px;padding:9px 12px;font-size:22px;font-weight:400;color:#D2D9E3;line-height:1.3;overflow-wrap:anywhere}}
.mnode b{{display:block;color:#8AC4AD;font-size:22.5px;font-weight:400;margin-bottom:3px}}

.flow{{background:#10141C;border:1px solid rgba(148,163,184,0.20);border-radius:14px;padding:12px}}
.frow{{display:flex;align-items:stretch;gap:8px}}
.fbox{{flex:1;background:#151F2B;border:1px solid #355D7A;border-radius:12px;padding:11px 10px;text-align:center;min-width:0;overflow:hidden;overflow-wrap:anywhere;word-break:break-word}}
.fbox.ok{{background:#13221D;border-color:#2E6150}}.fbox.warn{{background:#21151B;border-color:#693542}}
.ft{{font-size:24px;font-weight:400;color:#B8CEE0;margin-bottom:4px;overflow-wrap:anywhere;word-break:break-word}}.fbox.ok .ft{{color:#9CC8B7}}.fbox.warn .ft{{color:#D4A5AE}}
.fd{{font-size:22px;font-weight:400;color:#D2D9E3;line-height:1.3;overflow-wrap:anywhere;word-break:break-word}}
.farr{{font-size:28px;font-weight:400;color:#9FB0C7;flex-shrink:0;display:flex;align-items:center}}

.code-w{{background:#10141C;border:1px solid rgba(148,163,184,0.22);border-radius:14px;overflow:hidden}}
.cw-bar{{background:#181F2C;padding:9px 16px;font-family:'Consolas',monospace;font-size:18.5px;font-weight:400;color:#9AA9BF;display:flex;justify-content:space-between;border-bottom:1px solid rgba(148,163,184,0.16)}}
.cw-pre{{padding:13px 17px;font-family:'Consolas','Courier New',monospace;font-size:24.5px;line-height:1.45;font-weight:400;color:#D2D9E3;white-space:pre-wrap;overflow-wrap:anywhere}}
.kw{{color:#D198A4;font-weight:400}}.fn{{color:#AEA8D6;font-weight:400}}.st{{color:#8EB9D4}}.nm{{color:#8AAED6}}.cm{{color:#8C9BAE}}

.think-pill{{display:inline-flex;align-items:center;gap:5px;background:#12231E;border:1px solid #2E6150;color:#BDD9CE;font-size:18.5px;font-weight:400;padding:4px 12px;border-radius:999px}}
.tdots span{{display:inline-block;width:6px;height:6px;border-radius:50%;background:#52A889;margin-right:2px}}

.verdict{{background:{_gp['v_bg']};border:1px solid {_gp['i_bd']};box-shadow:inset 0 1px 0 rgba(255,255,255,0.12);border-radius:18px;padding:12px 18px;display:flex;justify-content:space-between;align-items:center;gap:14px;color:{_gp['v_txt']};flex-shrink:0;overflow:hidden;max-width:100%;box-sizing:border-box}}
.verdict>div:first-child{{min-width:0;flex:1}}
.v-lbl{{font-size:19.5px;font-weight:400;color:#9AA9BF;text-transform:uppercase;letter-spacing:.4px;margin-bottom:3px}}
.v-txt{{font-size:31px;font-weight:400;color:{_gp['v_txt']};line-height:1.3;min-width:0;overflow-wrap:anywhere;word-break:break-word}}
.v-badge{{background:rgba(255,255,255,0.06);border:1px solid {acc};color:#C8D7E6;font-size:19.5px;font-weight:400;padding:9px 18px;border-radius:12px;flex-shrink:0}}

/* OPEN Bottom Subtitles — Soft Matte Luminance, Zero Bold, Zero Glare */
.kara{{height:{kara_h}px;min-height:{kara_h}px;max-height:{kara_h}px;display:flex;justify-content:center;align-items:center;overflow:hidden;flex-shrink:0}}
.kpill{{max-width:96%;max-height:{max(96, kara_h - 2)}px;overflow:hidden;padding:4px 14px;background:transparent;border:none;color:#D2D9E3;font-size:33px;line-height:1.24;font-weight:400;text-align:center;text-shadow:0 2px 8px rgba(0,0,0,0.75)}}
.kpill.ks-clean_minimal{{font-size:32px;font-weight:400}}
.kpill.ks-static_bottom{{font-size:30px;font-weight:400}}
.kpill:empty{{display:none}}
.khi{{color:#DEC078;font-weight:400;text-decoration:underline;text-underline-offset:6px}}
.khi-min{{color:#84BAD9;font-weight:400}}
{CAPTION_FOCUS_CSS}

.stage-q{{background:{_gp['i_bg']};border:1px solid {_gp['i_bd']};box-shadow:inset 0 1px 0 rgba(255,255,255,0.12);border-radius:16px;padding:11px 18px;flex-shrink:0;overflow:hidden;max-width:100%;box-sizing:border-box}}
.sq-l{{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;min-width:0}}
.sq-tag{{background:#162433;border:1px solid #355D7A;color:#B8CEE0;font-size:19.5px;font-weight:400;padding:4px 12px;border-radius:999px;flex-shrink:0;text-transform:uppercase}}
.sq-txt{{font-size:31px;font-weight:400;color:{_gp['i_txt']};line-height:1.32;min-width:0;overflow-wrap:anywhere;word-break:break-word}}
.hs-head{{display:flex;justify-content:space-between;align-items:center;gap:12px}}
.hs-l{{display:flex;align-items:center;gap:12px}}
.hs-l .av-col{{flex-direction:row;width:auto;max-width:none;gap:10px}}
.hs-l .av-ring{{width:64px;height:64px;border-radius:16px}}
.hs-lbl{{font-size:19.5px;font-weight:400;color:#9AA9BF;text-transform:uppercase;letter-spacing:.4px}}
.hs-body{{display:flex;flex-direction:column;gap:9px}}
{WIDGET_CSS}
</style></head>
<body>
<div class="poster">
  <div class="hdr">
    <div class="bl"><div class="at">@</div><div><div class="btitle">{brand_a}<span>{brand_b}</span></div><div class="bsub">Live 1-on-1 Mock Interview</div></div></div>
    <div class="hr"><div class="tt">Interview Dialogue</div><div class="ts">{hdr_sub}</div></div>
  </div>
  <div class="pills"><span class="p1">{round_lbl}</span><span class="p2">{domain_lbl}</span><span class="p3">{mode_badge}</span>{hook_pill_html}</div>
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
  window.__setHookHtml = function(htmlStr){{
    var el = document.getElementById('b0-hook-host');
    if(el) el.innerHTML = htmlStr || '';
  }};
  window.__setB1Html = function(htmlStr){{
    var el = document.getElementById('b1-live-host');
    if(el) el.innerHTML = htmlStr || '';
  }};
  window.__setWaveBars = function(ph){{
    var bars = document.querySelectorAll('.wbars span');
    for(var i = 0; i < bars.length; i++){{
      var h = 5 + Math.round(9 * Math.abs(Math.sin(ph * 16.0 + i * 1.35)));
      bars[i].style.height = h + 'px';
    }}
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
    res_scale: float = 1.0,
    frame_ext: str = "png",
    platform_safe_zone: str = "instagram_reels",
    caption_style: str = DEFAULT_CAPTION_STYLE,
) -> Path:
    """Renders crisp Crystal Glass Mock Interview frames synced to audio & user export resolution."""
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    w, h = spec["width"], spec["height"]
    eff_scale = max(1.0, float(res_scale or 1.0))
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
    c_style = str(caption_style or vd.get("caption_style") or DEFAULT_CAPTION_STYLE).lower().strip()
    hide_subs = bool(vd.get("_hide_internal_subs", False) or c_style == "off")
    nar_words = [w_s for w_s in str(scene.get("narration") or "").split() if w_s]
    spk_role = str(scene.get("speaker_role") or ("interviewer" if beat_idx in (0, 2) else "candidate"))
    d_lbls = [str(x).strip() for x in (card.get("dialogue_labels") or []) if str(x).strip()]
    ctx_lbl = d_lbls[beat_idx] if beat_idx < len(d_lbls) else str(card.get("mode_badge") or card.get("domain_label") or "")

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

                if scene_idx == 1:
                    raw_html = _build_mock_interview_4k_html(card, w, h, beat_idx=3, anim_eased=1.0, show_thinking=False, hide_subs=True, platform_safe_zone=platform_safe_zone, caption_style=c_style)
                    pg.set_content(raw_html, wait_until="domcontentloaded", timeout=45000)
                    pg.screenshot(path=str(LATEST_4K_MOCK_PNG), type="png")

                sc_start = float(scene.get("start_time", 0.0))
                words_ts = list(scene_words or [])
                cache_frames: Dict[str, Path] = {}
                last_entrance_key = ""
                last_hook_step = -999
                last_b1_step = -999
                last_wave_step = -999
                last_kara_key = ""
                b1_mode = str(card.get("answer_mode") or "theory").lower().strip()
                has_live_b1 = (beat_idx == 1 and b1_mode in ("custom_svg", "process_flow", "incident_trace", "theory", "versus_matrix", "data_table"))
                n_hook_steps = max(28, min(96, int(round(duration * 10)))) if beat_idx == 0 else 1
                n_b1_steps = max(36, min(110, int(round(duration * 10)))) if has_live_b1 else 1
                w_idx_ptr = 0

                for f in range(total_frames):
                    lin_p = f / max(1, total_frames - 1)
                    el_t = lin_p * duration
                    cur_t = sc_start + el_t
                    while w_idx_ptr + 1 < len(words_ts) and float(words_ts[w_idx_ptr + 1].get("start", 0.0)) <= cur_t:
                        w_idx_ptr += 1
                    wb = compute_synced_visual_progress(lin_p, cur_t, words_ts, tone=tone)
                    out_file = out_dir / f"frame_{f:04d}.{ext}"

                    anim_dur = 0.42 if beat_idx in (1, 3) else 0.28
                    anim_raw = min(1.0, el_t / anim_dur)
                    anim_eased = 1.0 - (1.0 - anim_raw) ** 3
                    anim_step = 10 if anim_raw >= 0.99 else min(9, max(0, int(round(anim_eased * 10))))
                    show_thinking = (beat_idx == 1 and el_t <= 0.40)
                    hook_step = min(n_hook_steps, int(lin_p * n_hook_steps)) if beat_idx == 0 else -1
                    b1_step = min(n_b1_steps, int(lin_p * n_b1_steps)) if has_live_b1 else -1
                    wave_step = int(el_t * 6)
                    hook_exit_raw = (
                        max(0.0, min(1.0, (el_t - max(0.8, duration - 0.36)) / 0.36))
                        if (beat_idx == 0 and duration > 1.2)
                        else 0.0
                    )
                    hook_exit_step = int(round(hook_exit_raw * 6))
                    tether_step = 6 if (beat_idx != 1 or el_t >= 0.40) else min(6, max(0, int(round((el_t / 0.40) * 6))))
                    cd_step = -1
                    if beat_idx == 0 and b1_mode == "mcq":
                        rem_t = max(0.0, duration - el_t)
                        if el_t >= max(1.2, duration - 2.35):
                            cd_step = 3 if rem_t <= 0.35 else (2 if rem_t <= 1.0 else (1 if rem_t <= 1.65 else 0))

                    entrance_key = f"{anim_step}:{int(show_thinking)}:{cd_step}:{hook_exit_step}:{tether_step}"

                    if hide_subs or not nar_words:
                        kara_html = ""
                        word_key = "STATIC"
                    else:
                        if len(words_ts) >= max(3, int(len(nar_words) * 0.45)):
                            hi = min(len(nar_words) - 1, max(0, int(round((w_idx_ptr / max(1, len(words_ts) - 1)) * (len(nar_words) - 1)))))
                        else:
                            hi = min(len(nar_words) - 1, max(0, int(wb * len(nar_words))))
                        kara_html, word_key = build_caption_html(
                            nar_words,
                            hi,
                            caption_style=c_style,
                            speaker_role=spk_role,
                            context_label=ctx_lbl,
                        )
                    state_key = f"{entrance_key}:{hook_step}:{b1_step}:{wave_step}:{word_key}"

                    if state_key in cache_frames and cache_frames[state_key].exists():
                        try:
                            os.link(cache_frames[state_key], out_file)
                        except Exception:
                            shutil.copyfile(cache_frames[state_key], out_file)
                        continue

                    e_val = 1.0 if anim_step == 10 else (anim_step / 10.0)
                    h_phase = (hook_step / max(1, n_hook_steps)) if hook_step >= 0 else 0.62
                    b1_ph = (b1_step / max(1, n_b1_steps)) if b1_step >= 0 else (1.0 if beat_idx >= 2 else 0.65)
                    ex_val = hook_exit_step / 6.0

                    if entrance_key != last_entrance_key:
                        html_doc = _build_mock_interview_4k_html(
                            card, w, h, beat_idx=beat_idx, anim_eased=e_val, show_thinking=show_thinking, hide_subs=hide_subs, platform_safe_zone=platform_safe_zone, mcq_countdown_step=cd_step, caption_style=c_style, hook_phase=h_phase, hook_exit=ex_val, tether_p=tether_step / 6.0, b1_phase=b1_ph
                        )
                        pg.set_content(html_doc, wait_until="domcontentloaded", timeout=45000)
                        last_entrance_key = entrance_key
                        last_hook_step = hook_step
                        last_b1_step = b1_step
                        last_kara_key = ""
                        if not hide_subs:
                            pg.evaluate(
                                "(args) => new Promise((res) => { if (window.__setKaraoke) window.__setKaraoke(args[0]); if (window.__setWaveBars) window.__setWaveBars(args[1]); requestAnimationFrame(() => requestAnimationFrame(res)); })",
                                [kara_html, lin_p],
                            )
                            last_kara_key = word_key
                        else:
                            pg.evaluate(
                                "(p) => new Promise((res) => { if (window.__setWaveBars) window.__setWaveBars(p); requestAnimationFrame(() => requestAnimationFrame(res)); })",
                                lin_p,
                            )
                        last_wave_step = wave_step
                    else:
                        patch_hook = ""
                        patch_b1 = ""
                        if beat_idx == 0 and b1_mode != "mcq" and hook_step != last_hook_step:
                            patch_hook = render_opening_hook_visual_html(card, phase=h_phase, anim_eased=e_val, hook_exit=ex_val)
                            last_hook_step = hook_step
                        if has_live_b1 and b1_step != last_b1_step:
                            patch_b1 = render_center_widget_html(card, beat_idx, topic_hint=card.get("domain_label") or "", phase=b1_ph)
                            last_b1_step = b1_step
                        patch_kara = kara_html if (not hide_subs and word_key != last_kara_key) else None
                        if patch_kara is not None:
                            last_kara_key = word_key
                        need_wave = (wave_step != last_wave_step)
                        if need_wave:
                            last_wave_step = wave_step
                        if patch_hook or patch_b1 or patch_kara is not None or need_wave:
                            pg.evaluate(
                                "([hk, b1, kr, wp]) => new Promise((res) => { "
                                "if (hk && window.__setHookHtml) window.__setHookHtml(hk); "
                                "if (b1 && window.__setB1Html) window.__setB1Html(b1); "
                                "if (kr !== null && window.__setKaraoke) window.__setKaraoke(kr); "
                                "if (wp >= 0 && window.__setWaveBars) window.__setWaveBars(wp); "
                                "requestAnimationFrame(() => requestAnimationFrame(res)); })",
                                [patch_hook, patch_b1, patch_kara, lin_p if need_wave else -1.0],
                            )

                    pg.screenshot(path=str(out_file), type="png", timeout=90000)
                    cache_frames[state_key] = out_file

                ctx.close()
                br.close()
                return out_dir
        except Exception as exc:
            print(f"[MockInterview4K] Playwright render fallback due to: {exc}")

    from PIL import Image, ImageDraw
    img = Image.new("RGB", (int(w * eff_scale), int(h * eff_scale)), (0, 0, 0))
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
    in Pure-Black Crystal Glass style. Re-clicking cycles across 4 cover styles.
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
        "Crystal Glass Dual-Avatar Cover",
        "Pure-Black Question Spotlight",
        "Candidate Glass Verdict Cover",
        "High-CTR Crystal Challenge Card",
    ]
    style_name = style_names[v_idx]

    if v_idx == 0:
        _open_hook = render_opening_hook_visual_html(c_data, phase=0.62)
        inner = f"""
        <div class="hdr"><div class="wl"><span class="at">@</span><span class="wt">{brand_a}<span>{brand_b}</span></span></div><span class="tg">MOCK INTERVIEW</span></div>
        <div class="pr"><span class="p1">{r_lbl}</span><span class="p2">{d_lbl}</span><span class="p3">{m_bdg}</span></div>
        <div class="qcard">
          <div class="inline-av"><img src="{int_uri}"/><div><div class="qt-h">1. INTERVIEWER ASKS</div><div class="qt-b">{q_txt}</div></div></div>
        </div>
        {_open_hook}
        <div class="cta"><span>{_ig.upper()} INTERVIEWER &bull; {_cg.upper()} CANDIDATE</span><span class="btn">WATCH REEL &#9654;</span></div>
        """
    elif v_idx == 1:
        inner = f"""
        <div class="pr"><span class="p1 big">{r_lbl}</span><span class="p2 big">{d_lbl}</span></div>
        <div class="hero">CAN YOU CRACK THIS <span>INTERVIEW</span> QUESTION?</div>
        <div class="qcard big-q">
          <div class="inline-av"><img src="{int_uri}"/><div><div class="qt-h">INTERVIEWER QUESTION</div><div class="qt-b big">{q_txt}</div></div></div>
        </div>
        <div class="cta glow"><span>{_esc(wm_handle)} &bull; {m_bdg}</span><span class="btn">ANSWER INSIDE &#9654;</span></div>
        """
    elif v_idx == 2:
        inner = f"""
        <div class="hdr"><div class="wl"><span class="at">@</span><span class="wt">{brand_a}<span>{brand_b}</span></span></div><span class="p1">{r_lbl}</span></div>
        <div class="qcard"><div class="qt-h">{d_lbl} &bull; QUESTION</div><div class="qt-b">{q_txt}</div></div>
        <div class="cand-think"><img src="{cand_uri}"/><div><div class="th-lbl">&#128173; KEY TAKEAWAY PREVIEW</div><div class="th-txt">{v_hook}</div></div></div>
        <div class="cta"><span>Full Dialogue + Follow-up Trap</span><span class="btn">PLAY &#9654;</span></div>
        """
    else:
        inner = f"""
        <div class="pr"><span class="wchip">{_esc(wm_handle)}</span><span class="p1 big">{r_lbl}</span></div>
        <div class="ed">{d_lbl.upper()}<br/><span>1-ON-1 INTERVIEW</span></div>
        <div class="qcard"><div class="qt-h">CHALLENGE QUESTION</div><div class="qt-b">{q_txt}</div></div>
        <div class="cta glow"><span>Simple Visual + Memory Hook</span><span class="btn">SAVE REEL</span></div>
        """

    html_doc = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0;font-weight:400}}
b,strong{{font-weight:400}}
html,body{{width:1080px;height:1920px;overflow:hidden;font-family:'Segoe UI','Arial','Roboto',sans-serif;-webkit-font-smoothing:antialiased;background:#0D1016;color:#D2D9E3}}
.safe{{width:1080px;height:1920px;padding:240px 72px;display:flex;flex-direction:column;justify-content:center;gap:20px;background:#0C0F16;background-image:radial-gradient(circle at 20% 24%,rgba(42,102,162,0.14),transparent 52%),radial-gradient(circle at 80% 76%,rgba(36,124,96,0.12),transparent 52%)}}
.hdr{{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid rgba(148,163,184,0.20);padding-bottom:13px}}
.wl{{display:flex;align-items:center;gap:12px}}
.at{{width:48px;height:48px;border-radius:14px;background:#161B24;border:1px solid rgba(148,163,184,0.24);color:{acc};font-size:28px;font-weight:400;display:flex;align-items:center;justify-content:center}}
.wt{{font-size:34px;font-weight:400;color:#DCE2EC}}.wt span{{color:{acc}}}
.tg{{font-size:24px;font-weight:400;color:{acc}}}
.pr{{display:flex;align-items:center;gap:10px;flex-wrap:wrap}}
.p1{{background:#13202E;border:1px solid #2E5878;color:#B8CEE0;font-size:20px;font-weight:400;padding:7px 18px;border-radius:999px}}.p1.big{{font-size:24px;padding:9px 22px}}
.p2{{background:#161B24;border:1px solid rgba(148,163,184,0.22);color:#B8C4D4;font-size:18.5px;font-weight:400;padding:7px 18px;border-radius:999px}}.p2.big{{font-size:20px}}
.p3{{background:#12231E;border:1px solid #2A5E4D;color:#B0D4C6;font-size:19.5px;font-weight:400;padding:7px 17px;border-radius:999px}}
.wchip{{background:#161B24;border:1px solid {acc};color:#C8D7E6;font-size:24px;font-weight:400;padding:8px 20px;border-radius:999px}}
.hero{{font-size:44px;font-weight:400;line-height:1.15;color:#DCE2EC}}.hero span{{color:{acc}}}
.ed{{font-size:46px;font-weight:400;line-height:1.14;color:#DCE2EC}}.ed span{{color:{acc}}}
.duo-row{{display:flex;align-items:center;justify-content:center;gap:26px;padding:10px 0}}
.avbox{{display:flex;flex-direction:column;align-items:center;gap:8px}}
.avbox img{{width:162px;height:162px;border-radius:28px;object-fit:cover;border:1.5px solid #355870}}
.avbox.blue img{{border:1.5px solid #4A88AD}}
.avbox.green img{{border:1.5px solid #3E856B}}
.avbox span{{font-size:18px;font-weight:400;color:#B8C4D4;letter-spacing:.5px}}
.vs-m{{font-size:26px;font-weight:400;color:{acc};background:#161B24;border:1px solid {acc};padding:9px 18px;border-radius:999px}}
.qcard{{background:linear-gradient(145deg,rgba(32,96,154,0.26),rgba(14,26,42,0.72));border:1px solid rgba(92,168,224,0.42);box-shadow:inset 0 1px 0 rgba(255,255,255,0.12);border-radius:20px;padding:20px 24px}}
.inline-av{{display:flex;align-items:center;gap:16px}}
.inline-av img{{width:98px;height:98px;border-radius:20px;border:1.5px solid #4A88AD;flex-shrink:0;object-fit:cover}}
.qt-h{{font-size:18px;font-weight:400;color:#9AA9BF;letter-spacing:.4px;margin-bottom:6px}}
.qt-b{{font-size:30px;font-weight:400;color:#D2D9E3;line-height:1.36;overflow-wrap:break-word}}.qt-b.big{{font-size:32px}}
.cand-think{{background:#12201C;border:1px solid #2A5B4B;border-radius:20px;padding:18px 22px;display:flex;align-items:center;gap:16px;color:#BDD9CE}}
.cand-think img{{width:96px;height:96px;border-radius:20px;border:1.5px solid #3E856B;flex-shrink:0;object-fit:cover}}
.th-lbl{{font-size:17.5px;font-weight:400;color:#8AC4AD;margin-bottom:5px}}
.th-txt{{font-size:24px;font-weight:400;color:#D2D9E3;line-height:1.35}}
.cta{{background:linear-gradient(95deg,rgba(26,76,116,0.32),rgba(22,86,70,0.28));border:1px solid rgba(92,168,224,0.34);box-shadow:inset 0 1px 0 rgba(255,255,255,0.10);border-radius:18px;padding:16px 22px;display:flex;justify-content:space-between;align-items:center;color:#D2D9E3;font-size:22px;font-weight:400}}
.cta.glow{{border-color:{acc}}}
.btn{{background:#172536;border:1px solid {acc};color:#C8D7E6;padding:9px 19px;border-radius:11px;font-size:19.5px;font-weight:400}}
{WIDGET_CSS}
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
    img = Image.new("RGB", (1080, 1920), (13, 16, 22))
    dr = ImageDraw.Draw(img)
    dr.text((90, 360), f"{wm_handle} | {c_data.get('round_label', 'ROUND 01')}\n{c_data.get('q_text', '')}", fill=(56, 189, 248))
    img.save(out_path)
    return out_path, style_name
