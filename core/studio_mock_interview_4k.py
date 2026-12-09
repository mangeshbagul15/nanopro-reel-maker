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
    if any(k in low for k in ("code", "query", "sql", "python", "pyspark", "write a", "script", "likh", "sensor", "decorator")):
        return "code"
    if any(k in low for k in ("process", "flow", "pipeline", "eod", "bod", "sod", "sla", "restart", "rollback", "recovery", "architecture", "step by step", "how it works")):
        return "process_flow"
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

    prompt = f"""You are an expert Senior Data Engineering Tech Interviewer creating a cohesive 4-beat 1-on-1 Mock Interview reel on ONE unified screen.
User Topic / Scenario: "{topic}"
Round Hint: "{round_hint}" | Audience: "{audience_level}" | Video Depth: {depth_rule} | {cta_tail}

CRITICAL RULES:
1. Classify the best `answer_mode` strictly from the user's topic/scenario:
   - `"mcq"` if user asked for MCQ / quiz / options / choose / A-B-C-D / execution order riddle.
   - `"code"` if user asked to write/fix SQL, Python, PySpark, Airflow DAG, or CLI code.
   - `"process_flow"` if user asked about pipeline, architecture flow, SLA, restart, recovery, ETL, or how something works step-by-step.
   - `"theory"` for conceptual, comparison, internals, AWS/Snowflake/DWH/Analytics theory questions.
2. ALL TEXT MUST BE IN ENGLISH ROMAN ALPHABET ONLY (NO Devanagari script anywhere!). Conversational Hinglish spoken style.
3. Keep ON-SCREEN card text concise (`<= 145 chars` per bubble) so the 9:16 screen stays razor-sharp, while putting full calm human conversation & examples into `beat_spoken` matching the Video Depth target!
4. Provide EXACTLY 4 `beat_spoken` lines matching the 4 beats (`Interviewer Q` -> `Candidate natural human Answer` -> `Interviewer Follow-up Q` -> `Candidate Follow-up A + CTA`). Include natural `, ... ` breath cues so the voice never rushes back-to-back.

Return ONLY valid JSON matching:
{{
  "title": "Short Reel Title",
  "card": {{
    "round_label": "{round_hint}",
    "domain_label": "{theme['domain']}",
    "answer_mode": "mcq|theory|process_flow|code",
    "mode_badge": "MCQ|THEORY|PROCESS FLOW|LIVE CODE",
    "q_text": "Short Interviewer Hinglish question (<=145 chars)",
    "mcq_options": ["Option A", "Option B", "Option C", "Option D"],
    "mcq_correct_idx": 1,
    "why_selected": "Concise 1-2 line reason why chosen (<=140 chars)",
    "theory_points": [{{"title": "Point 1", "desc": "Short point"}}, {{"title": "Point 2", "desc": "Short point"}}],
    "answer_intro": "1-line Candidate comment (<=110 chars)",
    "flow_steps": [{{"title": "1. Step", "desc": "Short desc", "state": "warn|info|ok"}}, {{"title": "2. Step", "desc": "Short desc", "state": "info"}}, {{"title": "3. Step", "desc": "Short desc", "state": "ok"}}],
    "memory_keywords": [{{"key": "Keyword1", "note": "3-word hook"}}, {{"key": "Keyword2", "note": "3-word hook"}}, {{"key": "Keyword3", "note": "3-word hook"}}],
    "code_filename": "solution.py",
    "code_lang": "Python|SQL",
    "code_snippet": "4 to 6 short lines max (<=44 chars/line)",
    "followup_q": "Short Interviewer follow-up trap question (<=125 chars)",
    "followup_a": "Short Candidate crisp follow-up answer (<=155 chars)",
    "verdict_hook": "1-line ultra-short memory hook formula (<=58 chars)",
    "beat_spoken": ["Interviewer Q spoken", "Candidate A spoken", "Interviewer Follow-up Q spoken", "Candidate Follow-up A + CTA spoken"]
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
                    r = gcl.chat.completions.create(model=gm, messages=[{"role": "user", "content": prompt}], temperature=0.35, max_tokens=1900)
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
    for idx, nar in enumerate(spoken):
        wc = max(8, len(nar.split()))
        extra_s = 2.0 if (idx == 0 and ans_mode_est == "mcq") else 0.6
        dur = max(4.2, min(48.0, round(wc / 2.15 + extra_s, 2)))
        spk_role = "female" if idx in (0, 2) else "male"
        sc_obj: Dict[str, Any] = {
            "scene_id": idx + 1,
            "role": roles[idx],
            "duration": dur,
            "narration": nar,
            "sfx_cue": sfx_map[idx],
            "routed_engine": "4K Dual-Character Mock Interview",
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

    is_b0, is_b1, is_b2, is_b3 = beat_idx == 0, beat_idx == 1, beat_idx == 2, beat_idx >= 3
    dim_cls = lambda cur: "" if cur else " row-dim"
    int_g = str(card.get("int_gender") or "male").lower()
    cand_g = str(card.get("cand_gender") or "male").lower()

    # --- BEAT 1: QUESTION BUBBLE (Condenses MCQ choices smoothly once Beat 3/4 arrive) ---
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
        f'<div class="bbl b-int"><div class="b-head bh-i"><span>1. Question</span><span>{q_sub_hdr}</span></div>'
        f'<div class="{q_msg_cls}">{q_txt}</div>{q_extra}</div></div>'
    )

    # --- BEAT 2: ADAPTIVE CANDIDATE ANSWER (MCQ / Theory / Process Flow / Code) ---
    row_a = ""
    if beat_idx >= 1:
        think_tag = '<span class="think-pill"><span class="tdots"><span></span><span></span><span></span></span>Thinking...</span>' if (is_b1 and show_thinking) else ('<span>&#10003; Answer</span>' if ans_mode != "mcq" else f'<span>&#10003; Option {["A","B","C","D"][min(3, max(0, int(card.get("mcq_correct_idx") or 0)))]}</span>')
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
                ans_inner = f'<div class="mcq">{opt_html}</div><div class="why-box"><b>Why {letters[c_idx]} Selected:</b> {_esc(card.get("why_selected") or "")}</div>'
            else:
                # Compact form in Beat 3 & 4 so Follow-up + Verdict stay generous and readable
                ans_inner = f'<div class="why-box"><b>Selected {letters[c_idx]} ({_esc(opts[c_idx][:42])}):</b> {_esc(card.get("why_selected") or "")}</div>'
        elif ans_mode == "code":
            c_intro = _esc(card.get("answer_intro") or "")
            c_fn = _esc(card.get("code_filename") or "solution.py")
            c_lg = _esc(card.get("code_lang") or "Code")
            c_html = _highlight_any_code(card.get("code_snippet") or "")
            c_fs = "23px" if beat_idx <= 2 else "21px"
            ans_inner = (
                (f'<div class="msg">{c_intro}</div>' if c_intro else "")
                + f'<div class="code-w"><div class="cw-bar"><span>{c_fn}</span><span>{c_lg}</span></div><pre class="cw-pre" style="font-size:{c_fs}">{c_html}</pre></div>'
            )
        elif ans_mode == "process_flow":
            c_intro = _esc(card.get("answer_intro") or "")
            steps = list(card.get("flow_steps") or [])[:3]
            f_nodes = []
            for s_i, st_d in enumerate(steps):
                stt = str(st_d.get("state") or "info").lower()
                s_cls = "fbox ok" if stt == "ok" else ("fbox warn" if stt == "warn" else "fbox")
                f_nodes.append(f'<div class="{s_cls}"><div class="ft">{_esc(st_d.get("title") or "")}</div><div class="fd">{_esc(st_d.get("desc") or "")}</div></div>')
                if s_i < len(steps) - 1:
                    f_nodes.append('<div class="farr">&rarr;</div>')
            mem_kw = list(card.get("memory_keywords") or [])[:3]
            m_html = ""
            if mem_kw and beat_idx <= 2:
                m_cards = "".join(f'<div class="mnode"><b>{_esc(m.get("key") or "")}</b>{_esc(m.get("note") or "")}</div>' for m in mem_kw)
                m_html = f'<div class="mem"><div class="mem-t">&#129504; BRAIN MEMORY MAPPING KEYWORDS</div><div class="mem-g">{m_cards}</div></div>'
            ans_inner = (
                (f'<div class="msg">{c_intro}</div>' if c_intro else "")
                + f'<div class="flow"><div class="frow">{"".join(f_nodes)}</div></div>{m_html}'
            )
        else:
            pts = list(card.get("theory_points") or [])[:2]
            pt_html = "".join(
                f'<div class="pt"><b>{_esc(p.get("title") or "Point")}:</b> {_esc(p.get("desc") or "")}</div>'
                for p in pts
            )
            mem_kw = list(card.get("memory_keywords") or [])[:3]
            m_cards = "".join(f'<div class="mnode"><b>{_esc(m.get("key") or "")}</b>{_esc(m.get("note") or "")}</div>' for m in mem_kw)
            m_html = f'<div class="mem"><div class="mem-t">&#129504; BRAIN MEMORY MAPPING KEYWORDS</div><div class="mem-g">{m_cards}</div></div>' if mem_kw else ""
            ans_inner = f'<div class="pts">{pt_html}</div>{m_html}'

        row_a = (
            f'<div class="row-r{dim_cls(is_b1)}"{_anim_style(is_b1, anim_eased)}>'
            f'{_avatar_html("candidate", is_b1, "Candidate", gender=cand_g)}'
            f'<div class="bbl b-cand"><div class="b-head bh-c"><span>2. Candidate Answer</span>{think_tag}</div>'
            f'{ans_inner}</div></div>'
        )

    # --- BEAT 3: FOLLOW-UP QUESTION ---
    row_fq = ""
    if beat_idx >= 2:
        row_fq = (
            f'<div class="row-l{dim_cls(is_b2)}"{_anim_style(is_b2, anim_eased)}>'
            f'{_avatar_html("interviewer", is_b2, "Interviewer", gender=int_g)}'
            f'<div class="bbl b-fq"><div class="b-head bh-fq"><span>3. Follow-up Question</span><span>Trap Check</span></div>'
            f'<div class="msg">{fq_txt}</div></div></div>'
        )

    # --- BEAT 4 + VERDICT FOOTER ---
    row_fa = ""
    verdict_html = ""
    if beat_idx >= 3:
        row_fa = (
            f'<div class="row-r"{_anim_style(is_b3, anim_eased)}>'
            f'{_avatar_html("candidate", True, "Candidate", gender=cand_g)}'
            f'<div class="bbl b-fa"><div class="b-head bh-fa"><span>4. Follow-up Answer</span><span>Verdict</span></div>'
            f'<div class="msg">{fa_txt}</div></div></div>'
        )
        verdict_html = (
            f'<div class="verdict"{_anim_style(is_b3, anim_eased)}>'
            f'<div><div class="v-lbl">&#127919; Interview Verdict &amp; Brain Memory Hook</div><div class="v-txt">{verdict}</div></div>'
            f'<div class="v-badge">SAVE REEL</div></div>'
        )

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

/* Center-Origin Growing Dialogue Area */
.chat{{display:flex;flex-direction:column;gap:14px;flex:1;min-height:0;justify-content:center;overflow-y:auto;scrollbar-width:none}}
.chat::-webkit-scrollbar{{display:none}}
.row-l{{display:flex;align-items:flex-start;gap:14px}}
.row-r{{display:flex;align-items:flex-start;gap:14px;flex-direction:row-reverse}}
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
.cw-pre{{padding:13px 17px;font-family:'Consolas','Courier New',monospace;line-height:1.45;font-weight:400;color:#F1F5F9;white-space:pre-wrap;word-break:break-word}}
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
</style></head>
<body>
<div class="poster">
  <div class="hdr">
    <div class="bl"><div class="at">@</div><div><div class="btitle">{brand_a}<span>{brand_b}</span></div><div class="bsub">Live 1-on-1 Mock Interview</div></div></div>
    <div class="hr"><div class="tt">Interview Dialogue</div><div class="ts">Q &rarr; Answer &rarr; Follow-up &rarr; Verdict</div></div>
  </div>
  <div class="pills"><span class="p1">{round_lbl}</span><span class="p2">{domain_lbl}</span><span class="p3">{mode_badge}</span></div>
  <div class="chat" id="chat">{row_q}{row_a}{row_fq}{row_fa}{verdict_html}</div>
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
