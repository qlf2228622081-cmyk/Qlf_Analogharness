"""Extend admitted parasitic graph datasets with GRPO raw-PEX admission rows."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from tools.analog_harness.parasitic_graph_baseline import load_graph_jsonl
from tools.analog_harness.parasitic_graph_learning_samples import _build_graph
from tools.analog_harness.parasitic_raw_spice_graph_edges import parse_raw_spice_capacitor_edges


SCHEMA_VERSION = "parasitic_graph_grpo_extension.v1"


def build_graph_from_admitted_grpo_record(
    record: dict[str, Any],
    *,
    source_state_path: Path,
    design_id: str,
    source_family: str,
) -> dict[str, Any]:
    """Build one graph-learning sample from an admitted GRPO raw-PEX record."""

    candidate_id = str(record["candidate_id"])
    raw_pex_path = Path(str(record["raw_pex_path"]))
    parsed = parse_raw_spice_capacitor_edges(raw_pex_path, design_id=design_id, candidate_id=candidate_id)
    source_state = _load_json(source_state_path)
    sizing = dict(source_state.get("values", {}))
    optimizer_metadata = source_state.get("optimizer_metadata", {}) if isinstance(source_state.get("optimizer_metadata"), dict) else {}
    record_for_graph = {
        "design_id": design_id,
        "candidate_id": candidate_id,
        "sizing": sizing,
        "closure_level": "L6_post_layout_pvt",
        "performance_feasible": None,
        "source_family": source_family,
        "pex_summary": {
            "cap_count": record.get("pex_cap_count") or parsed["summary"]["edge_count_all"],
            "total_cap_ff": record.get("pex_total_cap_ff") or parsed["summary"]["total_cap_ff"],
            "output_node_estimate": [],
        },
        "graph": {
            "available": True,
            "edge_count_all": parsed["summary"]["edge_count_all"],
            "edge_count_positive": parsed["summary"]["edge_count_positive"],
            "edge_count_zero": parsed["summary"]["edge_count_zero"],
            "total_cap_ff": record.get("pex_total_cap_ff") or parsed["summary"]["total_cap_ff"],
            "raw_spice_available": True,
            "raw_spice_path_reported": parsed["summary"]["raw_spice_path_reported"],
            "raw_spice_sha256_reported": parsed["summary"]["raw_spice_sha256"],
            "needs_raw_spice_verification": False,
        },
        "modeling_availability": {
            "capacitor_graph": "usable_with_raw_spice_provenance",
            "performance_degradation": "observation_only",
        },
    }
    graph = _build_graph(record_for_graph, parsed["edges"])
    graph["graph_id"] = f"{source_family}/{candidate_id}"
    graph["metadata"].update(
        {
            "source_family": source_family,
            "sample_admission_status": "graph_training_admitted",
            "source_type": "grpo_export",
            "action_space_contract_id": optimizer_metadata.get("action_space_contract_id")
            or (optimizer_metadata.get("provenance", {}) if isinstance(optimizer_metadata.get("provenance"), dict) else {}).get("action_space_contract_id"),
            "m12_m": record.get("m12_m") or sizing.get("mosfet_12_1_m_gmf2_pmos"),
            "source_state_path": str(source_state_path),
            "source_run_dir": record.get("source_run_dir"),
            "admission_status": record.get("admission_status"),
            "raw_spice_graph_audit_status": "raw_spice_direct_parse",
            "raw_spice_source_verified": True,
        }
    )
    return graph


def extend_graph_dataset_with_grpo_admission(
    *,
    base_graphs_jsonl: Path,
    admission_summary: dict[str, Any],
    source_state_dir: Path,
    output_dir: Path,
    design_id: str,
    source_family: str,
) -> dict[str, Any]:
    """Append admitted GRPO raw-PEX graphs to a base graph JSONL dataset."""

    base_graphs = load_graph_jsonl(base_graphs_jsonl)
    base_ids = {graph["graph_id"] for graph in base_graphs}
    added_graphs = []
    skipped_records = []
    for record in admission_summary.get("records", []):
        if record.get("admission_status") != "admitted_raw_pex_graph":
            skipped_records.append({"candidate_id": record.get("candidate_id"), "reason": record.get("admission_status")})
            continue
        source_state_path = source_state_dir / f"{record['candidate_id']}.source_state.json"
        graph = build_graph_from_admitted_grpo_record(
            record,
            source_state_path=source_state_path,
            design_id=design_id,
            source_family=source_family,
        )
        if graph["graph_id"] in base_ids:
            raise ValueError(f"duplicate graph_id after GRPO extension: {graph['graph_id']}")
        added_graphs.append(graph)
    graphs = sorted(base_graphs + added_graphs, key=lambda graph: graph["graph_id"])
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_graphs(graphs, output_dir / "graphs.jsonl")
    summary = _summary(base_graphs, added_graphs, skipped_records, source_family)
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    _write_manifest(graphs, output_dir / "manifest.csv")
    (output_dir / "README.md").write_text(_render_readme(summary, graphs), encoding="utf-8")
    return summary


def _summary(
    base_graphs: list[dict[str, Any]],
    added_graphs: list[dict[str, Any]],
    skipped_records: list[dict[str, Any]],
    source_family: str,
) -> dict[str, Any]:
    graphs = base_graphs + added_graphs
    return {
        "schema_version": SCHEMA_VERSION,
        "source_family": source_family,
        "counts": {
            "base_graphs": len(base_graphs),
            "added_grpo_graphs": len(added_graphs),
            "skipped_non_admitted_grpo_records": len(skipped_records),
            "graphs": len(graphs),
            "nodes": sum(int(graph["num_nodes"]) for graph in graphs),
            "edges": sum(int(graph["num_edges"]) for graph in graphs),
        },
        "added_graphs": [
            {
                "graph_id": graph["graph_id"],
                "candidate_id": graph["candidate_id"],
                "m12_m": graph["metadata"].get("m12_m"),
                "num_nodes": graph["num_nodes"],
                "num_edges": graph["num_edges"],
                "total_cap_ff": graph["targets"]["total_cap_ff"],
                "raw_spice_sha256": graph["metadata"].get("raw_spice_sha256_reported"),
            }
            for graph in added_graphs
        ],
        "skipped_records": skipped_records,
        "notes": [
            "Only GRPO records with admission_status=admitted_raw_pex_graph are appended.",
            "Added samples keep source_type=grpo_export and action_space_contract_id metadata.",
            "No layout, DRC, LVS, PEX, or sizing rerun is performed by this dataset extension step.",
        ],
    }


def _write_graphs(graphs: list[dict[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for graph in graphs:
            handle.write(json.dumps(graph, ensure_ascii=False, sort_keys=True) + "\n")


def _write_manifest(graphs: list[dict[str, Any]], path: Path) -> None:
    fields = ["graph_id", "design_id", "candidate_id", "source_family", "num_nodes", "num_edges", "total_cap_ff"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for graph in graphs:
            writer.writerow(
                {
                    "graph_id": graph["graph_id"],
                    "design_id": graph["design_id"],
                    "candidate_id": graph["candidate_id"],
                    "source_family": graph.get("metadata", {}).get("source_family"),
                    "num_nodes": graph["num_nodes"],
                    "num_edges": graph["num_edges"],
                    "total_cap_ff": graph["targets"]["total_cap_ff"],
                }
            )


def _render_readme(summary: dict[str, Any], graphs: list[dict[str, Any]]) -> str:
    counts = summary["counts"]
    lines = [
        "# 50-graph GRPO-extended parasitic dataset v1",
        "",
        f"- schema_version: `{summary['schema_version']}`",
        f"- base_graphs: {counts['base_graphs']}",
        f"- added_grpo_graphs: {counts['added_grpo_graphs']}",
        f"- graphs: {counts['graphs']}",
        f"- skipped_non_admitted_grpo_records: {counts['skipped_non_admitted_grpo_records']}",
        "",
        "## Added GRPO graphs",
        "",
        "| graph_id | M12.M | edges | total cap fF | raw PEX SHA256 |",
        "|---|---:|---:|---:|---|",
    ]
    for item in summary["added_graphs"]:
        lines.append(
            f"| `{item['graph_id']}` | {item['m12_m']} | {item['num_edges']} | "
            f"{float(item['total_cap_ff']):.6g} | `{item['raw_spice_sha256']}` |"
        )
    lines.extend(
        [
            "",
            "## Boundary",
            "",
            "This dataset appends only formal-admitted GRPO raw-PEX graph samples. It does not rerun physical closure.",
            "",
            "## Family counts",
            "",
            "| design_id | count |",
            "|---|---:|",
        ]
    )
    family_counts: dict[str, int] = {}
    for graph in graphs:
        family_counts[graph["design_id"]] = family_counts.get(graph["design_id"], 0) + 1
    for design_id in sorted(family_counts):
        lines.append(f"| `{design_id}` | {family_counts[design_id]} |")
    lines.append("")
    return "\n".join(lines)


def _load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-graphs-jsonl", required=True, type=Path)
    parser.add_argument("--admission-summary-json", required=True, type=Path)
    parser.add_argument("--source-state-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--design-id", default="leung_dfcfc2_pin_3")
    parser.add_argument("--source-family", default="grpo_admission_20260821_analoggym_contract_v1")
    args = parser.parse_args()
    summary = extend_graph_dataset_with_grpo_admission(
        base_graphs_jsonl=args.base_graphs_jsonl,
        admission_summary=_load_json(args.admission_summary_json),
        source_state_dir=args.source_state_dir,
        output_dir=args.output_dir,
        design_id=args.design_id,
        source_family=args.source_family,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
