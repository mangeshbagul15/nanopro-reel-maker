"""Deterministic viral-content helpers for NanoPro Reel Maker.

Creates topic-grounded hooks, quizzes, platform SEO copy, comment replies,
word-boundary thumbnail copy, and series plans from the topic and optional
generated timeline.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


HOOK_STYLES = {
    "curiosity": "Curiosity Gap",
    "contrarian": "Contrarian Truth",
    "mistake": "Common Mistake",
    "pov": "POV Story",
    "interview": "Interview Challenge",
    "myth": "Myth Buster",
    "before_after": "Before / After",
    "comment": "Comment Reply",
}

LANGUAGE_LABELS = {
    "🇺🇸 English": "english",
    "🇮🇳 Hindi": "hinglish",
    "🇮🇳 Marathi": "marathi",
    "Hinglish": "hinglish",
    "All": "hinglish",
}

_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "what", "when", "where",
    "how", "why", "into", "your", "over", "under", "between", "about", "using",
    "focus", "based", "data", "dead", "letter", "real", "time", "rest", "transit",
})


def _clean_topic(topic: str) -> str:
    text = re.sub(r"\s+", " ", str(topic or "")).strip()
    return text or "this topic"


def _trim_words(text: str, max_chars: int) -> str:
    """Truncate text cleanly at word boundaries without chopping words mid-letter."""
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(clean) <= max_chars:
        return clean
    clipped = clean[:max_chars].rsplit(" ", 1)[0].strip(" :-–—,/&")
    return clipped or clean[:max_chars].strip()


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "nanopro-reel"


def _topic_words(topic: str) -> List[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9+#.-]{1,}", topic)
    clean = [w.strip(".-") for w in words if w.strip(".-").lower() not in _STOPWORDS and len(w.strip(".-")) >= 2]
    return list(dict.fromkeys(clean))[:8] or ["Tech"]


def _localized(topic: str, language: str, style: str) -> str:
    t = _trim_words(_clean_topic(topic), 72)
    key = LANGUAGE_LABELS.get(language, "hinglish")
    if key == "marathi":
        return {
            "curiosity": f"{t} नक्की कसं काम करतं? 30 सेकंदात समजून घ्या.",
            "contrarian": f"{t} बद्दल बहुतेक लोक इथेच चुकतात — खरं लॉजिक पहा.",
            "mistake": f"{t} वापरताना ही common mistake अजिबात करू नका.",
            "pov": f"POV: तुम्ही {t} production मध्ये टाकलं आणि अचानक alert आला...",
            "interview": f"Interview मध्ये {t} वर हा cross-question आला तर काय उत्तर द्याल?",
            "myth": f"Myth की Fact? {t} बद्दलची खरी बाजू समजून घ्या.",
            "before_after": f"{t} वापरण्याआधी आणि नंतरचा खरा फरक बघा.",
            "comment": f"तुमच्या या प्रश्नाचं थेट उत्तर: {t} इतकं सोपं आहे.",
        }.get(style, f"{t} सोप्या भाषेत समजून घेऊया.")
    if key == "hinglish":
        return {
            "curiosity": f"Dekho, {t} actually kaise work karta hai? 30 sec mein samjho.",
            "contrarian": f"90% log {t} ke baare mein ye galat maante hain — sach yeh hai.",
            "mistake": f"{t} use karte waqt yeh ek production mistake kabhi mat karna.",
            "pov": f"POV: Tumne {t} prod mein deploy kiya aur pipeline alert aa gaya...",
            "interview": f"Interview mein {t} par yeh trap question aaye toh kya bologe?",
            "myth": f"Myth vs Reality: {t} ke baare mein actual truth kya hai?",
            "before_after": f"{t} ke bina aur {t} ke saath system performance ka real farak dekho.",
            "comment": f"Aapke comment ka seedha jawab: {t} aise kaam karta hai.",
        }.get(style, f"{t} ko simple language mein samjhte hain.")
    return {
        "curiosity": f"How does {t} actually work under load? Let's break it down fast.",
        "contrarian": f"Most engineers get {t} backwards. Here is what actually works.",
        "mistake": f"Stop making this costly production mistake with {t}.",
        "pov": f"POV: You shipped {t} to production and alerts started firing.",
        "interview": f"How would you answer this {t} interview follow-up?",
        "myth": f"Myth vs Reality: what actually happens with {t}.",
        "before_after": f"Before vs After adding {t} in a real production pipeline.",
        "comment": f"Replying to your question: here is how {t} works.",
    }.get(style, f"How {t} works in production.")


def _hashtags(topic: str, language: str, platform: str = "Instagram Reels") -> List[str]:
    base = [_slug(w).replace("-", "") for w in _topic_words(topic)]
    plat_tags = {
        "Instagram Reels": ["#reels", "#instareels", "#dataengineering", "#techreels"],
        "YouTube Shorts": ["#shorts", "#youtubeshorts", "#techshorts", "#coding"],
        "TikTok": ["#techtok", "#learnontech", "#codingtips", "#fyp"],
        "LinkedIn": ["#dataengineering", "#softwarearchitecture", "#techinsights", "#career"],
    }.get(platform, ["#reels", "#tech"])
    if LANGUAGE_LABELS.get(language) == "marathi":
        plat_tags.extend(["#marathitech", "#hinglish"])
    elif LANGUAGE_LABELS.get(language) == "hinglish":
        plat_tags.extend(["#hinditech", "#hinglish"])
    return list(dict.fromkeys([f"#{x}" for x in base if len(x) >= 2] + plat_tags))[:12]


def _build_topic_quiz(topic: str, short_topic: str, terms: List[str], scenes: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Generate a topic-grounded MCQ instead of generic placeholder options."""
    low = topic.lower()
    if "where" in low and "having" in low:
        return {
            "question": f"In SQL ({short_topic}), which clause filters rows BEFORE GROUP BY runs?",
            "options": ["HAVING", "WHERE", "ORDER BY", "QUALIFY"],
            "answer": "WHERE",
            "cta": "Comment A, B, C, or D before checking!",
        }
    if any(k in low for k in ("vs", "versus", "compare", "difference")):
        a, b = (terms[0], terms[1]) if len(terms) >= 2 else ("Option A", "Option B")
        return {
            "question": f"When choosing between {a} and {b}, what decides the production winner?",
            "options": [f"Latency vs Cost of {a}", f"Scale limits of {b}", "Workload access pattern", "UI color theme"],
            "answer": "Workload access pattern",
            "cta": "Which one would you pick in prod? Comment below!",
        }
    if any(k in low for k in ("encrypt", "pii", "mask", "security", "rbi", "aml", "compliance", "auth")):
        return {
            "question": f"For {short_topic}, why isn't masking alone enough in BFSI production?",
            "options": ["Disk/transit encryption + audit lineage is mandatory", "Masking deletes the DB schema", "HTTPS stops SQL queries", "Masking disables backups"],
            "answer": "Disk/transit encryption + audit lineage is mandatory",
            "cta": "Save this security check & drop your stack in comments!",
        }
    if any(k in low for k in ("kafka", "dlq", "stream", "offset", "lag", "etl", "pipeline", "airflow")):
        key_term = terms[0] if terms else "pipeline"
        return {
            "question": f"In {short_topic}, what protects consumers when a corrupt payload hits {key_term}?",
            "options": ["Drop messages silently", "Route to DLQ + alert with offset tracking", "Restart broker every 5 min", "Disable schema checks"],
            "answer": "Route to DLQ + alert with offset tracking",
            "cta": "Pause and vote A/B/C/D in the comments!",
        }
    # Derive grounded focus from timeline scenes if present
    lead = terms[0] if terms else short_topic
    second = terms[1] if len(terms) > 1 else "production reliability"
    scene_hint = ""
    if scenes:
        mid = scenes[len(scenes) // 2]
        scene_hint = str((mid.get("visual_data") or {}).get("title") or mid.get("title") or "").strip()
    correct = f"Synchronizing {lead} with {scene_hint or second}"
    return {
        "question": f"What breaks first in production if you misconfigure {short_topic}?",
        "options": [
            correct,
            "Only frontend button padding",
            "Static CSS font weight",
            "None of the above",
        ],
        "answer": correct,
        "cta": "Comment your production lesson on this!",
    }


def build_viral_pack(
    topic: str,
    language: str = "🇺🇸 English",
    mode: str = "Curiosity Gap",
    platform: str = "Instagram Reels",
    comment: str = "",
    series_name: str = "",
    episodes: int = 5,
    timeline: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build a platform-ready, topic-grounded viral kit synchronized with the reel blueprint."""
    t = _clean_topic(topic)
    short_t = _trim_words(t, 44)
    terms = _topic_words(t)
    style = next((k for k, v in HOOK_STYLES.items() if v == mode), "curiosity")
    key = LANGUAGE_LABELS.get(language, "hinglish")
    scenes = list((timeline or {}).get("scenes") or [])

    if style == "comment" and comment.strip():
        q_clean = _trim_words(comment, 72)
        if key == "marathi":
            hooks_0 = f"Comment आला होता: '{q_clean}' — सोप्या शब्दांत खरा answer पहा."
        elif key == "hinglish":
            hooks_0 = f"Comment aaya tha: '{q_clean}' — seedha production answer suno."
        else:
            hooks_0 = f"Replying to '{q_clean}' — here is the straight engineering answer."
    elif style == "curiosity" and t.endswith("?") and key == "hinglish":
        hooks_0 = f"{t} Chaliye 30 seconds mein samjhte hain."
    else:
        hooks_0 = _localized(t, language, style)

    # If a live blueprint already generated Scene 1 narration, lead with it as first hook option
    live_hook = ""
    if scenes:
        live_hook = str(scenes[0].get("narration_hinglish") or scenes[0].get("narration") or "").strip()

    hooks = ([live_hook] if live_hook else []) + [hooks_0] + [
        _localized(t, language, s) for s in ("curiosity", "mistake", "pov", "interview", "myth") if s != style
    ]
    hooks = list(dict.fromkeys(h for h in hooks if h))[:5]
    chosen = hooks[0]

    cta_by_plat = {
        "YouTube Shorts": {"en": "Subscribe for the next part.", "hinglish": "Next part ke liye subscribe zaroor karo.", "marathi": "पुढच्या part साठी subscribe नक्की करा."},
        "TikTok": {"en": "Comment your use case and follow for Part 2.", "hinglish": "Apna use case comment karo aur follow dabao.", "marathi": "तुमचा use case comment करा आणि follow करा."},
        "LinkedIn": {"en": "Save this breakdown and share it with your data team.", "hinglish": "Yeh breakdown save karo aur apni engineering team ko tag karo.", "marathi": "हा breakdown save करा आणि तुमच्या टीमसोबत share करा."},
        "Instagram Reels": {"en": "Save this reel before your next interview or deployment.", "hinglish": "Interview aur deployment se pehle yeh reel save kar lo.", "marathi": "पुढच्या interview आधी ही reel नक्की save करा."},
    }
    cta = cta_by_plat.get(platform, cta_by_plat["Instagram Reels"]).get(key, cta_by_plat["Instagram Reels"]["en"])

    quiz = _build_topic_quiz(t, short_t, terms, scenes)
    series = []
    series_label = _trim_words(series_name.strip(), 42) or f"{_trim_words(t, 34)} Series"
    angles = [
        "Hook + Core Why", "Step-by-Step Flow", "Real Production Example",
        "Most Common Mistake", "Interview Trap Question", "Myth vs Reality",
        "Latency & Cost Trade-offs", "Production Checklist", "Side-by-Side Comparison",
        "Incident Case Study", "Quick Quiz Recap", "Next Architecture Step",
    ]
    for i in range(max(1, min(int(episodes or 5), 12))):
        series.append({
            "episode": i + 1,
            "title": f"{series_label} · Part {i + 1}",
            "angle": angles[i % len(angles)],
        })

    if key == "marathi":
        body_desc = f"या वीडियोमध्ये आपण {short_t} सोप्या उदाहरणासह समजून घेतले आहे."
        cmt_ans = f"तुमच्या '{_trim_words(comment, 60)}' प्रश्नावर: {short_t} मधला मुख्य नियम असा काम करतो." if comment.strip() else _localized(t, language, "comment")
    elif key == "hinglish":
        body_desc = f"Is short reel mein {short_t} ko real engineering example se step-by-step explain kiya hai."
        cmt_ans = f"Question: '{_trim_words(comment, 60)}' — Seedha answer: {short_t} mein yeh pattern sabse fast aur safe rehta hai." if comment.strip() else _localized(t, language, "comment")
    else:
        body_desc = f"In this reel, we break down {short_t} with concrete architecture and production trade-offs."
        cmt_ans = f"Replying to '{_trim_words(comment, 60)}': {short_t} solves this cleanly when deployed step by step." if comment.strip() else _localized(t, language, "comment")

    description = f"{chosen}\n\n{body_desc}\n{cta}"
    thumb_short = _trim_words(t, 28).upper()
    thumb_mid = _trim_words(t, 20).upper()
    thumbnail_variants = [
        {"variant": "A", "headline": thumb_short, "style": "Borderless bold hook + glowing tech icon", "accent": "cyan / electric teal"},
        {"variant": "B", "headline": f"WHY {thumb_mid} FAILS?" if style == "mistake" else f"{thumb_mid} EXPLAINED", "style": "Question split card + live flow diagram", "accent": "amber / crimson alert"},
    ]
    platform_rules = {
        "Instagram Reels": {"caption": "Hook in first 2s; keep karaoke centered; 5–10 focused niche tags; encourage Saves."},
        "YouTube Shorts": {"caption": "Searchable tech phrase in title line 1; tight 22–40s loop; end with Subscribe prompt."},
        "TikTok": {"caption": "Direct answer in 2s; pin viewer comment prompt; fast visual scene switches."},
        "LinkedIn": {"caption": "Lead with architectural takeaway + real BFSI/prod impact; clean save-worthy framing."},
    }
    trend_score = min(98, 60 + len(terms) * 4 + (8 if any(k in t.upper() for k in ("AI", "RAG", "MCP", "LLM")) else 0) + (6 if any(k in t.upper() for k in ("SQL", "KAFKA", "PII", "AWS")) else 0))
    if scenes:
        script_beats = [
            f"S{idx + 1} ({sc.get('start_time', 0):.1f}–{sc.get('end_time', 0):.1f}s): {_trim_words((sc.get('visual_data') or {}).get('title') or sc.get('title') or '', 28)}"
            for idx, sc in enumerate(scenes[:6])
        ]
        if len(scenes) > 6:
            script_beats.append(f"+{len(scenes) - 6} more cuts · CTA: {cta}")
    else:
        script_beats = ["0–2.5s Hook", "2.5–10s Problem/Setup", "10–25s Live Flow", "25–32s Verdict", f"CTA: {cta}"]

    calendar = [{"day": f"Day {i + 1}", "format": x, "goal": y} for i, (x, y) in enumerate([
        ("Hook + fast explainer", "Reach & Loop"),
        ("Comment reply reel", "Community"),
        ("MCQ / Trap Quiz", "Comments"),
        ("Architecture breakdown", "Saves"),
        ("Myth buster", "Shares"),
        ("Prod outage / debugging", "Authority"),
        ("Series part recap", "Followers"),
    ])]
    return {
        "topic": t,
        "platform": platform,
        "language": language,
        "mode": mode,
        "primary_hook": chosen,
        "hooks": hooks,
        "description": description,
        "hashtags": _hashtags(t, language, platform),
        "quiz": quiz,
        "comment_reply": cmt_ans,
        "series": series,
        "script_beats": script_beats,
        "safe_zone": "Keep visuals inside 9:16 center zone; borderless ASS karaoke at bottom safe slot.",
        "thumbnail_variants": thumbnail_variants,
        "platform_rules": platform_rules.get(platform, platform_rules["Instagram Reels"]),
        "trend_score": trend_score,
        "content_calendar": calendar,
    }
