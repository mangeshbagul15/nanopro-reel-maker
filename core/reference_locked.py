"""Reference-locked ETL and banking explainer helpers.

The reference mode keeps the approved 3D visual language while adding deterministic
component-level motion overlays. The underlying concept images remain the visual
anchor; motion profiles provide animated data flow, validation, batch and camera cues.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Sequence


REPO_ROOT = Path(__file__).resolve().parents[1]
BUILTIN_REFERENCE_DIR = REPO_ROOT / "assets" / "reference_etl"
BUILTIN_REFERENCES = [
    BUILTIN_REFERENCE_DIR / "cinematic.png",
    BUILTIN_REFERENCE_DIR / "pipeline.png",
    BUILTIN_REFERENCE_DIR / "corporate.png",
    BUILTIN_REFERENCE_DIR / "banking_pipeline.png",
]

ETL_SCENES = [
    ("Change signal enters", "A new requirement enters the controlled ETL flow.", "cinematic.png", "etl_signal"),
    ("Assess schema impact", "Check existing tables, fields, and dependencies before editing.", "pipeline.png", "schema_scan"),
    ("Trace downstream consumers", "Map every application and report that consumes the data.", "cinematic.png", "consumer_trace"),
    ("Validate test coverage", "Update test cases and validate the changed data contract.", "pipeline.png", "validation"),
    ("Review timeline impact", "Confirm the delivery and rollout impact with the team.", "corporate.png", "timeline"),
    ("Choose release path", "Decide whether the approved change belongs in this release or the next iteration.", "pipeline.png", "release_gate"),
    ("Update mapping and docs", "After approval, update mappings, documentation, and ownership notes.", "corporate.png", "documentation"),
    ("Ship with confidence", "The final pipeline is aligned, tested, and ready for controlled release.", "cinematic.png", "ship"),
]

BANKING_SCENE_SETS = {
    "oltp_warehouse": [
        ("Fast banking writes", "Customer, account, transaction, ledger and loan records land with ACID consistency.", "cinematic.png", "bank_oltp"),
        ("ACID commit gate", "The operational database protects each financial write before it is released downstream.", "pipeline.png", "bank_acid"),
        ("Stage for history", "Committed records move through a controlled staging layer before reporting loads.", "cinematic.png", "bank_staging"),
        ("Aggregate safely", "Amounts and balances are aggregated without changing the source of truth.", "pipeline.png", "bank_aggregate"),
        ("Build warehouse history", "The reporting layer preserves historical customer and transaction context.", "corporate.png", "bank_warehouse"),
        ("Serve reports", "Dashboards read optimized reporting tables instead of competing with operational writes.", "pipeline.png", "bank_reporting"),
        ("Reconcile totals", "Row counts and amount totals reconcile between the source and reporting layers.", "corporate.png", "bank_reconcile"),
        ("Keep both layers aligned", "Fast OLTP and historical reporting work together with controlled data movement.", "cinematic.png", "bank_ship"),
    ],
    "sql_basics": [
        ("Select the banking rows", "Start with customer, account and transaction records needed for the question.", "pipeline.png", "sql_select"),
        ("Filter the scope", "Filter dates, account status and transaction types before aggregating amounts.", "cinematic.png", "sql_filter"),
        ("Join related tables", "Join accounts to customers and transactions while preserving the intended row grain.", "pipeline.png", "sql_join"),
        ("Group and aggregate", "Group by account or customer and calculate count and sum safely.", "cinematic.png", "sql_group"),
        ("Handle missing values", "Use COALESCE or NVL so NULL balances do not break a banking report.", "pipeline.png", "sql_null"),
        ("Check duplicate rows", "DISTINCT and key-aware joins prevent accidental double counting.", "corporate.png", "sql_distinct"),
        ("Validate the result", "Compare result counts and amount totals with a trusted control query.", "pipeline.png", "sql_validate"),
        ("Publish the query", "The final SQL result is ready for a controlled report or downstream load.", "cinematic.png", "sql_ship"),
    ],
    "keys_integrity": [
        ("Define the banking grain", "Set the identity of customer, account, transaction, ledger and loan records.", "cinematic.png", "key_grain"),
        ("Protect primary keys", "Every record receives a stable primary key before it enters the relationship graph.", "pipeline.png", "key_primary"),
        ("Link foreign keys", "Account, transaction and loan records connect back to valid customer relationships.", "cinematic.png", "key_foreign"),
        ("Enforce uniqueness", "Duplicate business identifiers are stopped before they create bad financial records.", "pipeline.png", "key_unique"),
        ("Reject NULL violations", "Required fields pass a NOT NULL gate; incomplete records move to quarantine.", "corporate.png", "key_notnull"),
        ("Protect money precision", "Exact numeric types preserve currency amounts without floating-point drift.", "pipeline.png", "key_numeric"),
        ("Run integrity checks", "Constraints and reconciliation checks confirm that the schema is trustworthy.", "corporate.png", "key_check"),
        ("Release clean data", "Only valid, linked and precise records continue to the banking pipeline.", "cinematic.png", "key_ship"),
    ],
    "staging_incremental": [
        ("Extract source changes", "Collect customer and transaction records from the banking source systems.", "cinematic.png", "etl_extract"),
        ("Land in staging", "Place the batch in an isolated staging layer before touching target tables.", "pipeline.png", "etl_stage"),
        ("Track the watermark", "The last successful timestamp or batch marker defines the next incremental window.", "cinematic.png", "etl_watermark"),
        ("Detect CDC changes", "Insert, update and delete events travel through the change-data route.", "pipeline.png", "etl_cdc"),
        ("Transform the batch", "Normalize fields, map codes and calculate derived banking measures.", "corporate.png", "etl_transform"),
        ("Validate before load", "Row counts, schema checks and amount totals gate the target load.", "pipeline.png", "etl_validate"),
        ("Load warehouse history", "Append or merge the approved incremental records into historical targets.", "corporate.png", "etl_load"),
        ("Advance the checkpoint", "Only a successful load advances the watermark for the next batch.", "cinematic.png", "etl_ship"),
    ],
    "batch_basics": [
        ("Start of Day", "SOD opens the banking processing window and initializes the control batch.", "cinematic.png", "batch_sod"),
        ("Load opening controls", "Beginning balances, calendars and batch parameters are checked before processing.", "pipeline.png", "batch_bod"),
        ("Process the day", "Transactions move through the active batch route with live control totals.", "corporate.png", "batch_process"),
        ("Check row counts", "Expected and actual record counts are compared at each checkpoint.", "pipeline.png", "batch_rows"),
        ("Check amount totals", "Debit, credit and balance totals reconcile before closing the batch.", "cinematic.png", "batch_amounts"),
        ("Write batch logs", "Every step writes a durable status, timestamp and control-log entry.", "pipeline.png", "batch_logs"),
        ("Retry safely", "A failed step loops back to its checkpoint without duplicating completed work.", "corporate.png", "batch_retry"),
        ("End of Day", "EOD closes the cycle only after controls pass and the final batch is released.", "cinematic.png", "batch_eod"),
    ],
    "views_indexes": [
        ("Build a clean banking view", "A view presents trusted customer and account fields without copying the source tables.", "pipeline.png", "view_select"),
        ("Mask sensitive columns", "Reporting views expose only approved fields while hiding sensitive banking attributes.", "corporate.png", "view_mask"),
        ("Read the index path", "An index helps the database locate account and transaction rows without scanning everything.", "cinematic.png", "index_scan"),
        ("B-tree lookup", "A B-tree index narrows a selective date or account lookup through ordered branches.", "pipeline.png", "index_btree"),
        ("Composite index order", "Column order matters when a composite index supports the real banking filter pattern.", "corporate.png", "index_composite"),
        ("Stored procedure control", "A stored procedure packages repeatable validation or posting logic behind one call.", "pipeline.png", "stored_proc"),
        ("Trigger with caution", "Triggers can enforce a local rule, but hidden side effects must be documented and tested.", "corporate.png", "trigger_caution"),
        ("Publish governed reporting", "The final view and access path are clear, explainable and ready for controlled reporting.", "cinematic.png", "view_ship"),
    ],
    "joins_aggregations": [
        ("Set the row grain", "Decide whether the result is one row per customer, account or transaction before joining.", "cinematic.png", "join_grain"),
        ("INNER JOIN match", "Only customer and account records with a valid relationship continue through the matched path.", "pipeline.png", "join_inner"),
        ("LEFT JOIN preserve", "A LEFT JOIN keeps the customer even when no transaction exists for the selected period.", "corporate.png", "join_left"),
        ("Filter before totals", "Use WHERE for row-level date and status filters before the aggregation stage.", "pipeline.png", "join_where"),
        ("GROUP BY account", "Group transactions at the correct account grain before calculating daily totals.", "cinematic.png", "join_group"),
        ("HAVING the groups", "HAVING filters aggregated results such as accounts whose daily total exceeds a threshold.", "pipeline.png", "join_having"),
        ("SUM and COUNT controls", "Compare amount sums and row counts so a join does not silently double-count money.", "corporate.png", "join_reconcile"),
        ("Publish the query", "The final join plan is readable, tested and safe for a banking report.", "cinematic.png", "join_ship"),
    ],
    "types_keys_nulls": [
        ("Protect the primary key", "A stable primary key identifies each customer, account and transaction record.", "cinematic.png", "type_pk"),
        ("Connect the foreign key", "Foreign keys preserve valid relationships between banking tables.", "pipeline.png", "type_fk"),
        ("Block duplicate business keys", "Unique constraints stop duplicate account or transaction identifiers before posting.", "corporate.png", "type_unique"),
        ("Keep money exact", "NUMBER precision and scale preserve currency values without floating-point drift.", "pipeline.png", "type_money"),
        ("NULL in SUM", "NULL values can change an aggregate result unless the expression handles missing balances explicitly.", "cinematic.png", "null_sum"),
        ("NULL in COUNT", "COUNT of a column and COUNT star answer different questions about missing banking fields.", "pipeline.png", "null_count"),
        ("NOT IN trap", "A NULL inside a NOT IN subquery can remove every expected row, so validate the predicate first.", "corporate.png", "null_notin"),
        ("COALESCE and NVL", "Normalize missing values deliberately before the clean result moves to reporting.", "cinematic.png", "null_ship"),
    ],
    "etl_errors_reconcile": [
        ("Quarantine bad rows", "Invalid account codes and malformed amounts move to an isolated error table instead of failing the batch silently.", "pipeline.png", "error_quarantine"),
        ("Stage before target", "Staging checks protect the target tables from partial or malformed loads.", "cinematic.png", "error_stage"),
        ("Make the load idempotent", "A rerun with the same batch key must not create duplicate postings.", "corporate.png", "error_idempotent"),
        ("Retry from checkpoint", "A failed step retries from its last safe checkpoint rather than repeating completed work.", "pipeline.png", "error_retry"),
        ("Compare row counts", "Source and target row counts are compared at the batch boundary.", "cinematic.png", "recon_rows"),
        ("Compare amount sums", "Debit, credit and balance totals reconcile before the batch is marked complete.", "pipeline.png", "recon_amounts"),
        ("Write an audit trail", "Batch IDs, errors, retries and controls create an explainable operational history.", "corporate.png", "error_audit"),
        ("Release only when green", "The target load completes only after bad rows, retries and reconciliation controls are resolved.", "cinematic.png", "error_ship"),
    ],
    "requirements_mapping_rca": [
        ("Read the requirement", "Translate the business question into a measurable banking data outcome.", "cinematic.png", "rca_requirement"),
        ("Map source to target", "Connect each source field to its target column, rule and transformation.", "pipeline.png", "rca_mapping"),
        ("Mark the business rule", "Document defaults, code mappings, date logic and money precision in the mapping.", "corporate.png", "rca_rules"),
        ("Trace the failed record", "Follow one rejected transaction from target output back through staging to its source.", "pipeline.png", "rca_trace"),
        ("Compare expected vs actual", "Use counts, samples and control totals to narrow the root-cause branch.", "cinematic.png", "rca_compare"),
        ("Separate symptom from cause", "A missing report row may be a join, filter, null or upstream load problem.", "pipeline.png", "rca_cause"),
        ("Record the corrective action", "Update the mapping, test case and ownership note once the cause is confirmed.", "corporate.png", "rca_fix"),
        ("Close the feedback loop", "The approved requirement and source-to-target mapping become reusable delivery evidence.", "cinematic.png", "rca_ship"),
    ],
}


def reference_mode_enabled(reference_paths: Sequence[str | Path] | None = None) -> bool:
    return bool(reference_paths)


def default_reference_paths() -> List[str]:
    return [str(path) for path in BUILTIN_REFERENCES if path.exists()]


def _banking_profile(topic: str) -> str | None:
    lowered = " ".join(str(topic or "").lower().split())
    if any(token in lowered for token in ("view", "index", "stored procedure", "trigger", "btree", "b-tree")):
        return "views_indexes"
    if any(token in lowered for token in ("inner join", "left join", "where vs", "having", "daily totals", "joins", "aggregations")):
        return "joins_aggregations"
    if any(token in lowered for token in ("data types", "null trap", "not in", "number(p,s)", "exact decimals")):
        return "types_keys_nulls"
    if any(token in lowered for token in ("error handling", "bad rows", "rerun", "re-run", "reconciliation", "idempotent")):
        return "etl_errors_reconcile"
    if any(token in lowered for token in ("requirements", "data mapping", "source-to-target", "root cause", "rca")):
        return "requirements_mapping_rca"
    if any(token in lowered for token in ("sod", "bod", "eod", "start of day", "beginning of day", "end of day", "batch")):
        return "batch_basics"
    if any(token in lowered for token in ("staging", "incremental", "watermark", "cdc", "full load", "data flow")):
        return "staging_incremental"
    if any(token in lowered for token in ("primary key", "foreign key", "constraint", "integrity", "not null", "unique key", "numeric type")):
        return "keys_integrity"
    if any(token in lowered for token in ("select", "group by", "having", "inner join", "left join", "coalesce", "nvl", "sql basics")):
        return "sql_basics"
    if any(token in lowered for token in ("oltp", "warehouse", "reporting", "operational database", "acid consistency")):
        return "oltp_warehouse"
    return None


def fixed_etl_scenes(topic: str, reference_paths: Sequence[str | Path]) -> List[Dict[str, Any]]:
    """Build eight stable scenes with a reference asset and motion profile per scene."""
    refs = [str(Path(p)) for p in reference_paths if Path(p).exists()]
    if not refs:
        refs = default_reference_paths()
    if not refs:
        raise ValueError("Reference-locked ETL mode requires at least one reference image")
    profile = _banking_profile(topic)
    scene_specs = BANKING_SCENE_SETS.get(profile, ETL_SCENES)
    scenes: List[Dict[str, Any]] = []
    for index, (title, narration, builtin_name, motion_profile) in enumerate(scene_specs, start=1):
        if profile:
            builtin_name = "banking_pipeline.png"
        selected = next((p for p in refs if Path(p).name == builtin_name), refs[(index - 1) % len(refs)])
        focus = {"x": round(0.36 + ((index - 1) % 4) * 0.09, 3), "y": round(0.28 + ((index - 1) % 3) * 0.16, 3)}
        labels = [title, "Source", "Transform", "Validate"] if index < 5 else [title, "Control", "Release", "Docs"]
        scenes.append({
            "scene_id": index,
            "role": "hook" if index == 1 else ("summary" if index == 8 else "content"),
            "visual_type": "reference_scene",
            "routed_engine": "Reference-Locked ETL Explainer",
            "scene_tone": "cinematic_enterprise_3d",
            "narration": narration,
            "narration_hinglish": narration,
            "duration": 2.0,
            "audio_duration_sec": 0.0,
            "focus_coordinates": focus,
            "zoom_direction": "in" if index % 2 else "out",
            "zoom_start": 1.0 if index % 2 else 1.08,
            "zoom_end": 1.10 if index % 2 else 0.98,
            "visual_data": {
                "layout": "reference_locked_etl",
                "title": title,
                "subtitle": "Banking data flow · component motion synced to narration" if profile else "ETL requirements change · controlled impact assessment",
                "nodes": [{"label": value} for value in labels],
                "blocks": [{"label": value, "text": value} for value in labels],
                "focus_coordinates": focus,
                "reference_asset": selected,
                "reference_asset_name": Path(selected).name,
                "motion_profile": motion_profile,
                "topic_family": f"banking_{profile}" if profile else "etl_change_management",
                "palette": ["#07101d", "#18b9e8", "#19c5af", "#8a5cf6", "#f6b84a"],
                "style_lock": "pastel enterprise 3D; white studio with cyan violet blue and amber data motion",
            },
            "risk_alerts": [],
        })
    return scenes
