#!/usr/bin/env python3
"""Safely remove exact duplicate assets without touching runtime references.

The default is a dry run. ``--apply`` deletes only duplicate files that are
not referenced by repository text/JSON and are outside NanoPro canonical dirs.
A report is always written so mirrored/shared assets remain auditable.
"""
from __future__ import annotations
import argparse, hashlib, json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROTECTED_PARTS = {
    "assets/data-engineer-assets",
    "assets/infographics",
    "hero_card_plugins",
    "assets/data-engineer-assets/manifest.json",
    "assets/manifest.json",
}
TEXT_SUFFIXES = {".py", ".json", ".md", ".txt", ".yaml", ".yml", ".toml", ".html", ".css", ".js", ".ts", ".csv"}
ASSET_SUFFIXES = {".svg", ".json", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".wav", ".mp3", ".ogg", ".html", ".obj", ".glb", ".gltf", ".fbx"}

def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()

def digest(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def referenced_paths(files: list[Path]) -> set[str]:
    """Build one bounded corpus, then test only duplicate candidates against it."""
    corpus_parts: list[str] = []
    try:
        tracked = os.popen("git ls-files -z").read().split("\x00")
    except OSError:
        tracked = []
    seen: set[str] = set()
    for raw in tracked:
        if not raw or raw in seen:
            continue
        seen.add(raw)
        p = ROOT / raw
        if p.suffix.lower() not in TEXT_SUFFIXES or not p.is_file():
            continue
        try:
            if p.stat().st_size <= 8_000_000:
                corpus_parts.append(p.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            continue
    corpus = "\n".join(corpus_parts)
    refs: set[str] = set()
    for candidate in files:
        r = rel(candidate)
        if r in corpus or r.replace("assets/", "") in corpus:
            refs.add(r)
    return refs

def canonical_key(p: Path, refs: set[str]) -> tuple[int, int, str]:
    r = rel(p)
    protected = any(r == x or r.startswith(x + "/") for x in PROTECTED_PARTS)
    native = r.startswith("assets/data-engineer-assets/") or r.startswith("core/")
    return (0 if r in refs else 1, 0 if protected else (1 if native else 2), len(r), r)

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--report", default="artifacts/duplicate_cleanup_report.json")
    args = ap.parse_args()
    tracked_paths = os.popen("git ls-files -z").read().split("\x00")
    files = [
        ROOT / raw for raw in tracked_paths
        if raw and (ROOT / raw).is_file() and (ROOT / raw).suffix.lower() in ASSET_SUFFIXES
    ]
    by_size: dict[int, list[Path]] = {}
    for p in files:
        try:
            size = p.stat().st_size
            if size:
                by_size.setdefault(size, []).append(p)
        except OSError:
            pass
    candidate_files = [p for members in by_size.values() if len(members) > 1 for p in members]
    groups: dict[str, list[Path]] = {}
    for p in candidate_files:
        try:
            groups.setdefault(digest(p), []).append(p)
        except OSError:
            pass
    duplicate_members = [p for members in groups.values() if len(members) > 1 for p in members]
    refs = referenced_paths(duplicate_members)
    removable: list[Path] = []
    report_groups = []
    for sha, members in groups.items():
        if len(members) < 2:
            continue
        ordered = sorted(members, key=lambda p: canonical_key(p, refs))
        canonical = ordered[0]
        duplicates = []
        for p in ordered[1:]:
            r = rel(p)
            protected = any(r == x or r.startswith(x + "/") for x in PROTECTED_PARTS)
            if r not in refs and not protected:
                removable.append(p)
                duplicates.append({"path": r, "action": "delete"})
            else:
                duplicates.append({"path": r, "action": "keep_referenced_or_protected"})
        report_groups.append({"sha256": sha, "canonical": rel(canonical), "members": [rel(x) for x in ordered], "duplicates": duplicates})
    if args.apply:
        for p in removable:
            p.unlink(missing_ok=True)
    out = ROOT / args.report
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"dry_run": not args.apply, "duplicate_groups": len(report_groups), "removable_count": len(removable), "removed_count": len(removable) if args.apply else 0, "groups": report_groups}
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("dry_run", "duplicate_groups", "removable_count", "removed_count")}))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
