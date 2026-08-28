#!/usr/bin/env python3
"""Summarize source MOS instances touched by a problematic Magic .ext domain."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Map Magic .ext domain-touching devices back to source instances.")
    parser.add_argument("--domain-membership", type=Path, required=True)
    parser.add_argument("--extracted-device-mapping", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=20)
    return parser.parse_args()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_line_to_source_instance(mapping: dict[str, Any]) -> dict[int, dict[str, Any]]:
    by_line: dict[int, dict[str, Any]] = {}
    for instance in mapping.get("instances", []):
        for device in instance.get("extracted_devices", []):
            line_number = int(device.get("line_number", 0) or 0)
            if not line_number:
                continue
            by_line[line_number] = {
                "source_instance": instance.get("source_instance", ""),
                "source_model": instance.get("source_model", ""),
                "source_terminals": instance.get("source_terminals", []),
                "layout_box": instance.get("layout_box"),
                "extracted_device": device,
            }
    return by_line


def summarize_domain_offenders(
    domain_membership: dict[str, Any],
    extracted_device_mapping: dict[str, Any],
    limit: int = 20,
) -> dict[str, Any]:
    by_line = build_line_to_source_instance(extracted_device_mapping)
    grouped: dict[str, dict[str, Any]] = {}
    unmapped: list[dict[str, Any]] = []
    mapped_touch_count = 0
    gate_touch_mapped = False

    for touch in domain_membership.get("touching_devices", []):
        line_number = int(touch.get("line_number", 0) or 0)
        roles = [str(role) for role in touch.get("terminal_roles", [])]
        source = by_line.get(line_number)
        if not source:
            unmapped.append(touch)
            continue
        mapped_touch_count += 1
        if "G" in roles:
            gate_touch_mapped = True
        source_name = str(source.get("source_instance", ""))
        entry = grouped.setdefault(
            source_name,
            {
                "source_instance": source_name,
                "source_model": source.get("source_model", ""),
                "source_terminals": source.get("source_terminals", []),
                "layout_box": source.get("layout_box"),
                "touching_device_count": 0,
                "terminal_role_counts": Counter(),
                "touching_ext_lines": [],
            },
        )
        entry["touching_device_count"] += 1
        entry["touching_ext_lines"].append(line_number)
        entry["terminal_role_counts"].update(roles)

    offenders: list[dict[str, Any]] = []
    for entry in grouped.values():
        role_counts = dict(sorted(entry["terminal_role_counts"].items()))
        offenders.append(
            {
                **entry,
                "terminal_role_counts": role_counts,
                "touching_ext_lines": sorted(entry["touching_ext_lines"]),
            }
        )
    offenders.sort(
        key=lambda item: (
            -int(item["touching_device_count"]),
            -sum(int(count) for count in item["terminal_role_counts"].values()),
            str(item["source_instance"]),
        )
    )

    issue_codes: list[str] = []
    if mapped_touch_count:
        issue_codes.append("domain_offenders_mapped_to_source_instances")
    if gate_touch_mapped:
        issue_codes.append("domain_gate_touch_mapped_to_source_instances")
    if unmapped:
        issue_codes.append("domain_touch_has_unmapped_extracted_devices")
    if not issue_codes:
        issue_codes.append("domain_offenders_not_mapped")

    return {
        "schema_version": "magic_ext_domain_offenders.v1",
        "status": "fail" if mapped_touch_count or unmapped else "pass",
        "domain_net": domain_membership.get("domain_net", ""),
        "issue_codes": issue_codes,
        "touching_device_count": len(domain_membership.get("touching_devices", [])),
        "mapped_touching_device_count": mapped_touch_count,
        "unmapped_touching_device_count": len(unmapped),
        "top_source_instance_offenders": offenders[:limit],
        "unmapped_touching_devices": unmapped[:limit],
    }


def main() -> int:
    args = parse_args()
    report = summarize_domain_offenders(
        read_json(args.domain_membership),
        read_json(args.extracted_device_mapping),
        limit=args.limit,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes'])}")
    print(f"mapped_touching_device_count={report['mapped_touching_device_count']}")
    print(f"unmapped_touching_device_count={report['unmapped_touching_device_count']}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
