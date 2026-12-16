"""Dynamic instruction-intent parser for NanoPro topics and director notes.

Extracts *structural intent* (comparison, step-by-step walkthrough, quiz/MCQ,
pitfall/debugging, ...) and *visual tone cues* from the creator's own words, so
script structure and styling adapt to what the user actually asked for.

Design rules (kept deliberately generic):
* No subject names and no per-topic tables. The tables below hold only generic
  instruction vocabulary a creator would type in ANY subject ("compare",
  "step by step", "mcq", "pitfall", "minimal", "neon", colour words, ...).
* Every table is data, so a new intent or tone is added by appending a row -
  never by branching on a topic name.
* Deterministic: the same (topic, notes) always yields the same parsed intent.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Structural intents
# ---------------------------------------------------------------------------
# Ordered: the first match with hits becomes the *primary* intent that drives
# the beat structure / archetype bias / camera focus of the reel.
# ``structure`` is a narrative-beat skeleton (see core.new_nanopro_flow beats);
# ``bias`` lists renderer archetypes to prefer first; ``focus`` picks a camera
# focus pattern; ``lead`` is a one-line directive handed to the AI Director.
INTENT_PATTERNS: Tuple[Tuple[str, Dict[str, Any]], ...] = (
    (
        "comparison",
        {
            "label": "Comparison",
            "phrases": (
                "vs", "versus", "compare", "compares", "compared", "comparing", "comparison",
                "difference", "differences", "differences between", "difference between", "pros and cons", "pros cons",
                "advantages and disadvantages", "better than", "which is better", "trade off",
                "trade-off", "tradeoff", "tradeoffs", "head to head", "side by side",
                # romanized Hindi/Marathi instruction synonyms
                "tulna", "farak", "fark", "farq",
            ),
            "structure": ("hook", "component", "tradeoff", "component", "tradeoff", "summary"),
            "bias": ("compare", "layers"),
            "focus": "split",
            "lead": "Structure this as a direct comparison: show each option, then contrast them.",
        },
    ),
    (
        "steps",
        {
            "label": "Step-by-step",
            "phrases": (
                "step by step", "step-by-step", "stepwise", "step-wise", "steps", "step 1", "walkthrough",
                "how to", "how do i", "tutorial", "guide", "process", "procedure", "workflow",
                "setup", "set up", "configure", "install", "hands on", "hands-on", "do it yourself", "diy",
                # romanized synonyms
                "kram", "prakriya", "tarika", "kaise kare", "kas karaych", "padhat",
            ),
            "structure": ("hook", "mechanism", "execution", "execution", "execution", "optimization", "summary"),
            "bias": ("timeline", "pipeline"),
            "focus": "descend",
            "lead": "Walk through it one concrete step at a time, in order.",
        },
    ),
    (
        "quiz",
        {
            "label": "Quiz / MCQ",
            "phrases": (
                "mcq", "mcqs", "quiz", "multiple choice", "question and answer", "q and a", "q&a",
                "interview", "interview question", "interview questions", "test yourself", "trivia",
                "true or false", "guess the", "answer is", "pop quiz",
                # romanized synonyms
                "prashn", "prashna", "uttar", "sawal",
            ),
            "structure": ("hook", "question", "component", "failure", "answer", "summary"),
            "bias": ("hub", "compare"),
            "focus": "center",
            "lead": "Frame it as a question, show the options, then reveal the answer.",
        },
    ),
    (
        "pitfall",
        {
            "label": "Pitfalls & debugging",
            "phrases": (
                "pitfall", "pitfalls", "mistake", "mistakes", "common error", "common errors",
                "gotcha", "gotchas", "debug", "debugging", "troubleshoot", "troubleshooting",
                "bug", "bugs", "error", "errors", "avoid", "anti-pattern", "anti pattern",
                "fail", "fails", "failure", "failures", "crash", "crashes", "bottleneck", "bottlenecks",
                "issue", "issues", "risk", "risks", "edge case", "edge cases",
                "broken", "doesn't work", "does not work", "root cause",
                # romanized synonyms
                "chook", "chuka", "galti", "galtiyan", "samasya",
            ),
            "structure": ("hook", "mechanism", "failure", "failure", "tradeoff", "optimization", "summary"),
            "bias": ("radar", "compare"),
            "focus": "center",
            "lead": "Focus on what commonly goes wrong and how to debug it.",
        },
    ),
)

# ---------------------------------------------------------------------------
# Visual tone cues
# ---------------------------------------------------------------------------
_DARK_CUES = (
    "dark", "night", "midnight", "black", "deep", "moody", "cyberpunk", "neon",
    "glow", "glowing", "hologram", "holographic", "retro-future",
)
# Keep explicit background light cues separate from "minimal"/"clean" so writing
# "green minimal" keeps dark OLED surfaces instead of flipping to white paper.
_LIGHT_CUES = ("light", "bright", "white", "pastel", "daylight", "cream background", "light mode")
_MINIMAL_CUES = ("clean", "minimal", "minimalist", "airy", "flat", "simple")
_CALM_CUES = ("calm", "smooth", "slow", "gentle", "relaxed", "subtle", "aaramse")
_HIGH_CUES = ("energetic", "punchy", "fast", "fast cuts", "bold", "dynamic", "vibrant", "snappy", "high energy", "lavkar", "jaldi")
_LANGUAGE_OVERRIDE_CUES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("mr", ("marathi madhe", "in marathi", "marathi mein", "मराठीत", "मराठी मध्ये")),
    ("hi", ("hindi mein", "hindi madhe", "hinglish", "in hindi", "हिंदी में")),
    ("en", ("in english", "english only", "english madhe", "pure english")),
)
_FOCUS_HINT_CUES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("Include a crisp practical code example or SQL snippet.", ("code", "query", "sql example", "script", "syntax", "dikhao")),
    ("Explain in simple beginner-friendly words with a real-life example.", ("beginner", "sope", "easy", "simple", "real life", "real-life", "udaharana", "example")),
)
# Style-variety cues ("use a different style", "change the look", "vegla style")
# ask for a *visually varied* reel. They are generic instruction vocabulary (no
# topic name) and only flag the flow to reshuffle its per-scene layout rotation
# and motion families, so consecutive scenes never fall back to one look.
_VARIETY_CUES = (
    "different style", "different styles", "different look", "different design",
    "different theme", "different animation", "different animations", "different effect",
    "different effects", "different layout", "different visual", "change the style",
    "change style", "change the look", "change the animation", "new style", "vary the style",
    "varied style", "varied styles", "various styles", "mix styles", "mix the styles",
    "mix up the styles", "switch the style", "another style", "each scene different",
    "alag style", "juda style", "vegla style", "vegle style", "वेगळा स्टाइल", "अलग स्टाइल",
)

# Subject-agnostic colour vocabulary -> accent hex. Only colour names, no topics.
_COLOR_WORDS: Dict[str, str] = {
    "red": "#F87171", "blue": "#38BDF8", "green": "#34D399", "teal": "#2DD4BF",
    "purple": "#A855F7", "violet": "#A855F7", "orange": "#FB923C", "amber": "#F59E0B",
    "yellow": "#FACC15", "pink": "#EC4899", "cyan": "#22D3EE", "magenta": "#EC4899",
    "lime": "#A3E635", "indigo": "#818CF8", "gold": "#F59E0B",
}

_LIGHT_PALETTE_BG = "#F7FAFC"
_LIGHT_PALETTE_SURFACE = "#EEF3F8"
_DARK_PALETTE_BG = "#05070D"
_DARK_PALETTE_SURFACE = "#0B1220"


def _phrase_hits(lowered: str, phrases: Sequence[str]) -> List[str]:
    """Return the phrases present in ``lowered`` (word-boundary aware for tokens)."""
    hits: List[str] = []
    for phrase in phrases:
        p = phrase.strip().lower()
        if not p:
            continue
        if " " in p or any(ch in p for ch in "-&'"):
            if p in lowered:
                hits.append(p)
        elif re.search(rf"(?<![a-z0-9]){re.escape(p)}(?![a-z0-9])", lowered):
            hits.append(p)
    return hits


def _parse_tone(text: str, notes_only: str = "") -> Dict[str, Any]:
    """Extract brightness, accent colour, energy, minimal, and language cues from free text."""
    lowered = text.lower()
    notes_low = (notes_only or lowered).lower()
    brightness: Optional[str] = None
    if _phrase_hits(lowered, _DARK_CUES):
        brightness = "dark"
    if _phrase_hits(lowered, _LIGHT_CUES) and not _phrase_hits(notes_low, _DARK_CUES):
        brightness = "light"
    minimal = bool(_phrase_hits(lowered, _MINIMAL_CUES))
    energy: Optional[str] = None
    if _phrase_hits(lowered, _CALM_CUES):
        energy = "calm"
    if _phrase_hits(lowered, _HIGH_CUES):
        energy = "high"
    accent = next((hexv for word, hexv in _COLOR_WORDS.items()
                   if _phrase_hits(lowered, (word,))), None)
    variety = bool(_phrase_hits(lowered, _VARIETY_CUES))
    lang_override = next((code for code, phrases in _LANGUAGE_OVERRIDE_CUES if _phrase_hits(notes_low, phrases)), "")
    directives = [msg for msg, phrases in _FOCUS_HINT_CUES if _phrase_hits(notes_low, phrases)]
    labels = [lbl for lbl, present in (
        ("dark", brightness == "dark"), ("light", brightness == "light"),
        ("minimal", minimal), ("calm", energy == "calm"),
        ("fast/energetic", energy == "high"), ("accent", bool(accent)),
        ("varied", variety), (f"lang:{lang_override}", bool(lang_override)),
    ) if present]
    return {
        "brightness": brightness, "accent": accent, "energy": energy,
        "minimal": minimal, "variety": variety, "language_override": lang_override,
        "directives": directives, "labels": labels,
    }


def parse_intent(topic: str, notes: str = "") -> Dict[str, Any]:
    """Parse structural intent + visual tone from a topic and director notes.

    Returns a dict with:
      ``intents``        ordered list of matched intent keys,
      ``primary``        the first matched intent (or ``None``),
      ``hits``           {intent: [matched phrases]},
      ``structure``      narrative-beat skeleton for the primary intent,
      ``primary_label``  human-readable label of the primary intent,
      ``archetype_bias`` renderer archetypes to prefer first,
      ``focus``          camera-focus pattern key ("split" | "descend" | "center" | None),
      ``lead``           one-line structure directive for the AI Director,
      ``tone``           {"brightness", "accent", "energy", "variety", "labels"},
      ``has_notes``      whether director notes were supplied.
    """
    body = " ".join(str(topic or "").split())
    note_text = " ".join(str(notes or "").split())
    combined = f"{body} {note_text}".strip().lower()
    notes_lower = note_text.lower()
    spec_by_key: Dict[str, Dict[str, Any]] = {key: spec for key, spec in INTENT_PATTERNS}

    intents: List[str] = []
    hits: Dict[str, List[str]] = {}
    for key, spec in INTENT_PATTERNS:
        matched = _phrase_hits(combined, spec["phrases"])
        if matched:
            intents.append(key)
            hits[key] = matched

    # Director notes carry the creator's explicit instruction, so an intent that
    # appears in the notes is promoted to primary (notes outrank the topic).
    primary: Optional[str] = next(
        (k for k in intents if note_text and _phrase_hits(notes_lower, spec_by_key[k]["phrases"])),
        intents[0] if intents else None,
    )
    spec = spec_by_key.get(primary or "", {})
    tone = _parse_tone(combined, notes_only=note_text)
    lead_parts = [str(spec.get("lead") or "").strip(), *list(tone.get("directives") or [])]
    return {
        "intents": intents,
        "primary": primary,
        "primary_label": str(spec.get("label") or ""),
        "hits": hits,
        "structure": list(spec.get("structure") or []),
        "archetype_bias": list(spec.get("bias") or []),
        "focus": spec.get("focus"),
        "lead": " ".join(p for p in lead_parts if p),
        "tone": tone,
        "has_notes": bool(note_text),
    }


def expand_structure(structure: Sequence[str], count: int) -> List[str]:
    """Expand a beat skeleton to exactly ``count`` beats (first/last preserved)."""
    beats = [str(b) for b in structure if str(b)]
    if count <= 0 or not beats:
        return []
    if count == 1:
        return [beats[-1]]
    if count == 2:
        return [beats[0], beats[-1]]
    middle = beats[1:-1] or [beats[0]]
    body = [middle[i % len(middle)] for i in range(count - 2)]
    return [beats[0], *body, beats[-1]]


def intent_focus(pattern: Optional[str], index: int, count: int) -> Optional[Dict[str, float]]:
    """Return a camera focus point for an intent's focus pattern (or ``None``)."""
    safe_count = max(1, count)
    if pattern == "split":
        return {"x": 0.30 if index % 2 == 0 else 0.70, "y": 0.45}
    if pattern == "descend":
        frac = index / max(1, safe_count - 1) if safe_count > 1 else 0.0
        return {"x": 0.50, "y": round(0.28 + 0.44 * frac, 3)}
    if pattern == "center":
        return {"x": 0.50, "y": 0.42}
    return None


def tone_palette(base_palette: Sequence[str], tone: Dict[str, Any]) -> List[str]:
    """Apply tone cues (brightness / accent) to a 5-stop palette.

    ``base_palette`` is ``[background, surface, primary, secondary, accent]``.
    Only brightness and the accent stop are overridden; the domain's own primary
    and secondary accents are preserved so the topic identity still shows.
    """
    palette = list(base_palette)[:5]
    while len(palette) < 5:
        palette.append("#38BDF8")
    brightness = (tone or {}).get("brightness")
    if brightness == "light":
        palette[0], palette[1] = _LIGHT_PALETTE_BG, _LIGHT_PALETTE_SURFACE
    elif brightness == "dark":
        palette[0], palette[1] = _DARK_PALETTE_BG, _DARK_PALETTE_SURFACE
    accent = (tone or {}).get("accent")
    if accent:
        palette[4] = accent
    return palette
