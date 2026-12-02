"""
Studio V31 — Weighted 14-Pillar Domain Classifier, Coherence Guard & Visual Enricher.

Handles:
  1. Multi-signal weighted semantic scoring across 14 engineering domains (`score_topic_pillars`).
  2. Hybrid-aware domain archetype filtering (`allowed_archetypes_for_domain`).
  3. Whole-reel zero-duplicate archetype assignment, camera/transition/morph defaults,
     and strict content coherence enforcement (`enforce_scene_coherence`).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from core.studio_v31_catalog_220 import ALL_220_ARCHETYPES, PILLAR_ARCHETYPES_220, infer_topology_spec

PILLAR_ARCHETYPES = PILLAR_ARCHETYPES_220
ALL_V31_ARCHETYPES = ALL_220_ARCHETYPES

CROSS_DOMAIN_VISUALS: Tuple[str, ...] = (
    "glass_filter_gate", "magnetic_buckets", "hologram_stack_slabs", "dual_laser_xray",
    "sorted_trophy_board", "code_telemetry_hud", "logic_before_after_race",
    "quiz_mascot_verdict", "arch_cheat_blueprint_board", "sys_3am_outage_radar",
    "scenario_incident_postmortem_timeline", "uni_tradeoff_matrix_quadrant", "uni_decision_flowchart_router",
    "logic_decision_flowchart", "arch_vpc_subnet_zones", "arch_microservice_boundary_map",
    "ui_ide_editor_focus", "ui_terminal_cli_runner", "ui_diff_before_after_panel",
    "ui_focus_callout_spotlight", "de_etl_icon_pipeline", "brand_ai_cloud_ecosystem_grid",
)

# Weighted keywords (phrase, weight) per engineering pillar for exact classification
_PILLAR_SIGNALS: Dict[str, Tuple[Tuple[str, int], ...]] = {
    "security": (
        ("sql injection", 8), ("zero trust", 8), ("oauth", 7), ("pkce", 7), ("jwt", 7),
        ("mtls", 7), ("tls", 6), ("ssl", 6), ("xss", 7), ("csrf", 7), ("cors", 7),
        ("passkey", 7), ("webauthn", 7), ("waf", 6), ("ddos", 6), ("kms", 6),
        ("sbom", 6), ("rbac", 5), ("ssrf", 7), ("encryption", 5), ("security", 4), ("auth", 4),
    ),
    "frontend": (
        ("react", 7), ("virtual dom", 8), ("fiber", 7), ("hydration", 8), ("ssr", 6),
        ("core web vitals", 8), ("lcp", 6), ("cls", 6), ("service worker", 7), ("debounce", 7),
        ("throttle", 6), ("shadow dom", 7), ("web worker", 7), ("cssom", 7), ("browser", 5),
        ("dom ", 5), ("frontend", 6), ("next.js", 6), ("tailwind", 5),
    ),
    "backend_api": (
        ("graphql", 7), ("grpc", 7), ("protobuf", 7), ("websocket", 7), ("sse", 6),
        ("webhook", 6), ("rest api", 7), ("fastapi", 6), ("dataloader", 7), ("pagination", 6),
        ("etag", 7), ("cqrs", 7), ("event sourcing", 7), ("bff", 6), ("bulkhead", 6),
        ("endpoint", 5), ("api ", 4), ("microservice", 5),
    ),
    "sre": (
        ("opentelemetry", 8), ("otel", 7), ("prometheus", 7), ("grafana", 6), ("ebpf", 8),
        ("slo", 6), ("error budget", 8), ("chaos engineering", 8), ("postmortem", 6),
        ("observability", 7), ("tracing", 6), ("golden signals", 8), ("sre", 7), ("p99", 5),
    ),
    "os_hw": (
        ("l1 cache", 8), ("l2 cache", 8), ("tlb", 7), ("page table", 7), ("virtual memory", 8),
        ("zero copy", 8), ("sendfile", 8), ("epoll", 8), ("spinlock", 7), ("rwlock", 7),
        ("mutex", 6), ("lock-free", 8), ("compare and swap", 8), ("simd", 7), ("mmap", 7),
        ("copy on write", 8), ("false sharing", 8), ("nvme", 7), ("kernel", 5), ("cpu", 4),
    ),
    "cloud": (
        ("kubernetes", 8), ("k8s", 8), ("hpa", 7), ("docker", 7), ("container", 6),
        ("helm", 7), ("terraform", 7), ("canary", 6), ("blue green", 7), ("serverless", 7),
        ("lambda", 6), ("vpc", 8), ("subnet", 7), ("transit gateway", 9), ("s3 bucket", 8),
        ("s3 crr", 9), ("secrets manager", 8), ("region 1", 7), ("region 2", 7), ("nat gateway", 7),
        ("ingress", 6), ("etcd", 7), ("taint", 7), ("istio", 7), ("service mesh", 7),
        ("ci/cd", 6), ("aws", 5), ("gcp", 5), ("architecture diagram", 7),
    ),
    "algo": (
        ("two pointer", 8), ("sliding window", 8), ("binary search", 8), ("dynamic programming", 8),
        ("dp ", 6), ("bfs", 7), ("dfs", 7), ("trie", 7), ("union find", 8), ("dijkstra", 8),
        ("monotonic stack", 8), ("segment tree", 8), ("kmp", 8), ("floyd cycle", 8),
        ("topological sort", 8), ("backtracking", 7), ("lru cache", 7), ("leetcode", 7),
        ("big o", 6), ("algorithm", 5), ("merge intervals", 8),
    ),
    "sql": (
        ("sql", 6), ("er diagram", 9), ("entity relationship", 9), ("schema diagram", 8),
        ("cardinality", 8), ("1:n", 7), ("m:n", 7), ("foreign key", 7), ("primary key", 7),
        ("group by", 8), ("having", 7), ("window function", 8), ("cte", 7),
        ("b-tree", 8), ("btree", 8), ("covering index", 8), ("composite index", 8),
        ("mvcc", 8), ("acid", 7), ("postgres", 6), ("mysql", 6), ("vacuum", 7),
        ("pgbouncer", 7), ("n+1", 7), ("sharding", 6), ("deadlock", 6), ("join", 5),
        ("where ", 4), ("null", 4), ("database", 5), ("query", 4),
    ),
    "ml": (
        ("gradient descent", 8), ("bias variance", 8), ("overfit", 7), ("regularization", 7),
        ("roc", 6), ("auc", 6), ("quantization", 8), ("fp16", 7), ("int4", 7), ("rlhf", 8),
        ("batch norm", 8), ("feature store", 7), ("model drift", 8), ("backprop", 8),
        ("flash attention", 8), ("allreduce", 8), ("ddp", 7), ("tensorrt", 7), ("smote", 7),
        ("neural network", 6), ("training", 4), ("fine-tuning", 6),
    ),
    "ai": (
        ("rag", 8), ("llm", 7), ("agent", 6), ("mcp", 7), ("token", 5), ("embedding", 7),
        ("vector db", 7), ("attention", 6), ("transformer", 6), ("lora", 8), ("moe", 8),
        ("kv cache", 8), ("hallucination", 7), ("speculative decoding", 8), ("bm25", 7),
        ("graph rag", 8), ("prompt injection", 7), ("rope", 6), ("langgraph", 7), ("ai ", 4),
    ),
    "de": (
        ("kafka", 7), ("cdc", 7), ("debezium", 8), ("spark", 7), ("iceberg", 8),
        ("snowflake", 7), ("parquet", 7), ("medallion", 8), ("lakehouse", 8), ("airflow", 7),
        ("delta lake", 8), ("bloom filter", 7), ("backpressure", 7), ("watermark", 7),
        ("z-order", 8), ("dbt", 7), ("shuffle", 6), ("etl", 6), ("elt", 6), ("pipeline", 5),
    ),
    "python": (
        ("python", 7), ("gil", 8), ("asyncio", 8), ("decorator", 7), ("generator", 7),
        ("yield", 7), ("__slots__", 8), ("mro", 8), ("descriptor", 8), ("pydantic", 7),
        ("deepcopy", 7), ("weakref", 8), ("lru_cache", 7), ("bytecode", 7), ("stack vs heap", 8),
        ("gc ", 6), ("multiprocessing", 6), ("with open", 7), ("pandas", 5), ("dict", 4),
    ),
    "sap_erp": (
        ("sap", 8), ("abap", 9), ("s/4hana", 9), ("s4hana", 9), ("hana", 7), ("fiori", 8),
        ("idoc", 9), ("bapi", 9), ("odata", 7), ("netweaver", 8), ("btp", 7), ("acdoca", 9),
        ("cds view", 8), ("erp", 6), ("clean core", 7),
    ),
    "brand_eco": (
        ("claude code", 9), ("claude", 7), ("chatgpt", 8), ("gemini", 7), ("antigravity", 8),
        ("cursor", 7), ("snowflake", 7), ("databricks", 7), ("oracle", 7), ("bigquery", 7),
        ("trino", 8), ("ray ", 7), ("ecosystem", 6),
    ),
    "testing_qa": (
        ("pytest", 8), ("playwright", 7), ("unit test", 8), ("integration test", 8),
        ("e2e", 7), ("test pyramid", 9), ("mutation test", 8), ("contract test", 8),
        ("flaky test", 8), ("qa ", 6), ("fuzz", 7), ("k6", 7),
    ),
    "mobile_edge": (
        ("react native", 9), ("flutter", 9), ("ios", 6), ("android", 6), ("mobile", 6),
        ("fcm", 7), ("apns", 7), ("deep link", 8), ("mqtt", 8), ("ble ", 7), ("wasm", 7),
    ),
    "system": (
        ("circuit breaker", 8), ("rate limiter", 8), ("consistent hash", 8), ("cdn", 6),
        ("load balancer", 7), ("dlq", 7), ("cap theorem", 8), ("raft", 8), ("saga", 8),
        ("outbox pattern", 8), ("token bucket", 8), ("idempotency", 7), ("singleflight", 8),
        ("vector clock", 8), ("snowflake id", 8), ("crdt", 8), ("gossip", 7), ("redis", 6),
        ("cache", 5), ("system design", 6), ("distributed", 5),
    ),
    "devops_cicd": (
        ("gitops", 9), ("argocd", 9), ("github actions", 8), ("ci/cd", 8), ("monorepo", 8),
        ("bazel", 8), ("helm", 7), ("terraform", 7), ("buildkit", 8), ("distroless", 8),
        ("canary", 6), ("blue green", 7), ("dora", 7), ("trivy", 7), ("devops", 7), ("rebase", 7),
    ),
    "blockchain_web3": (
        ("blockchain", 8), ("web3", 8), ("ethereum", 8), ("evm", 8), ("smart contract", 9),
        ("solidity", 8), ("merkle", 7), ("zk rollup", 9), ("zero knowledge", 8), ("defi", 8),
        ("uniswap", 8), ("eip-1559", 8), ("reentrancy", 9), ("wallet", 5), ("erc20", 8),
    ),
    "fintech_bfsi": (
        ("banking", 8), ("cbs", 9), ("upi", 9), ("npci", 9), ("iso 8583", 9), ("iso8583", 9),
        ("iso 20022", 9), ("hsm", 8), ("pci dss", 9), ("pci-dss", 9), ("double entry", 9),
        ("reconciliation", 8), ("sod", 7), ("bod", 7), ("eod", 7), ("settlement", 7),
        ("chargeback", 8), ("fintech", 8), ("payment", 6), ("ledger", 7), ("fraud", 6),
    ),
    "streaming_rt": (
        ("kafka", 8), ("kraft", 9), ("flink", 9), ("watermark", 8), ("chandy", 8),
        ("pulsar", 8), ("clickhouse", 8), ("redpanda", 8), ("nats", 8), ("rabbitmq", 7),
        ("ksqldb", 8), ("risingwave", 8), ("event time", 8), ("real-time", 6), ("streaming", 6),
    ),
    "data_gov_mesh": (
        ("data mesh", 9), ("data contract", 9), ("openlineage", 9), ("lineage", 7),
        ("unity catalog", 8), ("data masking", 8), ("pii", 7), ("gdpr", 8),
        ("data governance", 9), ("clean room", 8), ("write audit publish", 9), ("steward", 7),
    ),
    "networking": (
        ("bgp", 9), ("anycast", 8), ("dnssec", 9), ("dns", 7), ("quic", 8), ("http/3", 8),
        ("http3", 8), ("tcp", 7), ("bbr", 8), ("vxlan", 9), ("nat", 6), ("cgnat", 8),
        ("wireguard", 8), ("xdp", 8), ("cidr", 8), ("subnet", 6), ("networking", 6),
    ),
    "robotics_iot": (
        ("ros2", 9), ("dds", 8), ("kalman", 9), ("slam", 9), ("pid control", 9),
        ("lidar", 8), ("ethercat", 9), ("can bus", 8), ("freertos", 8), ("px4", 9),
        ("mavlink", 9), ("lorawan", 8), ("tinyml", 8), ("robotics", 8), ("iot", 7),
    ),
}

DOMAIN_COMPATIBLE_PILLARS: Dict[str, Tuple[str, ...]] = {
    "sql": ("sql", "de", "fintech_bfsi", "universal"),
    "python": ("python", "algo", "backend_api", "universal"),
    "ai": ("ai", "ml", "python", "brand_eco", "universal"),
    "ml": ("ml", "ai", "python", "os_hw", "universal"),
    "de": ("de", "sql", "streaming_rt", "data_gov_mesh", "cloud", "universal"),
    "cloud": ("cloud", "devops_cicd", "networking", "system", "sre", "security", "universal"),
    "system": ("system", "backend_api", "streaming_rt", "cloud", "sre", "universal"),
    "algo": ("algo", "python", "universal"),
    "security": ("security", "networking", "cloud", "backend_api", "fintech_bfsi", "universal"),
    "frontend": ("frontend", "backend_api", "security", "testing_qa", "universal"),
    "backend_api": ("backend_api", "system", "security", "networking", "python", "universal"),
    "sre": ("sre", "cloud", "devops_cicd", "system", "os_hw", "universal"),
    "os_hw": ("os_hw", "python", "system", "networking", "robotics_iot", "universal"),
    "sap_erp": ("sap_erp", "sql", "de", "backend_api", "universal"),
    "brand_eco": ("brand_eco", "ai", "de", "cloud", "universal"),
    "testing_qa": ("testing_qa", "devops_cicd", "python", "frontend", "backend_api", "sre", "universal"),
    "mobile_edge": ("mobile_edge", "frontend", "robotics_iot", "networking", "security", "universal"),
    "devops_cicd": ("devops_cicd", "cloud", "security", "testing_qa", "sre", "universal"),
    "blockchain_web3": ("blockchain_web3", "security", "system", "fintech_bfsi", "universal"),
    "fintech_bfsi": ("fintech_bfsi", "security", "sql", "system", "streaming_rt", "universal"),
    "streaming_rt": ("streaming_rt", "de", "system", "cloud", "sre", "universal"),
    "data_gov_mesh": ("data_gov_mesh", "de", "sql", "security", "cloud", "universal"),
    "networking": ("networking", "cloud", "security", "os_hw", "backend_api", "universal"),
    "robotics_iot": ("robotics_iot", "os_hw", "mobile_edge", "streaming_rt", "ml", "universal"),
}


def score_topic_pillars(topic: str) -> List[Tuple[str, int]]:
    """Score all 14 engineering domains descending by keyword specificity."""
    low = f" {str(topic or '').lower()} "
    scores: Dict[str, int] = {}
    for pillar, kws in _PILLAR_SIGNALS.items():
        sc = sum(wt for kw, wt in kws if kw in low)
        if sc > 0:
            scores[pillar] = sc
    if not scores:
        return [("system", 1)]
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


def classify_topic_domain_style(topic: str) -> Tuple[str, str]:
    """Classify user topic into 1 of 13 technical domains + 1 of 4 teaching styles."""
    low = f" {str(topic or '').lower()} "
    ranked = score_topic_pillars(topic)
    dom = ranked[0][0]

    if any(k in low for k in (
        "3am", "outage", "incident", "crash", "deadlock", "prod", "down", "debug",
        "502", "503", "spike", "breach", "postmortem", "story", "scenario",
    )):
        style = "scenario"
    elif any(k in low for k in (
        "code", "query", "write", "function", "script", "implement", "how to", "example", "build",
    )):
        style = "practical"
    elif any(k in low for k in (
        "vs", "difference", "farak", "kyun", "why", "order", "trap", "mistake", "compare",
    )):
        style = "logical"
    else:
        style = "theoretical"
    return dom, style


def allowed_archetypes_for_domain(domain: str, topic: str = "") -> Tuple[str, ...]:
    """Return domain-coherent archetypes combining primary pillar, hybrid matches & universal cross-domain visuals."""
    pillars = list(DOMAIN_COMPATIBLE_PILLARS.get(domain, ("system", "cloud", "universal")))
    if topic:
        for sec_p, sc in score_topic_pillars(topic):
            if sc >= 5 and sec_p not in pillars:
                pillars.insert(1, sec_p)
    seen: List[str] = []
    for p in pillars:
        for arch in PILLAR_ARCHETYPES_220.get(p, ()):
            if arch not in seen:
                seen.append(arch)
    for arch in CROSS_DOMAIN_VISUALS:
        if arch not in seen:
            seen.append(arch)
    return tuple(seen)


def domain_default_payload(domain: str, topic: str) -> Dict[str, Any]:
    """Synthesize domain-authentic labels & rows so zero SQL strings leak into non-SQL scenes."""
    words = [w for w in re.split(r"[^A-Za-z0-9_.+#/-]+", str(topic or "")) if w]
    short = " ".join(words[:3]) or domain.upper()
    presets: Dict[str, Dict[str, Any]] = {
        "sql": {
            "source_label": "orders_db", "gate_label": "QUERY FILTER",
            "left_label": "PARTITION A", "right_label": "PARTITION B",
            "rows": [
                {"id": "#1", "k": "row_101", "v": "55000", "status": "pass", "target": "left"},
                {"id": "#2", "k": "row_102", "v": "48000", "status": "pass", "target": "right"},
                {"id": "#3", "k": "row_103", "v": "NULL", "status": "drop", "target": "left"},
                {"id": "#4", "k": "row_104", "v": "64000", "status": "pass", "target": "right"},
            ],
            "slabs": ["FROM Scan", "WHERE Filter", "GROUP BY / Window", "SELECT + ORDER"],
        },
        "python": {
            "source_label": "cpython_vm", "gate_label": "RUNTIME CHECK",
            "left_label": "STACK / FRAMES", "right_label": "HEAP / OUTPUT",
            "rows": [
                {"id": "x", "k": "frame_01", "v": "0x7F01 • ref=2", "status": "pass", "target": "left"},
                {"id": "y", "k": "alias_ref", "v": "0x7F01 • shared", "status": "pass", "target": "left"},
                {"id": "tmp", "k": "orphan", "v": "ref=0 -> GC", "status": "drop", "target": "right"},
                {"id": "res", "k": "yield item", "v": "O(1) memory ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Parse AST", "Bytecode Eval", "Object Allocation", "GC / Return"],
        },
        "ai": {
            "source_label": "prompt_stream", "gate_label": "GROUNDING GUARD",
            "left_label": "RETRIEVAL / Q", "right_label": "VERIFIED GEN",
            "rows": [
                {"id": "#1", "k": "Chunk #14", "v": "0.94 sim ✓", "status": "pass", "target": "left"},
                {"id": "#2", "k": "Chunk #08", "v": "0.89 sim ✓", "status": "pass", "target": "right"},
                {"id": "#3", "k": "Off-Topic", "v": "0.14 PRUNED", "status": "drop", "target": "left"},
                {"id": "#4", "k": "MCP Tool", "v": "Verified ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Tokenize + Embed", "Hybrid Retrieval", "Cross Rerank", "Grounded Answer"],
        },
        "ml": {
            "source_label": "feature_batch", "gate_label": "VAL METRIC GATE",
            "left_label": "TRAIN LOSS", "right_label": "VAL ACCURACY",
            "rows": [
                {"id": "E1", "k": "baseline", "v": "0.71 AUC", "status": "drop", "target": "left"},
                {"id": "E2", "k": "reg L2", "v": "0.88 AUC ✓", "status": "pass", "target": "right"},
                {"id": "E3", "k": "quant FP16", "v": "2.4x fast ✓", "status": "pass", "target": "right"},
                {"id": "E4", "k": "drift spike", "v": "PSI 0.42 ⚠", "status": "drop", "target": "left"},
            ],
            "slabs": ["Feature Prep", "Gradient Step", "Regularize / Eval", "Shadow Deploy"],
        },
        "de": {
            "source_label": "cdc_wal_src", "gate_label": "SCHEMA CONTRACT",
            "left_label": "INGEST STREAM", "right_label": "LAKEHOUSE SINK",
            "rows": [
                {"id": "P01", "k": "valid_evt", "v": "parquet ✓", "status": "pass", "target": "left"},
                {"id": "P02", "k": "dedup_key", "v": "merged ✓", "status": "pass", "target": "right"},
                {"id": "P03", "k": "bad_schema", "v": "DLQ DROP", "status": "drop", "target": "left"},
                {"id": "P04", "k": "pruned_pt", "v": "92% skip ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["WAL Capture", "Kafka Partition", "Silver Dedupe", "Gold Lakehouse"],
        },
        "cloud": {
            "source_label": "ingress_edge", "gate_label": "HEALTH PROBE",
            "left_label": "ACTIVE PODS", "right_label": "TRAFFIC SPLIT",
            "rows": [
                {"id": "P1", "k": "pod-alpha", "v": "200 OK • 4ms", "status": "pass", "target": "left"},
                {"id": "P2", "k": "pod-beta", "v": "200 OK • 6ms", "status": "pass", "target": "right"},
                {"id": "P3", "k": "pod-stale", "v": "503 DRAIN", "status": "drop", "target": "left"},
                {"id": "P4", "k": "hpa-scale", "v": "+2 replicas ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["TLS Ingress", "Mesh Sidecar", "Healthy Pods", "Auto Scale HPA"],
        },
        "algo": {
            "source_label": "input_array", "gate_label": "INVARIANT CHECK",
            "left_label": "LEFT PTR (L)", "right_label": "RIGHT PTR (R)",
            "rows": [
                {"id": "0", "k": "idx[0]=2", "v": "step L++", "status": "pass", "target": "left"},
                {"id": "1", "k": "idx[1]=7", "v": "MATCH ✓", "status": "pass", "target": "right"},
                {"id": "2", "k": "idx[3]=15", "v": "prune R--", "status": "drop", "target": "right"},
                {"id": "3", "k": "idx[4]=19", "v": "MATCH ✓", "status": "pass", "target": "left"},
            ],
            "slabs": ["Init Pointers", "Maintain Window", "Prune Impossible", "O(N) Optimal Answer"],
        },
        "security": {
            "source_label": "client_req", "gate_label": "ZERO-TRUST GATE",
            "left_label": "CRYPTO VERIFY", "right_label": "POLICY ALLOW",
            "rows": [
                {"id": "#1", "k": "valid_jwt", "v": "SIG OK ✓", "status": "pass", "target": "left"},
                {"id": "#2", "k": "mtls_cert", "v": "CA TRUST ✓", "status": "pass", "target": "right"},
                {"id": "#3", "k": "tampered", "v": "401 BLOCK", "status": "drop", "target": "left"},
                {"id": "#4", "k": "sqli_arg", "v": "WAF DROP", "status": "drop", "target": "right"},
            ],
            "slabs": ["TLS Handshake", "Verify Signature", "Check RBAC Scope", "Least Privilege OK"],
        },
        "frontend": {
            "source_label": "browser_tab", "gate_label": "RENDER BUDGET 16ms",
            "left_label": "MAIN THREAD", "right_label": "GPU COMPOSITOR",
            "rows": [
                {"id": "F1", "k": "DOM + CSSOM", "v": "Render Tree ✓", "status": "pass", "target": "left"},
                {"id": "F2", "k": "Fiber Diff", "v": "Batched Patch ✓", "status": "pass", "target": "right"},
                {"id": "F3", "k": "Sync Block", "v": "INP 240ms ⚠", "status": "drop", "target": "left"},
                {"id": "F4", "k": "Worker Offload", "v": "60 FPS Smooth ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Parse DOM/CSSOM", "Schedule Fiber Work", "Minimal Layout Diff", "60 FPS Composite ✓"],
        },
        "backend_api": {
            "source_label": "api_client", "gate_label": "PROTOCOL CONTRACT",
            "left_label": "API GATEWAY", "right_label": "SERVICE HANDLER",
            "rows": [
                {"id": "A1", "k": "gRPC HTTP/2", "v": "0.8ms Binary ✓", "status": "pass", "target": "left"},
                {"id": "A2", "k": "DataLoader", "v": "1 Batched Call ✓", "status": "pass", "target": "right"},
                {"id": "A3", "k": "Bad Retry", "v": "Idempotent Skip", "status": "drop", "target": "left"},
                {"id": "A4", "k": "ETag 304", "v": "0B Body Hit ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Parse Schema", "Deadline Budget", "Batched Downstream", "Clean 200 Response ✓"],
        },
        "sre": {
            "source_label": "prod_telemetry", "gate_label": "SLO BURN GUARD",
            "left_label": "TRACES & SPANS", "right_label": "ERROR BUDGET",
            "rows": [
                {"id": "S1", "k": "p99 latency", "v": "42ms < 100ms ✓", "status": "pass", "target": "left"},
                {"id": "S2", "k": "trace_id=9f", "v": "Root Span OK ✓", "status": "pass", "target": "right"},
                {"id": "S3", "k": "burn > 14x", "v": "PAGE P0 ALERT", "status": "drop", "target": "left"},
                {"id": "S4", "k": "auto_canary", "v": "ROLLBACK ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Capture OTel Span", "Correlate Trace ID", "Check SLO Budget", "Auto Mitigate ✓"],
        },
        "os_hw": {
            "source_label": "cpu_core_0", "gate_label": "MMU / CACHE LINE",
            "left_label": "L1/L2 + KERNEL", "right_label": "DMA / USER SPACE",
            "rows": [
                {"id": "H1", "k": "L1 Cache Hit", "v": "1 ns ⚡", "status": "pass", "target": "left"},
                {"id": "H2", "k": "sendfile DMA", "v": "0 CPU Copies ✓", "status": "pass", "target": "right"},
                {"id": "H3", "k": "False Sharing", "v": "Cache Bounce ⚠", "status": "drop", "target": "left"},
                {"id": "H4", "k": "CAS Atomic", "v": "Lock-Free ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Register / L1 Hit", "MMU TLB Lookup", "Zero-Copy DMA", "Cache-Aligned Sync ✓"],
        },
        "sap_erp": {
            "source_label": "sap_fiori_gui", "gate_label": "ABAP DISPATCHER",
            "left_label": "APP SERVER / BTP", "right_label": "HANA IN-MEMORY",
            "rows": [
                {"id": "S1", "k": "Fiori OData", "v": "UI Request ✓", "status": "pass", "target": "left"},
                {"id": "S2", "k": "ABAP CDS Pushdown", "v": "12ms Read ✓", "status": "pass", "target": "right"},
                {"id": "S3", "k": "IDoc Queue", "v": "Async EDI ✓", "status": "pass", "target": "left"},
                {"id": "S4", "k": "Lock Enqueue", "v": "Dirty Blocked", "status": "drop", "target": "right"},
            ],
            "slabs": ["SAP Fiori Presentation", "ABAP NetWeaver App", "CDS View Pushdown", "SAP HANA Columnar ✓"],
        },
        "brand_eco": {
            "source_label": "source_systems", "gate_label": "MULTI-VENDOR BUS",
            "left_label": "EXTRACT / AI", "right_label": "TRANSFORM / SINK",
            "rows": [
                {"id": "B1", "k": "Claude Code / MCP", "v": "Agent Patch ✓", "status": "pass", "target": "left"},
                {"id": "B2", "k": "AWS S3 -> Snowflake", "v": "Zero-Copy ELT ✓", "status": "pass", "target": "right"},
                {"id": "B3", "k": "Gemini Long-Ctx", "v": "1M Tokens ✓", "status": "pass", "target": "left"},
                {"id": "B4", "k": "Oracle CDC", "v": "Sub-Sec Sync ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Source Systems", "Extract", "Transform", "Load", "Data Sink"],
        },
        "testing_qa": {
            "source_label": "ci_test_runner", "gate_label": "QUALITY PYRAMID",
            "left_label": "UNIT + CONTRACT", "right_label": "E2E / CANARY",
            "rows": [
                {"id": "T1", "k": "Unit Assertions", "v": "120/120 PASS ✓", "status": "pass", "target": "left"},
                {"id": "T2", "k": "Pact Contract", "v": "Schema Match ✓", "status": "pass", "target": "right"},
                {"id": "T3", "k": "Flaky Timeout", "v": "Quarantined", "status": "drop", "target": "left"},
                {"id": "T4", "k": "Playwright DOM", "v": "0 Console Err ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Fast Unit Suite", "API Contract Broker", "Deterministic Browser E2E", "Production Canary ✓"],
        },
        "mobile_edge": {
            "source_label": "mobile_client", "gate_label": "60FPS / OFFLINE",
            "left_label": "DEVICE / SQLITE", "right_label": "EDGE / SYNC",
            "rows": [
                {"id": "M1", "k": "JSI / Impeller", "v": "60 FPS Render ✓", "status": "pass", "target": "left"},
                {"id": "M2", "k": "Local SQLite", "v": "0ms Offline ✓", "status": "pass", "target": "left"},
                {"id": "M3", "k": "JS Bridge Jank", "v": "16ms Drop ⚠", "status": "drop", "target": "right"},
                {"id": "M4", "k": "CRDT Delta Sync", "v": "Battery Safe ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Native UI Render", "Local-First Cache", "CRDT Delta Sync", "Edge CDN Verified ✓"],
        },
        "devops_cicd": {
            "source_label": "git_monorepo", "gate_label": "GITOPS & CANARY",
            "left_label": "CI BUILD / CACHE", "right_label": "ARGOCD ROLLOUT",
            "rows": [
                {"id": "D1", "k": "BuildKit Layer", "v": "92% Cache Hit ✓", "status": "pass", "target": "left"},
                {"id": "D2", "k": "SLSA Provenance", "v": "Signed Image ✓", "status": "pass", "target": "left"},
                {"id": "D3", "k": "Canary 10%", "v": "0% 5xx Error ✓", "status": "pass", "target": "right"},
                {"id": "D4", "k": "Drift Detected", "v": "Auto-Reconcile", "status": "drop", "target": "right"},
            ],
            "slabs": ["Affected Graph", "Signed Distroless Build", "ArgoCD Diff Check", "Canary 100% Live ✓"],
        },
        "blockchain_web3": {
            "source_label": "tx_mempool", "gate_label": "CONSENSUS & ZKP",
            "left_label": "EXECUTION / L2", "right_label": "L1 FINALITY / PROOF",
            "rows": [
                {"id": "W1", "k": "CEI Guard", "v": "No Reentrancy ✓", "status": "pass", "target": "left"},
                {"id": "W2", "k": "ZK-SNARK Proof", "v": "Verified 2ms ✓", "status": "pass", "target": "right"},
                {"id": "W3", "k": "Slippage Limit", "v": "MEV Reverted", "status": "drop", "target": "left"},
                {"id": "W4", "k": "Merkle Root", "v": "State Finalized ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Signed Tx", "State Simulation", "Validity Proof", "Finalized Block ✓"],
        },
        "fintech_bfsi": {
            "source_label": "upi_card_switch", "gate_label": "HSM & LEDGER GUARD",
            "left_label": "DEBIT / AUTH", "right_label": "CREDIT / SETTLE",
            "rows": [
                {"id": "F1", "k": "Idempotency Key", "v": "No DoublePay ✓", "status": "pass", "target": "left"},
                {"id": "F2", "k": "Double-Entry GL", "v": "Dr == Cr ✓", "status": "pass", "target": "right"},
                {"id": "F3", "k": "Velocity > Limit", "v": "Blocked (Fraud)", "status": "drop", "target": "left"},
                {"id": "F4", "k": "3-Way Recon", "v": "0 Breakage ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["HSM & Fraud Check", "Atomic Debit Hold", "Double-Entry Post", "T+0 Reconciled ✓"],
        },
        "streaming_rt": {
            "source_label": "event_producer", "gate_label": "WATERMARK & ISR",
            "left_label": "PARTITION LOG", "right_label": "STATEFUL WINDOW",
            "rows": [
                {"id": "R1", "k": "KRaft Quorum", "v": "acks=all ISR ✓", "status": "pass", "target": "left"},
                {"id": "R2", "k": "Flink Watermark", "v": "Sub-50ms Window ✓", "status": "pass", "target": "right"},
                {"id": "R3", "k": "Late Event > 5m", "v": "Side Output", "status": "drop", "target": "left"},
                {"id": "R4", "k": "ClickHouse Sink", "v": "1.2M rows/s ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Produce to KRaft", "Partition Key Order", "Stateful Window", "Idempotent Sink ✓"],
        },
        "data_gov_mesh": {
            "source_label": "domain_producer", "gate_label": "DATA CONTRACT & PII",
            "left_label": "CATALOG & MASK", "right_label": "TRUSTED PRODUCT",
            "rows": [
                {"id": "G1", "k": "Data Contract", "v": "0 Breaking Diff ✓", "status": "pass", "target": "left"},
                {"id": "G2", "k": "PII Auto-Mask", "v": "SHA/Redact ✓", "status": "pass", "target": "left"},
                {"id": "G3", "k": "Null SLA Fail", "v": "WAP Quarantined", "status": "drop", "target": "right"},
                {"id": "G4", "k": "OpenLineage", "v": "Col-Level Map ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Contract Validation", "PII Dynamic Mask", "WAP Audit Branch", "Certified Product ✓"],
        },
        "networking": {
            "source_label": "client_edge", "gate_label": "BGP / QUIC / XDP",
            "left_label": "ROUTING / TLS 1.3", "right_label": "BACKEND POP",
            "rows": [
                {"id": "N1", "k": "BGP Anycast", "v": "Nearest Edge 8ms ✓", "status": "pass", "target": "left"},
                {"id": "N2", "k": "HTTP/3 QUIC", "v": "0-RTT No HOL ✓", "status": "pass", "target": "right"},
                {"id": "N3", "k": "SYN Flood", "v": "XDP Dropped NIC", "status": "drop", "target": "left"},
                {"id": "N4", "k": "TCP BBR", "v": "Low Bufferbloat ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["DNS + Anycast Hop", "TLS 1.3 / QUIC 0-RTT", "XDP / L4 DSR Proxy", "Zero Packet Loss ✓"],
        },
        "robotics_iot": {
            "source_label": "lidar_imu_cam", "gate_label": "SENSOR FUSION & PID",
            "left_label": "PERCEPTION / SLAM", "right_label": "ACTUATOR / ROS2",
            "rows": [
                {"id": "I1", "k": "EKF Sensor Fusion", "v": "100Hz Pose ✓", "status": "pass", "target": "left"},
                {"id": "I2", "k": "EtherCAT Ring", "v": "1kHz Real-Time ✓", "status": "pass", "target": "right"},
                {"id": "I3", "k": "Watchdog Miss", "v": "E-Stop Safe", "status": "drop", "target": "left"},
                {"id": "I4", "k": "MPC Path Plan", "v": "Collision Free ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["LiDAR + IMU Sync", "EKF + SLAM Map", "MPC Trajectory", "Closed-Loop Torque ✓"],
        },
        "system": {
            "source_label": "api_gateway", "gate_label": "BREAKER & LIMITER",
            "left_label": "CACHE / FAST", "right_label": "ORIGIN / QUEUE",
            "rows": [
                {"id": "R1", "k": "edge_hit", "v": "2ms ✓", "status": "pass", "target": "left"},
                {"id": "R2", "k": "quorum_ok", "v": "2/3 ACK ✓", "status": "pass", "target": "right"},
                {"id": "R3", "k": "flood_429", "v": "THROTTLED", "status": "drop", "target": "left"},
                {"id": "R4", "k": "poison_dlq", "v": "ISOLATED", "status": "drop", "target": "right"},
            ],
            "slabs": ["Rate Limiter", "Edge Cache", "Quorum Consensus", "Graceful Fallback"],
        },
    }
    base = dict(presets.get(domain, presets["system"]))
    base["short_topic"] = short
    return base


def domain_code_defaults(domain: str, topic: str) -> Dict[str, Any]:
    """Provide domain-authentic code, CLI commands, and diffs so Python/SQL leaks never cross domains."""
    short = domain_default_payload(domain, topic).get("short_topic", domain.upper())
    table: Dict[str, Dict[str, Any]] = {
        "sql": {
            "filename": "query_xray.sql",
            "code": "SELECT dept, COUNT(*) AS total_rows,\n       COUNT(bonus) AS paid_rows\nFROM orders\nGROUP BY dept ORDER BY total_rows DESC;",
            "output_lines": [">>> Scanning 6 rows -> 2 buckets", "IT: total=3, paid=2 | SALES: total=3, paid=1", "✓ Executed in 0.4ms (Index Seek)"],
            "trap_wrong": "SELECT * FROM users WHERE name = '' + u\nHAVING col > 0  -- row filter too late",
            "trap_right": "SELECT id, name FROM users WHERE name = %s\nWHERE col > 0   -- filter BEFORE grouping",
            "cmd": "$ psql -d prod -c \"EXPLAIN ANALYZE SELECT ...\"",
        },
        "python": {
            "filename": "worker.py",
            "code": f"async def run_batch(items: list):\n    # {short} non-blocking execution\n    res = [await process(x) for x in items]\n    return res",
            "output_lines": [">>> EventLoop active (1 thread)", "Processed 1,024 items concurrently", "✓ Zero blocking I/O • 0.12s"],
            "trap_wrong": "f = open('data.txt', 'w')  # leaks handle on error\nnums = [x*x for x in range(10_000_000)]",
            "trap_right": "with open('data.txt', 'a') as f:  # auto-closes\n    gen = (x*x for x in range(10_000_000))  # O(1) RAM",
            "cmd": "$ python -m pytest -q && python worker.py",
        },
        "algo": {
            "filename": "solution.py",
            "code": "def two_sum_sorted(nums, target):\n    l, r = 0, len(nums) - 1\n    while l < r:\n        s = nums[l] + nums[r]\n        if s == target: return [l, r]\n        if s < target: l += 1\n        else: r -= 1",
            "output_lines": [">>> two_sum_sorted([2, 7, 11, 15], 9)", "Result: [0, 1] -> O(N) Time, O(1) Space ✓"],
            "trap_wrong": "for i in range(n):\n  for j in range(i+1, n):  # O(N^2) TLE",
            "trap_right": "l, r = 0, n - 1  # shrink bounds in O(N)\nwhile l < r: step_pointers()",
            "cmd": "$ python -m doctest solution.py -v",
        },
        "frontend": {
            "filename": "DashboardCard.tsx",
            "code": "const DashboardCard = React.memo(({ rows }) => {\n  const total = useMemo(() => rows.length, [rows]);\n  return <VirtualList height={420} count={total} />;\n});",
            "output_lines": [">>> React Fiber commit: 1.8ms", "LCP: 0.9s | INP: 24ms | CLS: 0.00 ✓"],
            "trap_wrong": "useEffect(() => setState(rows.map(...)))  // extra render\n<div style={{top: y + 'px'}} />  // triggers layout",
            "trap_right": "const rows = useMemo(() => derive(), [src]);\n<div style={{transform: `translateY(${y}px)`}} />  // GPU ✓",
            "cmd": "$ npx next build && npx lighthouse --view",
        },
        "cloud": {
            "filename": "hpa-rollout.yaml",
            "code": "apiVersion: autoscaling/v2\nkind: HorizontalPodAutoscaler\nspec:\n  minReplicas: 2\n  maxReplicas: 12\n  metrics: [{type: Resource, resource: {name: cpu}}]",
            "output_lines": [">>> kubectl apply -f hpa-rollout.yaml", "Scaled pods: 2 -> 6 | 0 dropped requests ✓"],
            "trap_wrong": "replicas: 1  # single point of failure\npublicAccess: true  # exposed S3 bucket",
            "trap_right": "minReplicas: 3  # Multi-AZ HA quorum\nblockPublicAcls: true  # Zero-Trust S3 ✓",
            "cmd": "$ kubectl rollout status deploy/api-svc -n prod",
        },
        "security": {
            "filename": "auth_guard.py",
            "code": "payload = jwt.decode(\n    token, PUB_KEY, algorithms=['RS256'],\n    audience='api.prod', options={'require': ['exp']}\n)",
            "output_lines": [">>> Signature RS256 verified ✓", "Scope check: read:orders ALLOW (1.1ms)"],
            "trap_wrong": "jwt.decode(token, verify=False)  # alg=none bypass!\ncur.execute(f'SELECT * FROM t WHERE id={uid}')",
            "trap_right": "jwt.decode(token, KEY, algorithms=['RS256'])\ncur.execute('SELECT * FROM t WHERE id=%s', (uid,))",
            "cmd": "$ trivy fs . --severity HIGH,CRITICAL",
        },
        "ai": {
            "filename": "rag_pipeline.py",
            "code": "docs = hybrid_search(query, top_k=20)\nreranked = cross_encoder.rerank(query, docs)[:4]\nans = llm.generate(query, context=reranked)",
            "output_lines": [">>> Retrieved 20 -> Reranked Top-4 (0.94 sim)", "Groundedness: 100% cited • 0 hallucinations ✓"],
            "trap_wrong": "llm.generate(query)  # zero retrieval, hallucinates!",
            "trap_right": "ctx = rerank(bm25 + vector_search(query))\nllm.generate(query, context=ctx, cite=True)",
            "cmd": "$ python eval_rag.py --dataset golden_50.json",
        },
    }
    return dict(table.get(domain, {
        "filename": f"{domain}_engine.py",
        "code": f"# {short} production architecture\nres = execute_verified_pipeline(batch)\nassert res.p99_ms < 50",
        "output_lines": [f">>> Running {short} trace...", "Latency p99: 12ms | Errors: 0 ✓"],
        "trap_wrong": "timeout=None  # unbounded wait causes cascade",
        "trap_right": "timeout=1.5, breaker=CircuitBreaker()  # fail fast ✓",
        "cmd": f"$ run-check --target {domain} --verify",
    }))


_CAMERA_MOTIONS = ("push_in", "pan_focus", "pull_out", "orbital_drift", "punch_zoom")
_TRANSITIONS = ("iris_zoom", "hologram_scan", "cyber_wipe", "depth_slide")
_SQL_PLACEHOLDER_PAT = re.compile(r"\b(?:employees\s+db|dept\s+55000|sales\s+48000|select\s+dept)\b", re.IGNORECASE)


def enforce_scene_coherence(
    scenes: List[Dict[str, Any]],
    topic: str,
    domain: str,
    show_mascot: str = "auto",
    watermark: str = "MangeshDataAI",
) -> List[Dict[str, Any]]:
    """
    Validate & enrich every Director scene so:
      1. Archetype strictly belongs to `allowed_archetypes_for_domain(domain, topic)`.
      2. Zero duplicate archetypes across the ENTIRE reel (until pool exhausted).
      3. Off-domain text leaks (e.g. SQL `employees DB` in non-SQL topics) are scrubbed.
      4. Domain-authentic `code`, `rows`, `slabs`, `camera_motion`, and `transition_fx`
         are populated consistently.
    """
    allowed = allowed_archetypes_for_domain(domain, topic)
    allowed_set = set(allowed)
    pillar_primary = PILLAR_ARCHETYPES_220.get(domain, PILLAR_ARCHETYPES_220["system"])
    dom_def = domain_default_payload(domain, topic)
    code_def = domain_code_defaults(domain, topic)
    topic_mentions_sql = "sql" in topic.lower() or "employee" in topic.lower()

    cleaned: List[Dict[str, Any]] = []
    used_archs: List[str] = []
    used_topos: List[str] = []
    prev_arch = ""
    prev_topo = ""
    for i, raw_sc in enumerate(scenes):
        if not isinstance(raw_sc, dict):
            continue
        nar = str(raw_sc.get("narration") or "").strip()
        if not nar:
            continue
        vd = dict(raw_sc.get("visual_data") or {})
        arch = str(vd.get("archetype") or "").strip()

        if arch not in ALL_220_ARCHETYPES or arch not in allowed_set:
            arch = next((c for c in pillar_primary if c not in used_archs), pillar_primary[i % len(pillar_primary)])
        elif arch in used_archs and len(used_archs) < len(allowed):
            alt = next((c for c in allowed if c not in used_archs and c != prev_arch), arch)
            if alt != arch:
                arch = alt
        if arch == prev_arch:
            idx_cur = allowed.index(arch) if arch in allowed else 0
            arch = allowed[(idx_cur + 1) % len(allowed)]

        # Topology diversity guard: prevent consecutive or redundant identical topology geometry
        cur_topo = str(vd.get("morph_style") or infer_topology_spec(arch)["topology"])
        if cur_topo == prev_topo or (cur_topo in used_topos and len(used_topos) < 9):
            alt_topo_arch = next(
                (c for c in allowed if c not in used_archs and infer_topology_spec(c)["topology"] not in used_topos),
                None,
            )
            if alt_topo_arch and not arch.startswith("ui_") and "diagram" not in arch and "flowchart" not in arch and "icon" not in arch:
                arch = alt_topo_arch
                cur_topo = infer_topology_spec(arch)["topology"]

        prev_arch = arch
        prev_topo = cur_topo
        used_archs.append(arch)
        used_topos.append(cur_topo)

        vd["archetype"] = arch
        vd["topic"] = topic
        vd["watermark"] = watermark
        vd["domain"] = domain
        vd["show_mascot"] = show_mascot
        if str(vd.get("camera_motion") or "") not in _CAMERA_MOTIONS:
            vd["camera_motion"] = _CAMERA_MOTIONS[i % len(_CAMERA_MOTIONS)]
        if str(vd.get("transition_fx") or "") not in _TRANSITIONS:
            vd["transition_fx"] = _TRANSITIONS[i % len(_TRANSITIONS)]

        # Scrub accidental off-domain SQL leaks from non-SQL scenes
        if domain != "sql" and not topic_mentions_sql:
            for k_str in ("source_label", "gate_label", "left_label", "right_label", "code"):
                val = str(vd.get(k_str) or "")
                if _SQL_PLACEHOLDER_PAT.search(val):
                    vd[k_str] = ""

        for key in ("source_label", "gate_label", "left_label", "right_label"):
            if not str(vd.get(key) or "").strip():
                vd[key] = dom_def[key]
        if not isinstance(vd.get("rows"), list) or not vd.get("rows"):
            vd["rows"] = list(dom_def["rows"])
        if not isinstance(vd.get("slabs"), list) or not vd.get("slabs"):
            vd["slabs"] = list(dom_def["slabs"])

        # Topic <-> Narration alignment audit: surface key spoken entity into footer/KPI if absent
        nar_tokens = [t for t in re.findall(r"\b[A-Za-z][A-Za-z0-9_+#.-]{2,18}\b", nar) if t.lower() not in {"the", "and", "for", "with", "this", "that", "from", "into"}]
        vis_blob = " ".join([str(vd.get("footer_note") or ""), str(vd.get("slabs") or ""), str(vd.get("rows") or "")]).lower()
        if nar_tokens and not any(t.lower() in vis_blob for t in nar_tokens[:4]):
            if not str(vd.get("footer_note") or "").strip():
                vd["footer_note"] = f"Focus: {' • '.join(nar_tokens[:3])}"

        if not str(vd.get("code") or "").strip():
            vd["code"] = code_def["code"]
        if not str(vd.get("filename") or "").strip():
            vd["filename"] = code_def["filename"]
        if not isinstance(vd.get("output_lines"), list) or not vd.get("output_lines"):
            vd["output_lines"] = list(code_def["output_lines"])
        if not str(vd.get("trap_wrong") or "").strip():
            vd["trap_wrong"] = code_def["trap_wrong"]
        if not str(vd.get("trap_right") or "").strip():
            vd["trap_right"] = code_def["trap_right"]

        sc_out = dict(raw_sc)
        sc_out["visual_data"] = vd
        cleaned.append(sc_out)
    return cleaned
