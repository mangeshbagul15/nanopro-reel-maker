"""
Studio SQL Interview Pack — Theory + Live Query Editor engine (V29).

One dropdown entry (`v29_sql_interview_pack`) that auto-detects which of 15
SQL interview blueprints the user's topic matches, then renders a
hook → theory → live-SQL-editor → result-table → trap-callout → takeaway
storyboard as animated 9:16 HTML5 scenes captured via the shared Chromium
Playwright pipeline.

Isolation contract: this module never touches classic NanoPro engines.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, GEMINI_API_KEY, GROQ_API_KEY, OUTPUT_DIR, VIDEO_FPS
from core.tone_engine import get_tone_profile

SQL_INTERVIEW_MODE = "v29_sql_interview_pack"
SQL_INTERVIEW_LABEL = "Studio SQL Interview Pack"

_ACCENT_HEX = {
    "cyan": "#38BDF8",
    "emerald": "#34D399",
    "amber": "#FBBF24",
    "rose": "#F43F5E",
    "purple": "#C084FC",
    "blue": "#60A5FA",
}

# ---------------------------------------------------------------------------
# 15 Interview blueprints: keyword classifier + default scene beats + samples
# ---------------------------------------------------------------------------

SQL_INTERVIEW_BLUEPRINTS: List[Dict[str, Any]] = [
    {
        "key": "execution_order",
        "label": "SQL Execution Order",
        "keywords": ["execution order", "query execution", "sql order", "kaise chalta", "chalata", "select kahan", "from where group", "logical order", "execution sequence", "pehle kya hota"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "Logical execution order: FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT. People write SELECT first but engine runs FROM first.",
        "sample_sql": "SELECT dept, COUNT(*) AS cnt\nFROM employees\nWHERE salary > 50000\nGROUP BY dept\nHAVING COUNT(*) > 2\nORDER BY cnt DESC\nLIMIT 5;",
        "trap": "SELECT clause last mein evaluate hota hai — isliye alias ko WHERE mein use nahi kar sakte!",
        "flow_steps": ["FROM (scan table)", "WHERE (filter rows)", "GROUP BY (bucket)", "HAVING (filter groups)", "SELECT (project)", "ORDER BY (sort)", "LIMIT (truncate)"],
        "sample_headers": ["dept", "cnt"],
        "sample_rows": [["IT", 8], ["SALES", 5], ["HR", 3]],
        "highlight_rows": [0],
    },
    {
        "key": "where_vs_having",
        "label": "WHERE vs HAVING",
        "keywords": ["where vs having", "where having", "having clause", "having kab", "group filter", "aggregate filter", "where clause"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "WHERE row-level filter hai (GROUP BY se pehle), HAVING group-level aggregate filter hai (GROUP BY ke baad). Interview trap: aggregate function WHERE mein = error.",
        "sample_sql": "SELECT dept, AVG(salary) AS avg_sal\nFROM employees\nWHERE active = 1\nGROUP BY dept\nHAVING AVG(salary) > 80000;",
        "trap": "WHERE mein AVG() likha toh 'misuse of aggregate' error — aggregate filter HAVING mein hi jaata hai!",
        "flow_steps": ["FROM (scan all)", "WHERE (row filter)", "GROUP BY (aggregate)", "HAVING (group filter)", "SELECT (output)"],
        "sample_headers": ["dept", "avg_sal"],
        "sample_rows": [["IT", 92000], ["SALES", 85000], ["HR", 67000]],
        "highlight_rows": [0, 1],
    },
    {
        "key": "joins",
        "label": "JOIN Types & Row Multiplication",
        "keywords": ["inner join", "left join", "right join", "full join", "outer join", "join types", "row multiplication", "duplicate rows", "cross join", "join trap", "self join vs"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "INNER/LEFT/RIGHT/FULL JOIN semantics + row multiplication bug when joining on non-unique keys. NULL extension side behaviour.",
        "sample_sql": "SELECT c.name, o.order_id, o.amount\nFROM customers c\nLEFT JOIN orders o\n  ON c.id = o.customer_id;",
        "trap": "Duplicate key par join kiya toh row multiplication — result count explode ho jaata hai. Hamesha unique key verify karo!",
        "sample_headers": ["customer", "order_id", "amount"],
        "sample_rows": [["Aarav", "ORD001", 900], ["Aarav", "ORD002", 450], ["Priya", "NULL", "NULL"]],
        "highlight_rows": [0, 1],
    },
    {
        "key": "group_by",
        "label": "GROUP BY & Aggregations",
        "keywords": ["group by", "count(*)", "count(col)", "count distinct", "aggregation", "aggregations", "sum(", "avg(", "group by ka", "having group"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "GROUP BY buckets + COUNT(*) vs COUNT(col) vs COUNT(DISTINCT col) — NULL rows ka farak. Classic interview trap.",
        "sample_sql": "SELECT dept, COUNT(*) AS total_rows,\n       COUNT(bonus) AS non_null_bonus,\n       COUNT(DISTINCT emp_id) AS uniq_emps\nFROM employees\nGROUP BY dept;",
        "trap": "COUNT(*) NULL rows bhi count karta hai, COUNT(col) NULL skip karta hai — dono ka result alag aata hai!",
        "sample_headers": ["dept", "total_rows", "non_null_bonus"],
        "sample_rows": [["IT", 5, 4], ["SALES", 3, 2], ["HR", 2, 1]],
        "highlight_rows": [0],
    },
    {
        "key": "null_handling",
        "label": "NULL Handling Trap",
        "keywords": ["null", "is null", "is not null", "coalesce", "nullif", "= null", "null trap", "null handling", "three valued"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "NULL = UNKNOWN hai, kabhi true nahi. = NULL kabhi match nahi karta — IS NULL / IS NOT NULL / COALESCE / NULLIF use karo.",
        "sample_sql": "SELECT name, COALESCE(phone, 'N/A') AS contact\nFROM users\nWHERE deleted_at IS NULL\n  AND phone IS NOT NULL;",
        "trap": "WHERE col = NULL likha? Zero rows — kyunki NULL = NULL evaluate hi nahi hota! Sirf IS NULL kaam karta hai.",
        "sample_headers": ["name", "phone", "contact"],
        "sample_rows": [["Aarav", "9876543210", "9876543210"], ["Priya", "NULL", "N/A"], ["Rohan", "NULL", "N/A"]],
        "highlight_rows": [0],
    },
    {
        "key": "window_ranking",
        "label": "Window Functions Ranking",
        "keywords": ["row_number", "rank()", "dense_rank", "window function", "partition by", "over (", "ntile", "ranking functions", "lead lag rank"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "ROW_NUMBER vs RANK vs DENSE_RANK vs NTILE — ties kaise handle hote hain, PARTITION BY + ORDER BY ka role.",
        "sample_sql": "SELECT emp, dept, salary,\n  ROW_NUMBER() OVER (PARTITION BY dept ORDER BY salary DESC) AS rn,\n  RANK()       OVER (PARTITION BY dept ORDER BY salary DESC) AS rnk,\n  DENSE_RANK() OVER (PARTITION BY dept ORDER BY salary DESC) AS drnk\nFROM employees;",
        "trap": "Salary tie pe ROW_NUMBER random rank deta hai, RANK gap chhodta hai, DENSE_RANK gap nahi — teenon alag result!",
        "sample_headers": ["emp", "salary", "ROW_NR", "RANK", "DENSE_RK"],
        "sample_rows": [["Aarav", 80000, 1, 1, 1], ["Priya", 80000, 2, 1, 1], ["Rohan", 75000, 3, 3, 2]],
        "highlight_rows": [0, 1],
    },
    {
        "key": "lag_lead",
        "label": "LAG() & LEAD()",
        "keywords": ["lag(", "lead(", "previous row", "next row", "growth", "month over month", "compare rows", "offset", "lag lead", "running comparison"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "LAG/LEAD se adjacent row values — self-join ki zaroorat nahi. Growth %, MoM comparison, first/last row detection.",
        "sample_sql": "SELECT month, revenue,\n  LAG(revenue)  OVER (ORDER BY month) AS prev_rev,\n  revenue - LAG(revenue) OVER (ORDER BY month) AS growth\nFROM monthly_sales;",
        "trap": "LAG bina ORDER BY ke use kiya toh 'previous row' undefined — window ka ORDER BY zaroori hai!",
        "sample_headers": ["month", "revenue", "prev_rev", "growth"],
        "sample_rows": [["Jan", 100000, "NULL", "NULL"], ["Feb", 120000, 100000, 20000], ["Mar", 150000, 120000, 30000]],
        "highlight_rows": [1, 2],
    },
    {
        "key": "cte_vs_subquery",
        "label": "CTE vs Subquery",
        "keywords": ["cte", "with clause", "subquery", "nested query", "common table expression", "with as", "readable query", "recursive cte"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "WITH clause = named temporary result set — readability, reuse, recursion. vs nested subquery mess.",
        "sample_sql": "WITH dept_avg AS (\n  SELECT dept, AVG(salary) AS avg_sal\n  FROM employees GROUP BY dept\n)\nSELECT e.name, e.salary, d.avg_sal\nFROM employees e\nJOIN dept_avg d ON e.dept = d.dept\nWHERE e.salary > d.avg_sal;",
        "trap": "Deep nested subquery debug karna impossible — CTE se step-by-step read hota hai, reviewer bhi pasand karta hai!",
        "sample_headers": ["name", "salary", "avg_sal"],
        "sample_rows": [["Aarav", 95000, 78000], ["Priya", 88000, 78000], ["Rohan", 72000, 78000]],
        "highlight_rows": [0, 1],
    },
    {
        "key": "self_join",
        "label": "Self Join & Hierarchy",
        "keywords": ["self join", "employee manager", "hierarchy", "org chart", "manager", "reports to", "duplicate records", "same table join"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "Ek hi table ko do aliases se join — employee→manager hierarchy, duplicate detection. ON condition critical.",
        "sample_sql": "SELECT e.name AS employee, m.name AS manager\nFROM employees e\nLEFT JOIN employees m\n  ON e.manager_id = m.emp_id;",
        "trap": "Self join mein ON condition bhool gaye toh cartesian product — har employee ko har manager mil jaata hai!",
        "sample_headers": ["employee", "manager"],
        "sample_rows": [["Aarav", "Rahul"], ["Priya", "Rahul"], ["Rohan", "NULL"]],
        "highlight_rows": [0, 1],
    },
    {
        "key": "case_when",
        "label": "CASE WHEN & Pivot",
        "keywords": ["case when", "conditional", "bucketing", "bucket", "pivot", "conditional aggregation", "case expression", "categorize"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "CASE WHEN se conditional logic — bucketing, pivot-style reports, conditional aggregation (SUM(CASE WHEN...)).",
        "sample_sql": "SELECT dept,\n  SUM(CASE WHEN salary > 100000 THEN 1 ELSE 0 END) AS high_paid,\n  SUM(CASE WHEN salary BETWEEN 50000 AND 100000 THEN 1 ELSE 0 END) AS mid_paid,\n  SUM(CASE WHEN salary < 50000 THEN 1 ELSE 0 END) AS entry\nFROM employees GROUP BY dept;",
        "trap": "CASE mein ELSE bhool gaye toh unmatched rows NULL aate hain — aggregation bigad jaata hai!",
        "sample_headers": ["dept", "high_paid", "mid_paid", "entry"],
        "sample_rows": [["IT", 3, 2, 1], ["SALES", 2, 2, 0], ["HR", 1, 1, 1]],
        "highlight_rows": [0],
    },
    {
        "key": "indexes",
        "label": "Indexes (B-Tree & Composite)",
        "keywords": ["index", "b-tree", "b+ tree", "btree", "composite index", "indexing", "slow query", "covering index", "index seek", "index scan", "10 sec", "10ms"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "B-Tree index = O(log n) seek vs full table scan O(n). Composite index column order rule (leftmost prefix).",
        "sample_sql": "-- Before: 8.2s full scan\nSELECT * FROM orders WHERE customer_id = 42 AND status = 'paid';\n\n-- After: composite index\nCREATE INDEX idx_cust_status ON orders(customer_id, status);\n-- Now: 3ms index seek ✓",
        "trap": "Composite index (a,b) mein sirf b pe filter kiya toh index USE nahi hoga — leftmost column pehle aana zaroori!",
        "sample_headers": ["query", "time", "rows"],
        "sample_rows": [["WHERE customer_id=42", "8.2s", "850000"], ["idx + customer_id", "120ms", "420"], ["idx + (cust,status)", "3ms", "15"]],
        "highlight_rows": [2],
    },
    {
        "key": "explain_plan",
        "label": "EXPLAIN / Execution Plan",
        "keywords": ["explain", "execution plan", "query plan", "full table scan", "seq scan", "slow query", "explain analyze", "query optimizer", "cost estimate"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "EXPLAIN se optimizer ka plan dekho — Seq Scan vs Index Scan, cost rows, actual time. Slow query ka first diagnostic.",
        "sample_sql": "EXPLAIN ANALYZE\nSELECT o.* FROM orders o\nJOIN customers c ON o.customer_id = c.id\nWHERE c.city = 'Pune' AND o.created_at > '2026-01-01';",
        "trap": "EXPLAIN (bina ANALYZE) sirf estimate dikhata hai — real time ke liye EXPLAIN ANALYZE chalao, par dhyan se (production pe heavy)!",
        "sample_headers": ["operation", "cost", "rows", "time"],
        "sample_rows": [["Seq Scan orders", "14000.0", "850000", "840ms"], ["Index Scan idx_city", "420.0", "240", "18ms"], ["Nested Loop", "18000.0", "850000", "920ms"]],
        "highlight_rows": [1],
    },
    {
        "key": "merge_upsert",
        "label": "MERGE / UPSERT & CDC",
        "keywords": ["merge", "upsert", "cdc", "incremental load", "insert on conflict", "etl load", "change data capture", "incremental", "target table", "on duplicate"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "MERGE = INSERT+UPDATE+DELETE ek statement mein — CDC incremental loads ke liye ideal. Matched/not-matched clauses.",
        "sample_sql": "MERGE INTO target t\nUSING staging s ON t.id = s.id\nWHEN MATCHED THEN UPDATE SET t.val = s.val\nWHEN NOT MATCHED THEN INSERT (id, val) VALUES (s.id, s.val);",
        "trap": "MERGE mein duplicate source rows ho toh 'multiple matches' error — source pe dedup zaroori hai!",
        "sample_headers": ["id", "target_before", "action", "target_after"],
        "sample_rows": [["1", "100", "UPDATE", "105"], ["2", "NULL", "INSERT", "92"], ["3", "80", "NONE", "80"]],
        "highlight_rows": [0, 1],
    },
    {
        "key": "union_vs_union_all",
        "label": "UNION vs UNION ALL",
        "keywords": ["union all", "union vs", "union vs union all", "deduplication", "distinct sort", "remove duplicates", "union query"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "UNION = dedup ke saath sort (slow), UNION ALL = simple concat (fast). Duplicate zaroorat ho tabhi UNION.",
        "sample_sql": "-- SLOW: removes duplicates + sorts\nSELECT city FROM india_cities\nUNION\nSELECT city FROM global_cities;\n\n-- FAST: keeps all rows\nSELECT city FROM india_cities\nUNION ALL\nSELECT city FROM global_cities;",
        "trap": "UNION silently duplicates hata deta hai — agar duplicates chahiye (ya count matter karta hai) toh UNION ALL use karo!",
        "sample_headers": ["city", "UNION count", "UNION ALL count"],
        "sample_rows": [["Pune", 1, 2], ["Mumbai", 1, 2], ["Delhi", 1, 1]],
        "highlight_rows": [0, 1],
    },
    {
        "key": "transactions_acid",
        "label": "Transactions & ACID",
        "keywords": ["transaction", "acid", "deadlock", "isolation level", "commit", "rollback", "locking", "acid properties", "concurrency", "dirty read", "phantom"],
        "beats": ["hook", "theory", "editor", "result", "trap", "takeaway"],
        "focus": "ACID = Atomicity, Consistency, Isolation, Durability. Isolation levels (Read Uncommitted→Serializable), deadlock causes.",
        "sample_sql": "BEGIN;\nUPDATE accounts SET balance = balance - 500 WHERE id = 1;\nUPDATE accounts SET balance = balance + 500 WHERE id = 2;\nCOMMIT;  -- ya ROLLBACK on error",
        "trap": "Do transactions opposite order mein locks lein toh DEADLOCK — consistent lock ordering se bachao!",
        "sample_headers": ["account", "before", "after", "status"],
        "sample_rows": [["1", 5000, 4500, "COMMITTED"], ["2", 3000, 3500, "COMMITTED"], ["3", 8000, 8000, "UNCHANGED"]],
        "highlight_rows": [0, 1],
    },
]

_BP_BY_KEY = {bp["key"]: bp for bp in SQL_INTERVIEW_BLUEPRINTS}


def classify_sql_interview_topic(topic: str) -> Dict[str, Any]:
    """Keyword-scores the user's topic against the 15 blueprints."""
    low = f" {str(topic or '').lower()} "
    best_key, best_score = "joins", 0
    for bp in SQL_INTERVIEW_BLUEPRINTS:
        score = sum(3 for kw in bp["keywords"] if kw in low)
        # small overlap guard: 'join' alone shouldn't steal 'self join' etc.
        for kw in bp["keywords"]:
            if " " in kw and kw in low:
                score += 2
        if score > best_score:
            best_key, best_score = bp["key"], score
    return _BP_BY_KEY.get(best_key) or SQL_INTERVIEW_BLUEPRINTS[0]


# ---------------------------------------------------------------------------
# Timeline generation (LLM-first, blueprint-fallback)
# ---------------------------------------------------------------------------

def _sql_i_scene(role: str, phase: str, narration: str, vd: Dict[str, Any]) -> Dict[str, Any]:
    vd = dict(vd)
    vd["phase"] = phase
    vd.setdefault("accent_color", "cyan")
    vd.setdefault("hud_pill", "SQL INTERVIEW STUDIO")
    vd.setdefault("footer_note", "")
    return {
        "role": role,
        "sfx_cue": "punch_impact" if role == "hook" else ("success_chime" if role in ("cta", "takeaway") else "pop_snap"),
        "narration": narration,
        "visual_data": vd,
    }


def _fallback_sql_interview_scenes(topic: str, bp: Dict[str, Any], watermark: str, cta: str, detail_mode: str = "standard") -> List[Dict[str, Any]]:
    """Blueprint-driven fallback storyboard — always renders even offline.

    detail_mode:
    - "standard": 6 scenes (hook, theory, editor, result, trap, takeaway)
    - "detailed": 10 scenes (hook, theory2, theory3, editor, editor2, result, result2, trap, trap2, takeaway)
    """
    label = bp["label"]
    sql = bp["sample_sql"]
    beats = list(bp.get("beats") or ["hook", "theory", "editor", "result", "trap", "takeaway"])

    if detail_mode == "detailed":
        beats = ["hook", "theory", "theory", "editor", "editor", "result", "result", "trap", "trap", "takeaway"]

    scenes: List[Dict[str, Any]] = []

    def beat_phase(i: int) -> str:
        return beats[i % len(beats)]

    narr_map = {
        "hook": f"Ruko! {label} — interview mein 90% candidates yahi trap mein phaste hain. 30 second mein clear karte hain!",
        "theory": f"Pehle concept samjho: {bp['focus']}",
        "editor": f"Ab live query dekho — {label} ka real SQL editor mein step-by-step:",
        "result": "Output table dekho — exactly ye rows/result aayega:",
        "trap": f"Aur interview trap: {bp['trap']}",
        "takeaway": f"Bas itna yaad rakho — {label} cleared. {cta}",
    }
    roles = {"hook": "hook", "theory": "problem", "editor": "solution", "result": "proof", "trap": "problem", "takeaway": "cta"}

    for i in range(len(beats)):
        ph = beat_phase(i)
        narr = narr_map.get(ph, "")
        if ph == "theory" and i > 1:
            narr = f"{label} ka asli difference detail mein dekho — {bp['focus']}"
        if ph == "editor" and i > 3:
            narr = f"Query ka execution flow step-by-step break karte hain — {label}"
        if ph == "result" and i > 5:
            narr = f"Result ka deep dive — har row ka meaning kya hai in {label}"
        if ph == "trap" and i > 7:
            narr = f"Edge case bhi samjho — ye pe bhi log galti karte hain: {bp['trap']}"

        vd: Dict[str, Any] = {
            "blueprint": bp["key"],
            "blueprint_label": label,
            "kicker": f"STUDIO SQL INTERVIEW • {label.upper()}",
            "headline_white": label.split("&")[0].strip().split("(")[0].strip()[:28],
            "headline_accent": ("TRAP!" if ph == "trap" else ("PRO FIX ✓" if ph in ("result", "takeaway") else "DEEP DIVE")),
            "sql": sql,
            "items": [
                {"title": "Concept", "desc": bp["focus"][:90], "badge": "THEORY"},
                {"title": "Live Query", "desc": "Step-by-step typed in editor", "badge": "SQL"},
                {"title": "Trap Alert", "desc": bp["trap"][:90], "badge": "INTERVIEW"},
            ],
            "result_headers": bp.get("sample_headers", ["col_a", "col_b", "result"]),
            "result_rows": bp.get("sample_rows", [["row_1", "value_1", "100"], ["row_2", "value_2", "250"], ["row_3", "NULL", "75"]]),
            "highlight_rows": bp.get("highlight_rows", [0]),
            "flow_steps": bp.get("flow_steps", []),
            "trap_wrong": "Common mistake — see trap callout",
            "trap_right": bp["trap"],
            "takeaway_points": [
                f"{label}: {bp['focus'][:70]}",
                "Practice the exact query shown",
                "Remember the trap — that's what interviewers test",
            ],
            "footer_note": cta if ph == "takeaway" else "",
        }
        scenes.append(_sql_i_scene(roles.get(ph, "solution"), ph, narr, vd))
    return scenes


def _generate_sql_i_llm(
    topic: str,
    bp: Dict[str, Any],
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
    detail_mode: str = "standard",
) -> Optional[List[Dict[str, Any]]]:
    from core.studio_v2_director import _language_rule, _scene_count_guidance

    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "blueprint_whiteboard")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save & follow!"

    beats = ", ".join(bp.get("beats") or [])
    prompt = f"""You are the Studio SQL Interview Pack Visual Director.
Topic: "{topic}"
Detected blueprint: "{bp['label']}" — focus: {bp['focus']}
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Pacing: {sc_guide} — generate 5 to 7 scenes covering phases in order: {beats}
{lang_instr}

Each scene's visual_data MUST use this contract (adapt ALL content to the topic — Hindi/Hinglish narration, English SQL):
- "phase": one of {beats} (hook|theory|editor|result|trap|takeaway)
- "hud_pill": short uppercase tag like "SQL INTERVIEW • EXECUTION ORDER"
- "kicker": small top label
- "headline_white" (<=5 words) + "headline_accent" (<=3 words) + "accent_color" (cyan|emerald|amber|rose|purple|blue)
- "sql": realistic SQL query text for this topic (\\n for newlines, syntax-highlightable keywords)
- "items": up to 3 objects {{"title","desc","badge"}} for theory/trap scenes
- "result_headers": list of column names; "result_rows": list of rows (each row a list of cell strings, use "NULL" for nulls); "highlight_rows": list of row indexes to glow
- "trap_wrong" + "trap_right": one-line wrong vs right for trap scenes
- "takeaway_points": list of 3 short strings for takeaway scene
- "footer_note": string (CTA only on last scene)

Return STRICT JSON ONLY:
{{ "scenes": [ {{ "role": "hook|problem|solution|proof|cta", "sfx_cue": "punch_impact|pop_snap|whoosh|success_chime", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=20,
            )
            raw = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    m = re.search(r"\{[\s\S]*\}", raw or "")
    if not m:
        return None
    try:
        parsed = json.loads(m.group(0))
    except Exception:
        return None
    scenes = parsed.get("scenes") if isinstance(parsed, dict) else None
    if not isinstance(scenes, list) or len(scenes) < 3:
        return None
    return scenes


def generate_sql_interview_timeline(
    topic: str,
    mode_key: str = SQL_INTERVIEW_MODE,
    tone: str = "auto_2026_director",
    duration_mode: str = "auto",
    voice: str = "",
    watermark: str = DEFAULT_WATERMARK,
    audience_level: str = "mid_senior",
    hook_style: str = "ai_auto",
    cta_style: str = "save_share",
    cta_keyword: str = "",
    detail_mode: str = "standard",
) -> Dict[str, Any]:
    """Generates the full storyboard for the SQL Interview Pack engine."""
    wm_clean = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    bp = classify_sql_interview_topic(topic)
    cta = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save & follow for more!"

    raw_scenes = _generate_sql_i_llm(
        topic, bp, tone, duration_mode, voice, wm_clean,
        audience_level, hook_style, cta_style, cta_keyword,
        detail_mode=detail_mode,
    )
    if not raw_scenes:
        raw_scenes = _fallback_sql_interview_scenes(topic, bp, wm_clean, cta, detail_mode=detail_mode)

    beats = list(bp.get("beats") or ["hook", "theory", "editor", "result", "trap", "takeaway"])
    norm: List[Dict[str, Any]] = []
    for i, sc in enumerate(raw_scenes):
        if not isinstance(sc, dict):
            continue
        nar = str(sc.get("narration") or "").strip()
        if not nar:
            continue
        role = str(sc.get("role") or ("hook" if i == 0 else "cta")).lower().strip()
        vd = dict(sc.get("visual_data") or {})
        phase = str(vd.get("phase") or "").strip().lower()
        if phase not in beats:
            phase = beats[i % len(beats)]
        vd["phase"] = phase
        vd["blueprint"] = bp["key"]
        vd.setdefault("blueprint_label", bp["label"])
        vd["watermark"] = wm_clean
        vd["_sql_i_mode"] = SQL_INTERVIEW_MODE
        acc_key = str(vd.get("accent_color") or "cyan")
        if acc_key not in _ACCENT_HEX:
            vd["accent_color"] = "cyan"
        out_item: Dict[str, Any] = {
            "scene_id": len(norm) + 1,
            "role": role,
            "scene_tone": str(sc.get("scene_tone") or get_tone_profile(tone, role=role, idx=i).get("key") or "auto_2026_director"),
            "sfx_cue": str(sc.get("sfx_cue") or ("punch_impact" if i == 0 else ("success_chime" if i == len(raw_scenes) - 1 else "pop_snap"))),
            "narration": nar,
            "visual_type": SQL_INTERVIEW_MODE,
            "routed_engine": f"{SQL_INTERVIEW_LABEL} • {bp['label']}",
            "art_style": "v2_midnight_navy",
            "backdrop": "v2_clean_canvas",
            "transition": "smooth_fade",
            "text_fx": "clean_hud",
            "visual_data": vd,
            "actions": [],
            "_disable_actions_overlay": True,
            "_disable_camera_actions": True,
        }
        if isinstance(sc.get("dialogue"), list) and sc.get("dialogue"):
            out_item["dialogue"] = sc["dialogue"]
        norm.append(out_item)

    if not norm:
        return generate_sql_interview_timeline(topic, mode_key, "short", voice, watermark, audience_level, hook_style, cta_style, cta_keyword)

    return {
        "topic": topic,
        "v2_engine": SQL_INTERVIEW_MODE,
        "sql_interview_blueprint": bp["key"],
        "art_style": "v2_midnight_navy",
        "header_brand": wm_clean,
        "scenes": norm,
    }


# ---------------------------------------------------------------------------
# HTML5 scene builder (per-phase panels) + Playwright frame capture
# ---------------------------------------------------------------------------

def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _build_sql_i_html(scene: Dict[str, Any], width: int, height: int, tone: str = "auto_2026_director") -> str:
    vd = dict(scene.get("visual_data") or {})
    prof = get_tone_profile(tone, scene_tone=scene.get("scene_tone"), role=str(scene.get("role") or ""))
    acc_key = str(vd.get("accent_color") or prof.get("accent_key") or "cyan")
    acc = _ACCENT_HEX.get(acc_key, "#38BDF8")

    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = f'<span class="at">@</span>{_esc(raw_wm[1:])}' if raw_wm.startswith("@") else _esc(raw_wm)
    hud_pill = _esc(str(vd.get("hud_pill") or vd.get("kicker") or "SQL INTERVIEW STUDIO"))
    h_w = _esc(str(vd.get("headline_white") or ""))
    h_a = _esc(str(vd.get("headline_accent") or ""))
    footer = _esc(str(vd.get("footer_note") or ""))
    phase = str(vd.get("phase") or "hook")

    idx_s = int(vd.get("_scene_idx", max(0, int(scene.get("scene_id", 1)) - 1)))
    tot_s = max(1, int(vd.get("_total_scenes", 6)))
    seg_html = "".join(
        f'<div class="seg {"done" if i < idx_s else ("act" if i == idx_s else "")}"></div>'
        for i in range(tot_s)
    )

    sc = min(width, height) / 1080.0
    is_wide = width > height
    pad_x = int((42 if not is_wide else 88) * sc)
    hl_px = int((56 if not is_wide else 42) * sc)

    safe_state = {"phase": phase, "acc": acc, "vd": vd}

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px; height: {height}px; overflow: hidden;
    background:
      radial-gradient(1200px 800px at 50% -10%, rgba(56,189,248,0.14), transparent 60%),
      radial-gradient(900px 700px at 85% 110%, rgba(192,132,252,0.10), transparent 60%),
      radial-gradient(circle at 50% 30%, #0E2A52 0%, #081426 55%, #030712 100%);
    color: #F8FAFC;
    font-family: "Nirmala UI", "Segoe UI", "Noto Sans Devanagari", system-ui, sans-serif;
  }}
  .orb {{ position: absolute; border-radius: 50%; filter: blur(70px); opacity: 0.5; pointer-events: none; }}
  .orb.a {{ width: 620px; height: 620px; left: -180px; top: -140px; background: rgba(56,189,248,0.16); animation: drift 14s ease-in-out infinite alternate; }}
  .orb.b {{ width: 540px; height: 540px; right: -160px; bottom: -120px; background: rgba(244,63,94,0.10); animation: drift 18s ease-in-out infinite alternate-reverse; }}
  @keyframes drift {{ from {{ transform: translate(0,0) scale(1); }} to {{ transform: translate(60px,40px) scale(1.12); }} }}
  .grid-bg {{
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(125,211,252,0.06) 1px, transparent 1px),
      linear-gradient(90deg, rgba(125,211,252,0.06) 1px, transparent 1px);
    background-size: 44px 44px;
    -webkit-mask-image: radial-gradient(ellipse 90% 80% at 50% 45%, #000 30%, transparent 100%);
            mask-image: radial-gradient(ellipse 90% 80% at 50% 45%, #000 30%, transparent 100%);
  }}
  .root {{
    position: relative; width: 100%; height: 100%; z-index: 2;
    display: flex; flex-direction: column;
    padding: {int(30*sc)}px {pad_x}px {int(36*sc)}px;
    gap: {int(14*sc)}px;
  }}
  .seg-bar {{ display: flex; gap: 9px; height: 7px; }}
  .seg {{
    flex: 1; border-radius: 999px;
    background: rgba(148,163,184,0.18);
    box-shadow: inset 0 1px 2px rgba(0,0,0,0.4);
    transition: background 0.4s ease, box-shadow 0.4s ease;
  }}
  .seg.done {{ background: linear-gradient(90deg, rgba(56,189,248,0.7), rgba(56,189,248,0.45)); }}
  .seg.act {{
    background: linear-gradient(90deg, {acc}, {acc}88);
    box-shadow: 0 0 14px {acc}, inset 0 1px 0 rgba(255,255,255,0.35);
  }}
  .top-row {{ display: flex; align-items: center; justify-content: space-between; }}
  .wm-pill {{
    padding: {int(9*sc)}px {int(22*sc)}px; border-radius: 999px;
    background: rgba(10,18,36,0.72); border: 1.6px solid rgba(148,163,184,0.30);
    backdrop-filter: blur(8px);
    font-size: {int(22*sc)}px; font-weight: 800; color: #FFFFFF;
    letter-spacing: 0.4px; box-shadow: 0 6px 20px rgba(0,0,0,0.35);
  }}
  .wm-pill .at {{ color: #FB923C; text-shadow: 0 0 12px rgba(251,146,60,0.6); }}
  .hud-pill {{
    padding: {int(9*sc)}px {int(22*sc)}px; border-radius: 999px;
    background: rgba(10,18,36,0.72); border: 2px solid {acc}aa;
    backdrop-filter: blur(8px);
    color: {acc}; font-size: {int(18*sc)}px; font-weight: 900; letter-spacing: 2px;
    box-shadow: 0 0 18px {acc}44, inset 0 0 14px {acc}18;
    text-shadow: 0 0 10px {acc}88;
  }}
  .headline {{
    text-align: center; line-height: 1.12; font-size: {hl_px}px; font-weight: 900;
    text-shadow: 0 8px 30px rgba(0,0,0,0.7);
    letter-spacing: -0.5px;
  }}
  .headline .acc {{
    background: linear-gradient(92deg, {acc}, #E879F9 55%, {acc});
    -webkit-background-clip: text; background-clip: text; color: transparent;
    filter: drop-shadow(0 0 14px {acc}66);
  }}
  .stage {{
    flex: 1; position: relative; border-radius: {int(30*sc)}px;
    background: linear-gradient(160deg, rgba(13,26,52,0.82), rgba(6,12,28,0.88));
    border: 1.6px solid rgba(125,211,252,0.22);
    box-shadow:
      0 30px 70px rgba(0,0,0,0.6),
      inset 0 1px 0 rgba(255,255,255,0.06),
      inset 0 0 60px rgba(56,189,248,0.05);
    backdrop-filter: blur(6px);
    padding: {int(28*sc)}px;
    display: flex; flex-direction: column; justify-content: center; gap: {int(18*sc)}px;
    overflow: hidden;
  }}
  .stage::before {{
    content: ""; position: absolute; inset: 0; pointer-events: none;
    background: radial-gradient(600px 300px at 50% 0%, {acc}10, transparent 70%);
  }}
  .panel {{
    position: relative;
    background: linear-gradient(165deg, rgba(17,32,62,0.92), rgba(10,20,40,0.94));
    border: 1.6px solid rgba(148,163,184,0.22);
    border-radius: {int(24*sc)}px;
    padding: {int(26*sc)}px {int(28*sc)}px;
    box-shadow: 0 18px 44px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.05);
    opacity: 0; transform: translateY(34px) scale(0.965);
    transition: opacity 0.5s cubic-bezier(.2,.9,.25,1.2), transform 0.5s cubic-bezier(.2,.9,.25,1.2);
  }}
  .panel::before {{
    content: ""; position: absolute; top: 0; left: 12%; right: 12%; height: 2px;
    background: linear-gradient(90deg, transparent, {acc}, transparent);
    opacity: 0.85; border-radius: 2px;
  }}
  .panel.on {{ opacity: 1; transform: none; }}
  .kicker-tag {{
    display: inline-flex; align-items: center; gap: {int(10*sc)}px;
    padding: {int(8*sc)}px {int(20*sc)}px; border-radius: 999px;
    background: rgba(56,189,248,0.10); border: 1.6px solid {acc}55;
    color: {acc}; font-size: {int(19*sc)}px; font-weight: 900; letter-spacing: 1.8px;
    margin-bottom: {int(18*sc)}px;
    text-shadow: 0 0 10px {acc}55;
  }}
  .kicker-tag::before {{
    content: ""; width: {int(10*sc)}px; height: {int(10*sc)}px; border-radius: 50%;
    background: {acc}; box-shadow: 0 0 10px {acc};
  }}
  .card-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: {int(16*sc)}px; }}
  .tcard {{
    position: relative; overflow: hidden;
    background: linear-gradient(170deg, rgba(22,40,76,0.9), rgba(12,24,48,0.95));
    border: 1.6px solid rgba(148,163,184,0.24);
    border-radius: {int(18*sc)}px; padding: {int(20*sc)}px {int(20*sc)}px {int(18*sc)}px;
    box-shadow: 0 10px 26px rgba(0,0,0,0.35);
    transition: transform 0.3s ease;
  }}
  .tcard::after {{
    content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: linear-gradient(90deg, {acc}, transparent 80%);
  }}
  .tcard .tt {{ font-size: {int(24*sc)}px; font-weight: 900; color: #fff; margin-bottom: {int(10*sc)}px; letter-spacing: 0.2px; }}
  .tcard .td {{ font-size: {int(20*sc)}px; color: #B6C6DE; line-height: 1.5; }}
  .tcard .badge {{
    display: inline-block; margin-top: {int(14*sc)}px; padding: {int(6*sc)}px {int(14*sc)}px;
    border-radius: 10px; font-size: {int(16*sc)}px; font-weight: 900; letter-spacing: 1.2px;
    background: {acc}1f; color: {acc}; border: 1.4px solid {acc}55;
    box-shadow: 0 0 12px {acc}22;
  }}
  /* ---------- SQL editor ---------- */
  .editor {{
    background: linear-gradient(180deg, #040914, #060D1F);
    border: 1.6px solid {acc}66; border-radius: {int(18*sc)}px;
    overflow: hidden; box-shadow: 0 22px 50px rgba(0,0,0,0.55), 0 0 30px {acc}18;
  }}
  .editor-bar {{
    display: flex; align-items: center; gap: {int(10*sc)}px;
    padding: {int(13*sc)}px {int(20*sc)}px;
    background: linear-gradient(90deg, rgba(15,23,42,0.98), rgba(10,18,36,0.98));
    border-bottom: 1.5px solid rgba(148,163,184,0.18);
  }}
  .dot {{ width: {int(14*sc)}px; height: {int(14*sc)}px; border-radius: 50%; box-shadow: 0 0 8px currentColor; }}
  .ed-title {{ margin-left: {int(12*sc)}px; font-family: Consolas, monospace; font-size: {int(18*sc)}px; color: #7C8DB0; letter-spacing: 0.5px; }}
  .run-badge {{
    margin-left: auto; padding: {int(5*sc)}px {int(16*sc)}px; border-radius: 999px;
    background: rgba(52,211,153,0.12); border: 1.4px solid rgba(52,211,153,0.5);
    color: #34D399; font-size: {int(16*sc)}px; font-weight: 900; letter-spacing: 1.4px;
  }}
  .ed-body {{
    display: flex; padding: {int(18*sc)}px {int(20*sc)}px;
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: {int(22*sc)}px; line-height: 1.7; color: #DCE7F7;
    min-height: {int(150*sc)}px; position: relative;
  }}
  .ln {{
    flex: 0 0 auto; text-align: right; padding-right: {int(18*sc)}px;
    color: #33415E; user-select: none; font-size: 0.92em; line-height: 1.7;
  }}
  .code-col {{ flex: 1; white-space: pre-wrap; word-break: break-word; position: relative; }}
  .scanline {{
    position: absolute; left: 0; right: 0; height: 2px; top: 0;
    background: linear-gradient(90deg, transparent, {acc}, transparent);
    opacity: 0.5; animation: scan 3.2s linear infinite;
  }}
  @keyframes scan {{ from {{ top: 0%; opacity: 0; }} 12% {{ opacity: 0.55; }} 88% {{ opacity: 0.55; }} to {{ top: 96%; opacity: 0; }} }}
  .tok-kw {{ color: #C084FC; font-weight: 800; text-shadow: 0 0 12px rgba(192,132,252,0.35); }}
  .tok-str {{ color: #34D399; }}
  .tok-num {{ color: #FBBF24; }}
  .tok-com {{ color: #4E5F7E; font-style: italic; }}
  .tok-fn  {{ color: #38BDF8; }}
  .caret {{
    display: inline-block; width: {int(13*sc)}px; height: 1.1em;
    background: {acc}; vertical-align: text-bottom; border-radius: 2px;
    box-shadow: 0 0 14px {acc}, 0 0 4px #fff;
    animation: blink 0.85s steps(1) infinite;
  }}
  @keyframes blink {{ 50% {{ opacity: 0; }} }}
  /* ---------- result table ---------- */
  table.sql-out {{
    width: 100%; border-collapse: separate; border-spacing: 0;
    font-family: Consolas, monospace; font-size: {int(21*sc)}px;
    background: rgba(5,11,24,0.92);
    border: 1.6px solid rgba(148,163,184,0.28); border-radius: {int(14*sc)}px; overflow: hidden;
    box-shadow: 0 14px 34px rgba(0,0,0,0.45);
  }}
  table.sql-out th {{
    background: linear-gradient(180deg, rgba(56,189,248,0.18), rgba(56,189,248,0.07));
    color: {acc}; font-weight: 900; letter-spacing: 0.8px;
    padding: {int(13*sc)}px {int(14*sc)}px; text-align: left;
    border-bottom: 1.6px solid {acc}44;
    text-shadow: 0 0 10px {acc}55;
  }}
  table.sql-out td {{
    padding: {int(12*sc)}px {int(14*sc)}px; color: #DCE7F7;
    border-bottom: 1px solid rgba(148,163,184,0.10);
  }}
  table.sql-out tr {{ transition: background 0.25s ease; }}
  tr.hl td {{
    background: linear-gradient(90deg, rgba(52,211,153,0.20), rgba(52,211,153,0.06));
    color: #A7F3D0; font-weight: 800;
    box-shadow: inset 3px 0 0 #34D399;
  }}
  .null-cell {{
    color: #FB923C; font-weight: 800;
    text-shadow: 0 0 10px rgba(251,146,60,0.5);
  }}
  .metric-row {{ display: flex; gap: {int(14*sc)}px; flex-wrap: wrap; }}
  .mchip {{
    padding: {int(13*sc)}px {int(24*sc)}px; border-radius: 14px;
    background: linear-gradient(165deg, rgba(22,40,76,0.95), rgba(12,24,48,0.95));
    border: 1.6px solid {acc}55;
    font-size: {int(21*sc)}px; font-weight: 800; color: #fff;
    box-shadow: 0 8px 22px rgba(0,0,0,0.35), 0 0 16px {acc}18;
  }}
  .mchip b {{ color: {acc}; text-shadow: 0 0 10px {acc}66; }}
  /* ---------- trap ---------- */
  .trap-duo {{ display: grid; grid-template-columns: 1fr 1fr; gap: {int(18*sc)}px; }}
  .trap-card {{
    border-radius: {int(18*sc)}px; padding: {int(22*sc)}px {int(22*sc)}px {int(20*sc)}px;
    border: 1.6px solid; position: relative; overflow: hidden;
  }}
  .trap-wrong {{
    border-color: rgba(244,63,94,0.5);
    background: linear-gradient(165deg, rgba(80,16,32,0.55), rgba(30,8,18,0.7));
    box-shadow: 0 14px 34px rgba(244,63,94,0.12);
  }}
  .trap-right {{
    border-color: rgba(52,211,153,0.5);
    background: linear-gradient(165deg, rgba(8,60,44,0.55), rgba(6,30,24,0.7));
    box-shadow: 0 14px 34px rgba(52,211,153,0.12);
  }}
  .trap-tag {{ font-size: {int(18*sc)}px; font-weight: 900; letter-spacing: 1.6px; margin-bottom: {int(12*sc)}px; }}
  .trap-wrong .trap-tag {{ color: #FB7185; text-shadow: 0 0 10px rgba(251,113,133,0.6); }}
  .trap-right .trap-tag {{ color: #34D399; text-shadow: 0 0 10px rgba(52,211,153,0.6); }}
  .trap-txt {{ font-size: {int(22*sc)}px; line-height: 1.55; color: #E8EEF9; }}
  .big-trap {{
    text-align: center; font-size: {int(36*sc)}px; font-weight: 900; line-height: 1.32;
    color: #FCA5A5;
    text-shadow: 0 0 26px rgba(244,63,94,0.4), 0 6px 20px rgba(0,0,0,0.6);
    letter-spacing: -0.3px;
  }}
  /* ---------- takeaway ---------- */
  .take-list {{ display: flex; flex-direction: column; gap: {int(13*sc)}px; }}
  .titem {{
    display: flex; align-items: center; gap: {int(16*sc)}px;
    background: linear-gradient(165deg, rgba(22,40,76,0.95), rgba(12,24,48,0.95));
    border: 1.6px solid rgba(148,163,184,0.24);
    border-radius: {int(16*sc)}px; padding: {int(15*sc)}px {int(20*sc)}px;
    font-size: {int(23*sc)}px; font-weight: 700; color: #F1F5F9;
    box-shadow: 0 8px 20px rgba(0,0,0,0.3);
  }}
  .titem .chk {{
    flex: 0 0 auto; width: {int(34*sc)}px; height: {int(34*sc)}px; border-radius: 10px;
    border: 2.4px solid {acc}; display: grid; place-items: center;
    color: {acc}; font-weight: 900; font-size: {int(21*sc)}px;
    background: {acc}14; box-shadow: 0 0 12px {acc}33;
  }}
  /* ---------- flow ---------- */
  .flow-row {{ display: flex; align-items: center; justify-content: center; gap: {int(10*sc)}px; flex-wrap: wrap; }}
  .fstep {{
    padding: {int(13*sc)}px {int(18*sc)}px; border-radius: 12px;
    background: linear-gradient(170deg, rgba(56,189,248,0.16), rgba(56,189,248,0.05));
    border: 1.6px solid {acc}66; color: #fff;
    font-family: Consolas, monospace; font-size: {int(19*sc)}px; font-weight: 800;
    box-shadow: 0 0 14px {acc}22, inset 0 1px 0 rgba(255,255,255,0.12);
  }}
  .farrow {{ color: {acc}; font-weight: 900; font-size: {int(24*sc)}px; text-shadow: 0 0 10px {acc}; }}
  .footer-pill {{
    align-self: center; padding: {int(13*sc)}px {int(32*sc)}px; border-radius: 999px;
    background: rgba(10,18,36,0.85); border: 2px solid {acc}aa;
    backdrop-filter: blur(8px);
    color: #FFFFFF; font-size: {int(23*sc)}px; font-weight: 800; text-align: center;
    box-shadow: 0 0 22px {acc}33, 0 10px 26px rgba(0,0,0,0.4);
  }}
</style>
</head>
<body>
  <div class="orb a"></div>
  <div class="orb b"></div>
  <div class="grid-bg"></div>
  <div class="root">
    <div class="seg-bar">{seg_html}</div>
    <div class="top-row">
      <div class="wm-pill">{wm_html}</div>
      <div class="hud-pill">{hud_pill}</div>
    </div>
    <div class="headline">{h_w} <span class="acc">{h_a}</span></div>
    <div class="stage" id="sqlStage"></div>
    {f'<div class="footer-pill" id="footerPill">{footer}</div>' if footer else ''}
  </div>

<script>
  const ST = {json.dumps(safe_state, ensure_ascii=False)};
  const vd = ST.vd || {{}};
  const acc = ST.acc || '#38BDF8';
  const stage = document.getElementById('sqlStage');
  const esc = (s) => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

  // ---------- syntax highlight ----------
  function hlSQL(src) {{
    let s = esc(src);
    s = s.replace(/(--[^\\n<]*)/g, '<span class="tok-com">$1</span>');
    s = s.replace(/\\b(SELECT|FROM|WHERE|GROUP BY|HAVING|ORDER BY|LIMIT|JOIN|LEFT|RIGHT|FULL|INNER|OUTER|ON|AS|AND|OR|NOT|NULL|IS|IN|BETWEEN|LIKE|CASE|WHEN|THEN|ELSE|END|WITH|UNION|ALL|DISTINCT|COUNT|SUM|AVG|MIN|MAX|ROW_NUMBER|RANK|DENSE_RANK|LAG|LEAD|OVER|PARTITION|BY|MERGE|INTO|USING|MATCHED|THEN|UPDATE|INSERT|VALUES|SET|BEGIN|COMMIT|ROLLBACK|CREATE|INDEX|EXPLAIN|ANALYZE|COALESCE|NULLIF|DESC|ASC)\\b/gi,
      '<span class="tok-kw">$1</span>');
    s = s.replace(/('[^']*')/g, '<span class="tok-str">$1</span>');
    s = s.replace(/\\b(\\d+(?:\\.\\d+)?)\\b/g, '<span class="tok-num">$1</span>');
    s = s.replace(/\\b([A-Za-z_]\\w*)(?=\\()/g, '<span class="tok-fn">$1</span>');
    return s;
  }}

  function el(cls, htmlStr) {{
    const d = document.createElement('div');
    d.className = cls;
    d.innerHTML = htmlStr;
    stage.appendChild(d);
    return d;
  }}

  function buildHook() {{
    const trap = esc(vd.trap_line || vd.trap_right || vd.headline_accent || '');
    el('panel', `
      <div class="kicker-tag">${{esc(vd.kicker || 'INTERVIEW TRAP ALERT')}}</div>
      <div class="big-trap">${{trap}}</div>
      <div class="metric-row" style="justify-content:center;">
        <div class="mchip">🎯 <b>${{esc(vd.blueprint_label || 'SQL TOPIC')}}</b></div>
        <div class="mchip">⚡ <b>30-SEC</b> FIX</div>
        <div class="mchip">🏆 <b>INTERVIEW</b> READY</div>
      </div>`);
  }}

  function buildTheory() {{
    const items = vd.items || [];
    let inner = `<div class="kicker-tag">${{esc(vd.kicker || 'CONCEPT DECODED')}}</div>`;
    if (items.length) {{
      inner += '<div class="card-grid">' + items.slice(0,3).map(it => `
        <div class="tcard"><div class="tt">${{esc(it.title || '')}}</div>
        <div class="td">${{esc(it.desc || '')}}</div>
        <span class="badge">${{esc(it.badge || 'NOTE')}}</span></div>`).join('') + '</div>';
    }} else {{
      inner += `<div class="tcard" style="grid-column:1/-1;"><div class="td" style="font-size:25px;">${{esc(vd.trap_right || vd.sql || '')}}</div></div>`;
    }}
    el('panel', inner);
  }}

  function buildEditor() {{
    const sql = String(vd.sql || '');
    el('panel', `
      <div class="kicker-tag">${{esc(vd.kicker || 'LIVE QUERY EDITOR')}}</div>
      <div class="editor">
        <div class="editor-bar">
          <span class="dot" style="background:#F43F5E;color:#F43F5E"></span>
          <span class="dot" style="background:#FBBF24;color:#FBBF24"></span>
          <span class="dot" style="background:#34D399;color:#34D399"></span>
          <span class="ed-title">query.sql — nanopro-studio</span>
          <span class="run-badge">▶ RUN</span>
        </div>
        <div class="ed-body">
          <div class="scanline"></div>
          <div class="ln" id="lnCol"></div>
          <div class="code-col"><code id="sqlCode"></code><span class="caret" id="sqlCaret"></span></div>
        </div>
      </div>`);
    const lines = sql.split('\\n').length;
    const lnEl = document.getElementById('lnCol');
    if (lnEl) lnEl.innerHTML = Array.from({{length: lines}}, (_, i) => i + 1).join('<br>');
    window.__sqlFull = hlSQL(sql);
    window.__sqlRawLen = sql.length;
    window.__sqlEl = document.getElementById('sqlCode');
    window.__caretEl = document.getElementById('sqlCaret');
    if (window.__sqlEl) window.__sqlEl.innerHTML = '';
  }}

  function buildResult() {{
    const heads = vd.result_headers || ['col_a','col_b','result'];
    const rows = vd.result_rows || [];
    const hl = new Set(vd.highlight_rows || []);
    let tbl = '<table class="sql-out"><thead><tr>' + heads.map(h => `<th>${{esc(h)}}</th>`).join('') + '</tr></thead><tbody>';
    rows.forEach((r, i) => {{
      const cells = (r || []).map(c => {{
        const s = String(c ?? '');
        return s === 'NULL' ? `<span class="null-cell">NULL</span>` : esc(s);
      }}).join('');
      tbl += `<tr class="${{hl.has(i) ? 'hl' : ''}}">${{cells}}</tr>`;
    }});
    tbl += '</tbody></table>';
    const chips = (vd.result_metrics || []).map(m => `<div class="mchip">${{esc(m)}}</div>`).join('');
    el('panel', `<div class="kicker-tag">${{esc(vd.kicker || 'LIVE OUTPUT — RESULT SET')}}</div>${{tbl}}${{chips ? '<div class="metric-row" style="margin-top:16px;">' + chips + '</div>' : ''}}`);
  }}

  function buildTrap() {{
    el('panel', `
      <div class="kicker-tag" style="color:#FB7185;border-color:#F43F5E55;background:rgba(244,63,94,0.10);">⚠ INTERVIEW TRAP ZONE</div>
      <div class="trap-duo">
        <div class="trap-card trap-wrong">
          <div class="trap-tag">✕ POPULAR MISTAKE</div>
          <div class="trap-txt">${{esc(vd.trap_wrong || 'Generic mistake')}}</div>
        </div>
        <div class="trap-card trap-right">
          <div class="trap-tag">✓ PRO ANSWER</div>
          <div class="trap-txt">${{esc(vd.trap_right || 'Correct approach')}}</div>
        </div>
      </div>`);
  }}

  function buildTakeaway() {{
    const pts = vd.takeaway_points || [];
    const list = pts.length ? pts : [vd.trap_right || 'Practice this pattern'];
    el('panel', `
      <div class="kicker-tag">✓ TAKEAWAY — CRACKED</div>
      <div class="take-list">${{list.slice(0,4).map(p => `<div class="titem"><span class="chk">✓</span><span>${{esc(p)}}</span></div>`).join('')}}</div>`);
  }}

  function buildTheoryFlow() {{
    const steps = vd.flow_steps || [];
    if (!steps.length) return buildTheory();
    el('panel', `<div class="kicker-tag">${{esc(vd.kicker || 'EXECUTION FLOW')}}</div>
      <div class="flow-row">${{steps.map((s,i) => `${{i?'<span class="farrow">→</span>':''}}<span class="fstep">${{esc(s)}}</span>`).join('')}}</div>
      <div class="tcard" style="margin-top:20px;"><div class="td">${{esc(vd.trap_right || '')}}</div></div>`);
  }}

  const builders = {{
    hook: buildHook,
    theory: buildTheoryFlow,
    editor: buildEditor,
    result: buildResult,
    trap: buildTrap,
    takeaway: buildTakeaway,
  }};
  stage.innerHTML = '';
  (builders[ST.phase] || buildHook)();

  const panels = stage.querySelectorAll('.panel');
  panels.forEach((p, i) => setTimeout(() => p.classList.add('on'), 140 + i * 180));

  // ---------- progress driver ----------
  let LP = 0, WP = 0;
  function applyProgress() {{
    if (window.__sqlEl && window.__sqlFull !== undefined) {{
      const total = window.__sqlFull.length;
      const shown = Math.floor(Math.min(1, Math.max(WP, LP)) * total);
      if (window.__sqlShown !== shown) {{
        window.__sqlShown = shown;
        window.__sqlEl.innerHTML = window.__sqlFull.slice(0, shown);
        if (window.__caretEl) window.__caretEl.style.display = shown >= total ? 'none' : 'inline-block';
      }}
    }}
  }}
  window.__setStudioProgress = function(wp, lp) {{
    WP = Number(wp) || 0; LP = Number(lp) || 0;
    applyProgress();
  }};
  applyProgress();
</script>
</body>
</html>"""


def render_sql_interview_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    format_ratio: str = "9:16",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
    fast_mode: bool = False,
) -> Path:
    """Renders FPS frames for the SQL Interview Pack via shared Chromium loop.

    Args:
        fast_mode: If True, overrides fps=24 and res_scale=1.0 for 1080p fast rendering (~5-10x faster).
    """
    if fast_mode:
        fps = 24
        res_scale = 1.0
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    w, h = spec["width"], spec["height"]
    duration = max(1.4, float(scene.get("duration", 4.5)))
    total_frames = max(18, int(round(duration * max(15, int(fps or VIDEO_FPS)))))
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        try:
            old.unlink()
        except Exception:
            pass

    html_doc = _build_sql_i_html(scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames
    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="wp_lp",
    ):
        return out_dir

    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (7, 17, 36))
    dr = ImageDraw.Draw(img)
    dr.text((64, 120), f"{vd.get('headline_white','')} {vd.get('headline_accent','')}", fill=(56, 189, 248))
    ext = "png" if str(frame_ext or "jpg").lower() == "png" else "jpg"
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.{ext}")
    return out_dir
