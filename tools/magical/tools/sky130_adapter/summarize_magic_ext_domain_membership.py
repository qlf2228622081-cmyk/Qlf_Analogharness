#!/usr/bin/env python3
"""Summarize which Magic .ext device terminals touch a named domain net.

This is a root-cause diagnostic for cases where Magic reports a surprising
power/ground equivalence.  It stays below LVS and reads Magic's `.ext` file
directly, answering one narrow question: did the suspected substrate/domain net
only touch body terminals, or did it also appear on source/gate/drain terminals?
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


DEVICE_RE = re.compile(r"^device\s+msubckt\s+(\S+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\b")
QUOTED_RE = re.compile(r'"([^"]*)"')
SUBSTRATE_RE = re.compile(r'^substrate\s+"([^"]+)"')

# Magic ext2spice records the first four quoted nets in this order for MOS.
MAGIC_EXT_TERMINAL_ORDER = ("S", "G", "B", "D")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize Magic .ext domain membership by MOS terminal role.")
    parser.add_argument("--ext", type=Path, required=True, help="Magic .ext file to inspect.")
    parser.add_argument(
        "--domain-net",
        help="Net/domain to inspect. Defaults to the first substrate net in the .ext file.",
    )
    parser.add_argument("--output", type=Path, required=True, help="JSON report path.")
    return parser.parse_args()


def normalize_net(net: str) -> str:
    return net.strip().lower()


def parse_substrate_nets(lines: list[str]) -> list[str]:
    substrate_nets: list[str] = []
    for line in lines:
        match = SUBSTRATE_RE.match(line.strip())
        if match:
            substrate_nets.append(match.group(1))
    return substrate_nets


def parse_ext_devices(lines: list[str]) -> list[dict[str, Any]]:
    devices: list[dict[str, Any]] = []
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        match = DEVICE_RE.match(line)
        if not match:
            continue
        model, x_text, y_text, x2_text, y2_text = match.groups()
        quoted_nets = QUOTED_RE.findall(line)
        terminal_nets = quoted_nets[: len(MAGIC_EXT_TERMINAL_ORDER)]
        terminal_map = {
            role: terminal_nets[index]
            for index, role in enumerate(MAGIC_EXT_TERMINAL_ORDER)
            if index < len(terminal_nets)
        }
        devices.append(
            {
                "line_number": line_number,
                "model": model,
                "magic_origin": [int(x_text), int(y_text)],
                "magic_other_origin": [int(x2_text), int(y2_text)],
                "terminal_order": list(MAGIC_EXT_TERMINAL_ORDER),
                "terminal_nets": terminal_map,
                "raw_line": line,
            }
        )
    return devices


def summarize_ext_domain(ext_path: Path, domain_net: str | None = None) -> dict[str, Any]:
    lines = ext_path.read_text(encoding="utf-8", errors="replace").splitlines()
    substrate_nets = parse_substrate_nets(lines)
    selected_domain = domain_net or (substrate_nets[0] if substrate_nets else "")
    selected_norm = normalize_net(selected_domain)
    devices = parse_ext_devices(lines)

    role_counts: Counter[str] = Counter()
    touching_devices: list[dict[str, Any]] = []
    models_touching_domain: Counter[str] = Counter()

    for device in devices:
        matching_roles = [
            role
            for role, net in device["terminal_nets"].items()
            if normalize_net(str(net)) == selected_norm
        ]
        if not matching_roles:
            continue
        for role in matching_roles:
            role_counts[role] += 1
        models_touching_domain[device["model"]] += 1
        touching_devices.append(
            {
                "line_number": device["line_number"],
                "model": device["model"],
                "magic_origin": device["magic_origin"],
                "terminal_roles": matching_roles,
                "terminal_nets": device["terminal_nets"],
            }
        )

    non_body_count = sum(role_counts.get(role, 0) for role in ("S", "G", "D"))
    issue_codes: list[str] = []
    if non_body_count:
        issue_codes.append("substrate_domain_touches_non_body_terminals")
    if role_counts.get("G", 0):
        issue_codes.append("substrate_domain_touches_gate_terminals")
    if selected_domain and not issue_codes:
        issue_codes.append("substrate_domain_body_only")
    if not selected_domain:
        issue_codes.append("substrate_domain_missing")

    return {
        "schema_version": 1,
        "status": "pass" if issue_codes == ["substrate_domain_body_only"] else "fail",
        "ext_path": str(ext_path),
        "domain_net": selected_domain,
        "substrate_nets": substrate_nets,
        "device_count": len(devices),
        "devices_touching_domain": len(touching_devices),
        "terminal_role_counts": {role: role_counts.get(role, 0) for role in MAGIC_EXT_TERMINAL_ORDER if role_counts.get(role, 0)},
        "models_touching_domain": dict(sorted(models_touching_domain.items())),
        "issue_codes": issue_codes,
        "touching_devices": touching_devices,
    }


def main() -> int:
    args = parse_args()
    report = summarize_ext_domain(args.ext, args.domain_net)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes'])}")
    print(f"terminal_role_counts={report['terminal_role_counts']}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
