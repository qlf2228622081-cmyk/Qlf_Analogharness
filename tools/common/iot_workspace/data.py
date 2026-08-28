"""Inspect, migrate, and export the canonical DFCFC2 modeling corpus."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import copy
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil


_SAMPLE_ID = re.compile(r"dfcfc2-\d{4}\Z")


@dataclass(frozen=True)
class InspectionReport:
    ok: bool
    record_count: int
    pex_count: int
    state_count: int
    step300_count: int
    checksum_failures: list[str]


def _read_jsonl(path: Path) -> tuple[list[dict[str, object]], list[str]]:
    records: list[dict[str, object]] = []
    failures: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return records, [f"missing samples.jsonl: {exc}"]

    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            failures.append(f"samples.jsonl:{line_number}: blank line")
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            failures.append(f"samples.jsonl:{line_number}: invalid JSON: {exc.msg}")
            continue
        if not isinstance(record, dict):
            failures.append(f"samples.jsonl:{line_number}: record is not an object")
            continue
        records.append(record)
    return records, failures


def _safe_dataset_path(dataset_root: Path, value: object) -> Path | None:
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        return None
    candidate = (dataset_root / value).resolve()
    try:
        candidate.relative_to(dataset_root.resolve())
    except ValueError:
        return None
    return candidate


def _read_split(path: Path) -> tuple[list[str], list[str]]:
    try:
        values = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    except OSError as exc:
        return [], [f"missing {path.name}: {exc}"]
    failures = [f"{path.name}: blank ID" for value in values if not value]
    return [value for value in values if value], failures


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_checksums(dataset_root: Path, expected_paths: set[str]) -> list[str]:
    manifest = dataset_root / "checksums.sha256"
    try:
        lines = manifest.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return [f"missing checksums.sha256: {exc}"]

    failures: list[str] = []
    manifest_paths: set[str] = set()
    for line_number, line in enumerate(lines, start=1):
        parts = line.split(maxsplit=1)
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            failures.append(f"checksums.sha256:{line_number}: malformed entry")
            continue
        expected, raw_path = parts
        relative = raw_path.lstrip(" *")
        path = _safe_dataset_path(dataset_root, relative)
        if path is None:
            failures.append(f"checksums.sha256:{line_number}: unsafe path {relative!r}")
            continue
        if relative in manifest_paths:
            failures.append(f"checksums.sha256:{line_number}: duplicate path {relative}")
            continue
        manifest_paths.add(relative)
        if not path.is_file():
            failures.append(f"{relative}: missing")
            continue
        if _sha256(path) != expected:
            failures.append(f"{relative}: checksum mismatch")

    for relative in sorted(expected_paths - manifest_paths):
        failures.append(f"{relative}: missing checksum entry")
    for relative in sorted(manifest_paths - expected_paths):
        failures.append(f"{relative}: unexpected checksum entry")
    return failures


def _inspect_dataset_root(dataset_root: Path) -> InspectionReport:
    records, layout_failures = _read_jsonl(dataset_root / "samples.jsonl")
    ids: list[str] = []
    expected_paths: set[str] = set()
    seen_payload_paths: dict[str, str] = {}
    pex_count = 0
    state_count = 0

    for position, record in enumerate(records, start=1):
        sample_id = record.get("sample_id")
        if not isinstance(sample_id, str) or not _SAMPLE_ID.fullmatch(sample_id):
            layout_failures.append(f"record {position}: invalid stable sample_id")
        else:
            ids.append(sample_id)

        for field in ("pex", "state"):
            relative = record.get(field)
            path = _safe_dataset_path(dataset_root, relative)
            if path is None:
                layout_failures.append(f"record {position}: unsafe or missing {field} path")
                continue
            relative_path = str(relative)
            previous_field = seen_payload_paths.get(relative_path)
            if previous_field is not None:
                layout_failures.append(
                    f"record {position}: duplicate payload path {relative_path} "
                    f"already used as {previous_field}"
                )
            seen_payload_paths[relative_path] = field
            expected_paths.add(relative_path)
            if path.is_file():
                if field == "pex":
                    pex_count += 1
                else:
                    state_count += 1
            else:
                layout_failures.append(f"record {position}: missing {field} file")

    if len(ids) != len(set(ids)):
        layout_failures.append("samples.jsonl: duplicate sample_id")
    expected_ids = [f"dfcfc2-{position:04d}" for position in range(1, len(records) + 1)]
    if ids != expected_ids:
        layout_failures.append("samples.jsonl: stable IDs are not canonical sequential IDs")

    step300, split_failures = _read_split(dataset_root / "splits" / "step300.txt")
    layout_failures.extend(split_failures)
    if len(step300) != len(set(step300)):
        layout_failures.append("step300.txt: duplicate sample_id")
    invalid_step300 = sorted(set(step300) - set(ids))
    if invalid_step300:
        layout_failures.append("step300.txt: IDs absent from samples.jsonl")

    all_ids, split_failures = _read_split(dataset_root / "splits" / "all.txt")
    layout_failures.extend(split_failures)
    if all_ids != ids:
        layout_failures.append("all.txt: IDs do not match samples.jsonl order")

    checksum_failures = _verify_checksums(dataset_root, expected_paths)
    return InspectionReport(
        ok=not layout_failures and not checksum_failures,
        record_count=len(records),
        pex_count=pex_count,
        state_count=state_count,
        step300_count=len(step300),
        checksum_failures=checksum_failures,
    )


def inspect_dfcfc2(root: Path) -> InspectionReport:
    """Inspect the canonical DFCFC2 dataset rooted at ``root``."""

    dataset_root = root.resolve() / "data" / "dfcfc2" / "modeling"
    return _inspect_dataset_root(dataset_root)


def _load_legacy_dataset(path: Path) -> dict[str, object]:
    try:
        dataset = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read legacy dataset {path}: {exc}") from exc
    if not isinstance(dataset, dict) or not isinstance(dataset.get("samples"), list):
        raise ValueError(f"legacy dataset {path} does not contain a samples list")
    return dataset


def _legacy_payload_path(dataset_path: Path, value: object, field: str) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError(f"legacy record has no {field} path")
    path = Path(value)
    if not path.is_absolute():
        path = dataset_path.parent / path
    path = path.resolve()
    if not path.is_file():
        raise ValueError(f"legacy {field} payload does not exist: {path}")
    return path


def _record_signature(record: dict[str, object]) -> str:
    ignored = {"batch", "sample_id", "provenance", "node_features", "capacitor_edges"}
    stable = {key: value for key, value in record.items() if key not in ignored}
    return json.dumps(stable, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _group_records(rows: object, field: str) -> dict[str, list[dict[str, object]]]:
    grouped: dict[str, list[dict[str, object]]] = {}
    if rows is None:
        return grouped
    if not isinstance(rows, list):
        raise ValueError(f"legacy {field} must be a list")
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("sample_id"), str):
            raise ValueError(f"legacy {field} row has no sample_id")
        grouped.setdefault(row["sample_id"], []).append(row)
    return grouped


def _write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def migrate_legacy(source: Path, step300_source: Path, destination: Path) -> InspectionReport:
    """Materialize the canonical dataset from protected legacy sources."""

    source = source.resolve()
    step300_source = step300_source.resolve()
    destination = destination.resolve()
    legacy = _load_legacy_dataset(source)
    step300 = _load_legacy_dataset(step300_source)
    samples = legacy["samples"]
    assert isinstance(samples, list)

    node_features = _group_records(legacy.get("node_features"), "node_features")
    capacitor_edges = _group_records(legacy.get("capacitor_edges"), "capacitor_edges")
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "samples").mkdir(exist_ok=True)
    (destination / "splits").mkdir(exist_ok=True)

    canonical_records: list[dict[str, object]] = []
    signature_to_ids: dict[str, list[str]] = {}
    checksums: list[tuple[str, str]] = []
    for position, raw_record in enumerate(samples, start=1):
        if not isinstance(raw_record, dict):
            raise ValueError(f"legacy sample {position} is not an object")
        legacy_id = raw_record.get("sample_id")
        if not isinstance(legacy_id, str) or not legacy_id:
            raise ValueError(f"legacy sample {position} has no sample_id")

        sample_id = f"dfcfc2-{position:04d}"
        sample_root = destination / "samples" / sample_id
        sample_root.mkdir(parents=True, exist_ok=True)
        provenance = raw_record.get("provenance")
        if not isinstance(provenance, dict):
            raise ValueError(f"legacy sample {legacy_id} has no provenance object")
        source_pex = _legacy_payload_path(source, provenance.get("raw_pex"), "raw_pex")
        source_state = _legacy_payload_path(source, provenance.get("state_path"), "state_path")
        pex_hash = _sha256(source_pex)
        state_hash = _sha256(source_state)
        if provenance.get("raw_pex_sha256") not in (None, pex_hash):
            raise ValueError(f"legacy sample {legacy_id} raw_pex SHA256 mismatch")
        if provenance.get("state_sha256") not in (None, state_hash):
            raise ValueError(f"legacy sample {legacy_id} state SHA256 mismatch")

        pex_relative = f"samples/{sample_id}/pex.spice"
        state_relative = f"samples/{sample_id}/state.json"
        shutil.copyfile(source_pex, destination / pex_relative)
        shutil.copyfile(source_state, destination / state_relative)
        checksums.extend(((pex_hash, pex_relative), (state_hash, state_relative)))

        record = copy.deepcopy(raw_record)
        record["sample_id"] = sample_id
        record["legacy_sample_id"] = legacy_id
        record["pex"] = pex_relative
        record["state"] = state_relative
        canonical_provenance = copy.deepcopy(provenance)
        canonical_provenance["raw_pex"] = pex_relative
        canonical_provenance["raw_pex_sha256"] = pex_hash
        canonical_provenance["state_path"] = state_relative
        canonical_provenance["state_sha256"] = state_hash
        record["provenance"] = canonical_provenance

        embedded_nodes = raw_record.get("node_features", node_features.get(legacy_id, []))
        embedded_edges = raw_record.get("capacitor_edges", capacitor_edges.get(legacy_id, []))
        if not isinstance(embedded_nodes, list) or not isinstance(embedded_edges, list):
            raise ValueError(f"legacy sample {legacy_id} graph features are not lists")
        canonical_nodes = copy.deepcopy(embedded_nodes)
        canonical_edges = copy.deepcopy(embedded_edges)
        for item in canonical_nodes:
            if isinstance(item, dict):
                item["sample_id"] = sample_id
        for item in canonical_edges:
            if isinstance(item, dict):
                item["sample_id"] = sample_id
                if "raw_spice_path_reported" in item:
                    item["raw_spice_path_reported"] = pex_relative
        record["node_features"] = canonical_nodes
        record["capacitor_edges"] = canonical_edges
        canonical_records.append(record)
        signature_to_ids.setdefault(_record_signature(raw_record), []).append(sample_id)

    step_ids: list[str] = []
    step_samples = step300["samples"]
    assert isinstance(step_samples, list)
    for position, raw_record in enumerate(step_samples, start=1):
        if not isinstance(raw_record, dict):
            raise ValueError(f"Step300 sample {position} is not an object")
        matches = signature_to_ids.get(_record_signature(raw_record), [])
        if len(matches) != 1:
            raise ValueError(
                f"Step300 sample {position} maps to {len(matches)} canonical records; expected exactly one"
            )
        step_ids.append(matches[0])
    if len(step_ids) != len(set(step_ids)):
        raise ValueError("Step300 source maps multiple records to one canonical sample")

    samples_jsonl = "".join(
        json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for record in canonical_records
    )
    (destination / "samples.jsonl").write_text(samples_jsonl, encoding="utf-8")
    all_ids = [record["sample_id"] for record in canonical_records]
    (destination / "splits" / "all.txt").write_text(
        "".join(f"{sample_id}\n" for sample_id in all_ids), encoding="utf-8"
    )
    (destination / "splits" / "step300.txt").write_text(
        "".join(f"{sample_id}\n" for sample_id in step_ids), encoding="utf-8"
    )
    (destination / "checksums.sha256").write_text(
        "".join(f"{digest}  {relative}\n" for digest, relative in checksums), encoding="utf-8"
    )
    _write_json(
        destination / "schema.json",
        {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": "Canonical DFCFC2 modeling sample",
            "type": "object",
            "required": ["sample_id", "legacy_sample_id", "pex", "state", "provenance"],
            "properties": {
                "sample_id": {"type": "string", "pattern": "^dfcfc2-[0-9]{4}$"},
                "legacy_sample_id": {"type": "string", "minLength": 1},
                "pex": {"type": "string", "pattern": "^samples/dfcfc2-[0-9]{4}/pex\\.spice$"},
                "state": {"type": "string", "pattern": "^samples/dfcfc2-[0-9]{4}/state\\.json$"},
                "provenance": {"type": "object"},
                "node_features": {"type": "array"},
                "capacitor_edges": {"type": "array"},
            },
            "additionalProperties": True,
        },
    )
    _write_json(
        destination / "summary.json",
        {
            "schema_version": "iot.dfcfc2.modeling.summary.v1",
            "records": len(canonical_records),
            "pex_files": len(canonical_records),
            "state_files": len(canonical_records),
            "step300_records": len(step_ids),
            "node_feature_records": sum(len(record["node_features"]) for record in canonical_records),
            "capacitor_edge_records": sum(
                len(record["capacitor_edges"]) for record in canonical_records
            ),
        },
    )
    return _inspect_dataset_root(destination)


def export_dfcfc2(root: Path, output: Path, format: str) -> Path:
    """Export a derived representation of the canonical dataset."""

    if format.lower() != "csv":
        raise ValueError(f"unsupported export format: {format}")
    dataset_root = root.resolve() / "data" / "dfcfc2" / "modeling"
    records, failures = _read_jsonl(dataset_root / "samples.jsonl")
    if failures:
        raise ValueError("cannot export invalid samples.jsonl: " + "; ".join(failures))

    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    sample_rows: list[dict[str, object]] = []
    node_rows: list[dict[str, object]] = []
    edge_rows: list[dict[str, object]] = []
    for record in records:
        sample_rows.append(
            {
                key: value
                for key, value in record.items()
                if key not in {"node_features", "capacitor_edges"}
            }
        )
        nodes = record.get("node_features", [])
        edges = record.get("capacitor_edges", [])
        if not isinstance(nodes, list) or not all(isinstance(row, dict) for row in nodes):
            raise ValueError(f"sample {record.get('sample_id')} has invalid node_features")
        if not isinstance(edges, list) or not all(isinstance(row, dict) for row in edges):
            raise ValueError(f"sample {record.get('sample_id')} has invalid capacitor_edges")
        node_rows.extend(nodes)
        edge_rows.extend(edges)

    _write_csv(output / "samples.csv", sample_rows, ("sample_id", "legacy_sample_id", "pex", "state"))
    _write_csv(output / "node_features.csv", node_rows, ("sample_id",))
    _write_csv(output / "capacitor_edges.csv", edge_rows, ("sample_id",))
    return output


def _write_csv(path: Path, rows: list[dict[str, object]], leading_fields: tuple[str, ...]) -> None:
    all_fields = set().union(*(row.keys() for row in rows)) if rows else set()
    fieldnames = [field for field in leading_fields if field in all_fields]
    fieldnames.extend(sorted(all_fields - set(fieldnames)))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _csv_value(value) for key, value in row.items()})


def _csv_value(value: object) -> object:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if value is None:
        return ""
    return value


def _print_report(report: InspectionReport) -> None:
    print(
        f"records={report.record_count} pex={report.pex_count} "
        f"states={report.state_count} step300={report.step300_count} "
        f"checksum_failures={len(report.checksum_failures)}"
    )
    for failure in report.checksum_failures:
        print(f"checksum_failure={failure}")


def _workspace_root() -> Path:
    return Path(__file__).resolve().parents[3]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect-dfcfc2", help="inspect canonical DFCFC2 data")
    inspect_parser.add_argument("--root", type=Path, default=_workspace_root())

    export_parser = subparsers.add_parser("export-dfcfc2", help="export derived DFCFC2 tables")
    export_parser.add_argument("--root", type=Path, default=_workspace_root())
    export_parser.add_argument("--format", required=True)
    export_parser.add_argument("--output", type=Path, required=True)

    migrate_parser = subparsers.add_parser("migrate-legacy", help="migrate protected legacy data")
    migrate_parser.add_argument("--source", type=Path, required=True)
    migrate_parser.add_argument("--step300-source", type=Path, required=True)
    migrate_parser.add_argument("--destination", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.command == "inspect-dfcfc2":
        report = inspect_dfcfc2(args.root)
        _print_report(report)
        return 0 if report.ok else 1
    if args.command == "export-dfcfc2":
        result = export_dfcfc2(args.root, args.output, args.format)
        print(result)
        return 0
    report = migrate_legacy(args.source, args.step300_source, args.destination)
    _print_report(report)
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
