"""Parse Stage3 raw PEX capacitor edge tables into a graph dataset.

The source document is a Markdown evidence package exported from the upstream
Stage3 run.  It is not the original ``*.raw.spice`` payload, so every generated
record keeps that provenance explicit.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "stage3_raw_pex_graph.v1"
SOURCE_TYPE = "markdown_extracted_edge_table"
POWER_NODES = {"gnd", "gnda", "vss", "vssa", "vdd", "vdda", "vcc", "vee"}

_SECTION_RE = re.compile(
    r"^###\s+\d+\.\s+(?P<design_id>[A-Za-z0-9_]+)\s*$"
    r"(?P<body>.*?)(?=^###\s+\d+\.|\Z)",
    re.MULTILINE | re.DOTALL,
)
_EDGE_BLOCK_RE = re.compile(
    r"~~~text\s*\ncap_id\s+node_1\s+node_2\s+capacitance_fF\s*\n(?P<rows>.*?)\n~~~",
    re.DOTALL,
)
_EDGE_ROW_RE = re.compile(
    r"^(?P<cap_id>C\d+)\s+(?P<node_1>\S+)\s+(?P<node_2>\S+)\s+"
    r"(?P<value>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(?P<unit>[fp])$"
)


def build_stage3_raw_pex_graph_dataset(source_markdown: Path) -> dict[str, Any]:
    """Build a graph dataset from the Stage3 Markdown evidence document."""

    source_markdown = source_markdown.resolve()
    text = source_markdown.read_text(encoding="utf-8")
    source = _parse_source_metadata(text, source_markdown)

    graph_summaries: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    for section_match in _SECTION_RE.finditer(text):
        design_id = section_match.group("design_id")
        section = section_match.group("body")
        metadata = _parse_design_metadata(section)
        design_edges = _parse_edges(design_id, metadata, section)
        summary = _summarize_design(design_id, metadata, design_edges)
        graph_summaries.append(summary)
        edges.extend(design_edges)

    if not graph_summaries:
        raise ValueError(f"no Stage3 design sections found in {source_markdown}")

    counts = {
        "designs": len(graph_summaries),
        "edges_all": len(edges),
        "edges_positive": sum(not edge["is_zero"] for edge in edges),
        "edges_zero": sum(edge["is_zero"] for edge in edges),
        "raw_spice_files_reported": sum(
            1 for summary in graph_summaries if summary["raw_spice_path_reported"]
        ),
        "raw_spice_files_available": 0,
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_scope": "Stage3 fresh L6 PEX capacitor graph edges",
        "source": source,
        "counts": counts,
        "graph_summaries": graph_summaries,
        "edges": edges,
        "notes": [
            "Edges are parsed from a Markdown evidence export, not directly from local raw .spice files.",
            "Every capacitor row is represented as one undirected weighted edge.",
            "Zero-value records are retained for raw edge identity; weighted graph training should usually filter them.",
            "No parasitic resistor records were present in the source evidence.",
        ],
    }


def write_stage3_raw_pex_graph_dataset(dataset: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write JSON, edge CSV, graph-summary CSV, and README outputs."""

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "stage3_raw_pex_graph.json"
    edges_csv_path = output_dir / "edges.csv"
    summary_csv_path = output_dir / "graph_summary.csv"
    markdown_path = output_dir / "README.md"

    json_path.write_text(json.dumps(dataset, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    _write_edges_csv(dataset["edges"], edges_csv_path)
    _write_summary_csv(dataset["graph_summaries"], summary_csv_path)
    markdown_path.write_text(_render_markdown(dataset), encoding="utf-8")

    return {
        "json": json_path,
        "edges_csv": edges_csv_path,
        "summary_csv": summary_csv_path,
        "markdown": markdown_path,
    }


def _parse_source_metadata(text: str, source_markdown: Path) -> dict[str, Any]:
    return {
        "source_document": str(source_markdown),
        "source_document_sha256": _sha256_file(source_markdown),
        "source_type": SOURCE_TYPE,
        "raw_spice_available": False,
        "needs_raw_spice_verification": True,
        "generated_date": _first_match(text, r"生成日期：([0-9-]+)"),
        "source_commit": _first_match(text, r"source commit：([0-9a-f]+)"),
        "source_run": _first_match(text, r"source run：([A-Za-z0-9_]+)"),
    }


def _parse_design_metadata(section: str) -> dict[str, Any]:
    cap_match = re.search(r"电容记录：(\d+)（正值\s+(\d+)，零值\s+(\d+)）", section)
    if not cap_match:
        raise ValueError("missing capacitance-record metadata")
    return {
        "candidate_id": _required_match(section, r"candidate：([A-Za-z0-9_]+)"),
        "raw_spice_path_reported": _required_match(section, r"raw PEX：([^\n]+)").strip(),
        "raw_spice_sha256_reported": _required_match(section, r"raw PEX SHA256：([0-9a-f]+)"),
        "node_count_reported": int(_required_match(section, r"节点数：(\d+)")),
        "edge_count_all_reported": int(cap_match.group(1)),
        "edge_count_positive_reported": int(cap_match.group(2)),
        "edge_count_zero_reported": int(cap_match.group(3)),
        "total_cap_ff_reported": float(_required_match(section, r"总电容：([0-9.]+)\s+fF")),
    }


def _parse_edges(design_id: str, metadata: dict[str, Any], section: str) -> list[dict[str, Any]]:
    block_match = _EDGE_BLOCK_RE.search(section)
    if not block_match:
        raise ValueError(f"missing edge table for {design_id}")

    edges: list[dict[str, Any]] = []
    for line_number, line in enumerate(block_match.group("rows").splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        row_match = _EDGE_ROW_RE.match(stripped)
        if not row_match:
            raise ValueError(f"invalid edge row for {design_id} at table line {line_number}: {line}")
        node_1 = row_match.group("node_1")
        node_2 = row_match.group("node_2")
        capacitance_ff = _to_ff(float(row_match.group("value")), row_match.group("unit"))
        is_zero = capacitance_ff == 0.0
        is_power_edge = _is_power_node(node_1) or _is_power_node(node_2)
        edges.append(
            {
                "design_id": design_id,
                "candidate_id": metadata["candidate_id"],
                "cap_id": row_match.group("cap_id"),
                "node_1": node_1,
                "node_2": node_2,
                "capacitance_ff": capacitance_ff,
                "is_zero": is_zero,
                "is_power_edge": is_power_edge,
                "source_type": SOURCE_TYPE,
                "raw_spice_available": False,
                "raw_spice_sha256_reported": metadata["raw_spice_sha256_reported"],
                "needs_raw_spice_verification": True,
            }
        )
    return edges


def _summarize_design(design_id: str, metadata: dict[str, Any], edges: list[dict[str, Any]]) -> dict[str, Any]:
    nodes = sorted({edge["node_1"] for edge in edges} | {edge["node_2"] for edge in edges})
    positive_edges = [edge for edge in edges if not edge["is_zero"]]
    power_edges = [edge for edge in edges if edge["is_power_edge"]]
    total_cap_ff = sum(edge["capacitance_ff"] for edge in edges)
    reported_total_cap_ff = metadata["total_cap_ff_reported"]
    summary = {
        "design_id": design_id,
        "candidate_id": metadata["candidate_id"],
        "node_count": len(nodes),
        "node_count_reported": metadata["node_count_reported"],
        "edge_count_all": len(edges),
        "edge_count_all_reported": metadata["edge_count_all_reported"],
        "edge_count_positive": len(positive_edges),
        "edge_count_positive_reported": metadata["edge_count_positive_reported"],
        "edge_count_zero": len(edges) - len(positive_edges),
        "edge_count_zero_reported": metadata["edge_count_zero_reported"],
        "power_edge_count": len(power_edges),
        "signal_edge_count": len(edges) - len(power_edges),
        "total_cap_ff": round(total_cap_ff, 6),
        "reported_total_cap_ff": reported_total_cap_ff,
        "total_cap_abs_error_ff": round(abs(total_cap_ff - reported_total_cap_ff), 9),
        "max_cap_ff": max((edge["capacitance_ff"] for edge in edges), default=0.0),
        "mean_positive_cap_ff": round(
            sum(edge["capacitance_ff"] for edge in positive_edges) / len(positive_edges),
            6,
        )
        if positive_edges
        else 0.0,
        "raw_spice_path_reported": metadata["raw_spice_path_reported"],
        "raw_spice_sha256_reported": metadata["raw_spice_sha256_reported"],
        "raw_spice_available": False,
        "needs_raw_spice_verification": True,
    }
    _validate_summary(summary)
    return summary


def _validate_summary(summary: dict[str, Any]) -> None:
    mismatches = []
    for key in ("node_count", "edge_count_all", "edge_count_positive", "edge_count_zero"):
        reported = summary[f"{key}_reported"]
        if summary[key] != reported:
            mismatches.append(f"{key} parsed={summary[key]} reported={reported}")
    if summary["total_cap_abs_error_ff"] > 0.001:
        mismatches.append(
            "total_cap_ff parsed="
            f"{summary['total_cap_ff']} reported={summary['reported_total_cap_ff']}"
        )
    if mismatches:
        raise ValueError(f"{summary['design_id']} metadata mismatch: {', '.join(mismatches)}")


def _write_edges_csv(edges: list[dict[str, Any]], path: Path) -> None:
    fields = [
        "design_id",
        "candidate_id",
        "cap_id",
        "node_1",
        "node_2",
        "capacitance_ff",
        "is_zero",
        "is_power_edge",
        "raw_spice_sha256_reported",
        "needs_raw_spice_verification",
    ]
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fields)
        writer.writeheader()
        for edge in edges:
            writer.writerow({field: edge[field] for field in fields})


def _write_summary_csv(summaries: list[dict[str, Any]], path: Path) -> None:
    fields = [
        "design_id",
        "candidate_id",
        "node_count",
        "edge_count_all",
        "edge_count_positive",
        "edge_count_zero",
        "power_edge_count",
        "signal_edge_count",
        "total_cap_ff",
        "max_cap_ff",
        "mean_positive_cap_ff",
        "raw_spice_sha256_reported",
        "needs_raw_spice_verification",
    ]
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fields)
        writer.writeheader()
        for summary in summaries:
            writer.writerow({field: summary[field] for field in fields})


def _render_markdown(dataset: dict[str, Any]) -> str:
    lines = [
        "# Stage3 raw PEX graph dataset",
        "",
        f"- schema_version: `{dataset['schema_version']}`",
        f"- source_type: `{dataset['source']['source_type']}`",
        f"- source_commit: `{dataset['source']['source_commit']}`",
        f"- source_run: `{dataset['source']['source_run']}`",
        f"- designs: {dataset['counts']['designs']}",
        f"- edges_all: {dataset['counts']['edges_all']}",
        f"- edges_positive: {dataset['counts']['edges_positive']}",
        f"- edges_zero: {dataset['counts']['edges_zero']}",
        "- raw_spice_available: false",
        "- needs_raw_spice_verification: true",
        "",
        "## Graph summaries",
        "",
        "| design_id | nodes | C all | C positive | C zero | total cap fF | max cap fF |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for summary in dataset["graph_summaries"]:
        lines.append(
            f"| {summary['design_id']} | {summary['node_count']} | {summary['edge_count_all']} | "
            f"{summary['edge_count_positive']} | {summary['edge_count_zero']} | "
            f"{summary['total_cap_ff']:.6f} | {summary['max_cap_ff']:.6g} |"
        )
    lines.extend(
        [
            "",
            "Boundary: this dataset is graph-level evidence parsed from the Markdown answer package. "
            "It is useful for capacitor-edge modeling, but not a substitute for owning the original raw `.spice` files.",
            "",
        ]
    )
    return "\n".join(lines)


def _first_match(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text)
    return match.group(1) if match else None


def _required_match(text: str, pattern: str) -> str:
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"missing required pattern: {pattern}")
    return match.group(1)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as input_file:
        for chunk in iter(lambda: input_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _to_ff(value: float, unit: str) -> float:
    if unit == "f":
        return value
    if unit == "p":
        return value * 1000.0
    raise ValueError(f"unsupported capacitance unit: {unit}")


def _is_power_node(node: str) -> bool:
    return node.rstrip("!").lower() in POWER_NODES


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-markdown", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    dataset = build_stage3_raw_pex_graph_dataset(args.source_markdown)
    outputs = write_stage3_raw_pex_graph_dataset(dataset, args.output_dir)
    print(json.dumps({key: str(value) for key, value in outputs.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
