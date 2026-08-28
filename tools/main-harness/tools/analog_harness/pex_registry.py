"""Build a read-only registry of stable candidate-local MOS-only PEX labels."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable


SCHEMA_VERSION = "stable_pex_registry.v1"


def build_stable_pex_registry(
    roots: Iterable[Path],
    baseline_family: str,
    repo_root: Path,
) -> dict[str, Any]:
    """Classify candidate states under *roots* without changing their evidence."""
    if not baseline_family.strip():
        raise ValueError("baseline_family must be explicit and non-empty")
    resolved_repo_root = repo_root.resolve()
    resolved_roots = sorted({root.resolve() for root in roots}, key=str)
    states = sorted(
        {
            state.resolve()
            for root in resolved_roots
            for state in _state_paths(root)
        },
        key=str,
    )
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for state_path in states:
        record, reasons = _classify_candidate(state_path, baseline_family.strip(), resolved_repo_root)
        if reasons:
            rejected.append({**record, "reasons": reasons})
        else:
            accepted.append(record)
    return {
        "schema_version": SCHEMA_VERSION,
        "baseline_family": baseline_family.strip(),
        "scan_roots": [_relative_path(root, resolved_repo_root) for root in resolved_roots],
        "accepted": accepted,
        "rejected": rejected,
        "counts": {"accepted": len(accepted), "rejected": len(rejected), "scanned": len(states)},
    }


def write_stable_pex_registry(registry: dict[str, Any], output: Path) -> None:
    """Write one deterministic manifest after classification is complete."""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _state_paths(root: Path) -> list[Path]:
    if root.is_file() and root.name == "state.json":
        return [root]
    return list(root.glob("**/state.json")) if root.is_dir() else []


def _classify_candidate(
    state_path: Path,
    baseline_family: str,
    repo_root: Path,
) -> tuple[dict[str, Any], list[str]]:
    candidate_dir = state_path.parent.resolve()
    state = _load_state(state_path)
    record: dict[str, Any] = {
        "baseline_family": baseline_family,
        "state_path": _relative_path(state_path, repo_root),
        "candidate_dir": _relative_path(candidate_dir, repo_root),
        "candidate_id": str(state.get("candidate_id", candidate_dir.name)),
        "design_id": str(state.get("design_id", candidate_dir.parent.name)),
        "closure_level": str(state.get("closure_level", "L0_candidate_generated")),
        "verification_scope": str(state.get("verification_scope", "")),
        "values": dict(sorted(dict(state.get("values", {})).items())),
    }
    reasons: list[str] = []
    if not record["verification_scope"].startswith("mos_only"):
        reasons.append("non_mos_only_scope")

    layout_dir = candidate_dir / "layout"
    summary_path = layout_dir / "summary.md"
    summary = _summary_fields(summary_path)
    if not summary:
        reasons.append("missing_layout_summary")
    else:
        drc_count = _drc_count(summary, layout_dir)
        if drc_count is None:
            reasons.append("missing_drc_result")
        elif drc_count != 0:
            reasons.append("drc_not_zero")
        else:
            record["drc_count"] = drc_count
        lvs_match = _connectivity_lvs_match(summary, layout_dir)
        if lvs_match is None:
            reasons.append("missing_connectivity_lvs_result")
        elif not lvs_match:
            reasons.append("connectivity_lvs_not_matched")
        else:
            record["connectivity_lvs_match"] = True
        pex_caps, total_cap_ff = _pex_values(summary, layout_dir)
        try:
            pex_caps = int(pex_caps or 0)
        except (TypeError, ValueError):
            pex_caps = 0
        if pex_caps <= 0:
            reasons.append("missing_pex_caps")
        else:
            record["pex_caps"] = pex_caps
        if total_cap_ff is not None:
            record["pex_total_cap_ff"] = total_cap_ff

    raw_pex_paths = sorted(layout_dir.glob("*_extracted.raw.spice")) if layout_dir.is_dir() else []
    if len(raw_pex_paths) != 1:
        reasons.append("missing_raw_pex")
    else:
        raw_pex = raw_pex_paths[0]
        record["raw_pex_path"] = _relative_path(raw_pex, repo_root)
        record["raw_pex_sha256"] = _sha256(raw_pex)

    source_netlist = _candidate_source_netlist(candidate_dir)
    if source_netlist is None:
        reasons.append("missing_source_netlist")
    else:
        record["source_netlist_path"] = _relative_path(source_netlist, repo_root)
        record["source_netlist_sha256"] = _sha256(source_netlist)
    return record, reasons


def _load_state(state_path: Path) -> dict[str, Any]:
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _summary_fields(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    fields: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 2 or cells[0] in {"Field", "---"} or set(cells[0]) == {"-"}:
            continue
        fields[cells[0]] = cells[1]
    return fields


def _candidate_source_netlist(candidate_dir: Path) -> Path | None:
    case_dir = candidate_dir / "case"
    if not case_dir.is_dir():
        return None
    mos_only = sorted(case_dir.glob("*_cand_*.layout_mos_only.sp"))
    if len(mos_only) == 1:
        return mos_only[0]
    candidates = sorted(case_dir.glob("*_cand_*.sp"))
    return candidates[0] if len(candidates) == 1 else None


def _parse_cap_ff(value: str) -> float | None:
    token = value.strip().split(maxsplit=1)[0] if value.strip() else ""
    try:
        return float(token)
    except ValueError:
        return None


def _drc_count(summary: dict[str, str], layout_dir: Path) -> int | None:
    raw = summary.get("DRC_COUNT")
    if raw is not None:
        try:
            return int(raw)
        except ValueError:
            return None
    log = layout_dir / "magic_drc.log"
    if not log.is_file():
        return None
    match = re.search(
        r"Total DRC errors found:\s*(\d+)",
        log.read_text(encoding="utf-8", errors="replace"),
    )
    return int(match.group(1)) if match else None


def _connectivity_lvs_match(
    summary: dict[str, str], layout_dir: Path
) -> bool | None:
    raw = summary.get("CONNECTIVITY_LVS_MATCH")
    if raw is not None:
        return raw.lower() == "yes"
    report = layout_dir / "lvs_result_summary.md"
    if not report.is_file():
        return None
    match = re.search(
        r"Circuits match uniquely:\s*(yes|no)",
        report.read_text(encoding="utf-8", errors="replace"),
        flags=re.IGNORECASE,
    )
    return match.group(1).lower() == "yes" if match else None


def _pex_values(
    summary: dict[str, str], layout_dir: Path
) -> tuple[str | int | None, float | None]:
    caps: str | int | None = summary.get("PEX_CAPS")
    total = _parse_cap_ff(summary.get("PEX_TOTAL_CAP_FF", ""))
    report = layout_dir / "pex_summary.md"
    if report.is_file() and (caps is None or total is None):
        text = report.read_text(encoding="utf-8", errors="replace")
        if caps is None:
            match = re.search(r"Parasitic capacitor count:\s*(\d+)", text)
            if match:
                caps = int(match.group(1))
        if total is None:
            match = re.search(
                r"Total listed capacitance:\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*fF",
                text,
            )
            if match:
                total = float(match.group(1))
    return caps, total


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _relative_path(path: Path, repo_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root))
    except ValueError:
        return str(path.resolve())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", action="append", required=True, type=Path, help="root containing candidate state.json files")
    parser.add_argument("--baseline-family", required=True, help="explicit comparable extraction family")
    parser.add_argument("--output", required=True, type=Path, help="registry manifest path")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd(), help="path base for manifest artifacts")
    args = parser.parse_args(argv)
    registry = build_stable_pex_registry(args.root, args.baseline_family, args.repo_root)
    write_stable_pex_registry(registry, args.output)
    print(json.dumps(registry["counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
