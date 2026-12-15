"""Deterministic viral-content helpers for NanoPro Reel Maker.

These helpers are deliberately API-free: they create a useful first draft from a
single topic and can be replaced or enriched by the AI Director later.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List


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
    "🇮🇳 Hindi": "hindi",
    "🇮🇳 Marathi": "marathi",
    "Hinglish": "hinglish",
}


def _clean_topic(topic: str) -> str:
    text = re.sub(r"\s+", " ", str(topic or "")).strip()
    return text[:120] or "this topic"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "nanopro-reel"


def _topic_words(topic: str) -> List[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9+#.-]{2,}", topic)
    return list(dict.fromkeys(words))[:8] or ["technology"]


def _localized(topic: str, language: str, style: str) -> str:
    t = _clean_topic(topic)
    key = LANGUAGE_LABELS.get(language, "english")
    if key == "marathi":
        return {
            "curiosity": f"{t} खरंच कसं काम करतं? 30 सेकंदात समजून घ्या.",
            "contrarian": f"{t} बद्दलची सर्वात मोठी चुकीची समज आज clear करूया.",
            "mistake": f"{t} वापरताना ही common mistake करू नका.",
            "pov": f"POV: तुम्ही {t} production मध्ये deploy केला आणि अचानक...",
            "interview": f"Interview मध्ये {t} बद्दल हा प्रश्न विचारला तर काय उत्तर द्याल?",
            "myth": f"Myth की Fact? {t} बद्दल खरं काय आहे?",
            "before_after": f"{t} शिवाय आणि {t} सोबतचा फरक पाहा.",
            "comment": f"या commentचा answer: {t} इतका simple आहे.",
        }.get(style, f"{t} सोप्या भाषेत समजून घेऊया.")
    if key == "hindi":
        return {
            "curiosity": f"{t} असल में काम कैसे करता है? 30 seconds में समझिए.",
            "contrarian": f"{t} के बारे में सबसे बड़ा गलत belief आज clear करते हैं.",
            "mistake": f"{t} use करते समय ये common mistake मत करना.",
            "pov": f"POV: आपने {t} production में deploy किया और फिर...",
            "interview": f"Interview में {t} पर ये सवाल आए तो आपका answer क्या होगा?",
            "myth": f"Myth या Fact? {t} के बारे में सच क्या है?",
            "before_after": f"{t} के बिना और {t} के साथ का difference देखिए.",
            "comment": f"इस comment का simple answer: {t} ऐसे काम करता है.",
        }.get(style, f"{t} को simple language में समझते हैं.")
    if key == "hinglish":
        return {
            "curiosity": f"Wait—{t} actually kaise work karta hai? 30 sec mein samjho.",
            "contrarian": f"Most developers {t} ke baare mein ye galat samajhte hain.",
            "mistake": f"{t} use karte waqt ye common mistake mat karna.",
            "pov": f"POV: tumne {t} production mein deploy kiya aur phir...",
            "interview": f"Interview mein {t} par ye question aaye to kya answer doge?",
            "myth": f"Myth ya fact? {t} ke baare mein truth kya hai?",
            "before_after": f"{t} ke before aur after ka real difference dekho.",
            "comment": f"Is comment ka simple answer: {t} aise work karta hai.",
        }.get(style, f"{t} ko simple way mein samjhte hain.")
    return {
        "curiosity": f"How does {t} actually work? Here is the 30-second explanation.",
        "contrarian": f"Most people misunderstand {t}. Here is what really matters.",
        "mistake": f"Stop making this common mistake with {t}.",
        "pov": f"POV: You deployed {t} to production and then this happened.",
        "interview": f"How would you answer this {t} interview question?",
        "myth": f"Myth or fact: what is really true about {t}?",
        "before_after": f"The real difference before and after using {t}.",
        "comment": f"Replying to this comment: {t} explained simply.",
    }.get(style, f"Let's understand {t} simply.")


def _hashtags(topic: str, language: str) -> List[str]:
    base = [_slug(w).replace("-", "") for w in _topic_words(topic)]
    common = ["#shorts", "#reels", "#tech", "#learnontiktok", "#explained", "#fyp"]
    if LANGUAGE_LABELS.get(language) in {"marathi", "hindi", "hinglish"}:
        common += ["#techeducation", "#indiantech", "#hinditech", "#marathitech"]
    return list(dict.fromkeys([f"#{x}" for x in base if x] + common))[:18]


def build_viral_pack(
    topic: str,
    language: str = "🇺🇸 English",
    mode: str = "Curiosity Gap",
    platform: str = "Instagram Reels",
    comment: str = "",
    series_name: str = "",
    episodes: int = 5,
) -> Dict[str, Any]:
    """Build a platform-ready first draft without requiring an API key."""
    t = _clean_topic(topic)
    style = next((k for k, v in HOOK_STYLES.items() if v == mode), "curiosity")
    key = LANGUAGE_LABELS.get(language, "english")
    t_clean = t.rstrip("?").strip()
    if style == "curiosity" and t.endswith("?") and key == "hindi":
        hooks_0 = f"{t} — चलिए 30 seconds में समझते हैं."
    else:
        hooks_0 = _localized(t, language, style)
    hooks = [hooks_0] + [_localized(t, language, s) for s in ("curiosity", "mistake", "pov", "myth") if s != style]
    hooks = hooks[:5]
    chosen = hooks[0]
    cta = {
        "YouTube Shorts": "Subscribe for the next part.",
        "TikTok": "Comment your use case and follow for part 2.",
        "LinkedIn": "Save this framework and share it with your team.",
    }.get(platform, "Save this and share it with someone building in tech.")
    if LANGUAGE_LABELS.get(language) == "marathi":
        cta = "हे save करा आणि तुमच्या tech मित्राला share करा."
    elif LANGUAGE_LABELS.get(language) in {"hindi", "hinglish"}:
        cta = "Isse save karo aur apne tech friend ko share karo."
    if t.endswith("?"):
        question = f"In production, what matters most for: {t}"
    else:
        question = f"What is the biggest real-world challenge in {t_clean}?"
    quiz = {
        "question": question,
        "options": ["Performance", "Cost", "Reliability", "All of the above"],
        "answer": "All of the above",
        "cta": "Pause the reel and comment your answer.",
    }
    series = []
    series_label = series_name.strip() or f"{t[:42]} Explained"
    for i in range(max(1, min(int(episodes or 5), 12))):
        series.append({
            "episode": i + 1,
            "title": f"{series_label} · Part {i + 1}",
            "angle": ["Hook + definition", "How it works", "Real example", "Common mistake", "Interview challenge", "Myth buster", "Cost and trade-offs", "Production checklist", "Tool comparison", "Case study", "Quiz recap", "Next steps"][i],
        })
    description = f"{chosen}\n\nIn this reel, we break down {t} with a practical example. {cta}"
    thumbnail_variants = [
        {"variant": "A", "headline": t[:34].upper(), "style": "High-contrast keyword + expressive reaction", "accent": "electric lime"},
        {"variant": "B", "headline": "THE TRUTH ABOUT " + t[:23].upper(), "style": "Question card + before/after visual", "accent": "signal orange"},
    ]
    platform_rules = {
        "Instagram Reels": {"caption": "Lead with the hook; use 3–8 focused hashtags; design for sound-off."},
        "YouTube Shorts": {"caption": "Put the searchable phrase in the first line; end with a subscribe CTA."},
        "TikTok": {"caption": "Use a spoken keyword, a comment prompt, and a fast loop ending."},
        "LinkedIn": {"caption": "Open with a practical insight; add a professional takeaway and save CTA."},
    }
    trend_score = min(98, 58 + len(_topic_words(t)) * 4 + (8 if "AI" in t.upper() else 0) + (5 if "MCP" in t.upper() else 0))
    calendar = [{"day": f"Day {i + 1}", "format": x, "goal": y} for i, (x, y) in enumerate([
        ("Hook + explainer", "Reach"), ("Comment reply", "Conversation"), ("Quiz / poll", "Retention"),
        ("Behind the scenes", "Trust"), ("Myth buster", "Shares"), ("Case study", "Authority"), ("Recap + next episode", "Series return"),
    ])]
    return {
        "topic": t,
        "platform": platform,
        "language": language,
        "mode": mode,
        "primary_hook": chosen,
        "hooks": hooks,
        "description": description,
        "hashtags": _hashtags(t, language),
        "quiz": quiz,
        "comment_reply": (_localized(t, language, "comment") + (f" Comment: {comment.strip()}" if comment.strip() else "")),
        "series": series,
        "script_beats": ["0–2s hook", "2–8s direct answer", "8–25s visual example", "25–35s takeaway", f"CTA: {cta}"],
        "safe_zone": "Keep key text inside the 9:16 center safe zone; captions must remain readable without sound.",
        "thumbnail_variants": thumbnail_variants,
        "platform_rules": platform_rules.get(platform, platform_rules["Instagram Reels"]),
        "trend_score": trend_score,
        "content_calendar": calendar,
    }
