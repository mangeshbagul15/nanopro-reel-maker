"""
Studio V40 — 4K Static Python Notebook Poster Engine (Hinglish Voice + Karaoke)
================================================================================
Dedicated 100% dynamic Python Interview / Coding Cheat-Sheet Poster Video generator:
- Visual identity: Clean Jupyter Notebook Cells (In [1] Prompt, In [2] VS Code Dark
  Python Cell, Out [2] Terminal Output + Execution Trace Pills, Follow Up Comparison).
- Clean Non-Bold Typography: 400/500 weight for code & readable prose; 600/700 ONLY
  on headings, Python keywords, and emphasized terms.
- 100% Snug Auto-Height + Flexible Scrollable Cells: short content fits snugly without
  blank voids; extra-long prompts, code, outputs, or follow-ups auto-fit & scroll cleanly.
- Zero-hardcode dynamic generation via live Gemini -> Groq -> topic-aware Python fallback.
- True 4K UHD lossless PNG frames (2160x3840 on 9:16 Reels/Shorts) + fixed 114px Karaoke.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.config import (
    DEFAULT_WATERMARK,
    FORMAT_SPECS,
    GEMINI_API_KEY,
    GROQ_API_KEY,
    OUTPUT_DIR,
    VIDEO_FPS,
)
from core.tone_engine import compute_synced_visual_progress
from core.safe_zone_layout import SAFE_FIT_JS, get_platform_poster_geometry
from core.caption_focus_engine import CAPTION_FOCUS_CSS, DEFAULT_CAPTION_STYLE, build_caption_html

PYTHON_POSTER_4K_MODE = "v40_python_poster_4k"
PYTHON_POSTER_4K_OPTION: Tuple[str, str] = (
    PYTHON_POSTER_4K_MODE,
    "🐍 Studio V40 — 4K Static Python Notebook Poster (Hinglish Voice + Karaoke)",
)
LATEST_4K_PYTHON_PNG = OUTPUT_DIR / "python_poster_4k_latest.png"

_PY_KEYWORDS = {
    "def", "class", "return", "yield", "for", "while", "if", "elif", "else",
    "in", "not", "and", "or", "is", "None", "True", "False", "with", "as",
    "try", "except", "finally", "raise", "import", "from", "async", "await",
    "lambda", "pass", "break", "continue", "global", "nonlocal",
}
_PY_BUILTINS = {
    "len", "range", "enumerate", "zip", "map", "filter", "sorted", "set",
    "dict", "list", "tuple", "str", "int", "float", "bool", "print", "open",
    "next", "iter", "sum", "min", "max", "any", "all", "isinstance", "type",
    "id", "copy", "deepcopy", "wraps", "lru_cache", "defaultdict", "Counter",
}


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""))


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


def _extract_notebook_number(topic: str) -> Tuple[str, bool]:
    src = str(topic or "").strip()
    patterns = (
        r"(?:notebook|nb|case|sc?e?nario|sc[ea]n|scen|part|day|episode|ep|q|question|problem)\s*(?:no\.?|number|#|:|-|_)?\s*0*(\d{1,3})\b",
        r"\b0*(\d{1,3})\s*[\.\)\-:]?\s*(?:notebook|case|sc?e?nario|scen)\b",
        r"#\s*0*(\d{1,3})\b",
        r"^\s*0*(\d{1,3})\s*[\.\)\-:]\s+",
    )
    for pat in patterns:
        m = re.search(pat, src, re.IGNORECASE)
        if m:
            return f"NOTEBOOK {int(m.group(1)):02d}", True
    return "NOTEBOOK 01", False


def _infer_py_domain(topic: str) -> str:
    low = f" {str(topic or '').lower()} "
    if any(k in low for k in ("generator", "yield", "stream", "memory", "log", "file", "10gb")):
        return "Generators & Stream I/O"
    if any(k in low for k in ("decorator", "wraps", "retry", "backoff", "closure")):
        return "Decorators & Closures"
    if any(k in low for k in ("async", "asyncio", "await", "gil", "thread", "multiprocess", "concurrency")):
        return "Concurrency & GIL"
    if any(k in low for k in ("pandas", "dataframe", "pyspark", "etl", "json", "csv", "api")):
        return "Data Engineering Python"
    if any(k in low for k in ("two sum", "sliding", "hashmap", "dict", "binary", "dsa", "leetcode", "o(n)", "subarray")):
        return "Python DSA & Patterns"
    if any(k in low for k in ("copy", "shallow", "deep", "mutable", "default", "is vs", "interning")):
        return "Python Memory Internals"
    return "Core Python Interview"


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


def _highlight_python_lines(code_text: str, highlight_line: int = 0) -> str:
    """VS Code dark Python syntax highlighter returning 0-gap line-numbered HTML."""
    lines = str(code_text or "").splitlines()
    if not lines:
        lines = ["print('Hello Python')"]
    token_re = re.compile(
        r"(#[^\n]*|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|@[A-Za-z_][A-Za-z0-9_.]*|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)"
    )
    rendered_lines: List[str] = []
    after_def = False
    for idx, ln_raw in enumerate(lines[:24], start=1):
        out: List[str] = []
        pos = 0
        for m in token_re.finditer(ln_raw):
            if m.start() > pos:
                out.append(_esc(ln_raw[pos : m.start()]))
            tok = m.group(0)
            if tok.startswith("#"):
                out.append(f'<span class="cm">{_esc(tok)}</span>')
            elif tok.startswith("'") or tok.startswith('"'):
                out.append(f'<span class="st">{_esc(tok)}</span>')
            elif tok.startswith("@"):
                out.append(f'<span class="dec">{_esc(tok)}</span>')
            elif tok[0].isdigit():
                out.append(f'<span class="nm">{_esc(tok)}</span>')
            elif after_def:
                out.append(f'<span class="fn">{_esc(tok)}</span>')
                after_def = False
            elif tok in _PY_KEYWORDS:
                out.append(f'<span class="kw">{_esc(tok)}</span>')
                after_def = tok in ("def", "class")
            elif tok in _PY_BUILTINS:
                out.append(f'<span class="fn">{_esc(tok)}</span>')
            else:
                out.append(_esc(tok))
            pos = m.end()
        if pos < len(ln_raw):
            out.append(_esc(ln_raw[pos:]))
        after_def = False
        ln_num = f'<span class="ln">{idx:02d}</span>'
        inner = f"{ln_num}{''.join(out) or ' '}"
        if highlight_line > 0 and idx == highlight_line:
            rendered_lines.append(f'<div class="cline hl">{inner}</div>')
        else:
            rendered_lines.append(f'<div class="cline">{inner}</div>')
    return "".join(rendered_lines)


def _build_dynamic_python_fallback(
    topic: str,
    watermark: str,
    tone: str,
    duration_mode: str,
    cta_style: str,
    cta_keyword: str,
) -> Dict[str, Any]:
    """Deterministic zero-hardcode Python Notebook fallback adapting cleanly to topic keywords."""
    nb_lbl, _ = _extract_notebook_number(topic)
    domain = _infer_py_domain(topic)
    low = f" {str(topic or '').lower()} "
    wm_handle = _watermark_handle(watermark)
    cta_tail = (
        f"Is Python code ka cheat-sheet chahiye toh comment karo {cta_keyword.strip().upper()}!"
        if cta_style == "comment_keyword" and cta_keyword.strip()
        else f"Save aur follow karo {wm_handle} roz aise Python interview scenarios ke liye!"
    )

    if any(k in low for k in ("generator", "yield", "10gb", "log", "stream", "memory")):
        poster = {
            "notebook_label": nb_lbl,
            "domain_label": "Generators & Stream I/O",
            "complexity_badge": "RAM O(1) · Time O(n)",
            "question_hinglish": "10GB ki log file Python mein process karni hai bina RAM crash hue. List comprehension ki jagah kya use karoge?",
            "constraints": ["RAM Limit: 512 MB", "Filter: 'ERROR' lines", "Lazy Streaming"],
            "file_name": "stream_logs.py",
            "python_code": (
                "# Lazy Generator (Zero RAM Spike)\n"
                "def stream_errors(path):\n"
                "    with open(path, 'r') as f:\n"
                "        for line in f:\n"
                "            if 'ERROR' in line:\n"
                "                yield line.strip()\n\n"
                "logs = stream_errors('app.log')\n"
                "print(next(logs))"
            ),
            "highlight_line": 6,
            "output_text": ">>> 2026-12-08 ERROR Timeout on DB pool",
            "trace_pills": ["Step 1: Pause at yield", "Step 2: RAM ~4 KB steady", "No OOM Crash"],
            "followup_title": "Follow Up: List vs Generator",
            "followup_headers": ["Aspect", "[List Comp]", "(yield Generator)"],
            "followup_rows": [
                ["Memory", "Poora 10GB RAM mein load", "Ek waqt par sirf 1 line"],
                ["Execution", "Eager (turant run)", "Lazy (next() par run)"],
                ["Reuse", "Multiple loops possible", "Sirf 1 baar iterate hota"],
            ],
            "followup_tip": "Pro Tip: Generator exhaust hone ke baad dubara iterate karna ho toh function firse call karo!",
        }
        narrs = [
            f"{nb_lbl}: Agar 10GB log file ko normal list mein load kiya toh turant Out Of Memory crash ho jayega.",
            "In [2] Python code mein hum open() ke saath yield keyword use karke ek lazy generator banate hain.",
            "yield har matching ERROR line ko ek-ek karke return karta hai aur function state pause rakhta hai.",
            "Out [2] mein sirf ~4 KB RAM use hoti hai chahe file 10GB ki ho ya 100GB ki.",
            f"Interview Follow Up mein List vs Generator ka Eager vs Lazy execution zaroor samjhao! {cta_tail}",
        ]
    elif any(k in low for k in ("mutable", "default", "shallow", "deep", "copy", "memory", "is vs")):
        poster = {
            "notebook_label": nb_lbl,
            "domain_label": "Python Memory Internals",
            "complexity_badge": "Def Time vs Call Time",
            "question_hinglish": "Is Python function ko 2 baar call karne par output [1] aur [2] aayega ya kuch aur? Mutable default trap samjho!",
            "constraints": ["Default arg: cart=[]", "2 sequential calls", "Safe fix: cart=None"],
            "file_name": "mutable_default.py",
            "python_code": (
                "def add_item(x, cart=[]):\n"
                "    cart.append(x)\n"
                "    return cart\n\n"
                "print(add_item(1))  # [1]\n"
                "print(add_item(2))  # [1, 2] <- Trap!\n\n"
                "def safe_add(x, cart=None):\n"
                "    cart = [] if cart is None else cart\n"
                "    cart.append(x)\n"
                "    return cart"
            ),
            "highlight_line": 1,
            "output_text": ">>> Call 1: [1]\n>>> Call 2: [1, 2]  # Same list object mutated!",
            "trace_pills": ["def time: [] created once", "Call 2 reuses same id()", "Fix: cart=None"],
            "followup_title": "Follow Up: Default Arg Lifecycle",
            "followup_headers": ["Pattern", "Behavior", "Production Safe?"],
            "followup_rows": [
                ["def f(a=[])", "1 shared list at def time", "No (Hidden bug!)"],
                ["def f(a=None)", "Naya list inside body", "Yes (Standard)"],
                ["Immutable (0, '')", "Rebind nahi hota, safe", "Yes (Safe)"],
            ],
            "followup_tip": "Pro Tip: Python default values function define hote waqt sirf ek baar evaluate hote hain!",
        }
        narrs = [
            f"{nb_lbl}: 90% Python interviews mein mutable default list wala yeh tricky question pucha jata hai.",
            "In [2] mein cart=[] dekhkar lagta hai har call par nayi list banegi, par aisa nahi hota.",
            "Python default argument sirf function def hote waqt 1 baar heap par create karta hai.",
            "Out [2] mein second call par [2] ki jagah [1, 2] print hota hai kyunki same list mutate hui.",
            f"Interview Follow Up tip: Hamesha default ko None rakho aur function ke andar nayi list banao! {cta_tail}",
        ]
    elif any(k in low for k in ("decorator", "retry", "backoff", "wraps", "closure")):
        poster = {
            "notebook_label": nb_lbl,
            "domain_label": "Decorators & Closures",
            "complexity_badge": "3-Level Wrapper + @wraps",
            "question_hinglish": "Production API 503 fail ho rahi hai. Ek reusable Python @retry decorator likho backoff aur @wraps metadata ke saath.",
            "constraints": ["Max 3 retries", "Backoff: 1s, 2s", "Keep __name__"],
            "file_name": "retry_decorator.py",
            "python_code": (
                "import time\n"
                "from functools import wraps\n"
                "def retry(max_tries=3, delay=1):\n"
                "    def deco(fn):\n"
                "        @wraps(fn)\n"
                "        def wrapper(*args, **kw):\n"
                "            for i in range(max_tries):\n"
                "                try: return fn(*args, **kw)\n"
                "                except Exception:\n"
                "                    if i == max_tries - 1: raise\n"
                "                    time.sleep(delay * (2 ** i))\n"
                "        return wrapper\n"
                "    return deco"
            ),
            "highlight_line": 5,
            "output_text": "[Attempt 1] 503 Timeout -> wait 1s\n[Attempt 2] 200 OK -> 420 rows loaded!",
            "trace_pills": ["Closure preserves fn", "@wraps keeps metadata", "Exponential wait"],
            "followup_title": "Follow Up: Why @wraps Matters",
            "followup_headers": ["Check", "Without @wraps", "With @wraps(fn)"],
            "followup_rows": [
                ["__name__", "'wrapper' (wrong logs)", "Original function name"],
                ["__doc__", "Lost (None)", "Docstring preserved"],
                ["Scaling Tip", "Sab clients ek saath retry", "Add random jitter delay"],
            ],
            "followup_tip": "Pro Tip: Argument wala decorator banana ho toh 3 nested functions likhe jaate hain!",
        }
        narrs = [
            f"{nb_lbl}: Production APIs aur ETL pipelines mein transient errors ke liye retry decorator zaroori hota hai.",
            "In [2] mein retry -> deco -> wrapper 3-level closure function design kiya hai.",
            "Line 5 par @wraps(fn) lagana bahut important hai taaki original function ka naam aur docstring na khoye.",
            "Out [2] mein fail hone par 1s aur 2s exponential wait karke third attempt par success milta hai.",
            f"Interview Follow Up mein thundering herd rokne ke liye random jitter add karne ka point zaroor bolna! {cta_tail}",
        ]
    else:
        poster = {
            "notebook_label": nb_lbl,
            "domain_label": domain,
            "complexity_badge": "Time O(n) · Space O(n)",
            "question_hinglish": f"Python scenario ({topic.strip()[:72]}): Order preserve rakhte hue duplicates remove karo ya fast lookup lagao.",
            "constraints": ["Preserve order", "Single O(n) pass", "No O(n^2) scan"],
            "file_name": "clean_records.py",
            "python_code": (
                "# Order-safe deduplication in O(n)\n"
                "def unique_ordered(items):\n"
                "    seen = set()\n"
                "    result = []\n"
                "    for x in items:\n"
                "        if x not in seen:  # O(1) lookup\n"
                "            seen.add(x)\n"
                "            result.append(x)\n"
                "    return result\n\n"
                "print(unique_ordered([101, 102, 101, 105]))"
            ),
            "highlight_line": 6,
            "output_text": ">>> [101, 102, 105]\n# O(n) single pass, order preserved!",
            "trace_pills": ["x=101 -> add", "x=101 -> skip!", "seen O(1) hash lookup"],
            "followup_title": "Follow Up: set() vs dict.fromkeys",
            "followup_headers": ["Approach", "Order Safe?", "Best Use Case"],
            "followup_rows": [
                ["list(set(x))", "No (Random order)", "Sirf unique count chahiye"],
                ["seen + result", "Yes (Exact order)", "Streaming / custom filter"],
                ["dict.fromkeys(x)", "Yes (Python 3.7+)", "Fastest C-level one-liner"],
            ],
            "followup_tip": "Pro Tip: list mein 'in' check O(n) hota hai, jabki set mein 'in' check O(1) hota hai!",
        }
        narrs = [
            f"{nb_lbl}: Aaj ka Python Interview scenario hai {topic.strip()[:80]}.",
            "In [2] Python cell mein hum set() ko O(1) lookup ke liye aur result list ko order rakhne ke liye use karte hain.",
            "Line 6 par 'if x not in seen' O(1) hash lookup se quadratic loop ko linear O(n) banata hai.",
            "Out [2] mein duplicates hatkar clean ordered list [101, 102, 105] milti hai.",
            f"Interview Follow Up mein list(set()) order tod deta hai, jabki dict.fromkeys() fastest one-liner hai! {cta_tail}",
        ]

    if duration_mode == "short":
        narrs = narrs[:4]
    elif duration_mode in ("standard", "deep_dive") and len(narrs) >= 5:
        narrs.insert(3, "Dry run karke dekhein toh har iteration mein time aur memory complexity bilkul predictable aur optimal rehti hai.")
        if duration_mode == "deep_dive":
            narrs.append("Production scale par streaming chunk processing aur hash-based lookup lagane se OOM crashes aur tail latency dono control mein rehte hain.")

    poster["watermark"] = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    return {"title": f"{nb_lbl} — {domain}", "poster": poster, "narrations": narrs}


def _generate_python_poster_llm(
    topic: str,
    watermark: str,
    tone: str,
    duration_mode: str,
    audience_level: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    nb_hint, nb_explicit = _extract_notebook_number(topic)
    wm_handle = _watermark_handle(watermark)
    scene_target = (
        "4 scenes (~35s)" if duration_mode == "short"
        else ("6 scenes (~70s, 22-32 words per scene with calm breaths)" if duration_mode == "standard"
              else ("7 scenes (~105s, 26-38 words per scene deep walkthrough)" if duration_mode == "deep_dive"
                    else "5 scenes (~55s natural human pace, 20-28 words per scene)"))
    )
    cta_hint = (
        f"End last scene narration with: comment '{cta_keyword.strip().upper()}' for Python notes."
        if cta_style == "comment_keyword" and cta_keyword.strip()
        else f"End last scene narration with a crisp Follow {wm_handle} CTA."
    )

    prompt = f"""You are an expert Python Interview Coach building a 4K static Jupyter Notebook cheat-sheet poster for ANY Python topic/scenario.
User Topic / Scenario: "{topic}"
Notebook Pill Hint: "{nb_hint}"
Audience Level: "{audience_level}" | Video Length: "{scene_target}" | {cta_hint}

CRITICAL RULES:
1. ZERO hardcoding — design the Hinglish prompt, clean runnable Python code, exact terminal output, dry-run trace pills, and Interview Follow-up STRICTLY from the user's Topic/Scenario.
2. ALL ON-SCREEN POSTER TEXT MUST BE IN ENGLISH ROMAN ALPHABET ONLY (NO Devanagari script anywhere!).
3. `question_hinglish` MUST be clear conversational Hinglish in English letters.
4. `python_code`: clean valid Python (`6` to `15` concise lines, max `48` chars per line). Specify `highlight_line` (1-based line number of the core logic line).
5. `output_text`: realistic concise `>>>` terminal output matching `python_code`. `trace_pills`: 2 or 3 crisp dry-run state pills (e.g. `["Step 1: ...", "RAM ~4KB"]`).
6. `followup_title`: MUST start with `"Follow Up: ..."`, with a `2` or `3` column comparison table (`2-3` concise rows) + Hinglish `"followup_tip"`.
7. `narrations`: {scene_target.split()[0]} spoken Hinglish narration lines covering: (a) In [1] Question, (b) In [2] Python Code walkthrough, (c) Core line & complexity, (d) Out [2] Result, (e) Follow Up trap & CTA.

Return ONLY valid JSON:
{{
  "title": "Short Python Title",
  "poster": {{
    "notebook_label": "{nb_hint}",
    "domain_label": "Python Topic Domain",
    "complexity_badge": "Time O(n) · Space O(1)",
    "question_hinglish": "Conversational Hinglish question...",
    "constraints": ["Chip 1", "Chip 2", "Chip 3"],
    "file_name": "solution.py",
    "python_code": "def solve():\\n    pass",
    "highlight_line": 2,
    "output_text": ">>> result",
    "trace_pills": ["Step 1", "Step 2", "Result"],
    "followup_title": "Follow Up: Option A vs Option B",
    "followup_headers": ["Aspect", "Option A", "Option B"],
    "followup_rows": [
      ["Speed", "O(n)", "O(n^2)"],
      ["Memory", "O(1)", "O(n)"]
    ],
    "followup_tip": "Pro Tip: Concise Hinglish tip!"
  }},
  "narrations": [
    "Scene 1 spoken Hinglish...",
    "Scene 2 spoken Hinglish...",
    "Scene 3 spoken Hinglish...",
    "Scene 4 spoken Hinglish...",
    "Scene 5 spoken Hinglish..."
  ]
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
                    r = gcl.chat.completions.create(
                        model=gm,
                        messages=[{"role": "user", "content": prompt}],
                        temperature=0.35,
                        max_tokens=2200,
                    )
                    cand = r.choices[0].message.content or ""
                    if _extract_json_obj(cand):
                        raw_txt = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass

    parsed = _extract_json_obj(raw_txt)
    if parsed and isinstance(parsed.get("poster"), dict) and isinstance(parsed.get("narrations"), list) and len(parsed["narrations"]) >= 3:
        if nb_explicit or not str(parsed["poster"].get("notebook_label") or "").strip():
            parsed["poster"]["notebook_label"] = nb_hint
        return parsed
    return None


def generate_python_poster_4k_timeline(
    topic: str,
    mode_key: str = PYTHON_POSTER_4K_MODE,
    tone: str = "hinglish_tech",
    duration_mode: str = "auto",
    voice: str = "",
    watermark: str = DEFAULT_WATERMARK,
    audience_level: str = "mid_senior",
    hook_style: str = "ai_auto",
    cta_style: str = "save_share",
    cta_keyword: str = "",
) -> Dict[str, Any]:
    """Generates a dynamic, topic-accurate 4K Static Python Notebook Poster timeline."""
    res = _generate_python_poster_llm(topic, watermark, tone, duration_mode, audience_level, cta_style, cta_keyword)
    if not res:
        res = _build_dynamic_python_fallback(topic, watermark, tone, duration_mode, cta_style, cta_keyword)

    poster = dict(res["poster"])
    nb_hint, nb_explicit = _extract_notebook_number(topic)
    if nb_explicit or not str(poster.get("notebook_label") or "").strip():
        poster["notebook_label"] = nb_hint
    poster["watermark"] = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK

    narrs = [str(n).strip() for n in res["narrations"] if str(n).strip()]
    roles = ["hook", "problem", "solution", "proof", "cta", "deep_dive"]
    sfx_map = ["alert_ping", "click_snap", "switch_pop", "success_chime", "whoosh_deep", "click_snap"]

    scenes: List[Dict[str, Any]] = []
    tot = len(narrs)
    for idx, nar in enumerate(narrs):
        wc = max(8, len(nar.split()))
        dur = max(4.2, min(11.5, round(wc / 2.65, 2)))
        scenes.append({
            "scene_id": idx + 1,
            "role": roles[min(idx, len(roles) - 1)] if idx < tot - 1 else "cta",
            "duration": dur,
            "narration": nar,
            "sfx_cue": sfx_map[idx % len(sfx_map)],
            "routed_engine": "4K Static Python Notebook",
            "visual_type": PYTHON_POSTER_4K_MODE,
            "visual_data": {
                "style_key": PYTHON_POSTER_4K_MODE,
                "poster": poster,
                "watermark": poster["watermark"],
                "_scene_idx": idx,
                "_total_scenes": tot,
                "headline": poster.get("notebook_label", "NOTEBOOK 01"),
                "sub_text": poster.get("question_hinglish", ""),
            },
        })
    return {
        "title": str(res.get("title") or poster.get("notebook_label") or "Python Notebook 4K"),
        "visual_style": PYTHON_POSTER_4K_MODE,
        "scenes": scenes,
    }


def _build_python_poster_4k_html(
    poster: Dict[str, Any],
    w: int,
    h: int,
    hide_subs: bool = False,
    platform_safe_zone: str = "instagram_reels",
    caption_style: str = DEFAULT_CAPTION_STYLE,
) -> str:
    """
    Builds the Jupyter Notebook + VS Code Dark 4K Python Poster HTML.
    - Clean Non-Bold Typography (400/500 regular code & prose; 600/700 headings & keywords).
    - Snug Auto-Height cells + flexible independent scroll boxes for arbitrarily long content.
    - Fixed 114px Karaoke bar so text never fluctuates vertically.
    """
    brand_a, brand_b = _split_brand_html(poster.get("watermark") or DEFAULT_WATERMARK)
    nb_lbl = _esc(poster.get("notebook_label") or "NOTEBOOK 01")
    domain = _esc(poster.get("domain_label") or "Core Python")
    comp = _esc(poster.get("complexity_badge") or "Time O(n)")

    q_text = _esc(poster.get("question_hinglish") or "")
    q_fs = 27.5 if len(q_text) <= 135 else (25 if len(q_text) <= 210 else 22.5)
    chips = [str(c) for c in (poster.get("constraints") or [])[:4]]
    chips_html = "".join(f'<span class="chip">{_esc(c)}</span>' for c in chips)

    code_raw = str(poster.get("python_code") or "print('Python')")
    code_lines = code_raw.splitlines()
    n_lines = len(code_lines)
    code_fs = 27.5 if n_lines <= 8 else (25 if n_lines <= 12 else (23 if n_lines <= 16 else 21))
    code_lh = 1.48 if n_lines <= 10 else (1.40 if n_lines <= 15 else 1.32)
    hi_ln = int(poster.get("highlight_line") or 0)
    code_html = _highlight_python_lines(code_raw, highlight_line=hi_ln)
    fname = _esc(poster.get("file_name") or "solution.py")

    out_raw = str(poster.get("output_text") or ">>> OK")
    out_lines = len(out_raw.splitlines())
    out_fs = 24.5 if out_lines <= 2 else (22.5 if out_lines <= 4 else 20)
    trace_pills = [str(tp) for tp in (poster.get("trace_pills") or [])[:4]]
    trace_html = "".join(f'<span class="tpill">{_esc(tp)}</span>' for tp in trace_pills)

    fu_title = _esc(poster.get("followup_title") or "Follow Up: Best Practices")
    fu_ths = "".join(f"<th>{_esc(hd)}</th>" for hd in (poster.get("followup_headers") or ["Point", "Details"])[:3])
    fu_row_list = list(poster.get("followup_rows") or [])[:5]
    fu_rows_html = []
    for r_i, row in enumerate(fu_row_list):
        cells_td = []
        for c_i, val in enumerate(list(row)[:3]):
            cells_td.append(f"<td><b>{_esc(val)}</b></td>" if c_i == 0 else f"<td>{_esc(val)}</td>")
        fu_rows_html.append(f"<tr>{''.join(cells_td)}</tr>")
    fu_fs = 22.5 if len(fu_row_list) <= 3 else 20.5
    fu_tip = _esc(poster.get("followup_tip") or "")

    is_focus_sub = str(caption_style or DEFAULT_CAPTION_STYLE).lower().strip() in ("tech_keyword_anchor", "beat_word_pulse", "vox_keyword_pair", "clean_minimal", "static_bottom")
    kpill_css = (
        f"max-width:96%;max-height:{max(96, kara_h - 2)}px;overflow:hidden;padding:4px 14px;background:transparent;border:none;color:#DCE4F0;font-size:31px;line-height:1.24;font-weight:400;text-align:center;text-shadow:0 2px 8px rgba(0,0,0,0.75)"
        if is_focus_sub
        else f"max-width:96%;max-height:{max(76, kara_h - 6)}px;overflow:hidden;padding:10px 24px;border-radius:16px;background:#080B12;border:2px solid #FACC15;color:#F8FAFC;font-size:29px;line-height:1.26;font-weight:500;text-align:center"
    )
    kara_block = "" if hide_subs else '<div class="kara"><div class="kpill" id="kara"></div></div>'
    is_wide = w > h
    geo = get_platform_poster_geometry(w, h, platform_safe_zone=platform_safe_zone, hide_subs=hide_subs)
    pad_css = geo["pad_css"]
    sz_init = geo["scale_init"]
    kara_h = max(84, int(geo["kara_h"] or 104))
    cells_css = (
        "display:grid;grid-template-columns:1fr 1fr;gap:12px;align-content:start;flex:1;min-height:0;"
        if is_wide
        else "display:flex;flex-direction:column;justify-content:flex-start;gap:12px;flex:1;min-height:0;"
    )

    return f"""<!DOCTYPE html>
<html style="--sz:{sz_init};"><head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;font-family:'Segoe UI','Roboto','Arial',sans-serif;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;background:radial-gradient(circle at 50% 14%,#162344 0%,#0B1224 44%,#060911 100%);color:#0F172A}}
.poster{{width:{w}px;height:{h}px;padding:{pad_css};display:flex;flex-direction:column;gap:11px;overflow:hidden}}
.hdr{{display:flex;justify-content:space-between;align-items:center;padding-bottom:12px;border-bottom:2.5px solid #FB923C;flex-shrink:0}}
.bl{{display:flex;align-items:center;gap:12px}}
.at{{width:48px;height:48px;border-radius:13px;background:linear-gradient(135deg,#F97316,#FACC15);color:#090D16;font-size:30px;font-weight:800;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.btitle{{font-size:33px;font-weight:800;color:#FFF;line-height:1.05}}
.btitle span{{color:#FB923C}}
.bsub{{font-size:16px;font-weight:500;color:#FED7AA;margin-top:3px}}
.hr{{text-align:right}}
.tt{{font-size:35px;font-weight:800;color:#FB923C;line-height:1.05}}
.ts{{font-size:16px;font-weight:500;color:#CBD5E1;margin-top:3px}}
.pills{{display:flex;align-items:center;gap:10px;flex-wrap:wrap;flex-shrink:0}}
.p1{{background:#F97316;color:#FFF;font-size:20px;font-weight:700;padding:7px 20px;border-radius:999px}}
.p2{{background:#111827;border:1.5px solid #475569;color:#E2E8F0;font-size:20px;font-weight:500;padding:7px 18px;border-radius:999px}}
.p3{{background:#064E3B;border:1.5px solid #10B981;color:#A7F3D0;font-size:19px;font-weight:600;padding:7px 18px;border-radius:999px}}
.cells{{{cells_css}}}
.cell{{background:#FFF;border-radius:16px;border:1px solid rgba(255,255,255,.18);display:grid;grid-template-columns:98px 1fr;overflow:hidden;flex:0 1 auto;min-height:0}}
.gutter{{padding:15px 6px;font-family:'Consolas','Courier New',monospace;font-size:19.5px;font-weight:700;text-align:center;display:flex;flex-direction:column;align-items:center;justify-content:flex-start;gap:4px;border-right:2px solid #E2E8F0}}
.g-in1{{background:#FFF7ED;color:#C2410C;border-right-color:#FED7AA}}
.g-in2{{background:#161B22;color:#38BDF8;border-right-color:#30363D}}
.g-out{{background:#ECFDF5;color:#047857;border-right-color:#A7F3D0}}
.g-fu{{background:#F5F3FF;color:#6D28D9;border-right-color:#DDD6FE}}
.g-tag{{font-size:13.5px;font-family:'Arial',sans-serif;font-weight:600;opacity:.88;text-transform:uppercase;letter-spacing:.3px}}
.scroll-box{{overflow-y:auto;overflow-x:hidden;min-height:0;scrollbar-width:thin;scrollbar-color:rgba(100,116,139,.45) transparent}}
.scroll-box::-webkit-scrollbar{{width:6px}}
.scroll-box::-webkit-scrollbar-thumb{{background:rgba(100,116,139,.45);border-radius:99px}}
.cbody{{padding:17px 22px;display:flex;flex-direction:column;gap:11px}}
.qtxt{{font-size:{q_fs}px;font-weight:500;color:#0F172A;line-height:1.40}}
.chips{{display:flex;flex-wrap:wrap;gap:9px}}
.chip{{background:#FFF7ED;border:1px solid #FDBA74;color:#9A3412;font-size:19.5px;font-weight:500;padding:6px 14px;border-radius:8px}}
.code-wrap{{background:#0D1117;display:flex;flex-direction:column;min-height:0;overflow:hidden}}
.code-bar{{background:#161B22;padding:10px 18px;border-bottom:1px solid #30363D;display:flex;justify-content:space-between;align-items:center;flex-shrink:0}}
.fname{{font-family:'Consolas',monospace;font-size:19px;font-weight:600;color:#FACC15}}
.dots{{display:flex;gap:8px}}.dots i{{width:12px;height:12px;border-radius:50%;display:inline-block}}
.code-pre{{padding:16px 20px;font-family:'Consolas','Courier New',monospace;font-size:{code_fs}px;line-height:{code_lh};font-weight:400;color:#F1F5F9;white-space:pre-wrap;word-break:break-word}}
.cline{{display:block}}
.ln{{color:#6E7681;display:inline-block;width:36px;font-weight:400;user-select:none}}
.hl{{background:rgba(56,189,248,.13);border-left:3.5px solid #38BDF8;margin:0 -20px;padding:1px 16px 1px 16.5px}}
.kw{{color:#FF7B72;font-weight:500}}.fn{{color:#D2A8FF;font-weight:500}}.st{{color:#A5D6FF;font-weight:400}}.nm{{color:#79C0FF;font-weight:400}}.cm{{color:#8B949E;font-style:italic;font-weight:400}}.dec{{color:#FFA657;font-weight:500}}
.out-pre{{background:#09111E;color:#4ADE80;font-family:'Consolas','Courier New',monospace;padding:13px 16px;border-radius:10px;font-size:{out_fs}px;font-weight:400;line-height:1.42;border-left:4px solid #22C55E;white-space:pre-line;word-break:break-word}}
.trace-pills{{display:flex;flex-wrap:wrap;gap:9px}}
.tpill{{background:#F0FDF4;border:1px solid #86EFAC;color:#166534;font-size:19.5px;font-weight:500;padding:6px 13px;border-radius:8px}}
.fu-head-inline{{font-size:20px;font-weight:700;color:#6D28D9;letter-spacing:.2px}}
table.cmp{{width:100%;border-collapse:collapse;font-size:{fu_fs}px;table-layout:auto}}
table.cmp th{{text-align:left;padding:8px 9px;color:#5B21B6;font-weight:700;font-size:{fu_fs}px;border-bottom:2px solid #EDE9FE;background:#FAF5FF;position:sticky;top:0;z-index:2;word-break:break-word}}
table.cmp td{{padding:8px 9px;color:#0F172A;font-weight:500;border-bottom:1px solid #F1F5F9;line-height:1.34;word-break:break-word}}
table.cmp td b{{font-weight:700;color:#0F172A}}
table.cmp tr:last-child td{{border-bottom:none}}
.fu-tip{{background:#F5F3FF;border:1px solid #DDD6FE;border-radius:9px;padding:10px 14px;font-size:20.5px;font-weight:500;color:#4C1D95;line-height:1.36}}
.kara{{height:{kara_h}px;min-height:{kara_h}px;max-height:{kara_h}px;display:flex;justify-content:center;align-items:center;overflow:hidden;flex-shrink:0}}
.kpill{{{kpill_css}}}
.kpill:empty{{display:none}}
.khi{{background:#FACC15;color:#0F172A;padding:1px 10px;border-radius:7px;font-weight:700}}
.khi-min{{color:#84BAD9;font-weight:400}}
{CAPTION_FOCUS_CSS}
</style></head>
<body>
<div class="poster">
  <div class="hdr">
    <div class="bl"><div class="at">@</div><div><div class="btitle">{brand_a}<span>{brand_b}</span></div><div class="bsub">Learn &bull; Practice &bull; Grow</div></div></div>
    <div class="hr"><div class="tt">Python Notebook</div><div class="ts">Scenario-Based Q&amp;A</div></div>
  </div>
  <div class="pills">
    <span class="p1">{nb_lbl}</span>
    <span class="p2">{domain}</span>
    <span class="p3">{comp}</span>
  </div>
  <div class="cells">
    <div class="cell">
      <div class="gutter g-in1"><span>In [1]</span><span class="g-tag">Prompt</span></div>
      <div class="cbody scroll-box"><div class="qtxt">{q_text}</div>{f'<div class="chips">{chips_html}</div>' if chips_html else ''}</div>
    </div>

    <div class="cell">
      <div class="gutter g-in2"><span>In [2]</span><span class="g-tag">Code</span></div>
      <div class="code-wrap">
        <div class="code-bar"><span class="fname">{fname}</span><span class="dots"><i style="background:#FF5F56"></i><i style="background:#FFBD2E"></i><i style="background:#27C93F"></i></span></div>
        <div class="code-pre scroll-box">{code_html}</div>
      </div>
    </div>

    <div class="cell">
      <div class="gutter g-out"><span>Out [2]</span><span class="g-tag">Output</span></div>
      <div class="cbody scroll-box"><div class="out-pre">{_esc(out_raw)}</div>{f'<div class="trace-pills">{trace_html}</div>' if trace_html else ''}</div>
    </div>

    <div class="cell">
      <div class="gutter g-fu"><span>Follow<br/>Up</span><span class="g-tag">QA</span></div>
      <div class="cbody scroll-box">
        <div class="fu-head-inline">{fu_title}</div>
        <table class="cmp"><thead><tr>{fu_ths}</tr></thead><tbody>{"".join(fu_rows_html)}</tbody></table>
        {f'<div class="fu-tip"><b>Pro Tip:</b> {fu_tip.replace("Pro Tip:", "").strip()}</div>' if fu_tip else ''}
      </div>
    </div>
  </div>
  {kara_block}
</div>
<script>
{SAFE_FIT_JS}
(function(){{
  window.__hasOverflow = function(){{
    var boxes = document.querySelectorAll('.scroll-box');
    for(var i=0;i<boxes.length;i++){{ if(boxes[i].scrollHeight > boxes[i].clientHeight + 4) return true; }}
    return false;
  }};
  window.__setKaraoke = function(htmlStr, lp){{
    var el = document.getElementById('kara');
    if(el) el.innerHTML = htmlStr || '';
    if(typeof lp === 'number'){{
      var t = Math.max(0, Math.min(1, (lp - 0.18) / 0.68));
      var boxes = document.querySelectorAll('.scroll-box');
      for(var i=0;i<boxes.length;i++){{
        var maxS = boxes[i].scrollHeight - boxes[i].clientHeight;
        if(maxS > 4) boxes[i].scrollTop = Math.round(maxS * t);
      }}
    }}
  }};
}})();
</script>
</body></html>"""


def render_python_poster_4k_scene_frames(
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
    """Renders lossless 4K Python Notebook Poster frames for a scene with word-cached hardlinking."""
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    w, h = spec["width"], spec["height"]
    eff_scale = max(2.0, float(res_scale or 2.0))
    eff_fps = max(15, int(fps or VIDEO_FPS))
    duration = max(1.5, float(scene.get("duration", 5.0)))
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
    poster = dict(vd.get("poster") or {})
    if not poster:
        fallback = _build_dynamic_python_fallback(
            str(scene.get("narration") or "Python Interview"),
            vd.get("watermark") or DEFAULT_WATERMARK,
            tone,
            "auto",
            "save_share",
            "",
        )
        poster = fallback["poster"]
    hide_subs = bool(vd.get("_hide_internal_subs", False))
    c_style = str(vd.get("caption_style") or DEFAULT_CAPTION_STYLE).lower().strip()
    if c_style == "off":
        hide_subs = True
    nar_words = [w_s for w_s in str(scene.get("narration") or "").split() if w_s]

    from core.web_generative_engine import detect_web_engine
    pw_ok, exe_path = detect_web_engine()
    if pw_ok:
        import sys
        from playwright.sync_api import sync_playwright

        html_doc = _build_python_poster_4k_html(poster, w, h, hide_subs=hide_subs, platform_safe_zone=platform_safe_zone, caption_style=c_style)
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
                    raw_html = _build_python_poster_4k_html(poster, w, h, hide_subs=True, platform_safe_zone=platform_safe_zone)
                    pg.set_content(raw_html, wait_until="domcontentloaded", timeout=45000)
                    pg.screenshot(path=str(LATEST_4K_PYTHON_PNG), type="png")

                pg.set_content(html_doc, wait_until="domcontentloaded", timeout=45000)
                has_overflow = bool(pg.evaluate("() => window.__hasOverflow && window.__hasOverflow()"))

                sc_start = float(scene.get("start_time", 0.0))
                words_ts = list(scene_words or [])
                cache_frames: Dict[str, Path] = {}

                for f in range(total_frames):
                    lin_p = f / max(1, total_frames - 1)
                    cur_t = sc_start + lin_p * duration
                    wb = compute_synced_visual_progress(lin_p, cur_t, words_ts, tone=tone)
                    out_file = out_dir / f"frame_{f:04d}.{ext}"

                    if hide_subs or not nar_words:
                        kara_html = ""
                        word_key = "STATIC"
                    else:
                        hi = min(len(nar_words) - 1, max(0, int(wb * len(nar_words))))
                        kara_html, word_key = build_caption_html(
                            nar_words,
                            hi,
                            caption_style=c_style,
                            speaker_role="candidate",
                            context_label=str(poster.get("domain_label") or "PYTHON NOTEBOOK"),
                        )
                    scroll_step = int(round(lin_p * 24)) if has_overflow else 0
                    state_key = f"{word_key}:{scroll_step}"

                    if state_key in cache_frames and cache_frames[state_key].exists():
                        try:
                            os.link(cache_frames[state_key], out_file)
                        except Exception:
                            shutil.copyfile(cache_frames[state_key], out_file)
                        continue

                    if (not hide_subs) or has_overflow:
                        pg.evaluate(
                            "(args) => new Promise((res) => { if (window.__setKaraoke) window.__setKaraoke(args.h, args.p); requestAnimationFrame(() => requestAnimationFrame(res)); })",
                            {"h": kara_html, "p": lin_p if has_overflow else None},
                        )

                    pg.screenshot(path=str(out_file), type="png", timeout=90000)
                    cache_frames[state_key] = out_file

                ctx.close()
                br.close()
                return out_dir
        except Exception as exc:
            print(f"[PythonPoster4K] Playwright render fallback due to: {exc}")

    from PIL import Image, ImageDraw
    img = Image.new("RGB", (int(w * eff_scale), int(h * eff_scale)), (11, 18, 36))
    dr = ImageDraw.Draw(img)
    dr.text((120, 220), f"{poster.get('notebook_label', 'NOTEBOOK 01')}\n{poster.get('question_hinglish', '')}", fill=(251, 146, 60))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.{ext}")
    return out_dir


def generate_python_poster_portrait_thumbnail(
    topic: str,
    poster: Optional[Dict[str, Any]] = None,
    watermark: str = DEFAULT_WATERMARK,
    variant_idx: int = 0,
    tone: str = "hinglish_tech",
) -> Tuple[Path, str]:
    """
    Generates an Instagram-Reels-list & Profile-Grid crop-safe 9:16 portrait PNG thumbnail
    directly derived from Scene 1's Python Notebook poster. Re-clicking cycles 4 styles.
    """
    v_idx = int(variant_idx or 0) % 4
    wm_clean = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    if not poster or not isinstance(poster, dict) or not poster.get("question_hinglish"):
        built = _generate_python_poster_llm(topic, wm_clean, tone, "auto", "mid_senior", "save_share", "")
        if not built:
            built = _build_dynamic_python_fallback(topic, wm_clean, tone, "auto", "save_share", "")
        p_data = dict(built["poster"])
    else:
        p_data = dict(poster)

    nb_hint, nb_explicit = _extract_notebook_number(topic)
    if nb_explicit:
        p_data["notebook_label"] = nb_hint
    p_data["watermark"] = wm_clean

    wm_handle = _watermark_handle(wm_clean)
    brand_a, brand_b = _split_brand_html(wm_clean)
    nb_lbl = _esc(p_data.get("notebook_label") or nb_hint)
    domain = _esc(p_data.get("domain_label") or "Python Interview")
    comp = _esc(p_data.get("complexity_badge") or "Time O(n)")
    q_text = _esc(p_data.get("question_hinglish") or "")
    chips_html = "".join(f'<span class="chip">{_esc(c)}</span>' for c in (p_data.get("constraints") or [])[:3])
    fname = _esc(p_data.get("file_name") or "solution.py")
    code_snippet = "\n".join([ln for ln in str(p_data.get("python_code") or "pass").splitlines() if ln.strip()][:8])
    code_html = _highlight_python_lines(code_snippet, highlight_line=int(p_data.get("highlight_line") or 0))
    out_raw = _esc(str(p_data.get("output_text") or ">>> OK").splitlines()[0])
    fu_title = _esc(p_data.get("followup_title") or "Follow Up: Key Difference")

    style_names = [
        "IG Safe Compact Notebook Cover",
        "Bold Python Challenge Spotlight",
        "VS Code Dark Code Blueprint",
        "High-CTR Notebook Big-O Cover",
    ]
    style_name = style_names[v_idx]

    if v_idx == 0:
        inner = f"""
        <div class="hdr"><div class="wl"><span class="at">@</span><span class="wt">{brand_a}<span>{brand_b}</span></span></div><span class="tg">PYTHON NOTEBOOK</span></div>
        <div class="pr"><span class="p1">{nb_lbl}</span><span class="p2">{domain}</span></div>
        <div class="cell"><div class="gut g1">In [1]</div><div class="cb qp">{q_text}<div class="chp">{chips_html}</div></div></div>
        <div class="cell"><div class="gut g2">In [2]</div><div class="dark"><div class="bar">{fname}</div><div class="cpre">{code_html}</div></div></div>
        <div class="cell"><div class="gut g3">Out [2]</div><div class="cb out-c">{out_raw}</div></div>
        <div class="cta"><span>Full Code + Dry Run Inside</span><span class="btn">WATCH REEL &#9654;</span></div>
        """
    elif v_idx == 1:
        inner = f"""
        <div class="pr"><span class="p1 big">{nb_lbl}</span><span class="p2 big">{domain}</span></div>
        <div class="hero">CAN YOU SOLVE THIS <span>PYTHON</span> INTERVIEW QUESTION?</div>
        <div class="cell"><div class="gut g1">In [1]</div><div class="cb qbig">{q_text}<div class="chp">{chips_html}</div></div></div>
        <div class="cell"><div class="gut g3">Out [2]</div><div class="cb out-c">{out_raw}</div></div>
        <div class="cta amber"><span>{_esc(wm_handle)} &bull; {fu_title}</span><span class="btn dk">ANSWER INSIDE &#9654;</span></div>
        """
    elif v_idx == 2:
        inner = f"""
        <div class="hdr"><div class="wl"><span class="at">@</span><span class="wt">{brand_a}<span>{brand_b}</span></span></div><span class="p1">{nb_lbl}</span></div>
        <div class="cell"><div class="gut g1">In [1]</div><div class="cb qp">{q_text}</div></div>
        <div class="cell"><div class="gut g2">In [2]</div><div class="dark"><div class="bar">{fname} &bull; {comp}</div><div class="cpre bigc">{code_html}</div></div></div>
        <div class="cta"><span>{fu_title}</span><span class="btn">PLAY &#9654;</span></div>
        """
    else:
        inner = f"""
        <div class="pr"><span class="wchip">{_esc(wm_handle)}</span><span class="p1 big">{nb_lbl}</span></div>
        <div class="ed">{domain.upper()}<br/><span>PYTHON INTERVIEW</span></div>
        <div class="pr"><span class="p3">{comp}</span></div>
        <div class="cell"><div class="gut g1">In [1]</div><div class="cb qbig">{q_text}</div></div>
        <div class="cta amber"><span>VS Code + Output + Follow Up</span><span class="btn dk">SAVE REEL</span></div>
        """

    html_doc = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:1080px;height:1920px;overflow:hidden;font-family:'Segoe UI','Roboto','Arial',sans-serif;-webkit-font-smoothing:antialiased;background:radial-gradient(circle at 50% 22%,#162344 0%,#0B1224 48%,#05070D 100%);color:#0F172A}}
.safe{{width:1080px;height:1920px;padding:245px 72px 245px 72px;display:flex;flex-direction:column;justify-content:center;gap:16px}}
.hdr{{display:flex;justify-content:space-between;align-items:center;border-bottom:2.5px solid #FB923C;padding-bottom:12px}}
.wl{{display:flex;align-items:center;gap:10px}}
.at{{width:48px;height:48px;border-radius:12px;background:#FB923C;color:#090D16;font-size:30px;font-weight:800;display:flex;align-items:center;justify-content:center}}
.wt{{font-size:34px;font-weight:800;color:#FFF}}.wt span{{color:#FB923C}}
.tg{{font-size:26px;font-weight:800;color:#FB923C}}
.pr{{display:flex;align-items:center;gap:10px;flex-wrap:wrap}}
.p1{{background:#F97316;color:#FFF;font-size:20px;font-weight:700;padding:7px 18px;border-radius:999px}}
.p1.big{{font-size:24px;padding:9px 22px}}
.p2{{background:#111827;border:1.5px solid #475569;color:#E2E8F0;font-size:20px;font-weight:500;padding:7px 18px;border-radius:999px}}
.p2.big{{font-size:23px}}
.p3{{background:#064E3B;border:1.5px solid #10B981;color:#A7F3D0;font-size:22px;font-weight:600;padding:8px 20px;border-radius:999px}}
.wchip{{background:#1E293B;border:2px solid #FB923C;color:#FB923C;font-size:24px;font-weight:800;padding:8px 20px;border-radius:999px}}
.hero{{font-size:44px;font-weight:800;line-height:1.15;color:#FFF}}.hero span{{color:#FB923C}}
.ed{{font-size:48px;font-weight:800;line-height:1.12;color:#FFF}}.ed span{{color:#38BDF8}}
.cell{{background:#FFF;border-radius:16px;display:grid;grid-template-columns:86px 1fr;overflow:hidden;border:1.5px solid rgba(255,255,255,.2)}}
.gut{{padding:16px 6px;font-family:'Consolas',monospace;font-size:17px;font-weight:700;text-align:center}}
.g1{{background:#FFF7ED;color:#C2410C;border-right:2px solid #FED7AA}}
.g2{{background:#161B22;color:#38BDF8;border-right:2px solid #30363D}}
.g3{{background:#ECFDF5;color:#047857;border-right:2px solid #A7F3D0}}
.cb{{padding:16px 20px;font-weight:500;color:#1E293B;line-height:1.38}}
.qp{{font-size:22px}}.qbig{{font-size:26px}}
.chp{{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}}
.chip{{background:#FFF7ED;border:1px solid #FDBA74;color:#9A3412;font-size:17px;font-weight:600;padding:4px 12px;border-radius:8px}}
.dark{{background:#0D1117}}
.bar{{background:#161B22;padding:8px 16px;font-family:'Consolas',monospace;font-size:16px;font-weight:600;color:#FACC15;border-bottom:1px solid #30363D}}
.cpre{{padding:14px 18px;font-family:'Consolas',monospace;font-size:20px;line-height:1.46;font-weight:400;color:#E6EDF3;white-space:pre-wrap}}
.cpre.bigc{{font-size:22px;padding:18px 20px}}
.cline{{display:block}}.ln{{color:#6E7681;display:inline-block;width:32px}}
.hl{{background:rgba(56,189,248,.13);border-left:3.5px solid #38BDF8;margin:0 -18px;padding:1px 14px}}
.kw{{color:#FF7B72;font-weight:600}}.fn{{color:#D2A8FF;font-weight:500}}.st{{color:#A5D6FF}}.nm{{color:#79C0FF}}.cm{{color:#8B949E;font-style:italic}}.dec{{color:#FFA657}}
.out-c{{font-family:'Consolas',monospace;font-size:21px;font-weight:500;color:#047857;background:#ECFDF5}}
.cta{{background:#111827;border:2px solid #FB923C;border-radius:16px;padding:15px 22px;display:flex;justify-content:space-between;align-items:center;color:#FFF;font-size:21px;font-weight:700}}
.cta.amber{{background:#FB923C;color:#090D16;border-color:#FFF}}
.btn{{background:#FB923C;color:#090D16;padding:8px 18px;border-radius:10px;font-size:19px;font-weight:800}}
.btn.dk{{background:#090D16;color:#FB923C}}
</style></head>
<body><div class="safe">{inner}</div></body></html>"""

    out_path = OUTPUT_DIR / f"python_poster_thumb_v{v_idx + 1}_{int(time.time())}.png"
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
            print(f"[PythonPosterThumb] Playwright fallback due to: {exc}")

    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1080, 1920), (11, 18, 36))
    dr = ImageDraw.Draw(img)
    dr.text((90, 360), f"{wm_handle} | {p_data.get('notebook_label', 'NOTEBOOK 01')}\n{p_data.get('question_hinglish', '')}", fill=(251, 146, 60))
    img.save(out_path)
    return out_path, style_name
