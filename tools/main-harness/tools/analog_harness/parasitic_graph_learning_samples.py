"""Convert Stage3 capacitor edge tables into graph-learning samples."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "parasitic_graph_learning_samples.v1"
POWER_NODES = {"gnd", "gnda", "vss", "vssa", "vdd", "vdda", "vcc", "vee"}


def build_graph_learning_samples(unified_dataset: dict[str, Any]) -> dict[str, Any]:
    """Build one graph sample for each record with attached capacitor edges."""

    edges_by_design = unified_dataset.get("graph_edges_by_design", {})
    records_by_design = {
        record["design_id"]: record
        for record in unified_dataset.get("records", [])
    }
    graphs = []
    for design_id in sorted(edges_by_design):
        record = records_by_design[design_id]
        graph_edges = edges_by_design[design_id]
        graphs.append(_build_graph(record, graph_edges))

    counts = {
        "graphs": len(graphs),
        "nodes": sum(graph["num_nodes"] for graph in graphs),
        "edges_all": sum(graph["num_edges"] for graph in graphs),
        "edges_positive": sum(
            sum(1 for edge_attr in graph["edge_attr"] if not edge_attr["is_zero"])
            for graph in graphs
        ),
        "zero_edges": sum(
            sum(1 for edge_attr in graph["edge_attr"] if edge_attr["is_zero"])
            for graph in graphs
        ),
        "raw_spice_available": sum(
            1 for graph in graphs if graph["metadata"]["raw_spice_available"]
        ),
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_scope": "Stage3 capacitor-edge graph-learning samples",
        "graph_format": {
            "nodes": "list of node dictionaries with stable integer node_id",
            "edge_index": "list of [source_node_id, target_node_id] pairs; edges are undirected capacitor edges stored once",
            "edge_attr": "list aligned with edge_index; each entry includes capacitance_ff and provenance",
            "targets": "graph-level labels copied from the trusted PEX summary where available",
        },
        "counts": counts,
        "graphs": graphs,
        "warnings": [
            "Graphs are parsed from Markdown-extracted capacitor edges, not local raw .spice files.",
            "These graph samples are suitable for data plumbing and preliminary graph modeling, not signoff.",
            "Performance labels remain observation-only for Stage3 and are not included as supervised graph targets.",
        ],
    }


def write_graph_learning_samples(graph_dataset: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write graph samples as JSON, JSONL, manifest CSV, and README."""

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "graphs.json"
    jsonl_path = output_dir / "graphs.jsonl"
    manifest_path = output_dir / "manifest.csv"
    markdown_path = output_dir / "README.md"

    json_path.write_text(json.dumps(graph_dataset, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    with jsonl_path.open("w", encoding="utf-8") as handle:
        for graph in graph_dataset["graphs"]:
            handle.write(json.dumps(graph, ensure_ascii=False, sort_keys=True) + "\n")
    _write_manifest(graph_dataset["graphs"], manifest_path)
    markdown_path.write_text(_render_markdown(graph_dataset), encoding="utf-8")
    return {
        "json": json_path,
        "jsonl": jsonl_path,
        "manifest_csv": manifest_path,
        "markdown": markdown_path,
    }


def _build_graph(record: dict[str, Any], graph_edges: list[dict[str, Any]]) -> dict[str, Any]:
    node_names = sorted({edge["node_1"] for edge in graph_edges} | {edge["node_2"] for edge in graph_edges})
    node_id_by_name = {name: idx for idx, name in enumerate(node_names)}
    node_stats = {
        name: {
            "degree_all": 0,
            "degree_positive": 0,
            "incident_cap_ff": 0.0,
            "incident_positive_cap_ff": 0.0,
        }
        for name in node_names
    }
    edge_index: list[list[int]] = []
    edge_attr: list[dict[str, Any]] = []
    for edge in graph_edges:
        source = node_id_by_name[edge["node_1"]]
        target = node_id_by_name[edge["node_2"]]
        cap_ff = float(edge["capacitance_ff"])
        edge_index.append([source, target])
        edge_attr.append(
            {
                "cap_id": edge["cap_id"],
                "capacitance_ff": cap_ff,
                "is_zero": bool(edge["is_zero"]),
                "is_power_edge": bool(edge["is_power_edge"]),
                "raw_spice_sha256_reported": edge["raw_spice_sha256_reported"],
                "needs_raw_spice_verification": bool(edge["needs_raw_spice_verification"]),
            }
        )
        for node_name in (edge["node_1"], edge["node_2"]):
            node_stats[node_name]["degree_all"] += 1
            node_stats[node_name]["incident_cap_ff"] += cap_ff
            if cap_ff > 0.0:
                node_stats[node_name]["degree_positive"] += 1
                node_stats[node_name]["incident_positive_cap_ff"] += cap_ff

    nodes = [
        _node_record(node_id_by_name[name], name, node_stats[name])
        for name in node_names
    ]
    return {
        "graph_id": f"{record['design_id']}:{record['candidate_id']}",
        "design_id": record["design_id"],
        "candidate_id": record["candidate_id"],
        "num_nodes": len(nodes),
        "num_edges": len(edge_index),
        "nodes": nodes,
        "edge_index": edge_index,
        "edge_attr": edge_attr,
        "sizing": record.get("sizing", {}),
        "targets": _targets(record),
        "metadata": _metadata(record),
    }


def _node_record(node_id: int, name: str, stats: dict[str, float | int]) -> dict[str, Any]:
    lower_name = name.rstrip("!").lower()
    is_ground = lower_name in {"gnd", "gnda", "vss", "vssa"}
    is_supply = lower_name in {"vdd", "vdda", "vcc", "vee"}
    return {
        "node_id": node_id,
        "name": name,
        "features": {
            "is_power": lower_name in POWER_NODES,
            "is_ground": is_ground,
            "is_supply": is_supply,
            "is_output_like": "out" in lower_name,
            "degree_all": float(stats["degree_all"]),
            "degree_positive": float(stats["degree_positive"]),
            "incident_cap_ff": round(float(stats["incident_cap_ff"]), 9),
            "incident_positive_cap_ff": round(float(stats["incident_positive_cap_ff"]), 9),
        },
    }


def _targets(record: dict[str, Any]) -> dict[str, float]:
    pex = record.get("pex_summary", {})
    output_estimate = (pex.get("output_node_estimate") or [{}])[0]
    graph = record.get("graph", {})
    return {
        "cap_count": float(pex.get("cap_count") or graph.get("edge_count_all") or 0.0),
        "total_cap_ff": float(graph.get("total_cap_ff") or pex.get("total_cap_ff") or 0.0),
        "output_node_cap_ff": float(output_estimate.get("sum_cap_ff") or 0.0),
    }


def _metadata(record: dict[str, Any]) -> dict[str, Any]:
    graph = record.get("graph", {})
    availability = record.get("modeling_availability", {})
    return {
        "source_family": record.get("source_family"),
        "closure_level": record.get("closure_level"),
        "performance_feasible": record.get("performance_feasible"),
        "performance_label": availability.get("performance_degradation"),
        "capacitor_graph_label": availability.get("capacitor_graph"),
        "verification_boundary": "mos_only_projection + hybrid_passive_overlay",
        "raw_spice_path_reported": graph.get("raw_spice_path_reported"),
        "raw_spice_sha256_reported": graph.get("raw_spice_sha256_reported"),
        "raw_spice_available": bool(graph.get("raw_spice_available")),
        "needs_raw_spice_verification": bool(graph.get("needs_raw_spice_verification")),
    }


def _write_manifest(graphs: list[dict[str, Any]], path: Path) -> None:
    fields = [
        "graph_id",
        "design_id",
        "candidate_id",
        "num_nodes",
        "num_edges",
        "cap_count_target",
        "total_cap_ff_target",
        "output_node_cap_ff_target",
        "performance_label",
        "needs_raw_spice_verification",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for graph in graphs:
            writer.writerow(
                {
                    "graph_id": graph["graph_id"],
                    "design_id": graph["design_id"],
                    "candidate_id": graph["candidate_id"],
                    "num_nodes": graph["num_nodes"],
                    "num_edges": graph["num_edges"],
                    "cap_count_target": graph["targets"]["cap_count"],
                    "total_cap_ff_target": graph["targets"]["total_cap_ff"],
                    "output_node_cap_ff_target": graph["targets"]["output_node_cap_ff"],
                    "performance_label": graph["metadata"]["performance_label"],
                    "needs_raw_spice_verification": graph["metadata"]["needs_raw_spice_verification"],
                }
            )


def _render_markdown(graph_dataset: dict[str, Any]) -> str:
    counts = graph_dataset["counts"]
    lines = [
        "# Stage3 capacitor graph-learning samples",
        "",
        f"- schema_version: `{graph_dataset['schema_version']}`",
        f"- graphs: {counts['graphs']}",
        f"- nodes: {counts['nodes']}",
        f"- edges_all: {counts['edges_all']}",
        f"- edges_positive: {counts['edges_positive']}",
        f"- zero_edges: {counts['zero_edges']}",
        f"- raw_spice_available: {counts['raw_spice_available']}",
        "",
        "Each graph stores capacitor edges once as undirected `edge_index` pairs with aligned `edge_attr`.",
        "",
        "## Manifest",
        "",
        "| graph_id | nodes | edges | total cap fF | performance label |",
        "|---|---:|---:|---:|---|",
    ]
    for graph in graph_dataset["graphs"]:
        lines.append(
            f"| {graph['graph_id']} | {graph['num_nodes']} | {graph['num_edges']} | "
            f"{graph['targets']['total_cap_ff']:.6f} | {graph['metadata']['performance_label']} |"
        )
    lines.extend(["", "Boundary: graph-learning samples are extracted from Markdown evidence and retain raw-spice verification flags.", ""])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    unified_dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    graph_dataset = build_graph_learning_samples(unified_dataset)
    outputs = write_graph_learning_samples(graph_dataset, args.output_dir)
    print(json.dumps({name: str(path) for name, path in outputs.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
