"""Pure helpers for the New NanoPro flow.

These helpers deliberately avoid API calls and shared Classic Studio behavior.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

from core.reference_locked import fixed_etl_scenes


def new_export_quality_options(options: Iterable[Tuple[str, str]], profiles: Mapping[str, Mapping[str, Any]]) -> List[Tuple[str, str]]:
    """Return concise New-only quality labels, keeping one option per resolution/FPS pair."""
    result: List[Tuple[str, str]] = []
    seen = set()
    for key, _ in options:
        profile = profiles.get(key, {})
        pair = (round(float(profile.get("res_scale", 1.0)), 3), int(profile.get("fps") or 0))
        if key == "auto_hardware":
            label = "Auto (RTX 1080p 60fps / Cloud 30fps) [Recommended]"
        else:
            resolution = "4K" if pair[0] >= 2 else "1080p"
            label = f"{resolution} · {pair[1]} FPS"
        if pair in seen:
            continue
        seen.add(pair)
        result.append((key, label))
    return result


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def rebuild_audio_timeline(scenes: Sequence[Mapping[str, Any]], audio_duration_sec: float) -> List[Dict[str, Any]]:
    """Build sequential scene bounds from measured per-scene durations and actual total audio."""
    out: List[Dict[str, Any]] = []
    total = max(0.0, _num(audio_duration_sec))
    cursor = 0.0
    for idx, scene in enumerate(scenes):
        copy = dict(scene)
        measured = max(0.05, _num(scene.get("audio_duration_sec"), _num(scene.get("duration"), 1.5)))
        remaining = max(0.05, total - cursor) if total > 0 else measured
        duration = remaining if idx == len(scenes) - 1 and total > 0 else min(measured, remaining) if total > 0 else measured
        start = cursor
        end = start + max(0.05, duration)
        copy.update({"start_time": round(start, 6), "end_time": round(end, 6), "duration": round(end - start, 6), "audio_duration_sec": round(end - start, 6)})
        out.append(copy)
        cursor = end
    if out and total > 0:
        out[-1]["end_time"] = round(total, 6)
        out[-1]["duration"] = round(max(0.05, total - out[-1]["start_time"]), 6)
        out[-1]["audio_duration_sec"] = out[-1]["duration"]
    return out


def normalize_word_timestamps(words: Sequence[Mapping[str, Any]], scenes: Sequence[Mapping[str, Any]], epsilon: float = 0.001) -> List[Dict[str, Any]]:
    """Clamp words to scene bounds and ensure every word starts after the prior word ends."""
    bounds = [(int(s.get("scene_id", i + 1)), _num(s.get("start_time")), _num(s.get("end_time"))) for i, s in enumerate(scenes)]
    out: List[Dict[str, Any]] = []
    previous_end = 0.0
    for raw in words:
        word = dict(raw)
        original_start = _num(word.get("start"))
        match = next(((sid, lo, hi) for sid, lo, hi in bounds if lo - epsilon <= original_start <= hi + epsilon), None)
        scene_id, start, end = match if match else ((bounds[0] if bounds else (None, 0.0, max(original_start + 0.01, _num(word.get("end"))))) if bounds else (None, 0.0, max(original_start + 0.01, _num(word.get("end")))))
        raw_end = max(original_start + epsilon, _num(word.get("end"), original_start + epsilon))
        new_start = max(start, previous_end + epsilon, original_start)
        new_start = min(new_start, max(start, end - epsilon))
        new_end = min(end, max(new_start + epsilon, raw_end))
        if new_end > end:
            new_end = end
            new_start = max(start, new_end - epsilon)
        word.update({"start": round(new_start, 6), "end": round(new_end, 6)})
        if scene_id is not None:
            word["scene_id"] = scene_id
        out.append(word)
        previous_end = new_end
    return out


def dynamic_flow_labels(scene: Mapping[str, Any]) -> List[str]:
    """Extract concise edge labels from the scene's actual visual/data payload."""
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    labels: List[str] = []
    for key in ("nodes", "steps", "bars", "items", "bullets", "points", "columns"):
        values = data.get(key)
        if isinstance(values, list):
            for value in values:
                item = value if isinstance(value, Mapping) else {"label": value}
                text = item.get("label") or item.get("title") or item.get("name") or item.get("display") or item.get("text")
                if text:
                    labels.append(str(text).strip())
    edges = data.get("edges")
    if isinstance(edges, list):
        for edge in edges:
            if isinstance(edge, Mapping):
                text = edge.get("label") or edge.get("name") or edge.get("text")
                if text:
                    labels.append(str(text).strip())
    return list(dict.fromkeys(x for x in labels if x))[:12]


def topic_preview_labels(topic: str) -> List[str]:
    """Return short, deterministic labels for the pre-generation 9:16 preview.

    This is intentionally a lightweight presentation helper: it never calls an API,
    invents a fixed visual preset, or constrains the eventual generated scene count.
    """
    text = " ".join(str(topic or "").split())
    if not text:
        return ["Input", "Process", "Output", "Signal"]
    words = [word.strip(".,:;!?()[]{}\"'") for word in text.split()]
    words = [word for word in words if word]
    anchor = " ".join(words[:2]).title() or "Topic"
    keywords = {
        "kafka": ["Producer", "Queue", "Consumer", "Monitor"],
        "python": ["Input", "Logic", "Data", "Result"],
        "sql": ["Query", "Join", "Rows", "Result"],
        "api": ["Request", "Route", "Service", "Response"],
        "architecture": ["Client", "Service", "Data", "Scale"],
        "security": ["Threat", "Policy", "Control", "Audit"],
    }
    lowered = text.lower()
    for key, labels in keywords.items():
        if key in lowered:
            return labels
    return [anchor, "Context", "Flow", "Takeaway"]


def preview_status(topic: str) -> str:
    """Describe the static preview state without implying generation has started."""
    return "Topic matched" if str(topic or "").strip() else "Ready for topic"


def variation_seed(scene: Mapping[str, Any], scene_index: int, base_seed: str = "") -> int:
    """Derive a different stable seed for each scene from its actual content."""
    payload = {"base": base_seed, "index": scene_index, "id": scene.get("scene_id"), "type": scene.get("visual_type"), "data": scene.get("visual_data")}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    return int(digest[:8], 16)


def risk_alerts(scene: Mapping[str, Any]) -> List[str]:
    """Return only actionable risks; normal metadata never becomes an alert."""
    alerts: List[str] = []
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    if scene.get("risk_alert"):
        alerts.append(str(scene["risk_alert"]))
    if data.get("risk_alert"):
        alerts.append(str(data["risk_alert"]))
    if len(dynamic_flow_labels(scene)) > 10:
        alerts.append("Many flow labels may require compact wrapping")
    return list(dict.fromkeys(alerts))


def enrich_scene_metadata(scene: Mapping[str, Any], scene_index: int, base_seed: str = "") -> Dict[str, Any]:
    """Attach neutral continuous-canvas, camera, flow, seed, and risk metadata."""
    copy = dict(scene)
    data = copy.get("visual_data") if isinstance(copy.get("visual_data"), Mapping) else {}
    focus = data.get("focus_coordinates") or copy.get("focus_coordinates") or {"x": 0.5, "y": 0.5}
    copy["canvas_metadata"] = {"format_ratio": "9:16", "layout": data.get("layout") or copy.get("layout") or "auto", "focus_coordinates": focus}
    copy["focus_coordinates"] = focus
    copy["zoom_direction"] = copy.get("zoom_direction") or ("in" if scene_index % 2 else "out")
    copy["zoom_start"] = _num(copy.get("zoom_start"), 1.0)
    copy["zoom_end"] = _num(copy.get("zoom_end"), 1.08 if copy["zoom_direction"] == "in" else 0.94)
    copy["variation_seed"] = variation_seed(copy, scene_index, base_seed)
    copy["edge_labels"] = dynamic_flow_labels(copy)
    copy["risk_alerts"] = risk_alerts(copy)
    return copy


def sync_status(words: Sequence[Mapping[str, Any]], scenes: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Produce the compact UI sync summary."""
    non_overlapping = all(_num(b.get("start")) >= _num(a.get("end")) for a, b in zip(words, words[1:]))
    return {"audio_measured": bool(scenes and all(_num(s.get("audio_duration_sec")) > 0 for s in scenes)), "timestamps_non_overlapping": non_overlapping, "risk_alerts": sum((list(s.get("risk_alerts") or []) for s in scenes), [])}


# New NanoPro strict isolation -------------------------------------------------
# This pipeline intentionally does not import core.director, semantic_router,
# studio_v* engines, specialist catalogs, or Classic Studio fallbacks.
NEW_ENGINE_STYLE = "auto_topic_matched"
LEGACY_MARKERS = (
    "classic nanopro", "1,221", "1221", "specialist mode", "specialist_modes",
    "studio v", "studio_v", "lofi_cyber", "hologram", "v41_", "v40_",
    "option 1", "option1", "all_in_one_tech_canvas",
)


def _topic_terms(topic: str) -> List[str]:
    raw = " ".join(str(topic or "").split())
    terms = []
    for token in raw.replace("/", " ").replace("-", " ").split():
        cleaned = "".join(ch for ch in token if ch.isalnum() or ch in "+.#_")
        if len(cleaned) >= 3 and cleaned.lower() not in {"the", "and", "for", "with", "from", "how", "what", "into"}:
            if cleaned.lower() not in {x.lower() for x in terms}:
                terms.append(cleaned)
    return terms or ["your topic"]


def _semantic_topic_blocks(topic: str) -> List[tuple[str, str, str]]:
    """Return meaningful visual blocks for common ETL/database requirement topics."""
    lowered = str(topic or "").lower()
    if "requirement" in lowered and any(k in lowered for k in ("etl", "database", "schema", "data")):
        return [
            ("Requirement Change", "Business Request", "New Scope"),
            ("Impact Analysis", "Schema", "Downstream Jobs"),
            ("Field Mapping", "Source Field", "Target Field"),
            ("Test Cases", "QA Checks", "Expected Result"),
            ("Release Decision", "Current Release", "Next Iteration"),
            ("Approval", "Sign-off", "Documentation"),
        ]
    return []


def _is_cicd_topic(topic: str) -> bool:
    lowered = str(topic or "").lower().replace("–", "-")
    return any(term in lowered for term in ("ci/cd", "cicd", "git push", "pytest", "sqlfluff", "schema drift", "airflow", "dbt", "production warehouse", "staging"))


def _cicd_scenes(topic: str, voice: str) -> List[Dict[str, Any]]:
    """Dedicated content-only CI/CD reel; no legacy diagrams or presenters."""
    specs = [
        ("CI/CD DATA PIPELINE", "Git Commit → Automated Tests → Staging → Production Warehouse", "git commit", "GIT COMMIT", "PUSH → TEST → DEPLOY", "CI/CD overview", "Data Engineering CI/CD Git Commit से शुरू होकर Staging और Production Warehouse तक जाता है।"),
        ("CI CHECKS", "pytest · sqlfluff · schema validation", "automated tests", "PYTEST + SQLFLUFF", "PASSED", "SCHEMA VALIDATION", "CI में pytest, sqlfluff और schema validation contract को verify करते हैं।"),
        ("CD DEPLOYMENT", "Airflow → dbt → Staging → Production Warehouse", "deployment", "AIRFLOW + DBT", "STAGING → PROD WAREHOUSE", "CONTROLLED RELEASE", "Checks pass होने पर Airflow और dbt staging से Production Warehouse तक deploy करते हैं।"),
        ("SCHEMA DRIFT TRAP", "Contract changed · downstream risk", "schema drift", "SCHEMA DRIFT", "TRAP", "SCHEMA CHECK", "Schema drift में column बदलता है और downstream jobs fail हो सकती हैं। Schema check को gate बनाइए।"),
        ("SHIP WITH CONFIDENCE", "Pipeline passed · save this workflow", "final status", "PIPELINE PASSED", "SAVE + FOLLOW", "PRO TIP", "Pipeline green है: tests passed, schema checked, warehouse updated. हा workflow save करा आणि follow करा।"),
    ]
    scenes = []
    for idx, (title, subtitle, profile, left, mid, right, narration) in enumerate(specs, 1):
        scenes.append({
            "scene_id": idx, "role": "hook" if idx == 1 else ("summary" if idx == 5 else "content"),
            "visual_type": "cicd_layered_scene", "routed_engine": "Auto (Topic-Matched)", "scene_tone": "dark_cicd_content_only",
            "narration": narration, "narration_hinglish": narration, "duration": 7.0, "audio_duration_sec": 0.0,
            "focus_coordinates": {"x": 0.5, "y": 0.45}, "zoom_direction": "in" if idx % 2 else "out", "zoom_start": 1.0, "zoom_end": 1.04,
            "visual_data": {
                "layout": "cicd_dark_layers", "topic": topic, "title": title, "subtitle": subtitle,
                "nodes": [{"label": x} for x in (left, mid, right)], "blocks": [{"label": x, "text": x} for x in (left, mid, right)],
                "motion_profile": profile, "layer_2_diagram": subtitle, "layer_3_motion_asset": "cyan-violet arrows, packets, scanner, sparks",
                "layer_4_callout": right, "layer_5_caption_focus": title, "code_line": "git push  ->  test  ->  deploy",
                "style_key": "cicd_dark_layers", "topic_family": "data_engineering_cicd", "kicker": "DATA ENGINEERING · CI/CD",
                "left_label": left, "mid_label": mid, "right_label": right, "fault_label": right,
            }, "risk_alerts": ["Schema contract gate required"] if idx == 4 else [],
        })
    if str(voice or "").lower().startswith(("hi-", "hindi")):
        for scene in scenes:
            scene["narration_hinglish"] = scene["narration"]
    return scenes


def _topic_risk(topic: str, terms: Sequence[str]) -> str:
    lowered = str(topic or "").lower()
    risk_words = ("failure", "fail", "risk", "pitfall", "bottleneck", "latency", "timeout", "duplicate", "loss", "security", "incident", "outage")
    found = next((word for word in risk_words if word in lowered), "")
    return f"Check {found} before production rollout" if found else ""


def _apply_voice_language(scenes: List[Dict[str, Any]], topic: str, voice: str) -> List[Dict[str, Any]]:
    """Create natural language narration instead of merely changing the TTS voice.

    Edge-TTS does not translate English text when a Hindi voice is selected.  The
    New NanoPro planner therefore emits a compact Hindi/Hinglish technical script
    for Hindi voices while retaining product names, SQL keywords and data terms.
    """
    if not str(voice or "").lower().startswith(("hi-", "hindi")):
        return scenes
    topic_short = " ".join(str(topic).split())[:110]
    for idx, scene in enumerate(scenes):
        data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
        blocks = [str((b.get("label") if isinstance(b, dict) else b) or "") for b in (data.get("blocks") or [])]
        blocks = [x for x in blocks if x]
        lead = blocks[0] if blocks else str(data.get("title") or "data flow")
        secondary = blocks[1] if len(blocks) > 1 else "next step"
        stage_map = {"hook": "शुरुआत", "content": "मुख्य भाग", "summary": "निष्कर्ष"}
        stage = stage_map.get(str(scene.get("role") or "content"), "प्रक्रिया")
        opening = f"आज का topic है {topic_short}. " if idx == 0 else ""
        scene["narration"] = (
            f"{opening}{stage} में {lead} से डेटा फ्लो शुरू होता है। "
            f"फिर {secondary} के साथ रिकॉर्ड्स प्रोसेस होते हैं, वैलिडेशन होती है, और रिज़ल्ट सुरक्षित रूप से अगले स्टेप पर जाता है।"
        )
        scene["narration_hinglish"] = scene["narration"]
    return scenes


# --- Topic domain planner ----------------------------------------------------
# The New flow must produce a genuinely different reel for every topic. A topic
# is classified into a domain which selects a palette, a kicker and a rotating
# set of visual archetypes; scene text is built from the topic's own terms.
_TOPIC_STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "your", "how", "what", "a", "an",
    "of", "to", "in", "on", "using", "vs", "via", "guide", "tutorial", "basics",
    "beginner", "beginners", "explained", "introduction", "intro", "overview",
    "complete", "full", "step", "step-by-step", "concept", "concepts", "101",
}

_DOMAIN_PROFILES: Dict[str, Dict[str, Any]] = {
    "streaming": {
        "label": "Real-time Streaming", "kicker": "STREAMING · REAL-TIME FLOW",
        "palette": ["#04121E", "#0A2235", "#22D3EE", "#38BDF8", "#34D399"],
        "archetypes": ["pipeline", "timeline", "radar", "hub", "layers", "compare"],
        "stages": ["Producer", "Topic", "Partition", "Consumer", "Offset", "Lag", "Rebalance", "Sink"],
    },
    "databases": {
        "label": "Databases & SQL", "kicker": "DATABASE · QUERY ENGINE",
        "palette": ["#1A1206", "#2A1E0C", "#F59E0B", "#22D3EE", "#34D399"],
        "archetypes": ["compare", "layers", "pipeline", "radar", "timeline", "hub"],
        "stages": ["Query", "Index", "Scan", "Join", "Plan", "Cache", "Optimize", "Result"],
    },
    "data_engineering": {
        "label": "Data Engineering", "kicker": "DATA ENGINEERING · PIPELINE",
        "palette": ["#06140E", "#0C2419", "#34D399", "#22D3EE", "#A3E635"],
        "archetypes": ["pipeline", "layers", "timeline", "hub", "compare", "radar"],
        "stages": ["Extract", "Stage", "Transform", "Validate", "Load", "Warehouse", "Orchestrate", "Report"],
    },
    "ai_ml": {
        "label": "AI & Machine Learning", "kicker": "AI / ML · MODEL FLOW",
        "palette": ["#160A2A", "#241043", "#A855F7", "#EC4899", "#22D3EE"],
        "archetypes": ["hub", "radar", "layers", "pipeline", "compare", "timeline"],
        "stages": ["Dataset", "Embed", "Model", "Train", "Infer", "Evaluate", "Deploy", "Monitor"],
    },
    "security": {
        "label": "Security", "kicker": "SECURITY · TRUST FLOW",
        "palette": ["#0A0F14", "#13202B", "#34D399", "#F87171", "#38BDF8"],
        "archetypes": ["radar", "layers", "hub", "compare", "pipeline", "timeline"],
        "stages": ["Identity", "Policy", "Encrypt", "Verify", "Audit", "Threat", "Contain", "Report"],
    },
    "cloud_devops": {
        "label": "Cloud & DevOps", "kicker": "CLOUD · DEVOPS FLOW",
        "palette": ["#070B1E", "#121B38", "#6366F1", "#38BDF8", "#A855F7"],
        "archetypes": ["layers", "pipeline", "hub", "timeline", "compare", "radar"],
        "stages": ["Build", "Container", "Registry", "Deploy", "Scale", "Service", "Monitor", "Rollback"],
    },
    "web_api": {
        "label": "Web & API", "kicker": "WEB / API · REQUEST FLOW",
        "palette": ["#04121E", "#0A2740", "#38BDF8", "#2DD4BF", "#818CF8"],
        "archetypes": ["timeline", "pipeline", "hub", "compare", "layers", "radar"],
        "stages": ["Request", "Route", "Auth", "Service", "Cache", "Query", "Respond", "Log"],
    },
    "python": {
        "label": "Python", "kicker": "PYTHON · CODE FLOW",
        "palette": ["#0B1120", "#15203A", "#38BDF8", "#FBBF24", "#34D399"],
        "archetypes": ["compare", "pipeline", "timeline", "layers", "hub", "radar"],
        "stages": ["Parse", "Transform", "Compute", "Test", "Profile", "Optimize", "Package", "Run"],
    },
    "general": {
        "label": "Topic Flow", "kicker": "TOPIC · LIVE FLOW",
        "palette": ["#0A0E17", "#111827", "#38BDF8", "#A855F7", "#22D3EE"],
        "archetypes": ["pipeline", "hub", "timeline", "layers", "radar", "compare"],
        "stages": ["Input", "Process", "Transform", "Verify", "Store", "Serve", "Monitor", "Deliver"],
    },
}

_DOMAIN_KEYWORDS: List[tuple[str, tuple[str, ...]]] = [
    ("streaming", ("kafka", "stream", "streaming", "real-time", "realtime", "event", "pubsub", "pub/sub", "flink", "kinesis", "rabbitmq", "nats", "websocket", "sse", "ingest", "message queue")),
    ("databases", ("sql", "postgres", "postgresql", "mysql", "sqlite", "oracle", "database", "index", "indexing", "query", "join", "mongodb", "redis", "cassandra", "snowflake", "bigquery", "redshift", "nosql", "elasticsearch", "clickhouse", "duckdb")),
    ("data_engineering", ("etl", "elt", "data engineering", "warehouse", "airflow", "dbt", "lakehouse", "data pipeline", "spark", "databricks", "pipeline", "data lake", "medallion", "orchestration")),
    ("ai_ml", ("ai", "ml", "llm", "model", "neural", "transformer", "embedding", "rag", "genai", "machine learning", "deep learning", "pytorch", "tensorflow", "agent", "inference", "vector", "fine-tune")),
    ("security", ("security", "auth", "authentication", "oauth", "encryption", "tls", "vulnerability", "threat", "zero trust", "firewall", "iam", "rbac", "crypto", "secure")),
    ("cloud_devops", ("kubernetes", "k8s", "docker", "container", "aws", "gcp", "azure", "cloud", "devops", "ci/cd", "cicd", "deploy", "deployment", "helm", "terraform", "ansible", "jenkins", "argocd", "serverless")),
    ("web_api", ("api", "rest", "graphql", "http", "web", "react", "node", "fastapi", "microservice", "backend", "frontend", "endpoint", "grpc")),
    ("python", ("python", "pandas", "numpy", "script", "function", "async", "pytest", "typing", "dataclass")),
]


def _topic_domain(text: str) -> str:
    """Classify a topic into a rendering domain using weighed keyword hits."""
    lowered = str(text or "").lower()
    best, best_score = "general", 0
    for domain, keywords in _DOMAIN_KEYWORDS:
        score = sum(1 for kw in keywords if kw in lowered)
        if score > best_score:
            best, best_score = domain, score
    return best


def generate_new_timeline(topic: str, duration_mode: str = "auto", voice: str = "hi-IN-MadhurNeural", format_ratio: str = "9:16", reference_paths: Sequence[str] | None = None) -> Dict[str, Any]:
    """Create a New-only, topic-derived blueprint with no legacy router fallback.

    The number of stages is derived from topic complexity. Every visual is a
    neutral topic block on one continuous canvas; no named style/preset catalog
    is consulted. If this function cannot form a valid blueprint it raises,
    allowing the UI to show an in-pipeline error instead of changing engines.
    """
    text = " ".join(str(topic or "").split())
    if not text:
        raise ValueError("New NanoPro requires a non-empty topic")
    if _is_cicd_topic(text):
        scenes = _cicd_scenes(text, voice)
        timeline = {"engine": "auto_topic_matched", "meta_director": {"engine_style": "auto_topic_matched", "pipeline": "Dedicated Data Engineering CI/CD", "topic": text, "voice": voice, "format_ratio": format_ratio, "duration_mode": duration_mode}, "topic": text, "format_ratio": format_ratio, "art_style": "cicd_dark_layers", "cicd_dedicated": True, "scenes": scenes}
        validate_new_timeline(timeline)
        return timeline
    if reference_paths:
        scenes = fixed_etl_scenes(text, reference_paths)
        semantic_steps = _semantic_topic_blocks(text)
        for idx, scene in enumerate(scenes):
            data = scene.setdefault("visual_data", {})
            data["topic"] = text
            if semantic_steps:
                labels = list(semantic_steps[idx % len(semantic_steps)])
                data["title"] = labels[0]
                data["blocks"] = [{"label": value, "text": value} for value in labels]
                data["nodes"] = [{"label": value} for value in labels]
        _apply_voice_language(scenes, text, voice)
        timeline = {
            "engine": "reference_locked_etl",
            "meta_director": {
                "engine_style": "reference_locked_etl",
                "pipeline": "Reference-Locked ETL Explainer",
                "topic": text,
                "voice": voice,
                "format_ratio": format_ratio,
                "duration_mode": duration_mode,
                "reference_paths": list(reference_paths),
            },
            "topic": text,
            "format_ratio": format_ratio,
            "art_style": "cinematic_enterprise_3d_reference_locked",
            "reference_locked": True,
            "scenes": scenes,
        }
        validate_new_timeline(timeline)
        return timeline

    semantic_steps = _semantic_topic_blocks(text)
    terms = _topic_terms(text)
    domain = _topic_domain(text)
    domain_profile = _DOMAIN_PROFILES.get(domain, _DOMAIN_PROFILES["general"])
    domain_label = str(domain_profile.get("label") or "Topic Flow")
    domain_kicker = str(domain_profile.get("kicker") or "TOPIC · LIVE FLOW")
    domain_palette = list(domain_profile.get("palette") or _DOMAIN_PROFILES["general"]["palette"])
    domain_archetypes = list(domain_profile.get("archetypes") or ["pipeline", "hub", "timeline"])
    domain_stages = list(domain_profile.get("stages") or _DOMAIN_PROFILES["general"]["stages"])
    complexity = len(terms) + (2 if any(k in text.lower() for k in ("architecture", "pipeline", "distributed", "data engineering")) else 0)
    base_count = max(3, min(8, 2 + (complexity + 1) // 2))
    # The sidebar Duration control must actually change the reel: short/standard/
    # deep_dive shift the number of scenes around the complexity-derived baseline.
    stage_count = max(3, min(8, base_count + {"short": -1, "standard": 0, "deep_dive": 2}.get(str(duration_mode), 0)))
    risk = _topic_risk(text, terms)
    scenes: List[Dict[str, Any]] = []
    for idx in range(stage_count):
        semantic = semantic_steps[idx % len(semantic_steps)] if semantic_steps else None
        stage = domain_stages[idx % len(domain_stages)]
        lead = semantic[0] if semantic else terms[idx % len(terms)]
        secondary = semantic[1] if semantic else (terms[(idx + 1) % len(terms)] if len(terms) > 1 else stage)
        raw_labels = list(semantic) if semantic else [stage, lead, secondary]
        labels = list(dict.fromkeys(str(value).strip() for value in raw_labels if str(value).strip()))[:4] or [stage]
        title = labels[0][:42]
        narration = (
            f"{stage}: {lead} moves through the {domain_label.lower()} flow. "
            f"We connect {secondary} with the next step, then verify the result before continuing."
        )
        # Realistic per-scene estimate so the pre-render storyboard timeline is in
        # the same ballpark as the measured TTS audio (approx. 2.4 words/sec).
        narration_words = len([w for w in narration.split() if any(ch.isalnum() for ch in w)])
        estimate_sec = round(max(2.0, narration_words / 2.4), 2)
        scene_risk = risk if (risk and idx == min(2, stage_count - 1)) else ""
        focus = {"x": round(0.30 + (idx % 3) * 0.20, 3), "y": round(0.22 + (idx % 4) * 0.18, 3)}
        scenes.append({
            "scene_id": idx + 1,
            "role": "hook" if idx == 0 else ("summary" if idx == stage_count - 1 else "content"),
            "visual_type": "topic_block",
            "routed_engine": "Auto (Topic-Matched)",
            "scene_tone": "auto_2026_director",
            "narration": narration,
            "narration_hinglish": narration,
            "duration": estimate_sec,
            "audio_duration_sec": 0.0,
            "focus_coordinates": focus,
            "zoom_direction": "in" if idx % 2 == 0 else "out",
            "zoom_start": 1.0 if idx % 2 == 0 else 1.08,
            "zoom_end": 1.08 if idx % 2 == 0 else 1.0,
            "visual_data": {
                "layout": "continuous_topic_canvas",
                "domain": domain,
                "domain_label": domain_label,
                "kicker": domain_kicker,
                "palette": domain_palette,
                "archetype": domain_archetypes[idx % len(domain_archetypes)],
                "topic": text,
                "title": title,
                "subtitle": f"{stage} · {domain_label}",
                "nodes": [{"label": value} for value in labels],
                "blocks": [{"label": value, "text": value} for value in labels],
                "focus_coordinates": focus,
                "risk_alert": scene_risk,
            },
            "risk_alerts": [scene_risk] if scene_risk else [],
        })
    timeline = {
        "engine": NEW_ENGINE_STYLE,
        "meta_director": {
            "engine_style": NEW_ENGINE_STYLE,
            "pipeline": "New NanoPro Dynamic Topic-Matched",
            "topic": text,
            "domain": domain,
            "voice": voice,
            "format_ratio": format_ratio,
            "duration_mode": duration_mode,
        },
        "topic": text,
        "domain": domain,
        "format_ratio": format_ratio,
        "art_style": f"topic_{domain}",
        "scenes": scenes,
    }
    _apply_voice_language(scenes, text, voice)
    validate_new_timeline(timeline)
    return timeline


def validate_new_timeline(timeline: Mapping[str, Any]) -> None:
    """Reject legacy engine/preset identifiers anywhere in a New blueprint."""
    encoded = json.dumps(timeline, ensure_ascii=False, default=str).lower()
    for marker in LEGACY_MARKERS:
        if marker.lower() in encoded:
            raise ValueError(f"New NanoPro rejected legacy marker: {marker}")
    meta = timeline.get("meta_director") if isinstance(timeline, Mapping) else None
    reference_locked = bool(timeline.get("reference_locked")) if isinstance(timeline, Mapping) else False
    allowed_engine = {NEW_ENGINE_STYLE, "reference_locked_etl"}
    if not isinstance(meta, Mapping) or meta.get("engine_style") not in allowed_engine:
        raise ValueError("New NanoPro blueprint is missing a supported engine marker")
    scenes = timeline.get("scenes") if isinstance(timeline, Mapping) else None
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("New NanoPro blueprint has no scenes")
    reference_locked = bool(timeline.get("reference_locked"))
    for scene in scenes:
        if reference_locked:
            if scene.get("routed_engine") != "Reference-Locked ETL Explainer":
                raise ValueError("Reference mode contains a non-reference routed engine")
            if scene.get("visual_type") != "reference_scene":
                raise ValueError("Reference mode contains a generic visual block")
            data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
            if not data.get("reference_asset"):
                raise ValueError("Reference mode scene is missing its reference asset")
        else:
            if scene.get("routed_engine") != "Auto (Topic-Matched)":
                raise ValueError("New NanoPro scene contains a non-isolated routed engine")
            if scene.get("visual_type") not in {"topic_block", "cicd_layered_scene"}:
                raise ValueError("New NanoPro scene contains a non-isolated visual type")
