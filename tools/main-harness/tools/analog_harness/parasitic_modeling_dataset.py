"""Join PCS parasitic summary records with available raw PEX graph evidence."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "parasitic_modeling_dataset.v1"


def build_parasitic_modeling_dataset(
    summary_dataset: dict[str, Any],
    graph_dataset: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create the unified parasitic-modeling view.

    The summary dataset is authoritative for the 14 baseline records.  The graph
    dataset is optional evidence attached by ``design_id`` only when a parsed raw
    PEX capacitor edge table is available.
    """

    graph_dataset = graph_dataset or {}
    graph_summaries = {
        summary["design_id"]: summary
        for summary in graph_dataset.get("graph_summaries", [])
    }
    graph_edges_by_design: dict[str, list[dict[str, Any]]] = {}
    for edge in graph_dataset.get("edges", []):
        graph_edges_by_design.setdefault(edge["design_id"], []).append(edge)

    records: list[dict[str, Any]] = []
    for summary_record in summary_dataset.get("records", []):
        design_id = summary_record["design_id"]
        graph_summary = graph_summaries.get(design_id)
        graph_edges = graph_edges_by_design.get(design_id, [])
        records.append(_joined_record(summary_record, graph_summary, graph_edges))

    counts = _counts(records)
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_scope": "Unified PCS parasitic modeling view",
        "summary_schema": summary_dataset.get("schema_version"),
        "graph_schema": graph_dataset.get("schema_version"),
        "source_boundaries": [
            "The 14-record summary dataset remains the authoritative baseline inventory.",
            "Stage3 graph edges are parsed from Markdown evidence, not from local raw .spice files.",
            "Performance training labels are allowed only when performance_label_validity.trusted_for_training is true.",
        ],
        "counts": counts,
        "records": records,
        "graph_edges_by_design": {
            design_id: graph_edges_by_design[design_id]
            for design_id in sorted(graph_edges_by_design)
        },
        "availability_report": _availability_report(records),
    }


def write_parasitic_modeling_dataset(dataset: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write JSON, record CSV, availability CSV, and README outputs."""

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "parasitic_modeling_dataset.json"
    records_csv_path = output_dir / "records.csv"
    availability_csv_path = output_dir / "availability.csv"
    markdown_path = output_dir / "README.md"

    json_path.write_text(json.dumps(dataset, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    _write_records_csv(dataset["records"], records_csv_path)
    _write_availability_csv(dataset["availability_report"], availability_csv_path)
    markdown_path.write_text(_render_markdown(dataset), encoding="utf-8")
    return {
        "json": json_path,
        "records_csv": records_csv_path,
        "availability_csv": availability_csv_path,
        "markdown": markdown_path,
    }


def _joined_record(
    summary_record: dict[str, Any],
    graph_summary: dict[str, Any] | None,
    graph_edges: list[dict[str, Any]],
) -> dict[str, Any]:
    availability = _modeling_availability(summary_record, graph_summary)
    return {
        "record_id": summary_record["record_id"],
        "design_id": summary_record["design_id"],
        "candidate_id": summary_record["candidate_id"],
        "source_family": summary_record["source_family"],
        "closure_level": summary_record.get("closure_level"),
        "sizing": summary_record.get("sizing", {}),
        "pex_summary": summary_record.get("pex", {}),
        "performance": summary_record.get("performance", {}),
        "performance_feasible": summary_record.get("performance_feasible"),
        "performance_label_validity": summary_record.get("performance_label_validity", {}),
        "flow_validity": summary_record.get("flow_validity", {}),
        "artifact_status": summary_record.get("artifact_status", {}),
        "graph": _graph_view(graph_summary, graph_edges),
        "modeling_availability": availability,
    }


def _graph_view(graph_summary: dict[str, Any] | None, graph_edges: list[dict[str, Any]]) -> dict[str, Any]:
    if graph_summary is None:
        return {
            "available": False,
            "edge_count_all": 0,
            "edge_count_positive": 0,
            "edge_count_zero": 0,
            "node_count": 0,
            "total_cap_ff": None,
            "source_type": None,
            "raw_spice_available": False,
            "needs_raw_spice_verification": False,
        }
    return {
        "available": True,
        "edge_count_all": graph_summary["edge_count_all"],
        "edge_count_positive": graph_summary["edge_count_positive"],
        "edge_count_zero": graph_summary["edge_count_zero"],
        "node_count": graph_summary["node_count"],
        "power_edge_count": graph_summary["power_edge_count"],
        "signal_edge_count": graph_summary["signal_edge_count"],
        "total_cap_ff": graph_summary["total_cap_ff"],
        "max_cap_ff": graph_summary["max_cap_ff"],
        "mean_positive_cap_ff": graph_summary["mean_positive_cap_ff"],
        "raw_spice_path_reported": graph_summary["raw_spice_path_reported"],
        "raw_spice_sha256_reported": graph_summary["raw_spice_sha256_reported"],
        "raw_spice_available": graph_summary["raw_spice_available"],
        "needs_raw_spice_verification": graph_summary["needs_raw_spice_verification"],
        "edge_records_attached": len(graph_edges),
        "source_type": "markdown_extracted_edge_table",
    }


def _modeling_availability(
    summary_record: dict[str, Any],
    graph_summary: dict[str, Any] | None,
) -> dict[str, str]:
    performance_validity = summary_record.get("performance_label_validity", {})
    if performance_validity.get("trusted_for_training"):
        performance = "trusted"
    elif performance_validity.get("mode") == "observation_only":
        performance = "observation_only"
    else:
        performance = "not_trusted"
    return {
        "pex_summary": "usable" if summary_record.get("pex") else "unavailable",
        "capacitor_graph": "usable_with_markdown_provenance" if graph_summary else "unavailable",
        "performance_degradation": performance,
    }


def _counts(records: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "records": len(records),
        "records_with_graph": sum(record["graph"]["available"] for record in records),
        "summary_only_records": sum(not record["graph"]["available"] for record in records),
        "pex_summary_training_records": sum(
            record["modeling_availability"]["pex_summary"] == "usable" for record in records
        ),
        "graph_training_records": sum(
            record["modeling_availability"]["capacitor_graph"] == "usable_with_markdown_provenance"
            for record in records
        ),
        "performance_training_records": sum(
            record["modeling_availability"]["performance_degradation"] == "trusted"
            for record in records
        ),
        "observation_only_records": sum(
            record["modeling_availability"]["performance_degradation"] == "observation_only"
            for record in records
        ),
    }


def _availability_report(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "record_id": record["record_id"],
            "design_id": record["design_id"],
            "candidate_id": record["candidate_id"],
            "source_family": record["source_family"],
            "pex_summary": record["modeling_availability"]["pex_summary"],
            "capacitor_graph": record["modeling_availability"]["capacitor_graph"],
            "performance_degradation": record["modeling_availability"]["performance_degradation"],
            "graph_edges": record["graph"]["edge_count_all"],
            "performance_label_mode": record["performance_label_validity"].get("mode"),
        }
        for record in records
    ]


def _write_records_csv(records: list[dict[str, Any]], path: Path) -> None:
    fields = [
        "record_id",
        "design_id",
        "candidate_id",
        "source_family",
        "closure_level",
        "cap_count",
        "total_cap_ff",
        "graph_available",
        "graph_edges",
        "graph_total_cap_ff",
        "performance_feasible",
        "performance_degradation_label",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow(
                {
                    "record_id": record["record_id"],
                    "design_id": record["design_id"],
                    "candidate_id": record["candidate_id"],
                    "source_family": record["source_family"],
                    "closure_level": record["closure_level"],
                    "cap_count": record["pex_summary"].get("cap_count"),
                    "total_cap_ff": record["pex_summary"].get("total_cap_ff"),
                    "graph_available": record["graph"]["available"],
                    "graph_edges": record["graph"]["edge_count_all"],
                    "graph_total_cap_ff": record["graph"]["total_cap_ff"],
                    "performance_feasible": record["performance_feasible"],
                    "performance_degradation_label": record["modeling_availability"]["performance_degradation"],
                }
            )


def _write_availability_csv(rows: list[dict[str, Any]], path: Path) -> None:
    fields = [
        "record_id",
        "design_id",
        "candidate_id",
        "source_family",
        "pex_summary",
        "capacitor_graph",
        "performance_degradation",
        "graph_edges",
        "performance_label_mode",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _render_markdown(dataset: dict[str, Any]) -> str:
    counts = dataset["counts"]
    lines = [
        "# Unified parasitic modeling dataset",
        "",
        f"- schema_version: `{dataset['schema_version']}`",
        f"- records: {counts['records']}",
        f"- records_with_graph: {counts['records_with_graph']}",
        f"- summary_only_records: {counts['summary_only_records']}",
        f"- pex_summary_training_records: {counts['pex_summary_training_records']}",
        f"- graph_training_records: {counts['graph_training_records']}",
        f"- performance_training_records: {counts['performance_training_records']}",
        f"- observation_only_records: {counts['observation_only_records']}",
        "",
        "## Availability by record",
        "",
        "| design_id | source | graph | performance label | graph edges |",
        "|---|---|---|---|---:|",
    ]
    for row in dataset["availability_report"]:
        lines.append(
            f"| {row['design_id']} | {row['source_family']} | {row['capacitor_graph']} | "
            f"{row['performance_degradation']} | {row['graph_edges']} |"
        )
    lines.extend(
        [
            "",
            "Boundary: graph edges from Stage3 are parsed from a Markdown evidence export. "
            "They are appropriate for graph/data plumbing and preliminary modeling, but raw `.spice` files remain needed "
            "for source-of-truth audits.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary-dataset", required=True, type=Path)
    parser.add_argument("--graph-dataset", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    summary_dataset = json.loads(args.summary_dataset.read_text(encoding="utf-8"))
    graph_dataset = json.loads(args.graph_dataset.read_text(encoding="utf-8")) if args.graph_dataset else None
    dataset = build_parasitic_modeling_dataset(summary_dataset, graph_dataset)
    outputs = write_parasitic_modeling_dataset(dataset, args.output_dir)
    print(json.dumps({name: str(path) for name, path in outputs.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
