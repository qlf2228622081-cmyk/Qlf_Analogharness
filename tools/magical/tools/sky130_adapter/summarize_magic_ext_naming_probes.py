#!/usr/bin/env python3
"""Summarize Magic .ext naming probes for power/ground equivalence."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


EQUIV_RE = re.compile(r'^equiv\s+"([^"]+)"\s+"([^"]+)"')
SUBSTRATE_RE = re.compile(r'^substrate\s+"([^"]+)"')
PORT_RE = re.compile(r'^port\s+"([^"]+)"')


def normalize(net: str) -> str:
    return str(net).strip().lower()


def find_ext(case_dir: Path) -> Path | None:
    matches = sorted(case_dir.glob("*.ext"))
    return matches[0] if matches else None


def parse_ext(path: Path | None, vdd: str, vss: str) -> dict[str, Any]:
    equiv_pairs: list[dict[str, str]] = []
    substrate_nets: list[str] = []
    ports: list[str] = []
    if path is None or not path.exists():
        return {
            "path": str(path or ""),
            "exists": False,
            "ports": ports,
            "substrate_nets": substrate_nets,
            "equiv_pairs": equiv_pairs,
            "has_vdd_vss_equiv": False,
        }
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        port_match = PORT_RE.match(stripped)
        if port_match:
            ports.append(port_match.group(1))
        substrate_match = SUBSTRATE_RE.match(stripped)
        if substrate_match:
            substrate_nets.append(substrate_match.group(1))
        equiv_match = EQUIV_RE.match(stripped)
        if equiv_match:
            net_a, net_b = equiv_match.groups()
            equiv_pairs.append({"net_a": net_a, "net_b": net_b})
    target_pair = {normalize(vdd), normalize(vss)}
    return {
        "path": str(path),
        "exists": True,
        "ports": ports,
        "substrate_nets": sorted(set(substrate_nets)),
        "equiv_pairs": equiv_pairs,
        "has_vdd_vss_equiv": any({normalize(pair["net_a"]), normalize(pair["net_b"])} == target_pair for pair in equiv_pairs),
    }


def summarize_probes(cases: dict[str, Path], vdd: str, vss: str) -> dict[str, Any]:
    case_reports = {name: parse_ext(find_ext(path), vdd, vss) for name, path in cases.items()}
    issue_codes: list[str] = []
    no_pin = case_reports.get("no_pin", {})
    label_only = case_reports.get("label_only", {})
    if (
        no_pin.get("exists")
        and label_only.get("exists")
        and not no_pin.get("has_vdd_vss_equiv")
        and label_only.get("has_vdd_vss_equiv")
    ):
        issue_codes.append("label_only_reveals_anonymous_vdd_vss_equiv")
    if not issue_codes:
        issue_codes.append("magic_ext_naming_probe_no_transition")
    return {
        "schema_version": "magic_ext_naming_probe_summary.v1",
        "status": "fail" if issue_codes != ["magic_ext_naming_probe_no_transition"] else "pass",
        "issue_codes": issue_codes,
        "inputs": {"vdd": vdd, "vss": vss, "cases": {name: str(path) for name, path in cases.items()}},
        "cases": case_reports,
        "interpretation": build_interpretation(issue_codes),
    }


def build_interpretation(issue_codes: list[str]) -> list[str]:
    notes: list[str] = []
    if "label_only_reveals_anonymous_vdd_vss_equiv" in issue_codes:
        notes.append(
            "No-pin extraction leaves the substrate/electrical domain anonymous, while label-only extraction names the same domain and reveals VDD/VSS equivalence; labels expose an existing domain collapse rather than requiring pin-purpose geometry."
        )
    return notes


def parse_case_arg(text: str) -> tuple[str, Path]:
    if "=" not in text:
        path = Path(text)
        return path.name, path
    name, path = text.split("=", 1)
    return name, Path(path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize Magic .ext naming probes.")
    parser.add_argument("--case", action="append", required=True, help="Case as name=path. Use names no_pin and label_only for transition detection.")
    parser.add_argument("--vdd", default="vdda")
    parser.add_argument("--vss", default="gnda")
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = summarize_probes(dict(parse_case_arg(item) for item in args.case), args.vdd, args.vss)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes'])}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
