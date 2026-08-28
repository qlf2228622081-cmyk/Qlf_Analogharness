#!/usr/bin/env python3
"""Summarize minimal Magic/Sky130A power-ground semantic experiments."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


EQUIV_RE = re.compile(r'^equiv\s+"([^"]+)"\s+"([^"]+)"')
SUBSTRATE_RE = re.compile(r'^substrate\s+"([^"]+)"')
SHORT_RE = re.compile(r'Ports\s+"([^"]+)"\s+and\s+"([^"]+)"\s+are electrically shorted', re.IGNORECASE)


def find_first(path: Path, pattern: str) -> Path | None:
    matches = sorted(path.glob(pattern))
    return matches[0] if matches else None


def parse_ext(path: Path | None, vdd: str, vss: str) -> dict[str, Any]:
    equiv_pairs: list[dict[str, str]] = []
    substrate_nets: list[str] = []
    if path is None or not path.exists():
        return {"path": str(path or ""), "exists": False, "equiv_pairs": equiv_pairs, "substrate_nets": substrate_nets}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        equiv_match = EQUIV_RE.match(line.strip())
        if equiv_match:
            net_a, net_b = equiv_match.groups()
            equiv_pairs.append({"net_a": net_a, "net_b": net_b})
        substrate_match = SUBSTRATE_RE.match(line.strip())
        if substrate_match:
            substrate_nets.append(substrate_match.group(1))
    return {
        "path": str(path),
        "exists": True,
        "equiv_pairs": equiv_pairs,
        "substrate_nets": sorted(set(substrate_nets)),
        "has_vdd_vss_equiv": any({pair["net_a"].lower(), pair["net_b"].lower()} == {vdd.lower(), vss.lower()} for pair in equiv_pairs),
    }


def parse_log(path: Path | None, vdd: str, vss: str) -> dict[str, Any]:
    warnings: list[dict[str, str]] = []
    if path is None or not path.exists():
        return {"path": str(path or ""), "exists": False, "short_warnings": warnings}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = SHORT_RE.search(line)
        if match:
            net_a, net_b = match.groups()
            warnings.append({"net_a": net_a, "net_b": net_b})
    return {
        "path": str(path),
        "exists": True,
        "short_warnings": warnings,
        "has_vdd_vss_short_warning": any({item["net_a"].lower(), item["net_b"].lower()} == {vdd.lower(), vss.lower()} for item in warnings),
    }


def summarize_case(name: str, case_dir: Path, vdd: str = "vdda", vss: str = "gnda", expected_fail: bool = False) -> dict[str, Any]:
    ext = parse_ext(find_first(case_dir, "*.ext"), vdd, vss)
    log = parse_log(case_dir / "magic_create_extract.log", vdd, vss)
    has_equiv = bool(ext.get("has_vdd_vss_equiv"))
    has_short_warning = bool(log.get("has_vdd_vss_short_warning"))
    reproduced_expected_failure = expected_fail and (has_equiv or has_short_warning)
    return {
        "variant": name,
        "case_dir": str(case_dir),
        "expected_fail": expected_fail,
        "reproduced_expected_failure": reproduced_expected_failure,
        "status": "pass" if reproduced_expected_failure else ("fail" if has_equiv or has_short_warning else "pass"),
        "has_vdd_vss_equiv": has_equiv,
        "has_vdd_vss_short_warning": has_short_warning,
        "substrate_nets": ext.get("substrate_nets", []),
        "ext": ext,
        "log": log,
        "spice": str(find_first(case_dir, "*.spice") or ""),
        "gds": str(find_first(case_dir, "*.gds") or ""),
    }


def summarize_cases(cases: list[tuple[str, Path] | tuple[str, Path, bool]], vdd: str = "vdda", vss: str = "gnda") -> dict[str, Any]:
    normalized_cases = [
        (case[0], case[1], bool(case[2]) if len(case) > 2 else False)
        for case in cases
    ]
    case_summaries = [summarize_case(name, path, vdd, vss, expected_fail) for name, path, expected_fail in normalized_cases]
    issue_codes: list[str] = []
    unexpected_cases = [case for case in case_summaries if not case["expected_fail"]]
    expected_fail_cases = [case for case in case_summaries if case["expected_fail"]]
    if any(case["has_vdd_vss_equiv"] for case in unexpected_cases):
        issue_codes.append("minimal_case_vdd_vss_equiv")
    if any(case["has_vdd_vss_short_warning"] for case in unexpected_cases):
        issue_codes.append("minimal_case_magic_short_warning")
    if any(case["reproduced_expected_failure"] for case in expected_fail_cases):
        issue_codes.append("expected_fail_control_reproduced_vdd_vss_equiv")
    if case_summaries and not issue_codes:
        issue_codes.append("minimal_power_ground_semantics_clean")
    return {
        "schema_version": "minimal_power_semantics_summary.v1",
        "status": "fail" if any(case["status"] == "fail" for case in case_summaries) else "pass",
        "issue_codes": issue_codes,
        "inputs": {"vdd": vdd, "vss": vss},
        "cases": case_summaries,
    }


def parse_case_arg(text: str) -> tuple[str, Path, bool]:
    expected_fail = False
    if text.startswith("xfail:"):
        expected_fail = True
        text = text.removeprefix("xfail:")
    if "=" not in text:
        path = Path(text)
        return path.name, path, expected_fail
    name, path = text.split("=", 1)
    return name, Path(path), expected_fail


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize minimal Magic/Sky130A power-ground semantics experiments.")
    parser.add_argument("--case", action="append", required=True, help="Case as name=path or path. Prefix with xfail: for expected-fail controls.")
    parser.add_argument("--vdd", default="vdda")
    parser.add_argument("--vss", default="gnda")
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = summarize_cases([parse_case_arg(item) for item in args.case], args.vdd, args.vss)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
