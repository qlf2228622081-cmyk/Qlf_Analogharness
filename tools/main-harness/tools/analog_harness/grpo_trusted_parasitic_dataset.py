"""Build model-ready sizing-to-parasitic graph samples from a trusted export."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import tarfile
from collections import defaultdict
from pathlib import Path
from typing import Any

from tools.analog_harness.parasitic_raw_spice_graph_edges import (
    parse_raw_spice_capacitor_edges,
)


SCHEMA_VERSION = "grpo_trusted_parasitic_dataset.v1"


def build_modeling_dataset(export_dir: Path) -> dict[str, Any]:
    """Convert every trusted run in an audited export into one graph sample."""

    export_dir = export_dir.resolve()
    manifest = json.loads((export_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    trusted_rows = [row for row in manifest.get("candidates", []) if row.get("trusted") is True]
    copied = _copied_candidates(export_dir)
    samples: list[dict[str, Any]] = []
    capacitor_edges: list[dict[str, Any]] = []
    node_features: list[dict[str, Any]] = []

    for row in trusted_rows:
        source_parts = Path(row["candidate_dir"]).parts
        sample_id = f"{source_parts[-2]}/{source_parts[-1]}"
        candidate = copied.get(sample_id)
        if candidate is None:
            raise ValueError(f"trusted candidate was not copied: {sample_id}")
        state = json.loads((candidate / "state.json").read_text(encoding="utf-8"))
        raw_pex = _resolve_copied_artifact(candidate, row.get("raw_pex_path"), "*extracted.raw.spice")
        source_netlist = _resolve_copied_artifact(candidate, row.get("source_netlist_path"), "case/*.sp")
        _require_hash(raw_pex, row.get("raw_pex_sha256"), "raw PEX", sample_id)
        _require_hash(source_netlist, row.get("source_netlist_sha256"), "source netlist", sample_id)

        parsed = parse_raw_spice_capacitor_edges(
            raw_pex,
            design_id=state.get("design_id") or row.get("design_id"),
            candidate_id=state.get("candidate_id") or row.get("candidate_id"),
        )
        edges = []
        for edge in parsed["edges"]:
            normalized = dict(edge)
            normalized["sample_id"] = sample_id
            normalized["raw_spice_path_reported"] = str(raw_pex.relative_to(export_dir))
            edges.append(normalized)
        nodes = _node_features(sample_id, edges)
        output_node = _output_node(state)
        output_cap = sum(
            float(edge["capacitance_ff"])
            for edge in edges
            if output_node in (edge["node_1"], edge["node_2"])
        )
        sizing = _sizing(state)
        summary = parsed["summary"]
        graph = {
            "edge_count_all": summary["edge_count_all"],
            "edge_count_positive": summary["edge_count_positive"],
            "edge_count_zero": summary["edge_count_zero"],
            "node_count": summary["node_count"],
            "power_edge_count": summary["power_edge_count"],
            "signal_edge_count": summary["signal_edge_count"],
            "source_type": "raw_spice_direct_capacitor_table",
        }
        sample = {
            "sample_id": sample_id,
            "run_id": source_parts[-2],
            "candidate_id": state.get("candidate_id") or row.get("candidate_id"),
            "design_id": state.get("design_id") or row.get("design_id"),
            "closure_level": state.get("closure_level") or row.get("closure_level"),
            "sizing": sizing,
            "graph": graph,
            "targets": {
                "capacitor_count_all": summary["edge_count_all"],
                "capacitor_count_positive": summary["edge_count_positive"],
                "capacitor_count_zero": summary["edge_count_zero"],
                "total_cap_ff": summary["total_cap_ff"],
                "max_cap_ff": summary["max_cap_ff"],
                "mean_positive_cap_ff": summary["mean_positive_cap_ff"],
                "output_node": output_node,
                "output_node_incident_cap_ff": round(output_cap, 9),
                "explicit_resistor_count": 0,
            },
            "trust": {
                "sizing_lineage_pass": bool(row.get("lineage_pass")),
                "drc_pass": bool(row.get("drc_pass")),
                "connectivity_lvs_pass": bool(row.get("lvs_pass")),
                "raw_pex_parseable": bool(edges),
                "verification_scope": row.get("verification_scope"),
                "native_passive_signoff": False,
                "property_level_signoff": False,
            },
            "observations": _observations(state),
            "provenance": {
                "candidate_dir": str(candidate.relative_to(export_dir)),
                "source_candidate_dir": row.get("candidate_dir"),
                "source_netlist": str(source_netlist.relative_to(export_dir)),
                "source_netlist_sha256": _sha256_file(source_netlist),
                "raw_pex": str(raw_pex.relative_to(export_dir)),
                "raw_pex_sha256": _sha256_file(raw_pex),
                "trusted_export_manifest_sha256": _sha256_file(export_dir / "MANIFEST.json"),
            },
        }
        samples.append(sample)
        capacitor_edges.extend(edges)
        node_features.extend(nodes)

    samples.sort(key=lambda item: item["sample_id"])
    capacitor_edges.sort(key=lambda item: (item["sample_id"], item["raw_line_number"]))
    node_features.sort(key=lambda item: (item["sample_id"], item["node"]))
    action_dims = {len(sample["sizing"]["values"]) for sample in samples}
    if len(action_dims) > 1:
        raise ValueError(f"inconsistent sizing dimensions: {sorted(action_dims)}")
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_scope": "DFCFC2 GRPO sizing to trusted MOS-only raw PEX capacitor graph",
        "source_export": str(export_dir),
        "source_manifest_sha256": _sha256_file(export_dir / "MANIFEST.json"),
        "source_export_counts": manifest.get("counts", {}),
        "cohort_audit": _cohort_audit(manifest),
        "label_contract": {
            "required": ["sizing_lineage", "drc_pass", "connectivity_lvs_pass", "parseable_raw_pex"],
            "observation_only": ["pm", "reward", "pre_layout_sim", "pvt", "post_layout_performance"],
            "verification_scope": "mos_only_projection",
            "limitations": [
                "Connectivity evidence only; no property-level or native-passive signoff.",
                "Raw PEX files contain capacitor elements but no explicit resistor elements.",
            ],
        },
        "counts": {
            "samples": len(samples),
            "sizing_dimension": next(iter(action_dims), 0),
            "capacitor_edges_all": len(capacitor_edges),
            "capacitor_edges_positive": sum(not edge["is_zero"] for edge in capacitor_edges),
            "capacitor_edges_zero": sum(edge["is_zero"] for edge in capacitor_edges),
            "node_records": len(node_features),
            "explicit_resistor_edges": 0,
        },
        "samples": samples,
        "capacitor_edges": capacitor_edges,
        "node_features": node_features,
    }


def write_modeling_dataset(
    dataset: dict[str, Any], output_dir: Path, *, create_archive: bool = True
) -> dict[str, Any]:
    """Write JSON/JSONL/CSV tables, checksums, documentation, and an archive."""

    output_dir = output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"refusing non-empty output directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "dataset.json").write_text(
        json.dumps(dataset, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (output_dir / "samples.jsonl").open("w", encoding="utf-8") as handle:
        edges_by_sample = _group_by_sample(dataset["capacitor_edges"])
        nodes_by_sample = _group_by_sample(dataset["node_features"])
        for sample in dataset["samples"]:
            row = dict(sample)
            row["capacitor_edges"] = edges_by_sample.get(sample["sample_id"], [])
            row["node_features"] = nodes_by_sample.get(sample["sample_id"], [])
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    _write_samples_csv(dataset["samples"], output_dir / "samples.csv")
    _write_csv(dataset["capacitor_edges"], output_dir / "capacitor_edges.csv")
    _write_csv(dataset["node_features"], output_dir / "node_features.csv")
    (output_dir / "README.md").write_text(_readme(dataset), encoding="utf-8")
    (output_dir / "AUDIT_REPORT.json").write_text(
        json.dumps(_audit_report(dataset), indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _write_checksums(output_dir)
    archive = _make_archive(output_dir) if create_archive else None
    return {
        "output_dir": output_dir,
        "archive": archive,
        "archive_sha256": _sha256_file(archive) if archive else None,
    }


def _copied_candidates(export_dir: Path) -> dict[str, Path]:
    result = {}
    for state_path in (export_dir / "trusted_candidates").rglob("state.json"):
        candidate = state_path.parent
        result[f"{candidate.parent.name}/{candidate.name}"] = candidate
    return result


def _cohort_audit(manifest: dict[str, Any]) -> dict[str, Any]:
    roots = [Path(value) for value in manifest.get("roots", []) if isinstance(value, str)]
    run_dirs: list[Path] = []
    progress_records = []
    for root in roots:
        if (root / "runs").is_dir():
            run_dirs.extend(path for path in (root / "runs").iterdir() if path.is_dir())
        progress_path = root / "promotion_progress.json"
        if progress_path.is_file():
            progress_records.append(json.loads(progress_path.read_text(encoding="utf-8")))
    with_state = {
        run.name
        for run in run_dirs
        if any(run.glob("cand_*/state.json"))
    }
    run_names = sorted(run.name for run in run_dirs)
    return {
        "source_roots": [str(root.resolve()) for root in roots],
        "source_run_dirs": len(run_dirs),
        "candidate_states": len(with_state),
        "missing_candidate_state": [name for name in run_names if name not in with_state],
        "progress_records": progress_records,
    }


def _audit_report(dataset: dict[str, Any]) -> dict[str, Any]:
    samples = dataset["samples"]
    gates = [
        sample["trust"]["sizing_lineage_pass"]
        and sample["trust"]["drc_pass"]
        and sample["trust"]["connectivity_lvs_pass"]
        and sample["trust"]["raw_pex_parseable"]
        for sample in samples
    ]
    sizing_vectors = {
        json.dumps(sample["sizing"]["values"], separators=(",", ":")) for sample in samples
    }
    return {
        "schema_version": "grpo_trusted_parasitic_audit.v1",
        "source_export_counts": dataset.get("source_export_counts", {}),
        "cohort_audit": dataset.get("cohort_audit", {}),
        "trusted_dataset": {
            "samples": len(samples),
            "unique_sample_ids": len({sample["sample_id"] for sample in samples}),
            "unique_sizing_vectors": len(sizing_vectors),
            "unique_raw_pex_hashes": len(
                {sample["provenance"]["raw_pex_sha256"] for sample in samples}
            ),
            "all_four_physical_gates_pass": all(gates),
            "closure_levels": sorted({sample["closure_level"] for sample in samples}),
            "verification_scopes": sorted(
                {sample["trust"]["verification_scope"] for sample in samples}
            ),
            "counts": dataset["counts"],
        },
    }


def _resolve_copied_artifact(candidate: Path, declared: Any, fallback: str) -> Path:
    if isinstance(declared, str):
        matches = sorted(candidate.rglob(Path(declared).name))
        if matches:
            return matches[0]
    matches = sorted(candidate.glob(fallback))
    if not matches:
        raise ValueError(f"artifact missing under {candidate}: {declared or fallback}")
    return matches[0]


def _require_hash(path: Path, expected: Any, label: str, sample_id: str) -> None:
    actual = _sha256_file(path)
    if not isinstance(expected, str) or actual != expected:
        raise ValueError(f"{label} hash mismatch for {sample_id}: expected={expected} actual={actual}")


def _sizing(state: dict[str, Any]) -> dict[str, Any]:
    source = state.get("optimizer_metadata", {}).get("source_optimizer_metadata", {})
    names = list(source.get("action_names") or [])
    values = list(source.get("action_vector") or [])
    normalized = list(state.get("action_normalized") or [])
    units_by_name = source.get("sizing_units") or {}
    if not names or len(names) != len(values) or len(names) != len(normalized):
        raise ValueError(
            f"invalid sizing vector lengths: names={len(names)} values={len(values)} normalized={len(normalized)}"
        )
    return {
        "names": names,
        "values": values,
        "normalized": normalized,
        "units": [units_by_name.get(name) for name in names],
        "by_name": {name: value for name, value in zip(names, values)},
        "normalized_by_name": {name: value for name, value in zip(names, normalized)},
    }


def _output_node(state: dict[str, Any]) -> str:
    for evidence in state.get("evidence", []):
        if evidence.get("stage") != "layout_verification":
            continue
        metrics = evidence.get("metrics") or {}
        if metrics.get("pex_output_node"):
            return str(metrics["pex_output_node"])
    return "vout"


def _observations(state: dict[str, Any]) -> dict[str, Any]:
    source = state.get("optimizer_metadata", {}).get("source_optimizer_metadata", {})
    provenance = source.get("provenance") or {}
    stage_metrics = {}
    stage_status = {}
    for evidence in state.get("evidence", []):
        stage = evidence.get("stage")
        if stage:
            stage_metrics[stage] = evidence.get("metrics") or {}
            stage_status[stage] = evidence.get("status")
    return {
        "grpo_reward": provenance.get("grpo_reward"),
        "grpo_pm_feasible": provenance.get("grpo_pm_feasible"),
        "grpo_performance": provenance.get("grpo_performance"),
        "stage_status": stage_status,
        "stage_metrics": stage_metrics,
        "performance_evaluation": state.get("performance_evaluation"),
        "observation_only": True,
    }


def _node_features(sample_id: str, edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
    values: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"degree_all": 0, "degree_positive": 0, "incident_cap_ff": 0.0, "power_edge_degree": 0}
    )
    for edge in edges:
        for node in {edge["node_1"], edge["node_2"]}:
            values[node]["degree_all"] += 1
            values[node]["degree_positive"] += int(not edge["is_zero"])
            values[node]["incident_cap_ff"] += float(edge["capacitance_ff"])
            values[node]["power_edge_degree"] += int(edge["is_power_edge"])
    return [
        {
            "sample_id": sample_id,
            "node": node,
            "degree_all": data["degree_all"],
            "degree_positive": data["degree_positive"],
            "incident_cap_ff": round(data["incident_cap_ff"], 9),
            "power_edge_degree": data["power_edge_degree"],
        }
        for node, data in sorted(values.items())
    ]


def _group_by_sample(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["sample_id"]].append(row)
    return grouped


def _write_samples_csv(samples: list[dict[str, Any]], path: Path) -> None:
    sizing_names = samples[0]["sizing"]["names"] if samples else []
    fields = [
        "sample_id", "run_id", "candidate_id", "design_id", "closure_level",
        "capacitor_count_all", "capacitor_count_positive", "total_cap_ff",
        "output_node", "output_node_incident_cap_ff", "verification_scope",
    ] + [f"sizing::{name}" for name in sizing_names] + [f"normalized::{name}" for name in sizing_names]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for sample in samples:
            row = {
                "sample_id": sample["sample_id"],
                "run_id": sample["run_id"],
                "candidate_id": sample["candidate_id"],
                "design_id": sample["design_id"],
                "closure_level": sample["closure_level"],
                "capacitor_count_all": sample["targets"]["capacitor_count_all"],
                "capacitor_count_positive": sample["targets"]["capacitor_count_positive"],
                "total_cap_ff": sample["targets"]["total_cap_ff"],
                "output_node": sample["targets"]["output_node"],
                "output_node_incident_cap_ff": sample["targets"]["output_node_incident_cap_ff"],
                "verification_scope": sample["trust"]["verification_scope"],
            }
            row.update({f"sizing::{name}": value for name, value in sample["sizing"]["by_name"].items()})
            row.update(
                {f"normalized::{name}": value for name, value in sample["sizing"]["normalized_by_name"].items()}
            )
            writer.writerow(row)


def _write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    fields = sorted({key for row in rows for key in row})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _readme(dataset: dict[str, Any]) -> str:
    counts = dataset["counts"]
    return (
        "# DFCFC2 trusted parasitic modeling dataset\n\n"
        f"- Samples: **{counts['samples']}**\n"
        f"- Sizing dimension: **{counts['sizing_dimension']}**\n"
        f"- Capacitor edges: **{counts['capacitor_edges_all']}** "
        f"({counts['capacitor_edges_positive']} positive, {counts['capacitor_edges_zero']} zero)\n"
        f"- Explicit resistor edges: **{counts['explicit_resistor_edges']}**\n"
        f"- Node records: **{counts['node_records']}**\n\n"
        "Every sample independently passed sizing-lineage, DRC=0, connectivity LVS, and raw-PEX parseability gates. "
        "PM, reward, pre-layout simulation, PVT, and post-layout performance are observation-only.\n\n"
        "Scope: `mos_only_projection`. This is connectivity evidence, not property-level or native-passive signoff. "
        "The current raw PEX labels contain capacitor elements only, so this release supports capacitance graph/summary "
        "modeling and must not be presented as an RC joint-label dataset.\n"
    )


def _write_checksums(output_dir: Path) -> None:
    lines = []
    for path in sorted(output_dir.iterdir()):
        if path.is_file() and path.name != "SHA256SUMS":
            lines.append(f"{_sha256_file(path)}  {path.name}")
    (output_dir / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _make_archive(output_dir: Path) -> Path:
    archive = output_dir.parent / f"{output_dir.name}.tar.gz"
    with archive.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as bundle:
                for path in [output_dir] + sorted(output_dir.rglob("*")):
                    arcname = Path(output_dir.name) / path.relative_to(output_dir)
                    info = bundle.gettarinfo(str(path), arcname.as_posix())
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    info.mtime = 0
                    if info.isfile():
                        with path.open("rb") as stream:
                            bundle.addfile(info, stream)
                    else:
                        bundle.addfile(info)
    return archive


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trusted-export", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--no-archive", action="store_true")
    args = parser.parse_args()
    dataset = build_modeling_dataset(args.trusted_export)
    outputs = write_modeling_dataset(dataset, args.output_dir, create_archive=not args.no_archive)
    print(
        json.dumps(
            {
                "counts": dataset["counts"],
                "output_dir": str(outputs["output_dir"]),
                "archive": str(outputs["archive"]) if outputs["archive"] else None,
                "archive_sha256": outputs["archive_sha256"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
