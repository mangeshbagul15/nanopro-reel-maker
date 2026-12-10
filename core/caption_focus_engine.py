"""
Shared Hinglish / Tech Keyword-Anchor Caption Engine
===================================================
Replaces crowded full-sentence bottom teleprompter captions with crisp, creator-grade
visual keyword focus (no full sentences duplicated under dialogue cards):
- `tech_keyword_anchor` (Default / Option B): Speaker-tinted pill flashing 1-3 key
  technical words only (skips generic Hinglish fillers).
- `beat_word_pulse` (Option A): Only the 1-2 currently spoken words, borderless.
- `vox_keyword_pair` (Option E): Subtle context tag above 1 highlighted technical anchor.
- Preserves legacy `karaoke_pop`, `clean_minimal`, `static_bottom`, `off`.
"""

from __future__ import annotations

import html
import re
from typing import List, Tuple

DEFAULT_CAPTION_STYLE = "tech_keyword_anchor"

CAPTION_STYLE_OPTIONS: List[Tuple[str, str]] = [
    ("tech_keyword_anchor", "🎯 Tech-Keyword Anchor Pill (Default)"),
    ("beat_word_pulse", "⚡ 1-2 Word Beat Pulse (Ultra Clean)"),
    ("vox_keyword_pair", "✨ Vox 2-Tier Keyword Pair"),
    ("karaoke_pop", "🔤 Full-Line Word Highlight"),
    ("clean_minimal", "🧼 Clean Minimal Highlight"),
    ("static_bottom", "🅰️ Calm Static Line"),
    ("off", "🚫 Off (No Subtitles)"),
]

_HINGLISH_STOPWORDS = {
    # Hindi / Hinglish conversational connectors & fillers
    "hai", "hain", "ho", "hota", "hoti", "hote", "hua", "hui", "huye", "tha", "thi", "the",
    "ka", "ki", "ke", "ko", "se", "me", "mein", "par", "pe", "per", "ne", "bhi", "toh", "to",
    "hi", "ek", "yeh", "ye", "woh", "wo", "aur", "ya", "kya", "kyun", "kyunki", "jab", "tab",
    "agar", "lekin", "magar", "phir", "fir", "ab", "abhi", "bas", "bahut", "bohot", "sab",
    "koi", "kuch", "aise", "waise", "jaise", "dekho", "samjho", "socho", "batao", "suno",
    "accha", "bilkul", "haan", "nahi", "na", "lagane", "karne", "karke", "kara", "karti",
    "karte", "karo", "karna", "karoge", "karega", "karein", "hoga", "hogi", "honge",
    "jaata", "jaati", "jaate", "jata", "jati", "jate", "rahta", "rehta", "rehti", "rahe",
    "rahein", "aata", "aati", "aate", "deta", "deti", "dete", "wale", "wala", "wali",
    "lagaya", "lagayi", "lagao", "laga", "udd", "taaki", "taki", "sakta", "sakti", "sakte",
    "chahiye", "iski", "iske", "iska", "unki", "unke", "uska", "uske", "apne", "apni",
    "hum", "aap", "tum", "yahan", "wahan", "kahan", "baad", "pehle", "sirf", "mat",
    "matlab", "yaani", "yani", "waqt", "time", "baat", "tarah", "liye", "saath", "bina",
    "andar", "bahar",
    # Common English glue words
    "is", "are", "was", "were", "am", "be", "been", "being", "a", "an", "of", "in", "on",
    "at", "for", "from", "with", "by", "as", "that", "this", "these", "those", "it", "its",
    "we", "you", "your", "our", "they", "their", "can", "could", "will", "would", "should",
    "do", "does", "did", "have", "has", "had", "if", "else", "then", "so", "but", "and",
    "or", "not", "all", "any", "some", "very", "just", "here", "there", "when", "where",
    "why", "how", "what", "which", "who",
}

CAPTION_FOCUS_CSS = """
.hl-pill{display:inline-flex;align-items:center;gap:10px;padding:7px 22px;border-radius:999px;font-size:32px;font-weight:400;letter-spacing:.25px;box-shadow:inset 0 1px 0 rgba(255,255,255,0.12)}
.hl-pill.hl-i{background:rgba(32,96,154,0.28);border:1px solid rgba(92,168,224,0.52);color:#DCEEFF}
.hl-pill.hl-c{background:rgba(24,112,86,0.28);border:1px solid rgba(74,182,142,0.52);color:#D6FAEA}
.hl-dot{width:10px;height:10px;border-radius:50%;background:currentColor;flex-shrink:0}
.bp-wrap{display:inline-flex;align-items:baseline;gap:12px;letter-spacing:.35px}
.bp-dim{font-size:38px;color:#DCE4F0;font-weight:400}
.bp-act{font-size:41px;color:#F2C864;font-weight:400;text-shadow:0 2px 12px rgba(242,200,100,0.28)}
.bp-act.hl-i{color:#8ACBF5;text-shadow:0 2px 12px rgba(92,168,224,0.26)}
.vx-box{display:inline-flex;flex-direction:column;align-items:center;gap:2px}
.vx-top{font-size:17px;letter-spacing:1.3px;text-transform:uppercase;color:#82BFA6;font-weight:400}
.vx-top.hl-i{color:#8EC4E8}
.vx-main{font-size:37px;color:#EDF2F8;letter-spacing:.35px;font-weight:400;line-height:1.15}
.vx-focus{color:#F2C864;font-weight:400}
"""


def _clean_tok(raw: str) -> str:
    return re.sub(r"^[^A-Za-z0-9_%\-]+|[^A-Za-z0-9_%\-]+$", "", str(raw or "").strip())


def _is_signal_token(raw: str) -> bool:
    clean = _clean_tok(raw)
    if not clean:
        return False
    # Preserve ALL-CAPS technical/SQL keywords (WHERE, ON, IN, AS, JOIN, NULL, S3, DB)
    if clean.isupper() and len(clean) >= 2:
        return True
    if re.search(r"[0-9_%+\-/>=]", clean):
        return True
    low = clean.lower()
    if low in _HINGLISH_STOPWORDS:
        return False
    return len(clean) >= 3


def extract_keyword_spans(nar_words: List[str]) -> List[Tuple[int, int, str, str]]:
    """
    Returns ordered keyword anchor spans `[(start_idx, end_idx, phrase, focus_word), ...]`
    across `nar_words` so bottom captions show concise technical anchors instead of full lines.
    """
    n = len(nar_words)
    if n == 0:
        return []

    sig_indices = [i for i, w in enumerate(nar_words) if _is_signal_token(w)]
    spans: List[Tuple[int, int, str, str]] = []

    if not sig_indices:
        # Fallback: crisp 2-word chunks
        for i in range(0, n, 2):
            seg = nar_words[i : i + 2]
            txt = " ".join(_clean_tok(x) or x for x in seg).strip()
            spans.append((i, min(n - 1, i + len(seg) - 1), txt, _clean_tok(seg[-1]) or seg[-1]))
        return spans

    # Group consecutive or near-adjacent (<=1 filler gap if total <= 22 chars) signal words into 1-3 word anchors
    k = 0
    while k < len(sig_indices):
        st = sig_indices[k]
        en = st
        phrase_words = [_clean_tok(nar_words[st]) or nar_words[st]]
        k += 1
        while k < len(sig_indices) and len(phrase_words) < 3:
            nxt = sig_indices[k]
            # Merge direct neighbors, or single bridging word like "in/vs/to" when compact
            if nxt == en + 1:
                cand = _clean_tok(nar_words[nxt]) or nar_words[nxt]
                if len(" ".join(phrase_words + [cand])) <= 24:
                    phrase_words.append(cand)
                    en = nxt
                    k += 1
                    continue
            elif nxt == en + 2 and len(phrase_words) == 1:
                mid = _clean_tok(nar_words[en + 1]) or nar_words[en + 1]
                cand = _clean_tok(nar_words[nxt]) or nar_words[nxt]
                if mid.lower() in {"mein", "in", "vs", "to", "for", "on", "of", "ka", "ki", "ke"} and len(" ".join([phrase_words[0], mid, cand])) <= 24:
                    phrase_words.extend([mid, cand])
                    en = nxt
                    k += 1
                    continue
            break

        # Pick strongest word inside phrase_words as visual focus token
        focus = max(
            phrase_words,
            key=lambda tok: (1 if tok.isupper() else 0, 1 if re.search(r"[0-9_%]", tok) else 0, len(tok)),
        )
        spans.append((st, en, " ".join(phrase_words), focus))

    return spans


def select_active_anchor(nar_words: List[str], hi: int) -> Tuple[int, str, str]:
    """Maps current narration word index `hi` -> `(span_idx, anchor_phrase, focus_word)`."""
    spans = extract_keyword_spans(nar_words)
    if not spans:
        return (0, "", "")
    for idx, (st, en, phrase, focus) in enumerate(spans):
        if hi <= en:
            return (idx, phrase, focus)
    return (len(spans) - 1, spans[-1][2], spans[-1][3])


def build_caption_html(
    nar_words: List[str],
    hi: int,
    caption_style: str = DEFAULT_CAPTION_STYLE,
    speaker_role: str = "candidate",
    context_label: str = "",
) -> Tuple[str, str]:
    """
    Formats synchronized bottom caption HTML `(kara_html, cache_word_key)` across all
    highlight-only and legacy caption styles.
    """
    if not nar_words:
        return ("", "STATIC")

    c_style = str(caption_style or DEFAULT_CAPTION_STYLE).lower().strip()
    if c_style == "off":
        return ("", "STATIC")

    hi = min(len(nar_words) - 1, max(0, int(hi)))
    spk = "i" if str(speaker_role or "").lower().startswith("int") else "c"
    _esc = html.escape

    if c_style == "tech_keyword_anchor":
        a_idx, phrase, _ = select_active_anchor(nar_words, hi)
        if not phrase:
            return ("", "STATIC")
        return (
            f'<span class="hl-pill hl-{spk}"><span class="hl-dot"></span><span>{_esc(phrase)}</span></span>',
            f"B:{spk}:{a_idx}",
        )

    if c_style == "beat_word_pulse":
        cur_w = nar_words[hi]
        # Give long technical words their own clean frame; otherwise tight 2-word spoken beat
        if len(_clean_tok(cur_w)) >= 9:
            chunk = [cur_w]
            start_i = hi
        else:
            start_i = (hi // 2) * 2
            chunk = nar_words[start_i : start_i + 2]
        inner = " ".join(
            f'<span class="bp-act hl-{spk}">{_esc(wd)}</span>'
            if (start_i + k == hi)
            else f'<span class="bp-dim">{_esc(wd)}</span>'
            for k, wd in enumerate(chunk)
        )
        return (f'<span class="bp-wrap">{inner}</span>', f"P:{spk}:{start_i}:{hi}")

    if c_style == "vox_keyword_pair":
        a_idx, phrase, focus = select_active_anchor(nar_words, hi)
        if not phrase:
            return ("", "STATIC")
        clean_ctx = re.sub(r"^\d+\.\s*", "", str(context_label or "").strip())
        top_lbl = clean_ctx[:26] if clean_ctx else ("INTERVIEW TRAP" if spk == "i" else "KEY TAKEAWAY")
        parts = phrase.split()
        main_html = " ".join(
            f'<span class="vx-focus">{_esc(tok)}</span>' if tok == focus else _esc(tok)
            for tok in parts
        )
        return (
            f'<div class="vx-box"><span class="vx-top hl-{spk}">{_esc(top_lbl)}</span>'
            f'<span class="vx-main">{main_html}</span></div>',
            f"V:{spk}:{a_idx}:{top_lbl}",
        )

    if c_style == "static_bottom":
        start_i = (hi // 11) * 11
        chunk = nar_words[start_i : start_i + 11]
        return (" ".join(_esc(wd) for wd in chunk), f"S:{start_i}")

    if c_style == "clean_minimal":
        start_i = (hi // 7) * 7
        chunk = nar_words[start_i : start_i + 7]
        return (
            " ".join(
                (f'<span class="khi-min">{_esc(wd)}</span>' if start_i + k == hi else _esc(wd))
                for k, wd in enumerate(chunk)
            ),
            f"M:{start_i}:{hi}",
        )

    # Legacy karaoke_pop: 6-word open single line
    start_i = (hi // 6) * 6
    chunk = nar_words[start_i : start_i + 6]
    return (
        " ".join(
            (f'<span class="khi">{_esc(wd)}</span>' if start_i + k == hi else _esc(wd))
            for k, wd in enumerate(chunk)
        ),
        f"K:{start_i}:{hi}",
    )
