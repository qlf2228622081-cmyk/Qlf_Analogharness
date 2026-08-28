#!/usr/bin/env python3
"""Safely re-extract a recorded MAGICAL routed GDS in a fresh case directory.

This adapter intentionally does not invoke MAGICAL placement/routing.  It
stages immutable route artifacts and delegates remap/DRC/LVS/PEX to the
existing Sky130 shell pipeline's ``--reuse-existing-magical yes`` branch.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
SHELL_PIPELINE = SCRIPT_DIR / "run_sky130_case_pipeline.sh"


@dataclass(frozen=True)
class StagedCase:
    """Private case directory ready for the established reuse pipeline."""

    case_dir: Path
    config: Path
    netlist: Path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _require_file(path: Path, label: str) -> Path:
    if not path.is_file():
        raise ValueError(f"required {label} file not found: {path}")
    return path


def stage_existing_magical_case(
    *,
    source_case_dir: Path,
    source_config: Path,
    out_case_dir: Path,
    top_cell: str,
) -> StagedCase:
    """Copy immutable existing-layout inputs to a previously empty case dir.

    The Sky130 shell flow normalizes JSON paths in place, so the configuration
    is copied before use.  Refusing a nonempty destination prevents accidental
    mixing of two extraction trials.
    """

    source_case_dir = source_case_dir.resolve()
    source_config = _require_file(source_config.resolve(), "source config")
    out_case_dir = out_case_dir.resolve()

    if out_case_dir.exists() and any(out_case_dir.iterdir()):
        raise ValueError(f"refusing nonempty re-extraction case directory: {out_case_dir}")

    route_gds = _require_file(source_case_dir / f"{top_cell}.route.gds", "route GDS")
    iopin = _require_file(source_case_dir / f"{top_cell}.ioPin", "ioPin")
    gr = _require_file(source_case_dir / f"{top_cell}.gr", "GR")
    try:
        source_config_data = json.loads(source_config.read_text(encoding="utf-8"))
        netlist_name = source_config_data["hspice_netlist"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise ValueError(f"source config must contain hspice_netlist: {source_config}") from error
    if not isinstance(netlist_name, str) or Path(netlist_name).name != netlist_name:
        raise ValueError("source config hspice_netlist must be a basename")
    netlist = _require_file(source_case_dir / netlist_name, "MAGICAL netlist")

    out_case_dir.mkdir(parents=True, exist_ok=True)
    staged_route_gds = out_case_dir / route_gds.name
    staged_iopin = out_case_dir / iopin.name
    staged_gr = out_case_dir / gr.name
    staged_netlist = out_case_dir / netlist.name
    staged_config = out_case_dir / source_config.name
    for source, target in (
        (route_gds, staged_route_gds),
        (iopin, staged_iopin),
        (gr, staged_gr),
        (netlist, staged_netlist),
        (source_config, staged_config),
    ):
        shutil.copy2(source, target)

    provenance = {
        "schema_version": 1,
        "top_cell": top_cell,
        "source_case_dir": str(source_case_dir),
        "source_config": str(source_config),
        "source_sha256": {
            "route_gds": sha256_file(route_gds),
            "iopin": sha256_file(iopin),
            "gr": sha256_file(gr),
            "netlist": sha256_file(netlist),
            "config": sha256_file(source_config),
        },
        "reused_artifacts": [route_gds.name, iopin.name, gr.name],
        "netlist": netlist.name,
        "config": staged_config.name,
    }
    (out_case_dir / "reextraction_input.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return StagedCase(case_dir=out_case_dir, config=staged_config, netlist=staged_netlist)


def build_reextraction_command(
    *,
    staged: StagedCase,
    out_dir: Path,
    case_name: str,
    top_cell: str,
    vdd: str,
    vss: str,
    output_node: str | None = None,
) -> list[str]:
    """Build the existing pipeline invocation without allowing a reroute."""

    command = [
        str(SHELL_PIPELINE),
        "--case-name",
        case_name,
        "--case-dir",
        str(staged.case_dir),
        "--top-cell",
        top_cell,
        "--magical-netlist",
        str(staged.netlist),
        "--config",
        str(staged.config),
        "--vdd",
        vdd,
        "--vss",
        vss,
        "--out-dir",
        str(out_dir.resolve()),
        "--convert-xschem",
        "no",
        "--reuse-existing-magical",
        "yes",
    ]
    if output_node:
        command.extend(["--output-node", output_node])
    return command


def run_reextraction(
    *,
    staged: StagedCase,
    out_dir: Path,
    case_name: str,
    top_cell: str,
    vdd: str,
    vss: str,
    output_node: str | None = None,
) -> int:
    """Run the established downstream flow, preserving the staged geometry."""

    command = build_reextraction_command(
        staged=staged,
        out_dir=out_dir,
        case_name=case_name,
        top_cell=top_cell,
        vdd=vdd,
        vss=vss,
        output_node=output_node,
    )
    return subprocess.run(command, cwd=REPO_ROOT, check=False).returncode


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Re-extract existing MAGICAL route GDS without rerouting it."
    )
    parser.add_argument("--source-case-dir", type=Path, required=True)
    parser.add_argument("--source-config", type=Path, required=True)
    parser.add_argument("--out-case-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--case-name", required=True)
    parser.add_argument("--top-cell", required=True)
    parser.add_argument("--vdd", required=True)
    parser.add_argument("--vss", required=True)
    parser.add_argument("--output-node")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    staged = stage_existing_magical_case(
        source_case_dir=args.source_case_dir,
        source_config=args.source_config,
        out_case_dir=args.out_case_dir,
        top_cell=args.top_cell,
    )
    return run_reextraction(
        staged=staged,
        out_dir=args.out_dir,
        case_name=args.case_name,
        top_cell=args.top_cell,
        vdd=args.vdd,
        vss=args.vss,
        output_node=args.output_node,
    )


if __name__ == "__main__":
    raise SystemExit(main())
