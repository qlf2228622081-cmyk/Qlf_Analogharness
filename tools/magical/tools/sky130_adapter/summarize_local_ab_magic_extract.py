#!/usr/bin/env python3
"""Summarize local A/B Magic extraction results."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from diagnose_lvs_decomposition import parse_magic_ext_evidence


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize local A/B Magic extraction run.")
    parser.add_argument("--run-summary", type=Path, required=True)
    parser.add_argument("--vdd", required=True)
    parser.add_argument("--vss", required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def normalize(net: str) -> str:
    return str(net).strip().lower()


def summarize_case(case: dict[str, Any], vdd: str, vss: str) -> dict[str, Any]:
    log_path = Path(case.get("magic_log", ""))
    ext_path = Path(case.get("magic_ext", ""))
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    substrate_nets: list[str] = []
    equiv_pairs: list[dict[str, str]] = []
    if ext_path.exists():
        substrate_nets, equiv_pairs = parse_magic_ext_evidence(ext_path)
    vdd_l = normalize(vdd)
    vss_l = normalize(vss)
    equiv_sets = {
        frozenset((normalize(pair.get("net_a", "")), normalize(pair.get("net_b", ""))))
        for pair in equiv_pairs
    }
    return {
        "variant": case.get("variant", ""),
        "magic_log": str(log_path),
        "magic_ext": str(ext_path),
        "unknown_layer_import_error": "Unknown layer/datatype" in log_text,
        "log_has_vdd_vss_short": f'Ports "{vdd}" and "{vss}" are electrically shorted' in log_text
        or f'Ports "{vss}" and "{vdd}" are electrically shorted' in log_text,
        "magic_substrate_nets": substrate_nets,
        "magic_equiv_pairs": equiv_pairs,
        "ext_substrate_on_vdd": vdd_l in {normalize(item) for item in substrate_nets},
        "ext_substrate_on_vss": vss_l in {normalize(item) for item in substrate_nets},
        "ext_has_vdd_vss_equiv": frozenset((vdd_l, vss_l)) in equiv_sets,
    }


def summarize_run(run_summary: Path, vdd: str, vss: str) -> dict[str, Any]:
    data = json.loads(run_summary.read_text(encoding="utf-8"))
    cases = [summarize_case(case, vdd, vss) for case in data.get("cases", [])]
    issue_codes: list[str] = []
    if cases and all(case.get("log_has_vdd_vss_short") for case in cases):
        issue_codes.append("vdda_gnda_short_persists_in_all_cases")
    if any(case.get("unknown_layer_import_error") for case in cases):
        issue_codes.append("unknown_layer_import_error_in_some_cases")
    clean_cases = [case for case in cases if not case.get("unknown_layer_import_error")]
    if clean_cases and all(case.get("log_has_vdd_vss_short") for case in clean_cases):
        issue_codes.append("vdda_gnda_short_persists_in_clean_cases")
    return {
        "schema_version": "local_ab_magic_extract_summary.v1",
        "status": "fail" if issue_codes else "pass",
        "issue_codes": issue_codes,
        "inputs": {
            "run_summary": str(run_summary),
            "vdd": vdd,
            "vss": vss,
        },
        "cases": cases,
    }


def main() -> int:
    args = parse_args()
    report = summarize_run(args.run_summary, args.vdd, args.vss)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
