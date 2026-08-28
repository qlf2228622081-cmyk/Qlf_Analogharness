#!/usr/bin/env python3
"""Build a safer ioPin file for LVS-oriented pin postprocess.

Power ports keep the router-emitted top-level `.ioPin` boxes and also preserve
the routed local access boxes recorded in `.gr`.  This lets Magic see the
intended power net name on distributed local bulk/power accesses instead of
only on the top stripe.

Signal ports use the real routed pin boxes recorded in `.gr`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from pin_top_port_filter import parse_top_ports


def parse_iopin_entries(path: Path) -> tuple[str | None, list[str]]:
    header = None
    entries: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) == 4 and header is None:
            header = line
            continue
        if len(parts) == 6:
            entries.append(line)
    return header, entries


def parse_gr_entries(path: Path) -> list[str]:
    entries: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 9:
            continue
        name, _pin_idx, layer, x1, y1, x2, y2, _is_power, _is_stripe = parts
        entries.append(f"{name} {layer} {x1} {y1} {x2} {y2}")
    return entries


def build_entries(raw_iopin: Path, gr_file: Path, top_ports: list[str], power_ports: set[str]) -> list[str]:
    _header, iopin_entries = parse_iopin_entries(raw_iopin)
    gr_entries = parse_gr_entries(gr_file)

    iopin_by_name: dict[str, list[str]] = {}
    for entry in iopin_entries:
        name = entry.split()[0]
        iopin_by_name.setdefault(name, []).append(entry)

    gr_by_name: dict[str, list[str]] = {}
    for entry in gr_entries:
        name = entry.split()[0]
        gr_by_name.setdefault(name, []).append(entry)

    merged: list[str] = []
    for port in top_ports:
        if port in power_ports:
            seen = set()
            for entry in iopin_by_name.get(port, []):
                if entry not in seen:
                    merged.append(entry)
                    seen.add(entry)
            for entry in gr_by_name.get(port, []):
                if entry not in seen:
                    merged.append(entry)
                    seen.add(entry)
        else:
            merged.extend(gr_by_name.get(port, []))
    return merged


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build LVS-oriented ioPin from .ioPin + .gr")
    parser.add_argument("--raw-iopin", type=Path, required=True)
    parser.add_argument("--gr", type=Path, required=True)
    parser.add_argument("--netlist", type=Path, required=True)
    parser.add_argument("--top-cell", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--vdd", action="append", default=[])
    parser.add_argument("--vss", action="append", default=[])
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    top_ports = parse_top_ports(args.netlist, args.top_cell)
    power_ports = set(args.vdd) | set(args.vss)
    header, _entries = parse_iopin_entries(args.raw_iopin)
    merged = build_entries(args.raw_iopin, args.gr, top_ports, power_ports)
    lines = []
    if header is not None:
        lines.append(header)
    lines.extend(merged)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
