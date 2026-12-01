"""
Specialized 2026 Studio Visual Engines (V17, V18, V19, V21, V23, V24, V25, V26, V27, V28).

All 10 Studios render crisp 2026 dark-navy animated HTML5/SVG scenes via the shared
Chromium Playwright 4K/60FPS pipeline (`capture_studio_playwright_frames`), tightly locked
to spoken word timestamps (`compute_synced_visual_progress`).
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, GEMINI_API_KEY, GROQ_API_KEY, OUTPUT_DIR, VIDEO_FPS
from core.tone_engine import get_tone_profile

STUDIO_PRO_OPTIONS: List[Tuple[str, str]] = [
    ("v17_sql_simulator", "🧬 Studio V17 — SQL Joins, WHERE/HAVING, GROUP BY & Window Simulator (Row Match & Rank Highlights)"),
    ("v17_sql_groupby_xray", "🧬 Studio V17 — SQL GROUP BY & NULL X-Ray Arena (9:16 Vertical · Bucket Grouping + COUNT(*) vs COUNT(col) Race)"),
    ("v18_sql_xray_hub", "🧬 Studio V18 — SQL X-Ray Hub (9:16 Vertical · JOIN Trap + Window Ranks + Index Seek — 3-in-1 SQL Deep Dive)"),
    ("v19_sql_cte_subquery", "🧬 Studio V19 — SQL CTE vs SUBQUERY X-Ray Hub (9:16 Vertical · WITH Clause Power vs Nested Query Trap)"),
    ("v18_agent_loop", "🧠 Studio V18 — ReAct / LangGraph / MCP Agent Loop (Thought → MCP Tool → Observation → Answer)"),
    ("v19_storage_pruning", "🗄️ Studio V19 — DB & Parquet Storage Internals (B+ Tree, Micro-Partitions, Full Scan vs Pruning)"),
    ("v21_api_inspector", "🌐 Studio V21 — API, Webhook & MCP Inspector (Payload Diff, OAuth/JWT, Status Badges & Latency)"),
    ("v23_decision_tree", "🗺️ Studio V23 — Decision Tree & Trade-Off Navigator (ETL vs ELT, SQL vs NoSQL, Winner Badge)"),
    ("v24_editorial_cards", "📰 Studio V24 — Editorial Motion Cards & Myth-Buster (Kinetic Cards, Spotlight Quotes & Code Mistakes)"),
    ("v25_iceberg_lakehouse", "🧊 Studio V25 — Apache Iceberg V4, Snowflake & AWS (Single Copy → Multi-Engine + Cost/Pruning Meter)"),
    ("v26_multi_agent_ops", "🤖 Studio V26 — Autonomous Multi-Agent & MCP Guardrails (Plan → Tool → Policy/Audit → Verified Out)"),
    ("v27_cdc_contracts", "🔄 Studio V27 — Data Migration, CDC & Data Contracts (Source → Schema Contract → Zero-Downtime Sync)"),
    ("v28_semantic_eval_hub", "⚙️ Studio V28 — Python, SQL, Analytics, DS & SE Hub (Semantic Layer + Vector Flow + Eval Pass Badges)"),
]

STUDIO_PRO_KEYS = tuple(k for k, _ in STUDIO_PRO_OPTIONS)

_ACCENT_HEX = {
    "cyan": "#38BDF8",
    "emerald": "#34D399",
    "amber": "#FBBF24",
    "rose": "#F43F5E",
    "purple": "#C084FC",
    "blue": "#60A5FA",
}


def _studio_pro_label(mode_key: str) -> str:
    for k, lbl in STUDIO_PRO_OPTIONS:
        if k == mode_key:
            return lbl.split("(")[0].strip()
    return mode_key


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _build_fallback_scenes(topic: str, mode_key: str, tone: str, watermark: str, cta_keyword: str) -> List[Dict[str, Any]]:
    clean_t = str(topic or "Modern System Architecture").strip()[:54]
    short_t = " ".join(clean_t.split()[:4]) or "System"
    cta = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_keyword.strip() else "Save & follow for more!"

    if mode_key == "v17_sql_simulator":
        return [
            {
                "role": "hook",
                "narration": f"अरे रुको... {short_t} में लोग JOIN और WHERE को एक ही समझ लेते हैं, और वहीं पूरा result गलत हो जाता है!",
                "visual_data": {
                    "hud_pill": "SQL EXECUTION TRAP", "headline_white": "JOIN vs WHERE", "headline_accent": "Row Trap!", "accent_color": "rose",
                    "sql_clause": "SELECT u.name, COUNT(o.id) FROM users u LEFT JOIN orders o ON u.id = o.uid WHERE o.amt > 500;",
                    "left_rows": ["u1 | Aarav", "u2 | Priya", "u3 | Rohan"],
                    "right_rows": ["o1 | u1 | 900", "o2 | u1 | 200", "o3 | NULL"],
                    "match_indices": [0], "dropped_indices": [1, 2],
                    "result_badge": "WHERE killed NULL rows!", "metric": "LEFT JOIN Broken",
                    "footer_note": "WHERE runs AFTER the JOIN and removes NULL rows!",
                },
            },
            {
                "role": "solution",
                "narration": "सही तरीका देखो... filter condition को ON या HAVING में रखो, और Window function से exact rank निकालो!",
                "visual_data": {
                    "hud_pill": "PRO SQL FLOW", "headline_white": "ON + GROUP BY", "headline_accent": "DENSE_RANK()", "accent_color": "emerald",
                    "sql_clause": "LEFT JOIN orders o ON u.id=o.uid AND o.amt>500 ... DENSE_RANK() OVER(ORDER BY total DESC)",
                    "left_rows": ["u1 | Aarav (#1)", "u2 | Priya (#2)", "u3 | Rohan (#3)"],
                    "right_rows": ["amt: 900 ✓", "amt: 0 (kept!)", "amt: 0 (kept!)"],
                    "match_indices": [0, 1, 2], "dropped_indices": [],
                    "result_badge": "All 3 Users Preserved ✓", "metric": "100% Accurate Rank",
                    "footer_note": cta,
                },
            },
        ]

    if mode_key == "v17_sql_groupby_xray":
        # Data-driven config: swap table_name / group_col / target_col / rows to reuse this engine
        # for COUNT(DISTINCT), SUM(), AVG() walkthroughs.
        cfg = {
            "table_name": "employees",
            "columns": ["emp_id", "dept", "bonus"],
            "group_col": "dept",
            "target_col": "bonus",
            # (emp_id, dept, bonus)  — bonus NULL on rows 2, 4, 5
            "rows": [
                [1, "IT", 5000],
                [2, "IT", None],
                [3, "IT", 3000],
                [4, "SALES", None],
                [5, "SALES", None],
                [6, "SALES", 4000],
            ],
            "null_indices": [1, 3, 4],
        }
        return [
            {
                "role": "hook",
                "narration": "Is employees table mein 6 rows hain, lekin 3 jagah bonus NULL hai! Yahi sabse bada SQL trap hai.",
                "visual_data": {
                    "phase": "trap",
                    "hud_pill": "STUDIO V17 • SQL X-RAY ARENA",
                    "headline_white": "COUNT(*) vs", "headline_accent": "COUNT(bonus)", "accent_color": "cyan",
                    "table_name": cfg["table_name"], "columns": cfg["columns"],
                    "rows": cfg["rows"], "null_indices": cfg["null_indices"],
                    "callout": "⚠️ NULL = Empty / Missing Value!",
                    "footer_note": "3 bonus cells are NULL — this is the trap!",
                },
            },
            {
                "role": "problem",
                "narration": "GROUP BY dept chalte hi SQL saari rows ko unke department buckets mein magnetically sort kar deta hai!",
                "visual_data": {
                    "phase": "groupby",
                    "hud_pill": "MAGNETIC GROUP BY",
                    "headline_white": "GROUP BY dept", "headline_accent": "Buckets", "accent_color": "cyan",
                    "sql_clause": "SELECT dept, COUNT(*), COUNT(bonus) FROM employees GROUP BY dept;",
                    "group_col": cfg["group_col"],
                    "buckets": [
                        {"name": "IT", "color": "cyan", "rows": [r for r in cfg["rows"] if r[1] == "IT"]},
                        {"name": "SALES", "color": "purple", "rows": [r for r in cfg["rows"] if r[1] == "SALES"]},
                    ],
                    "footer_note": "Every row magnetically drops into its dept bucket!",
                },
            },
            {
                "role": "solution",
                "narration": "COUNT(*) poori row ko dekhta hai. Row exist karti hai? Toh bonus NULL hone par bhi +1 count karega!",
                "visual_data": {
                    "phase": "count_star",
                    "hud_pill": "ARENA A • COUNT(*)",
                    "headline_white": "COUNT(*)", "headline_accent": "Counts Every Row", "accent_color": "emerald",
                    "sub": "Scans Entire Row Existence (Includes NULLs)",
                    "rows": cfg["rows"], "null_indices": cfg["null_indices"],
                    "counts": {"IT": 3, "SALES": 3, "TOTAL": 6},
                    "footer_note": "Row exists → +1, even when bonus is NULL!",
                },
            },
            {
                "role": "cta",
                "narration": "Lekin COUNT(bonus) sirf bonus column check karta hai — aur NULL dekhte hi SKIP kar deta hai! Yahi hai asli farak.",
                "visual_data": {
                    "phase": "count_col",
                    "hud_pill": "ARENA B • COUNT(bonus)",
                    "headline_white": "COUNT(bonus)", "headline_accent": "Skips NULLs", "accent_color": "purple",
                    "sub": "Inspects ONLY 'bonus' Column (Skips NULLs)",
                    "rows": cfg["rows"], "null_indices": cfg["null_indices"], "target_col": "bonus",
                    "counts": {"IT": 2, "SALES": 1, "TOTAL": 3},
                    "verdict": [
                        {"dept": "IT", "star": 3, "col": 2},
                        {"dept": "SALES", "star": 3, "col": 1},
                        {"dept": "TOTAL ROWS", "star": 6, "col": 3},
                    ],
                    "takeaway": "COUNT(*) = All Rows  |  COUNT(col) = Non-NULL Values Only",
                    "footer_note": "COUNT(col) skips every NULL — that is the real difference.",
                },
            },
        ]

    if mode_key == "v18_sql_xray_hub":
        return [
            {
                "role": "hook",
                "narration": "SQL ke 3 sabse bade traps ek hi reel mein — JOIN ka NULL jaal, Window Functions ka rank farak, aur Index ke bina full table scan!",
                "visual_data": {
                    "chapter": "overview",
                    "hud_pill": "STUDIO V18 • SQL X-RAY HUB",
                    "headline_white": "3 SQL Traps,", "headline_accent": "1 X-Ray View", "accent_color": "cyan",
                    "topics": [
                        {"tag": "01", "title": "JOIN X-RAY", "desc": "INNER JOIN rows bina match ke silently delete!", "color": "cyan"},
                        {"tag": "02", "title": "WINDOW RANKS", "desc": "ROW_NUMBER vs RANK vs DENSE_RANK — ties alag behave!", "color": "amber"},
                        {"tag": "03", "title": "INDEX SEEK", "desc": "B+ Tree = 1 block read, Full Scan = 8 blocks!", "color": "emerald"},
                    ],
                    "footer_note": "Ab teeno chapters dekhte hain — JOIN, WINDOW, INDEX!",
                },
            },
            {
                "role": "problem",
                "narration": "Pehla trap: users aur orders JOIN karo. INNER JOIN sirf matching rows rakhta hai — Priya aur Rohan gayab! LEFT JOIN unhe NULL ke saath bachata hai.",
                "visual_data": {
                    "chapter": "joins",
                    "hud_pill": "CH 01 • JOIN X-RAY",
                    "headline_white": "INNER vs LEFT", "headline_accent": "JOIN Trap", "accent_color": "cyan",
                    "sql_clause": "SELECT u.name, o.amount FROM users u LEFT JOIN orders o ON u.id = o.uid;",
                    "left_title": "USERS", "right_title": "ORDERS",
                    "left_rows": [["u1", "Aarav"], ["u2", "Priya"], ["u3", "Rohan"]],
                    "right_rows": [["o1", "u1", "900"], ["o2", "u1", "200"]],
                    "matched_pairs": [[0, 0], [0, 1]],
                    "inner_keeps": 1, "left_keeps": 3, "null_rows": 2,
                    "footer_note": "INNER JOIN = matches only · LEFT JOIN = sab rows + NULL pad",
                },
            },
            {
                "role": "solution",
                "narration": "Doosra trap: sales tie hone par teen ranking functions teen alag jawab dete hain — ROW_NUMBER har row ko unique number deta hai, RANK gaps banata hai, DENSE_RANK gapless rehta hai!",
                "visual_data": {
                    "chapter": "windows",
                    "hud_pill": "CH 02 • WINDOW RANKS",
                    "headline_white": "ROW vs RANK vs", "headline_accent": "DENSE_RANK", "accent_color": "amber",
                    "sql_clause": "ROW_NUMBER() | RANK() | DENSE_RANK() OVER (ORDER BY sales DESC)",
                    "win_rows": [
                        ["Aarav", 900, 1, 1, 1],
                        ["Priya", 900, 2, 1, 1],
                        ["Rohan", 500, 3, 3, 2],
                        ["Meera", 500, 4, 3, 2],
                        ["Dev", 300, 5, 5, 3],
                    ],
                    "footer_note": "Tie = same rank for RANK/DENSE · ROW_NUMBER hamesha unique!",
                },
            },
            {
                "role": "cta",
                "narration": "Teesra trap: bina Index ke query poore 8 blocks scan karti hai — 18 second! B+ Tree Index ke saath sirf 1 block chhoo kar 0.4 millisecond mein answer!",
                "visual_data": {
                    "chapter": "indexes",
                    "hud_pill": "CH 03 • INDEX SEEK",
                    "headline_white": "Full Scan vs", "headline_accent": "B+ Tree Seek", "accent_color": "emerald",
                    "sql_clause": "SELECT * FROM employees WHERE emp_id = 7;",
                    "blocks": [("B01", "JAN"), ("B02", "FEB"), ("B03", "MAR"), ("B04", "APR"), ("B05", "MAY"), ("B06", "JUN"), ("B07", "JUL"), ("B08", "AUG")],
                    "hit_index": 5,
                    "full_metric": "8/8 BLOCKS · 18.4s", "seek_metric": "1/8 BLOCKS · 0.4ms",
                    "footer_note": "Index = seedha block, Full Scan = har block padhna padega!",
                },
            },
        ]

    if mode_key == "v19_sql_cte_subquery":
        return [
            {
                "role": "hook",
                "narration": "SQL mein same data do tarike se nikal sakte ho — WITH clause (CTE) ya andar nested SUBQUERY! Don ka farak samajhna interview mein game-changer hai!",
                "visual_data": {
                    "chapter": "overview", "step_label": "01", "section_label": "THE 2 WAYS",
                    "hud_pill": "STUDIO V19 • SQL CTE vs SUBQUERY",
                    "headline_white": "CTE vs", "headline_accent": "SUBQUERY", "accent_color": "cyan",
                    "topics": [
                        {"tag": "01", "title": "CTE POWER", "desc": "WITH clause — named temp tables, reusable!", "color": "emerald"},
                        {"tag": "02", "title": "SUBQUERY TRAP", "desc": "Nested query — har row pe dubara run hoti hai!", "color": "amber"},
                        {"tag": "03", "title": "VERDICT", "desc": "Complex multi-step → CTE · simple one-off → subquery!", "color": "purple"},
                    ],
                    "footer_note": "Ab dono approaches X-Ray mein dekhenge!",
                },
            },
            {
                "role": "problem",
                "narration": "Pehle CTE dekho — WITH regional AS likho, ek baar banao, phir jitni baar chahiye naam se use karo! Query readable aur fast!",
                "visual_data": {
                    "chapter": "cte", "step_label": "02", "section_label": "CTE DEEP DIVE",
                    "hud_pill": "CH 01 • CTE POWER",
                    "headline_white": "WITH = Named", "headline_accent": "Temp Table", "accent_color": "emerald",
                    "sql_clause": "WITH regional AS (SELECT * FROM emp WHERE region='WEST') SELECT dept, COUNT(*) FROM regional GROUP BY dept;",
                    "steps": [
                        ["01", "WITH regional AS (", "define once"],
                        ["02", "SELECT * FROM emp WHERE", "filter inside"],
                        [")", "cte_name ready", "NAMED!"],
                    ],
                    "result_rows": [["IT", "4 emps", "₹42k"], ["SALES", "3 emps", "₹28k"], ["HR", "2 emps", "₹15k"]],
                    "footer_note": "CTE = execute once, reuse anywhere in query!",
                },
            },
            {
                "role": "solution",
                "narration": "Ab SUBQUERY trap — SELECT ke andar hi SELECT! Problem: scalar subquery har row ke liye DUBARA execute hoti hai — 1000 rows = 1000 baar!",
                "visual_data": {
                    "chapter": "subquery", "step_label": "03", "section_label": "SUBQUERY TRAP",
                    "hud_pill": "CH 02 • SUBQUERY TRAP",
                    "headline_white": "Nested SELECT =", "headline_accent": "Slow", "accent_color": "amber",
                    "sql_clause": "SELECT name, sal FROM emp WHERE sal > (SELECT AVG(sal) FROM emp);",
                    "outer_label": "OUTER: sal > AVG",
                    "inner_sql": "SELECT AVG(sal) FROM emp",
                    "checks": [
                        ["ROW 1", "Aarav > AVG?", "SUBQUERY RUN #1"],
                        ["ROW 2", "Priya > AVG?", "SUBQUERY RUN #2"],
                        ["ROW 1000", "Dev > AVG?", "SUBQUERY RUN #1000!"],
                    ],
                    "footer_note": "Scalar subquery = per-row re-execution — CTE se bahut slow!",
                },
            },
            {
                "role": "cta",
                "narration": "Final rule yaad rakho — multi-step ya reuse wali query ke liye CTE use karo (readable + fast). Sirf ek simple one-off filter ke liye subquery theek hai!",
                "visual_data": {
                    "chapter": "verdict", "step_label": "04", "section_label": "WHICH ONE?",
                    "hud_pill": "CH 03 • FINAL VERDICT",
                    "headline_white": "CTE vs SUBQUERY", "headline_accent": "Verdict", "accent_color": "purple",
                    "sql_clause": "WITH x AS (...) ... = CTE  |  SELECT ... WHERE x > (SELECT ...) = SUBQUERY",
                    "compare_cols": [
                        ["CTE (WITH)", "USE THIS", "multi-step · reusable · readable"],
                        ["SUBQUERY", "ONE-OFF OK", "simple filter · no name needed"],
                        ["GOLDEN RULE", "CTE > SUBQ", "complex query = CTE wins"],
                    ],
                    "footer_note": "CTE = professional · Subquery = quick & dirty!",
                },
            },
        ]

    if mode_key == "v18_agent_loop":
        return [
            {
                "role": "hook",
                "narration": f"सिर्फ ChatGPT को prompt देने से {short_t} production-ready नहीं बनता... असली AI Agent एक Think-Tool-Observe loop चलाता है!",
                "visual_data": {
                    "hud_pill": "REACT / LANGGRAPH", "headline_white": "Single Prompt vs", "headline_accent": "Agent Loop.", "accent_color": "cyan",
                    "active_step": 1,
                    "steps": [
                        ("1. THOUGHT", "Need live DB lag & schema metrics"),
                        ("2. MCP TOOL", "call mcp.query_warehouse(table='L2')"),
                        ("3. OBSERVE", "lag=0.8s, 4 partitions pruned"),
                        ("4. ANSWER", "Verified root-cause + fix emitted ✓"),
                    ],
                    "trace_line": "loop_iter=2 | tool_calls=2 | hallucination=0%", "metric": "LangGraph + MCP",
                    "footer_note": "Observation grounds the next reasoning step!",
                },
            },
            {
                "role": "solution",
                "narration": f"हर iteration में MCP tool real data लाता है, LangGraph state verify करता है, और तभी final answer निकलता है — {cta}",
                "visual_data": {
                    "hud_pill": "LOOP VERIFIED", "headline_white": "4-Node MCP", "headline_accent": "State Cycle.", "accent_color": "emerald",
                    "active_step": 3,
                    "steps": [
                        ("1. THOUGHT", "Plan verified sub-tasks"),
                        ("2. MCP TOOL", "Typed JSON schema call"),
                        ("3. OBSERVE", "Assert tool output non-empty"),
                        ("4. ANSWER", "Final response grounded in tool data ✓"),
                    ],
                    "trace_line": "state=CONVERGED | grounded=True | p99=420ms", "metric": "99.4% Grounded",
                    "footer_note": cta,
                },
            },
        ]

    if mode_key == "v19_storage_pruning":
        return [
            {
                "role": "problem",
                "narration": f"{short_t} में बिना Partition Key और Zone Map के query पूरे 1,000 GB blocks scan करती है... बिल भी बढ़ता है और speed भी मरती है!",
                "visual_data": {
                    "hud_pill": "STORAGE FULL SCAN", "headline_white": "Full Table Scan", "headline_accent": "Kills Speed!", "accent_color": "rose",
                    "scan_mode": "full",
                    "query_box": "WHERE event_date = '2026-11-27'  (No Partition / No Index)",
                    "blocks": [("B01", "Jan"), ("B02", "Feb"), ("B03", "Mar"), ("B04", "Apr"), ("B05", "May"), ("B06", "Nov ✓"), ("B07", "Jul"), ("B08", "Aug")],
                    "scanned_indices": [0, 1, 2, 3, 4, 5, 6, 7],
                    "left_metric": "8/8 Blocks Scanned", "right_metric": "18.4s · High Cost",
                    "footer_note": "Full Scan reads 100% Parquet / B+ Tree pages!",
                },
            },
            {
                "role": "solution",
                "narration": f"जैसे ही Min-Max metadata या B+ Tree pruning ऑन होती है, 95% blocks सीधे SKIP हो जाते हैं — और query 14x तेज़ चलती है! {cta}",
                "visual_data": {
                    "hud_pill": "MICRO-PARTITION PRUNING", "headline_white": "Min-Max Pruning", "headline_accent": "Skips 95% Data!", "accent_color": "emerald",
                    "scan_mode": "pruned",
                    "query_box": "Parquet RowGroup / Snowflake Micro-Partition ZoneMap: min='2026-11-01', max='2026-11-30'",
                    "blocks": [("B01", "SKIP"), ("B02", "SKIP"), ("B03", "SKIP"), ("B04", "SKIP"), ("B05", "SKIP"), ("B06", "MATCH ✓"), ("B07", "SKIP"), ("B08", "SKIP")],
                    "scanned_indices": [5],
                    "left_metric": "1/8 Blocks Scanned", "right_metric": "1.2s · 15x Faster",
                    "footer_note": cta,
                },
            },
        ]

    if mode_key == "v21_api_inspector":
        return [
            {
                "role": "hook",
                "narration": f"{short_t} में सिर्फ endpoint बनाना काफी नहीं... auth header, rate limit और payload contract टूटते ही API 401/429 फेंकती है!",
                "visual_data": {
                    "hud_pill": "API & MCP INSPECTOR", "headline_white": "Payload Diff &", "headline_accent": "Auth Guard.", "accent_color": "cyan",
                    "method": "POST", "endpoint": "/v1/mcp/tools/execute", "status_code": "200 OK", "latency": "38ms p99",
                    "auth_badge": "OAuth 2.1 + mTLS Token Valid ✓",
                    "diff_lines": [
                        ("- payload: { user: 'raw_string', retry: false }", "bad"),
                        ("+ payload: { user_id: 4092, idempotency_key: 'uuid' }", "good"),
                        ("+ headers: { Authorization: 'Bearer eyJ...', Trace: '9f2a' }", "good"),
                    ],
                    "footer_note": "Idempotency key + OAuth scope stops duplicate webhooks!",
                },
            },
            {
                "role": "solution",
                "narration": f"Strict schema validation, webhook signature verification और retry backoff के साथ API zero-error चलती है — {cta}",
                "visual_data": {
                    "hud_pill": "WEBHOOK VERIFIED", "headline_white": "Zero-Retry-Storm", "headline_accent": "API Design.", "accent_color": "emerald",
                    "method": "POST", "endpoint": "/webhooks/events/verified", "status_code": "200 OK", "latency": "19ms p99",
                    "auth_badge": "HMAC-SHA256 Signature + Schema Pass ✓",
                    "diff_lines": [
                        ("- status: 429 Too Many Requests (blind retry loop)", "bad"),
                        ("+ status: 200 OK (exponential backoff + DLQ)", "good"),
                        ("+ contract: schema_v3 validated before queue", "good"),
                    ],
                    "footer_note": cta,
                },
            },
        ]

    if mode_key == "v23_decision_tree":
        return [
            {
                "role": "hook",
                "narration": f"{short_t} में कौनसा architecture चुनें? हर जगह एक ही tool ठोकने से cost फटती है — ये 20-second decision tree देखो!",
                "visual_data": {
                    "hud_pill": "DECISION MATRIX", "headline_white": "ETL vs ELT vs", "headline_accent": "Streaming?", "accent_color": "amber",
                    "root_q": "IF Latency Required < 5 Seconds?",
                    "yes_branch": ("YES → STREAMING CDC", "Kafka / Flink / DMS", True),
                    "no_branch": ("NO → CLOUD ELT", "S3 + Snowflake / dbt", False),
                    "matrix": [("Throughput", "100k msg/s", "Batch GB/hr"), ("Freshness", "Sub-second", "15m – 24h"), ("Ops Cost", "Medium", "Low")],
                    "winner": "WINNER: STREAMING CDC (Real-Time) ✓",
                    "footer_note": cta,
                },
            },
            {
                "role": "solution",
                "narration": f"ACID transactions और structured joins चाहिए तो SQL चुनें, massive unstructured scale चाहिए तो NoSQL + Lakehouse — {cta}",
                "visual_data": {
                    "hud_pill": "FINAL PICK", "headline_white": "SQL vs NoSQL", "headline_accent": "Final Pick.", "accent_color": "emerald",
                    "root_q": "IF Strict ACID & Multi-Table Joins?",
                    "yes_branch": ("YES → RELATIONAL SQL", "Postgres / Snowflake", True),
                    "no_branch": ("NO → NOSQL / KV", "DynamoDB / Redis", False),
                    "matrix": [("Consistency", "ACID Strong", "Eventual / Tunable"), ("Schema", "Enforced", "Flexible JSON"), ("Best For", "Ledger & BI", "Session & Feeds")],
                    "winner": "PICK BASED ON ACCESS PATTERN ✓",
                    "footer_note": cta,
                },
            },
        ]

    if mode_key == "v24_editorial_cards":
        return [
            {
                "role": "hook",
                "narration": f"90% developers {short_t} में एक ही classic coding mistake करते हैं — और interview में यहीं पकड़े जाते हैं!",
                "visual_data": {
                    "hud_pill": "MYTH-BUSTER SPOTLIGHT", "headline_white": "Stop This", "headline_accent": "Coding Myth!", "accent_color": "rose",
                    "quote": f'"{short_t} works fine in local testing — until 10x traffic hits production."',
                    "wrong_card": ("THE MYTH / MISTAKE", "Manual sync loops, unindexed lookups & zero backpressure"),
                    "right_card": ("PRO PATTERN", "Batch / indexed execution, async queues & observable SLAs"),
                    "metric": "100x More Reliable",
                    "footer_note": "Production tests what local toys hide!",
                },
            },
            {
                "role": "solution",
                "narration": f"बस यह 2 editorial principles अपनाओ और आपका system और interview दोनों rock-solid हो जाएंगे — {cta}",
                "visual_data": {
                    "hud_pill": "EDITORIAL TAKEAWAY", "headline_white": "Clean Engineering", "headline_accent": "Standard.", "accent_color": "emerald",
                    "quote": '"Simplicity + observability beats clever hacks in every real system."',
                    "wrong_card": ("AVOID BLIND COMPLEXITY", "Over-engineered layers with zero alerts"),
                    "right_card": ("SHIP VERIFIED PATTERNS", "Clear contracts, bounded retries & fast rollback"),
                    "metric": "99.99% Uptime",
                    "footer_note": cta,
                },
            },
        ]

    if mode_key == "v25_iceberg_lakehouse":
        return [
            {
                "role": "hook",
                "narration": f"एक ही data की 4 अलग copies बनाकर Snowflake, Spark और Athena का बिल क्यों भरना? Apache Iceberg V4 एक single copy से सबको चलाता है!",
                "visual_data": {
                    "hud_pill": "ICEBERG V4 LAKEHOUSE", "headline_white": "One Data Copy.", "headline_accent": "Every Engine.", "accent_color": "cyan",
                    "catalog_title": "APACHE ICEBERG V4 CATALOG + S3 PARQUET",
                    "catalog_sub": "Atomic Snapshots · Deletion Vectors · Partition Evolution",
                    "engines": [("❄️ SNOWFLAKE", "Direct Iceberg Read"), ("⚡ APACHE SPARK", "Zero-Copy Write/ML"), ("🔍 TRINO / ATHENA", "Ad-Hoc BI SQL")],
                    "cost_meter": "-72% Storage & Zero ETL Duplication", "pruning_pct": 91,
                    "footer_note": "Single open Parquet copy + multi-engine ACID transactions!",
                },
            },
            {
                "role": "solution",
                "narration": f"Iceberg V4 के metadata pruning और deletion vectors से multi-engine queries blazing fast और cost-effective चलती हैं — {cta}",
                "visual_data": {
                    "hud_pill": "COST & PRUNING METER", "headline_white": "Zero Duplication", "headline_accent": "Lakehouse.", "accent_color": "emerald",
                    "catalog_title": "OPEN TABLE FORMAT (ICEBERG + AWS S3)",
                    "catalog_sub": "Time Travel · Schema Evolution · Partition Pruning",
                    "engines": [("❄️ SNOWFLAKE", "Read Snapshot v42"), ("🤖 AI / FEATURE STORE", "Read Parquet Vectors"), ("📊 BI DASHBOARD", "Sub-second Pruning")],
                    "cost_meter": "91% Files Pruned · 3.8x Lower Bill", "pruning_pct": 91,
                    "footer_note": cta,
                },
            },
        ]

    if mode_key == "v26_multi_agent_ops":
        return [
            {
                "role": "hook",
                "narration": f"Production AI Agents को बिना Policy Guard और Audit Check के सीधे DB/API देना खतरनाक है — {short_t} का असली 4-step pipeline देखो!",
                "visual_data": {
                    "hud_pill": "MULTI-AGENT + GUARD", "headline_white": "Autonomous Agents", "headline_accent": "With Guardrails.", "accent_color": "purple",
                    "stages": [
                        ("1. PLANNER AGENT", "Decomposes goal into safe sub-steps", "cyan"),
                        ("2. MCP TOOL CALLS", "SQL / Vector RAG / API Executors", "amber"),
                        ("3. POLICY & AUDIT", "PII Masking · RBAC · SQL Read-Only ✓", "emerald"),
                        ("4. VERIFIED OUTPUT", "Citation + schema check before user", "cyan"),
                    ],
                    "audit_badge": "ZERO UNSAFE WRITES · AUDIT TRAIL LOGGED",
                    "footer_note": "Never skip the Policy/Audit checkpoint before execution!",
                },
            },
            {
                "role": "solution",
                "narration": f"Planner + MCP Tools + Policy Audit Gate मिलकर 100% reliable और auditable AI output देते हैं — {cta}",
                "visual_data": {
                    "hud_pill": "PRODUCTION VERIFIED", "headline_white": "Auditable AI", "headline_accent": "Agent Ops.", "accent_color": "emerald",
                    "stages": [
                        ("1. ROUTER PLAN", "Select specialist agent + budget cap", "cyan"),
                        ("2. SANDBOXED MCP", "Timeout + least-privilege tokens", "amber"),
                        ("3. GUARD VERIFIER", "Fact ground >= 98% · Policy PASS ✓", "emerald"),
                        ("4. FINAL RESPONSE", "Clean answer + trace telemetry", "emerald"),
                    ],
                    "audit_badge": "SOC2 / ENTERPRISE SAFE AGENT LOOP ✓",
                    "footer_note": cta,
                },
            },
        ]

    if mode_key == "v27_cdc_contracts":
        return [
            {
                "role": "hook",
                "narration": f"{short_t} migration में अगर source team ने एक column बदल दिया, तो पूरा downstream warehouse रात को फट जाता है!",
                "visual_data": {
                    "hud_pill": "CDC + DATA CONTRACTS", "headline_white": "Schema Drift", "headline_accent": "Breaks ETL!", "accent_color": "rose",
                    "source_lbl": "SOURCE OLTP WAL", "contract_lbl": "SCHEMA CONTRACT GATE", "target_lbl": "CLOUD WAREHOUSE",
                    "checks": [("Type & Null Check", "PASS ✓"), ("Breaking Rename", "BLOCKED → DLQ ✗"), ("Lag SLA < 2s", "MONITORED")],
                    "sync_pct": 98, "downtime": "0ms Downtime",
                    "footer_note": "Data Contracts catch breaking schema changes before L2 breaks!",
                },
            },
            {
                "role": "solution",
                "narration": f"CDC Stream के बीच Schema Contract Gate और Shadow Parity Check लगाने से zero-downtime migration 100% safe होती है — {cta}",
                "visual_data": {
                    "hud_pill": "ZERO-DOWNTIME SYNC", "headline_white": "Contract-Safe", "headline_accent": "Live Migration.", "accent_color": "emerald",
                    "source_lbl": "ORACLE / RDS CDC", "contract_lbl": "CONTRACT REGISTRY ✓", "target_lbl": "SNOWFLAKE L0→L2",
                    "checks": [("Schema Contract v4", "VALIDATED ✓"), ("Row Count Parity", "100.00% MATCH ✓"), ("Cutover Switch", "0ms DOWNTIME ✓")],
                    "sync_pct": 100, "downtime": "0ms Downtime · Parity 100%",
                    "footer_note": cta,
                },
            },
        ]

    # v28_semantic_eval_hub (default & Python/SQL/Analytics/DS/SE hub)
    return [
        {
            "role": "hook",
            "narration": f"Data, AI और Software Engineering को जोड़ने का असली secret है: एक clean Semantic Layer, Feature/Vector flow और Automated Eval checks!",
            "visual_data": {
                "hud_pill": "FULL-STACK DATA/AI", "headline_white": "Semantic Layer +", "headline_accent": "Eval Gates.", "accent_color": "cyan",
                "layers": [
                    ("SEMANTIC & METRICS", "Single KPI definitions (SQL / dbt Metrics)"),
                    ("PYTHON + VECTOR FLOW", "Async pipelines, embeddings & feature transforms"),
                    ("AUTOMATED EVAL & CI", "Unit tests · Data quality · LLM eval passes"),
                ],
                "badges": [("UNIT TESTS", "14/14 PASS ✓"), ("SQL PARITY", "100% ✓"), ("AI EVAL", "96.8% ✓")],
                "footer_note": "Same metric definitions across BI, Python ML & AI Agents!",
            },
        },
        {
            "role": "solution",
            "narration": f"जब Semantic definitions, code tests और eval badges एक pipeline में जुड़ते हैं, तब production bugs 90% कम होते हैं — {cta}",
            "visual_data": {
                "hud_pill": "PRODUCTION BENCHMARK", "headline_white": "Unified DS, AI", "headline_accent": "& SE Flow.", "accent_color": "emerald",
                "layers": [
                    ("1. GOVERNED METRICS", "Zero conflicting revenue/churn numbers"),
                    ("2. FEATURE + VECTOR", "Real-time Python + Hybrid RAG embeddings"),
                    ("3. CONTINUOUS EVAL", "Regression gate blocks drift before deploy ✓"),
                ],
                "badges": [("PYTEST CI", "PASS ✓"), ("DATA DRIFT", "0.02 OK ✓"), ("LATENCY", "14ms p99 ✓")],
                "footer_note": cta,
            },
        },
    ]


def _generate_pro_llm(
    topic: str,
    mode_key: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[List[Dict[str, Any]]]:
    from core.studio_v2_director import _language_rule, _scene_count_guidance

    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "blueprint_whiteboard")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save & follow!"
    fb_example = json.dumps(_build_fallback_scenes(topic, mode_key, tone, watermark, cta_keyword), ensure_ascii=False)

    prompt = f"""You are {_studio_pro_label(mode_key)} Visual Director.
Design a crisp, high-retention 9:16 storyboard JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Pacing: {sc_guide} (generate 4 to 7 rich focused scenes!)
{lang_instr}

STRICT JSON SCHEMA: Follow the exact keys inside each scene's `visual_data` shown in this reference structure for `{mode_key}` (adapt EVERY label, SQL, metric, node, and quote 100% to "{topic}" — keep headlines <= 4 words white + <= 3 words accent!):
Reference example:
{fb_example}

Return STRICT JSON ONLY:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|problem|solution|proof|cta", "sfx_cue": "punch_impact|pop_snap|whoosh|success_chime", "narration": "...", "visual_data": {{...}} }} ] }}"""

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

    parsed = _extract_json(raw)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 2:
        return None
    return parsed["scenes"]


def generate_studio_pro_timeline(
    topic: str,
    mode_key: str,
    tone: str = "auto_2026_director",
    duration_mode: str = "auto",
    voice: str = "",
    watermark: str = DEFAULT_WATERMARK,
    audience_level: str = "mid_senior",
    hook_style: str = "ai_auto",
    cta_style: str = "save_share",
    cta_keyword: str = "",
) -> Dict[str, Any]:
    """Generates and normalizes a complete storyboard timeline for Studio V17–V28."""
    raw_scenes = _generate_pro_llm(
        topic, mode_key, tone, duration_mode, voice, watermark,
        audience_level, hook_style, cta_style, cta_keyword,
    )
    if not raw_scenes:
        raw_scenes = _build_fallback_scenes(topic, mode_key, tone, watermark, cta_keyword)

    lbl = _studio_pro_label(mode_key)
    norm: List[Dict[str, Any]] = []
    for i, sc in enumerate(raw_scenes):
        if not isinstance(sc, dict):
            continue
        nar = str(sc.get("narration") or "").strip()
        if not nar:
            continue
        role = str(sc.get("role") or ("hook" if i == 0 else ("cta" if i == len(raw_scenes) - 1 else "solution"))).lower().strip()
        sc_tone = str(sc.get("scene_tone") or get_tone_profile(tone, role=role, idx=i).get("key") or "auto_2026_director")
        vd = dict(sc.get("visual_data") or {})
        vd["watermark"] = watermark
        vd["_pro_mode"] = mode_key
        out_item: Dict[str, Any] = {
            "scene_id": len(norm) + 1,
            "role": role,
            "scene_tone": sc_tone,
            "sfx_cue": str(sc.get("sfx_cue") or ("punch_impact" if i == 0 else ("success_chime" if role == "cta" else "pop_snap"))),
            "narration": nar,
            "visual_type": mode_key,
            "routed_engine": lbl,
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
        return generate_studio_pro_timeline(topic, mode_key, tone, "short", voice, watermark, audience_level, hook_style, cta_style, cta_keyword)

    return {
        "topic": topic,
        "v2_engine": mode_key,
        "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": norm,
    }


def _build_v17_sql_xray_html(scene: dict[str, Any], width: int, height: int) -> str:
    """Builds the dedicated 9:16 cyber-arena composition for the SQL NULL lesson."""
    vd = dict(scene.get("visual_data") or {})
    phase = str(vd.get("phase") or "trap")
    rows = vd.get("rows") or []
    nulls = set(vd.get("null_indices") or [])
    columns = vd.get("columns") or ["emp_id", "dept", "bonus"]
    scene_idx = max(0, int(scene.get("scene_id", 1)) - 1)
    phase_titles = {
        "trap": ("01", "THE DATASET TRAP"),
        "groupby": ("02", "VERTICAL BUCKET SORT"),
        "count_star": ("03", "FULL-ROW SCANNER"),
        "count_col": ("04", "COLUMN INSPECTOR"),
    }
    step, section_title = phase_titles.get(phase, phase_titles["trap"])
    accent = "#a855f7" if phase == "count_col" else "#22d3ee"

    def esc(value: Any) -> str:
        return html.escape(str(value), quote=True)

    def format_cell(value: Any) -> str:
        return "NULL" if value is None else esc(value)

    def table_markup(count_mode: str = "") -> str:
        table = ['<table class="sql-table"><thead><tr>']
        for col_idx, col in enumerate(columns):
            target = col_idx == len(columns) - 1
            extra = " target-head" if target and count_mode == "col" else ""
            table.append(f'<th class="{extra.strip()}">{esc(col)}</th>')
        if count_mode:
            table.append('<th class="scan-head">SCAN</th>')
        table.append("</tr></thead><tbody>")
        for idx, row in enumerate(rows):
            is_null = idx in nulls
            row_class = " count-row" if count_mode == "star" else ""
            table.append(f'<tr class="{row_class.strip()}" data-row="{idx}">')
            for col_idx, value in enumerate(row):
                target = col_idx == len(columns) - 1
                classes = []
                if target and count_mode == "col":
                    classes.append("target-cell")
                if target and is_null:
                    classes.append("null-cell")
                if count_mode == "star":
                    classes.append("row-exists")
                table.append(f'<td class="{" ".join(classes)}">{format_cell(value)}</td>')
            if count_mode == "star":
                table.append('<td class="scan-mark"><b>+1</b></td>')
            elif count_mode == "col":
                mark = '<b class="skip">SKIP NULL</b>' if is_null else '<b class="plus">+1</b>'
                table.append(f'<td class="scan-mark">{mark}</td>')
            table.append("</tr>")
        table.append("</tbody></table>")
        return "".join(table)

    if phase == "trap":
        panel_html = f"""
        <section class="panel trap-panel" data-reveal="0.05">
          <header class="panel-head"><span>TABLE / {esc(vd.get('table_name', 'employees'))}</span><span class="status">6 ROWS · 3 NULLS</span></header>
          <div class="trap-layout">
            <div class="table-wrap">{table_markup()}</div>
            <aside class="null-callout">
              <div class="xray-icon"><span></span><i></i></div>
              <div class="callout-kicker">X-RAY ALERT</div>
              <div class="callout-title">Missing<br/>values!</div>
              <div class="callout-line"></div>
              <div class="callout-note">NULL is not zero.<br/>It means unknown / empty.</div>
              <div class="null-count"><b>03</b><span>NULL CELLS</span></div>
            </aside>
          </div>
          <div class="panel-foot"><span class="pulse-dot"></span> BONUS COLUMN SCAN COMPLETE <b>3 NULL TRAPS FOUND</b></div>
        </section>"""
    elif phase == "groupby":
        buckets = vd.get("buckets") or []
        bucket_html = []
        for bucket in buckets:
            name = esc(bucket.get("name", "GROUP"))
            color_class = "violet" if bucket.get("color") == "purple" else "cyan"
            bucket_rows = bucket.get("rows") or []
            mini_rows = "".join(
                f'<div class="mini-row"><span>#{esc(row[0])}</span><span>{esc(row[1])}</span>'
                f'<b class="{"null-text" if row[2] is None else ""}">{format_cell(row[2])}</b></div>'
                for row in bucket_rows
            )
            bucket_html.append(
                f'<div class="bucket {color_class}" data-reveal="0.48">'
                f'<div class="bucket-rim"></div><div class="bucket-head">BUCKET <b>{name}</b>'
                f'<span>{len(bucket_rows)} ROWS</span></div><div class="bucket-rows">{mini_rows}</div></div>'
            )
        source_data = rows or [
            row for bucket in buckets for row in (bucket.get("rows") or [])
        ]
        source_rows = "".join(
            f'<div class="source-chip" data-reveal="{0.12 + idx * 0.055:.3f}">'
            f'<b>#{esc(row[0])}</b><span>{esc(row[1])}</span>'
            f'<em class="{"null-text" if row[2] is None else ""}">{format_cell(row[2])}</em></div>'
            for idx, row in enumerate(source_data)
        )
        panel_html = f"""
        <section class="panel group-panel" data-reveal="0.04">
          <div class="query-bar"><span class="terminal-dot"></span><code>SELECT dept, COUNT(*), COUNT(bonus)<br/>FROM employees <strong>GROUP BY dept</strong>;</code></div>
          <div class="source-label">SOURCE ROWS <span>6 RECORDS</span></div>
          <div class="source-rows">{source_rows}</div>
          <div class="flow-area">
            <svg viewBox="0 0 900 230" preserveAspectRatio="none" aria-hidden="true">
              <defs><marker id="arrowC" markerWidth="12" markerHeight="12" refX="8" refY="5" orient="auto"><path d="M0,0 L0,10 L10,5 z" fill="#22d3ee"/></marker><marker id="arrowV" markerWidth="12" markerHeight="12" refX="8" refY="5" orient="auto"><path d="M0,0 L0,10 L10,5 z" fill="#a855f7"/></marker></defs>
              <path class="flow-path cyan-path" d="M180 4 C180 92 260 80 265 218" marker-end="url(#arrowC)"/>
              <path class="flow-path cyan-path" d="M315 4 C315 96 290 120 275 218" marker-end="url(#arrowC)"/>
              <path class="flow-path cyan-path" d="M450 4 C450 112 350 118 285 218" marker-end="url(#arrowC)"/>
              <path class="flow-path violet-path" d="M560 4 C560 98 640 88 650 218" marker-end="url(#arrowV)"/>
              <path class="flow-path violet-path" d="M670 4 C670 105 680 132 660 218" marker-end="url(#arrowV)"/>
              <path class="flow-path violet-path" d="M780 4 C780 95 715 130 675 218" marker-end="url(#arrowV)"/>
            </svg>
            <span class="flow-label">MAGNETIC GROUPING</span>
          </div>
          <div class="bucket-zone">{''.join(bucket_html)}</div>
          <div class="panel-foot"><span class="pulse-dot"></span> SAME DEPT → SAME BUCKET <b>NULL VALUES STAY VISIBLE</b></div>
        </section>"""
    elif phase == "count_star":
        counts = vd.get("counts") or {}
        panel_html = f"""
        <section class="panel scan-panel star-panel" data-reveal="0.04">
          <div class="scan-title" data-reveal="0.06"><span class="scan-icon cyan-icon">✳</span><div><b>COUNT(*)</b><small>SCANS WHOLE ROW · NULLS INCLUDED</small></div><span class="live-badge">LIVE SCAN</span></div>
          <div class="scan-table" data-reveal="0.17">{table_markup(count_mode="star")}<div class="horizontal-laser"></div></div>
          <div class="counter-row" data-reveal="0.68">
            <div class="counter cyan-counter"><small>IT</small><b>{esc(counts.get('IT', 3))}</b><span>ROWS</span></div>
            <div class="counter violet-counter"><small>SALES</small><b>{esc(counts.get('SALES', 3))}</b><span>ROWS</span></div>
            <div class="counter green-counter"><small>TOTAL</small><b>{esc(counts.get('TOTAL', 6))}</b><span>COUNTED</span></div>
          </div>
          <div class="panel-foot"><span class="pulse-dot"></span> SCANNING WHOLE ROWS <b>EVERY EXISTING ROW = +1</b></div>
        </section>"""
    else:
        counts = vd.get("counts") or {}
        verdict_rows = vd.get("verdict") or []
        verdict_html = "".join(
            f'<div class="verdict-row"><b>{esc(item.get("dept", ""))}</b>'
            f'<span>{esc(item.get("star", ""))}</span><strong>{esc(item.get("col", ""))}</strong></div>'
            for item in verdict_rows
        )
        panel_html = f"""
        <section class="panel scan-panel col-panel" data-reveal="0.04">
          <div class="scan-title" data-reveal="0.06"><span class="scan-icon violet-icon">⌖</span><div><b>COUNT(bonus)</b><small>INSPECTS TARGET COLUMN ONLY · SKIPS NULL</small></div><span class="live-badge violet-live">COLUMN SCAN</span></div>
          <div class="scan-table column-scan" data-reveal="0.16">{table_markup(count_mode="col")}<div class="vertical-laser"></div></div>
          <div class="counter-row" data-reveal="0.52">
            <div class="counter cyan-counter"><small>IT</small><b>{esc(counts.get('IT', 2))}</b><span>VALUES</span></div>
            <div class="counter violet-counter"><small>SALES</small><b>{esc(counts.get('SALES', 1))}</b><span>VALUES</span></div>
            <div class="counter green-counter"><small>TOTAL</small><b>{esc(counts.get('TOTAL', 3))}</b><span>NON-NULL</span></div>
          </div>
          <div class="verdict" data-reveal="0.72">
            <div class="verdict-head"><span>DEPARTMENT</span><span>COUNT(*)</span><b>COUNT(bonus)</b></div>
            {verdict_html}
          </div>
        </section>"""

    narration = esc(scene.get("narration") or "")
    footer = esc(vd.get("takeaway") or vd.get("footer_note") or "")
    idx = max(0, int(vd.get("_scene_idx", scene_idx)))
    total = max(1, int(vd.get("_total_scenes", 4)))
    segments = "".join(
        f'<i class="{"done" if i < idx else ("active" if i == idx else "")}"></i>'
        for i in range(total)
    )
    scale = min(width / 1080.0, height / 1920.0)
    template = """<!doctype html>
<html><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:@@W@@px;height:@@H@@px;overflow:hidden;background:#040a18;color:#f4fbff;font-family:Inter,"Segoe UI",Arial,sans-serif}
.viewport{width:100%;height:100%;display:flex;align-items:center;justify-content:center;overflow:hidden;background:radial-gradient(ellipse at 52% 35%,#10213b 0,#071326 52%,#030915 100%)}
.canvas{width:1080px;height:1920px;position:relative;overflow:hidden;transform:scale(@@S@@);transform-origin:center;background:radial-gradient(ellipse at 48% 37%,rgba(15,40,68,.58),transparent 60%),linear-gradient(155deg,#07162d,#050d1e 55%,#071429)}
.canvas:before{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(34,211,238,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(34,211,238,.035) 1px,transparent 1px);background-size:38px 38px;mask-image:linear-gradient(to bottom,transparent,#000 13%,#000 86%,transparent);animation:gridpan 24s linear infinite}
.frame{position:absolute;inset:25px;border:2px solid rgba(87,190,225,.68);border-radius:25px;clip-path:polygon(0 1.7%,2.2% 0,39% 0,41% 1%,63% 1%,65% 0,98% 0,100% 1.7%,100% 98.3%,98% 100%,2% 100%,0 98.3%);box-shadow:inset 0 0 42px rgba(34,211,238,.075),0 0 28px rgba(34,211,238,.08)}
.frame:after{content:"";position:absolute;inset:10px;border:1px solid rgba(80,176,208,.27);border-radius:18px;pointer-events:none}
.content{position:absolute;inset:49px 53px 48px;display:grid;grid-template-rows:228px 1fr 208px;gap:18px;z-index:1}
.top{display:flex;flex-direction:column;justify-content:space-between}
.brand-row{display:flex;align-items:center;justify-content:space-between}
.brand{display:inline-flex;gap:11px;align-items:center;color:#73e8fa;font:800 18px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.brand-mark{width:13px;height:13px;border-radius:50%;background:#22d3ee;box-shadow:0 0 16px #22d3ee}
.platform{color:#7196aa;font:700 15px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.segments{display:flex;gap:9px;margin-top:18px}
.segments i{height:7px;flex:1;border-radius:9px;background:rgba(125,166,188,.17)}
.segments i.done{background:#287b95}.segments i.active{background:#22d3ee;box-shadow:0 0 15px #22d3ee}
.main-title{text-align:center;font-size:69px;line-height:1.04;letter-spacing:-2.7px;font-weight:900;color:#eaf7ff;text-shadow:0 0 28px rgba(34,211,238,.19)}
.main-title em{font-style:normal;color:#72edff}
.scene-label{display:flex;align-items:center;justify-content:center;gap:17px;color:#97b4c8;font:700 20px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.scene-label b{color:@@ACCENT@@}.scene-label i{width:48px;height:1px;background:linear-gradient(90deg,transparent,@@ACCENT@@)}
.arena{position:relative;min-height:0;border:2px solid rgba(93,178,207,.62);border-radius:22px;background:linear-gradient(145deg,rgba(8,23,43,.94),rgba(6,14,31,.97));box-shadow:inset 0 0 48px rgba(34,211,238,.055),0 14px 36px rgba(0,0,0,.25);overflow:hidden;padding:27px}
.arena:before,.arena:after{content:"";position:absolute;width:88px;height:14px;border-top:2px solid rgba(94,196,225,.58);top:0}
.arena:before{left:42%}.arena:after{right:4%;width:28px}
.panel{height:100%;display:flex;flex-direction:column;position:relative;z-index:1}
.panel-head{height:56px;display:flex;align-items:center;justify-content:space-between;padding:0 4px 15px;border-bottom:1px solid rgba(94,178,207,.28);color:#8bcbe0;font:800 22px "Cascadia Code",Consolas,monospace;letter-spacing:1.4px}
.status{font-size:15px;color:#7fa0b4}
.trap-layout{flex:1;min-height:0;display:grid;grid-template-columns:1.45fr .72fr;gap:22px;align-items:stretch;padding:28px 0}
.table-wrap{display:flex;align-items:stretch;padding:17px;border:1px solid rgba(76,147,185,.48);border-radius:13px;background:rgba(5,15,31,.85);box-shadow:inset 0 0 30px rgba(34,211,238,.045)}
.sql-table{width:100%;border-collapse:separate;border-spacing:7px 8px;table-layout:fixed;font-family:"Cascadia Code",Consolas,monospace}
.table-wrap .sql-table{height:100%}
.sql-table th{height:54px;color:#c9e5f2;background:linear-gradient(180deg,#203752,#14253d);border:1px solid #476786;font-size:23px;letter-spacing:.5px}
.sql-table td{height:68px;text-align:center;color:#eef7ff;background:linear-gradient(135deg,#1a2e49,#13243b);border:1px solid rgba(99,142,180,.47);font-size:28px;font-weight:800}
.sql-table .null-cell{color:#ffe0e5;background:linear-gradient(180deg,rgba(244,63,94,.8),rgba(148,32,53,.86));border-color:#ff7c8e;box-shadow:0 0 17px rgba(244,63,94,.28)}
.null-callout{height:100%;min-height:500px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;border:1px solid rgba(244,105,120,.4);border-radius:15px;background:linear-gradient(160deg,rgba(35,24,43,.88),rgba(11,19,38,.85));padding:20px}
.xray-icon{position:relative;width:126px;height:126px;border:3px solid #f43f5e;border-radius:50%;box-shadow:0 0 29px rgba(244,63,94,.32);display:grid;place-items:center;margin-bottom:23px}
.xray-icon:before{content:"";position:absolute;width:86px;height:4px;background:#22d3ee;box-shadow:0 0 16px #22d3ee;transform:rotate(-45deg)}
.xray-icon span{width:40px;height:40px;border:3px solid #ffc2cb;border-radius:50%;box-shadow:0 0 12px #f43f5e}
.xray-icon i{position:absolute;width:39px;height:7px;right:-26px;bottom:14px;transform:rotate(45deg);background:#f43f5e;border-radius:5px}
.callout-kicker{font:800 16px "Cascadia Code",Consolas,monospace;color:#fb7185;letter-spacing:3px}
.callout-title{font-size:40px;line-height:1.08;font-weight:900;color:#ff8292;margin:9px 0}
.callout-line{width:78%;height:1px;background:linear-gradient(90deg,transparent,#f43f5e,transparent);margin:13px 0}
.callout-note{color:#b6cbd9;font-size:21px;line-height:1.42}
.null-count{display:flex;align-items:center;gap:12px;margin-top:26px;color:#ff9bab;font:700 15px "Cascadia Code",Consolas,monospace}
.null-count b{font-size:36px;color:#fb7185}
.panel-foot{min-height:54px;display:flex;align-items:center;gap:12px;margin-top:auto;padding:12px 7px 0;border-top:1px solid rgba(94,178,207,.23);font:700 16px "Cascadia Code",Consolas,monospace;color:#74bbd1;letter-spacing:.7px}
.panel-foot b{margin-left:auto;color:#b8f6ff}.pulse-dot{width:10px;height:10px;border-radius:50%;background:#10b981;box-shadow:0 0 13px #10b981}
.query-bar{padding:16px 20px;border:1px solid rgba(34,211,238,.4);border-radius:12px;background:#071426;color:#ccebf5;font:700 21px/1.45 "Cascadia Code",Consolas,monospace}
.query-bar strong{color:#facc15;text-shadow:0 0 13px rgba(250,204,21,.5)}.terminal-dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:#10b981;margin-right:10px;box-shadow:0 0 10px #10b981}
.source-label{display:flex;justify-content:space-between;margin:17px 4px 9px;color:#88aabd;font:800 15px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.source-label span{color:#7896aa}
.source-rows{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.source-chip{display:flex;align-items:center;justify-content:space-between;padding:11px 13px;border:1px solid rgba(86,141,180,.42);border-radius:8px;background:rgba(18,37,60,.84);color:#dceefa;font:700 18px "Cascadia Code",Consolas,monospace}
.source-chip em{font-style:normal;color:#a9d8e9}.source-chip .null-text,.mini-row .null-text{color:#ff788b}
.group-panel{justify-content:space-between}
.flow-area{height:185px;min-height:185px;max-height:420px;flex:1;position:relative;margin:1px 0 -4px}
.flow-area svg{width:100%;height:100%;overflow:visible}
.flow-path{fill:none;stroke-width:4;stroke-dasharray:11 10;animation:flowdash 1.1s linear infinite;filter:drop-shadow(0 0 5px currentColor)}
.cyan-path{stroke:#22d3ee;color:#22d3ee}.violet-path{stroke:#a855f7;color:#a855f7}
.flow-label{position:absolute;left:50%;top:48%;transform:translate(-50%,-50%);padding:5px 12px;background:#08172a;color:#8fdced;font:800 14px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.bucket-zone{display:grid;grid-template-columns:1fr 1fr;gap:20px;min-height:305px}
.bucket{position:relative;border:2px solid;border-radius:18px 18px 37px 37px;padding:19px 19px 23px;overflow:hidden;background:linear-gradient(180deg,rgba(34,211,238,.14),rgba(8,22,41,.92));box-shadow:inset 0 0 33px rgba(34,211,238,.08)}
.bucket.violet{border-color:rgba(168,85,247,.8);background:linear-gradient(180deg,rgba(168,85,247,.18),rgba(14,18,42,.95));box-shadow:inset 0 0 33px rgba(168,85,247,.09)}
.bucket.cyan{border-color:rgba(34,211,238,.8)}
.bucket-rim{position:absolute;left:-3px;right:-3px;top:-12px;height:34px;border:2px solid currentColor;border-radius:50%;color:#22d3ee;background:rgba(11,29,48,.82)}
.bucket.violet .bucket-rim{color:#a855f7}
.bucket-head{position:relative;z-index:1;display:flex;align-items:center;gap:12px;color:#84cce0;font:700 15px "Cascadia Code",Consolas,monospace;letter-spacing:1px;margin:4px 0 13px}
.bucket-head b{font-size:25px;color:#74edff}.bucket.violet .bucket-head b{color:#d8a7ff}.bucket-head span{margin-left:auto;color:#93a9bb;font-size:14px}
.bucket-rows{display:flex;flex-direction:column;gap:7px}
.mini-row{display:grid;grid-template-columns:.6fr .8fr 1fr;gap:6px;padding:9px 10px;border:1px solid rgba(101,150,184,.36);border-radius:7px;background:rgba(6,16,33,.68);color:#c8e0ed;font:700 16px "Cascadia Code",Consolas,monospace}
.mini-row b{text-align:right;color:#9ed8e9}
.scan-title{height:90px;display:flex;align-items:center;gap:17px;border-bottom:1px solid rgba(101,173,198,.3);margin-bottom:19px}
.scan-title>div{display:flex;flex-direction:column;gap:6px}.scan-title>div b{font-size:45px;color:#72edff}.col-panel .scan-title>div b{color:#d4a0ff}
.scan-title small{font:700 15px "Cascadia Code",Consolas,monospace;color:#93acbd;letter-spacing:1.2px}
.scan-icon{width:58px;height:58px;border-radius:13px;display:grid;place-items:center;font-size:38px}
.cyan-icon{color:#22d3ee;border:1px solid #22d3ee;background:rgba(34,211,238,.12);box-shadow:0 0 18px rgba(34,211,238,.16)}
.violet-icon{color:#c084fc;border:1px solid #a855f7;background:rgba(168,85,247,.12);box-shadow:0 0 18px rgba(168,85,247,.16)}
.live-badge{margin-left:auto;padding:9px 12px;border:1px solid rgba(34,211,238,.55);border-radius:8px;color:#5ee7f7;font:800 13px "Cascadia Code",Consolas,monospace;letter-spacing:1px}
.violet-live{border-color:rgba(168,85,247,.62);color:#d2a1ff}
.scan-table{position:relative;flex:1;min-height:515px;padding:9px 13px;border:1px solid rgba(82,144,184,.42);border-radius:12px;background:rgba(4,13,28,.78);overflow:hidden}
.scan-table .sql-table{border-spacing:6px 7px}
.scan-table>.sql-table{height:100%}
.scan-table .sql-table th{height:43px;font-size:17px}
.scan-table .sql-table td{height:66px;font-size:22px}
.scan-table .scan-head{color:#67e8f9}
.count-row td{background:rgba(16,185,129,.17);border-color:rgba(16,185,129,.54)}
.count-row .null-cell{background:linear-gradient(180deg,rgba(244,63,94,.78),rgba(148,32,53,.82))}
.scan-mark{width:130px;text-align:center!important;background:transparent!important;border:0!important}
.scan-mark b{font-size:27px;color:#4ade80;text-shadow:0 0 15px rgba(74,222,128,.5)}
.scan-mark .skip{font-size:15px;color:#fb7185;border:1px solid #f43f5e;border-radius:6px;padding:8px 6px;background:rgba(244,63,94,.12)}
.horizontal-laser{position:absolute;left:20px;right:138px;top:14%;height:5px;background:#5ef7ff;border-radius:9px;box-shadow:0 0 8px #22d3ee,0 0 22px #22d3ee,0 0 40px rgba(34,211,238,.8);animation:scanY 4.2s ease-in-out infinite;pointer-events:none}
.vertical-laser{position:absolute;top:47px;bottom:13px;right:153px;width:4px;background:#d8a2ff;border-radius:8px;box-shadow:0 0 9px #a855f7,0 0 23px #a855f7;animation:scanX 3.9s ease-in-out infinite;pointer-events:none}
.target-head,.target-cell{background-color:rgba(168,85,247,.2)!important;border-color:rgba(192,132,252,.72)!important}
.counter-row{display:grid;grid-template-columns:1fr 1fr 1fr;gap:13px;margin:21px 0}
.counter{height:132px;border:1px solid;border-radius:12px;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1.5fr;align-items:center;padding:13px 17px;background:rgba(10,24,43,.83)}
.counter small{font:800 16px "Cascadia Code",Consolas,monospace;color:#91adbf;letter-spacing:1.5px}
.counter b{grid-column:2;grid-row:1/3;text-align:right;font:900 58px "Cascadia Code",Consolas,monospace}
.counter span{font:700 13px "Cascadia Code",Consolas,monospace;color:#8ea8ba}
.cyan-counter{border-color:rgba(34,211,238,.48)}.cyan-counter b{color:#67e8f9}
.violet-counter{border-color:rgba(168,85,247,.48)}.violet-counter b{color:#c084fc}
.green-counter{border-color:rgba(16,185,129,.56)}.green-counter b{color:#4ade80}
.verdict{border:1px solid rgba(168,85,247,.48);border-radius:10px;padding:9px 12px;background:rgba(26,17,43,.55)}
.verdict-head,.verdict-row{display:grid;grid-template-columns:1.3fr 1fr 1fr;gap:8px;align-items:center;padding:9px 8px;text-align:center;font:700 16px "Cascadia Code",Consolas,monospace}
.verdict-head{color:#aebdca;font-size:13px;border-bottom:1px solid rgba(168,85,247,.33)}
.verdict-head b,.verdict-row strong{color:#d2a1ff}.verdict-row{color:#cfe5f0;border-bottom:1px solid rgba(120,140,160,.13)}.verdict-row:last-child{border:0}.verdict-row span{color:#4ee8f7}
.bottom{display:flex;flex-direction:column;justify-content:center;gap:12px;position:relative}
.caption-card{min-height:101px;display:flex;align-items:center;gap:16px;padding:17px 21px;border:1px solid rgba(89,165,194,.42);border-radius:14px;background:linear-gradient(110deg,rgba(16,35,57,.93),rgba(7,17,34,.92));box-shadow:inset 0 0 22px rgba(34,211,238,.04)}
.wave{height:32px;display:flex;align-items:center;gap:4px;flex:none}
.wave i{width:4px;height:10px;border-radius:5px;background:#22d3ee;animation:wave .8s ease-in-out infinite alternate}
.wave i:nth-child(2n){height:21px;animation-delay:.18s}.wave i:nth-child(3n){height:15px;animation-delay:.35s}.wave i:nth-child(4n){height:26px;animation-delay:.1s}
.caption-copy{color:#d4e6f0;font-size:20px;line-height:1.35;font-weight:650}
.takeaway{text-align:center;color:#83eafa;font:800 19px "Cascadia Code",Consolas,monospace;letter-spacing:.4px}
.takeaway b{color:#f3f9fd}.corner-label{position:absolute;writing-mode:vertical-rl;color:rgba(111,171,193,.56);font:700 13px "Cascadia Code",Consolas,monospace;letter-spacing:3px;top:47%;z-index:1}
.corner-label.left{left:11px;transform:rotate(180deg)}.corner-label.right{right:11px}
[data-reveal]{opacity:0;transform:translateY(14px);transition:opacity .3s ease,transform .3s ease}
@keyframes gridpan{to{background-position:38px 38px}}
@keyframes flowdash{to{stroke-dashoffset:-42}}
@keyframes scanY{0%{top:7%}100%{top:91%}}
@keyframes scanX{0%{transform:translateY(-18px)}100%{transform:translateY(18px)}}
@keyframes wave{to{transform:scaleY(.35);opacity:.55}}
</style></head>
<body><div class="viewport"><div class="canvas">
  <div class="frame"></div><div class="corner-label left">STATUS TELEMETRY</div><div class="corner-label right">REELS / SHORTS 9:16</div>
  <div class="content">
    <header class="top">
      <div class="brand-row"><div class="brand"><span class="brand-mark"></span>STUDIO V17 <span>•</span> SQL X-RAY ARENA</div><div class="platform">1080 × 1920&nbsp; / &nbsp;VERTICAL</div></div>
      <div class="segments">@@SEGMENTS@@</div>
      <h1 class="main-title"><em>COUNT(*)</em> vs COUNT(bonus)</h1>
      <div class="scene-label"><i></i><b>SCENE @@STEP@@</b><span>@@SECTION@@</span><i></i></div>
    </header>
    <main class="arena">@@PANEL@@</main>
    <footer class="bottom"><div class="caption-card"><div class="wave"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div><div class="caption-copy">@@NARRATION@@</div></div><div class="takeaway">@@FOOTER@@</div></footer>
  </div>
</div></div>
<script>
window.__setStudioProgress=function(wp){const p=Math.max(0,Math.min(1,Number(wp)||0));document.querySelectorAll('[data-reveal]').forEach(el=>{const d=Number(el.dataset.reveal||0);const f=Math.max(0,Math.min(1,(p-d+.08)/.12));el.style.opacity=f.toFixed(3);el.style.transform='translateY('+((1-f)*14).toFixed(1)+'px)'});};
window.__setStudioProgress(1);
</script></body></html>"""
    replacements = {
        "@@W@@": str(width),
        "@@H@@": str(height),
        "@@S@@": f"{scale:.6f}",
        "@@ACCENT@@": accent,
        "@@SEGMENTS@@": segments,
        "@@STEP@@": step,
        "@@SECTION@@": section_title,
        "@@PANEL@@": panel_html,
        "@@NARRATION@@": narration,
        "@@FOOTER@@": footer,
    }
    for token, value in replacements.items():
        template = template.replace(token, value)
    return template


def _build_v18_sql_xray_hub_html(scene: dict[str, Any], width: int, height: int, brand_html: str = "STUDIO V18 <span>•</span> SQL X-RAY HUB") -> str:
    """Builds the dedicated 9:16 cyber-arena composition for the 3-in-1 SQL X-Ray Hub (V18) and CTE/Subquery hub (V19)."""
    vd = dict(scene.get("visual_data") or {})
    chapter = str(vd.get("chapter") or "overview")
    chapter_titles = {
        "overview": ("01", "THE 3 TRAPS"),
        "joins": ("02", "JOIN X-RAY"),
        "windows": ("03", "WINDOW RANKS"),
        "indexes": ("04", "INDEX SEEK"),
        "cte": ("02", "CTE DEEP DIVE"),
        "subquery": ("03", "SUBQUERY TRAP"),
        "verdict": ("04", "WHICH ONE?"),
    }
    _ct = chapter_titles.get(chapter, chapter_titles["overview"])
    step = str(vd.get("step_label") or _ct[0])
    section_title = str(vd.get("section_label") or _ct[1])
    chapter_accents = {"overview": "#22d3ee", "joins": "#22d3ee", "windows": "#fbbf24", "indexes": "#34d399",
                       "cte": "#34d399", "subquery": "#fbbf24", "verdict": "#a855f7"}
    accent = str(vd.get("accent_color") or "").lower()
    accent = {
        "cyan": "#22d3ee", "amber": "#fbbf24", "emerald": "#34d399",
        "rose": "#f43f5e", "purple": "#a855f7",
    }.get(accent, chapter_accents.get(chapter, "#22d3ee"))

    def esc(value: Any) -> str:
        return html.escape(str(value), quote=True)

    sql_bar = ""
    if vd.get("sql_clause"):
        sql_bar = f'<div class="query-bar" data-reveal="0.05"><span class="terminal-dot"></span><code class="qt">{esc(vd.get("sql_clause"))}</code></div>'

    if chapter == "overview":
        topics = vd.get("topics") or []
        topic_colors = {"cyan": "#22d3ee", "amber": "#fbbf24", "emerald": "#34d399", "rose": "#f43f5e", "purple": "#a855f7"}
        cards = []
        for i, t in enumerate(topics):
            col = topic_colors.get(str(t.get("color") or "cyan"), "#22d3ee")
            cards.append(
                f'<div class="dossier" data-reveal="{0.10 + i * 0.14:.2f}" style="border-color:{col}99">'
                f'<div class="dossier-tag" style="color:{col}">{esc(t.get("tag", ""))}</div>'
                f'<div class="dossier-title">{esc(t.get("title", ""))}</div>'
                f'<div class="dossier-desc">{esc(t.get("desc", ""))}</div></div>'
            )
        panel_html = f"""
        <section class="panel hub-panel">
          {sql_bar}
          <div class="dossier-grid">{"".join(cards)}</div>
          <div class="panel-foot"><span class="pulse-dot"></span> 3 CHAPTERS LOADED <b>JOIN • WINDOW • INDEX</b></div>
        </section>"""

    elif chapter == "joins":
        left_rows = vd.get("left_rows") or []
        right_rows = vd.get("right_rows") or []
        pairs = vd.get("matched_pairs") or []
        matched_left = {int(p[0]) for p in pairs if isinstance(p, (list, tuple)) and len(p) >= 1}
        matched_right = {int(p[1]) for p in pairs if isinstance(p, (list, tuple)) and len(p) >= 2}

        left_items = "".join(
            f'<div class="jt-row{" jt-match" if i in matched_left else " jt-null"}" data-reveal="{0.10 + i * 0.09:.2f}">'
            f'<b>{esc(r[0])}</b><span>{esc(r[1])}</span>'
            f'<em>{"MATCH ✓" if i in matched_left else "NO MATCH → NULL"}</em></div>'
            for i, r in enumerate(left_rows)
        )
        right_items = "".join(
            f'<div class="jt-row{" jt-match" if i in matched_right else ""}" data-reveal="{0.16 + i * 0.09:.2f}">'
            f'<b>{esc(r[0])}</b><span class="mono-sub">{esc(r[1])}</span><em class="jt-amt">{esc(r[2])}</em></div>'
            for i, r in enumerate(right_rows)
        )
        panel_html = f"""
        <section class="panel hub-panel">
          {sql_bar}
          <div class="join-stage">
            <div class="jt-card" data-reveal="0.08">
              <div class="jt-head" style="color:#22d3ee">◈ {esc(vd.get("left_title", "LEFT"))}</div>
              <div class="jt-rows">{left_items}</div>
            </div>
            <div class="jt-arrow" data-reveal="0.30"><span>JOIN ON</span><b>u.id = o.uid</b></div>
            <div class="jt-card" data-reveal="0.34">
              <div class="jt-head" style="color:#a855f7">◈ {esc(vd.get("right_title", "RIGHT"))}</div>
              <div class="jt-rows">{right_items}</div>
            </div>
          </div>
          <div class="join-verdict" data-reveal="0.62">
            <div class="jv-col jv-bad"><small>INNER JOIN</small><b>{esc(vd.get("inner_keeps", 0))} ROW</b><span>matches only — rest LOST</span></div>
            <div class="jv-col jv-good"><small>LEFT JOIN</small><b>{esc(vd.get("left_keeps", 0))} ROWS</b><span>+ {esc(vd.get("null_rows", 0))} NULL-padded</span></div>
          </div>
          <div class="panel-foot"><span class="pulse-dot"></span> ROWS WITHOUT MATCH <b>SILENTLY VANISH IN INNER JOIN</b></div>
        </section>"""

    elif chapter == "windows":
        win_rows = vd.get("win_rows") or []
        body_rows = []
        prev_rank = None
        for i, r in enumerate(win_rows):
            rank = r[3] if len(r) > 3 else None
            tie = prev_rank is not None and rank == prev_rank
            prev_rank = rank
            tie_cls = " wr-tie" if tie else ""
            rn_v = esc(r[2]) if len(r) > 2 else ""
            rk_v = esc(rank) if rank is not None else ""
            dr_v = esc(r[4]) if len(r) > 4 else ""
            body_rows.append(
                f'<div class="wr{tie_cls}" data-reveal="{0.10 + i * 0.09:.2f}">'
                f'<span class="wr-name">{esc(r[0])}</span><b class="wr-sales">{esc(r[1])}</b>'
                f'<b class="wr-rn">{rn_v}</b><b class="wr-rk">{rk_v}</b><b class="wr-dr">{dr_v}</b></div>'
            )
        panel_html = f"""
        <section class="panel hub-panel">
          {sql_bar}
          <div class="win-table" data-reveal="0.08">
            <div class="wr wr-head"><span>EMPLOYEE</span><span>SALES</span><span>RN</span><span>RANK</span><span>DENSE</span></div>
            {"".join(body_rows)}
          </div>
          <div class="win-legend" data-reveal="0.62">
            <span class="wl wl-rn">RN = unique 1,2,3…</span>
            <span class="wl wl-rk">RANK = ties share, GAP after</span>
            <span class="wl wl-dr">DENSE = ties share, NO gap</span>
          </div>
          <div class="panel-foot"><span class="pulse-dot"></span> TIED SALES <b>900 &amp; 500 → SAME RANK, RN DIFFERENT</b></div>
        </section>"""

    elif chapter == "indexes":
        blocks = vd.get("blocks") or []
        hit = vd.get("hit_index", -1)
        try:
            hit = int(hit)
        except Exception:
            hit = -1
        block_items = "".join(
            f'<div class="blk{" blk-hit" if i == hit else ""}" data-reveal="{0.08 + i * 0.05:.2f}">'
            f'<b>{esc(b[0])}</b><span>{esc(b[1])}</span></div>'
            for i, b in enumerate(blocks)
        )
        panel_html = f"""
        <section class="panel hub-panel">
          {sql_bar}
          <div class="idx-label" data-reveal="0.06">TABLE BLOCKS <span>8 PARTITIONS ON DISK</span></div>
          <div class="idx-grid" data-reveal="0.08">{block_items}</div>
          <div class="idx-dual">
            <div class="idx-card idx-bad" data-reveal="0.55"><small>FULL TABLE SCAN</small><b>{esc(vd.get("full_metric", ""))}</b><span>har block padho!</span></div>
            <div class="idx-card idx-good" data-reveal="0.68"><small>B+ TREE INDEX SEEK</small><b>{esc(vd.get("seek_metric", ""))}</b><span>seedha B06 block!</span></div>
          </div>
          <div class="panel-foot"><span class="pulse-dot"></span> emp_id = 7 <b>INDEX = 3 HOPS, SCAN = 8 BLOCKS</b></div>
        </section>"""

    elif chapter == "cte":
        steps = vd.get("steps") or []
        step_items = "".join(
            f'<div class="jt-row jt-match" data-reveal="{0.08 + i * 0.11:.2f}">'
            f'<b>{esc(s[0])}</b><span class="mono-sub">{esc(s[1])}</span><em>{esc(s[2])}</em></div>'
            for i, s in enumerate(steps))
        result_rows = vd.get("result_rows") or []
        row_items = "".join(
            f'<div class="jt-row" data-reveal="{0.42 + i * 0.07:.2f}">'
            f'<b>{esc(r[0])}</b><span class="mono-sub">{esc(r[1])}</span><em class="jt-amt">{esc(r[2])}</em></div>'
            for i, r in enumerate(result_rows))
        panel_html = f"""
        <section class="panel hub-panel">
          {sql_bar}
          <div class="join-stage" style="grid-template-columns:1fr 110px 1fr">
            <div class="jt-card" data-reveal="0.06">
              <div class="jt-head" style="color:#34d399">◈ WITH cte_name AS ( ... )</div>
              <div class="jt-rows">{step_items}</div>
            </div>
            <div class="jt-arrow" data-reveal="0.30"><span>EXECUTE</span><b>ONCE → NAMED</b></div>
            <div class="jt-card" data-reveal="0.34">
              <div class="jt-head" style="color:#22d3ee">◈ cte_name — REUSABLE</div>
              <div class="jt-rows">{row_items}</div>
            </div>
          </div>
          <div class="panel-foot"><span class="pulse-dot"></span> CTE = <b>EXECUTE ONCE, REUSE MANY TIMES</b></div>
        </section>"""

    elif chapter == "subquery":
        inner_sql = esc(vd.get("inner_sql") or "")
        checks = vd.get("checks") or []
        check_items = "".join(
            f'<div class="jt-row{" jt-null" if i == len(checks) - 1 else " jt-match"}" data-reveal="{0.10 + i * 0.13:.2f}">'
            f'<b>{esc(c[0])}</b><span class="mono-sub">{esc(c[1])}</span><em>{esc(c[2])}</em></div>'
            for i, c in enumerate(checks))
        panel_html = f"""
        <section class="panel hub-panel">
          {sql_bar}
          <div class="jt-card" data-reveal="0.06" style="flex:1">
            <div class="jt-head" style="color:#fbbf24">◈ OUTER QUERY — {esc(vd.get("outer_label", "SELECT ..."))}</div>
            <div class="jt-rows">
              <div class="sq-inner" data-reveal="0.16">
                <div class="sq-inner-tag">⚡ INNER SUBQUERY — RUNS AGAIN &amp; AGAIN</div>
                <code>{inner_sql}</code>
              </div>
              {check_items}
            </div>
          </div>
          <div class="join-verdict" data-reveal="0.62">
            <div class="jv-col jv-bad"><small>SCALAR SUBQUERY</small><b>PER ROW ×N</b><span>har row pe dubara execute!</span></div>
            <div class="jv-col jv-good"><small>SAME AS CTE</small><b>EXECUTE ONCE</b><span>WITH se named + fast</span></div>
          </div>
          <div class="panel-foot"><span class="pulse-dot"></span> <b>{esc(vd.get("outer_label", "NESTED"))} = PER-ROW RE-EXECUTION COST</b></div>
        </section>"""

    elif chapter == "verdict":
        cols = vd.get("compare_cols") or []
        col_items = "".join(
            f'<div class="jv-col {"jv-good" if i == 0 else ("jv-bad" if i == 1 else "idx-good")}" data-reveal="{0.10 + i * 0.16:.2f}">'
            f'<small>{esc(c[0])}</small><b>{esc(c[1])}</b><span>{esc(c[2])}</span></div>'
            for i, c in enumerate(cols))
        panel_html = f"""
        <section class="panel hub-panel">
          {sql_bar}
          <div class="idx-label" data-reveal="0.05">CTE vs SUBQUERY — FINAL VERDICT</div>
          <div class="join-verdict" style="grid-template-columns:repeat({max(1, len(cols))},1fr)">{col_items}</div>
          <div class="panel-foot"><span class="pulse-dot"></span> RULE: <b>MULTI-STEP/REUSE → CTE · SIMPLE ONE-OFF → SUBQUERY OK</b></div>
        </section>"""

    else:
        # LLM-driven scene without rigid chapter schema — render generic arena panel
        items = vd.get("bullets") or vd.get("steps") or vd.get("items") or vd.get("metrics") or []
        rows_html = ""
        if isinstance(items, list):
            row_bits = []
            for i, it in enumerate(items[:6]):
                if isinstance(it, dict):
                    txt = it.get("text") or it.get("label") or it.get("title") or str(it)
                elif isinstance(it, (list, tuple)):
                    txt = " • ".join(str(x) for x in it)
                else:
                    txt = str(it)
                row_bits.append(
                    f'<div class="jt-row" data-reveal="{0.10 + i * 0.10:.2f}">'
                    f'<b>{i + 1}</b><span class="mono-sub">{esc(txt)}</span></div>'
                )
            rows_html = f'<div class="jt-card" data-reveal="0.08"><div class="jt-head" style="color:#22d3ee">◈ KEY POINTS</div><div class="jt-rows">{"".join(row_bits)}</div></div>'
        metric_html = ""
        metrics = vd.get("metrics")
        if isinstance(metrics, dict):
            m_bits = "".join(
                f'<div class="idx-card idx-good" data-reveal="{0.30 + i * 0.10:.2f}"><small>{esc(k)}</small><b>{esc(v)}</b></div>'
                for i, (k, v) in enumerate(list(metrics.items())[:4])
            )
            metric_html = f'<div class="idx-dual" style="grid-template-columns:repeat({max(1, min(4, len(metrics)))},1fr)">{m_bits}</div>'
        panel_html = f"""
        <section class="panel hub-panel">
          {sql_bar}
          <div class="idx-label" data-reveal="0.05">{esc(vd.get("headline_white") or "SCENE")} <span>{esc(vd.get("headline_accent") or "")}</span></div>
          {metric_html}
          {rows_html}
          <div class="panel-foot"><span class="pulse-dot"></span> <b>{esc(vd.get("footer_note") or "")}</b></div>
        </section>"""

    narration = esc(scene.get("narration") or "")
    footer = esc(vd.get("footer_note") or "")
    idx = max(0, int(vd.get("_scene_idx", int(scene.get("scene_id", 1)) - 1)))
    total = max(1, int(vd.get("_total_scenes", 4)))
    segments = "".join(
        f'<i class="{"done" if i < idx else ("active" if i == idx else "")}"></i>'
        for i in range(total)
    )
    scale = min(width / 1080.0, height / 1920.0)
    title_white = esc(vd.get("headline_white") or "SQL X-RAY")
    title_acc = esc(vd.get("headline_accent") or "HUB")
    template = """<!doctype html>
<html><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:@@W@@px;height:@@H@@px;overflow:hidden;background:#040a18;color:#f4fbff;font-family:Inter,"Segoe UI",Arial,sans-serif}
.viewport{width:100%;height:100%;display:flex;align-items:center;justify-content:center;overflow:hidden;background:radial-gradient(ellipse at 52% 35%,#10213b 0,#071326 52%,#030915 100%)}
.canvas{width:1080px;height:1920px;position:relative;overflow:hidden;transform:scale(@@S@@);transform-origin:center;background:radial-gradient(ellipse at 48% 37%,rgba(15,40,68,.58),transparent 60%),linear-gradient(155deg,#07162d,#050d1e 55%,#071429)}
.canvas:before{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(34,211,238,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(34,211,238,.035) 1px,transparent 1px);background-size:38px 38px;mask-image:linear-gradient(to bottom,transparent,#000 13%,#000 86%,transparent);animation:gridpan 24s linear infinite}
.frame{position:absolute;inset:25px;border:2px solid rgba(87,190,225,.68);border-radius:25px;clip-path:polygon(0 1.7%,2.2% 0,39% 0,41% 1%,63% 1%,65% 0,98% 0,100% 1.7%,100% 98.3%,98% 100%,2% 100%,0 98.3%);box-shadow:inset 0 0 42px rgba(34,211,238,.075),0 0 28px rgba(34,211,238,.08)}
.frame:after{content:"";position:absolute;inset:10px;border:1px solid rgba(80,176,208,.27);border-radius:18px;pointer-events:none}
.content{position:absolute;inset:49px 53px 48px;display:grid;grid-template-rows:228px 1fr 208px;gap:18px;z-index:1}
.top{display:flex;flex-direction:column;justify-content:space-between}
.brand-row{display:flex;align-items:center;justify-content:space-between}
.brand{display:inline-flex;gap:11px;align-items:center;color:#73e8fa;font:800 18px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.brand-mark{width:13px;height:13px;border-radius:50%;background:#22d3ee;box-shadow:0 0 16px #22d3ee}
.platform{color:#7196aa;font:700 15px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.segments{display:flex;gap:9px;margin-top:18px}
.segments i{height:7px;flex:1;border-radius:9px;background:rgba(125,166,188,.17)}
.segments i.done{background:#287b95}.segments i.active{background:#22d3ee;box-shadow:0 0 15px #22d3ee}
.main-title{text-align:center;font-size:64px;line-height:1.06;letter-spacing:-2.4px;font-weight:900;color:#eaf7ff;text-shadow:0 0 28px rgba(34,211,238,.19)}
.main-title em{font-style:normal;color:@@ACCENT@@}
.scene-label{display:flex;align-items:center;justify-content:center;gap:17px;color:#97b4c8;font:700 20px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.scene-label b{color:@@ACCENT@@}.scene-label i{width:48px;height:1px;background:linear-gradient(90deg,transparent,@@ACCENT@@)}
.arena{position:relative;min-height:0;border:2px solid rgba(93,178,207,.62);border-radius:22px;background:linear-gradient(145deg,rgba(8,23,43,.94),rgba(6,14,31,.97));box-shadow:inset 0 0 48px rgba(34,211,238,.055),0 14px 36px rgba(0,0,0,.25);overflow:hidden;padding:24px}
.arena:before,.arena:after{content:"";position:absolute;width:88px;height:14px;border-top:2px solid rgba(94,196,225,.58);top:0}
.arena:before{left:42%}.arena:after{right:4%;width:28px}
.panel{height:100%;display:flex;flex-direction:column;position:relative;z-index:1}
.panel-foot{min-height:50px;display:flex;align-items:center;gap:12px;margin-top:auto;padding:10px 7px 0;border-top:1px solid rgba(94,178,207,.23);font:700 15px "Cascadia Code",Consolas,monospace;color:#74bbd1;letter-spacing:.7px}
.panel-foot b{margin-left:auto;color:#b8f6ff}.pulse-dot{width:10px;height:10px;border-radius:50%;background:#10b981;box-shadow:0 0 13px #10b981}
.query-bar{display:flex;align-items:center;gap:12px;padding:15px 20px;border:1px solid rgba(34,211,238,.4);border-radius:12px;background:#071426;color:#ccebf5;font:700 20px/1.4 "Cascadia Code",Consolas,monospace;margin-bottom:20px}
.terminal-dot{flex:none;width:9px;height:9px;border-radius:50%;background:#10b981;box-shadow:0 0 10px #10b981}
.dossier-grid{flex:1;display:grid;grid-template-columns:repeat(3,1fr);gap:20px;align-items:stretch}
.dossier{display:flex;flex-direction:column;justify-content:center;gap:14px;padding:30px 24px;border:2px solid;border-radius:20px;background:linear-gradient(160deg,rgba(10,24,44,.95),rgba(6,14,30,.95));box-shadow:0 10px 30px rgba(0,0,0,.4)}
.dossier-tag{font:800 22px "Cascadia Code",Consolas,monospace;letter-spacing:3px}
.dossier-title{font-size:34px;font-weight:900;color:#f0f9ff;letter-spacing:-.5px}
.dossier-desc{font-size:21px;line-height:1.45;color:#a9c4d6;font-weight:600}
.join-stage{flex:1;display:grid;grid-template-columns:1fr 130px 1fr;gap:14px;align-items:stretch;min-height:0}
.jt-card{display:flex;flex-direction:column;border:2px solid rgba(93,178,207,.55);border-radius:16px;background:rgba(6,16,33,.85);overflow:hidden}
.jt-head{padding:13px 16px;font:800 19px "Cascadia Code",Consolas,monospace;letter-spacing:2px;border-bottom:1px solid rgba(93,178,207,.3)}
.jt-rows{flex:1;display:flex;flex-direction:column;justify-content:space-evenly;padding:12px}
.jt-row{display:flex;align-items:center;gap:10px;padding:11px 13px;border-radius:10px;background:rgba(20,32,58,.85);border:1.5px solid rgba(148,163,184,.25);font-size:22px;font-weight:800;color:#e8f4fb}
.jt-row b{font-family:"Cascadia Code",Consolas,monospace;color:#9fdcf0;min-width:44px}
.jt-row .mono-sub{font-family:"Cascadia Code",Consolas,monospace;color:#8fb6cc;font-size:17px}
.jt-row em{margin-left:auto;font-style:normal;font:700 13px "Cascadia Code",Consolas,monospace;letter-spacing:.5px;color:#7d97a8}
.jt-row.jt-match{border-color:rgba(52,211,153,.55);background:rgba(16,185,129,.1)}
.jt-row.jt-match em{color:#34d399}
.jt-row.jt-null{border-color:rgba(251,191,36,.5);background:rgba(251,191,36,.08)}
.jt-row.jt-null em{color:#fbbf24}
.jt-arrow{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;color:#67e8f9}
.jt-arrow span{font:800 14px "Cascadia Code",Consolas,monospace;letter-spacing:2px;color:#5b8296}
.jt-arrow b{font:800 15px "Cascadia Code",Consolas,monospace;color:#67e8f9;text-align:center;line-height:1.5}
.join-verdict{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px}
.jv-col{display:flex;flex-direction:column;align-items:center;gap:5px;padding:15px 10px;border-radius:14px;border:2px solid}
.jv-col small{font:800 15px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.jv-col b{font:900 30px "Cascadia Code",Consolas,monospace}
.jv-col span{font-size:17px;font-weight:700;color:#a9c4d6}
.jv-bad{border-color:rgba(244,63,94,.55);background:rgba(244,63,94,.1)}
.jv-bad small,.jv-bad b{color:#fb7185}
.jv-good{border-color:rgba(52,211,153,.55);background:rgba(16,185,129,.1)}
.jv-good small,.jv-good b{color:#34d399}
.win-table{flex:1;display:flex;flex-direction:column;border:2px solid rgba(93,178,207,.55);border-radius:16px;overflow:hidden;background:rgba(6,16,33,.8)}
.wr{display:grid;grid-template-columns:1.4fr 1fr .7fr .7fr .8fr;gap:8px;align-items:center;padding:13px 18px;border-bottom:1px solid rgba(93,178,207,.18);font-size:24px;font-weight:800;color:#e8f4fb}
.wr:last-child{border-bottom:0}
.wr-head{background:rgba(10,24,44,.9);font:800 15px "Cascadia Code",Consolas,monospace;letter-spacing:2px;color:#7d97a8}
.wr-name{font-family:"Cascadia Code",Consolas,monospace;color:#9fdcf0}
.wr-sales,.wr-rn,.wr-rk,.wr-dr{text-align:center;font-family:"Cascadia Code",Consolas,monospace}
.wr-rn{color:#67e8f9}.wr-rk{color:#fbbf24}.wr-dr{color:#c084fc}
.wr-tie{background:rgba(251,191,36,.07)}
.wr-tie .wr-rk,.wr-tie .wr-dr{box-shadow:inset 0 -3px 0 rgba(251,191,36,.65)}
.win-legend{display:flex;gap:12px;margin-top:14px}
.wl{flex:1;text-align:center;padding:11px 8px;border-radius:10px;font:800 15px "Cascadia Code",Consolas,monospace;letter-spacing:.5px}
.wl-rn{border:1px solid rgba(103,232,249,.45);color:#67e8f9;background:rgba(34,211,238,.08)}
.wl-rk{border:1px solid rgba(251,191,36,.45);color:#fbbf24;background:rgba(251,191,36,.08)}
.wl-dr{border:1px solid rgba(192,132,252,.5);color:#c084fc;background:rgba(168,85,247,.08)}
.idx-label{display:flex;justify-content:space-between;align-items:center;margin:2px 4px 12px;font:800 17px "Cascadia Code",Consolas,monospace;letter-spacing:2px;color:#8fb6cc}
.idx-label span{color:#5b8296;font-size:14px}
.idx-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.blk{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;aspect-ratio:1.5;border:2px solid rgba(93,178,207,.4);border-radius:14px;background:linear-gradient(160deg,rgba(10,24,44,.9),rgba(6,14,30,.9))}
.blk b{font:900 24px "Cascadia Code",Consolas,monospace;color:#9fdcf0}
.blk span{font:700 14px "Cascadia Code",Consolas,monospace;color:#7d97a8;letter-spacing:1px}
.blk-hit{border-color:#34d399;box-shadow:0 0 22px rgba(52,211,153,.4),inset 0 0 18px rgba(52,211,153,.12);animation:blkPulse 1.4s ease-in-out infinite}
.blk-hit b{color:#34d399}.blk-hit span{color:#a7f3d0}
.idx-dual{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px}
.idx-card{display:flex;flex-direction:column;align-items:center;gap:6px;padding:18px 14px;border-radius:14px;border:2px solid}
.idx-card small{font:800 15px "Cascadia Code",Consolas,monospace;letter-spacing:2px}
.idx-card b{font:900 30px "Cascadia Code",Consolas,monospace}
.idx-card span{font-size:17px;font-weight:700;color:#a9c4d6}
.idx-bad{border-color:rgba(244,63,94,.55);background:rgba(244,63,94,.1)}
.idx-bad small,.idx-bad b{color:#fb7185}
.idx-good{border-color:rgba(52,211,153,.55);background:rgba(16,185,129,.1)}
.idx-good small,.idx-good b{color:#34d399}
.bottom{display:flex;flex-direction:column;justify-content:center;gap:12px;position:relative}
.caption-card{min-height:101px;display:flex;align-items:center;gap:16px;padding:17px 21px;border:1px solid rgba(89,165,194,.42);border-radius:14px;background:linear-gradient(110deg,rgba(16,35,57,.93),rgba(7,17,34,.92));box-shadow:inset 0 0 22px rgba(34,211,238,.04)}
.wave{height:32px;display:flex;align-items:center;gap:4px;flex:none}
.wave i{width:4px;height:10px;border-radius:5px;background:#22d3ee;animation:wave .8s ease-in-out infinite alternate}
.wave i:nth-child(2n){height:21px;animation-delay:.18s}.wave i:nth-child(3n){height:15px;animation-delay:.35s}.wave i:nth-child(4n){height:26px;animation-delay:.1s}
.caption-copy{color:#d4e6f0;font-size:20px;line-height:1.35;font-weight:650}
.takeaway{text-align:center;color:#83eafa;font:800 19px "Cascadia Code",Consolas,monospace;letter-spacing:.4px}
.corner-label{position:absolute;writing-mode:vertical-rl;color:rgba(111,171,193,.56);font:700 13px "Cascadia Code",Consolas,monospace;letter-spacing:3px;top:47%;z-index:1}
.corner-label.left{left:11px;transform:rotate(180deg)}.corner-label.right{right:11px}
[data-reveal]{opacity:0;transform:translateY(14px);transition:opacity .01s linear,transform .01s linear}
@keyframes gridpan{to{background-position:38px 38px}}
@keyframes wave{to{transform:scaleY(.35);opacity:.55}}
@keyframes blkPulse{0%,100%{box-shadow:0 0 14px rgba(52,211,153,.3),inset 0 0 14px rgba(52,211,153,.1)}50%{box-shadow:0 0 30px rgba(52,211,153,.55),inset 0 0 22px rgba(52,211,153,.2)}}
.scanlines{position:absolute;inset:0;pointer-events:none;z-index:5;background:repeating-linear-gradient(0deg,rgba(255,255,255,.025) 0 1px,transparent 1px 3px)}
.fx-vignette{position:absolute;inset:0;pointer-events:none;z-index:4;background:radial-gradient(ellipse at center,transparent 52%,rgba(2,4,10,.55) 100%)}
.fx-laser{position:absolute;left:6%;right:6%;height:3px;top:6%;background:linear-gradient(90deg,transparent,#22d3ee,#a855f7,transparent);box-shadow:0 0 18px #22d3ee,0 0 46px rgba(168,85,247,.55);transform:translateY(0);animation:fxLaser 4.6s ease-in-out infinite;pointer-events:none;z-index:6;border-radius:99px}
@keyframes fxLaser{0%,100%{transform:translateY(0);opacity:.12}50%{transform:translateY(1600px);opacity:.9}}
.fx-float{position:absolute;border-radius:50%;pointer-events:none;z-index:3;animation:fxFloat linear infinite}
@keyframes fxFloat{0%{transform:translateY(0);opacity:0}12%{opacity:.75}88%{opacity:.45}100%{transform:translateY(-52vh);opacity:0}}
.wr-tie .wr-rk,.wr-tie .wr-dr{animation:tieGlow 1.6s ease-in-out infinite}
@keyframes tieGlow{0%,100%{text-shadow:0 0 0 rgba(251,191,36,0)}50%{text-shadow:0 0 14px rgba(251,191,36,.85)}}
.jt-match{animation:matchPulse 1.4s ease-in-out infinite}
@keyframes matchPulse{0%,100%{box-shadow:0 0 0 rgba(52,211,153,0)}50%{box-shadow:0 0 18px rgba(52,211,153,.5)}}
.blk-hit{animation:blkPulse 1.2s ease-in-out infinite,blkHitRing 1.2s ease-in-out infinite}
@keyframes blkHitRing{0%,100%{transform:scale(1)}50%{transform:scale(1.06)}}
.dossier{animation:dossierFloat 7s ease-in-out infinite}
.dossier:nth-child(2){animation-delay:1.2s}.dossier:nth-child(3){animation-delay:2.4s}
@keyframes dossierFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}
.idx-card{transition:transform .3s ease,box-shadow .3s ease}
.idx-card:hover{transform:translateY(-3px)}
.sq-inner{margin:6px 0 10px;padding:14px 16px;border:1.5px dashed rgba(251,191,36,.55);border-radius:12px;background:rgba(251,191,36,.07)}
.sq-inner-tag{font:800 14px "Cascadia Code",Consolas,monospace;letter-spacing:1.5px;color:#fbbf24;margin-bottom:8px}
.sq-inner code{display:block;font:700 18px/1.5 "Cascadia Code",Consolas,monospace;color:#fde68a}
</style></head>
<body><div class="viewport"><div class="canvas">
  <div class="frame"></div><div class="corner-label left">STATUS TELEMETRY</div><div class="corner-label right">REELS / SHORTS 9:16</div>
  <div class="content">
    <header class="top">
      <div class="brand-row"><div class="brand"><span class="brand-mark"></span>@@BRAND@@</div><div class="platform">1080 × 1920&nbsp; / &nbsp;VERTICAL</div></div>
      <div class="segments">@@SEGMENTS@@</div>
      <h1 class="main-title">@@TITLE_WHITE@@ <em>@@TITLE_ACC@@</em></h1>
      <div class="scene-label"><i></i><b>SCENE @@STEP@@</b><span>@@SECTION@@</span><i></i></div>
    </header>
    <main class="arena">@@PANEL@@</main>
    <footer class="bottom"><div class="caption-card"><div class="wave"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div><div class="caption-copy">@@NARRATION@@</div></div><div class="takeaway">@@FOOTER@@</div></footer>
  </div>
</div></div>
<script>
window.__setStudioProgress=function(wp){const p=Math.max(0,Math.min(1,Number(wp)||0));document.querySelectorAll('[data-reveal]').forEach(el=>{const d=Number(el.dataset.reveal||0);const f=Math.max(0,Math.min(1,(p-d+.08)/.12));el.style.opacity=f.toFixed(3);el.style.transform='translateY('+((1-f)*14).toFixed(1)+'px)'});};
window.__setStudioProgress(1);
// ---- V18 FX LAYER: ambient particles + laser sweep + scanlines + vignette + typewriter ----
(function(){
  const arena=document.querySelector('.arena')||document.body;
  for(let i=0;i<8;i++){
    const d=document.createElement('div');d.className='fx-float';
    const sz=(3+Math.random()*5).toFixed(1);
    d.style.cssText='left:'+(Math.random()*96).toFixed(1)+'%;bottom:-14px;width:'+sz+'px;height:'+sz+'px;background:'+(i%2?'#a855f7':'#22d3ee')+';opacity:.5;animation-duration:'+(7+Math.random()*7).toFixed(1)+'s;animation-delay:'+(Math.random()*6).toFixed(1)+'s;';
    arena.appendChild(d);
  }
  const laser=document.createElement('div');laser.className='fx-laser';arena.appendChild(laser);
  const scan=document.createElement('div');scan.className='scanlines';arena.appendChild(scan);
  const vig=document.createElement('div');vig.className='fx-vignette';arena.appendChild(vig);
  const qts=Array.from(document.querySelectorAll('.qt'));
  const orig=window.__setStudioProgress;
  window.__setStudioProgress=function(wp,lp){
    orig(wp,lp);
    const p=Math.max(0,Math.min(1,Number(wp)||0));
    qts.forEach(el=>{
      const full=el.dataset.full||(el.dataset.full=el.textContent);
      const n=Math.max(0,Math.min(full.length,Math.floor(p*1.18*full.length)));
      el.textContent=full.slice(0,n);
    });
  };
  window.__setStudioProgress(1);
})();
</script></body></html>"""
    replacements = {
        "@@W@@": str(width),
        "@@H@@": str(height),
        "@@S@@": f"{scale:.6f}",
        "@@ACCENT@@": accent,
        "@@SEGMENTS@@": segments,
        "@@STEP@@": step,
        "@@SECTION@@": section_title,
        "@@TITLE_WHITE@@": title_white,
        "@@TITLE_ACC@@": title_acc,
        "@@BRAND@@": brand_html,
        "@@PANEL@@": panel_html,
        "@@NARRATION@@": narration,
        "@@FOOTER@@": footer,
    }
    for token, value in replacements.items():
        template = template.replace(token, value)
    return template


def _build_pro_html(scene: Dict[str, Any], width: int, height: int, tone: str = "auto_2026_director") -> str:
    vd = dict(scene.get("visual_data") or {})
    mode = str(scene.get("visual_type") or vd.get("_pro_mode") or "v24_editorial_cards")
    prof = get_tone_profile(tone, scene_tone=scene.get("scene_tone"), role=str(scene.get("role") or ""))
    acc_key = str(vd.get("accent_color") or prof.get("accent_key") or "cyan")
    acc = _ACCENT_HEX.get(acc_key, "#38BDF8")

    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = f'<span class="at">@</span>{html.escape(raw_wm[1:])}' if raw_wm.startswith("@") else html.escape(raw_wm)
    hud_pill = html.escape(str(vd.get("hud_pill") or _studio_pro_label(mode).upper()))
    h_w = html.escape(str(vd.get("headline_white") or ""))
    h_a = html.escape(str(vd.get("headline_accent") or ""))
    footer = html.escape(str(vd.get("footer_note") or ""))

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

    safe_state = {
        "mode": mode,
        "acc": acc,
        "vd": vd,
    }

    if mode == "v17_sql_groupby_xray" and str(vd.get("phase") or "") in ("trap", "groupby", "count_star", "count_col"):
        return _build_v17_sql_xray_html(scene, width, height)
    if mode in ("v18_sql_xray_hub", "v19_sql_cte_subquery") and str(vd.get("chapter") or "") in (
        "overview", "joins", "windows", "indexes", "cte", "subquery", "verdict",
    ):
        brand = ("STUDIO V19 <span>•</span> SQL CTE vs SUBQUERY" if mode == "v19_sql_cte_subquery"
                 else "STUDIO V18 <span>•</span> SQL X-RAY HUB")
        return _build_v18_sql_xray_hub_html(scene, width, height, brand_html=brand)

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px; height: {height}px; overflow: hidden;
    background: radial-gradient(circle at 50% 18%, #10254A 0%, #071124 58%, #030712 100%);
    color: #F8FAFC;
    font-family: "Nirmala UI", "Segoe UI", "Noto Sans Devanagari", system-ui, sans-serif;
  }}
  .grid-bg {{
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(56,189,248,0.06) 1px, transparent 1px),
      linear-gradient(90deg, rgba(56,189,248,0.06) 1px, transparent 1px);
    background-size: 46px 46px;
  }}
  .root {{
    position: relative; width: 100%; height: 100%; z-index: 2;
    display: flex; flex-direction: column;
    padding: {int(30*sc)}px {pad_x}px {int(38*sc)}px;
    gap: {int(16*sc)}px;
  }}
  .seg-bar {{ display: flex; gap: 8px; height: 6px; }}
  .seg {{ flex: 1; border-radius: 999px; background: rgba(148,163,184,0.22); }}
  .seg.done {{ background: rgba(56,189,248,0.65); }}
  .seg.act {{ background: {acc}; box-shadow: 0 0 12px {acc}; }}
  .top-row {{ display: flex; align-items: center; justify-content: space-between; }}
  .wm-pill {{
    padding: {int(8*sc)}px {int(20*sc)}px; border-radius: 999px;
    background: rgba(15,23,42,0.92); border: 1.8px solid rgba(148,163,184,0.34);
    font-size: {int(22*sc)}px; font-weight: 800; color: #FFFFFF;
  }}
  .wm-pill .at {{ color: #FB923C; }}
  .hud-pill {{
    padding: {int(8*sc)}px {int(20*sc)}px; border-radius: 999px;
    background: rgba(15,23,42,0.92); border: 2px solid {acc};
    color: {acc}; font-size: {int(19*sc)}px; font-weight: 900; letter-spacing: 1.8px;
  }}
  .headline {{
    text-align: center; line-height: 1.14; font-size: {hl_px}px; font-weight: 900;
    text-shadow: 0 6px 24px rgba(0,0,0,0.65);
  }}
  .headline .acc {{ color: {acc}; }}
  .stage {{
    flex: 1; position: relative; border-radius: {int(28*sc)}px;
    background: rgba(8, 16, 36, 0.84);
    border: 2px solid rgba(148,163,184,0.22);
    box-shadow: 0 24px 60px rgba(0,0,0,0.62), inset 0 0 40px rgba(56,189,248,0.06);
    padding: {int(28*sc)}px;
    display: flex; flex-direction: column; justify-content: space-evenly; gap: {int(18*sc)}px;
    overflow: hidden;
  }}
  .card {{
    background: rgba(15, 25, 48, 0.94);
    border: 2px solid rgba(148,163,184,0.24);
    border-radius: {int(20*sc)}px;
    padding: {int(22*sc)}px {int(24*sc)}px;
    transition: opacity 0.25s ease, transform 0.25s ease;
  }}
  .flow-arrow {{
    text-align: center; font-size: {int(26*sc)}px; font-weight: 900;
    color: {acc}; letter-spacing: 2px; opacity: 0.88;
    line-height: 1; padding: {int(2*sc)}px 0;
  }}
  .mono {{ font-family: "Cascadia Code", Consolas, monospace; }}
  .code-bar {{
    background: rgba(5, 10, 22, 0.96); border: 2px solid {acc}66;
    border-radius: 16px; padding: {int(18*sc)}px {int(20*sc)}px;
    font-family: "Cascadia Code", monospace; font-size: {int(25*sc)}px; font-weight: 700; color: #E2E8F0;
    line-height: 1.42; word-break: break-word;
  }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: {int(18*sc)}px; }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: {int(14*sc)}px; }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: {int(16*sc)}px; }}
  .pill-badge {{
    display: inline-block; padding: {int(8*sc)}px {int(18*sc)}px; border-radius: 12px;
    font-size: {int(21*sc)}px; font-weight: 900; letter-spacing: 0.6px;
  }}
  .row-item {{
    padding: {int(16*sc)}px {int(18*sc)}px; border-radius: 14px;
    background: rgba(20, 32, 58, 0.92); border: 1.8px solid rgba(148,163,184,0.24);
    font-size: {int(25*sc)}px; font-weight: 800; color: #F8FAFC;
    margin-bottom: {int(12*sc)}px;
  }}
  .row-item:last-child {{ margin-bottom: 0; }}
  .row-hit {{ border-color: #34D399; background: rgba(52,211,153,0.16); color: #A7F3D0; }}
  .row-drop {{ border-color: #F43F5E88; background: rgba(244,63,94,0.12); color: #FDA4AF; opacity: 0.6; text-decoration: line-through; }}
  .meter-track {{
    width: 100%; height: {int(28*sc)}px; border-radius: 999px;
    background: rgba(30,41,59,0.92); overflow: hidden; border: 1.5px solid rgba(148,163,184,0.28);
  }}
  .meter-fill {{ height: 100%; border-radius: 999px; background: linear-gradient(90deg, {acc}, #34D399); }}
  .footer-pill {{
    align-self: center; padding: {int(12*sc)}px {int(30*sc)}px; border-radius: 999px;
    background: rgba(15,23,42,0.94); border: 2px solid {acc};
    color: #FFFFFF; font-size: {int(23*sc)}px; font-weight: 800; text-align: center;
  }}
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <div class="root">
    <div class="seg-bar">{seg_html}</div>
    <div class="top-row">
      <div class="wm-pill">{wm_html}</div>
      <div class="hud-pill">{hud_pill}</div>
    </div>
    <div class="headline">{h_w} <span class="acc">{h_a}</span></div>
    <div class="stage" id="proStage"></div>
    {f'<div class="footer-pill" id="footerPill">{footer}</div>' if footer else ''}
  </div>

  <script>
    const ST = {json.dumps(safe_state, ensure_ascii=False)};
    const stage = document.getElementById('proStage');
    const vd = ST.vd || {{}};
    const acc = ST.acc || '#38BDF8';
    const esc = (s) => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    const PAL = {{ cyan:'#38BDF8', emerald:'#34D399', amber:'#FBBF24', rose:'#F43F5E', purple:'#C084FC' }};
    const items = [];

    function addReveal(el, dp) {{
      items.push({{ el, dp }});
      return el;
    }}

    if (ST.mode === 'v17_sql_simulator') {{
      const sqlBox = document.createElement('div');
      sqlBox.className = 'code-bar';
      sqlBox.textContent = vd.sql_clause || 'SELECT * FROM users JOIN orders ...';
      stage.appendChild(addReveal(sqlBox, 0.04));

      const g2 = document.createElement('div');
      g2.className = 'grid-2';
      const lCol = document.createElement('div'); lCol.className = 'card';
      lCol.innerHTML = '<div class="mono" style="color:#38BDF8;font-size:21px;font-weight:900;margin-bottom:16px;">LEFT TABLE (USERS)</div>';
      const hits = new Set(vd.match_indices || [0]);
      const drops = new Set(vd.dropped_indices || []);
      (vd.left_rows || []).forEach((r, i) => {{
        const cls = drops.has(i) ? 'row-item row-drop' : (hits.has(i) ? 'row-item row-hit' : 'row-item');
        lCol.innerHTML += `<div class="${{cls}}">${{esc(r)}}</div>`;
      }});
      const rCol = document.createElement('div'); rCol.className = 'card';
      rCol.innerHTML = '<div class="mono" style="color:#FBBF24;font-size:21px;font-weight:900;margin-bottom:16px;">RIGHT TABLE / FILTER</div>';
      (vd.right_rows || []).forEach((r, i) => {{
        const cls = drops.has(i) ? 'row-item row-drop' : (hits.has(i) ? 'row-item row-hit' : 'row-item');
        rCol.innerHTML += `<div class="${{cls}}">${{esc(r)}}</div>`;
      }});
      g2.appendChild(addReveal(lCol, 0.16));
      g2.appendChild(addReveal(rCol, 0.28));
      stage.appendChild(g2);

      const flowTag = document.createElement('div');
      flowTag.className = 'flow-arrow';
      flowTag.textContent = '↓  ROW MATCH • FILTER • WINDOW EVALUATION  ↓';
      stage.appendChild(addReveal(flowTag, 0.36));

      const res = document.createElement('div');
      res.className = 'card';
      res.style.borderColor = acc;
      res.style.display = 'flex'; res.style.justifyContent = 'space-between'; res.style.alignItems = 'center';
      res.innerHTML = `<div style="font-size:30px;font-weight:900;color:#FFFFFF;">${{esc(vd.result_badge || 'OUTPUT')}}</div>` +
        `<div class="pill-badge" style="background:${{acc}}24;color:${{acc}};border:2px solid ${{acc}}">${{esc(vd.metric || 'SQL VERIFIED')}}</div>`;
      stage.appendChild(addReveal(res, 0.45));

    }} else if (ST.mode === 'v17_sql_groupby_xray') {{
      const phase = vd.phase || 'trap';
      const rows = vd.rows || [];
      const nullSet = new Set(vd.null_indices || []);
      const cols = vd.columns || ['emp_id', 'dept', 'bonus'];
      const CSN = '#22d3ee', CVL = '#a855f7', CGRN = '#10b981', CRED = '#f43f5e';

      const kf = document.createElement('style');
      kf.textContent = `
        @keyframes v17drift {{ 0% {{transform:translateY(0);opacity:0}} 12% {{opacity:.85}} 100% {{transform:translateY(-420px);opacity:0}} }}
        @keyframes v17sweepY {{ 0% {{top:2%}} 100% {{top:96%}} }}
        @keyframes v17jitter {{ 0%,100% {{transform:translateX(0)}} 25% {{transform:translateX(-4px)}} 75% {{transform:translateX(4px)}} }}
        @keyframes v17glowRed {{ 0%,100% {{box-shadow:0 0 0 rgba(244,63,94,0)}} 50% {{box-shadow:0 0 20px rgba(244,63,94,.9)}} }}
        @keyframes v17squash {{ 0% {{transform:scaleY(1)}} 35% {{transform:scaleX(1.05) scaleY(.95)}} 70% {{transform:scale(1)}} 100% {{transform:scale(1)}} }}
        @keyframes v17scanX {{ 0%,100% {{opacity:.45}} 50% {{opacity:1}} }}
      `;
      document.head.appendChild(kf);

      const amb = document.createElement('div');
      amb.style.cssText = 'position:absolute;inset:0;overflow:hidden;pointer-events:none;z-index:0;';
      for (let i = 0; i < 22; i++) {{
        const p = document.createElement('div');
        const sz = (4 + Math.random() * 5).toFixed(1);
        p.style.cssText = `position:absolute;left:${{(Math.random()*100).toFixed(1)}}%;bottom:-24px;width:${{sz}}px;height:${{sz}}px;border-radius:50%;background:${{i%3===0?CVL:CSN}};opacity:.55;animation:v17drift ${{(6+Math.random()*6).toFixed(1)}}s linear ${{(Math.random()*6).toFixed(1)}}s infinite;`;
        amb.appendChild(p);
      }}
      stage.appendChild(amb);

      const wrap = document.createElement('div');
      wrap.style.cssText = 'position:relative;z-index:2;flex:1;display:flex;flex-direction:column;justify-content:space-evenly;gap:12px;';
      stage.appendChild(wrap);

      const cellTxt = (v) => (v === null || v === undefined || v === '') ? 'NULL' : String(v);
      const buildTable = (tintTrap) => {{
        const t = document.createElement('div');
        t.className = 'card';
        t.style.cssText = 'position:relative;overflow:hidden;padding:16px 18px;';
        const hd = document.createElement('div');
        hd.style.cssText = 'display:grid;grid-template-columns:0.8fr 1fr 1.3fr;gap:10px;margin-bottom:12px;';
        cols.forEach(c => {{
          const h = document.createElement('div');
          h.className = 'mono';
          h.style.cssText = 'font-size:21px;font-weight:900;color:#94A3B8;text-align:center;letter-spacing:1px;';
          h.textContent = c;
          hd.appendChild(h);
        }});
        t.appendChild(addReveal(hd, 0.04));
        rows.forEach((r, i) => {{
          const isNull = nullSet.has(i);
          const row = document.createElement('div');
          row.style.cssText = 'display:grid;grid-template-columns:0.8fr 1fr 1.3fr;gap:10px;margin-bottom:11px;align-items:center;';
          r.forEach((v, ci) => {{
            const isTarget = (ci === 2);
            let bg = 'rgba(20,32,58,0.92)', bd = 'rgba(148,163,184,0.22)', fg = '#F8FAFC';
            if (tintTrap && isTarget && isNull) {{ bg = 'rgba(244,63,94,0.22)'; bd = CRED; fg = '#FDA4AF'; }}
            const c = document.createElement('div');
            c.className = 'mono';
            c.style.cssText = `text-align:center;font-size:28px;font-weight:800;padding:16px 8px;border-radius:12px;background:${{bg}};border:1.8px solid ${{bd}};color:${{fg}};`;
            if (tintTrap && isTarget && isNull) {{
              c.style.animation = 'v17glowRed 1.1s ease-in-out infinite';
              const inner = document.createElement('span');
              inner.style.cssText = 'display:inline-block;animation:v17jitter .35s ease-in-out infinite;';
              inner.textContent = cellTxt(v);
              c.appendChild(inner);
            }} else {{
              c.textContent = cellTxt(v);
            }}
            row.appendChild(c);
          }});
          t.appendChild(addReveal(row, 0.12 + i * 0.06));
        }});
        return t;
      }};

      if (phase === 'trap') {{
        const lbl = document.createElement('div');
        lbl.className = 'card';
        lbl.style.cssText = 'text-align:center;';
        lbl.innerHTML = `<div class="mono" style="font-size:22px;font-weight:900;color:${{CSN}};">X-RAY SCAN ▸ TABLE: ${{esc(vd.table_name || 'employees')}}</div><div style="font-size:20px;color:#94A3B8;margin-top:6px;">${{rows.length}} rows · ${{(vd.null_indices||[]).length}} NULL cells in the bonus column</div>`;
        wrap.appendChild(addReveal(lbl, 0.02));
        const t = buildTable(true);
        const scan = document.createElement('div');
        scan.style.cssText = `position:absolute;left:4%;right:4%;top:2%;height:4px;background:linear-gradient(90deg,transparent,${{CSN}},transparent);box-shadow:0 0 20px ${{CSN}};animation:v17sweepY 2.8s ease-in-out infinite;`;
        t.appendChild(scan);
        wrap.appendChild(t);
        const call = document.createElement('div');
        call.className = 'card';
        call.style.cssText = `border-color:${{CRED}};border-left:10px solid ${{CRED}};color:#FECDD3;font-size:26px;font-weight:900;text-align:center;`;
        call.textContent = vd.callout || '⚠️ NULL = Empty / Missing Value!';
        wrap.appendChild(addReveal(call, 0.55));

      }} else if (phase === 'groupby') {{
        const sql = document.createElement('div');
        sql.className = 'code-bar';
        sql.textContent = vd.sql_clause || 'SELECT dept, COUNT(*), COUNT(bonus) FROM employees GROUP BY dept;';
        wrap.appendChild(addReveal(sql, 0.04));
        const rowWrap = document.createElement('div');
        rowWrap.style.cssText = 'display:grid;grid-template-columns:1fr 1fr;gap:14px;flex:1;';
        (vd.buckets || []).forEach((bk, bi) => {{
          const col = (bk.color === 'purple') ? CVL : CSN;
          const b = document.createElement('div');
          b.className = 'card';
          b.style.cssText = `border-color:${{col}};display:flex;flex-direction:column;justify-content:space-evenly;gap:8px;animation:v17squash .6s ease ${{(0.4 + bi*0.2).toFixed(2)}}s;`;
          const head = document.createElement('div');
          head.style.cssText = `display:flex;justify-content:space-between;align-items:center;color:${{col}};font-weight:900;font-size:23px;`;
          head.innerHTML = `<span>BUCKET: ${{esc(bk.name)}}</span><span class="mono" style="font-size:19px;color:#94A3B8;">${{(bk.rows||[]).length}} rows</span>`;
          b.appendChild(head);
          (bk.rows || []).forEach((r, ri) => {{
            const isNull = (r[2] === null || r[2] === undefined);
            const mc = document.createElement('div');
            mc.className = 'row-item';
            mc.style.cssText = `font-size:21px;padding:11px 12px;margin-bottom:0;` + (isNull ? `border-color:${{CRED}}88;background:rgba(244,63,94,.12);color:#FDA4AF;` : '');
            mc.textContent = `#${{r[0]}} | ${{esc(r[1])}} | bonus: ${{isNull ? 'NULL' : esc(r[2])}}`;
            b.appendChild(addReveal(mc, 0.20 + bi*0.10 + ri*0.07));
          }});
          rowWrap.appendChild(addReveal(b, 0.12 + bi*0.10));
        }});
        wrap.appendChild(rowWrap);

      }} else if (phase === 'count_star') {{
        const banner = document.createElement('div');
        banner.className = 'card';
        banner.style.cssText = `border-color:${{CGRN}};text-align:center;`;
        banner.innerHTML = `<div class="mono" style="font-size:30px;font-weight:900;color:${{CGRN}};">COUNT(*)</div><div style="font-size:22px;color:#E2E8F0;margin-top:6px;">${{esc(vd.sub || 'Scans Entire Row Existence (Includes NULLs)')}}</div>`;
        wrap.appendChild(addReveal(banner, 0.04));

        const t = document.createElement('div');
        t.className = 'card';
        t.style.cssText = 'position:relative;overflow:hidden;padding:14px 18px;';
        const laser = document.createElement('div');
        laser.style.cssText = `position:absolute;left:3%;right:3%;top:2%;height:5px;background:${{CSN}};box-shadow:0 0 24px ${{CSN}};animation:v17sweepY 3.6s linear infinite;`;
        t.appendChild(laser);
        rows.forEach((r, i) => {{
          const isNull = nullSet.has(i);
          const rr = document.createElement('div');
          rr.style.cssText = `display:flex;justify-content:space-between;align-items:center;gap:8px;padding:10px 14px;margin-bottom:7px;border-radius:12px;background:rgba(16,185,129,0.16);border:1.8px solid ${{CGRN}}88;font-size:23px;font-weight:800;color:#D1FAE5;`;
          rr.innerHTML = `<span class="mono">#${{r[0]}} · ${{esc(r[1])}} · ${{isNull ? 'NULL' : esc(r[2])}} ${{isNull ? '<span style="color:#94A3B8;font-size:19px;">row exists!</span>' : ''}}</span><span class="mono" style="color:${{CGRN}};font-weight:900;font-size:25px;">+1</span>`;
          t.appendChild(addReveal(rr, 0.14 + i * 0.08));
        }});
        wrap.appendChild(t);

        const cnt = document.createElement('div');
        cnt.style.cssText = 'display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;';
        const cts = vd.counts || {{}};
        [['IT', cts.IT, CSN], ['SALES', cts.SALES, CVL], ['TOTAL', cts.TOTAL, CGRN]].forEach((c, i) => {{
          const cc = document.createElement('div');
          cc.className = 'card';
          cc.style.cssText = `border-color:${{c[2]}};text-align:center;`;
          cc.innerHTML = `<div class="mono" style="font-size:18px;color:#94A3B8;">${{c[0]}}</div><div class="mono" style="font-size:34px;font-weight:900;color:${{c[2]}};margin-top:4px;">${{c[1]}}</div>`;
          cnt.appendChild(addReveal(cc, 0.60 + i * 0.06));
        }});
        wrap.appendChild(cnt);

      }} else {{
        const banner = document.createElement('div');
        banner.className = 'card';
        banner.style.cssText = `border-color:${{CVL}};text-align:center;`;
        banner.innerHTML = `<div class="mono" style="font-size:30px;font-weight:900;color:${{CVL}};">COUNT(bonus)</div><div style="font-size:22px;color:#E2E8F0;margin-top:6px;">${{esc(vd.sub || "Inspects ONLY 'bonus' Column (Skips NULLs)")}}</div>`;
        wrap.appendChild(addReveal(banner, 0.04));

        const t = document.createElement('div');
        t.className = 'card';
        t.style.cssText = 'padding:14px 18px;';
        rows.forEach((r, i) => {{
          const isNull = nullSet.has(i);
          const rr = document.createElement('div');
          rr.style.cssText = `display:flex;justify-content:space-between;align-items:center;gap:8px;padding:10px 14px;margin-bottom:7px;border-radius:12px;font-size:23px;font-weight:800;` +
            (isNull ? `background:rgba(244,63,94,0.16);border:1.8px solid ${{CRED}};color:#FDA4AF;animation:v17glowRed 1.1s ease-in-out infinite;`
                    : `background:rgba(16,185,129,0.16);border:1.8px solid ${{CGRN}}88;color:#D1FAE5;`);
          const badge = isNull
            ? `<span class="mono" style="color:${{CRED}};font-weight:900;font-size:22px;">🚫 SKIP (NULL)</span>`
            : `<span class="mono" style="color:${{CGRN}};font-weight:900;font-size:25px;">+1</span>`;
          rr.innerHTML = `<span class="mono">#${{r[0]}} · ${{esc(r[1])}} · bonus: ${{isNull ? 'NULL' : esc(r[2])}}</span>${{badge}}`;
          t.appendChild(addReveal(rr, 0.12 + i * 0.07));
        }});
        wrap.appendChild(t);

        const cnt = document.createElement('div');
        cnt.style.cssText = 'display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;';
        const cts = vd.counts || {{}};
        [['IT', cts.IT, CSN], ['SALES', cts.SALES, CVL], ['TOTAL', cts.TOTAL, CGRN]].forEach((c, i) => {{
          const cc = document.createElement('div');
          cc.className = 'card';
          cc.style.cssText = `border-color:${{c[2]}};text-align:center;`;
          cc.innerHTML = `<div class="mono" style="font-size:18px;color:#94A3B8;">${{c[0]}}</div><div class="mono" style="font-size:34px;font-weight:900;color:${{c[2]}};margin-top:4px;">${{c[1]}}</div>`;
          cnt.appendChild(addReveal(cc, 0.50 + i * 0.05));
        }});
        wrap.appendChild(cnt);

        const vcard = document.createElement('div');
        vcard.className = 'card';
        vcard.style.cssText = 'border-color:#FBBF24;padding:14px 18px;';
        vcard.innerHTML = '<div class="mono" style="font-size:18px;color:#FBBF24;font-weight:900;margin-bottom:8px;">FINAL VERDICT — COUNT(*) vs COUNT(bonus)</div>';
        (vd.verdict || []).forEach((v, i) => {{
          const vr = document.createElement('div');
          vr.style.cssText = 'display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:8px;padding:8px 10px;margin-bottom:6px;border-radius:10px;background:rgba(20,32,58,.7);font-size:22px;font-weight:800;text-align:center;';
          vr.innerHTML = `<span style="color:#94A3B8;">${{esc(v.dept)}}</span><span class="mono" style="color:${{CSN}};">${{v.star}}</span><span class="mono" style="color:${{CVL}};">${{v.col}}</span>`;
          vcard.appendChild(addReveal(vr, 0.66 + i * 0.05));
        }});
        wrap.appendChild(vcard);

        const tk = document.createElement('div');
        tk.className = 'footer-pill';
        tk.style.cssText = `animation:v17scanX 1.6s ease-in-out infinite;font-size:22px;`;
        tk.textContent = vd.takeaway || 'COUNT(*) = All Rows  |  COUNT(col) = Non-NULL Values Only';
        wrap.appendChild(addReveal(tk, 0.86));
      }}

    }} else if (ST.mode === 'v18_agent_loop' || ST.mode === 'v26_multi_agent_ops') {{
      const list = vd.steps || vd.stages || [];
      const wrap = document.createElement('div');
      wrap.style.display = 'flex'; wrap.style.flexDirection = 'column'; wrap.style.gap = '14px'; wrap.style.justifyContent = 'space-evenly';
      list.forEach((st, i) => {{
        const title = Array.isArray(st) ? st[0] : (st.title || `Step ${{i+1}}`);
        const desc = Array.isArray(st) ? st[1] : (st.desc || '');
        const cKey = Array.isArray(st) && st[2] ? st[2] : (i === list.length - 1 ? 'emerald' : 'cyan');
        const col = PAL[cKey] || acc;
        const c = document.createElement('div');
        c.className = 'card';
        c.style.borderColor = col;
        c.style.borderLeft = `8px solid ${{col}}`;
        c.innerHTML = `<div class="mono" style="color:${{col}};font-size:23px;font-weight:900;margin-bottom:8px;">${{esc(title)}}</div>` +
          `<div style="font-size:29px;font-weight:800;color:#FFFFFF;line-height:1.3;">${{esc(desc)}}</div>`;
        wrap.appendChild(addReveal(c, 0.08 + i * 0.13));
        if (i < list.length - 1) {{
          const arr = document.createElement('div');
          arr.className = 'flow-arrow';
          arr.textContent = '↓';
          wrap.appendChild(addReveal(arr, 0.12 + i * 0.13));
        }}
      }});
      stage.appendChild(wrap);

      const tr = document.createElement('div');
      tr.className = 'code-bar';
      tr.style.borderColor = '#34D399';
      tr.style.textAlign = 'center';
      tr.innerHTML = `<span style="color:#34D399;">✓ ${{esc(vd.trace_line || vd.audit_badge || 'AGENT LOOP CONVERGED')}}</span>`;
      stage.appendChild(addReveal(tr, 0.62));

    }} else if (ST.mode === 'v19_storage_pruning') {{
      const qb = document.createElement('div'); qb.className = 'code-bar'; qb.textContent = vd.query_box || 'WHERE date = ...';
      stage.appendChild(addReveal(qb, 0.06));

      const grid = document.createElement('div'); grid.className = 'grid-4';
      const scanSet = new Set(vd.scanned_indices || [5]);
      (vd.blocks || []).forEach((b, i) => {{
        const hit = scanSet.has(i);
        const col = hit ? (vd.scan_mode === 'full' ? '#F43F5E' : '#34D399') : '#475569';
        const bc = document.createElement('div'); bc.className = 'card';
        bc.style.borderColor = col;
        bc.style.minHeight = '145px';
        bc.style.display = 'flex'; bc.style.flexDirection = 'column'; bc.style.justifyContent = 'center';
        bc.style.opacity = hit ? '1' : '0.52';
        bc.style.background = hit ? (col + '22') : 'rgba(15,23,42,0.75)';
        bc.innerHTML = `<div class="mono" style="font-size:23px;font-weight:900;color:${{col}};">${{esc(b[0])}}</div>` +
          `<div style="font-size:29px;font-weight:900;color:#FFFFFF;margin-top:8px;">${{esc(b[1])}}</div>`;
        grid.appendChild(addReveal(bc, 0.14 + i * 0.05));
      }});
      stage.appendChild(grid);

      const sum = document.createElement('div'); sum.className = 'grid-2';
      sum.innerHTML = `<div class="card" style="border-color:${{acc}}"><div class="mono" style="color:${{acc}};font-size:20px;">I/O SCOPE</div><div style="font-size:30px;font-weight:900;margin-top:6px;">${{esc(vd.left_metric || '')}}</div></div>` +
        `<div class="card" style="border-color:#34D399"><div class="mono" style="color:#34D399;font-size:20px;">LATENCY & COST</div><div style="font-size:30px;font-weight:900;margin-top:6px;">${{esc(vd.right_metric || '')}}</div></div>`;
      stage.appendChild(addReveal(sum, 0.56));

    }} else if (ST.mode === 'v21_api_inspector') {{
      const top = document.createElement('div'); top.className = 'card'; top.style.borderColor = acc;
      top.style.display = 'flex'; top.style.justifyContent = 'space-between'; top.style.alignItems = 'center';
      top.innerHTML = `<div><span class="pill-badge" style="background:${{acc}};color:#040914;margin-right:10px;">${{esc(vd.method || 'POST')}}</span><span class="mono" style="font-size:25px;font-weight:800;">${{esc(vd.endpoint || '/v1/api')}}</span></div>` +
        `<div class="pill-badge" style="background:#34D39926;color:#34D399;border:2px solid #34D399">${{esc(vd.status_code || '200 OK')}}</div>`;
      stage.appendChild(addReveal(top, 0.06));

      const auth = document.createElement('div'); auth.className = 'card'; auth.style.borderColor = '#34D399';
      auth.innerHTML = `<div class="mono" style="color:#34D399;font-size:23px;font-weight:900;">AUTH & LATENCY: ${{esc(vd.auth_badge || 'VERIFIED')}} · ${{esc(vd.latency || '24ms')}}</div>`;
      stage.appendChild(addReveal(auth, 0.18));

      const diffBox = document.createElement('div'); diffBox.className = 'card';
      diffBox.innerHTML = '<div class="mono" style="color:#94A3B8;font-size:21px;font-weight:800;margin-bottom:16px;">PAYLOAD & HEADER DIFF</div>';
      (vd.diff_lines || []).forEach((dl, i) => {{
        const txt = Array.isArray(dl) ? dl[0] : String(dl);
        const kind = Array.isArray(dl) ? dl[1] : 'good';
        const col = kind === 'bad' ? '#F43F5E' : '#34D399';
        const line = document.createElement('div'); line.className = 'row-item';
        line.style.borderColor = col; line.style.background = col + '18'; line.style.color = '#FFFFFF';
        line.style.fontFamily = 'Cascadia Code, monospace'; line.style.fontSize = '24px'; line.style.padding = '20px 22px';
        line.textContent = txt;
        diffBox.appendChild(addReveal(line, 0.28 + i * 0.12));
      }});
      stage.appendChild(diffBox);

    }} else if (ST.mode === 'v23_decision_tree') {{
      const q = document.createElement('div'); q.className = 'card'; q.style.borderColor = acc; q.style.textAlign = 'center';
      q.innerHTML = `<div class="mono" style="color:${{acc}};font-size:21px;font-weight:900;">CONDITION</div><div style="font-size:33px;font-weight:900;margin-top:8px;">${{esc(vd.root_q || '')}}</div>`;
      stage.appendChild(addReveal(q, 0.08));

      const bRow = document.createElement('div'); bRow.className = 'grid-2';
      [vd.yes_branch, vd.no_branch].forEach((br, bi) => {{
        if (!br) return;
        const win = Boolean(br[2]);
        const col = win ? '#34D399' : '#64748B';
        const bc = document.createElement('div'); bc.className = 'card';
        bc.style.borderColor = col; bc.style.opacity = win ? '1' : '0.48';
        bc.innerHTML = `<div style="font-size:26px;font-weight:900;color:${{col}}">${{esc(br[0])}}</div><div style="font-size:23px;color:#E2E8F0;margin-top:8px;">${{esc(br[1])}}</div>`;
        bRow.appendChild(addReveal(bc, 0.22 + bi * 0.10));
      }});
      stage.appendChild(bRow);

      const mat = document.createElement('div'); mat.className = 'card';
      (vd.matrix || []).forEach((mr, i) => {{
        const row = document.createElement('div'); row.className = 'row-item';
        row.style.display = 'flex'; row.style.justifyContent = 'space-between'; row.style.fontSize = '25px'; row.style.padding = '18px 20px';
        row.innerHTML = `<span style="color:#94A3B8;">${{esc(mr[0])}}</span><span style="color:#34D399;">${{esc(mr[1])}}</span><span style="color:#FBBF24;">${{esc(mr[2])}}</span>`;
        mat.appendChild(addReveal(row, 0.36 + i * 0.09));
      }});
      stage.appendChild(mat);

      const wBox = document.createElement('div'); wBox.className = 'card'; wBox.style.borderColor = '#34D399'; wBox.style.textAlign = 'center';
      wBox.innerHTML = `<div style="font-size:30px;font-weight:900;color:#34D399;">${{esc(vd.winner || 'RECOMMENDED PICK ✓')}}</div>`;
      stage.appendChild(addReveal(wBox, 0.62));

    }} else if (ST.mode === 'v24_editorial_cards') {{
      const q = document.createElement('div'); q.className = 'card';
      q.style.borderColor = acc; q.style.borderLeft = `10px solid ${{acc}}`; q.style.padding = '28px 30px';
      q.innerHTML = `<div class="mono" style="color:${{acc}};font-size:21px;font-weight:900;margin-bottom:12px;">❝ SPOTLIGHT INSIGHT</div><div style="font-size:35px;font-weight:900;line-height:1.34;color:#FFFFFF;">${{esc(vd.quote || '')}}</div>`;
      stage.appendChild(addReveal(q, 0.08));

      const w = vd.wrong_card || ['CODING MISTAKE', ''];
      const wc = document.createElement('div'); wc.className = 'card';
      wc.style.borderColor = '#F43F5E'; wc.style.borderLeft = '10px solid #F43F5E'; wc.style.padding = '26px 28px';
      wc.innerHTML = `<div class="mono" style="color:#F43F5E;font-size:22px;font-weight:900;">✗ ${{esc(w[0])}}</div><div style="font-size:30px;font-weight:800;margin-top:10px;line-height:1.3;color:#FECDD3;">${{esc(w[1])}}</div>`;
      stage.appendChild(addReveal(wc, 0.26));

      const r = vd.right_card || ['PRO PATTERN', ''];
      const rc = document.createElement('div'); rc.className = 'card';
      rc.style.borderColor = '#34D399'; rc.style.borderLeft = '10px solid #34D399'; rc.style.padding = '26px 28px';
      rc.innerHTML = `<div class="mono" style="color:#34D399;font-size:22px;font-weight:900;">✓ ${{esc(r[0])}}</div><div style="font-size:30px;font-weight:800;margin-top:10px;line-height:1.3;color:#D1FAE5;">${{esc(r[1])}}</div>`;
      stage.appendChild(addReveal(rc, 0.44));

    }} else if (ST.mode === 'v25_iceberg_lakehouse') {{
      const cat = document.createElement('div'); cat.className = 'card'; cat.style.borderColor = acc; cat.style.textAlign = 'center'; cat.style.padding = '28px';
      cat.innerHTML = `<div style="font-size:32px;font-weight:900;color:${{acc}}">${{esc(vd.catalog_title || 'APACHE ICEBERG V4')}}</div><div class="mono" style="font-size:22px;color:#E2E8F0;margin-top:10px;">${{esc(vd.catalog_sub || '')}}</div>`;
      stage.appendChild(addReveal(cat, 0.08));

      const ptr = document.createElement('div'); ptr.className = 'flow-arrow';
      ptr.textContent = '↓   SINGLE ZERO-COPY STORAGE  →  MULTI-ENGINE READS   ↓';
      stage.appendChild(addReveal(ptr, 0.16));

      const engs = document.createElement('div'); engs.className = 'grid-3';
      (vd.engines || []).forEach((e, i) => {{
        const ec = document.createElement('div'); ec.className = 'card'; ec.style.borderColor = '#34D399';
        ec.style.minHeight = '210px';
        ec.style.display = 'flex'; ec.style.flexDirection = 'column'; ec.style.justifyContent = 'center'; ec.style.textAlign = 'center';
        ec.innerHTML = `<div style="font-size:28px;font-weight:900;color:#FFFFFF;">${{esc(e[0])}}</div><div class="mono" style="font-size:21px;color:#34D399;margin-top:12px;">${{esc(e[1])}}</div>`;
        engs.appendChild(addReveal(ec, 0.22 + i * 0.12));
      }});
      stage.appendChild(engs);

      const meter = document.createElement('div'); meter.className = 'card'; meter.style.borderColor = '#FBBF24';
      const pct = Number(vd.pruning_pct || 90);
      meter.innerHTML = `<div style="display:flex;justify-content:space-between;font-size:25px;font-weight:900;margin-bottom:12px;"><span>COST & PRUNING METER</span><span style="color:#34D399;">${{esc(vd.cost_meter || '')}}</span></div>` +
        `<div class="meter-track"><div class="meter-fill" style="width:${{pct}}%"></div></div>`;
      stage.appendChild(addReveal(meter, 0.56));

    }} else if (ST.mode === 'v27_cdc_contracts') {{
      const flow = document.createElement('div'); flow.className = 'grid-3';
      [vd.source_lbl || 'SOURCE WAL', vd.contract_lbl || 'CONTRACT GATE', vd.target_lbl || 'TARGET DB'].forEach((lbl, i) => {{
        const col = i === 1 ? '#FBBF24' : (i === 2 ? '#34D399' : acc);
        const fc = document.createElement('div'); fc.className = 'card'; fc.style.borderColor = col; fc.style.textAlign = 'center';
        fc.innerHTML = `<div class="mono" style="font-size:22px;font-weight:900;color:${{col}};">${{esc(lbl)}}</div>`;
        flow.appendChild(addReveal(fc, 0.08 + i * 0.12));
      }});
      stage.appendChild(flow);

      const chks = document.createElement('div'); chks.className = 'card';
      (vd.checks || []).forEach((ck, i) => {{
        const ok = !String(ck[1]).includes('BLOCK') && !String(ck[1]).includes('✗');
        const col = ok ? '#34D399' : '#F43F5E';
        const rc = document.createElement('div'); rc.className = 'row-item';
        rc.style.borderColor = col; rc.style.display = 'flex'; rc.style.justifyContent = 'space-between';
        rc.style.fontSize = '26px'; rc.style.padding = '20px 22px';
        rc.innerHTML = `<span>${{esc(ck[0])}}</span><span style="color:${{col}}">${{esc(ck[1])}}</span>`;
        chks.appendChild(addReveal(rc, 0.28 + i * 0.10));
      }});
      stage.appendChild(chks);

      const syn = document.createElement('div'); syn.className = 'card'; syn.style.borderColor = '#34D399';
      syn.innerHTML = `<div style="display:flex;justify-content:space-between;font-size:25px;font-weight:900;margin-bottom:12px;"><span>SYNC PARITY</span><span style="color:#34D399;">${{esc(vd.downtime || '0ms Downtime')}}</span></div>` +
        `<div class="meter-track"><div class="meter-fill" style="width:${{Number(vd.sync_pct || 100)}}%"></div></div>`;
      stage.appendChild(addReveal(syn, 0.58));

    }} else {{
      // v28_semantic_eval_hub
      const stack = document.createElement('div'); stack.style.display = 'flex'; stack.style.flexDirection = 'column'; stack.style.gap = '14px'; stack.style.justifyContent = 'space-evenly';
      const layers = vd.layers || [];
      layers.forEach((ly, i) => {{
        const col = i === 0 ? acc : (i === 1 ? '#FBBF24' : '#34D399');
        const lc = document.createElement('div'); lc.className = 'card'; lc.style.borderColor = col; lc.style.borderLeft = `8px solid ${{col}}`;
        lc.innerHTML = `<div class="mono" style="color:${{col}};font-size:22px;font-weight:900;">${{esc(ly[0])}}</div><div style="font-size:29px;font-weight:800;margin-top:8px;">${{esc(ly[1])}}</div>`;
        stack.appendChild(addReveal(lc, 0.10 + i * 0.14));
        if (i < layers.length - 1) {{
          const arr = document.createElement('div'); arr.className = 'flow-arrow'; arr.textContent = '↓';
          stack.appendChild(addReveal(arr, 0.14 + i * 0.14));
        }}
      }});
      stage.appendChild(stack);

      const bRow = document.createElement('div'); bRow.className = 'grid-3';
      (vd.badges || []).forEach((bg, i) => {{
        const bc = document.createElement('div'); bc.className = 'card'; bc.style.borderColor = '#34D399'; bc.style.textAlign = 'center';
        bc.innerHTML = `<div class="mono" style="color:#94A3B8;font-size:19px;">${{esc(bg[0])}}</div><div style="font-size:27px;font-weight:900;color:#34D399;margin-top:8px;">${{esc(bg[1])}}</div>`;
        bRow.appendChild(addReveal(bc, 0.50 + i * 0.08));
      }});
      stage.appendChild(bRow);
    }}

    window.__setStudioProgress = function(wp, lp) {{
      const p = Math.max(0, Math.min(1, Number(wp) || 0));
      items.forEach(it => {{
        const f = Math.max(0, Math.min(1, (p - it.dp + 0.08) / 0.12));
        it.el.style.opacity = f.toFixed(3);
        it.el.style.transform = `translateY(${{(12 * (1 - f)).toFixed(1)}}px) scale(${{(0.96 + 0.04 * f).toFixed(3)}})`;
      }});
      const fp = document.getElementById('footerPill');
      if (fp) {{
        const ff = Math.max(0, Math.min(1, (p - 0.56) / 0.14));
        fp.style.opacity = ff.toFixed(3);
      }}
    }};
    window.__setStudioProgress(1.0, 1.0);
  </script>
</body>
</html>"""


def render_studio_pro_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    format_ratio: str = "9:16",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
) -> Path:
    """Renders FPS frames for any Studio V17–V28 engine using the shared 4K/60FPS Chromium loop."""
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

    html_doc = _build_pro_html(scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames
    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="wp_lp",
    ):
        return out_dir

    # Headless fallback
    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (7, 17, 36))
    dr = ImageDraw.Draw(img)
    dr.text((64, 120), f"{vd.get('headline_white','')} {vd.get('headline_accent','')}", fill=(56, 189, 248))
    ext = "png" if str(frame_ext or "jpg").lower() == "png" else "jpg"
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.{ext}")
    return out_dir
