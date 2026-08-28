#!/usr/bin/env python3
"""Build a unified sample admission registry across L0/L6/graph/GRPO evidence."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "analog_harness.sample_admission_registry.v1"


def build_sample_admission_registry(
    *,
    l0_records_jsonl: Path | None = None,
    graphs_jsonl: Path | None = None,
    default_grpo_admission_json: Path | None = None,
    grpo_diagnostic_json: Path | None = None,
) -> dict[str, Any]:
    graph_records = _load_graph_records(graphs_jsonl)
    graph_by_sha = {
        graph["raw_pex_sha256"]: graph
        for graph in graph_records
        if graph.get("raw_pex_sha256")
    }
    records: list[dict[str, Any]] = []
    for l0 in _load_jsonl(l0_records_jsonl):
        record = _record_from_l0(l0, graph_by_sha)
        records.append(record)
    seen_keys = {_dedup_key(record) for record in records}
    for graph in graph_records:
        key = ("raw", graph.get("raw_pex_sha256"))
        if key in seen_keys:
            continue
        records.append(_record_from_graph_only(graph))
    records.extend(_records_from_default_grpo(default_grpo_admission_json))
    records.extend(_records_from_grpo_diagnostic(grpo_diagnostic_json))
    records = _stable_unique(records)
    status_counts = Counter(record["sample_admission_status"] for record in records)
    source_counts = Counter(str(record.get("source_type") or "unknown") for record in records)
    design_counts = Counter(str(record.get("design_id") or "unknown") for record in records)
    return {
        "schema_version": SCHEMA_VERSION,
        "counts": {
            "records": len(records),
            "l0_pass": sum(1 for record in records if record.get("l0_pass") is True),
            "l6_pass": sum(1 for record in records if record.get("l6_pass") is True),
            "raw_pex_available": sum(1 for record in records if record.get("raw_pex_available") is True),
            "graph_training_samples": sum(1 for record in records if record.get("in_graph_dataset") is True),
            "grpo_records": sum(1 for record in records if str(record.get("source_type", "")).startswith("grpo")),
            "designs": len([key for key in design_counts if key != "unknown"]),
        },
        "status_counts": dict(sorted(status_counts.items())),
        "source_type_counts": dict(sorted(source_counts.items())),
        "design_counts": dict(sorted(design_counts.items())),
        "records": sorted(records, key=lambda item: (str(item.get("design_id")), str(item.get("source_context")), str(item.get("registry_id")))),
        "notes": [
            "graph_training_admitted means the record has L0/L6/raw-PEX evidence and appears in the selected graph dataset.",
            "l6_not_in_graph_dataset means the candidate reached L6 but was not found in the selected graph dataset.",
            "GRPO default-contract rows and M12-max500 diagnostic rows are intentionally separate contexts.",
        ],
    }


def write_sample_admission_registry(registry: dict[str, Any], output_dir: Path) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "sample_admission_registry.json"
    jsonl_path = output_dir / "sample_admission_registry.jsonl"
    csv_path = output_dir / "sample_admission_registry.csv"
    md_path = output_dir / "sample_admission_registry.md"
    json_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    jsonl_path.write_text(
        "".join(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in registry["records"]),
        encoding="utf-8",
    )
    _write_csv(registry["records"], csv_path)
    md_path.write_text(_render_markdown(registry), encoding="utf-8")
    return {
        "json": str(json_path),
        "jsonl": str(jsonl_path),
        "csv": str(csv_path),
        "markdown": str(md_path),
    }


def _record_from_l0(l0: dict[str, Any], graph_by_sha: dict[str, dict[str, Any]]) -> dict[str, Any]:
    evidence = l0.get("evidence", [{}])[0] if isinstance(l0.get("evidence"), list) and l0.get("evidence") else {}
    metrics = evidence.get("metrics") if isinstance(evidence.get("metrics"), dict) else {}
    raw_sha = metrics.get("raw_pex_sha256")
    graph = graph_by_sha.get(raw_sha) if raw_sha else None
    l0_pass = evidence.get("status") == "pass" and l0.get("closure_level") == "L0_ingest_contract_checked"
    l6_pass = l0.get("l6_closure_level") == "L6_post_layout_pvt"
    raw_ok = bool(raw_sha)
    in_graph = graph is not None
    status = _status(l0_pass=l0_pass, l6_pass=l6_pass, raw_ok=raw_ok, in_graph=in_graph)
    return {
        "registry_id": _registry_id("l0", l0.get("sample_id") or l0.get("state_path")),
        "sample_admission_status": status,
        "source_context": "existing_l6_l0_backfill",
        "design_id": l0.get("design_id") or metrics.get("target_design_id"),
        "candidate_id": l0.get("candidate_id"),
        "source_type": metrics.get("source_type"),
        "source_contract_class": metrics.get("source_contract_class"),
        "l0_pass": l0_pass,
        "l6_pass": l6_pass,
        "raw_pex_available": raw_ok,
        "in_graph_dataset": in_graph,
        "graph_id": graph.get("graph_id") if graph else None,
        "graph_dataset_source_family": graph.get("source_family") if graph else None,
        "state_path": l0.get("state_path"),
        "state_sha256": metrics.get("state_sha256"),
        "source_state_path": metrics.get("source_state_path"),
        "source_state_sha256": metrics.get("source_state_sha256"),
        "raw_pex_path": metrics.get("raw_pex_path"),
        "raw_pex_sha256": raw_sha,
        "config_path": metrics.get("config_path"),
        "config_sha256": metrics.get("config_sha256"),
        "performance_feasible": metrics.get("performance_feasible"),
        "failure_stage": None,
        "failure_reason": None,
        "cap_count": _nested_get(graph, ["targets", "cap_count"]) if graph else None,
        "total_cap_ff": _nested_get(graph, ["targets", "total_cap_ff"]) if graph else None,
        "num_nodes": graph.get("num_nodes") if graph else None,
        "num_edges": graph.get("num_edges") if graph else None,
    }


def _record_from_graph_only(graph: dict[str, Any]) -> dict[str, Any]:
    metadata = graph.get("metadata") if isinstance(graph.get("metadata"), dict) else {}
    return {
        "registry_id": _registry_id("graph", graph.get("graph_id")),
        "sample_admission_status": "graph_without_l0_match",
        "source_context": "selected_graph_dataset",
        "design_id": graph.get("design_id"),
        "candidate_id": graph.get("candidate_id"),
        "source_type": "graph_dataset_only",
        "source_contract_class": None,
        "l0_pass": False,
        "l6_pass": metadata.get("closure_level") == "L6_post_layout_pvt",
        "raw_pex_available": bool(metadata.get("raw_spice_sha256_reported")),
        "in_graph_dataset": True,
        "graph_id": graph.get("graph_id"),
        "graph_dataset_source_family": metadata.get("source_family"),
        "state_path": None,
        "state_sha256": None,
        "source_state_path": _nested_get(graph, ["sizing", "source_state"]),
        "source_state_sha256": None,
        "raw_pex_path": metadata.get("raw_spice_path_reported"),
        "raw_pex_sha256": metadata.get("raw_spice_sha256_reported"),
        "config_path": None,
        "config_sha256": None,
        "performance_feasible": metadata.get("performance_feasible"),
        "failure_stage": "l0_join",
        "failure_reason": "graph raw PEX SHA not found in L0 records",
        "cap_count": _nested_get(graph, ["targets", "cap_count"]),
        "total_cap_ff": _nested_get(graph, ["targets", "total_cap_ff"]),
        "num_nodes": graph.get("num_nodes"),
        "num_edges": graph.get("num_edges"),
    }


def _records_from_default_grpo(path: Path | None) -> list[dict[str, Any]]:
    data = _load_json(path)
    if not isinstance(data, dict):
        return []
    records = []
    for item in data.get("records", []):
        if not isinstance(item, dict):
            continue
        status = item.get("admission_status") or "unknown_grpo_default"
        records.append(
            {
                "registry_id": _registry_id("grpo-default", item.get("candidate_id")),
                "sample_admission_status": str(status),
                "source_context": "grpo_default_pcs_config",
                "design_id": "leung_dfcfc2_pin_3",
                "candidate_id": item.get("candidate_id"),
                "source_type": "grpo_export",
                "source_contract_class": "default_pcs_config",
                "l0_pass": False,
                "l6_pass": False,
                "raw_pex_available": False,
                "in_graph_dataset": False,
                "graph_id": None,
                "graph_dataset_source_family": None,
                "state_path": None,
                "state_sha256": None,
                "source_state_path": None,
                "source_state_sha256": None,
                "raw_pex_path": item.get("raw_pex_path"),
                "raw_pex_sha256": item.get("raw_pex_sha256"),
                "config_path": None,
                "config_sha256": None,
                "performance_feasible": None,
                "failure_stage": item.get("failure_stage"),
                "failure_reason": item.get("failure_reason"),
                "cap_count": None,
                "total_cap_ff": None,
                "num_nodes": None,
                "num_edges": None,
            }
        )
    return records


def _records_from_grpo_diagnostic(path: Path | None) -> list[dict[str, Any]]:
    data = _load_json(path)
    if not isinstance(data, dict):
        return []
    records = []
    for item in data.get("results", []):
        if not isinstance(item, dict):
            continue
        l6 = item.get("closure_level") == "L6_post_layout_pvt"
        raw_ok = bool(item.get("raw_pex"))
        records.append(
            {
                "registry_id": _registry_id("grpo-m12max500", item.get("candidate_id")),
                "sample_admission_status": "l6_not_in_graph_dataset" if l6 and raw_ok else "physical_replay_failed",
                "source_context": "grpo_m12_max500_diagnostic",
                "design_id": "leung_dfcfc2_pin_3",
                "candidate_id": item.get("candidate_id"),
                "source_type": "grpo_export_m12_bound_diagnostic",
                "source_contract_class": "m12_max500_diagnostic_config",
                "l0_pass": True,
                "l6_pass": l6,
                "raw_pex_available": raw_ok,
                "in_graph_dataset": False,
                "graph_id": None,
                "graph_dataset_source_family": None,
                "state_path": str(Path(str(item["run_dir"])) / "state.json") if item.get("run_dir") else None,
                "state_sha256": None,
                "source_state_path": None,
                "source_state_sha256": None,
                "raw_pex_path": item.get("raw_pex"),
                "raw_pex_sha256": None,
                "config_path": None,
                "config_sha256": None,
                "performance_feasible": None,
                "failure_stage": item.get("layout_failed_stage") or (None if l6 else item.get("failure_category")),
                "failure_reason": item.get("layout_message"),
                "cap_count": item.get("pex_caps"),
                "total_cap_ff": item.get("pex_total_cap_ff"),
                "num_nodes": None,
                "num_edges": None,
                "m12_m": item.get("m12_m"),
                "run_candidate": item.get("run_candidate"),
            }
        )
    return records


def _load_graph_records(path: Path | None) -> list[dict[str, Any]]:
    records = []
    for graph in _load_jsonl(path):
        metadata = graph.get("metadata") if isinstance(graph.get("metadata"), dict) else {}
        graph["raw_pex_sha256"] = metadata.get("raw_spice_sha256_reported")
        graph["source_family"] = metadata.get("source_family")
        records.append(graph)
    return records


def _load_jsonl(path: Path | None) -> list[dict[str, Any]]:
    if path is None or not path.is_file():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            if isinstance(item, dict):
                records.append(item)
    return records


def _load_json(path: Path | None) -> Any:
    if path is None or not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _status(*, l0_pass: bool, l6_pass: bool, raw_ok: bool, in_graph: bool) -> str:
    if l0_pass and l6_pass and raw_ok and in_graph:
        return "graph_training_admitted"
    if l0_pass and l6_pass and raw_ok:
        return "l6_not_in_graph_dataset"
    if l0_pass and not l6_pass:
        return "physical_replay_failed"
    if not l0_pass:
        return "l0_invalid_or_missing"
    return "incomplete_admission"


def _stable_unique(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    output = []
    for record in records:
        key = (record.get("source_context"), record.get("registry_id"))
        if key in seen:
            continue
        seen.add(key)
        output.append(record)
    return output


def _dedup_key(record: dict[str, Any]) -> tuple[str, Any]:
    if record.get("raw_pex_sha256"):
        return ("raw", record.get("raw_pex_sha256"))
    return ("registry", record.get("registry_id"))


def _registry_id(prefix: str, value: Any) -> str:
    raw = str(value or "")
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    safe = raw.replace("/", "__").replace(":", "_")[-80:]
    return f"{prefix}:{safe}:{digest}"


def _nested_get(mapping: Any, keys: list[str]) -> Any:
    current = mapping
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _write_csv(records: list[dict[str, Any]], path: Path) -> None:
    fields = [
        "registry_id",
        "sample_admission_status",
        "source_context",
        "design_id",
        "candidate_id",
        "source_type",
        "l0_pass",
        "l6_pass",
        "raw_pex_available",
        "in_graph_dataset",
        "graph_id",
        "failure_stage",
        "cap_count",
        "total_cap_ff",
        "raw_pex_sha256",
        "state_path",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow({field: record.get(field) for field in fields})


def _render_markdown(registry: dict[str, Any]) -> str:
    counts = registry["counts"]
    lines = [
        "# Sample Admission Registry",
        "",
        f"- Records: `{counts['records']}`",
        f"- L0 pass: `{counts.get('l0_pass', 0)}`",
        f"- L6 pass: `{counts.get('l6_pass', 0)}`",
        f"- Raw PEX available: `{counts.get('raw_pex_available', 0)}`",
        f"- Graph-training samples: `{counts['graph_training_samples']}`",
        f"- GRPO records: `{counts.get('grpo_records', 0)}`",
        f"- Designs: `{counts.get('designs', 0)}`",
        "",
        "## Status counts",
        "",
        "| status | count |",
        "|---|---:|",
    ]
    for status, count in registry.get("status_counts", {}).items():
        lines.append(f"| `{status}` | {count} |")
    lines.extend(["", "## Design counts", "", "| design_id | count |", "|---|---:|"])
    for design_id, count in registry.get("design_counts", {}).items():
        lines.append(f"| `{design_id}` | {count} |")
    lines.extend(
        [
            "",
            "## Records",
            "",
            "| status | source_context | design_id | candidate_id | graph_id | failure_stage |",
            "|---|---|---|---|---|---|",
        ]
    )
    for record in registry["records"]:
        lines.append(
            f"| `{record.get('sample_admission_status')}` | `{record.get('source_context')}` | "
            f"`{record.get('design_id')}` | `{record.get('candidate_id')}` | "
            f"`{record.get('graph_id')}` | `{record.get('failure_stage')}` |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--l0-records-jsonl", type=Path, required=True)
    parser.add_argument("--graphs-jsonl", type=Path, required=True)
    parser.add_argument("--default-grpo-admission-json", type=Path)
    parser.add_argument("--grpo-diagnostic-json", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    registry = build_sample_admission_registry(
        l0_records_jsonl=args.l0_records_jsonl,
        graphs_jsonl=args.graphs_jsonl,
        default_grpo_admission_json=args.default_grpo_admission_json,
        grpo_diagnostic_json=args.grpo_diagnostic_json,
    )
    outputs = write_sample_admission_registry(registry, args.output_dir)
    print(json.dumps({"status": "pass", "counts": registry["counts"], "outputs": outputs}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
