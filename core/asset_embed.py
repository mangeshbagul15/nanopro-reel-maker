"""Vector-space (embedding) search over the asset manifest.

The old selector ranked a candidate only when a topic word *exactly* equalled a
``semantic_tags`` entry.  This module replaces that with the retrieval idea the
big creative tools use — *embed every asset, embed the topic, keep the nearest
neighbours* — so "kafka" can match an asset tagged ``stream`` / ``broker`` and
"streaming" can match ``stream`` (fuzzy, weighted, cosine similarity).

Implementation notes
--------------------
* Dependency-free: hashed word + bigram + character n-gram features (the
  "hashing trick") build fixed-size vectors with ``numpy`` only.
* Deterministic: features are hashed with ``zlib.crc32`` (stable across runs and
  platforms), so the same query always yields the same ranking.
* Stateless on disk: the index is built once per process from the manifest and
  cached, so it can never drift from ``assets/manifest.json``.

Nothing here knows about the manifest layout; the caller passes ``(asset_id,
text)`` pairs, which keeps this module free of import cycles with
``core.asset_selector``.
"""
from __future__ import annotations

import re
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np

DIM = 512  # hashed feature space; keeps the 100k+ asset index small in RAM.


def asset_text(asset: Dict[str, Any]) -> str:
    """The text an asset is embedded from: name + intent + role + tags."""
    stem = Path(str(asset.get("path", ""))).stem.replace("_", " ").replace("-", " ")
    tags = " ".join(str(t) for t in (asset.get("semantic_tags") or []))
    intent = str(asset.get("intent") or "")
    role = str(asset.get("role") or "")
    return f"{stem} {intent} {role} {tags}".strip()


@lru_cache(maxsize=131072)
def _token_grams(tok: str) -> Tuple[str, ...]:
    """Character 3/4-grams of one padded token (memoised: tokens recur a lot)."""
    padded = f"^{tok}$"
    out: List[str] = []
    for n in (3, 4):
        if len(padded) >= n:
            out += [f"{n}#{padded[i:i + n]}" for i in range(len(padded) - n + 1)]
    return tuple(out)


def _features(text: str) -> List[str]:
    """Word unigrams + bigrams + per-word character n-grams (3 and 4)."""
    tokens = re.findall(r"[a-z0-9]+", str(text).lower())
    feats: List[str] = list(tokens)
    feats += [f"{a}~{b}" for a, b in zip(tokens, tokens[1:])]
    for tok in tokens:
        feats += _token_grams(tok)
    return feats


@lru_cache(maxsize=262144)
def _bucket(feat: str) -> tuple[int, float]:
    """Map a feature to a signed bucket (signed hashing keeps the vector unbiased).

    Memoised: the same token/gram appears in thousands of assets, so the
    crc32 + encode work is done once per *unique* feature instead of per
    occurrence (this is what makes the 100k+ asset index build fast).
    """
    h = zlib.crc32(feat.encode("utf-8"))
    return h % DIM, (1.0 if (h & 0x80000000) else -1.0)


def _tf_vector(text: str, idf: np.ndarray) -> np.ndarray:
    """L2-normalised, idf-weighted hashed bag-of-features for one text."""
    vec = np.zeros(DIM, dtype=np.float32)
    for feat in _features(text):
        b, sign = _bucket(feat)
        vec[b] += sign
    vec *= idf
    norm = float(np.linalg.norm(vec))
    if norm > 0.0:
        vec /= norm
    return vec


class AssetEmbedder:
    """Cosine similarity search over a fixed set of ``(asset_id, text)`` items."""

    def __init__(self, items: Sequence[tuple[str, str]]):
        ids: List[str] = []
        rows: List[tuple[str, str]] = []
        for aid, text in items:
            if aid is None:
                continue
            ids.append(str(aid))
            rows.append((str(aid), text))
        self.ids = ids
        self.row = {aid: r for r, aid in enumerate(ids)}

        # Pass 1: term frequency per asset + document frequency per bucket.
        doc_tf: List[Dict[int, float]] = []
        df = np.zeros(DIM, dtype=np.float32)
        for _aid, text in rows:
            tf: Dict[int, float] = {}
            for feat in _features(text):
                b, sign = _bucket(feat)
                tf[b] = tf.get(b, 0.0) + sign
            doc_tf.append(tf)
            for b in tf:
                df[b] += 1.0

        n = max(1, len(rows))
        self.idf = (np.log((1.0 + n) / (1.0 + df)) + 1.0).astype(np.float32)

        # Pass 2: weight by idf and L2-normalise every row.
        mat = np.zeros((len(rows), DIM), dtype=np.float32)
        for r, tf in enumerate(doc_tf):
            for b, value in tf.items():
                mat[r, b] = value * self.idf[b]
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        self.mat = mat / norms
        # Per-instance query-vector cache: the selector re-ranks several scene
        # slots against the same topic query, so embedding the query once avoids
        # re-hashing it for every slot. Bounded so a long-lived process can't grow.
        self._qcache: Dict[str, np.ndarray] = {}

    def similarities(self, query: str, asset_ids: Sequence[str]) -> Dict[str, float]:
        """Cosine similarity of ``query`` to each requested asset id."""
        q_text = str(query).strip()
        rows = [self.row[str(a)] for a in asset_ids if a is not None and str(a) in self.row]
        if not rows or not q_text:
            return {}
        q = self._qcache.get(q_text)
        if q is None:
            q = _tf_vector(q_text, self.idf)
            if len(self._qcache) >= 64:
                self._qcache.clear()
            self._qcache[q_text] = q
        scores = self.mat[rows] @ q
        return {self.ids[r]: float(scores[k]) for k, r in enumerate(rows)}
