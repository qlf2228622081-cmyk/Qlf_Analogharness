"""Audit Stage3 Markdown capacitor graphs against original raw PEX SPICE files."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "stage3_raw_spice_graph_audit.v1"
CAP_TOLERANCE_FF = 1e-6

_CAP_LINE_RE = re.compile(
    r"^(?P<cap_id>C\S*)\s+(?P<node_1>\S+)\s+(?P<node_2>\S+)\s+"
    r"(?P<value>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(?P<unit>[a-zA-Z]*)"
    r"(?:\s|$)"
)
_UNIT_TO_FF = {
    "": 1e15,
    "f": 1.0,
    "ff": 1.0,
    "p": 1e3,
    "pf": 1e3,
    "n": 1e6,
    "nf": 1e6,
    "u": 1e9,
    "uf": 1e9,
    "m": 1e12,
    "mf": 1e12,
    "a": 1e-3,
    "af": 1e-3,
}


def audit_stage3_raw_spice_graphs(
    graph_dataset: dict[str, Any],
    *,
    repo_root: Path,
) -> dict[str, Any]:
    """Compare Stage3 Markdown-derived capacitor edges with available raw SPICE."""

    repo_root = repo_root.resolve()
    graph_edges_by_design = _edges_by_design(graph_dataset.get("edges", []))
    design_audits = [
        _audit_design(summary, graph_edges_by_design.get(summary["design_id"], []), repo_root)
        for summary in graph_dataset.get("graph_summaries", [])
    ]
    counts = _counts(design_audits)
    return {
        "schema_version": SCHEMA_VERSION,
        "source_graph_schema_version": graph_dataset.get("schema_version"),
        "audit_status": _audit_status(counts),
        "repo_root": str(repo_root),
        "capacitance_tolerance_ff": CAP_TOLERANCE_FF,
        "counts": counts,
        "missing_raw_spice": [
            _missing_manifest_row(design_audit)
            for design_audit in design_audits
            if design_audit["status"] == "missing_raw_spice"
        ],
        "design_audits": design_audits,
        "warnings": _warnings(design_audits),
    }


def write_stage3_raw_spice_graph_audit(audit: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write audit JSON, CSV manifests, edge-equivalence CSV, and Markdown summary."""

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "raw_spice_graph_audit.json"
    missing_path = output_dir / "missing_raw_spice_manifest.csv"
    sha_path = output_dir / "raw_spice_sha256_manifest.csv"
    edge_path = output_dir / "edge_equivalence_report.csv"
    markdown_path = output_dir / "README.md"

    json_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    _write_missing_manifest(audit, missing_path)
    _write_sha_manifest(audit, sha_path)
    _write_edge_equivalence(audit, edge_path)
    markdown_path.write_text(_render_markdown(audit), encoding="utf-8")
    return {
        "json": json_path,
        "missing_manifest": missing_path,
        "sha256_manifest": sha_path,
        "edge_equivalence": edge_path,
        "markdown": markdown_path,
    }


def _audit_design(summary: dict[str, Any], expected_edges: list[dict[str, Any]], repo_root: Path) -> dict[str, Any]:
    raw_path = _resolve_raw_spice_path(summary["raw_spice_path_reported"], repo_root)
    base = {
        "design_id": summary["design_id"],
        "candidate_id": summary["candidate_id"],
        "raw_spice_path_reported": summary["raw_spice_path_reported"],
        "raw_spice_path_resolved": str(raw_path),
        "raw_spice_sha256_reported": summary.get("raw_spice_sha256_reported"),
        "expected_summary": _expected_summary(summary, expected_edges),
    }
    if not raw_path.is_file():
        return {
            **base,
            "status": "missing_raw_spice",
            "raw_spice_available": False,
            "raw_spice_sha256_actual": None,
            "raw_spice_sha256_matches_reported": False,
            "raw_summary": None,
            "edge_comparison": None,
        }

    raw_edges = _parse_raw_spice_capacitors(raw_path, summary["design_id"], summary["candidate_id"])
    actual_sha = _sha256_file(raw_path)
    comparison = _compare_edges(expected_edges, raw_edges)
    return {
        **base,
        "status": "match" if comparison["graph_equivalent"] else "mismatch",
        "raw_spice_available": True,
        "raw_spice_sha256_actual": actual_sha,
        "raw_spice_sha256_matches_reported": actual_sha == summary.get("raw_spice_sha256_reported"),
        "raw_summary": _summarize_edges(raw_edges),
        "edge_comparison": comparison,
    }


def _parse_raw_spice_capacitors(raw_path: Path, design_id: str, candidate_id: str) -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    with raw_path.open(encoding="utf-8", errors="replace") as raw_file:
        for line_number, line in enumerate(raw_file, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith(("*", ".", "+")):
                continue
            match = _CAP_LINE_RE.match(stripped)
            if not match:
                continue
            unit = match.group("unit").lower()
            edges.append(
                {
                    "design_id": design_id,
                    "candidate_id": candidate_id,
                    "cap_id": match.group("cap_id"),
                    "node_1": match.group("node_1"),
                    "node_2": match.group("node_2"),
                    "capacitance_ff": _to_ff(float(match.group("value")), unit),
                    "raw_line_number": line_number,
                }
            )
    return edges


def _compare_edges(expected_edges: list[dict[str, Any]], raw_edges: list[dict[str, Any]]) -> dict[str, Any]:
    expected = {_edge_key(edge): edge for edge in expected_edges}
    actual = {_edge_key(edge): edge for edge in raw_edges}
    missing_keys = sorted(set(expected) - set(actual))
    extra_keys = sorted(set(actual) - set(expected))
    value_mismatches = []
    for key in sorted(set(expected) & set(actual)):
        expected_cap = float(expected[key]["capacitance_ff"])
        actual_cap = float(actual[key]["capacitance_ff"])
        delta = actual_cap - expected_cap
        if abs(delta) > CAP_TOLERANCE_FF:
            value_mismatches.append(
                {
                    "cap_id": key[0],
                    "node_1": key[1],
                    "node_2": key[2],
                    "expected_cap_ff": expected_cap,
                    "actual_cap_ff": actual_cap,
                    "delta_cap_ff": delta,
                }
            )
    graph_comparison = _compare_graph_edge_multisets(expected_edges, raw_edges)
    strict_cap_id_equivalent = not missing_keys and not extra_keys and not value_mismatches
    return {
        "equivalent": graph_comparison["graph_equivalent"],
        "strict_cap_id_equivalent": strict_cap_id_equivalent,
        "graph_equivalent": graph_comparison["graph_equivalent"],
        "expected_edge_count": len(expected_edges),
        "raw_edge_count": len(raw_edges),
        "missing_edge_count": len(missing_keys),
        "extra_edge_count": len(extra_keys),
        "value_mismatch_count": len(value_mismatches),
        "missing_edges_sample": [_key_to_record(key) for key in missing_keys[:10]],
        "extra_edges_sample": [_key_to_record(key) for key in extra_keys[:10]],
        "value_mismatches_sample": value_mismatches[:10],
        "graph_missing_edge_count": graph_comparison["graph_missing_edge_count"],
        "graph_extra_edge_count": graph_comparison["graph_extra_edge_count"],
        "graph_missing_edges_sample": graph_comparison["graph_missing_edges_sample"],
        "graph_extra_edges_sample": graph_comparison["graph_extra_edges_sample"],
    }


def _edges_by_design(edges: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    by_design: dict[str, list[dict[str, Any]]] = {}
    for edge in edges:
        by_design.setdefault(edge["design_id"], []).append(edge)
    return by_design


def _expected_summary(summary: dict[str, Any], expected_edges: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "edge_count_all": int(summary["edge_count_all"]),
        "edge_count_positive": int(summary["edge_count_positive"]),
        "edge_count_zero": int(summary["edge_count_zero"]),
        "total_cap_ff": float(summary["total_cap_ff"]),
        "edge_records_attached": len(expected_edges),
    }


def _summarize_edges(edges: list[dict[str, Any]]) -> dict[str, Any]:
    positive = [edge for edge in edges if float(edge["capacitance_ff"]) > 0.0]
    return {
        "edge_count_all": len(edges),
        "edge_count_positive": len(positive),
        "edge_count_zero": len(edges) - len(positive),
        "total_cap_ff": round(sum(float(edge["capacitance_ff"]) for edge in edges), 9),
    }


def _counts(design_audits: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "designs_expected": len(design_audits),
        "raw_spice_available": sum(bool(row["raw_spice_available"]) for row in design_audits),
        "raw_spice_missing": sum(row["status"] == "missing_raw_spice" for row in design_audits),
        "graph_matches": sum(row["status"] == "match" for row in design_audits),
        "graph_mismatches": sum(row["status"] == "mismatch" for row in design_audits),
        "sha256_matches_reported": sum(bool(row["raw_spice_sha256_matches_reported"]) for row in design_audits),
    }


def _audit_status(counts: dict[str, int]) -> str:
    if counts["raw_spice_missing"] == counts["designs_expected"]:
        return "blocked_missing_raw_spice"
    if counts["graph_mismatches"]:
        return "raw_spice_graph_mismatch"
    if counts["raw_spice_missing"]:
        return "partial_raw_spice_available"
    return "raw_spice_graph_match"


def _warnings(design_audits: list[dict[str, Any]]) -> list[str]:
    warnings = []
    missing = sum(row["status"] == "missing_raw_spice" for row in design_audits)
    if missing:
        warnings.append(
            f"{missing} reported Stage3 raw SPICE files are not present locally; Markdown edge tables remain unverified."
        )
    sha_mismatches = [
        row["design_id"]
        for row in design_audits
        if row["raw_spice_available"] and not row["raw_spice_sha256_matches_reported"]
    ]
    if sha_mismatches:
        warnings.append(
            "Some available raw SPICE files do not match the reported SHA256; treat them as regenerated/current-environment evidence: "
            + ", ".join(sha_mismatches)
        )
    return warnings


def _resolve_raw_spice_path(raw_spice_path_reported: str, repo_root: Path) -> Path:
    path = Path(raw_spice_path_reported)
    if path.is_absolute():
        return path
    return repo_root / path


def _edge_key(edge: dict[str, Any]) -> tuple[str, str, str]:
    node_1 = str(edge["node_1"])
    node_2 = str(edge["node_2"])
    left, right = sorted((node_1, node_2))
    return str(edge["cap_id"]), left, right


def _key_to_record(key: tuple[str, str, str]) -> dict[str, str]:
    return {"cap_id": key[0], "node_1": key[1], "node_2": key[2]}


def _compare_graph_edge_multisets(
    expected_edges: list[dict[str, Any]], raw_edges: list[dict[str, Any]]
) -> dict[str, Any]:
    expected = Counter(_graph_edge_key(edge) for edge in expected_edges)
    actual = Counter(_graph_edge_key(edge) for edge in raw_edges)
    missing = sorted((expected - actual).elements())
    extra = sorted((actual - expected).elements())
    return {
        "graph_equivalent": not missing and not extra,
        "graph_missing_edge_count": len(missing),
        "graph_extra_edge_count": len(extra),
        "graph_missing_edges_sample": [_graph_key_to_record(key) for key in missing[:10]],
        "graph_extra_edges_sample": [_graph_key_to_record(key) for key in extra[:10]],
    }


def _graph_edge_key(edge: dict[str, Any]) -> tuple[str, str, int]:
    node_1 = str(edge["node_1"])
    node_2 = str(edge["node_2"])
    left, right = sorted((node_1, node_2))
    return left, right, round(float(edge["capacitance_ff"]) / CAP_TOLERANCE_FF)


def _graph_key_to_record(key: tuple[str, str, int]) -> dict[str, Any]:
    return {"node_1": key[0], "node_2": key[1], "capacitance_ff": key[2] * CAP_TOLERANCE_FF}


def _missing_manifest_row(design_audit: dict[str, Any]) -> dict[str, Any]:
    return {
        "design_id": design_audit["design_id"],
        "candidate_id": design_audit["candidate_id"],
        "raw_spice_path_reported": design_audit["raw_spice_path_reported"],
        "raw_spice_path_resolved": design_audit["raw_spice_path_resolved"],
        "raw_spice_sha256_reported": design_audit["raw_spice_sha256_reported"],
        "expected_edge_count": design_audit["expected_summary"]["edge_count_all"],
        "expected_total_cap_ff": design_audit["expected_summary"]["total_cap_ff"],
    }


def _write_missing_manifest(audit: dict[str, Any], path: Path) -> None:
    fields = [
        "design_id",
        "candidate_id",
        "raw_spice_path_reported",
        "raw_spice_path_resolved",
        "raw_spice_sha256_reported",
        "expected_edge_count",
        "expected_total_cap_ff",
    ]
    _write_csv(path, fields, audit["missing_raw_spice"])


def _write_sha_manifest(audit: dict[str, Any], path: Path) -> None:
    fields = [
        "design_id",
        "candidate_id",
        "status",
        "raw_spice_path_reported",
        "raw_spice_path_resolved",
        "raw_spice_sha256_reported",
        "raw_spice_sha256_actual",
        "raw_spice_sha256_matches_reported",
    ]
    rows = [{field: design_audit.get(field) for field in fields} for design_audit in audit["design_audits"]]
    _write_csv(path, fields, rows)


def _write_edge_equivalence(audit: dict[str, Any], path: Path) -> None:
    fields = [
        "design_id",
        "candidate_id",
        "status",
        "strict_cap_id_equivalent",
        "graph_equivalent",
        "expected_edge_count",
        "raw_edge_count",
        "missing_edge_count",
        "extra_edge_count",
        "value_mismatch_count",
        "graph_missing_edge_count",
        "graph_extra_edge_count",
        "expected_total_cap_ff",
        "raw_total_cap_ff",
    ]
    rows = []
    for design_audit in audit["design_audits"]:
        comparison = design_audit["edge_comparison"] or {}
        raw_summary = design_audit["raw_summary"] or {}
        rows.append(
            {
                "design_id": design_audit["design_id"],
                "candidate_id": design_audit["candidate_id"],
                "status": design_audit["status"],
                "strict_cap_id_equivalent": comparison.get("strict_cap_id_equivalent"),
                "graph_equivalent": comparison.get("graph_equivalent"),
                "expected_edge_count": design_audit["expected_summary"]["edge_count_all"],
                "raw_edge_count": comparison.get("raw_edge_count"),
                "missing_edge_count": comparison.get("missing_edge_count"),
                "extra_edge_count": comparison.get("extra_edge_count"),
                "value_mismatch_count": comparison.get("value_mismatch_count"),
                "graph_missing_edge_count": comparison.get("graph_missing_edge_count"),
                "graph_extra_edge_count": comparison.get("graph_extra_edge_count"),
                "expected_total_cap_ff": design_audit["expected_summary"]["total_cap_ff"],
                "raw_total_cap_ff": raw_summary.get("total_cap_ff"),
            }
        )
    _write_csv(path, fields, rows)


def _write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field) for field in fields})


def _render_markdown(audit: dict[str, Any]) -> str:
    lines = [
        "# Stage3 raw SPICE graph audit",
        "",
        f"- schema_version: `{audit['schema_version']}`",
        f"- audit_status: `{audit['audit_status']}`",
        f"- designs_expected: {audit['counts']['designs_expected']}",
        f"- raw_spice_available: {audit['counts']['raw_spice_available']}",
        f"- raw_spice_missing: {audit['counts']['raw_spice_missing']}",
        f"- graph_matches: {audit['counts']['graph_matches']}",
        f"- graph_mismatches: {audit['counts']['graph_mismatches']}",
        "",
        "## Design audit",
        "",
        "| design_id | status | graph eq | strict C-id eq | expected C | raw C | expected total fF | raw total fF | SHA match |",
        "|---|---|---|---|---:|---:|---:|---:|---|",
    ]
    for design_audit in audit["design_audits"]:
        raw_summary = design_audit["raw_summary"] or {}
        comparison = design_audit["edge_comparison"] or {}
        lines.append(
            f"| {design_audit['design_id']} | {design_audit['status']} | "
            f"{comparison.get('graph_equivalent', '')} | {comparison.get('strict_cap_id_equivalent', '')} | "
            f"{design_audit['expected_summary']['edge_count_all']} | {raw_summary.get('edge_count_all', '')} | "
            f"{design_audit['expected_summary']['total_cap_ff']} | {raw_summary.get('total_cap_ff', '')} | "
            f"{design_audit['raw_spice_sha256_matches_reported']} |"
        )
    if audit["warnings"]:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in audit["warnings"])
    lines.extend(
        [
            "",
            "This audit treats raw `*_extracted.raw.spice` files as the source of truth. "
            "If they are missing, graph-learning samples remain summary/Markdown-derived rather than source-verified.",
            "",
        ]
    )
    return "\n".join(lines)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as input_file:
        for chunk in iter(lambda: input_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _to_ff(value: float, unit: str) -> float:
    normalized = unit.lower()
    if normalized not in _UNIT_TO_FF:
        raise ValueError(f"unsupported capacitance unit in raw SPICE: {unit}")
    return value * _UNIT_TO_FF[normalized]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph-dataset", required=True, type=Path)
    parser.add_argument("--repo-root", default=Path("."), type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    graph_dataset = json.loads(args.graph_dataset.read_text(encoding="utf-8"))
    audit = audit_stage3_raw_spice_graphs(graph_dataset, repo_root=args.repo_root)
    outputs = write_stage3_raw_spice_graph_audit(audit, args.output_dir)
    print(json.dumps({key: str(value) for key, value in outputs.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
