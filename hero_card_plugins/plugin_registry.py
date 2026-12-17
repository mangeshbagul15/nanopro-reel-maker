"""Filesystem-driven adapter discovery and AI-director capability catalog."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

PLUGIN_ROOT = Path(__file__).resolve().parent
ADAPTERS_ROOT = PLUGIN_ROOT / "adapters"
REGISTRY_PATH = PLUGIN_ROOT / "plugin_registry.json"
_ALLOWED_LICENSES = {"MIT", "Apache-2.0", "ISC", "CC0-1.0", "BSD-3-Clause"}
_VALID_DIMENSIONS = {"2d", "3d", "2.5d"}
_REQUIRED = {"adapter_id", "source_repo", "license", "capabilities", "best_for_intents", "dimension_mode", "input_schema", "entry_html"}


def discover_adapters() -> Tuple[List[Dict[str, Any]], List[str]]:
    """Discover valid local adapters; invalid or noncommercially-safe entries are skipped."""
    discovered: List[Dict[str, Any]] = []
    errors: List[str] = []
    if not ADAPTERS_ROOT.exists():
        return discovered, errors
    for manifest_path in sorted(ADAPTERS_ROOT.glob("*/manifest.json")):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            missing = sorted(_REQUIRED - set(manifest))
            if missing:
                raise ValueError(f"missing fields: {', '.join(missing)}")
            if manifest["license"] not in _ALLOWED_LICENSES:
                raise ValueError(f"license not allowlisted: {manifest['license']}")
            if manifest["dimension_mode"] not in _VALID_DIMENSIONS:
                raise ValueError(f"unsupported dimension_mode: {manifest['dimension_mode']}")
            if not isinstance(manifest["input_schema"], dict) or not isinstance(manifest["capabilities"], list):
                raise ValueError("input_schema and capabilities must be JSON object/list")
            adapter_dir = manifest_path.parent.resolve()
            entry = (adapter_dir / str(manifest["entry_html"])).resolve()
            assets = (adapter_dir / str(manifest.get("assets_dir") or "assets")).resolve()
            if adapter_dir not in entry.parents or not entry.is_file():
                raise ValueError("entry_html must be an existing file inside its adapter folder")
            if adapter_dir not in assets.parents or not assets.is_dir():
                raise ValueError("assets_dir must be an existing folder inside its adapter folder")
            adapter = dict(manifest)
            adapter["adapter_dir"] = str(adapter_dir)
            adapter["entry_path"] = str(entry)
            adapter["assets_path"] = str(assets)
            discovered.append(adapter)
        except Exception as exc:
            errors.append(f"{manifest_path}: {exc}")
    ids = [str(a["adapter_id"]) for a in discovered]
    if len(ids) != len(set(ids)):
        errors.append("duplicate adapter_id values detected")
        seen = set()
        discovered = [a for a in discovered if not (a["adapter_id"] in seen or seen.add(a["adapter_id"]))]
    return discovered, errors


def capability_catalog() -> Dict[str, Any]:
    """Return current discovered capabilities for optional director/tooling use."""
    adapters, errors = discover_adapters()
    public = []
    for adapter in adapters:
        public.append({key: adapter.get(key) for key in (
            "adapter_id", "name", "source_repo", "repo_inspirations", "license", "capabilities",
            "best_for_intents", "dimension_mode", "input_schema", "entry_html", "renderer_id",
        )})
    return {"schema_version": "1.0", "adapters": public, "discovery_errors": errors}


def director_capability_prompt() -> str:
    """Return compact, manifest-derived plugin guidance for an optional AI Director prompt."""
    catalog = capability_catalog()
    adapters = [
        {
            "renderer_id": item.get("renderer_id") or item.get("adapter_id"),
            "adapter_id": item.get("adapter_id"),
            "source_repo": item.get("source_repo"),
            "license": item.get("license"),
            "capabilities": item.get("capabilities", []),
            "best_for_intents": item.get("best_for_intents", []),
            "dimension_mode": item.get("dimension_mode"),
            "input_schema": item.get("input_schema", {}),
        }
        for item in catalog.get("adapters", [])
    ]
    if not adapters:
        return ""
    return (
        "OPTIONAL HERO-CARD PLUGIN CATALOG (discovered from local licensed adapters; choose independently per scene, "
        "only when it explains that exact semantic beat better than the native card):\n"
        + json.dumps(adapters, ensure_ascii=False, separators=(",", ":"))
    )


def build_registry() -> Dict[str, Any]:
    """Combine static topic routing with filesystem-discovered adapter metadata."""
    value = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    adapters, errors = discover_adapters()
    value["adapters"] = {str(a["adapter_id"]): a for a in adapters}
    value["discovery_errors"] = errors
    value["auto_discovery"] = True
    for adapter in adapters:
        adapter_id = str(adapter["adapter_id"])
        value.setdefault("plugins", {}).setdefault(adapter_id, {
            "template": str(adapter["entry_path"]),
            "required_slots": list(adapter["input_schema"].get("required", [])),
            "topic_keywords": list(adapter.get("best_for_intents", [])),
        })
    return value


def list_adapters() -> List[Dict[str, Any]]:
    """List discovered adapters with concise licensing and capability metadata."""
    adapters, _ = discover_adapters()
    return adapters
