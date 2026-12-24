import hashlib
import base64
import html
import json
import os
import re
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, OUTPUT_DIR, VIDEO_FPS, VIDEO_HEIGHT, VIDEO_WIDTH
from core.palette_engine import resolve_studio_world

_PROBE_RESULT: Optional[Tuple[bool, Optional[str]]] = None
_POOL_LOCK = threading.Lock()
_POOL_ACTIVE = False
_POOL_BROWSERS: Dict[int, Tuple[Any, Any]] = {}


def begin_studio_browser_pool() -> None:
    """Enables per-thread Chromium reuse across scenes in a single video render."""
    global _POOL_ACTIVE
    with _POOL_LOCK:
        _POOL_ACTIVE = True


def end_studio_browser_pool() -> None:
    """Closes all pooled Chromium instances concurrently when video rendering completes."""
    global _POOL_ACTIVE
    with _POOL_LOCK:
        _POOL_ACTIVE = False
        items = list(_POOL_BROWSERS.values())
        _POOL_BROWSERS.clear()

    def _close_pair(pair: Tuple[Any, Any]) -> None:
        pw, br = pair
        try:
            br.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass

    if len(items) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(6, len(items))) as ex:
            list(ex.map(_close_pair, items))
    else:
        for pair in items:
            _close_pair(pair)

_BROWSER_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome",
]


def _is_streamlit_cloud() -> bool:
    return os.path.exists("/mount/src") or os.environ.get("STREAMLIT_SHARING_MODE") == "true"


def detect_web_engine(verify_launch: bool = False) -> Tuple[bool, Optional[str]]:
    """
    Checks whether Playwright + Chromium/Chrome/Edge is installed & runnable.
    On Linux containers (e.g., Streamlit Cloud / Docker), probes `/usr/bin/chromium`
    with a lightweight launch check instead of assuming Chromium is unavailable.
    """
    global _PROBE_RESULT
    if _PROBE_RESULT is not None and not verify_launch:
        return _PROBE_RESULT
    try:
        import importlib.util
        if importlib.util.find_spec("playwright") is None:
            _PROBE_RESULT = (False, None)
            return _PROBE_RESULT
    except Exception:
        _PROBE_RESULT = (False, None)
        return _PROBE_RESULT

    exe_path: Optional[str] = None
    for p in _BROWSER_PATHS:
        if os.path.exists(p):
            exe_path = p
            break

    if not verify_launch and exe_path:
        _PROBE_RESULT = (True, exe_path)
        return _PROBE_RESULT

    try:
        from playwright.sync_api import sync_playwright
        p = sync_playwright().start()
        args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu-vsync"]
        if sys.platform != "win32":
            args.extend(["--disable-gpu", "--disable-extensions"])
        kwargs: Dict[str, Any] = {"headless": True, "args": args}
        if exe_path:
            kwargs["executable_path"] = exe_path
        browser = p.chromium.launch(**kwargs)
        browser.close()
        p.stop()
        _PROBE_RESULT = (True, exe_path)
    except Exception:
        _PROBE_RESULT = (False, None)
    return _PROBE_RESULT


def is_web_engine_available() -> bool:
    return detect_web_engine()[0]


def _rgb_css(rgb: Tuple[int, ...]) -> str:
    return f"rgb({int(rgb[0])},{int(rgb[1])},{int(rgb[2])})"


def _rgba_css(rgb: Tuple[int, ...], alpha: float) -> str:
    return f"rgba({int(rgb[0])},{int(rgb[1])},{int(rgb[2])},{alpha:.2f})"


ZERO_TEMPLATE_50_ARCHETYPES: Tuple[str, ...] = (
    # 54 Interactive HTML5 / Canvas 3D Web Scenes (`web_scene`)
    "web_pipeline_3d", "web_hub_mesh", "web_bento_layers", "web_orbit_nodes",
    "web_memory_wal", "web_benchmark_race", "web_split_vs", "web_telemetry_hud",
    "web_terminal_sql", "web_alert_radar", "web_flamegraph_html", "web_waterfall_trace",
    "web_state_fsm", "web_kanban_stream", "web_packet_dissector", "web_neural_synapse",
    "web_timeline_ribbon", "web_quadrant_radar", "web_ring_consensus", "web_diff_inspector",
    "web_outbox_cdc_flow", "web_saga_choreography", "web_cqrs_read_write", "web_token_bucket_gauge",
    "web_leaky_bucket_pipe", "web_consistent_ring", "web_raft_quorum_vote", "web_paxos_ballot_round",
    "web_lsm_compaction_ui", "web_btree_page_split", "web_mvcc_version_chain", "web_bloom_bit_probe",
    "web_redis_cluster_slots", "web_kafka_partition_lag", "web_envoy_circuit_trip", "web_k8s_hpa_scale",
    "web_docker_overlay_fs", "web_ebpf_xdp_filter", "web_graphql_supergraph", "web_grpc_stream_mux",
    "web_sse_push_stream", "web_oauth_pkce_flow", "web_passkey_webauthn", "web_rag_hybrid_fusion",
    "web_vllm_paged_kv", "web_speculative_decode", "web_moe_gating_panel", "web_double_entry_ledger",
    "web_idempotency_vault", "web_load_shedding_queue", "web_hedged_request_p99", "web_slo_burn_meter",
    "web_zero_downtime_ddl", "web_shadow_traffic_diff",
    "web_dual_topology", "web_control_data_plane", "web_geo_active_active", "web_multi_shard_mesh",
    "web_hero_hook",
    # 56 Animated Crisp Vector Blueprints (`svg_scene`)
    "svg_circuit_bus", "svg_concentric_shields", "svg_dag_lineage", "svg_sequence_lanes",
    "svg_btree_split", "svg_raft_heartbeat", "svg_shard_hash_ring", "svg_tls_handshake_arcs",
    "svg_medallion_funnel", "svg_cache_hierarchy", "svg_lock_contention", "svg_vector_embeddings",
    "svg_microservice_mesh", "svg_dns_resolver_tree", "svg_tcp_congestion_wave", "svg_merkle_proof_tree",
    "svg_transformer_attention", "svg_event_sourcing_log",
    "svg_quic_0rtt_flight", "svg_bgp_as_path_arcs", "svg_nat_hole_punch", "svg_anycast_pop_routes",
    "svg_kafka_consumer_rebal", "svg_flink_watermark_gate", "svg_iceberg_manifest_tree", "svg_parquet_rowgroups",
    "svg_wal_lsn_append", "svg_two_phase_commit_seq", "svg_deadlock_wait_graph", "svg_cpu_cache_mesi_bus",
    "svg_nvme_sq_cq_ring", "svg_dma_zero_copy_bus", "svg_virtual_mem_tlb", "svg_epoll_reactor_loop",
    "svg_crdt_state_merge", "svg_vector_clock_dag", "svg_gossip_epidemic_net", "svg_bloom_hash_probes",
    "svg_hnsw_skip_layers", "svg_lora_rank_inject", "svg_diffusion_noise_sched", "svg_react_fiber_tree",
    "svg_browser_paint_pipe", "svg_canary_traffic_split", "svg_argocd_gitops_sync", "svg_vault_envelope_kms",
    "svg_double_ledger_arrows", "svg_card_auth_clearing", "svg_zk_snark_circuit", "svg_kalman_sensor_loop",
    "svg_pid_control_curve", "svg_a_star_path_grid",
    "svg_dual_plane_bus", "svg_control_data_mesh", "svg_mesh_topologies", "svg_saga_topology",
    # 50 Freeform 3D-Camera Spatial Glass Compositions (`spatial_canvas`)
    "spatial_isometric_stack", "spatial_floating_cards", "spatial_depth_carousel", "spatial_constellation_map",
    "spatial_layered_slices", "spatial_split_hologram", "spatial_radar_sweep", "spatial_code_glass_pane",
    "spatial_metric_monolith", "spatial_queue_conveyor", "spatial_pipeline_tunnel", "spatial_pyramid_tier",
    "spatial_heatmap_tiles", "spatial_orbit_carousel", "spatial_comparison_bridge", "spatial_mastery_crown",
    "spatial_multi_az_rack", "spatial_geo_cdn_edges", "spatial_lakehouse_tiers", "spatial_feature_store_bus",
    "spatial_zero_trust_zones", "spatial_service_mesh_pods", "spatial_observability_hub", "spatial_incident_warroom",
    "spatial_gpu_tensor_cube", "spatial_kv_memory_blocks", "spatial_agent_swarm_ring", "spatial_mcp_tool_bridge",
    "spatial_sql_query_planes", "spatial_index_seek_layers", "spatial_sharded_ring_3d", "spatial_replica_fanout",
    "spatial_circuit_gate_3d", "spatial_backpressure_dam", "spatial_idempotent_shield", "spatial_payment_vault_3d",
    "spatial_merkle_lattice", "spatial_ecdh_key_exchange", "spatial_webgpu_cull_pass", "spatial_ecs_array_slices",
    "spatial_mobile_sync_vault", "spatial_compose_recompose", "spatial_edge_iot_gateway", "spatial_ros2_dds_bus",
    "spatial_slam_pose_graph", "spatial_sim2real_physics", "spatial_finops_autoscaler", "spatial_dora_velocity_hud",
    "spatial_chaos_blast_zone", "spatial_adr_decision_wall",
    "spatial_dual_topology", "spatial_control_data_grid", "spatial_global_mesh_3d", "spatial_event_backbone_3d",
)

_OPTION1_ARCH_FAMILY: Dict[str, str] = {
    "web_dual_topology": "dual_topology", "web_control_data_plane": "dual_topology",
    "web_geo_active_active": "dual_topology", "web_multi_shard_mesh": "dual_topology",
    "svg_dual_plane_bus": "dual_topology", "svg_control_data_mesh": "dual_topology",
    "svg_mesh_topologies": "dual_topology", "svg_saga_topology": "dual_topology",
    "web_hero_hook": "hero_hook", "spatial_dual_topology": "dual_topology", "spatial_control_data_grid": "dual_topology",
    "spatial_global_mesh_3d": "dual_topology", "spatial_event_backbone_3d": "dual_topology",
    "web_pipeline_3d": "pipeline_3d", "web_hub_mesh": "hub_mesh", "web_bento_layers": "bento_layers",
    "web_orbit_nodes": "orbit_nodes", "web_memory_wal": "memory_wal", "web_benchmark_race": "benchmark",
    "web_split_vs": "split_vs", "web_telemetry_hud": "telemetry", "web_terminal_sql": "terminal_sql",
    "web_alert_radar": "alert_radar", "web_flamegraph_html": "flame_bars", "web_waterfall_trace": "waterfall_spans",
    "web_state_fsm": "fsm_cycle", "web_kanban_stream": "bento_layers", "web_packet_dissector": "svg_sequence",
    "web_neural_synapse": "hub_mesh", "web_timeline_ribbon": "pipeline_3d", "web_quadrant_radar": "matrix_grid",
    "web_ring_consensus": "svg_rings", "web_diff_inspector": "split_vs",
    "web_outbox_cdc_flow": "pipeline_3d", "web_saga_choreography": "svg_sequence", "web_cqrs_read_write": "split_vs",
    "web_token_bucket_gauge": "telemetry", "web_leaky_bucket_pipe": "waterfall_spans", "web_consistent_ring": "svg_rings",
    "web_raft_quorum_vote": "hub_mesh", "web_paxos_ballot_round": "svg_sequence", "web_lsm_compaction_ui": "pyramid_tiers",
    "web_btree_page_split": "svg_blueprint", "web_mvcc_version_chain": "memory_wal", "web_bloom_bit_probe": "matrix_grid",
    "web_redis_cluster_slots": "bento_layers", "web_kafka_partition_lag": "benchmark", "web_envoy_circuit_trip": "fsm_cycle",
    "web_k8s_hpa_scale": "telemetry", "web_docker_overlay_fs": "pyramid_tiers", "web_ebpf_xdp_filter": "flame_bars",
    "web_graphql_supergraph": "hub_mesh", "web_grpc_stream_mux": "pipeline_3d", "web_sse_push_stream": "svg_sequence",
    "web_oauth_pkce_flow": "svg_sequence", "web_passkey_webauthn": "bento_layers", "web_rag_hybrid_fusion": "pipeline_3d",
    "web_vllm_paged_kv": "memory_wal", "web_speculative_decode": "benchmark", "web_moe_gating_panel": "hub_mesh",
    "web_double_entry_ledger": "split_vs", "web_idempotency_vault": "memory_wal", "web_load_shedding_queue": "alert_radar",
    "web_hedged_request_p99": "waterfall_spans", "web_slo_burn_meter": "telemetry", "web_zero_downtime_ddl": "terminal_sql",
    "web_shadow_traffic_diff": "split_vs",
    "svg_circuit_bus": "svg_blueprint", "svg_concentric_shields": "svg_rings", "svg_dag_lineage": "svg_blueprint",
    "svg_sequence_lanes": "svg_sequence", "svg_btree_split": "svg_blueprint", "svg_raft_heartbeat": "svg_rings",
    "svg_shard_hash_ring": "svg_rings", "svg_tls_handshake_arcs": "svg_sequence", "svg_medallion_funnel": "pyramid_tiers",
    "svg_cache_hierarchy": "pyramid_tiers", "svg_lock_contention": "split_vs", "svg_vector_embeddings": "spatial_constellation",
    "svg_microservice_mesh": "hub_mesh", "svg_dns_resolver_tree": "svg_blueprint", "svg_tcp_congestion_wave": "waterfall_spans",
    "svg_merkle_proof_tree": "svg_blueprint", "svg_transformer_attention": "matrix_grid", "svg_event_sourcing_log": "memory_wal",
    "svg_quic_0rtt_flight": "svg_sequence", "svg_bgp_as_path_arcs": "svg_blueprint", "svg_nat_hole_punch": "svg_sequence",
    "svg_anycast_pop_routes": "hub_mesh", "svg_kafka_consumer_rebal": "svg_rings", "svg_flink_watermark_gate": "waterfall_spans",
    "svg_iceberg_manifest_tree": "svg_blueprint", "svg_parquet_rowgroups": "matrix_grid", "svg_wal_lsn_append": "memory_wal",
    "svg_two_phase_commit_seq": "svg_sequence", "svg_deadlock_wait_graph": "svg_rings", "svg_cpu_cache_mesi_bus": "svg_blueprint",
    "svg_nvme_sq_cq_ring": "svg_rings", "svg_dma_zero_copy_bus": "split_vs", "svg_virtual_mem_tlb": "pyramid_tiers",
    "svg_epoll_reactor_loop": "fsm_cycle", "svg_crdt_state_merge": "split_vs", "svg_vector_clock_dag": "svg_blueprint",
    "svg_gossip_epidemic_net": "spatial_constellation", "svg_bloom_hash_probes": "matrix_grid", "svg_hnsw_skip_layers": "pyramid_tiers",
    "svg_lora_rank_inject": "bento_layers", "svg_diffusion_noise_sched": "waterfall_spans", "svg_react_fiber_tree": "svg_blueprint",
    "svg_browser_paint_pipe": "pipeline_3d", "svg_canary_traffic_split": "svg_blueprint", "svg_argocd_gitops_sync": "svg_rings",
    "svg_vault_envelope_kms": "pyramid_tiers", "svg_double_ledger_arrows": "svg_sequence", "svg_card_auth_clearing": "svg_sequence",
    "svg_zk_snark_circuit": "svg_blueprint", "svg_kalman_sensor_loop": "fsm_cycle", "svg_pid_control_curve": "flame_bars",
    "svg_a_star_path_grid": "matrix_grid",
    "spatial_isometric_stack": "spatial_stack", "spatial_floating_cards": "bento_layers", "spatial_depth_carousel": "orbit_nodes",
    "spatial_constellation_map": "spatial_constellation", "spatial_layered_slices": "spatial_stack", "spatial_split_hologram": "split_vs",
    "spatial_radar_sweep": "alert_radar", "spatial_code_glass_pane": "terminal_sql", "spatial_metric_monolith": "telemetry",
    "spatial_queue_conveyor": "pipeline_3d", "spatial_pipeline_tunnel": "flame_bars", "spatial_pyramid_tier": "pyramid_tiers",
    "spatial_heatmap_tiles": "matrix_grid", "spatial_orbit_carousel": "svg_rings", "spatial_comparison_bridge": "split_vs",
    "spatial_mastery_crown": "pyramid_tiers",
    "spatial_multi_az_rack": "spatial_stack", "spatial_geo_cdn_edges": "spatial_constellation", "spatial_lakehouse_tiers": "pyramid_tiers",
    "spatial_feature_store_bus": "pipeline_3d", "spatial_zero_trust_zones": "svg_rings", "spatial_service_mesh_pods": "spatial_constellation",
    "spatial_observability_hub": "hub_mesh", "spatial_incident_warroom": "alert_radar", "spatial_gpu_tensor_cube": "spatial_stack",
    "spatial_kv_memory_blocks": "memory_wal", "spatial_agent_swarm_ring": "orbit_nodes", "spatial_mcp_tool_bridge": "hub_mesh",
    "spatial_sql_query_planes": "terminal_sql", "spatial_index_seek_layers": "spatial_stack", "spatial_sharded_ring_3d": "svg_rings",
    "spatial_replica_fanout": "spatial_constellation", "spatial_circuit_gate_3d": "fsm_cycle", "spatial_backpressure_dam": "waterfall_spans",
    "spatial_idempotent_shield": "bento_layers", "spatial_payment_vault_3d": "spatial_stack", "spatial_merkle_lattice": "spatial_constellation",
    "spatial_ecdh_key_exchange": "svg_sequence", "spatial_webgpu_cull_pass": "flame_bars", "spatial_ecs_array_slices": "matrix_grid",
    "spatial_mobile_sync_vault": "spatial_stack", "spatial_compose_recompose": "pipeline_3d", "spatial_edge_iot_gateway": "spatial_constellation",
    "spatial_ros2_dds_bus": "hub_mesh", "spatial_slam_pose_graph": "orbit_nodes", "spatial_sim2real_physics": "spatial_stack",
    "spatial_finops_autoscaler": "benchmark", "spatial_dora_velocity_hud": "telemetry", "spatial_chaos_blast_zone": "alert_radar",
    "spatial_adr_decision_wall": "bento_layers",
}


def _extract_structured_scene_payload(scene: Dict[str, Any], scene_idx: int) -> Dict[str, Any]:
    """
    Normalizes ANY director storyboard scene (`visual_data` + `narration` + `visual_type`) into rich
    topic-grounded structured data & picks a distinct visual archetype so NO two scenes repeat
    or ever show canned placeholder labels.
    """
    vd = dict(scene.get("visual_data") or {})
    vtype = str(scene.get("visual_type") or "").lower().strip()
    narration = str(scene.get("narration") or "").strip()
    topic = str(scene.get("topic") or vd.get("topic") or "").strip()
    title = str(vd.get("title") or vd.get("headline") or "").strip()
    if not title:
        first_sent = re.split(r"[.!?\n]+", narration)[0].strip() if narration else ""
        title = (first_sent[:52] + ("..." if len(first_sent) > 52 else "")) or topic[:48] or f"System Stage {scene_idx}"
    badge = str(vd.get("badge") or vd.get("callout_badge") or vtype.replace("_", " ") or f"SCENE {scene_idx}").strip().upper()
    if badge in ("WEB SCENE", "HTML SCENE", "WEBGL SCENE", ""):
        badge = f"ARCHITECTURE • SCENE {scene_idx}"

    # Harvest cards/nodes/steps from ALL supported schemas
    cards: List[Dict[str, str]] = []
    for key in ("nodes", "steps", "stages", "milestones", "satellites", "layers", "tiers", "units", "items", "bullets"):
        raw = vd.get(key)
        if isinstance(raw, list) and raw:
            for idx, it in enumerate(raw[:5]):
                if isinstance(it, dict):
                    nm = str(it.get("name") or it.get("title") or it.get("label") or it.get("op") or "").strip()
                    sb = str(it.get("sub") or it.get("desc") or it.get("role") or it.get("table") or it.get("proto") or "").strip()
                    tag = str(it.get("tag") or it.get("u") or it.get("num") or it.get("status") or f"{idx+1:02d}").strip()
                    val = str(it.get("val") or it.get("value") or it.get("display") or it.get("edge") or "").strip()
                    if nm or sb:
                        cards.append({"title": nm or tag, "sub": sb, "tag": tag, "val": val})
                elif isinstance(it, str) and it.strip():
                    parts = it.split(":", 1)
                    if len(parts) == 2 and len(parts[0]) < 32:
                        cards.append({"title": parts[0].strip(), "sub": parts[1].strip(), "tag": f"{idx+1:02d}", "val": ""})
                    else:
                        cards.append({"title": it.strip(), "sub": "", "tag": f"{idx+1:02d}", "val": ""})
            if cards:
                break

    # Blocks schema (`custom_scene`)
    blocks = vd.get("blocks") if isinstance(vd.get("blocks"), list) else []
    stat_hero = None
    if blocks:
        for blk in blocks:
            if not isinstance(blk, dict):
                continue
            bt = str(blk.get("type") or blk.get("block") or "").lower()
            if bt == "big_stat":
                stat_hero = {"value": str(blk.get("value") or blk.get("number") or ""), "label": str(blk.get("label") or "")}
            elif bt in ("question_card", "banner") and blk.get("text"):
                cards.append({"title": str(blk.get("text")), "sub": str(blk.get("eyebrow") or blk.get("tone") or "").upper(), "tag": "KEY", "val": ""})
            elif bt == "pills":
                for p in (blk.get("items") or [])[:4]:
                    cards.append({"title": str(p), "sub": "", "tag": "TAG", "val": ""})
            elif bt in ("list_cards", "flow_chain"):
                for it in (blk.get("items") or blk.get("steps") or blk.get("nodes") or [])[:4]:
                    if isinstance(it, dict):
                        cards.append({"title": str(it.get("title") or it.get("name") or ""), "sub": str(it.get("sub") or it.get("desc") or ""), "tag": str(it.get("kind") or "NODE").upper(), "val": ""})
                    else:
                        cards.append({"title": str(it), "sub": "", "tag": "STEP", "val": ""})

    # WAL / Memory entries
    entries = []
    if isinstance(vd.get("entries"), list):
        for e in vd["entries"][:5]:
            if isinstance(e, dict):
                entries.append({
                    "addr": str(e.get("address") or "0x00A0"),
                    "op": str(e.get("op") or "WRITE OP"),
                    "table": str(e.get("table") or "stream"),
                    "status": str(e.get("status") or "SYNCED"),
                })

    # Bars (Benchmark)
    bars = []
    if isinstance(vd.get("bars"), list):
        for b in vd["bars"][:5]:
            if isinstance(b, dict):
                bars.append({
                    "label": str(b.get("label") or b.get("name") or "Metric"),
                    "value": float(b.get("value") or 10),
                    "display": str(b.get("display") or b.get("value") or ""),
                    "color": str(b.get("color") or ""),
                    "is_winner": bool(b.get("is_winner", False)),
                })

    # Split comparison
    left_pts = [str(x) for x in (vd.get("left_points") or vd.get("left_items") or []) if str(x).strip()][:4]
    right_pts = [str(x) for x in (vd.get("right_points") or vd.get("right_items") or []) if str(x).strip()][:4]
    split_data = None
    if left_pts or right_pts or (vd.get("left_label") and vd.get("right_label")):
        split_data = {
            "left_label": str(vd.get("left_label") or vd.get("left_title") or "LEGACY"),
            "right_label": str(vd.get("right_label") or vd.get("right_title") or "MODERN"),
            "left_points": left_pts or ["High Lock Contention", "Manual Switchover"],
            "right_points": right_pts or ["Sub-Second Async Stream", "Zero Production Downtime"],
        }

    # Problem Alert / Dilemma
    alert_data = None
    if vd.get("problem_title") or vd.get("problem_desc") or vd.get("challenge"):
        alert_data = {
            "title": str(vd.get("problem_title") or title),
            "desc": str(vd.get("problem_desc") or ""),
            "challenge": str(vd.get("challenge") or vd.get("warning_box") or ""),
        }
        if not cards:
            for idx, txt in enumerate([alert_data["title"], alert_data["desc"][:70], alert_data["challenge"][:70]]):
                if txt.strip():
                    cards.append({"title": txt.strip(), "sub": "", "tag": f"RISK {idx+1}", "val": ""})

    # Telemetry / Gauge
    telemetry = vd.get("telemetry") if isinstance(vd.get("telemetry"), list) else []
    gauge_data = None
    if vd.get("main_value") or vd.get("gauge_percent") or telemetry:
        gauge_data = {
            "val": str(vd.get("main_value") or vd.get("value") or "99.99%"),
            "unit": str(vd.get("main_unit") or vd.get("label") or "LIVE TELEMETRY"),
            "pct": int(vd.get("gauge_percent") or vd.get("percent") or 92),
            "items": [{"label": str(t.get("label") or ""), "val": str(t.get("val") or t.get("value") or "")} for t in telemetry[:4] if isinstance(t, dict)],
        }

    # Code / SQL — never treat an SVG/PNG asset path (e.g. code_snippets/*.svg)
    # as executable source code; doing so forced every scene into terminal_sql
    # and printed internal filenames inside the rendered video.
    _raw_cs = str(vd.get("code_snippet") or "").strip()
    if re.search(r"^(code_snippets|assets|charts_graphs|scene_visuals)/|\.(svg|png|jpe?g|webp|json)$", _raw_cs, re.I):
        _raw_cs = ""
    code_snippet = str(vd.get("code_line") or _raw_cs or vd.get("command") or vd.get("sql") or "").strip()
    table_data = vd.get("table_data") if isinstance(vd.get("table_data"), dict) else None

    # Extract sequential voice-synced highlight beats from narration clauses
    clauses_vb = [p.strip() for p in re.split(r"[.!?\n;]+|\s+[—-]\s+|,\s+(?=[A-Za-z0-9])", narration) if len(p.strip()) > 6][:5]
    if len(clauses_vb) < 4:
        n_words = narration.split()
        if len(n_words) >= 12:
            step_w = max(3, len(n_words) // 4)
            clauses_vb = [" ".join(n_words[k:k + step_w]).strip(" ,.;:-") for k in range(0, len(n_words), step_w)][:4]
    raw_vbs = vd.get("voice_beats") if isinstance(vd.get("voice_beats"), list) else []
    voice_beats: List[Dict[str, str]] = []
    for vb_i, vb in enumerate(raw_vbs[:5]):
        if isinstance(vb, dict) and (vb.get("label") or vb.get("name")):
            voice_beats.append({"label": str(vb.get("label") or vb.get("name"))[:34], "sub": str(vb.get("sub") or "")[:64]})
    for vb_i, cl in enumerate(clauses_vb[:4]):
        if len(voice_beats) >= 4:
            break
        head = " ".join(cl.split()[:4]).strip(" ,.;:-")[:30]
        if head and not any(head.lower() in x["label"].lower() for x in voice_beats):
            voice_beats.append({"label": head, "sub": cl[:62]})

    # Top up sparse card lists (always 4-5 progressive stages so no Option 1 scene feels empty!)
    if not cards and not entries and not bars and not split_data and not code_snippet:
        for idx, vb in enumerate(voice_beats[:4]):
            cards.append({"title": vb["label"], "sub": vb["sub"] or f"Key Concept {idx+1}", "tag": f"{idx+1:02d}", "val": ""})
        if not cards:
            cards.append({"title": title, "sub": topic or "Technical Breakdown", "tag": "01", "val": ""})
    elif 0 < len(cards) < 4 and voice_beats:
        vb_idx = 0
        while len(cards) < 4 and vb_idx < len(voice_beats):
            vb = voice_beats[vb_idx]
            vb_idx += 1
            if any(vb["label"].lower() in c["title"].lower() for c in cards):
                continue
            cards.append({"title": vb["label"], "sub": vb["sub"], "tag": f"{len(cards)+1:02d}", "val": ""})

    var_seed = int(vd.get("_variation_seed") or 0)
    # Hero hook extraction: question, pills, stat badge (prevents blank hero cards)
    hook_q = str(vd.get("question") or vd.get("hook_question") or "").strip()
    hook_pills = [str(p).strip() for p in (vd.get("pills") or []) if str(p).strip()][:4]
    hook_sub = [str(s).strip() for s in (vd.get("sub_callouts") or []) if str(s).strip()][:3]
    hook_stat_val = str(vd.get("stat_value") or vd.get("stat_badge") or "").strip()
    hook_stat_lbl = str(vd.get("stat_label") or "").strip()
    if blocks:
        for blk in blocks:
            if not isinstance(blk, dict):
                continue
            bt = str(blk.get("type") or blk.get("block") or "").lower()
            if bt == "question_card" and not hook_q:
                hook_q = str(blk.get("text") or "").strip()
            elif bt == "pills" and not hook_pills:
                hook_pills = [str(p).strip() for p in (blk.get("items") or []) if str(p).strip()][:4]
    if not hook_pills and not hook_q and not hook_stat_val:
        for vb in voice_beats[:2]:
            if vb.get("label"):
                hook_pills.append(vb["label"])
                if len(hook_pills) >= 3:
                    break

    arch_hint = str(vd.get("archetype") or vd.get("option1_archetype") or scene.get("option1_archetype") or vtype).lower().strip()
    sub_variant = ""
    if arch_hint in ("web_hero_hook", "hero_hook"):
        archetype = "hero_hook"
        sub_variant = "web_hero_hook"
    elif arch_hint in _OPTION1_ARCH_FAMILY:
        sub_variant = arch_hint
        archetype = _OPTION1_ARCH_FAMILY[arch_hint]
    elif entries:
        archetype = "memory_wal"
        sub_variant = "web_memory_wal"
    elif bars:
        archetype = "benchmark"
        sub_variant = "web_benchmark_race"
    elif split_data:
        archetype = "split_vs"
        sub_variant = "web_split_vs"
    elif gauge_data:
        archetype = "telemetry"
        sub_variant = "web_telemetry_hud"
    elif code_snippet or table_data:
        archetype = "terminal_sql"
        sub_variant = "web_terminal_sql"
    elif alert_data and not (vd.get("satellites") or vd.get("nodes")):
        archetype = "alert_radar"
        sub_variant = "web_alert_radar"
    elif vtype == "svg_scene" or "svg" in arch_hint:
        svg_pool = [a for a in ZERO_TEMPLATE_50_ARCHETYPES if a.startswith("svg_")]
        sub_variant = svg_pool[(scene_idx - 1 + var_seed) % len(svg_pool)]
        archetype = _OPTION1_ARCH_FAMILY[sub_variant]
    elif vtype == "spatial_canvas" or "spatial" in arch_hint:
        sp_pool = [a for a in ZERO_TEMPLATE_50_ARCHETYPES if a.startswith("spatial_")]
        sub_variant = sp_pool[(scene_idx - 1 + var_seed) % len(sp_pool)]
        archetype = _OPTION1_ARCH_FAMILY[sub_variant]
    elif vd.get("satellites") or "mesh" in vtype or "hub" in vtype:
        archetype = "hub_mesh"
        sub_variant = "web_hub_mesh"
    else:
        cycle_variants = [a for a in ZERO_TEMPLATE_50_ARCHETYPES if a.startswith("web_")]
        sub_variant = cycle_variants[(scene_idx - 1 + var_seed * 3) % len(cycle_variants)]
        archetype = _OPTION1_ARCH_FAMILY.get(sub_variant, "pipeline_3d")

    return {
        "title": title,
        "badge": badge,
        "archetype": archetype,
        "sub_variant": sub_variant or archetype,
        "cards": cards[:5],
        "voice_beats": voice_beats[:5],
        "footer": str(vd.get("footer") or vd.get("summary") or (voice_beats[-1]["sub"] if voice_beats else "")).strip(),
        "entries": entries,
        "bars": bars,
        "winner_badge": str(vd.get("winner_badge") or "").strip(),
        "split": split_data,
        "alert": alert_data,
        "gauge": gauge_data,
        "stat_hero": stat_hero,
        "hero_hook": {"question": hook_q, "pills": hook_pills, "sub_callouts": hook_sub, "stat_value": hook_stat_val, "stat_label": hook_stat_lbl},
        "code": code_snippet,
        "command": str(vd.get("command") or "").strip(),
        "output": str(vd.get("output") or "").strip(),
        "table_data": table_data,
        "hub_name": str(vd.get("hub_name") or vd.get("center") or title[:24]),
    }


def _hud_overlay_snippet(
    width: int,
    height: int,
    scene_idx: int,
    total_scenes: int,
    world: Dict[str, Any],
    watermark: str,
) -> str:
    """Return the minimal non-visual hook for artifact animation.

    The old fixed AUDIO waveform, progress bar, and watermark HUD made every
    reel look like the same template. Scene content now owns its visual chrome.
    """
    return ""
    # Kept below for reference while older callers are migrated.
    cyan = _rgb_css(world["cyan"])
    emerald = _rgb_css(world["emerald"])
    text_col = _rgb_css(world["text"])
    card_bg = "rgba(255,255,255,0.90)" if world.get("is_light") else "rgba(15,23,42,0.86)"
    track_col = "rgba(15,23,42,0.16)" if world.get("is_light") else "rgba(255,255,255,0.14)"
    wm_json = json.dumps((watermark or "").strip())
    return f"""
<style>
#np-hud{{position:fixed;inset:0;pointer-events:none;z-index:9999;font-family:Inter,'Segoe UI',system-ui,sans-serif;}}
#np-track{{position:absolute;top:24px;left:40px;right:40px;height:6px;border-radius:4px;background:{track_col};overflow:hidden;}}
#np-fill{{height:100%;width:12%;border-radius:4px;background:linear-gradient(90deg,{cyan},{emerald});}}
#np-audio{{position:absolute;top:44px;left:40px;height:38px;padding:0 14px;border-radius:19px;background:{card_bg};border:2px solid {cyan};display:flex;align-items:center;gap:10px;box-shadow:0 4px 18px rgba(0,0,0,0.22);}}
#np-audio-lbl{{font-size:14px;font-weight:800;letter-spacing:0.04em;color:{cyan};}}
#np-bars{{display:flex;align-items:center;gap:4px;height:24px;}}
.np-bar{{width:4px;height:8px;border-radius:2px;background:{cyan};}}
#np-wm{{position:absolute;top:44px;right:36px;height:38px;padding:0 18px 0 14px;border-radius:19px;background:{card_bg};border:2px solid {cyan};display:flex;align-items:center;gap:9px;font-size:20px;font-weight:800;color:{text_col};box-shadow:0 4px 18px rgba(0,0,0,0.22);}}
#np-wm-dot{{width:9px;height:9px;border-radius:50%;background:{cyan};}}
</style>
<div id="np-hud">
  <div id="np-track"><div id="np-fill"></div></div>
  <div id="np-audio"><span id="np-audio-lbl">AUDIO</span><div id="np-bars"></div></div>
  <div id="np-wm"><span id="np-wm-dot"></span><span id="np-wm-txt"></span></div>
</div>
<script>
(function(){{
  const WM={wm_json}, SCI={scene_idx}, TOT={max(1,total_scenes)}, CYAN='{cyan}', EM='{emerald}';
  const wmEl=document.getElementById('np-wm'), wmTxt=document.getElementById('np-wm-txt');
  if(!WM) wmEl.style.display='none'; else wmTxt.textContent=WM;
  const barsHost=document.getElementById('np-bars');
  const bars=[];
  for(let i=0;i<12;i++){{const b=document.createElement('div');b.className='np-bar';barsHost.appendChild(b);bars.push(b);}}
  window.__npUpdateHud=function(p, curTime, energy){{
    const gp=Math.max(0.02, Math.min(1, ((SCI-1)+p)/TOT));
    const fill=document.getElementById('np-fill');
    if(fill) fill.style.width=(gp*100).toFixed(2)+'%';
    const e=Math.max(0.2, Math.min(1.0, energy||0.55));
    bars.forEach((b,bi)=>{{
      const phase=p*46.0 + bi*0.85;
      const amp=(0.35 + 0.65*Math.abs(Math.sin(phase)*Math.cos(phase*0.43)))*e;
      b.style.height=Math.max(5, Math.round(22*amp))+'px';
      b.style.background=(amp>0.55)?EM:CYAN;
    }});
  }};
}})();
</script>"""


def _build_default_webgl_html(
    scene: Dict[str, Any],
    world: Dict[str, Any],
    width: int,
    height: int,
    watermark: str,
    scene_idx: int = 1,
    total_scenes: int = 4,
) -> str:
    """
    Multi-Archetype Zero-Placeholder Bespoke HTML5 + Volumetric Shaded 3D Canvas + SVG Engine.
    - Reads ALL structured topic fields (NEVER outputs fake placeholder labels).
    - Keeps bottom subtitle zone (`y >= height - sub_reserve`) 100% collision-free!
    - Rotates completely distinct 3D/Diagram topologies across scenes.
    """
    payload = _extract_structured_scene_payload(scene, scene_idx)
    payload_json = json.dumps(payload, ensure_ascii=False)

    bg_top = _rgb_css(world["bg_top"])
    bg_bot = _rgb_css(world["bg_bot"])
    cyan = _rgb_css(world["cyan"])
    purple = _rgb_css(world["purple"])
    emerald = _rgb_css(world["emerald"])
    amber = _rgb_css(world["amber"])
    rose = _rgb_css(world["rose"])
    text_col = _rgb_css(world["text"])
    muted_col = _rgb_css(world["muted"])
    is_light = bool(world.get("is_light"))
    card_bg = "rgba(255,255,255,0.95)" if is_light else "rgba(15,23,42,0.88)"
    card_alt = "rgba(241,245,249,0.98)" if is_light else "rgba(24,35,58,0.94)"
    border_col = "rgba(71,85,105,0.34)" if is_light else "rgba(56,189,248,0.36)"
    sub_reserve = 500 if height >= 1600 else (180 if height >= 1000 else 140)
    hud_html = _hud_overlay_snippet(width, height, scene_idx, total_scenes, world, watermark)

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0;font-family:'Noto Sans Devanagari',Inter,'Segoe UI',system-ui,sans-serif;}}
body{{width:{width}px;height:{height}px;overflow:hidden;background:linear-gradient(168deg,{bg_top},{bg_bot});color:{text_col};position:relative;}}
svg{{overflow:hidden;max-width:100%;}}
canvas#bg3d{{position:absolute;inset:0;width:100%;height:100%;z-index:0;pointer-events:none;}}
.stage{{position:relative;z-index:2;padding:106px 64px {sub_reserve}px;height:100%;display:flex;flex-direction:column;gap:22px;perspective:1400px;}}
.hdr{{display:flex;flex-direction:column;gap:14px;flex-shrink:0;}}
.badge{{display:inline-flex;align-items:center;gap:11px;padding:9px 22px;border-radius:999px;border:2px solid {cyan};background:{card_bg};color:{cyan};font-weight:800;font-size:22px;width:max-content;letter-spacing:0.03em;box-shadow:0 0 26px {_rgba_css(world['cyan'],0.22)};}}
.dot{{width:11px;height:11px;border-radius:50%;background:{cyan};}}
h1{{font-size:48px;line-height:1.14;font-weight:900;letter-spacing:-0.02em;color:{text_col};}}
#mainMount{{flex:1;position:relative;display:flex;flex-direction:column;justify-content:flex-start;gap:22px;padding-top:16px;min-height:0;}}
.gcard{{background:{card_bg};backdrop-filter:blur(16px);border:2px solid {border_col};border-radius:24px;padding:24px 28px;color:{text_col};box-shadow:0 16px 38px rgba(0,0,0,0.18);position:relative;overflow:hidden;transform-style:preserve-3d;will-change:transform,opacity;transition:transform 0.28s cubic-bezier(0.22,1,0.36,1), opacity 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;}}
.gcard.active{{border-color:{cyan};box-shadow:0 0 38px {_rgba_css(world['cyan'],0.32)}, 0 18px 46px rgba(0,0,0,0.28);}}
#mainMount{{transition:transform 0.22s ease;}}
.pill-num{{min-width:56px;height:56px;border-radius:16px;background:linear-gradient(135deg,{cyan},{purple});color:#fff;font-size:24px;font-weight:900;display:flex;align-items:center;justify-content:center;flex-shrink:0;}}
.ctitle{{font-size:28px;font-weight:800;line-height:1.22;color:{text_col};}}
.csub{{font-size:21px;color:{muted_col};margin-top:6px;line-height:1.3;}}
.hero-footer{{margin-top:auto;padding:24px 28px;border-radius:24px;background:{card_alt};border:2px solid {emerald};color:{text_col};box-shadow:0 0 32px {_rgba_css(world['emerald'],0.20)};text-align:center;}}
.hero-num{{font-size:64px;font-weight:900;background:linear-gradient(90deg,{cyan},{emerald});-webkit-background-clip:text;-webkit-text-fill-color:transparent;line-height:1.05;}}
.term-box{{background:rgba(9,13,24,0.96);border:2px solid {cyan};border-radius:24px;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,0.38);color:#f8fafc;}}
.term-hdr{{display:flex;align-items:center;gap:10px;padding:16px 22px;background:rgba(30,41,59,0.82);border-bottom:1px solid rgba(148,163,184,0.28);}}
.tlight{{width:14px;height:14px;border-radius:50%;}}
.term-code{{padding:24px;font-family:'JetBrains Mono','Cascadia Code',Consolas,monospace;font-size:22px;line-height:1.5;color:#f1f5f9;white-space:pre-wrap;word-break:break-word;}}
.tbl-wrap{{width:100%;border-collapse:collapse;font-family:'JetBrains Mono',Consolas,monospace;font-size:20px;color:{text_col};}}
.tbl-wrap th{{text-align:left;padding:14px 16px;color:{emerald};border-bottom:2px solid {border_col};font-weight:800;}}
.tbl-wrap td{{padding:13px 16px;border-bottom:1px solid rgba(148,163,184,0.18);color:{text_col};}}
</style></head>
<body>
<canvas id="bg3d" width="{width}" height="{height}"></canvas>
{hud_html}
<div class="stage">
  <div class="hdr">
    <div class="badge"><span class="dot"></span><span id="badgeTxt"></span></div>
    <h1 id="titleTxt"></h1>
  </div>
  <div id="mainMount"></div>
</div>
<script>
const P={payload_json};
const PAL={{cyan:'{cyan}',purple:'{purple}',emerald:'{emerald}',amber:'{amber}',rose:'{rose}',text:'{text_col}',muted:'{muted_col}',cardAlt:'{card_alt}',cardBg:'{card_bg}'}};
const ACCENTS=[PAL.cyan,PAL.purple,PAL.emerald,PAL.amber,PAL.rose];
document.getElementById('titleTxt').textContent=P.title;
document.getElementById('badgeTxt').textContent=P.badge;
const mount=document.getElementById('mainMount');
const cv=document.getElementById('bg3d'), ctx=cv.getContext('2d');
const W={width}, H={height}, SUB_R={sub_reserve};

// ---------- VOLUMETRIC SHADED 3D MESH ENGINE ON CANVAS (Faceted Lit Solid Geometry!) ----------
function drawLitPoly3D(cx, cy, R, r, rotY, rotX, colA, colB, mode){{
  const faces=[];
  if(mode==='icosa'||mode==='hub'){{
    const phi=(1+Math.sqrt(5))/2;
    const rawV=[[-1,phi,0],[1,phi,0],[-1,-phi,0],[1,-phi,0],[0,-1,phi],[0,1,phi],[0,-1,-phi],[0,1,-phi],[phi,0,-1],[phi,0,1],[-phi,0,-1],[-phi,0,1]];
    const idx=[[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]];
    const rot=rawV.map(v=>{{
      const ln=Math.hypot(v[0],v[1],v[2]); let x=v[0]/ln,y=v[1]/ln,z=v[2]/ln;
      let x1=x*Math.cos(rotY)-z*Math.sin(rotY), z1=x*Math.sin(rotY)+z*Math.cos(rotY);
      let y2=y*Math.cos(rotX)-z1*Math.sin(rotX), z2=y*Math.sin(rotX)+z1*Math.cos(rotX);
      return [x1,y2,z2];
    }});
    idx.forEach(f=>{{
      const a=rot[f[0]], b=rot[f[1]], c=rot[f[2]];
      const ux=b[0]-a[0], uy=b[1]-a[1], uz=b[2]-a[2];
      const vx=c[0]-a[0], vy=c[1]-a[1], vz=c[2]-a[2];
      const nx=uy*vz-uz*vy, ny=uz*vx-ux*vz, nz=ux*vy-uy*vx;
      if(nz>0){{
        const nln=Math.hypot(nx,ny,nz)||1;
        const lum=Math.max(0.18, Math.min(1.0, (0.45*(-nx/nln)+0.55*(-ny/nln)+0.7*(nz/nln))));
        faces.push({{z:(a[2]+b[2]+c[2])/3, lum, pts:[a,b,c].map(pt=>{{const s=R/(1-pt[2]*0.28);return [cx+pt[0]*s, cy+pt[1]*s];}})}});
      }}
    }});
  }} else {{
    // Shaded 3D Torus Solid Facets (NOT empty thin wires!)
    const nu=18, nv=10;
    for(let u=0;u<nu;u++){{
      for(let v=0;v<nv;v++){{
        const ring=[ [u,v],[u+1,v],[u+1,v+1],[u,v+1] ].map(uv=>{{
          const th=(uv[0]%nu)*Math.PI*2/nu, ph=(uv[1]%nv)*Math.PI*2/nv;
          let x=(R+r*Math.cos(ph))*Math.cos(th), y=r*Math.sin(ph), z=(R+r*Math.cos(ph))*Math.sin(th);
          let x1=x*Math.cos(rotY)-z*Math.sin(rotY), z1=x*Math.sin(rotY)+z*Math.cos(rotY);
          let y2=y*Math.cos(rotX)-z1*Math.sin(rotX), z2=y*Math.sin(rotX)+z1*Math.cos(rotX);
          const sc=1100/(1100-z2*0.65);
          return [cx+x1*sc, cy+y2*sc, z2];
        }});
        const zAvg=(ring[0][2]+ring[1][2]+ring[2][2]+ring[3][2])/4;
        if(zAvg>-R*0.65){{
          const lum=Math.max(0.18, Math.min(1.0, 0.45+0.55*(zAvg/(R+r))));
          faces.push({{z:zAvg, lum, pts:ring.map(p=>[p[0],p[1]]), alt:u%2===0}});
        }}
      }}
    }}
  }}
  faces.sort((a,b)=>a.z-b.z);
  faces.forEach(fc=>{{
    ctx.beginPath();
    fc.pts.forEach((pt,i)=>i===0?ctx.moveTo(pt[0],pt[1]):ctx.lineTo(pt[0],pt[1]));
    ctx.closePath();
    ctx.fillStyle=fc.alt===false?colB:colA;
    ctx.globalAlpha=0.07+0.13*fc.lum;
    ctx.fill();
    ctx.strokeStyle=fc.alt===false?colB:colA;
    ctx.globalAlpha=0.11+0.17*fc.lum;
    ctx.lineWidth=1.2;
    ctx.stroke();
  }});
  ctx.globalAlpha=1;
}}

let animNodes=[];
function renderArchetype(){{
  mount.innerHTML=''; animNodes=[];
  const arch=P.archetype;

  if(arch==='hero_hook'&&P.hero_hook&&(P.hero_hook.pills.length||P.hero_hook.question||P.hero_hook.stat_value)){{
    const hh=P.hero_hook;
    if(hh.question){{
      const q=document.createElement('div'); q.className='gcard active';
      q.innerHTML=`<div style="display:flex;align-items:center;gap:14px;"><span class="pill-num" style="min-width:48px;height:48px;font-size:22px;background:${{PAL.rose}}">?</span><div class="ctitle" style="font-size:34px;">${{hh.question}}</div></div>`;
      mount.appendChild(q); animNodes.push(q);
    }}
    if(hh.pills.length){{
      const pr=document.createElement('div'); pr.style.cssText='display:flex;flex-wrap:wrap;gap:14px;';
      hh.pills.forEach((p,i)=>{{
        const col=ACCENTS[i%ACCENTS.length];
        const pl=document.createElement('div'); pl.className='gcard'; pl.style.cssText=`border-color:${{col}};padding:14px 22px;border-radius:999px;`;
        pl.innerHTML=`<span style="font-weight:900;font-size:21px;color:${{col}}">${{p}}</span>`;
        pr.appendChild(pl); animNodes.push(pl);
      }});
      mount.appendChild(pr);
    }}
    if(hh.sub_callouts.length){{
      hh.sub_callouts.forEach((s,i)=>{{
        const sc=document.createElement('div'); sc.className='gcard'; sc.style.borderColor=ACCENTS[(i+2)%ACCENTS.length];
        sc.innerHTML=`<div class="ctitle" style="font-size:22px;">${{s}}</div>`;
        mount.appendChild(sc); animNodes.push(sc);
      }});
    }}
    if(hh.stat_value){{
      const sb=document.createElement('div'); sb.className='hero-footer';
      sb.innerHTML=`<div class="hero-num">${{hh.stat_value}}</div>${{hh.stat_label?`<div style="font-size:22px;font-weight:800;color:${{PAL.cyan}};margin-top:8px;">${{hh.stat_label}}</div>`:''}}`;
      mount.appendChild(sb);
    }}
  }} else if(arch==='memory_wal'){{
    const hdrCard=document.createElement('div'); hdrCard.className='gcard active';
    hdrCard.innerHTML=`<div style="display:flex;justify-content:space-between;align-items:center;"><span style="font-weight:900;font-size:24px;color:${{PAL.cyan}}">${{P.title||'Live Data Stream'}}</span><span id="walCur" style="font-family:monospace;font-size:22px;color:${{PAL.emerald}};font-weight:800">${{P.status||'ACTIVE'}}</span></div><div style="height:14px;border-radius:8px;background:rgba(255,255,255,0.08);margin-top:14px;overflow:hidden;"><div id="walBar" style="height:100%;width:15%;background:linear-gradient(90deg,${{PAL.cyan}},${{PAL.emerald}});border-radius:8px;"></div></div>`;
    mount.appendChild(hdrCard);
    const list=P.entries.length?P.entries:[{{addr:'0x00A1',op:'COMMIT STREAM',table:'events',status:'REPLICATED'}}];
    list.forEach((e,i)=>{{
      const col=e.status.includes('REP')||e.status.includes('SYNC')?PAL.emerald:(e.status.includes('TRANS')?PAL.amber:PAL.cyan);
      const el=document.createElement('div'); el.className='gcard';
      el.innerHTML=`<div style="display:flex;align-items:center;justify-content:space-between;gap:16px;"><span style="padding:10px 16px;border-radius:12px;background:rgba(56,189,248,0.14);border:1.5px solid ${{col}};font-family:monospace;font-weight:900;font-size:22px;color:${{col}}">${{e.addr}}</span><div style="flex:1;"><div class="ctitle">${{e.op}}</div><div class="csub" style="font-family:monospace">TABLE: ${{e.table}}</div></div><span style="padding:8px 16px;border-radius:999px;background:rgba(16,185,129,0.14);border:1.5px solid ${{col}};font-weight:800;font-size:18px;color:${{col}}">${{e.status}}</span></div>`;
      mount.appendChild(el); animNodes.push(el);
    }});
    const ft=document.createElement('div'); ft.className='hero-footer';
    ft.innerHTML=`<div style="font-size:24px;color:${{PAL.emerald}};font-weight:900;">${{P.footer||P.sub_variant||P.title||'Live sequence'}}</div>`;
    mount.appendChild(ft);
  }} else if(arch==='benchmark'){{
    const bars=P.bars.length?P.bars:[{{label:P.title,value:100,display:'100%',is_winner:true}}];
    const maxV=Math.max(...bars.map(b=>Math.max(1,b.value)));
    const winnerBar=bars.find(b=>b.is_winner)||bars[bars.length-1];
    bars.forEach((b,i)=>{{
      const col=b.is_winner?PAL.emerald:(b.color||(i===0?PAL.rose:(i===1?PAL.amber:PAL.purple)));
      const pct=Math.max(10, Math.round((b.value/maxV)*100));
      const el=document.createElement('div'); el.className='gcard'+(b.is_winner?' active':'');
      el.style.borderColor=col;
      el.innerHTML=`<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;"><span class="ctitle" style="color:${{b.is_winner?PAL.emerald:PAL.text}}">${{b.is_winner?'✓ ':''}}${{b.label}}</span><span style="font-size:28px;font-weight:900;color:${{col}}">${{b.display||b.value}}</span></div><div style="height:30px;border-radius:14px;background:rgba(255,255,255,0.08);overflow:hidden;"><div data-bw="${{pct}}" class="bm-fill" style="height:100%;width:6%;border-radius:14px;background:${{col}};box-shadow:0 0 22px ${{col}};"></div></div>`;
      mount.appendChild(el); animNodes.push(el);
    }});
    const ratio=maxV>0&&winnerBar.value>0&&winnerBar.value<maxV?Math.round(maxV/winnerBar.value):0;
    const badgeTxt=P.winner_badge||(ratio>=2?`${{ratio}}x ${{P.metric_label||'relative gain'}}`:(P.footer||P.title||'Comparison'));
    const hero=document.createElement('div'); hero.className='hero-footer';
    hero.innerHTML=`<div class="hero-num">${{badgeTxt}}</div><div style="font-size:24px;color:${{PAL.text}};font-weight:700;margin-top:8px;">Winner: ${{winnerBar.label}} (${{winnerBar.display||winnerBar.value}})</div>`;
    mount.appendChild(hero);
  }} else if(arch==='split_vs'&&P.split){{
    const row=document.createElement('div'); row.style.cssText='display:grid;grid-template-columns:1fr 1fr;gap:22px;align-items:stretch;';
    const makeCol=(lbl,pts,col,win)=>{{
      const c=document.createElement('div'); c.className='gcard'+(win?' active':'');
      c.style.borderColor=col;
      c.innerHTML=`<div style="text-align:center;font-size:28px;font-weight:900;color:${{col}};padding-bottom:16px;border-bottom:2px solid ${{col}}33;margin-bottom:18px;">${{lbl}}</div>`+pts.map(pt=>`<div style="display:flex;align-items:flex-start;gap:12px;margin-bottom:18px;font-size:23px;line-height:1.35;"><span style="color:${{col}};font-weight:900;">${{win?'✔':'✖'}}</span><span>${{pt}}</span></div>`).join('');
      return c;
    }};
    const cL=makeCol(P.split.left_label,P.split.left_points,PAL.rose,false);
    const cR=makeCol(P.split.right_label,P.split.right_points,PAL.emerald,true);
    row.appendChild(cL); row.appendChild(cR); mount.appendChild(row); animNodes.push(cL,cR);
    const vs=document.createElement('div'); vs.className='hero-footer'; vs.innerHTML=`<div style="font-size:26px;font-weight:900;color:${{PAL.amber}}">${{P.footer||P.sub_variant||P.title||'Scene comparison'}}</div>`;
    mount.appendChild(vs);
  }} else if(arch==='terminal_sql'){{
    const tb=document.createElement('div'); tb.className='term-box';
    const cmdLine=P.command?('$ '+P.command+'\\n\\n'):'';
    tb.innerHTML=`<div class="term-hdr"><span class="tlight" style="background:#f43f5e"></span><span class="tlight" style="background:#f59e0b"></span><span class="tlight" style="background:#10b981"></span><span style="margin-left:10px;font-family:monospace;font-size:20px;color:${{PAL.muted}}">studio_runtime.sh</span></div><div class="term-code" id="termTxt"></div>`;
    mount.appendChild(tb); window.__fullTermText=(cmdLine+(P.code||'// Ready')).slice(0,520);
    if(P.table_data&&P.table_data.headers){{
      const tc=document.createElement('div'); tc.className='gcard active';
      const ths=P.table_data.headers.map(h=>`<th>${{h}}</th>`).join('');
      const trs=(P.table_data.rows||[]).slice(0,4).map(r=>`<tr>${{r.map(v=>`<td>${{v}}</td>`).join('')}}</tr>`).join('');
      tc.innerHTML=`<table class="tbl-wrap"><thead><tr>${{ths}}</tr></thead><tbody>${{trs}}</tbody></table>`;
      mount.appendChild(tc); animNodes.push(tc);
    }} else if(P.output){{
      const oc=document.createElement('div'); oc.className='hero-footer';
      oc.innerHTML=`<div style="font-family:monospace;font-size:23px;color:${{PAL.emerald}};font-weight:700;">STDOUT → ${{P.output}}</div>`;
      mount.appendChild(oc);
    }}
  }} else if(arch==='alert_radar'&&P.alert){{
    const radBox=document.createElement('div'); radBox.className='gcard'; radBox.style.cssText='height:540px;display:flex;align-items:center;justify-content:center;padding:12px;';
    radBox.innerHTML=`<svg id="radSvg" viewBox="0 0 880 500" width="100%" height="100%"><defs><linearGradient id="sw" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="${{PAL.rose}}" stop-opacity="0.45"/><stop offset="100%" stop-color="${{PAL.cyan}}" stop-opacity="0.02"/></linearGradient></defs><circle cx="440" cy="250" r="85" fill="none" stroke="${{PAL.rose}}" stroke-opacity="0.45" stroke-width="2.5"/><circle cx="440" cy="250" r="155" fill="none" stroke="${{PAL.rose}}" stroke-opacity="0.34" stroke-width="2.5"/><circle cx="440" cy="250" r="220" fill="none" stroke="${{PAL.rose}}" stroke-opacity="0.24" stroke-width="2.5"/><path id="radCone" d="M440 250 L660 250 A220 220 0 0 1 605 395 Z" fill="url(#sw)"/><line id="radBeam" x1="440" y1="250" x2="660" y2="250" stroke="${{PAL.cyan}}" stroke-width="4" stroke-linecap="round"/><g id="radBlips"></g></svg>`;
    mount.appendChild(radBox);
    const blipsEl=radBox.querySelector('#radBlips');
    const bPts=[[295,155],[605,165],[315,355],[585,350]];
    (P.cards.length?P.cards:[{{title:P.alert.title}}]).slice(0,4).forEach((c,i)=>{{
      const pt=bPts[i%bPts.length];
      blipsEl.innerHTML+=`<circle cx="${{pt[0]}}" cy="${{pt[1]}}" r="12" fill="${{PAL.rose}}"/><circle cx="${{pt[0]}}" cy="${{pt[1]}}" r="24" fill="none" stroke="${{PAL.rose}}" stroke-opacity="0.6" stroke-width="2"/><rect x="${{pt[0]-95}}" y="${{pt[1]+20}}" width="190" height="34" rx="17" fill="${{PAL.cardAlt}}" stroke="${{PAL.amber}}" stroke-width="1.5"/><text x="${{pt[0]}}" y="${{pt[1]+43}}" text-anchor="middle" fill="${{PAL.text}}" font-size="16" font-weight="800">${{(c.title||'').slice(0,18)}}</text>`;
    }});
    const ac=document.createElement('div'); ac.className='gcard active'; ac.style.borderColor=PAL.rose;
    ac.innerHTML=`<div style="font-size:28px;font-weight:900;color:${{PAL.rose}};margin-bottom:10px;">⚠ ${{P.alert.title}}</div>${{P.alert.desc?`<div style="font-size:22px;line-height:1.4;margin-bottom:14px;">${{P.alert.desc}}</div>`:''}}${{P.alert.challenge?`<div style="padding:14px 18px;border-radius:14px;background:rgba(56,189,248,0.12);border:1.5px solid ${{PAL.cyan}};font-size:22px;font-weight:800;color:${{PAL.cyan}}">→ ${{P.alert.challenge}}</div>`:''}}`;
    mount.appendChild(ac); animNodes.push(ac);
  }} else if(arch==='telemetry'&&P.gauge){{
    const gc=document.createElement('div'); gc.className='gcard active'; gc.style.textAlign='center';
    gc.innerHTML=`<svg viewBox="0 0 420 260" width="420" height="260"><path d="M 60 220 A 150 150 0 1 1 360 220" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="26" stroke-linecap="round"/><path id="gArc" d="M 60 220 A 150 150 0 1 1 360 220" fill="none" stroke="${{PAL.emerald}}" stroke-width="26" stroke-linecap="round" stroke-dasharray="680" stroke-dashoffset="680"/></svg><div style="margin-top:-135px;margin-bottom:45px;"><div class="hero-num">${{P.gauge.val}}</div><div style="font-size:22px;font-weight:800;color:${{PAL.cyan}};margin-top:8px;">${{P.gauge.unit}}</div></div>`;
    mount.appendChild(gc);
    const grid=document.createElement('div'); grid.style.cssText='display:grid;grid-template-columns:repeat(3,1fr);gap:16px;';
    (P.gauge.items.length?P.gauge.items:(P.cards||[]).slice(0,3)).slice(0,3).forEach((m,i)=>{{
      const mc=document.createElement('div'); mc.className='gcard'; mc.style.textAlign='center';
      mc.innerHTML=`<div style="font-size:32px;font-weight:900;color:${{ACCENTS[i%ACCENTS.length]}}">${{m.val}}</div><div style="font-size:18px;font-weight:700;color:${{PAL.muted}};margin-top:8px;">${{m.label}}</div>`;
      grid.appendChild(mc); animNodes.push(mc);
    }});
    mount.appendChild(grid);
  }} else if(arch==='hub_mesh'||arch==='orbit_nodes'||arch==='spatial_constellation'){{
    const topo=document.createElement('div'); topo.className='gcard active'; topo.style.cssText='padding:26px;text-align:center;';
    const hdrTxt=arch==='spatial_constellation'?'✧ SPATIAL CONSTELLATION: ':'✦ CORE HUB: ';
    topo.innerHTML=`<div style="font-size:26px;font-weight:900;color:${{PAL.cyan}};margin-bottom:18px;">${{hdrTxt}}${{P.hub_name}}</div><div id="satGrid" style="display:grid;grid-template-columns:1fr 1fr;gap:18px;text-align:left;"></div>`;
    mount.appendChild(topo);
    const sg=topo.querySelector('#satGrid');
    P.cards.forEach((c,i)=>{{
      const col=ACCENTS[i%ACCENTS.length];
      const sc=document.createElement('div'); sc.className='gcard'; sc.style.borderColor=col;
      sc.innerHTML=`<div style="display:flex;align-items:center;gap:12px;"><span class="pill-num" style="min-width:44px;height:44px;font-size:20px;background:${{col}}">${{i+1}}</span><div><div style="font-size:23px;font-weight:800;">${{c.title}}</div>${{c.sub?`<div style="font-size:18px;color:${{PAL.muted}};margin-top:4px;">${{c.sub}}</div>`:''}}</div></div>`;
      sg.appendChild(sc); animNodes.push(sc);
    }});
    const ft=document.createElement('div'); ft.className='hero-footer';
    ft.innerHTML=`<div style="font-size:24px;color:${{PAL.emerald}};font-weight:900;">${{P.footer||P.sub_variant||P.title||'Live data flow'}}</div>`;
    mount.appendChild(ft);
  }} else if(arch==='svg_blueprint'||arch==='svg_sequence'||arch==='svg_rings'||arch==='fsm_cycle'){{
    const svgBox=document.createElement('div'); svgBox.className='gcard active'; svgBox.style.cssText='padding:18px;';
    const list=P.cards.slice(0,4);
    let inner='';
    if(arch==='svg_rings'||arch==='fsm_cycle'){{
      inner=`<svg viewBox="0 0 880 420" width="100%" height="380"><circle cx="440" cy="210" r="165" fill="none" stroke="${{PAL.cyan}}" stroke-opacity="0.32" stroke-width="3" stroke-dasharray="10 8"/><circle cx="440" cy="210" r="105" fill="none" stroke="${{PAL.purple}}" stroke-opacity="0.38" stroke-width="2.5"/><text x="440" y="216" text-anchor="middle" fill="${{PAL.text}}" font-size="22" font-weight="900">${{P.hub_name.slice(0,18)}}</text></svg>`;
    }} else if(arch==='svg_sequence'){{
      const xs=[160,440,720];
      const lines=xs.map((x,i)=>`<line x1="${{x}}" y1="30" x2="${{x}}" y2="380" stroke="${{ACCENTS[i%ACCENTS.length]}}" stroke-width="3" stroke-dasharray="8 6"/>`).join('');
      const arrows=list.map((c,i)=>`<line x1="${{xs[i%2]}}" y1="${{90+i*75}}" x2="${{xs[1+((i+1)%2)]}}" y2="${{90+i*75}}" stroke="${{ACCENTS[i%ACCENTS.length]}}" stroke-width="4"/><text x="440" y="${{80+i*75}}" text-anchor="middle" fill="${{PAL.text}}" font-size="18" font-weight="800">${{(c.title||'Step').slice(0,26)}}</text>`).join('');
      inner=`<svg viewBox="0 0 880 400" width="100%" height="360">${{lines}}${{arrows}}</svg>`;
    }} else {{
      const paths=list.map((c,i)=>`<rect x="${{70+(i%2)*400}}" y="${{40+Math.floor(i/2)*180}}" width="340" height="120" rx="18" fill="${{PAL.cardBg}}" stroke="${{ACCENTS[i%ACCENTS.length]}}" stroke-width="2.5"/><text x="${{240+(i%2)*400}}" y="${{96+Math.floor(i/2)*180}}" text-anchor="middle" fill="${{PAL.text}}" font-size="20" font-weight="800">${{(c.title||P.title||'Node').slice(0,22)}}</text><text x="${{240+(i%2)*400}}" y="${{128+Math.floor(i/2)*180}}" text-anchor="middle" fill="${{ACCENTS[i%ACCENTS.length]}}" font-size="15" font-weight="700">${{(c.sub||P.sub_variant||'Flow').slice(0,26)}}</text>`).join('');
      inner=`<svg viewBox="0 0 880 390" width="100%" height="350"><line x1="240" y1="160" x2="640" y2="220" stroke="${{PAL.cyan}}" stroke-width="3" stroke-dasharray="8 6"/>${{paths}}</svg>`;
    }}
    svgBox.innerHTML=inner; mount.appendChild(svgBox); animNodes.push(svgBox);
    list.slice(0,3).forEach((c,i)=>{{
      const col=ACCENTS[i%ACCENTS.length];
      const sc=document.createElement('div'); sc.className='gcard'; sc.style.borderColor=col;
      sc.innerHTML=`<div style="display:flex;align-items:center;gap:16px;"><div class="pill-num" style="background:${{col}}">${{c.tag||('0'+(i+1))}}</div><div><div class="ctitle">${{c.title}}</div>${{c.sub?`<div class="csub">${{c.sub}}</div>`:''}}</div></div>`;
      mount.appendChild(sc); animNodes.push(sc);
    }});
  }} else if(arch==='flame_bars'||arch==='waterfall_spans'||arch==='pyramid_tiers'){{
    P.cards.slice(0,5).forEach((c,i)=>{{
      const col=ACCENTS[i%ACCENTS.length];
      const wPct=arch==='pyramid_tiers'?(54+i*11):(100-i*14);
      const marginL=arch==='waterfall_spans'?(i*8):0;
      const el=document.createElement('div'); el.className='gcard';
      el.style.cssText=`width:${{wPct}}%;margin-left:${{marginL}}%;align-self:${{arch==='pyramid_tiers'?'center':'stretch'}};border-color:${{col}};`;
      el.innerHTML=`<div style="display:flex;justify-content:space-between;align-items:center;gap:14px;"><div><div class="ctitle" style="color:${{col}}">${{c.title}}</div>${{c.sub?`<div class="csub">${{c.sub}}</div>`:''}}</div><span style="font-family:monospace;font-weight:900;color:${{PAL.text}}">${{c.val||((wPct)+'%')}}</span></div>`;
      mount.appendChild(el); animNodes.push(el);
    }});
  }} else if(arch==='matrix_grid'){{
    const grid=document.createElement('div'); grid.style.cssText='display:grid;grid-template-columns:1fr 1fr;gap:18px;';
    P.cards.slice(0,4).forEach((c,i)=>{{
      const col=ACCENTS[i%ACCENTS.length];
      const el=document.createElement('div'); el.className='gcard'; el.style.borderColor=col;
      el.innerHTML=`<span style="display:inline-block;padding:6px 12px;border-radius:999px;background:${{col}}22;color:${{col}};font-weight:900;font-size:17px;margin-bottom:10px;">CELL 0${{i+1}}</span><div class="ctitle">${{c.title}}</div>${{c.sub?`<div class="csub">${{c.sub}}</div>`:''}}`;
      grid.appendChild(el); animNodes.push(el);
    }});
    mount.appendChild(grid);
  }} else if(arch==='spatial_stack'){{
    P.cards.slice(0,4).forEach((c,i)=>{{
      const col=ACCENTS[i%ACCENTS.length];
      const el=document.createElement('div'); el.className='gcard'+(i===0?' active':'');
      el.style.cssText=`border-color:${{col}};transform:perspective(900px) rotateX(6deg) translateX(${{(i%2===0?-10:10)}}px);`;
      el.innerHTML=`<div style="display:flex;align-items:center;gap:18px;"><div class="pill-num" style="background:${{col}}">L${{i+1}}</div><div><div class="ctitle">${{c.title}}</div>${{c.sub?`<div class="csub">${{c.sub}}</div>`:''}}</div></div>`;
      mount.appendChild(el); animNodes.push(el);
    }});
  }} else if(arch==='dual_topology'){{
    const half=Math.max(2, Math.ceil(P.cards.length/2));
    const pa=P.cards.slice(0,half), pb=P.cards.slice(half);
    const boxA=document.createElement('div'); boxA.className='gcard'; boxA.style.cssText=`border-color:${{PAL.cyan}};padding:18px;`;
    boxA.innerHTML=`<div style="font-size:17px;font-weight:900;color:${{PAL.cyan}};margin-bottom:12px;">▲ CONTROL / INGRESS PLANE</div><div id="plAGrid" style="display:grid;grid-template-columns:repeat(${{Math.min(3,pa.length)}},1fr);gap:12px;"></div>`;
    mount.appendChild(boxA);
    const gA=boxA.querySelector('#plAGrid');
    pa.forEach((c,i)=>{{
      const col=ACCENTS[i%ACCENTS.length];
      const el=document.createElement('div'); el.className='gcard'; el.style.cssText=`padding:14px;border-color:${{col}};`;
      el.innerHTML=`<div class="pill-num" style="min-width:34px;height:34px;font-size:16px;background:${{col}};margin-bottom:8px;">A${{i+1}}</div><div class="ctitle" style="font-size:20px;">${{c.title}}</div>${{c.sub?`<div class="csub" style="font-size:15px;">${{c.sub}}</div>`:''}}`;
      gA.appendChild(el); animNodes.push(el);
    }});
    const br=document.createElement('div'); br.style.cssText='display:flex;justify-content:center;align-items:center;height:36px;';
    br.innerHTML=`<svg viewBox="0 0 320 36" width="320" height="36"><line x1="160" y1="0" x2="160" y2="36" stroke="${{PAL.emerald}}" stroke-width="4" stroke-dasharray="6 4"/></svg>`;
    mount.appendChild(br);
    const boxB=document.createElement('div'); boxB.className='gcard'; boxB.style.cssText=`border-color:${{PAL.purple}};padding:18px;`;
    boxB.innerHTML=`<div style="font-size:17px;font-weight:900;color:${{PAL.purple}};margin-bottom:12px;">▼ EXECUTION / STORAGE PLANE</div><div id="plBGrid" style="display:grid;grid-template-columns:repeat(${{Math.min(3,Math.max(2,pb.length))}},1fr);gap:12px;"></div>`;
    mount.appendChild(boxB);
    const gB=boxB.querySelector('#plBGrid');
    (pb.length?pb:(P.cards.length?P.cards:[{{title:P.title||'Output',sub:P.sub_variant||'Ready'}}])).forEach((c,j)=>{{
      const col=ACCENTS[(j+2)%ACCENTS.length];
      const el=document.createElement('div'); el.className='gcard'; el.style.cssText=`padding:14px;border-color:${{col}};`;
      el.innerHTML=`<div class="pill-num" style="min-width:34px;height:34px;font-size:16px;background:${{col}};margin-bottom:8px;">B${{j+1}}</div><div class="ctitle" style="font-size:20px;">${{c.title}}</div>${{c.sub?`<div class="csub" style="font-size:15px;">${{c.sub}}</div>`:''}}`;
      gB.appendChild(el); animNodes.push(el);
    }});
  }} else {{
    // Interactive Glowing Bezier Pipeline / Bento Stages (Default Zero-Template Multi-Card Flow)
    P.cards.forEach((c,i)=>{{
      const col=ACCENTS[i%ACCENTS.length];
      const el=document.createElement('div'); el.className='gcard';
      el.innerHTML=`<div style="display:flex;align-items:center;gap:20px;"><div class="pill-num" style="background:linear-gradient(135deg,${{col}},${{ACCENTS[(i+1)%ACCENTS.length]}})">${{c.tag||('0'+(i+1))}}</div><div style="flex:1;"><div class="ctitle">${{c.title}}</div>${{c.sub?`<div class="csub">${{c.sub}}</div>`:''}}</div>${{c.val?`<span style="padding:8px 16px;border-radius:999px;border:1.5px solid ${{col}};font-weight:800;font-size:20px;color:${{col}}">${{c.val}}</span>`:''}}</div>`;
      mount.appendChild(el); animNodes.push(el);
      if(i < P.cards.length - 1){{
        const ln=document.createElement('div');
        ln.style.cssText='display:flex;justify-content:center;align-items:center;height:24px;';
        ln.innerHTML=`<svg viewBox="0 0 120 24" width="120" height="24"><line x1="60" y1="0" x2="60" y2="24" stroke="${{col}}" stroke-width="3" stroke-linecap="round"/></svg>`;
        mount.appendChild(ln);
      }}
    }});
    const ft=document.createElement('div'); ft.className='hero-footer';
    const ftSummary=P.footer||(P.cards.length?`${{P.cards[0].title}} → ${{P.cards[P.cards.length-1].title}}`:P.title);
    ft.innerHTML=`<div style="font-size:23px;color:${{PAL.emerald}};font-weight:900;">${{ftSummary}}</div>`;
    mount.appendChild(ft);
  }}
  // Only append compact Voice-Synced Breakdown grid when primary archetype has <=2 cards and is not already a full-stage diagram/chart/mesh
  window.__beatNodes=[];
  const _NO_EXTRA_GRID = new Set([
    'pipeline_3d','bento_layers','matrix_grid','hub_mesh','spatial_constellation',
    'dual_topology','telemetry','svg_rings','svg_sequence','svg_blueprint',
    'pyramid_tiers','waterfall_spans','flame_bars','fsm_cycle','split_vs','alert_radar','benchmark','hero_hook'
  ]);
  if(Array.isArray(P.voice_beats)&&P.voice_beats.length>=3&&!_NO_EXTRA_GRID.has(P.archetype)&&animNodes.length<=2){{
    const wrap=document.createElement('div');
    wrap.id='voiceBeatsGrid';
    wrap.style.cssText='display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:6px;';
    P.voice_beats.slice(0,4).forEach((bt,bi)=>{{
      const bcol=ACCENTS[bi%ACCENTS.length];
      const bc=document.createElement('div'); bc.className='gcard'; bc.style.cssText=`padding:16px 18px;border-color:${{bcol}};opacity:0;`;
      bc.innerHTML=`<div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;"><span class="pill-num" style="min-width:34px;height:34px;font-size:16px;background:${{bcol}};">0${{bi+1}}</span><div class="bt-title" style="font-size:20px;font-weight:800;color:${{PAL.text}};line-height:1.2;">${{(bt.label||'').slice(0,32)}}</div></div><div class="bt-sub" style="font-size:16px;color:${{PAL.muted}};line-height:1.25;">${{(bt.sub||'').slice(0,62)}}</div>`;
      wrap.appendChild(bc); window.__beatNodes.push(bc);
    }});
    mount.appendChild(wrap);
  }}
}}
renderArchetype();

window.__setStudioProgress=function(p, curTime, energy, gates, curWord, fxLabel, actStage){{
  if(window.__npUpdateHud) window.__npUpdateHud(p, curTime, energy);
  ctx.clearRect(0,0,W,H);
  // Subtle Volumetric Shaded 3D Backdrop Sphere/Torus centered harmoniously behind the glass stage
  drawLitPoly3D(W*0.5, Math.round(H*0.52), 255, 78, p*Math.PI*2.0, 0.55, '{_rgba_css(world["cyan"],0.5)}', '{_rgba_css(world["purple"],0.5)}', P.archetype==='hub_mesh'?'icosa':'torus');

  const nCards=Math.max(1, animNodes.length);
  const activeIdx=(typeof actStage==='number'&&actStage>=0)?Math.min(nCards-1,actStage):Math.min(nCards-1, Math.floor(Math.max(0, Math.min(0.999, p))*nCards));
  const hasGates=Array.isArray(gates)&&gates.length>0;
  animNodes.forEach((el,i)=>{{
    const st=0.04+(i/nCards)*0.70;
    const g=hasGates?gates[Math.min(gates.length-1,i)]:Math.max(0,Math.min(1,(p-st)/0.22));
    const easeBox=1-Math.pow(1-Math.min(1,g/0.48),3);
    const easeTitle=Math.max(0,Math.min(1,(g-0.24)/0.44));
    const easeSub=Math.max(0,Math.min(1,(g-0.44)/0.50));
    const dim=(p>0.05 && g>0.7 && i!==activeIdx)?0.72:1.0;
    const isActNode=(i===activeIdx && p>0.04 && p<0.94);
    el.style.opacity=(easeBox*dim);
    const scMorph=isActNode?(1.038):(0.94+0.05*easeBox);
    const tiltY=((p-0.5)*7)+(isActNode?2:0);
    const tiltX=Math.sin((p+i*0.17)*Math.PI*2)*2.4;
    el.style.transform=`perspective(1400px) translateY(${{(1-easeBox)*26}}px) rotateX(${{tiltX.toFixed(2)}}deg) rotateY(${{tiltY.toFixed(2)}}deg) translateZ(${{isActNode?18:0}}px) scale(${{scMorph.toFixed(4)}})`;
    el.classList.toggle('active', i===activeIdx && p>0.03);
    el.querySelectorAll('.pill-num').forEach(b=>{{b.style.opacity=Math.min(1,g*2.1);b.style.transform=`scale(${{(isActNode?1.14:0.72+0.28*Math.min(1,g*2.0)).toFixed(3)}})`;}});
    el.querySelectorAll('.ctitle').forEach(t=>{{t.style.opacity=easeTitle;}});
    el.querySelectorAll('.csub').forEach(s=>{{s.style.opacity=easeSub;}});
    el.querySelectorAll('svg line, svg path').forEach((ln,li)=>{{
      try{{
        const len=ln.getTotalLength?ln.getTotalLength():420;
        const lg=hasGates?gates[Math.min(gates.length-1,li)]:Math.max(0,Math.min(1,(p-(0.08+li*0.14))/0.26));
        ln.style.strokeDasharray=String(len);
        ln.style.strokeDashoffset=String(len*(1-lg));
      }}catch(e){{}}
    }});
    el.querySelectorAll('svg circle, svg rect').forEach((sh)=>{{
      try{{
        const ms=isActNode?1.08:1.0;
        sh.style.transformBox='fill-box';
        sh.style.transformOrigin='center';
        sh.style.transform=`scale(${{ms}})`;
      }}catch(e){{}}
    }});
  }});
  // CSS/SVG Live Camera Reflow & Error Vibration on mount
  const isErrFx=fxLabel && /ERR|LOCK|FAIL|DROP|TIMEOUT/i.test(String(fxLabel));
  const shkX=isErrFx?Math.round(Math.sin(p*95)*9):0;
  const shkY=isErrFx?Math.round(Math.cos(p*80)*6):0;
  const camScale=(p>0.08 && p<0.90)?(1.0 + 0.025*Math.sin(Math.min(1,(p-0.08)/0.82)*Math.PI)):1.0;
  mount.style.transform=`translate(${{shkX}}px, ${{shkY}}px) scale(${{camScale.toFixed(4)}})`;
  if(Array.isArray(window.__beatNodes)&&window.__beatNodes.length){{
    const nb=window.__beatNodes.length;
    const actB=(typeof actStage==='number'&&actStage>=0)?Math.min(nb-1,actStage):Math.min(nb-1, Math.floor(Math.max(0, Math.min(0.999, p))*nb));
    window.__beatNodes.forEach((bn,bi)=>{{
      const bst=0.05+(bi/nb)*0.72;
      const bg=hasGates?gates[Math.min(gates.length-1,bi)]:Math.max(0,Math.min(1,(p-bst)/0.22));
      const be=1-Math.pow(1-Math.min(1,bg/0.5),3);
      bn.style.opacity=be;
      bn.style.transform=`translateY(${{(1-be)*18}}px)`;
      bn.classList.toggle('active', bi===actB && p>0.03);
      bn.querySelectorAll('.bt-title').forEach(t=>{{t.style.opacity=Math.max(0,Math.min(1,(bg-0.2)/0.45));}});
      bn.querySelectorAll('.bt-sub').forEach(s=>{{s.style.opacity=Math.max(0,Math.min(1,(bg-0.42)/0.48));}});
    }});
  }}
  // Keep interactive card highlighting clean without distracting blinking GUI mouse pointer or overlapping word clouds
  const _oldFxHud=document.getElementById('npFxHud');
  if(_oldFxHud) _oldFxHud.style.display='none';
  const _oldCurPtr=document.getElementById('npBezierCursor');
  if(_oldCurPtr) _oldCurPtr.style.display='none';
  document.querySelectorAll('.hero-footer').forEach(ft=>{{
    const fg=Math.max(0,Math.min(1,(p-0.72)/0.22));
    const fe=1-Math.pow(1-fg,3);
    ft.style.opacity=fe;
    ft.style.transform=`translateY(${{(1-fe)*22}}px)`;
  }});

  if(P.archetype==='memory_wal'&&animNodes.length){{
    const idx=Math.min(animNodes.length-1, Math.floor(p*animNodes.length));
    const walBar=document.getElementById('walBar'), walCur=document.getElementById('walCur');
    if(walBar) walBar.style.width=(15+85*p).toFixed(1)+'%';
    if(walCur&&P.entries[idx]) walCur.textContent=P.entries[idx].addr+' • '+P.entries[idx].status;
    animNodes.forEach((el,i)=>el.classList.toggle('active', i===idx));
  }}
  if(P.archetype==='benchmark'){{
    document.querySelectorAll('.bm-fill').forEach((f,i)=>{{
      const tgt=Number(f.getAttribute('data-bw')||50);
      const g=Math.max(0,Math.min(1,(p-i*0.12)/0.45));
      const ease=1-Math.pow(1-g,3);
      f.style.width=Math.max(6, Math.round(tgt*ease))+'%';
    }});
  }}
  if(P.archetype==='terminal_sql'&&window.__fullTermText){{
    const te=document.getElementById('termTxt');
    if(te){{
      const k=Math.max(12, Math.round(window.__fullTermText.length*Math.min(1, p/0.68)));
      te.textContent=window.__fullTermText.slice(0,k)+(p<0.85?' ▌':'');
    }}
  }}
  if(P.archetype==='alert_radar'){{
    const ang=p*Math.PI*3.0;
    const x2=440+220*Math.cos(ang), y2=250+220*Math.sin(ang);
    const b=document.getElementById('radBeam'), cn=document.getElementById('radCone');
    if(b){{b.setAttribute('x2',x2.toFixed(1));b.setAttribute('y2',y2.toFixed(1));}}
    if(cn){{
      const a0=ang-0.55;
      const x0=440+220*Math.cos(a0), y0=250+220*Math.sin(a0);
      cn.setAttribute('d',`M440 250 L${{x0.toFixed(1)}} ${{y0.toFixed(1)}} A220 220 0 0 1 ${{x2.toFixed(1)}} ${{y2.toFixed(1)}} Z`);
    }}
  }}
  if(P.archetype==='telemetry'&&P.gauge){{
    const arc=document.getElementById('gArc');
    if(arc){{
      const frac=(Math.max(10,Math.min(100,P.gauge.pct))/100)*Math.min(1,p/0.55);
      arc.setAttribute('stroke-dashoffset',(680*(1-frac)).toFixed(1));
    }}
  }}
}};
window.__setStudioProgress(0.05, 0, 0.55);
</script></body></html>"""


_STUDIO_HELPER_SCRIPT = """<script>
window.STUDIO_FX = {
  easeOutCubic: (t) => 1 - Math.pow(1 - Math.max(0, Math.min(1, t)), 3),
  easeOutBack: (t) => { const x = Math.max(0, Math.min(1, t)), c = 1.70158; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); },
  gate: (p, idx, total) => Math.max(0, Math.min(1, (p - (idx / Math.max(1, total)) * 0.6) / 0.25)),
};
</script>"""


_LOTTIE_RUNTIME_CACHE: Optional[str] = None


def _lottie_runtime_js() -> str:
    """Return the repository-local lottie-web runtime, cached after first read.

    The mount used to be dropped entirely, so nothing could drive the AI Lottie
    artifact.  The runtime ships at ``core/assets/lottie.min.js`` (the same build
    the offline frame bridge uses) so the composition stays network-free.
    """
    global _LOTTIE_RUNTIME_CACHE
    if _LOTTIE_RUNTIME_CACHE is None:
        try:
            runtime_path = Path(__file__).resolve().parent / "assets" / "lottie.min.js"
            _LOTTIE_RUNTIME_CACHE = runtime_path.read_text(encoding="utf-8") if runtime_path.is_file() else ""
        except Exception:
            _LOTTIE_RUNTIME_CACHE = ""
    return _LOTTIE_RUNTIME_CACHE


def _lottie_mount_markup(lottie_data: Any) -> str:
    """Return a full-frame Lottie host plus a progress-driven player.

    Progress is pushed from Python through ``window.__npSeekLottieProgress(p)``
    (evaluated on every captured frame), so playback is deterministic and never
    tied to wall-clock time.
    """
    runtime = _lottie_runtime_js()
    if not runtime or not isinstance(lottie_data, dict) or not lottie_data:
        return ""
    try:
        payload = json.dumps(lottie_data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    except Exception:
        return ""
    mount = (
        "<script data-nanopro-lottie-mount>"
        "(function(){"
        "var host=document.querySelector('[data-nanopro-lottie-host]');"
        "var seed=document.querySelector('script[data-nanopro-lottie]');"
        "if(!host||!seed||!window.bodymovin)return;"
        "var data;try{data=JSON.parse(seed.textContent);}catch(e){return;}"
        "var ip=Number(data.ip)||0,op=Number(data.op)||(ip+1),anim=null;"
        "try{anim=window.bodymovin.loadAnimation({container:host,renderer:'svg',"
        "loop:false,autoplay:false,animationData:data,"
        "rendererSettings:{preserveAspectRatio:'xMidYMid meet',progressiveLoad:false}});}catch(e){return;}"
        "function seek(p){if(!anim)return;var f=ip+Math.max(0,Math.min(1,Number(p)||0))*(op-1-ip);"
        "try{anim.goToAndStop(f,true);}catch(e){}}"
        "window.__npSeekLottieProgress=seek;"
        "try{anim.addEventListener('DOMLoaded',function(){seek(0);});}catch(e){seek(0);}"
        "})();"
        "</script>"
    )
    return (
        '<div data-nanopro-lottie-host aria-hidden="true"></div>'
        f'<script type="application/json" data-nanopro-lottie>{payload}</script>'
        f"{runtime}{mount}"
    )


_ENGINE_RUNTIME_CACHE: Dict[str, str] = {}
_ENGINE_RUNTIME_FILES = {
    "three": "three.min.js",
    "gsap": "gsap.min.js",
    "pixi": "pixi.min.js",
    "rive": "rive.min.js",
    # Extended engine family (see _EXTRA_ENGINE_SPECS).
    "babylon": "babylon.js",
    "anime": "anime.min.js",
    "typed": "typed.min.js",
    "particles": "particles.min.js",
    "d3": "d3.min.js",
    "echarts": "echarts.min.js",
    "chartjs": "chart.min.js",
    "mermaid": "mermaid.min.js",
    "cytoscape": "cytoscape.min.js",
    "rough": "rough.min.js",
    "two": "two.min.js",
    "matter": "matter.min.js",
    # Shaders + icons + motion family.
    "glsl": "np_glsl.min.js",
    "webgpu": "np_webgpu.min.js",
    "framermotion": "motion.min.js",
    "popmotion": "popmotion.min.js",
    "lucide": "lucide.min.js",
    "simpleicons": "simple_icons.min.js",
    "skillicons": "skill_icons.min.js",
    # Vector / graph / physics family.
    "paper": "paper.min.js",
    "theatre": "theatre.min.js",
    "sigma": "sigma.min.js",
    "rapier": "rapier.min.js",
    "graphviz": "graphviz.min.js",
    # React bundle family (pre-bundled with esbuild, exposes window globals).
    "r3f": "np_r3f.min.js",
    "flow": "np_flow.min.js",
    # Tremor + MagicUI share one Tailwind-prebundled React bundle.
    "tremor": "np_ui.min.js",
    "magicui": "np_ui.min.js",
    # Interactive 2D / creative-coding family.
    "p5": "p5.min.js",
    "fabric": "fabric.min.js",
    "konva": "konva.min.js",
    "zdog": "zdog.min.js",
    "pts": "pts.min.js",
    # Data / graph / sci-viz family (Observable Plot ships beside d3 in one file).
    "plotly": "plotly.min.js",
    "vis": "vis.min.js",
    "oplot": "np_plot.min.js",
    # Text / code / motion micro-libs.
    "hljs": "hljs.min.js",
    "svgjs": "svgjs.min.js",
    "autoanimate": "autoanimate.min.js",
    # Web node / scene builders.
    "litegraph": "litegraph.min.js",
    "regl": "regl.min.js",
}

# The extended engine family all share one simple, deterministic contract the
# AI authors per scene: window.__np<Name>Setup(host, w, h, url) builds the
# static scene once, and window.__np<Name>(p) paints the frame at progress p
# (p = scene progress 0..1). WebGL engines flip the browser launch flags.
_EXTRA_ENGINE_SPECS: Dict[str, Dict[str, Any]] = {
    "babylon":   {"name": "Babylon",   "webgl": True},
    "anime":     {"name": "Anime",     "webgl": False},
    "typed":     {"name": "Typed",     "webgl": False},
    "particles": {"name": "Particles", "webgl": False},
    "d3":        {"name": "D3",        "webgl": False},
    "echarts":   {"name": "Echarts",   "webgl": False},
    "chartjs":   {"name": "Chartjs",   "webgl": False},
    "mermaid":   {"name": "Mermaid",   "webgl": False},
    "cytoscape": {"name": "Cytoscape", "webgl": False},
    "rough":     {"name": "Rough",     "webgl": False},
    "two":       {"name": "Two",       "webgl": False},
    "matter":    {"name": "Matter",    "webgl": False},
    # Shaders + icons + motion family.
    "glsl":         {"name": "Glsl",         "webgl": True},
    "webgpu":       {"name": "Webgpu",       "webgl": False, "webgpu": True},
    "framermotion": {"name": "Framermotion", "webgl": False},
    "popmotion":    {"name": "Popmotion",    "webgl": False},
    "lucide":       {"name": "Lucide",       "webgl": False},
    "simpleicons":  {"name": "Simpleicons",  "webgl": False},
    "skillicons":   {"name": "Skillicons",   "webgl": False},
    # Vector / graph / physics family.
    "paper":    {"name": "Paper",    "webgl": False},
    "theatre":  {"name": "Theatre",  "webgl": False},
    "sigma":    {"name": "Sigma",    "webgl": False},
    "rapier":   {"name": "Rapier",   "webgl": False},
    "graphviz": {"name": "Graphviz", "webgl": False},
    # React bundle family. R3F renders through three (WebGL); Flow is DOM-based.
    "r3f":  {"name": "R3f",  "webgl": True},
    "flow": {"name": "Flow", "webgl": False},
    # Tremor (dashboard/chart primitives) + MagicUI (motion primitives), pure DOM.
    "tremor":  {"name": "Tremor",  "webgl": False},
    "magicui": {"name": "Magicui", "webgl": False},
    # Interactive 2D / creative-coding family (pure canvas/DOM).
    "p5":     {"name": "P5",     "webgl": False},
    "fabric": {"name": "Fabric", "webgl": False},
    "konva":  {"name": "Konva",  "webgl": False},
    "zdog":   {"name": "Zdog",   "webgl": False},
    "pts":    {"name": "Pts",    "webgl": False},
    # Data / graph / sci-viz family (Observable Plot + d3 ship in one runtime).
    "plotly": {"name": "Plotly", "webgl": False},
    "vis":    {"name": "Vis",    "webgl": False},
    "oplot":  {"name": "Oplot",  "webgl": False},
    # Text / code / motion micro-libs. hljs pulls its own dark theme stylesheet.
    "hljs":        {"name": "Hljs",        "webgl": False, "css": "hljs.theme.css"},
    "svgjs":       {"name": "Svgjs",       "webgl": False},
    "autoanimate": {"name": "Autoanimate", "webgl": False},
    # Web node / scene builders (LiteGraph is DOM/canvas; regl is WebGL).
    "litegraph": {"name": "Litegraph", "webgl": False},
    "regl":      {"name": "Regl",      "webgl": True},
}


_THEATRE_SHIM_JS = (
    ";(function(){if(window.Theatre&&typeof window.Theatre.getProject==='function')return;"
    "function makeObj(name,props){var cur={};Object.keys(props||{}).forEach(function(k){cur[k]=props[k];});"
    "var cbs=[];return{address:{objectKey:name},value:cur,"
    "onValuesChange:function(fn){if(typeof fn==='function'){cbs.push(fn);fn(Object.assign({},cur));}"
    "return function(){cbs=cbs.filter(function(x){return x!==fn;});};},"
    "setValues:function(next){Object.assign(cur,next||{});cbs.forEach(function(fn){try{fn(Object.assign({},cur));}catch(e){}});}};}"
    "window.Theatre={__shim:true,getProject:function(id){var sheets={};return{projectId:id||'nanopro',"
    "sheet:function(sname){if(sheets[sname])return sheets[sname];var objs={};var pos=0;"
    "var seq={get position(){return pos;},set position(v){pos=Number(v)||0;},play:function(){return Promise.resolve();},pause:function(){}};"
    "var sh={sheetId:sname,sequence:seq,object:function(oname,props){objs[oname]=makeObj(oname,props);return objs[oname];}};"
    "sheets[sname]=sh;return sh;}};}};})();"
)


def _extra_engine_markup(key: str, code: Any, width: int, height: int) -> str:
    """Mount one extended engine as a progress-driven full-frame layer."""
    spec = _EXTRA_ENGINE_SPECS.get(key)
    src = str(code or "").strip()
    if not spec or not src:
        return ""
    runtime = _engine_runtime_js(key)
    if not runtime:
        return ""
    name = spec["name"]
    host_attr = f"data-nanopro-{key}-host"
    style_css = _engine_style_css(key)
    style_tag = f"<style data-nanopro-{key}-css>{style_css}</style>" if style_css else ""
    return (
        style_tag
        + f'<div {host_attr} class="np-engine-layer" data-engine-key="{key}" aria-hidden="true"></div>'
        f"<script data-nanopro-{key}-runtime>{runtime}</script>"
        f'<script data-nanopro-{key}-code>{_safe_js_block(src)}</script>'
        f"<script data-nanopro-{key}-driver>"
        "(function(){"
        "window.__npEngineErrors=window.__npEngineErrors||{};"
        "window.__npEngineReady=window.__npEngineReady||{};"
        "window.__npEngineLastP=window.__npEngineLastP||{};"
        f'var host=document.querySelector("[{host_attr}]");'
        f"var key={json.dumps(key)};"
        f"window.__npSeek{name}Progress=function(p){{"
        "var pv=Math.max(0,Math.min(1,Number(p)||0));"
        "window.__npEngineLastP[key]=pv;"
        f"if(typeof window.__np{name}==='function'){{"
        f"try{{var r=window.__np{name}(pv);if(r&&typeof r.catch==='function'){{r.catch(function(err){{window.__npEngineErrors[key]=String(err&&err.message||err);}});}}}}"
        "catch(e){window.__npEngineErrors[key]=String(e&&e.message||e);}}};"
        f"if(typeof window.__np{name}Setup==='function'){{"
        "var _hw=Math.max(100,host.clientWidth||" + str(int(width)) + ");"
        "var _hh=Math.max(100,host.clientHeight||" + str(int(height)) + ");"
        f"try{{var sr=window.__np{name}Setup(host,_hw,_hh,'');"
        "if(sr&&typeof sr.then==='function'){"
        f"window.__npEngineReady[key]=sr.then(function(){{window.__npSeek{name}Progress(window.__npEngineLastP[key]||0);}})"
        ".catch(function(err){window.__npEngineErrors[key]=String(err&&err.message||err);});"
        "}else{window.__npEngineReady[key]=Promise.resolve();}"
        "}catch(e){window.__npEngineErrors[key]=String(e&&e.message||e);}}"
        f"if(window.__npSeek{name}Progress)window.__npSeek{name}Progress(0);"
        "})();</script>"
    )


def _engine_runtime_js(engine: str) -> str:
    """Return a vendored browser runtime string, cached after the first read.

    The advanced engines (Three.js / GSAP / PixiJS / Rive) ship next to
    lottie.min.js so a captured frame never depends on a CDN round-trip and the
    render stays deterministic offline.
    """
    filename = _ENGINE_RUNTIME_FILES.get(str(engine or "").lower())
    if not filename:
        return ""
    cached = _ENGINE_RUNTIME_CACHE.get(filename)
    if cached is not None:
        return cached
    try:
        runtime_path = Path(__file__).resolve().parent / "assets" / filename
        text = runtime_path.read_text(encoding="utf-8") if runtime_path.is_file() else ""
    except Exception:
        text = ""
    # Neutralise any ``</script`` / ``<!--`` inside the vendor bundle so an
    # inline <script> host tag can never be terminated early (hljs in particular
    # ships an HTML-comment regex literal). The escapes are identity escapes in
    # JS strings and non-unicode regexes, so the runtime keeps its exact source.
    text = _safe_js_block(text)
    if str(engine or "").lower() == "theatre":
        text = text + _THEATRE_SHIM_JS
    if str(engine or "").lower() == "echarts":
        # Guarantee deterministic frame-0 rendering: disable ECharts' 1000ms tween animation
        # so AI-authored bars/lines/pies are NEVER captured as empty axes!
        text = text + (
            "\n(function(){if(window.echarts&&window.echarts.init&&!window.echarts.__npNoAnim){"
            "var _orig=window.echarts.init.bind(window.echarts);"
            "window.echarts.init=function(){var ch=_orig.apply(window.echarts,arguments);"
            "if(ch&&ch.setOption){var _so=ch.setOption.bind(ch);"
            "ch.setOption=function(opt,a,b){if(opt&&typeof opt==='object'){opt=Object.assign({},opt,{animation:false,animationDuration:0,animationDurationUpdate:0});}return _so(opt,a,b);};}"
            "return ch;};window.echarts.__npNoAnim=true;}})();\n"
        )
    if str(engine or "").lower() == "litegraph":
        # Eliminate LiteGraph's legacy 2016 grey tile grid & tiny dark grey node titles
        # across EVERY AI-authored LiteGraph scene!
        text = text + (
            "\n(function(){var LG=window.LiteGraph;if(!LG||!LG.LGraphCanvas||LG.__npObsidian)return;"
            "LG.NODE_TITLE_COLOR='#f8fafc';LG.NODE_SELECTED_TITLE_COLOR='#ffffff';"
            "LG.NODE_TEXT_COLOR='#f1f5f9';LG.DEFAULT_SHADOW_COLOR='rgba(0,0,0,0.45)';"
            "LG.NODE_TITLE_HEIGHT=36;LG.NODE_SLOT_HEIGHT=26;"
            "var P=LG.LGraphCanvas.prototype;"
            "P.drawBackCanvas=function(){var bc=this.bgcanvas;if(!bc)return;var ctx=this.bgctx||bc.getContext('2d');if(!ctx)return;"
            "ctx.clearRect(0,0,bc.width,bc.height);"
            "if(typeof this.onDrawBackground==='function'){try{this.onDrawBackground(ctx);}catch(e){}}};"
            "var _dn=P.drawNode;if(typeof _dn==='function'){P.drawNode=function(node,ctx){"
            "this.node_title_color='#f8fafc';this.background_image=null;this.render_canvas_border=false;this.show_info=false;"
            "this.title_text_font='bold 20px Inter,sans-serif';this.inner_text_font='bold 16px Inter,sans-serif';"
            "if(node){node.title_text_color='#f8fafc';node.color=node.color||'#1e293b';}"
            "return _dn.call(this,node,ctx);};}"
            "LG.__npObsidian=true;})();\n"
        )
    if str(engine or "").lower() == "vis":
        # Guarantee deterministic, crisp, ZERO-OVERLAP vertical 9:16 vis-network layouts!
        text = text + (
            "\n(function(){if(!window.vis||!window.vis.Network||window.vis.__npDet)return;"
            "var _ON=window.vis.Network;"
            "var W=function(container,data,options){"
            "var opt=Object.assign({},options||{});"
            "opt.nodes=Object.assign({shape:'box',margin:{top:16,bottom:16,left:26,right:26},borderWidth:2,widthConstraint:{minimum:300,maximum:560}},opt.nodes||{});"
            "opt.nodes.font=Object.assign({color:'#f8fafc',size:26,face:'Inter,sans-serif',multi:true},opt.nodes.font||{});"
            "opt.edges=Object.assign({color:'#38bdf8',width:4,smooth:{type:'cubicBezier',forceDirection:'vertical',roundness:0.35},arrows:{to:{enabled:true,scaleFactor:1.0}}},opt.edges||{});"
            "var ns=data&&data.nodes;var arr=(ns&&typeof ns.get==='function')?ns.get():(Array.isArray(ns)?ns:[]);"
            "var needStack=arr.length>1;"
            "if(needStack){"
            "var hasXY=arr.every(function(n){return n&&typeof n.x==='number'&&typeof n.y==='number';});"
            "var collides=!hasXY;"
            "if(hasXY){for(var i=0;i<arr.length;i++){for(var j=i+1;j<arr.length;j++){"
            "if(Math.abs(arr[i].y-arr[j].y)<120&&Math.abs(arr[i].x-arr[j].x)<340){collides=true;break;}}if(collides)break;}}"
            "if(collides){"
            "var gap=175;var y0=-((arr.length-1)*gap)/2;"
            "for(var k=0;k<arr.length;k++){var nd=Object.assign({},arr[k],{x:0,y:Math.round(y0+k*gap),fixed:true});"
            "if(ns&&typeof ns.update==='function'){try{ns.update(nd);}catch(e){}}else if(Array.isArray(ns)){ns[k]=nd;}}"
            "opt.layout={hierarchical:{enabled:false}};}}"
            "opt.physics={enabled:false};"
            "var net=new _ON(container,data,opt);"
            "try{net.fit({animation:false});var sc=net.getScale?net.getScale():1;if(sc>1.35&&net.moveTo)net.moveTo({scale:1.18,animation:false});}catch(e){}"
            "return net;};"
            "W.prototype=_ON.prototype;window.vis.Network=W;window.vis.__npDet=true;})();\n"
        )
    _ENGINE_RUNTIME_CACHE[filename] = text
    return text


def _engine_style_css(engine: str) -> str:
    """Return an optional companion stylesheet vendored beside an engine."""
    spec = _EXTRA_ENGINE_SPECS.get(str(engine or "").lower()) or {}
    filename = str(spec.get("css") or "")
    if not filename:
        return ""
    cache_key = "css:" + filename
    cached = _ENGINE_RUNTIME_CACHE.get(cache_key)
    if cached is not None:
        return cached
    try:
        css_path = Path(__file__).resolve().parent / "assets" / filename
        text = css_path.read_text(encoding="utf-8") if css_path.is_file() else ""
    except Exception:
        text = ""
    _ENGINE_RUNTIME_CACHE[cache_key] = text
    return text


def _safe_js_block(code: Any) -> str:
    """Neutralise sequences that would let authored code close its own tag.

    A literal ``</script`` would end the host element; a ``<!--`` would flip the
    HTML parser into the script-data escaped state where a later ``<script``
    swallows the real closing tag. Both ``<\\/script`` and ``<\\!--`` are
    identity escapes inside JS string literals and non-unicode regexes, so the
    authored/runtime value survives byte-for-byte while the tag stays intact.
    """
    text = str(code or "")
    text = text.replace("</script", "<\\/script")
    text = text.replace("<!--", "<\\!--")
    return text


def _engine_layers_markup(
    canvas_code: Any,
    three_code: Any,
    motion_code: Any,
    rive_code: Any,
    rive_url: Any,
    width: int,
    height: int,
    extra_codes: Optional[Dict[str, Any]] = None,
) -> str:
    """Mount the advanced engines as progress-driven, full-frame layers.

    Each engine stays dark until Python pushes its per-frame progress hook
    (``__npSeekCanvasProgress`` / ``__npSeekThreeProgress`` /
    ``__npSeekMotionProgress`` / ``__npSeekRiveProgress`` and the extended
    ``__npSeek<Name>Progress`` family), so motion is captured deterministically
    instead of racing a wall clock.
    """
    markup = ""
    canvas_src = str(canvas_code or "").strip()
    if canvas_src:
        markup += (
            '<canvas data-nanopro-canvas-frame aria-hidden="true"></canvas>'
            f'<script data-nanopro-canvas-code>{_safe_js_block(canvas_src)}</script>'
            "<script data-nanopro-canvas-driver>"
            "(function(){"
            'var cv=document.querySelector("[data-nanopro-canvas-frame]");if(!cv)return;'
            "function size(){var W=Math.max(1,window.innerWidth||cv.clientWidth||1),"
            "H=Math.max(1,window.innerHeight||cv.clientHeight||1),"
            "d=Math.max(1,Math.min(2,window.devicePixelRatio||1));"
            "cv.width=W*d;cv.height=H*d;var c=cv.getContext('2d');"
            "if(c&&c.setTransform)c.setTransform(d,0,0,d,0,0);return {c:c,W:W,H:H};}"
            "var s=size();"
            "window.__npSeekCanvasProgress=function(p){"
            "if(typeof window.__npCanvas!=='function')return;"
            "try{s.c.clearRect(0,0,s.W,s.H);"
            "window.__npCanvas(Math.max(0,Math.min(1,Number(p)||0)),s.c,s.W,s.H);}catch(e){}};"
            "window.addEventListener('resize',function(){s=size();"
            "if(window.__npSeekCanvasProgress)window.__npSeekCanvasProgress(0);});"
            "})();</script>"
        )
    three_src = str(three_code or "").strip()
    three_runtime = _engine_runtime_js("three")
    if three_src and three_runtime:
        markup += (
            '<div data-nanopro-three-host aria-hidden="true"></div>'
            f"<script data-nanopro-three-runtime>{three_runtime}</script>"
            f'<script data-nanopro-three-code>{_safe_js_block(three_src)}</script>'
            "<script data-nanopro-three-driver>"
            "(function(){"
            'var host=document.querySelector("[data-nanopro-three-host]");'
            "window.__npSeekThreeProgress=function(p){"
            "if(typeof window.__npThree==='function'){"
            "try{window.__npThree(Math.max(0,Math.min(1,Number(p)||0)));}catch(e){}}};"
            f"if(typeof window.__npThreeSetup==='function'){{try{{window.__npThreeSetup(host,{int(width)},{int(height)});}}catch(e){{}}}}"
            "if(window.__npSeekThreeProgress)window.__npSeekThreeProgress(0);"
            "})();</script>"
        )
    motion_src = str(motion_code or "").strip()
    gsap_runtime = _engine_runtime_js("gsap")
    pixi_runtime = _engine_runtime_js("pixi")
    if motion_src and (gsap_runtime or pixi_runtime):
        markup += (
            '<div data-nanopro-motion-host aria-hidden="true"></div>'
            f"<script data-nanopro-gsap-runtime>{gsap_runtime}</script>"
            f"<script data-nanopro-pixi-runtime>{pixi_runtime}</script>"
            f'<script data-nanopro-motion-code>{_safe_js_block(motion_src)}</script>'
            "<script data-nanopro-motion-driver>"
            "(function(){"
            'var host=document.querySelector("[data-nanopro-motion-host]");'
            "window.__npSeekMotionProgress=function(p){"
            "if(typeof window.__npMotion==='function'){"
            "try{window.__npMotion(Math.max(0,Math.min(1,Number(p)||0)));}catch(e){}}};"
            f"if(typeof window.__npMotionSetup==='function'){{try{{window.__npMotionSetup(host,{int(width)},{int(height)});}}catch(e){{}}}}"
            "if(window.__npSeekMotionProgress)window.__npSeekMotionProgress(0);"
            "})();</script>"
        )
    rive_src = str(rive_code or "").strip()
    rive_runtime = _engine_runtime_js("rive")
    if rive_src and rive_runtime:
        rive_url_js = _safe_js_block(json.dumps(str(rive_url or "").strip(), ensure_ascii=False))
        markup += (
            '<div data-nanopro-rive-host aria-hidden="true"></div>'
            f"<script data-nanopro-rive-runtime>{rive_runtime}</script>"
            f'<script data-nanopro-rive-code>{_safe_js_block(rive_src)}</script>'
            "<script data-nanopro-rive-driver>"
            "(function(){"
            'var host=document.querySelector("[data-nanopro-rive-host]");'
            f"var url={rive_url_js};"
            "window.__npSeekRiveProgress=function(p){"
            "if(typeof window.__npRive==='function'){"
            "try{window.__npRive(Math.max(0,Math.min(1,Number(p)||0)));}catch(e){}}};"
            f"if(typeof window.__npRiveSetup==='function'){{try{{window.__npRiveSetup(host,{int(width)},{int(height)},url);}}catch(e){{}}}}"
            "if(window.__npSeekRiveProgress)window.__npSeekRiveProgress(0);"
            "})();</script>"
        )
    if extra_codes:
        for _key in _EXTRA_ENGINE_SPECS:
            _code = extra_codes.get(_key)
            if _code:
                markup += _extra_engine_markup(_key, _code, width, height)
    return markup


def _wrap_custom_html(
    raw_html: str,
    width: int,
    height: int,
    scene_idx: int = 1,
    total_scenes: int = 4,
    world: Optional[Dict[str, Any]] = None,
    watermark: str = DEFAULT_WATERMARK,
    css_text: str = "",
    svg_text: str = "",
    lottie_data: Any = None,
    canvas_code: Any = "",
    three_code: Any = "",
    motion_code: Any = "",
    rive_code: Any = "",
    rive_url: Any = "",
    extra_codes: Optional[Dict[str, Any]] = None,
    mood_profile: Optional[Dict[str, Any]] = None,
    motion_curve: Optional[Dict[str, Any]] = None,
    word_triggers: Optional[List[Dict[str, Any]]] = None,
    entry_transition: str = "",
    visual_effect: str = "",
) -> str:
    txt = str(raw_html or "").strip()
    sub_safe = 470 if height >= 1600 else (180 if height >= 1000 else 130)
    hud = _hud_overlay_snippet(width, height, scene_idx, total_scenes, world or resolve_studio_world(), watermark)
    artifact_css = str(css_text or "").strip()
    # Mount the AI SVG as a full-frame background layer and the AI Lottie as a
    # progress-driven foreground accent. Both are authored per scene, so they
    # add topic-specific depth instead of the old shared faint-corner overlay.
    artifact_svg = str(svg_text or "").strip()
    artifact_markup = f'<div data-nanopro-svg aria-hidden="true">{artifact_svg}</div>' if artifact_svg else ""
    lottie_runtime = _lottie_mount_markup(lottie_data)
    # The four advanced engines (Canvas frame module / Three.js / GSAP+Pixi /
    # Rive) are mounted as additional progress-driven layers so the AI authored
    # code drives real captured motion, not just the editor preview.
    engine_markup = _engine_layers_markup(
        canvas_code, three_code, motion_code, rive_code, rive_url, width, height, extra_codes
    )
    _full_bleed_keys = {"three", "babylon", "glsl", "webgpu", "regl", "particles", "p5", "zdog", "pts", "matter", "rapier", "r3f", "canvas", "gsap", "rive"}
    _safe_band_keys = [k for k in _EXTRA_ENGINE_SPECS if k not in _full_bleed_keys]
    _extra_hosts_fb = ",".join(f"[data-nanopro-{_k}-host]" for _k in _EXTRA_ENGINE_SPECS if _k in _full_bleed_keys)
    _extra_hosts_sb = ",".join(f"[data-nanopro-{_k}-host]" for _k in _safe_band_keys)
    _extra_canvas = ",".join(f"[data-nanopro-{_k}-host] canvas" for _k in _EXTRA_ENGINE_SPECS)
    # Only expand top-level diagram SVGs (`> svg`) on true SVG/chart engines;
    # NEVER blow up nested or canvas-host inline icon SVGs (shields, locks,
    # hexagons, DB cylinders) to full viewport!
    _svg_diagram_engines = {
        "d3", "rough", "two", "paper", "svgjs", "plotly", "oplot",
        "echarts", "chartjs",
    }
    _extra_svg = ",".join(
        f"[data-nanopro-{_k}-host]>svg"
        for _k in _EXTRA_ENGINE_SPECS
        if _k in _svg_diagram_engines
    )
    _non_diagram_icon_hosts = ",".join(
        f"[data-nanopro-{_k}-host] svg:not([data-full-svg]):not(.recharts-surface)"
        for _k in _EXTRA_ENGINE_SPECS
        if _k not in _svg_diagram_engines
        and _k not in ("lucide", "simpleicons", "skillicons", "mermaid", "graphviz", "flow", "magicui", "autoanimate", "framermotion", "anime")
    )
    _icon_svg_clamp = (
        "[data-nanopro-skillicons-host] svg,[data-nanopro-simpleicons-host] svg,[data-nanopro-lucide-host] svg"
        "{max-width:120px!important;max-height:120px!important;object-fit:contain!important;display:inline-block!important;}"
        ".np-engine-layer span svg,.np-engine-layer button svg,.np-engine-layer li svg"
        "{max-width:64px!important;max-height:64px!important;flex-shrink:0!important;}"
        + (f"{_non_diagram_icon_hosts}{{max-width:120px!important;max-height:120px!important;flex-shrink:0!important;}}" if _non_diagram_icon_hosts else "")
        + ".np-engine-layer .mermaid svg,[data-nanopro-mermaid-host] svg,[data-nanopro-graphviz-host] svg,[data-nanopro-d3-host]>svg"
        "{max-width:100%!important;max-height:100%!important;}"
    )
    _canvas_mask = (
        "mask-image:linear-gradient(180deg,transparent 0%,#000 6%,#000 94%,transparent 100%)!important;"
        "-webkit-mask-image:linear-gradient(180deg,transparent 0%,#000 6%,#000 94%,transparent 100%)!important;"
    )
    extra_host_css = (
        (f"{_extra_hosts_fb}{{position:absolute!important;top:18%!important;bottom:22%!important;left:3%!important;right:3%!important;z-index:1!important;pointer-events:none!important;overflow:hidden!important;box-sizing:border-box!important;background:transparent!important;}}" if _extra_hosts_fb else "")
        + (f"{_extra_hosts_sb}{{position:absolute!important;top:18%!important;bottom:22%!important;left:3%!important;right:3%!important;z-index:1!important;pointer-events:none!important;overflow:hidden!important;box-sizing:border-box!important;background:transparent!important;}}" if _extra_hosts_sb else "")
        + f"{_extra_canvas}{{width:100%!important;height:100%!important;display:block!important;{_canvas_mask}}}"
        + f"{_extra_svg}{{width:100%!important;height:100%!important;}}"
        + _icon_svg_clamp
    )
    _mood = mood_profile if isinstance(mood_profile, dict) else {}
    _m_acc = str(_mood.get("accent") or "#38bdf8")
    _m_sec = str(_mood.get("secondary") or "#a855f7")
    _m_fw = int(_mood.get("font_weight") or 900)
    _m_ls = str(_mood.get("letter_spacing") or "-0.02em")
    _m_name = str(_mood.get("name") or "")
    _curve = motion_curve if isinstance(motion_curve, dict) else {"name": "fluid_bezier", "bezier": "cubic-bezier(0.22,1,0.36,1)", "stagger": 0.12, "overshoot": 0.0}
    _triggers = word_triggers if isinstance(word_triggers, list) else []
    _pure_motion_runtime = (
        "<script data-nanopro-pure-motion>"
        "window.SIMPLE_ICONS=window.SIMPLE_ICONS||{};window.SKILL_ICONS=window.SKILL_ICONS||{};"
        f"window.__npMotionCurve={json.dumps(_curve)};"
        f"window.__npMood={json.dumps(_mood)};"
        f"window.__npWordTriggers={json.dumps(_triggers)};"
        "window.__npEase=function(t){t=Math.max(0,Math.min(1,Number(t)||0));"
        "var c=window.__npMotionCurve||{};"
        "if(c.name==='spring_snap'){var s=1.70158*(1+(c.overshoot||0.14)*2);return 1+(--t)*t*((s+1)*t+s);}"
        "if(c.name==='crisp_step'){return t===1?1:1-Math.pow(2,-10*t);}"
        "if(c.name==='settle_glide'){return t<0.5?2*t*t:1-Math.pow(-2*t+2,2)/2;}"
        "return 1-Math.pow(1-t,3);};"
        "window.__npDrawPath=function(el,p,s,e){if(!el||!el.getTotalLength)return;"
        "var len=el.__npLen||(el.__npLen=el.getTotalLength());"
        "var sp=s==null?0:s,ep=e==null?1:e;"
        "var k=Math.max(0,Math.min(1,(p-sp)/Math.max(0.01,ep-sp)));"
        "el.style.strokeDasharray=String(len);"
        "el.style.strokeDashoffset=String(len*(1-window.__npEase(k)));};"
        "window.__npWordPulse=function(p,curWord){"
        f"if(window.__npApplyTransition)window.__npApplyTransition(p,{json.dumps(str(entry_transition or ''))},{json.dumps(str(visual_effect or ''))});"
        "var list=window.__npWordTriggers||[];"
        "var active=null;var cw=(typeof curWord==='string'?curWord:String(curWord||'')).toLowerCase();"
        "for(var i=0;i<list.length;i++){var tr=list[i];"
        "if((cw&&cw.indexOf(String(tr.word||'').toLowerCase())>=0)||Math.abs(p-Number(tr.p||0))<0.11){active=tr;break;}}"
        "var pill=document.getElementById('np-word-pulse-pill');"
        "var acc=(window.__npMood&&window.__npMood.accent)||'#38bdf8';"
        "if(!pill&&document.body&&list.length){pill=document.createElement('div');pill.id='np-word-pulse-pill';"
        "pill.style.cssText='position:fixed;left:50%;bottom:17.6%;transform:translateX(-50%);z-index:9;padding:6px 18px;border-radius:999px;font:800 clamp(12px,2vw,20px) Inter,sans-serif;letter-spacing:1.6px;text-transform:uppercase;pointer-events:none;background:rgba(7,11,22,0.94);border:2px solid '+acc+';color:#f8fafc;box-shadow:0 0 26px '+acc+'66;opacity:0;';document.body.appendChild(pill);}"
        "if(pill){if(active){pill.textContent='⚡ '+String(active.word||'').toUpperCase();pill.style.opacity='1';pill.style.transform='translateX(-50%) scale(1.06)';pill.style.borderColor=acc;pill.style.boxShadow='0 0 28px '+acc+'88';}else{pill.style.opacity='0';}}"
        "var nodes=document.querySelectorAll('.np-engine-layer div,.np-engine-layer span,.np-engine-layer code,.np-engine-layer li');"
        "var kw=active?String(active.word||'').toLowerCase():'';"
        "for(var j=0;j<nodes.length&&j<120;j++){var nd=nodes[j];"
        "if(nd.children.length>2)continue;"
        "var txt=(nd.textContent||'').toLowerCase();"
        "var hit=kw&&kw.length>=3&&txt.indexOf(kw)>=0&&txt.length<48;"
        "if(hit){if(!nd.dataset.npOrigShadow){nd.dataset.npOrigShadow=nd.style.boxShadow||'none';nd.dataset.npOrigOutline=nd.style.outline||'none';}"
        "nd.style.outline='2px solid '+acc;nd.style.boxShadow='0 0 22px '+acc+'66';}"
        "else if(nd.dataset.npOrigShadow){nd.style.boxShadow=nd.dataset.npOrigShadow;nd.style.outline=nd.dataset.npOrigOutline;delete nd.dataset.npOrigShadow;delete nd.dataset.npOrigOutline;}}"
        "};"
        "window.__npApplyTransition=function(p,tr,fx){"
        "var k=Math.max(0,Math.min(1,p/0.10));"
        "var e=1-Math.pow(1-k,3);"
        "var layers=document.querySelectorAll('.np-engine-layer');"
        "for(var li=0;li<layers.length;li++){var el=layers[li];"
        "if(k<1&&tr==='wipe_up_blur'){el.style.opacity=String(0.25+0.75*e);el.style.transform='translateY('+Math.round((1-e)*42)+'px)';el.style.filter='blur('+(1-e)*4+'px)';}"
        "else if(k<1&&tr==='iris_expand'){el.style.opacity=String(0.3+0.7*e);el.style.clipPath='circle('+Math.round(28+95*e)+'% at 50% 48%)';}"
        "else if(k<1&&tr==='slide_split'){el.style.opacity=String(0.3+0.7*e);el.style.transform='translateX('+Math.round((1-e)*56)+'px)';}"
        "else if(k<1&&tr==='zoom_settle'){el.style.opacity=String(0.3+0.7*e);el.style.transform='scale('+(1.09-0.09*e).toFixed(3)+')';}"
        "else if(k<1&&tr==='curtain_left'){el.style.opacity=String(0.3+0.7*e);el.style.clipPath='inset(0 '+Math.round((1-e)*100)+'% 0 0)';}"
        "else if(k<1&&tr==='tilt_rise'){el.style.opacity=String(0.3+0.7*e);el.style.transform='perspective(1200px) rotateX('+((1-e)*8).toFixed(2)+'deg) translateY('+Math.round((1-e)*32)+'px)';}"
        "else{el.style.opacity='1';el.style.transform='';el.style.filter='';el.style.clipPath='';}}"
        "var fxEl=document.getElementById('np-fx-overlay');"
        "var acc=(window.__npMood&&window.__npMood.accent)||'#38bdf8';"
        "if(!fxEl&&fx&&document.body){fxEl=document.createElement('div');fxEl.id='np-fx-overlay';"
        "fxEl.style.cssText='position:fixed;inset:0;pointer-events:none;z-index:4;overflow:hidden;';document.body.appendChild(fxEl);}"
        "if(fxEl&&fx==='scanline_sweep'){fxEl.style.background='linear-gradient(180deg,transparent '+(p*88-4)+'%, '+acc+'22 '+(p*88)+'%, transparent '+(p*88+6)+'%)';}"
        "else if(fxEl&&fx==='spotlight_beam'){fxEl.style.background='radial-gradient(ellipse 46% 32% at '+(25+p*50)+'% 38%, '+acc+'18, transparent 70%)';}"
        "else if(fxEl&&fx==='halo_ripple'){var r=14+p*48;fxEl.style.background='radial-gradient(circle at 50% 48%, transparent '+(r-2)+'%, '+acc+'1e '+r+'%, transparent '+(r+4)+'%)';}"
        "var ls=document.querySelectorAll('.np-engine-layer > div, .np-engine-layer > section');"
        "for(var bi=0;bi<ls.length;bi++){var bx=ls[bi];var cs=getComputedStyle(bx);var hr=bx.parentElement?bx.parentElement.getBoundingClientRect():null;"
        "var br=bx.getBoundingClientRect();"
        "if(hr&&br.width>=hr.width*0.92&&br.height>=hr.height*0.86&&parseFloat(cs.borderTopWidth||'0')<1){"
        "var m=(cs.backgroundColor||'').match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);"
        "if(m&&Number(m[1])<22&&Number(m[2])<26&&Number(m[3])<40&&(m[4]==null||Number(m[4])>0.35)){"
        "bx.style.background='transparent';bx.style.backgroundColor='transparent';}}}"
        "};"
        "</script>"
    )
    _engine_reveal_css = (
        f"html,body{{background:radial-gradient(ellipse 90% 55% at 50% 8%,{_m_acc}2b,transparent 62%),"
        f"radial-gradient(ellipse 80% 50% at 85% 78%,{_m_sec}28,transparent 65%),"
        "radial-gradient(ellipse 70% 40% at 15% 68%,rgba(52,211,153,0.09),transparent 68%),"
        "#050914!important;}"
        "body::before{content:'';position:fixed;inset:0;z-index:0;pointer-events:none;"
        "background-image:radial-gradient(rgba(148,163,184,0.18) 1.5px,transparent 1.5px);"
        "background-size:38px 38px;"
        "mask-image:radial-gradient(ellipse 90% 78% at 50% 46%,#000 35%,transparent 92%);"
        "-webkit-mask-image:radial-gradient(ellipse 90% 78% at 50% 46%,#000 35%,transparent 92%);}"
        "body::after{display:none!important;}"
        "[data-nanopro-fit]{z-index:2!important;background:transparent!important;pointer-events:none!important;}"
        "[data-nanopro-fit]>*{background:transparent!important;}"
        ".np-engine-layer,.np-engine-layer *{box-sizing:border-box!important;min-width:0!important;}"
        ".np-engine-layer h1{display:none!important;}"
        "html body .scene{position:absolute!important;inset:0!important;z-index:3!important;justify-content:flex-start!important;align-items:center!important;text-align:center!important;padding:128px 64px 460px!important;gap:0!important;pointer-events:none!important;}"
        f"html body .title{{font-size:clamp(42px,5.6vw,68px)!important;font-weight:{_m_fw}!important;letter-spacing:{_m_ls}!important;line-height:1.10!important;margin:0!important;text-shadow:0 6px 32px {_m_acc}66!important;padding-bottom:18px!important;border-bottom:3px solid {_m_acc}aa!important;}}"
        "html body .visual-stage,html body .code-panel,html body .flow-nodes,html body .tl-steps,html body .cmp-grid,html body .mt-grid,[data-nanopro-svg],[data-nanopro-lottie-host]{display:none!important;}"
        "html body .glow{opacity:.35!important;}"
        if engine_markup else ""
    )
    responsive_css = f"""
<style data-nanopro-safe-zone>
html,body{{width:{width}px!important;height:{height}px!important;max-width:100vw!important;max-height:100vh!important;overflow:hidden!important;}}
*,*::before,*::after{{box-sizing:border-box!important;max-width:100%!important;}}
body{{padding:{max(24, int(width * .055))}px {max(24, int(width * .055))}px {sub_safe}px!important;font-family:'Noto Sans Devanagari',Inter,'Segoe UI',system-ui,sans-serif!important;font-size:{max(22, int(width * 0.026))}px!important;line-height:1.42!important;color:#F1F5F9;}}
h1{{font-size:clamp(40px,5.2vw,68px);line-height:1.14;font-weight:800;margin:0 0 12px;}}
h2{{font-size:clamp(30px,4.0vw,52px);line-height:1.18;font-weight:800;margin:0 0 10px;}}
h3{{font-size:clamp(24px,3.0vw,38px);line-height:1.25;font-weight:700;margin:0 0 8px;}}
p,li{{font-size:clamp(20px,2.5vw,32px);line-height:1.45;}}
pre,code,.code-block,.term-code{{font-size:clamp(18px,2.1vw,25px);line-height:1.45;white-space:pre-wrap!important;overflow-wrap:anywhere!important;word-break:break-word!important;max-width:100%!important;}}
h1,h2,h3,h4,p,li,span,div{{overflow-wrap:anywhere!important;word-break:break-word!important;hyphens:auto!important;}}
img,svg,canvas,video{{max-width:100%!important;height:auto;}}
[data-nanopro-svg]{{position:absolute!important;inset:0!important;z-index:-1!important;display:flex!important;align-items:center!important;justify-content:center!important;opacity:.4!important;pointer-events:none!important;overflow:hidden!important;}}
[data-nanopro-svg] svg{{width:100%!important;height:100%!important;max-width:100%!important;}}
[data-nanopro-lottie-host]{{position:absolute!important;inset:0!important;z-index:0!important;opacity:.88!important;pointer-events:none!important;overflow:hidden!important;}}
[data-nanopro-lottie-host] svg{{width:100%!important;height:100%!important;overflow:hidden!important;}}
[data-nanopro-canvas-frame]{{position:absolute!important;inset:0!important;width:100%!important;height:100%!important;z-index:1!important;pointer-events:none!important;}}
[data-nanopro-three-host],[data-nanopro-motion-host]{{position:absolute!important;inset:0!important;z-index:1!important;pointer-events:none!important;overflow:hidden!important;}}
[data-nanopro-three-host] canvas,[data-nanopro-motion-host] canvas,[data-nanopro-rive-host] canvas{{width:100%!important;height:100%!important;display:block!important;}}
[data-nanopro-rive-host]{{position:absolute!important;inset:0!important;z-index:2!important;pointer-events:none!important;overflow:hidden!important;}}
{extra_host_css}
{_engine_reveal_css}
*{{transition:none!important;animation-duration:.001s!important;animation-delay:0s!important;}}
@media(max-width:900px){{.card,.panel,.gcard,.container,.stage{{width:100%!important;min-width:0!important;max-width:100%!important;padding:clamp(20px,5vw,48px)!important;}}}}
</style>
"""
    safe_css = f"<style>html,body{{width:{width}px!important;height:{height}px!important;overflow:hidden!important;}} .subbox,.narration-box,[data-subtitle-collide]{{display:none!important;}}</style>"
    if artifact_css:
        safe_css += f'<style data-nanopro-card-css>{artifact_css}</style>'
    # Runtime safe-zone rules must come last so AI-authored CSS cannot restore
    # fixed-width overflow on a smaller cloud viewport.
    safe_css += responsive_css
    # Mount an AI/HTML scene inside a full-frame stage so a short authored card
    # stretches to fill the 9:16 canvas instead of floating at the top with a
    # large empty area beneath it.
    pad = max(24, int(width * .055))
    fit_css = (
        f"html,body{{margin:0;padding:0;width:{width}px;height:{height}px;overflow:hidden;"
        f"background:#000000;color:#F8FAFC;font-family:'Noto Sans Devanagari',Inter,'Segoe UI',system-ui,sans-serif;line-height:1.42;box-sizing:border-box;}}"
        f"[data-nanopro-fit]{{position:absolute;inset:0;z-index:1;display:flex;flex-direction:column;justify-content:center;align-items:stretch;"
        f"padding:{pad}px {pad}px {sub_safe}px;box-sizing:border-box;overflow:hidden;}}"
        f"[data-nanopro-fit]>*{{width:100%;max-width:100%;min-height:100%;box-sizing:border-box;}}"
    )
    # The stage-fit routine and the progress-hook fallback are emitted in <head>
    # (parsed *before* the untrusted scene markup) so a malformed AI fragment can
    # neither swallow them nor paint their source as visible text inside the
    # card. The fit routine waits for DOMContentLoaded; the hook is a plain
    # `||`-guarded definition so the AI's own __setStudioProgress still wins.
    fit_runtime = """<script data-nanopro-fit-runner>
(function(){
  function fit(){
    var stage=document.querySelector('[data-nanopro-fit]');
    if(stage){
      var child=stage.firstElementChild; if(!child) return;
      var cs=getComputedStyle(child);
      if(cs.display==='block'){
        child.style.display='flex'; child.style.flexDirection='column';
        child.style.justifyContent='center'; child.style.alignItems='stretch';
      } else if(cs.display==='grid'){
        child.style.alignContent='center';
      } else if(cs.justifyContent==='normal'||cs.justifyContent==='flex-start'){
        child.style.justifyContent='center';
      }
      return;
    }
    var body=document.body; if(!body) return;
    var bchild=body.firstElementChild; if(!bchild) return;
    var bccs=getComputedStyle(bchild);
    if(bccs.position==='absolute'||bccs.position==='fixed') return;
    if(bchild.getBoundingClientRect().height >= window.innerHeight - 40) return;
    var bcs=getComputedStyle(body);
    body.style.display='flex'; body.style.flexDirection='column';
    body.style.justifyContent='center'; body.style.minHeight='100vh';
    bchild.style.minHeight=(window.innerHeight - (parseFloat(bcs.paddingTop)||0) - (parseFloat(bcs.paddingBottom)||0))+'px';
  }
  function run(){ fit(); window.addEventListener('resize',fit); setTimeout(fit,150); setTimeout(fit,500); }
  if(document.readyState==='loading'){ document.addEventListener('DOMContentLoaded',run); } else { run(); }
})();
</script>"""
    fallback_hook = """<script data-nanopro-progress-hook>
window.__setStudioProgress=window.__setStudioProgress||function(p,curTime,energy){
  if(window.__npUpdateHud) window.__npUpdateHud(p,curTime,energy);
  document.documentElement.style.setProperty('--p', p);
  document.querySelectorAll('[data-stage]').forEach((el,i)=>{
    const th=Number(el.getAttribute('data-stage')||i+1)/6;
    el.style.opacity=p>=th?1:Math.max(0,(p-th+0.18)/0.18);
  });
};
</script>"""
    # Stray end tags for every raw-text / RCDATA element. Appended right after
    # the untrusted scene markup they are ignored for well-formed HTML, but if
    # the AI accidentally left one of these elements open (e.g. an unclosed
    # <textarea>/<xmp> used to display code) the parser closes it here instead of
    # swallowing the wrapper's closing tags and artifacts and painting them as
    # visible text.
    raw_text_fence = (
        "</textarea></xmp></plaintext></title></style></script>"
        "</noscript></iframe></noembed></noframes>"
    )
    if "<html" in txt.lower():
        out = txt.replace("</head>", _STUDIO_HELPER_SCRIPT + _pure_motion_runtime + safe_css + fit_runtime + "</head>", 1) if "</head>" in txt else (_STUDIO_HELPER_SCRIPT + _pure_motion_runtime + safe_css + fit_runtime + txt)
        if "</body>" in out:
            out = out.replace("</body>", raw_text_fence + "</body>", 1)
        elif "</html>" in out:
            out = out.replace("</html>", raw_text_fence + "</html>", 1)
        else:
            out = out + raw_text_fence
        if (artifact_markup or engine_markup or lottie_runtime) and "</body>" in out:
            out = out.replace("</body>", artifact_markup + engine_markup + lottie_runtime + "</body>", 1)
        if "__setStudioProgress" not in out:
            hook = """<script>
window.__setStudioProgress=window.__setStudioProgress||function(p,curTime,energy){
  if(window.__npUpdateHud) window.__npUpdateHud(p,curTime,energy);
  document.documentElement.style.setProperty('--p', p);
  document.querySelectorAll('[data-stage]').forEach((el,i)=>{
    const th=Number(el.getAttribute('data-stage')||i+1)/6;
    const vis=p>=th?1:Math.max(0,(p-th+0.18)/0.18);
    el.style.opacity=vis;
    el.style.transform=`translateY(${(1-vis)*22}px) scale(${0.95+0.05*vis})`;
  });
};</script></body>"""
            out = out.replace("</body>", hud + hook)
        else:
            wrap_fn = """<script>
(function(){
  const _orig = window.__setStudioProgress;
  window.__setStudioProgress = function(p, curTime, energy){
    if(window.__npUpdateHud) window.__npUpdateHud(p, curTime, energy);
    if(typeof _orig === 'function') _orig(p, curTime, energy);
  };
})();
</script>"""
            out = out.replace("</body>", hud + wrap_fn + "</body>") if "</body>" in out else (out + hud + wrap_fn)
        return out

    # Mount an AI/HTML fragment inside a full-frame stage so a short authored
    # card stretches to fill the 9:16 canvas instead of floating at the top with
    # a large empty area beneath it.
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
{_STUDIO_HELPER_SCRIPT}{_pure_motion_runtime}{safe_css}
<style>{fit_css}</style>{fallback_hook}{fit_runtime}
</head><body>{hud}{artifact_markup}<div data-nanopro-fit>{txt}{raw_text_fence}</div>{engine_markup}{lottie_runtime}</body></html>"""


def capture_studio_playwright_frames(
    html_doc: str,
    out_dir: Path,
    w: int,
    h: int,
    duration: float,
    scene: Dict[str, Any],
    scene_words: Optional[List[Dict[str, Any]]],
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
    arg_order: str = "wp_lp",
) -> bool:
    """
    Shared deterministic Chromium frame-capture loop for Studio V2–V5 renderers.
    Uses `device_scale_factor=res_scale` so 4K (`2.0`) captures true vector retina frames at `fps` (30 or 60).
    """
    pw_ok, exe_path = detect_web_engine()
    if not pw_ok:
        return False

    import base64
    import shutil
    from core.tone_engine import compute_synced_visual_progress
    from playwright.sync_api import sync_playwright

    eff_fps = max(1, int(fps or VIDEO_FPS))
    eff_scale = max(0.5, float(res_scale or 1.0))
    ext = "png" if str(frame_ext or "jpg").lower() == "png" else "jpg"
    measured_duration = float((scene or {}).get("audio_duration_sec") or (scene or {}).get("duration") or duration or 0.05)
    duration = max(0.05, measured_duration)
    total_frames = max(1, int(round(measured_duration * eff_fps)))
    jpg_q = 92 if eff_scale >= 1.5 else 95

    tid = threading.get_ident()
    with _POOL_LOCK:
        use_pool = _POOL_ACTIVE
        pooled = _POOL_BROWSERS.get(tid) if use_pool else None

    p = None
    browser = None
    owns_browser = True
    if pooled is not None:
        pw_c, br_c = pooled
        try:
            if br_c.is_connected():
                p, browser = pw_c, br_c
                owns_browser = False
        except Exception:
            pass
        if owns_browser:
            with _POOL_LOCK:
                _POOL_BROWSERS.pop(tid, None)
            try:
                br_c.close()
            except Exception:
                pass
            try:
                pw_c.stop()
            except Exception:
                pass

    if browser is None:
        try:
            p = sync_playwright().start()
        except Exception:
            return False
        args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu-vsync"]
        if sys.platform != "win32":
            args.extend(["--disable-gpu", "--disable-extensions"])
        kwargs: Dict[str, Any] = {
            "headless": True,
            "args": args,
        }
        if exe_path:
            kwargs["executable_path"] = exe_path
        try:
            browser = p.chromium.launch(**kwargs)
        except Exception:
            try:
                p.stop()
            except Exception:
                pass
            return False
        if use_pool:
            with _POOL_LOCK:
                if _POOL_ACTIVE:
                    _POOL_BROWSERS[tid] = (p, browser)
                    owns_browser = False

    try:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=eff_scale)
        page = ctx.new_page()
        try:
            page.set_content(html_doc, wait_until="domcontentloaded", timeout=45000)
        except Exception:
            page.set_content(html_doc, wait_until="commit", timeout=45000)

        try:
            cdp = ctx.new_cdp_session(page)
        except Exception:
            cdp = None

        sc_start = float(scene.get("start_time", 0.0))
        words = list(scene_words or [])
        dur_ms = max(100.0, float(duration) * 1000.0)
        _js_step = (
            "(args) => {"
                    "  if (window.__setStudioProgress) window.__setStudioProgress(args.a, args.b);"
                    "  if (window.__npSeekLottieProgress) window.__npSeekLottieProgress(args.a);"
                    "  if (window.__npSeekCanvasProgress) window.__npSeekCanvasProgress(args.a);"
                    "  if (window.__npSeekThreeProgress) window.__npSeekThreeProgress(args.a);"
                    "  if (window.__npSeekMotionProgress) window.__npSeekMotionProgress(args.a);"
                    "  if (window.__npSeekRiveProgress) window.__npSeekRiveProgress(args.a);"
                    + "".join(
                        f"  if (window.__npSeek{_spec['name']}Progress) window.__npSeek{_spec['name']}Progress(args.a);"
                        for _spec in _EXTRA_ENGINE_SPECS.values()
                    )
            + "  try {"
            "    for (const an of document.getAnimations()) {"
            "      if (an.playState !== 'paused') an.pause();"
            "      an.currentTime = args.ms;"
            "    }"
            "  } catch (e) {}"
            "}"
        )
        prev_out: Optional[Path] = None
        last_wb = -1.0
        for f in range(total_frames):
            lin_p = f / max(1, total_frames - 1)
            cur_t = sc_start + lin_p * duration
            word_blend = compute_synced_visual_progress(lin_p, cur_t, words, tone=tone)
            out_file = out_dir / f"frame_{f:04d}.{ext}"
            # Smart frame cadence: capture 30Hz unique frames at 60fps & reuse steady pauses via zero-copy hardlink
            is_last = (f == total_frames - 1)
            should_reuse = (
                prev_out is not None
                and not is_last
                and (
                    (eff_fps >= 45 and (f % 2 == 1))
                    or (abs(word_blend - last_wb) < 0.0018 and lin_p >= 0.88)
                )
            )
            if should_reuse:
                try:
                    os.link(prev_out, out_file)
                except Exception:
                    shutil.copyfile(prev_out, out_file)
                continue
            frame_ms = round(lin_p * dur_ms, 2)
            if arg_order == "lp_wp":
                page.evaluate(_js_step, {"a": round(lin_p, 4), "b": round(word_blend, 4), "ms": frame_ms})
            else:
                page.evaluate(_js_step, {"a": round(word_blend, 4), "b": round(lin_p, 4), "ms": frame_ms})
            if cdp is not None:
                try:
                    params: Dict[str, Any] = {"format": "png" if ext == "png" else "jpeg", "fromSurface": True, "optimizeForSpeed": True}
                    if eff_scale > 1.01:
                        params["clip"] = {"x": 0, "y": 0, "width": w, "height": h, "scale": eff_scale}
                    if ext != "png":
                        params["quality"] = jpg_q
                    res = cdp.send("Page.captureScreenshot", params)
                    out_file.write_bytes(base64.b64decode(res["data"]))
                    prev_out = out_file
                    last_wb = word_blend
                    continue
                except Exception:
                    cdp = None
            try:
                if ext == "png":
                    page.screenshot(path=str(out_file), type="png", timeout=90000, animations="disabled")
                else:
                    page.screenshot(path=str(out_file), type="jpeg", quality=jpg_q, timeout=90000, animations="disabled")
            except Exception:
                page.screenshot(path=str(out_file), type="jpeg" if ext == "jpg" else "png",
                                quality=90, timeout=90000, animations="allow", caret="initial")
            prev_out = out_file
            last_wb = word_blend
        ctx.close()
        return True
    finally:
        if owns_browser:
            try:
                if browser is not None:
                    browser.close()
            except Exception:
                pass
            try:
                if p is not None:
                    p.stop()
            except Exception:
                pass


def render_web_generative_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int = 4,
    format_ratio: str = "9:16",
    watermark: str = DEFAULT_WATERMARK,
    scene_words: List[Dict[str, Any]] = None,
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
    progress_callback: Optional[Callable[[int, int], None]] = None,
    out_dir_override: Optional[Path] = None,
    out_filename_override: Optional[str] = None,
) -> Optional[List[Path]]:
    """
    Renders true HTML5 / CSS3 / Canvas 3D / SVG motion graphics deterministically at 30/60fps via Playwright + Chromium.
    Includes automatic JS-error fallback -> Topic-Adaptive Multi-Archetype 3D HTML5 Synthesizer, plus unified Studio HUD!
    """
    ok, exe_path = detect_web_engine()
    if not ok:
        return None

    requested_fps = int(fps or VIDEO_FPS)
    preview_only = requested_fps <= 1
    eff_fps = max(1, requested_fps)
    eff_scale = max(0.5, float(res_scale or 1.0))
    ext = "png" if str(frame_ext or "jpg").lower() == "png" else "jpg"
    duration = max(0.05, float(scene.get("audio_duration_sec") or scene.get("duration") or 0.05))
    total_frames = 1 if preview_only else max(1, round(duration * eff_fps))
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    canvas_w = spec.get("width", VIDEO_WIDTH)
    canvas_h = spec.get("height", VIDEO_HEIGHT)

    scene_frames_dir = Path(out_dir_override) if out_dir_override else (OUTPUT_DIR / f"scene_{scene_idx:02d}_frames")
    if not out_dir_override and scene_frames_dir.exists():
        for old_f in scene_frames_dir.glob("frame_*.*"):
            try:
                old_f.unlink()
            except Exception:
                pass
    scene_frames_dir.mkdir(parents=True, exist_ok=True)

    visual_data = scene.get("visual_data") or {}
    card_data = scene.get("html_card_data") if isinstance(scene.get("html_card_data"), dict) else {}
    card_css = str(card_data.get("css") or visual_data.get("css") or "").strip()
    card_svg = str(card_data.get("svg") or visual_data.get("svg") or "").strip()
    card_lottie = card_data.get("lottie") or visual_data.get("lottie")
    # Only the AI-authored SVG / Lottie are mounted as live layers; the locally
    # generated fallbacks stay editor-only so they cannot duplicate the card's
    # own diagram behind the scene.
    if not bool(card_data.get("ai_authored_svg") or visual_data.get("ai_authored_svg")):
        card_svg = ""
    if not bool(card_data.get("ai_authored_lottie") or visual_data.get("ai_authored_lottie")):
        card_lottie = None
    # Advanced engines (Canvas frame module / Three.js / GSAP+Pixi / Rive) are
    # only mounted when the AI authored them; the same provenance flags keep
    # hand-written local fallbacks out of the frame.
    card_canvas = str(card_data.get("canvas") or visual_data.get("canvas") or "").strip()
    card_three = str(card_data.get("three") or visual_data.get("three") or "").strip()
    card_motion = str(card_data.get("gsap") or visual_data.get("gsap") or "").strip()
    card_rive = str(card_data.get("rive") or visual_data.get("rive") or "").strip()
    card_rive_url = str(card_data.get("rive_url") or visual_data.get("rive_url") or "").strip()
    if not bool(card_data.get("ai_authored_canvas") or visual_data.get("ai_authored_canvas")):
        card_canvas = ""
    if not bool(card_data.get("ai_authored_three") or visual_data.get("ai_authored_three")):
        card_three = ""
    if not bool(card_data.get("ai_authored_gsap") or visual_data.get("ai_authored_gsap")):
        card_motion = ""
    if not bool(card_data.get("ai_authored_rive") or visual_data.get("ai_authored_rive")):
        card_rive = ""
        card_rive_url = ""
    # Extended engine family (Babylon / Anime / Typed / Particles / D3 /
    # ECharts / Chart.js / Mermaid / Cytoscape / Rough / Two / Matter / ...).
    # Enforce AT MOST 1 active full-stage JS engine per scene inside rendered MP4
    # frames so two full-screen engines NEVER pile on top of each other.
    _srm_early = str(scene.get("studio_renderer_mode") or visual_data.get("studio_renderer_mode") or "").strip().lower()
    _force_adv = _srm_early in {"advance_50", "advance_engines"}
    if _force_adv:
        # In Advance 50 mode, honor topic-adaptive engine adapters even when ai_authored_* wasn't set.
        card_canvas = str(card_data.get("canvas") or visual_data.get("canvas") or "").strip()
        card_three = str(card_data.get("three") or visual_data.get("three") or "").strip()
        card_motion = str(card_data.get("gsap") or visual_data.get("gsap") or "").strip()
        card_rive = str(card_data.get("rive") or visual_data.get("rive") or "").strip()
        card_rive_url = str(card_data.get("rive_url") or visual_data.get("rive_url") or "").strip()
    _active_raw = card_data.get("active_engines")
    if _active_raw is None:
        _active_raw = visual_data.get("active_engines")
    _active_set = (
        {str(x).strip().lower() for x in _active_raw if str(x).strip()}
        if isinstance(_active_raw, (list, tuple, set)) and len(_active_raw) > 0
        else None
    )
    _mounted_engine_chosen = False
    if _active_set is not None:
        _picked_core = ""
        for _ck in ("three", "gsap", "rive", "canvas"):
            _cv = {"three": card_three, "gsap": card_motion, "rive": card_rive, "canvas": card_canvas}[_ck]
            if _ck in _active_set and _cv and not _picked_core:
                _picked_core = _ck
        if _picked_core != "canvas":
            card_canvas = ""
        if _picked_core != "three":
            card_three = ""
        if _picked_core != "gsap":
            card_motion = ""
        if _picked_core != "rive":
            card_rive = ""
            card_rive_url = ""
        if _picked_core:
            _mounted_engine_chosen = True
    extra_codes: Dict[str, str] = {}
    for _key in _EXTRA_ENGINE_SPECS:
        _val = str(card_data.get(_key) or visual_data.get(_key) or "").strip()
        if _val and not _force_adv and not bool(card_data.get(f"ai_authored_{_key}") or visual_data.get(f"ai_authored_{_key}")):
            _val = ""
        if _active_set is not None and _key not in _active_set:
            _val = ""
        if _val and _mounted_engine_chosen:
            _val = ""
        elif _val:
            _mounted_engine_chosen = True
        extra_codes[_key] = _val
    needs_webgl = bool(card_three or card_motion or card_rive) or any(
        extra_codes[_k] for _k in _EXTRA_ENGINE_SPECS if _EXTRA_ENGINE_SPECS[_k].get("webgl")
    )
    needs_webgpu = any(
        extra_codes[_k] for _k in _EXTRA_ENGINE_SPECS if _EXTRA_ENGINE_SPECS[_k].get("webgpu")
    )
    from core.tone_engine import get_tone_profile
    t_prof = get_tone_profile(tone, scene_tone=scene.get("scene_tone"), role=scene.get("role"), idx=scene_idx - 1)
    effective_tone = t_prof["key"]
    art_style = str(visual_data.get("art_style") or scene.get("art_style") or t_prof.get("preferred_world") or "editorial_dark").strip()
    topic_seed = str(scene.get("topic") or visual_data.get("title") or "").strip()
    world = resolve_studio_world(art_style=art_style, tone=effective_tone, visual_data=visual_data, topic=topic_seed)
    web_rev_pow = float(t_prof.get("reveal_power", 0.96))

    # The five-tab editor writes html_card_data first, but old cached blueprints
    # can contain a title-only card there.  For HTML 2.5D, reject sparse cached
    # markup at the final render boundary and rebuild the rich shell from the
    # scene's current AI-authored title/blocks/narration.  This makes the fix
    # effective even when the user renders without regenerating the blueprint.
    _is_html25d = str(scene.get("visual_mode") or visual_data.get("visual_mode") or "").lower() in {"html25d", "web_scene"}
    _card_html = str(card_data.get("html") or "").strip()
    _visual_html = str(visual_data.get("html") or visual_data.get("web_code") or "").strip()
    raw_html = _card_html or _visual_html
    # Quality gate: reject empty, ultra-sparse, or asset-path-leaking AI markup
    # so broken tiny-text fragments never ship straight into the final MP4.
    _has_path_leak = bool(re.search(r"code_snippets/[a-zA-Z0-9_\-/\.]+", raw_html + "\n" + card_css + "\n" + card_svg))
    _visible_text = re.sub(r"<[^>]+>", " ", raw_html)
    _visible_text = re.sub(r"\s+", " ", _visible_text).strip()
    _has_rich_structure = bool(
        re.search(r"(card|panel|gcard|grid|flex|chart|bar|node|metric|stat|glass|border-radius|box-shadow|linear-gradient)", raw_html + "\n" + card_css, re.I)
    )
    _is_sparse_ai_html = bool(
        raw_html and (
            _has_path_leak
            or len(_visible_text) < 28
            or (len(card_css) < 120 and not re.search(r"style\s*=", raw_html, re.I))
            or (len(raw_html) < 420 and not _has_rich_structure and len(card_svg) < 350 and not card_three and not card_canvas)
            or (bool(card_three or card_canvas or extra_codes) and re.search(r"background(?:-color)?\s*:\s*(#000|#050|#060|#0a0|black|rgb\(\s*0)", raw_html + "\n" + card_css, re.I))
        )
    )
    if _is_sparse_ai_html:
        print(
            f"[HTML25D QA] Scene {scene_idx} AI HTML rejected (len={len(raw_html)}, text={len(_visible_text)}, path_leak={_has_path_leak}); using rich topic-adaptive 3D HTML5 synthesizer."
        )
        raw_html = ""
    fallback_html = _build_default_webgl_html(
        scene, world, canvas_w, canvas_h, watermark, scene_idx=scene_idx, total_scenes=total_scenes
    )
    _srm = str(scene.get("studio_renderer_mode") or visual_data.get("studio_renderer_mode") or "").strip().lower()
    _has_advance_engine = bool(card_canvas or card_three or card_motion or card_rive or any(extra_codes.values()))
    if _srm in {"advance_50", "advance_engines"} or _has_advance_engine:
        # Forcefully mount the real Advance JS/WebGL/Shader/Chart/Graph/Physics engine
        # via _wrap_custom_html — NEVER let legacy templates/diagrams wipe it out!
        if not raw_html:
            _t_adv = html.escape(str(visual_data.get("title") or scene.get("title") or f"Scene {scene_idx}").strip())
            raw_html = f'<div class="scene"><h1 class="title">{_t_adv}</h1></div>'
    elif _srm == "radial_universe":
        try:
            from core.radial_canvas_engine import build_radial_universe_html
            _ru_scenes = list(scene.get("_all_scenes") or visual_data.get("_all_scenes") or [scene])
            _ru_topic = str(scene.get("topic") or visual_data.get("topic") or topic_seed)
            fallback_html = build_radial_universe_html(
                topic=_ru_topic, scenes=_ru_scenes, active_scene_idx=scene_idx,
                width=canvas_w, height=canvas_h,
            )
            raw_html = ""
        except Exception as _ru_exc:
            print(f"[RadialUniverse] skipped ({_ru_exc})")
    elif _srm == "ai_direct_code":
        try:
            from core.ai_direct_code_engine import generate_ai_direct_scene_html
            _ai_topic = str(scene.get("topic") or visual_data.get("topic") or topic_seed)
            _ai_html, _ai_src = generate_ai_direct_scene_html(
                scene, topic=_ai_topic, scene_idx=scene_idx, total_scenes=total_scenes,
                width=canvas_w, height=canvas_h,
            )
            if _ai_html:
                print(f"[AI Direct Code] Scene {scene_idx} authored via {_ai_src} ({len(_ai_html)} chars)")
                fallback_html = _ai_html
                raw_html = ""
            else:
                print(f"[AI Direct Code] Scene {scene_idx} failed ({_ai_src}); falling back to Living Diagram.")
                from core.living_diagram_engine import build_living_diagram_html
                fallback_html = build_living_diagram_html(
                    scene, scene_idx=scene_idx, total_scenes=total_scenes,
                    width=canvas_w, height=canvas_h, watermark=watermark, topic=_ai_topic,
                )
                raw_html = ""
        except Exception as _adc_exc:
            print(f"[AI Direct Code] Scene {scene_idx} error ({_adc_exc})")
    elif _srm == "living_diagram":
        try:
            from core.living_diagram_engine import build_living_diagram_html
            fallback_html = build_living_diagram_html(
                scene, scene_idx=scene_idx, total_scenes=total_scenes,
                width=canvas_w, height=canvas_h, watermark=watermark,
                topic=str(scene.get("topic") or visual_data.get("topic") or topic_seed),
            )
            raw_html = ""
        except Exception as _ld_exc:
            print(f"[LivingDiagram] skipped ({_ld_exc})")
    _use_studio_tpl = (
        not _has_advance_engine
        and _srm not in {"advance_50", "advance_engines"}
        and (
            _srm == "studio_template"
            or (_srm not in {"living_diagram", "ai_direct_code", "radial_universe"} and (_is_sparse_ai_html or (_is_html25d and not raw_html) or (not raw_html)))
        )
    )
    if _use_studio_tpl:
        try:
            from core.studio_templates import build_studio_template_html
            fallback_html = build_studio_template_html(
                scene, scene_idx=scene_idx, total_scenes=total_scenes,
                width=canvas_w, height=canvas_h, watermark=watermark,
                topic=str(scene.get("topic") or visual_data.get("topic") or topic_seed),
            )
            raw_html = ""
        except Exception as _tpl_exc:
            print(f"[StudioTemplates] fallback skipped ({_tpl_exc})")
    html_doc = (
        _wrap_custom_html(
            raw_html, canvas_w, canvas_h, scene_idx=scene_idx, total_scenes=total_scenes,
            world=world, watermark=watermark, css_text=card_css, svg_text=card_svg,
            lottie_data=card_lottie, canvas_code=card_canvas, three_code=card_three,
            motion_code=card_motion, rive_code=card_rive, rive_url=card_rive_url,
            extra_codes=extra_codes,
            mood_profile=visual_data.get("mood_profile") if isinstance(visual_data.get("mood_profile"), dict) else None,
            motion_curve=(scene.get("motion_curve") or visual_data.get("motion_curve")) if isinstance(scene.get("motion_curve") or visual_data.get("motion_curve"), dict) else None,
            word_triggers=(visual_data.get("word_triggers") or card_data.get("word_triggers")) if isinstance(visual_data.get("word_triggers") or card_data.get("word_triggers"), list) else None,
            entry_transition=str(visual_data.get("entry_transition") or card_data.get("entry_transition") or ""),
            visual_effect=str(visual_data.get("visual_effect") or card_data.get("visual_effect") or ""),
        )
        if raw_html
        else fallback_html
    )

    frame_paths: List[Path] = []
    sc_start = float(scene.get("start_time", 0.0))
    browser = None
    playwright = None
    context = None
    _pending_self_heal: Optional[Dict[str, Any]] = None
    try:
        from playwright.sync_api import sync_playwright
        playwright = sync_playwright().start()
        _launch_args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu-vsync"]
        if needs_webgl:
            # Three.js / PixiJS / Rive need a WebGL context; force the
            # deterministic SwiftShader software renderer so headless clouds
            # without a GPU still paint identical frames.
            _launch_args.extend([
                "--use-gl=angle", "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
            ])
        if needs_webgpu:
            # WebGPU/WGSL scenes need the Dawn backend enabled; SwiftShader
            # provides a CPU adapter so GPU-less capture hosts still paint.
            _launch_args.extend([
                "--enable-unsafe-webgpu", "--enable-features=Vulkan",
                "--use-webgpu-adapter=swiftshader", "--ignore-gpu-blocklist",
                "--enable-unsafe-swiftshader",
            ])
        kwargs: Dict[str, Any] = {"headless": True, "args": _launch_args}
        if exe_path:
            kwargs["executable_path"] = exe_path
        browser = playwright.chromium.launch(**kwargs)
        context = browser.new_context(viewport={"width": canvas_w, "height": canvas_h}, device_scale_factor=eff_scale)
        page = context.new_page()
        try:
            cdp = context.new_cdp_session(page)
        except Exception:
            cdp = None
        page_errors: List[str] = []
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        page.set_content(html_doc, wait_until="domcontentloaded", timeout=10000)
        # Let async engines (Rapier WASM init, Mermaid render, WebGPU adapter) settle cleanly.
        try:
            page.evaluate(
                "() => Promise.race(["
                "Promise.allSettled(Object.values(window.__npEngineReady || {})),"
                "new Promise(r => setTimeout(r, 3000))"
                "])"
            )
        except Exception:
            pass

        # Smoke test progress callback on custom AI HTML; swap cleanly to rich multi-archetype HTML if AI code threw errors
        if raw_html:
            try:
                page.evaluate(f"if (window.__setStudioProgress) window.__setStudioProgress(0.5, {sc_start:.3f}, 0.75);")
                body_len = page.evaluate("() => (document.body.innerText || '').trim().length + document.querySelectorAll('svg,canvas').length")
            except Exception:
                body_len = 0
                page_errors.append("eval_error")
            if (page_errors or (body_len or 0) < 2) and not _force_adv:
                page.set_content(fallback_html, wait_until="domcontentloaded", timeout=10000)
            elif page_errors and _force_adv:
                print(f"[Advance50] Scene {scene_idx} JS note (kept Advance Engine, zero template swap): {page_errors[:2]}")

        from core.interactive_fx import compute_voice_stage_timeline, eval_voice_gates
        voice_tl = scene.get("_voice_tl") or compute_voice_stage_timeline(scene, duration, scene_words)
        wps = (len(scene_words) / max(0.5, duration)) if scene_words else 2.5
        pace_boost = max(0.96, min(1.06, wps / 2.95))
        _extra_seek_js = "".join(
            f" if (window.__npSeek{_spec['name']}Progress) window.__npSeek{_spec['name']}Progress(args.p);"
            for _spec in _EXTRA_ENGINE_SPECS.values()
        )

        from core.render_control import raise_if_cancelled
        for f in range(total_frames):
            raise_if_cancelled(msg="Render stopped by user during frame capture.")
            lin_p = 0.68 if preview_only else f / max(1, total_frames - 1)
            cur_t = sc_start + lin_p * duration
            energy = 0.55
            word_p = lin_p
            if scene_words and not preview_only:
                spoken = 0
                for w in scene_words:
                    ws = float(w.get("start", 0.0))
                    we = float(w.get("end", ws + 0.25))
                    if ws <= cur_t:
                        spoken += 1
                    if ws <= cur_t <= we:
                        energy = 0.95
                word_p = spoken / max(1, len(scene_words))
            if preview_only:
                # Settled mid-late preview so transitions finished & progressive cards/icons read brightly
                eff_p = 0.72
            else:
                raw_p = min(1.0, (0.65 * word_p + 0.35 * lin_p) * pace_boost)
                eff_p = 1.0 if lin_p >= 0.94 else min(1.0, (raw_p ** web_rev_pow) * (1.05 if web_rev_pow < 0.95 else 1.02))
            fx_st = eval_voice_gates(voice_tl, lin_p)
            page.evaluate(
                    "(args) => { if (window.__setStudioProgress) window.__setStudioProgress(args.p, args.t, args.e, args.g, args.w, args.fxl, args.act); if (window.__npSeekLottieProgress) window.__npSeekLottieProgress(args.p); if (window.__npSeekCanvasProgress) window.__npSeekCanvasProgress(args.p); if (window.__npSeekThreeProgress) window.__npSeekThreeProgress(args.p); if (window.__npSeekMotionProgress) window.__npSeekMotionProgress(args.p); if (window.__npSeekRiveProgress) window.__npSeekRiveProgress(args.p); if (window.__npWordPulse) window.__npWordPulse(args.p, args.w);" + _extra_seek_js + " }",
                {
                    "p": round(eff_p, 5),
                    "t": round(cur_t, 4),
                    "e": round(energy, 3),
                    "g": fx_st["gates"],
                    "w": fx_st["cur_word"],
                    "fxl": fx_st["fx_label"],
                    "act": fx_st["active_idx"],
                },
            )
            if f == 0:
                try:
                    _eng_errs = page.evaluate("() => window.__npEngineErrors || {}")
                    if _eng_errs:
                        print(f"[EngineJS] Scene {scene_idx} runtime errors: {_eng_errs}")
                    _has_fatal = bool(_eng_errs or page_errors)
                except Exception:
                    _eng_errs = {}
                    _has_fatal = False
                if _has_fatal and not scene.get("_js_self_healed") and _force_adv:
                    try:
                        _dom_score = page.evaluate(
                            "() => { const h = document.querySelector('.np-engine-layer'); "
                            "if (!h) return 0; const t = (h.innerText || '').trim().length; "
                            "const prim = h.querySelectorAll('svg path,svg rect,svg circle,svg text,svg polygon,svg line,svg ellipse,svg polyline').length; "
                            "const cv = h.querySelectorAll('canvas').length; return (t >= 18 ? t : 0) + prim * 5 + cv * 15; }"
                        )
                    except Exception:
                        _dom_score = 0
                    if int(_dom_score or 0) < 25:
                        _err_txt = "; ".join(list(_eng_errs.values()) + page_errors)[:220]
                        print(f"[EngineJS Self-Heal] Scene {scene_idx} empty after JS error ({_err_txt}); requesting 1x AI repair...")
                        try:
                            from core.html25d_engines import author_scene_engines_batch
                            from core.new_nanopro_flow import _llm_complete_raw_json
                            _ek_list = [k for k, v in extra_codes.items() if v] or list((card_data.get("active_engines") or [])[:1])
                            if _ek_list:
                                _healed_scene = dict(scene)
                                _healed_scene["_js_self_healed"] = True
                                _healed_vd = dict(visual_data)
                                _healed_vd["director_cut"] = (
                                    str(_healed_vd.get("director_cut") or "")
                                    + f" [FIX RUNTIME JS ERROR: {_err_txt}. ALWAYS use document.createElementNS, check null refs, render crisp visible DOM/SVG nodes inside (w,h)!]"
                                )
                                _healed_scene["visual_data"] = _healed_vd
                                _healed_scene["html_card_data"] = dict(card_data)
                                _outcomes = author_scene_engines_batch(
                                    _healed_scene,
                                    str(scene.get("topic") or visual_data.get("title") or ""),
                                    _ek_list[:1],
                                    _llm_complete_raw_json,
                                    idx=max(0, scene_idx - 1),
                                    allow_local_fallback=False,
                                    strict_validation=True,
                                )
                                if _outcomes.get(_ek_list[0]) == "ai":
                                    _pending_self_heal = _healed_scene
                                    break
                        except Exception as _sh_exc:
                            print(f"[EngineJS Self-Heal] skipped ({_sh_exc})")
            fpath = (
                scene_frames_dir / str(out_filename_override)
                if (preview_only and out_filename_override)
                else (scene_frames_dir / f"frame_{f:04d}.{ext}")
            )
            try:
                if cdp is None:
                    raise RuntimeError("CDP screenshot capture unavailable")
                capture_args: Dict[str, Any] = {
                    "format": "png" if ext == "png" else "jpeg",
                    "fromSurface": True,
                    "optimizeForSpeed": True,
                }
                if ext != "png":
                    capture_args["quality"] = 90
                image_data = cdp.send("Page.captureScreenshot", capture_args)["data"]
                fpath.write_bytes(base64.b64decode(image_data))
            except Exception:
                cdp = None
                screenshot_options: Dict[str, Any] = {
                    "path": str(fpath),
                    "type": "png" if ext == "png" else "jpeg",
                    "timeout": 90000,
                }
                if ext != "png":
                    screenshot_options["quality"] = 90
                page.screenshot(**screenshot_options)
            frame_paths.append(fpath)
            if progress_callback and ((f + 1) % max(1, eff_fps // 2) == 0 or f + 1 == total_frames):
                try:
                    progress_callback(f + 1, total_frames)
                except Exception as _cb_exc:
                    from core.render_control import RenderCancelled
                    if isinstance(_cb_exc, RenderCancelled):
                        raise
                    print(f"[WebGen WARN] progress_callback ignored: {_cb_exc}")

        if _pending_self_heal is None:
            return frame_paths
    except Exception as _wge_exc:
        print(f"[WebGen ERROR] Scene {scene_idx} failed: {type(_wge_exc).__name__}: {_wge_exc}")
        return None
    finally:
        try:
            if context is not None:
                context.close()
        except Exception:
            pass
        try:
            if browser is not None:
                browser.close()
        except Exception:
            pass
        try:
            if playwright is not None:
                playwright.stop()
        except Exception:
            pass
    if _pending_self_heal is not None:
        return render_web_generative_frames(
            _pending_self_heal, scene_idx, total_scenes=total_scenes,
            format_ratio=format_ratio, watermark=watermark,
            scene_words=scene_words, tone=tone, fps=fps,
            res_scale=res_scale, frame_ext=frame_ext,
            progress_callback=progress_callback,
            out_dir_override=out_dir_override,
            out_filename_override=out_filename_override,
        )
