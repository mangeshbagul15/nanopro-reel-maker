"""Scene-local semantic visual planning for the New NanoPro flow.

This is deliberately deterministic and dependency-free. It does not replace the
AI Director: it validates/repairs its optional visual choice and supplies a safe
semantic fallback when the Director leaves the choice empty.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence, Tuple

_WORD_RE = re.compile(r"[a-z0-9]+", re.I)

# Ordered from specific visual evidence to broad semantic categories.
_RULES: Tuple[Tuple[str, Tuple[str, ...], Tuple[str, ...]], ...] = (
    ("comparison", (" vs ", "versus", "compare", "comparison", "tradeoff", "before", "after", "legacy", "patched", "vulnerable", "lifecycle", "tier", "glacier", "archive", "infrequent", "standard vs"), ("comparison_matrix", "side_by_side_vs")),
    ("table_transformation", ("schema", "table", "join", "row", "column", "pii", "mask", "sql", "iceberg", "parquet", "acid", "snapshot", "time travel", "time-travel", "dedup", "cleanse", "cleansing", "evolution", "rewrite", "delta lake"), ("table_transformation", "sql_table")),
    ("live_typing_terminal", ("code", "query", "python", "bash", "cli", "command", "script", "function", "select ", "terminal", "yaml", "json"), ("live_typing_terminal", "code_snippet")),
    ("animated_sla_gauge", ("kpi", "metric", "latency", "throughput", "uptime", "sla", "slo", "benchmark", "score", "cost", "p99", "performance", "cloudwatch", "monitor", "monitoring", "alarm", "error rate", "partition", "prefix", "caching", "scan performance", "tuning"), ("animated_sla_gauge", "metric_bars")),
    ("dynamic_architecture_diagram", ("architecture", "topology", "system design", "component", "service", "microservice", "deployment", "state machine", "sequence", "flowchart", "er diagram", "governance", "security", "kms", "iam", "encryption", "bucket policy", "compliance", "audit", "rbac", "policy"), ("dynamic_architecture_diagram", "architecture_flow")),
    ("animated_beam_flow", ("pipeline", "stream", "event", "producer", "consumer", "kafka", "cdc", "api flow", "data flow", "request", "message", "trigger", "lambda", "upload", "ingest", "landing", "lineage", "origin", "replication", "failover", "multi-region", "sync", "disaster recovery"), ("animated_beam_flow", "pipeline")),
    ("spatial_depth_scene", ("spatial", "3d concept", "orbit", "constellation", "radial universe", "mind map", "mindmap", "depth parallax", "network topology"), ("spatial_depth_scene", "spatial_layers")),
)


def _text(scene: Mapping[str, Any]) -> str:
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    values = [scene.get("title"), scene.get("narration"), scene.get("scene_intent"), scene.get("visual_grammar"), scene.get("visual_mode"), data.get("title"), data.get("subtitle"), data.get("semantic_visual_brief"), data.get("scene_intent"), data.get("visual_grammar"), data.get("visual_mode")]
    blocks = data.get("blocks") or scene.get("blocks") or []
    if isinstance(blocks, Sequence) and not isinstance(blocks, (str, bytes)):
        values.extend((b.get("label") if isinstance(b, Mapping) else b) for b in blocks)
    return " ".join(str(x or "") for x in values).lower()


def infer_scene_intent(scene: Mapping[str, Any]) -> str:
    """Return a compact semantic intent, never a topic-specific hardcoded card."""
    text = _text(scene)
    role = str(scene.get("role") or "").strip().lower()
    if role == "hook":
        return "hook"
    if role in {"summary", "cta", "takeaway"}:
        return "summary"
    declared_intent = str(scene.get("scene_intent") or "").strip().lower().replace("-", "_")
    # Ignore lazy 'spatial_depth_scene' / repeated generic concept declarations when content clearly says something sharper
    if declared_intent in {"hook", "mechanism", "architecture", "process", "comparison", "transformation", "metric", "failure", "optimization", "application", "summary", "security", "lineage", "cost"}:
        return declared_intent
    if any(x in text for x in ("governance", "security", "kms", "iam", "encryption", "compliance", "audit", "rbac", "policy")):
        return "security"
    if any(x in text for x in ("lineage", "trace", "origin", "impact analysis")):
        return "lineage"
    if any(x in text for x in ("monitor", "cloudwatch", "latency", "error rate", "alarm", "throughput", "sla", "kpi")):
        return "metric"
    if any(x in text for x in ("lifecycle", "glacier", "infrequent", "storage tier", "cost optimization", "cost bachana", "save cost", "billing")):
        return "optimization"
    if any(x in text for x in ("partition", "tuning", "caching", "fast", "optimize", "prefix")):
        return "optimization"
    if any(x in text for x in ("replication", "failover", "disaster recovery", "multi-region", "sync")):
        return "architecture"
    if any(x in text for x in ("risk", "failure", "incident", "attack", "pitfall", "error", "outage", "crash")):
        return "failure"
    if any(x in text for x in ("schema", "evolution", "clean", "duplicate", "acid", "iceberg", "parquet", "transform", "snapshot")):
        return "transformation"
    if any(x in text for x in ("trigger", "lambda", "event", "upload", "ingest", "raw data", "stream", "pipeline", "step", "first", "then", "workflow")):
        return "process"
    if any(x in text for x in ("hook", "why", "problem", "question")):
        return "hook"
    adapter, _ = _candidate(scene)
    if adapter:
        return {
            "comparison_matrix": "comparison",
            "table_transformation": "transformation",
            "animated_sla_gauge": "metric",
            "animated_beam_flow": "process",
            "dynamic_architecture_diagram": "architecture",
            "live_typing_terminal": "mechanism",
            "spatial_depth_scene": "concept",
        }.get(adapter, "concept")
    return "concept"


def _blocks(scene: Mapping[str, Any]) -> list[str]:
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    raw = data.get("blocks") or scene.get("blocks") or []
    result = []
    for item in raw:
        value = item.get("label") if isinstance(item, Mapping) else item
        value = str(value or "").strip()
        if value:
            result.append(value[:80])
    return result[:12]


def _icon_key(label: str) -> str:
    """Map node meaning to one of the adapter's bundled, offline SVG icons."""
    text = str(label or "").lower()
    rules = (
        ("shield", ("security", "secure", "auth", "permission", "protect", "attack", "pii", "mask")),
        ("database", ("database", "table", "schema", "fact", "dimension", "warehouse", "sql", "query", "row", "column", "storage")),
        ("api", ("api", "endpoint", "request", "response", "gateway", "rest", "graphql")),
        ("cloud", ("cloud", "aws", "azure", "gcp", "serverless", "deploy")),
        ("gauge", ("metric", "latency", "throughput", "uptime", "sla", "slo", "cost", "performance", "monitor")),
        ("code", ("code", "script", "function", "query", "transform", "compute", "process", "worker")),
        ("server", ("server", "broker", "cluster", "consumer", "producer", "service", "node", "container", "kafka")),
        ("activity", ("customer", "user", "event", "stream", "history", "version", "change", "source", "sink")),
    )
    for key, terms in rules:
        if any(term in text for term in terms):
            return key
    return "activity"


def _nodes(scene: Mapping[str, Any]) -> list[Dict[str, Any]]:
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    flow = data.get("data_flow") if isinstance(data.get("data_flow"), Mapping) else {}
    raw = flow.get("nodes") or data.get("nodes") or []
    result = []
    for index, item in enumerate(raw):
        if not isinstance(item, Mapping):
            item = {"label": str(item)}
        label = str(item.get("title") or item.get("label") or f"Step {index + 1}")[:80]
        result.append({"id": str(item.get("id") or f"n{index + 1}"), "title": label, "subtitle": str(item.get("subtitle") or item.get("role") or "")[:100], "icon_key": str(item.get("icon_key") or _icon_key(label)), "column": int(item.get("column", index)) if str(item.get("column", "")).lstrip("-").isdigit() else index})
    if not result:
        result = [{"id": f"n{i+1}", "title": value} for i, value in enumerate(_blocks(scene)[:6])]
    return result[:12]


def _words(scene: Mapping[str, Any]) -> list[Dict[str, Any]]:
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    raw = data.get("word_timestamps") or scene.get("word_timestamps") or []
    return [dict(x) for x in raw if isinstance(x, Mapping)][:100]


def _relationship_graph_kind(scene: Mapping[str, Any]) -> str:
    """Identify common data-model structures before broad keyword rules fire."""
    text = _text(scene)
    if re.search(r"\bstar schema\b|\bfact table\b.{0,80}\bdimension", text) or re.search(r"\bdimension\b.{0,80}\bfact table\b", text):
        return "star_schema"
    if re.search(r"\bscd\s*(?:type\s*)?2\b|slowly changing dimension.{0,50}(?:type\s*)?2|\btype 2\b.{0,50}(?:history|version|dimension|row)", text):
        return "scd_type_2"
    if re.search(r"\bscd\s*(?:type\s*)?1\b|slowly changing dimension.{0,50}(?:type\s*)?1|\btype 1\b.{0,50}(?:overwrite|dimension|history)", text):
        return "scd_type_1"
    if "snowflake schema" in text or "normalized dimension" in text:
        return "snowflake_schema"
    return ""


def _beats(scene: Mapping[str, Any]) -> list[Dict[str, Any]]:
    raw = scene.get("animation_beats") or scene.get("beats") or []
    return [dict(x) for x in raw if isinstance(x, Mapping)][:20]


def _candidate(scene: Mapping[str, Any]) -> Tuple[Optional[str], str]:
    text = _text(scene)
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    role = str(scene.get("role") or "").strip().lower()
    if role in {"summary", "cta", "takeaway"}:
        return None, "summary_roadmap"
    graph_kind = _relationship_graph_kind(scene)
    if graph_kind in {"star_schema", "snowflake_schema", "scd_type_1", "scd_type_2"}:
        return "dynamic_architecture_diagram", "architecture_flow"
    if any(k in text for k in ("lineage", "trace origin", "trace every record", "origin", "tracing")):
        return "animated_beam_flow", "lineage_flow"
    if any(k in text for k in ("cloudwatch", "monitoring", "alarm", "error rate", "latency", "throughput", "sla", "kpi")):
        return "animated_sla_gauge", "metric_bars"
    if any(k in text for k in ("governance", "security", "kms", "iam", "encryption", "bucket policy", "rbac", "compliance", "audit")):
        return "dynamic_architecture_diagram", "security_matrix"
    if any(k in text for k in ("replication", "multi-region", "failover", "disaster recovery")):
        return "dynamic_architecture_diagram", "replication_topology"
    if any(k in text for k in ("trigger", "lambda", "event stream", "file upload", "ingest", "raw data landing")):
        return "animated_beam_flow", "pipeline"
    if any(k in text for k in ("lifecycle", "glacier", "infrequent", "storage tier", "cost optimization")):
        return "comparison_matrix", "lifecycle_tiers"
    if any(k in text for k in ("schema evolution", "add column", "drop column", "acid", "time travel", "time-travel", "snapshot", "de-dup", "duplicat", "cleans")):
        return "table_transformation", "sql_table"
    if any(k in text for k in ("partition", "prefix optimization", "scan performance", "caching", "query fast", "performance tuning")):
        return "animated_sla_gauge", "performance_bars"
    if role == "hook":
        return None, "hook_hero"
    scored = []
    for order, (adapter, terms, pair) in enumerate(_RULES):
        score = 0
        for term in terms:
            if term in text:
                score += 2 + min(4, len(term) // 4)
                if term in {"join", "schema", "sql", "pii", "mask", "architecture", "topology", "versus", "tradeoff", "kafka", "cdc", "lineage", "iam", "kms", "cloudwatch", "lifecycle", "replication"}:
                    score += 5
        if score:
            scored.append((score, -order, pair[0], pair[1]))
    if scored:
        _, _, adapter, grammar = max(scored)
        # Never let broad 'spatial' beat concrete visual evidence unless explicitly orbital/3D
        if adapter != "spatial_depth_scene":
            return adapter, grammar
    declared = str(scene.get("visual_grammar") or data.get("visual_grammar") or "").strip().lower().replace("-", "_")
    declared_map = {
        "architecture": ("dynamic_architecture_diagram", "architecture_flow"),
        "architecture_flow": ("dynamic_architecture_diagram", "architecture_flow"),
        "comparison": ("comparison_matrix", "side_by_side_vs"),
        "table": ("table_transformation", "sql_table"),
        "transformation": ("table_transformation", "sql_table"),
        "terminal": ("live_typing_terminal", "code_snippet"),
        "metric": ("animated_sla_gauge", "metric_bars"),
        "flow": ("animated_beam_flow", "pipeline"),
        "pipeline": ("animated_beam_flow", "pipeline"),
        "timeline": ("animated_beam_flow", "timeline_flow"),
        "spatial": ("spatial_depth_scene", "spatial_layers"),
    }
    if declared in declared_map and declared != "spatial":
        return declared_map[declared]
    if scored:
        _, _, adapter, grammar = max(scored)
        return adapter, grammar
    return None, "concept_card"


def _slots(scene: Mapping[str, Any], adapter: str) -> Dict[str, Any]:
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    title = str(data.get("title") or scene.get("title") or "Concept")[:42]
    common = {"title": title, "subtitle": str(data.get("subtitle") or "")[:48], "word_timestamps": _words(scene), "animation_beats": _beats(scene)}
    blocks = _blocks(scene)
    if adapter in {"dynamic_architecture_diagram", "animated_beam_flow"}:
        nodes = _nodes(scene)
        edges = []
        flow = data.get("data_flow") if isinstance(data.get("data_flow"), Mapping) else {}
        for edge in flow.get("edges") or data.get("edges") or []:
            if isinstance(edge, Mapping):
                edges.append({"from": str(edge.get("from") or ""), "to": str(edge.get("to") or ""), "label": str(edge.get("label") or edge.get("kind") or "")[:60]})
        graph_kind = _relationship_graph_kind(scene)
        if graph_kind == "star_schema":
            fact = next((node for node in nodes if "fact" in node["title"].lower()), None)
            dimensions = [node for node in nodes if node is not fact and "dimension" in (node["title"] + " " + node["subtitle"]).lower()]
            if fact is None:
                fact = {"id": "fact", "title": "Fact table", "subtitle": "orders · payment · delivery", "column": 1}
            if not dimensions:
                labels = [value for value in blocks if any(term in value.lower() for term in ("customer", "product", "date", "address", "category"))]
                dimensions = [
                    {"id": f"dim-{index + 1}", "title": value if "dimension" in value.lower() else f"{value} dimension", "subtitle": "descriptive history", "column": 0 if index % 2 == 0 else 2}
                    for index, value in enumerate(labels[:4])
                ]
            if not dimensions:
                dimensions = [
                    {"id": "dim-customer", "title": "Customer dimension", "subtitle": "address · segment", "column": 0},
                    {"id": "dim-product", "title": "Product dimension", "subtitle": "category · brand", "column": 2},
                    {"id": "dim-date", "title": "Date dimension", "subtitle": "day · month · year", "column": 0},
                ]
            nodes = [fact, *dimensions[:4]]
            edges = [{"from": fact["id"], "to": dimension["id"], "label": "foreign key"} for dimension in dimensions[:4]]
        elif graph_kind == "scd_type_2":
            nodes = [
                {"id": "current", "title": "Current customer row", "subtitle": "valid_to = open", "column": 0},
                {"id": "close", "title": "Expire old version", "subtitle": "set valid_to", "column": 1},
                {"id": "insert", "title": "Insert new version", "subtitle": "new surrogate key", "column": 2},
            ]
            edges = [{"from": "current", "to": "close", "label": "attribute changed"}, {"from": "close", "to": "insert", "label": "preserve history"}]
        elif graph_kind == "scd_type_1":
            nodes = [
                {"id": "old", "title": "Existing dimension row", "subtitle": "old attribute", "column": 0},
                {"id": "overwrite", "title": "Overwrite in place", "subtitle": "latest value only", "column": 1},
            ]
            edges = [{"from": "old", "to": "overwrite", "label": "no history retained"}]
        elif graph_kind == "snowflake_schema":
            nodes = [
                {"id": "fact", "title": "Fact table", "subtitle": "measures + keys", "column": 0},
                {"id": "dimension", "title": "Dimension", "subtitle": "descriptive fields", "column": 1},
                {"id": "subdimension", "title": "Normalized lookup", "subtitle": "shared attributes", "column": 2},
            ]
            edges = [{"from": "fact", "to": "dimension", "label": "join"}, {"from": "dimension", "to": "subdimension", "label": "extra join"}]
        if not edges:
            edges = [{"from": nodes[i]["id"], "to": nodes[i + 1]["id"], "label": "next step"} for i in range(len(nodes) - 1)]
        nodes = [{**node, "icon_key": str(node.get("icon_key") or _icon_key(node.get("title") or ""))} for node in nodes]
        return {**common, "nodes": nodes, "edges": edges[:24]}
    if adapter == "comparison_matrix":
        half = max(1, (len(blocks) + 1) // 2)
        return {**common, "left": {"name": "Before / Option A", "bullets": blocks[:half] or ["Current approach"]}, "right": {"name": "After / Option B", "bullets": blocks[half:] or ["Improved approach"]}, "tradeoffs": ["choose for this constraint"]}
    if adapter == "table_transformation":
        rows = data.get("table_rows") or []
        headers = ["step", "concept", "result"]
        clean_rows = []
        for i, row in enumerate(rows[:12]):
            if isinstance(row, Mapping):
                cols = row.get("cols") or row.get("values") or list(row.values())
            else:
                cols = row if isinstance(row, Sequence) and not isinstance(row, (str, bytes)) else [row]
            clean_rows.append([str(x)[:60] for x in list(cols)[:len(headers)]])
        if not clean_rows:
            clean_rows = [[str(i + 1), value, "active"] for i, value in enumerate(blocks[:10])] or [["1", title, "ready"]]
        return {**common, "headers": headers, "rows": clean_rows}
    if adapter == "live_typing_terminal":
        code = str(data.get("code") or data.get("code_line") or "# " + (blocks[0] if blocks else title))[:24000]
        return {**common, "language": str(data.get("language") or "text")[:24], "code": code, "output_lines": blocks[:4]}
    if adapter == "animated_sla_gauge":
        return {**common, "value": float(data.get("value") or 92), "unit": str(data.get("unit") or "%"), "status": "ON TRACK", "gauge_label": "SCENE SIGNAL", "latency_ms": 120, "latency_start_ms": 480}
    if adapter == "spatial_depth_scene":
        return {**common, "nodes": _nodes(scene)[:8]}
    return common


def plan_scene_visual(scene: Mapping[str, Any], used_renderers: Iterable[str] = (), *, allow_plugin: bool = True) -> Dict[str, Any]:
    """Return ``intent``, ``visual_grammar`` and optional validated plugin slots."""
    intent = infer_scene_intent(scene)
    adapter, grammar = _candidate(scene)
    used = {str(x) for x in used_renderers}
    # Avoid a plugin repeating immediately; native grammar remains a safe fallback.
    if allow_plugin and adapter and adapter not in used:
        return {"intent": intent, "visual_grammar": grammar, "renderer_id": adapter, "slots": _slots(scene, adapter), "confidence": 0.86}
    return {"intent": intent, "visual_grammar": grammar, "renderer_id": None, "slots": {}, "confidence": 0.58 if adapter else 0.35}


def director_visual_grammar_prompt() -> str:
    """Compact guidance kept next to the executable semantic planner."""
    return (
        "SEMANTIC VISUAL GRAMMAR GUIDANCE (scene by scene): "
        "architecture/topology/governance/security→architecture; comparison/before-after/tradeoff/tiers→comparison; "
        "schema/join/PII/table transformation/evolution→table; code/query/CLI→terminal; "
        "metrics/latency/KPI/monitoring/tuning→metric; producer/consumer/pipeline/events/lineage/triggers→flow; "
        "step sequences/milestones→timeline; genuine 3D orbital relationships ONLY→spatial. "
        "NEVER repeat the same visual_grammar on more than 2 scenes or default everything to 'spatial'; "
        "choose based on the exact narration beat. The local planner validates slots and ensures variety.\n"
    )
