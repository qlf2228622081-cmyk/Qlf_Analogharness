#!/usr/bin/env python3
"""Fail-closed acceptance audit for one PCS Sky130 physical result."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


EXPECTED_PROFILE = "pcs_pex_8_3_637"
EXPECTED_MAGIC_VERSION = "8.3.637"


def _summary_fields(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    fields: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[0] not in {"Field", "---"}:
            fields[cells[0]] = cells[1]
    return fields


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def inspect_physical_acceptance(
    layout_dir: Path,
    *,
    expected_raw_pex_sha256: str | None = None,
) -> dict[str, Any]:
    """Inspect one layout directory without changing its evidence.

    An expected raw-PEX hash is an equality gate only for a caller that has
    already established identical extraction inputs. Without it, the hash is
    recorded solely as candidate provenance.
    """

    layout_dir = layout_dir.resolve()
    failures: list[str] = []
    summary = _summary_fields(layout_dir / "summary.md")
    if not summary:
        failures.append("missing_layout_summary")

    try:
        drc_count = int(summary.get("DRC_COUNT", ""))
    except ValueError:
        drc_count = None
    if drc_count is None:
        failures.append("missing_drc_result")
    elif drc_count != 0:
        failures.append("drc_not_zero")

    lvs_value = summary.get("CONNECTIVITY_LVS_MATCH", "").strip().lower()
    if not lvs_value:
        failures.append("missing_connectivity_lvs_result")
    elif lvs_value != "yes":
        failures.append("connectivity_lvs_not_matched")

    contract_path = layout_dir / "magic_pex_runtime_contract.json"
    contract = _load_json(contract_path)
    contract_checks = contract.get("checks", {}) if contract else {}
    required_contract_checks = {
        "image_id",
        "magic_version",
        "container_magicrc",
        "magicrc_sha256",
    }
    contract_matches = bool(contract) and (
        contract.get("status") == "pass"
        and contract.get("profile") == EXPECTED_PROFILE
        and contract.get("actual_magic_version") == EXPECTED_MAGIC_VERSION
        and contract.get("expected_magic_version") in {None, EXPECTED_MAGIC_VERSION}
        and bool(contract.get("actual_image_id"))
        and contract.get("actual_image_id") == contract.get("expected_image_id")
        and bool(contract.get("actual_magicrc_sha256"))
        and contract.get("actual_magicrc_sha256")
        == contract.get("expected_magicrc_sha256")
        and isinstance(contract_checks, dict)
        and required_contract_checks.issubset(contract_checks)
        and all(contract_checks[name] == "pass" for name in required_contract_checks)
    )
    if not contract:
        failures.append("missing_magic_pex_runtime_contract")
    elif not contract_matches:
        failures.append("magic_pex_runtime_contract_not_matched")

    raw_paths = sorted(layout_dir.glob("*_extracted.raw.spice"))
    raw_pex: Path | None = raw_paths[0] if len(raw_paths) == 1 else None
    if not raw_paths:
        failures.append("missing_raw_pex")
    elif len(raw_paths) != 1:
        failures.append("multiple_raw_pex")
    elif raw_pex is not None and raw_pex.stat().st_size == 0:
        failures.append("raw_pex_empty")

    raw_sha256: str | None = None
    raw_bytes: int | None = None
    if raw_pex is not None:
        raw_bytes = raw_pex.stat().st_size
        raw_sha256 = hashlib.sha256(raw_pex.read_bytes()).hexdigest()
        if expected_raw_pex_sha256 is not None and raw_sha256 != expected_raw_pex_sha256:
            failures.append("raw_pex_sha256_mismatch")

    return {
        "schema_version": "pcs_physical_acceptance.v1",
        "status": "fail" if failures else "pass",
        "layout_dir": str(layout_dir),
        "drc_count": drc_count,
        "connectivity_lvs_match": lvs_value == "yes",
        "magic_profile": contract.get("profile"),
        "magic_version": contract.get("actual_magic_version"),
        "magic_image_id": contract.get("actual_image_id"),
        "magicrc_sha256": contract.get("actual_magicrc_sha256"),
        "raw_pex_path": str(raw_pex) if raw_pex is not None else None,
        "raw_pex_bytes": raw_bytes,
        "raw_pex_sha256": raw_sha256,
        "expected_raw_pex_sha256": expected_raw_pex_sha256,
        "raw_pex_hash_role": (
            "deterministic_reextract_gate"
            if expected_raw_pex_sha256 is not None
            else "provenance"
        ),
        "failures": failures,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout-dir", required=True, type=Path)
    parser.add_argument("--expected-raw-pex-sha256")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    report = inspect_physical_acceptance(
        args.layout_dir,
        expected_raw_pex_sha256=args.expected_raw_pex_sha256,
    )
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
