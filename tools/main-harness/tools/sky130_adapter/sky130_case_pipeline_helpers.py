#!/usr/bin/env python3
"""Small helpers for the generic Sky130 case pipeline."""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PowerNetCheck:
    vdd_present: bool
    vss_present: bool
    missing: list[str]


LAYOUT_PATH_KEYS = ("techfile", "simple_tech_file", "lef")


def _repo_relative_path(target: Path, repo_root: Path, base_dir: Path) -> str:
    return os.path.relpath(target, base_dir)


def normalize_config_layout_paths(config: Path, repo_root: Path) -> bool:
    data = json.loads(config.read_text(encoding="utf-8"))
    changed = False
    config_dir = config.resolve().parent
    repo_root = repo_root.resolve()
    examples_sky130 = repo_root / "examples" / "sky130PDK"
    replacements = {
        "techfile": examples_sky130 / "sky130.techfile",
        "simple_tech_file": examples_sky130 / "sky130.techfile.simple",
        "lef": examples_sky130 / "sky130.lef",
    }

    for key in LAYOUT_PATH_KEYS:
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            continue

        candidate = Path(value)
        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (config_dir / candidate).resolve()
            if not resolved.exists():
                repo_candidate = (repo_root / candidate).resolve()
                if repo_candidate.exists():
                    resolved = repo_candidate

        replacement = replacements[key]
        if not resolved.exists() and "sky130PDK" in candidate.parts and candidate.name == replacement.name:
            resolved = replacement.resolve()
        if resolved == replacement.resolve():
            normalized = _repo_relative_path(replacement, repo_root, config_dir)
            if value != normalized:
                data[key] = normalized
                changed = True

    if changed:
        config.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")
    return changed


def check_power_nets(config: Path, vdd: str, vss: str) -> PowerNetCheck:
    data = json.loads(config.read_text(encoding="utf-8"))
    vdd_names = data.get("vddNetNames", [])
    vss_names = data.get("vssNetNames", [])
    if not isinstance(vdd_names, list) or not isinstance(vss_names, list):
        raise ValueError("vddNetNames and vssNetNames must be JSON arrays")

    vdd_present = vdd in vdd_names
    vss_present = vss in vss_names
    missing = []
    if not vdd_present:
        missing.append(vdd)
    if not vss_present:
        missing.append(vss)
    return PowerNetCheck(vdd_present=vdd_present, vss_present=vss_present, missing=missing)


def subckt_ports(subckt_line: str) -> str:
    parts = subckt_line.strip().split()
    if len(parts) <= 2:
        return ""
    return " ".join(parts[2:])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Helpers for generic Sky130 case pipeline shell scripts.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check-power-nets")
    check.add_argument("--config", type=Path, required=True)
    check.add_argument("--vdd", required=True)
    check.add_argument("--vss", required=True)

    normalize = subparsers.add_parser("normalize-config-layout-paths")
    normalize.add_argument("--config", type=Path, required=True)
    normalize.add_argument("--repo-root", type=Path, required=True)

    ports = subparsers.add_parser("subckt-ports")
    ports.add_argument("--line", required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.command == "check-power-nets":
        result = check_power_nets(args.config, args.vdd, args.vss)
        print(f"vdd_present={'yes' if result.vdd_present else 'no'}")
        print(f"vss_present={'yes' if result.vss_present else 'no'}")
        print(f"missing={','.join(result.missing) if result.missing else 'none'}")
        return 0 if not result.missing else 2
    if args.command == "normalize-config-layout-paths":
        changed = normalize_config_layout_paths(args.config, args.repo_root)
        print(f"changed={'yes' if changed else 'no'}")
        return 0
    if args.command == "subckt-ports":
        print(subckt_ports(args.line))
        return 0
    raise AssertionError(args.command)


if __name__ == "__main__":
    raise SystemExit(main())
