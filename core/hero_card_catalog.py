"""NanoPro-owned reusable hero-card catalog.

Cards are generated from local NanoPro assets only.  The catalog is data-driven:
20 domains x 10 topic patterns x 10 visual variants = 2,000 direct-use cards.
Each record carries the complete video contract: topology, connectors,
components, SVG, Lottie, interaction cue, error state, tip, and search text.
"""
from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
CATALOG_PATH = ASSETS / "hero_card_catalog.json"

DOMAIN_TOPICS: Dict[str, List[str]] = {
    "git": ["merge vs rebase", "revert vs reset", "PR and CI/CD", "secret leak fix", "branch strategy", "conflict resolution", "commit hygiene", "release tags", "cherry-pick", "rollback safely"],
    "api": ["REST", "GraphQL", "gRPC", "pagination", "429 rate limit", "idempotency", "502/504", "webhooks", "API gateway", "contract testing"],
    "data_engineer": ["batch vs stream", "ETL/ELT", "Medallion", "SCD 1/2/3", "CDC", "backfill", "data quality", "late data", "orchestration", "lineage"],
    "bfsi": ["Finacle/CBS", "SOD/BOD/EOD", "PII masking", "audit trail", "reconciliation", "RBI checks", "maker checker", "settlement", "fraud controls", "regulatory reporting"],
    "sql": ["window functions", "CTE", "EXISTS vs IN", "MERGE", "indexing", "explain plan", "deduplication", "joins", "partition pruning", "query tuning"],
    "python": ["generators", "chunksize", "asyncio", "multiprocessing", "decorators", "type hints", "iterators", "testing", "profiling", "packaging"],
    "aws": ["S3 compaction", "Glue", "Athena", "IAM", "KMS", "DMS CDC", "Lambda", "VPC endpoints", "cost controls", "observability"],
    "snowflake": ["virtual warehouse", "pruning", "Time Travel", "zero-copy clone", "Dynamic Tables", "streams", "tasks", "resource monitors", "role hierarchy", "cost tuning"],
    "airflow": ["DAGs", "retries and SLA", "backfill", "XCom vs S3", "dynamic mapping", "deferrable operators", "sensors", "pools", "secrets", "lineage"],
    "data_modeling": ["star vs snowflake", "grain", "fact types", "SCD", "late dimensions", "degenerate facts", "bridge tables", "conformed dimensions", "snapshot facts", "semantic layer"],
    "data_analysis": ["EDA", "outliers", "skew", "cohort", "funnel", "A/B test", "p-value", "KPI", "segmentation", "forecasting"],
    "ai_agentic": ["tool calling", "planning loop", "guardrails", "HITL", "multi-agent", "memory", "evaluation", "routing", "retries", "observability"],
    "rag": ["chunking", "embeddings", "hybrid search", "rerank", "grounding", "metadata filters", "vector index", "query rewrite", "citation", "retrieval eval"],
    "claude": ["Claude Code", "MCP", "skills", "rules", "structured output", "rubrics", "hooks", "context window", "agent loop", "review workflow"],
    "networking": ["VPC/subnets", "NAT vs VPCE", "DNS", "TCP/TLS", "load balancer", "timeouts", "firewall", "zero trust", "routing", "latency"],
    "data_warehouse": ["OLTP vs OLAP", "Kimball/Inmon", "columnar", "partitioning", "cost", "materialized views", "workload isolation", "data marts", "governance", "query acceleration"],
    "tips_tricks": ["do vs don't", "shortcut", "cost hack", "interview trap", "debug checklist", "production tip", "failure mode", "rule of thumb", "before/after", "quick win"],
    "security": ["secrets", "least privilege", "encryption", "PII", "threat model", "audit", "supply chain", "zero trust", "incident response", "secure defaults"],
    "system_design": ["scalability", "availability", "caching", "queues", "sharding", "consistency", "rate limiting", "service boundaries", "capacity", "failure isolation"],
    "devops": ["CI/CD", "containers", "Kubernetes", "GitOps", "infrastructure as code", "release strategy", "health checks", "rollbacks", "SLO", "incident flow"],
}

VARIANTS = ["topology", "connector_flow", "component_stack", "comparison", "timeline", "error_recovery", "mouse_click", "tip_callout", "web_search", "metric_dashboard"]
PALETTES = [("#38BDF8", "#818CF8"), ("#34D399", "#22D3EE"), ("#FBBF24", "#F472B6"), ("#A78BFA", "#60A5FA"), ("#F87171", "#FBBF24")]


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def _files(subdir: str, suffix: str) -> List[str]:
    return sorted(str(p.relative_to(ROOT)).replace("\\", "/") for p in (ASSETS / subdir).glob(f"*{suffix}") if p.is_file())


@lru_cache(maxsize=1)
def _asset_pool() -> Dict[str, List[str]]:
    return {
        "lottie": _files("data-engineer-assets/lottie", ".json"),
        "svg": _files("flow_nodes_edges", ".svg"),
        "topology": _files("cluster_topologies", ".svg"),
        "connector": _files("callout_annotations", ".svg"),
        "component": _files("data-engineer-assets/icons", ".svg"),
        "cursor": _files("interactive_cursor_buttons", ".svg"),
        "error": _files("interactive_alert_popups", ".svg"),
        "tip": _files("callout_annotations", ".svg"),
    }


def _pick(items: List[str], key: str, offset: int = 0) -> str:
    if not items:
        return ""
    digest = hashlib.sha256(f"{key}|{offset}".encode()).hexdigest()
    return items[int(digest[:8], 16) % len(items)]


def card_for(domain: str, topic: str = "", variant: str = "", index: int = 0) -> Dict[str, Any]:
    domain = str(domain or "tips_tricks").strip().lower()
    if domain not in DOMAIN_TOPICS:
        domain = next((d for d in DOMAIN_TOPICS if d in domain), "tips_tricks")
    topic = topic or DOMAIN_TOPICS[domain][index % 10]
    variant = variant or VARIANTS[index % len(VARIANTS)]
    key = f"{domain}|{topic}|{variant}|{index}"
    p1, p2 = PALETTES[index % len(PALETTES)]
    pool = _asset_pool()
    primary_svg = _pick(pool["svg"], key, 0)
    topology = _pick(pool["topology"], key, 1)
    connector = _pick(pool["connector"], key, 2)
    component = _pick(pool["component"], key, 3)
    lottie = _pick(pool["lottie"], key, 4)
    return {
        "id": f"hero_{_slug(domain)}_{_slug(topic)}_{variant}_{index + 1:04d}",
        "domain": domain,
        "topic": topic,
        "variant": variant,
        "title": f"{topic.title()} — {domain.replace('_', ' ').title()}",
        "kicker": f"NANOPRO · {domain.replace('_', ' ').upper()}",
        "animation": {"mode": "lottie_then_svg", "lottie": lottie, "svg_fallback": primary_svg, "duration_ms": 1800, "loop": True},
        "topology": {"svg": topology, "nodes": ["source", "transform", "verify", "output"], "edges": ["ingest", "process", "validate", "publish"]},
        "connectors": [{"label": "data", "svg": connector}, {"label": "control", "svg": _pick(pool["connector"], key, 5)}],
        "components": [{"name": "hero", "icon_svg": component}, {"name": "interaction", "icon_svg": _pick(pool["component"], key, 6)}],
        "interaction": {"type": "mouse_click", "cue": "click to reveal the next beat", "cursor_svg": _pick(pool["cursor"], key, 7)},
        "error": {"label": "failure path", "message": f"If {topic} breaks, isolate the failing boundary before retrying.", "svg": _pick(pool["error"], key, 8)},
        "tip": {"label": "NANO TIP", "copy": f"Do: make {topic} observable. Don't: hide the failure behind a retry loop.", "svg": _pick(pool["tip"], key, 9)},
        "web_search": {"enabled": True, "query": f"{domain.replace('_', ' ')} {topic}", "result_slots": ["definition", "diagram", "gotcha"]},
        "palette": {"primary": p1, "secondary": p2},
        "search_text": f"{domain} {topic} {variant} topology connector component lottie svg mouse click error tip web search",
        "source": "NanoPro repository assets only",
    }


def build_catalog() -> List[Dict[str, Any]]:
    cards: List[Dict[str, Any]] = []
    for domain, topics in DOMAIN_TOPICS.items():
        for topic_index, topic in enumerate(topics):
            for variant_index, variant in enumerate(VARIANTS):
                cards.append(card_for(domain, topic, variant, len(cards)))
    return cards


def write_catalog(path: Path = CATALOG_PATH) -> int:
    cards = build_catalog()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema_version": "1.0", "count": len(cards), "asset_policy": "local_nanopro_repository_only", "cards": cards}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(cards)


@lru_cache(maxsize=1)
def catalog() -> List[Dict[str, Any]]:
    if CATALOG_PATH.is_file():
        try:
            data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
            if isinstance(data.get("cards"), list) and len(data["cards"]) == 2000:
                return data["cards"]
        except (OSError, ValueError):
            pass
    return build_catalog()


def search_cards(query: str = "", domain: str = "all", limit: int = 48) -> List[Dict[str, Any]]:
    q = str(query or "").strip().lower()
    d = str(domain or "all").strip().lower()
    rows = [card for card in catalog() if (d == "all" or card["domain"] == d) and (not q or q in card["search_text"].lower())]
    return rows[: max(1, int(limit))]


def card_domains() -> List[str]:
    return list(DOMAIN_TOPICS)


def card_for_topic(topic: str, scene_index: int = 0, variation_seed: Any = "") -> Dict[str, Any]:
    raw = str(topic or "").lower()
    probe = str(topic or "").lower()
    domain = next((d for d in DOMAIN_TOPICS if d.replace("_", " ") in probe or d in probe), "tips_tricks")
    topic_value = next((t for t in DOMAIN_TOPICS[domain] if t.lower() in probe), DOMAIN_TOPICS[domain][scene_index % 10])
    seed = str(variation_seed or "").strip()
    if seed:
        digest = hashlib.sha256(f"{seed}|{raw}|{int(scene_index)}".encode()).hexdigest()
        scene_index = int(digest[:8], 16) % (len(DOMAIN_TOPICS[domain]) * len(VARIANTS))
        topic_value = DOMAIN_TOPICS[domain][scene_index % len(DOMAIN_TOPICS[domain])]
    return card_for(domain, topic_value, VARIANTS[scene_index % len(VARIANTS)], scene_index)
