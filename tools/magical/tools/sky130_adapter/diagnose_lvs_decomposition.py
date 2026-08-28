#!/usr/bin/env python3
"""Diagnose decomposed LVS blockers before attempting broad normalization.

The goal is not to prove LVS equivalence.  It gives the Harness a small,
repeatable report for the lowest-level blockers we keep seeing while adapting
AnalogGym Sky130 netlists into the MAGICAL/Magic/Netgen flow.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SUBCKT_RE = re.compile(r"^\s*\.?subckt\s+(\S+)\s*(.*)$", re.IGNORECASE)
DEVICE_RE = re.compile(r"^\s*([XxMmCc]\S*)\s+(.*)$")
SHORT_RE = re.compile(r'Ports\s+"([^"]+)"\s+and\s+"([^"]+)"\s+are electrically shorted', re.IGNORECASE)
SUBSTRATE_RE = re.compile(r'^\s*substrate\s+"([^"]+)"', re.IGNORECASE)
EQUIV_RE = re.compile(r'^\s*equiv\s+"([^"]+)"\s+"([^"]+)"', re.IGNORECASE)
PSUB_PIN_RE = re.compile(r"addPin\s+sub\s+(\d+)\b")
PSUB_SHAPE_RE = re.compile(r"addShape2Pin\s+psub\s+shape\s+(\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)")


@dataclass(frozen=True)
class MosRecord:
    name: str
    model: str
    drain: str
    gate: str
    source: str
    body: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose LVS decomposition blockers.")
    parser.add_argument("--source", type=Path, required=True, help="Connectivity source netlist.")
    parser.add_argument("--extracted", type=Path, required=True, help="Connectivity extracted netlist.")
    parser.add_argument("--magic-log", type=Path, required=True, help="Magic extraction log.")
    parser.add_argument("--magic-ext", type=Path, help="Optional Magic .ext file for substrate/equiv evidence.")
    parser.add_argument("--magical-run-log", type=Path, help="Optional MAGICAL run log for synthetic psub evidence.")
    parser.add_argument("--magical-gr", type=Path, help="Optional MAGICAL route debug .gr file.")
    parser.add_argument("--route-report", type=Path, help="Optional MAGICAL route-log analysis JSON.")
    parser.add_argument("--vdd", required=True)
    parser.add_argument("--vss", required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def parse_subckt_ports(lines: list[str]) -> list[str]:
    for line in lines:
        match = SUBCKT_RE.match(line)
        if match:
            return match.group(2).split()
    return []


def device_model(tokens: list[str]) -> str | None:
    if len(tokens) < 2:
        return None
    prefix = tokens[0][0].upper()
    if prefix in {"X", "M"}:
        for token in tokens[1:]:
            if "=" in token:
                break
            if token.startswith("$"):
                break
            model = token
        return model if "model" in locals() else None
    if prefix == "C":
        if len(tokens) >= 4 and "=" not in tokens[3]:
            return tokens[3]
        return "parasitic_capacitor"
    return None


def parse_device_counts(lines: list[str]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("*") or stripped.startswith("."):
            continue
        match = DEVICE_RE.match(stripped)
        if not match:
            continue
        tokens = stripped.split()
        model = device_model(tokens)
        if model:
            counts[model] += 1
    return counts


def parse_body_net_counts(lines: list[str]) -> dict[str, Counter[str]]:
    body_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("*") or stripped.startswith("."):
            continue
        match = DEVICE_RE.match(stripped)
        if not match:
            continue
        tokens = stripped.split()
        if tokens[0][0].upper() not in {"X", "M"} or len(tokens) < 6:
            continue
        model = device_model(tokens)
        if not model or not model.startswith("sky130_fd_pr__"):
            continue
        body_counts[model][tokens[4]] += 1
    return body_counts


def parse_mos_records(lines: list[str]) -> list[MosRecord]:
    records: list[MosRecord] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("*") or stripped.startswith("."):
            continue
        match = DEVICE_RE.match(stripped)
        if not match:
            continue
        tokens = stripped.split()
        if tokens[0][0].upper() not in {"X", "M"} or len(tokens) < 6:
            continue
        model = device_model(tokens)
        if not model or not model.startswith("sky130_fd_pr__"):
            continue
        records.append(MosRecord(tokens[0], model, tokens[1], tokens[2], tokens[3], tokens[4]))
    return records


def normalize_counter_keys(counter: Counter[str]) -> Counter[str]:
    normalized: Counter[str] = Counter()
    for key, value in counter.items():
        normalized[key.lower()] += value
    return normalized


def terminal_counts_by_model_net(records: list[MosRecord]) -> dict[tuple[str, str], Counter[str]]:
    terminal_counts: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    for record in records:
        terminal_counts[(record.model, record.drain.lower())]["D"] += 1
        terminal_counts[(record.model, record.gate.lower())]["G"] += 1
        terminal_counts[(record.model, record.source.lower())]["S"] += 1
        terminal_counts[(record.model, record.body.lower())]["B"] += 1
    return terminal_counts


def has_equivalent_internal_body_signature(
    model: str,
    source_net: str,
    source_terminal_counts: dict[tuple[str, str], Counter[str]],
    extracted_body_nets: dict[str, Counter[str]],
    extracted_terminal_counts: dict[tuple[str, str], Counter[str]],
    supply_nets: set[str],
) -> bool:
    source_counts = source_terminal_counts.get((model, source_net.lower()), Counter())
    if not source_counts:
        return False
    for candidate_net in extracted_body_nets.get(model, Counter()):
        candidate = candidate_net.lower()
        if candidate in supply_nets:
            continue
        if extracted_terminal_counts.get((model, candidate), Counter()) == source_counts:
            return True
    return False


def find_body_domain_mismatches(
    source_body_nets: dict[str, Counter[str]],
    extracted_body_nets: dict[str, Counter[str]],
    source_terminal_counts: dict[tuple[str, str], Counter[str]],
    extracted_terminal_counts: dict[tuple[str, str], Counter[str]],
    vdd: str,
    vss: str,
) -> list[dict[str, Any]]:
    supply_nets = {vdd.lower(), vss.lower()}
    mismatches: list[dict[str, Any]] = []
    for model in sorted(set(source_body_nets) | set(extracted_body_nets)):
        source_counts = normalize_counter_keys(source_body_nets.get(model, Counter()))
        extracted_counts = normalize_counter_keys(extracted_body_nets.get(model, Counter()))
        for source_net in list(source_counts):
            if source_net in supply_nets:
                continue
            if has_equivalent_internal_body_signature(
                model,
                source_net,
                source_terminal_counts,
                extracted_body_nets,
                extracted_terminal_counts,
                supply_nets,
            ):
                source_counts.pop(source_net, None)
                for candidate_net in list(extracted_counts):
                    if candidate_net in supply_nets:
                        continue
                    if extracted_terminal_counts.get((model, candidate_net), Counter()) == source_terminal_counts.get(
                        (model, source_net),
                        Counter(),
                    ):
                        extracted_counts.pop(candidate_net, None)
                        break
        if source_counts != extracted_counts:
            mismatches.append(
                {
                    "model": model,
                    "source_body_nets": dict(source_counts),
                    "extracted_body_nets": dict(extracted_counts),
                }
            )
    return mismatches


def find_internal_body_net_mismatches(
    source_records: list[MosRecord],
    extracted_records: list[MosRecord],
    vdd: str,
    vss: str,
) -> list[dict[str, Any]]:
    supply_nets = {vdd.lower(), vss.lower()}
    extracted_body_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for record in extracted_records:
        extracted_body_counts[record.model][record.body.lower()] += 1

    source_terminal_counts = terminal_counts_by_model_net(source_records)
    extracted_terminal_counts = terminal_counts_by_model_net(extracted_records)

    mismatches: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for record in source_records:
        body_net = record.body.lower()
        if body_net in supply_nets:
            continue
        key = (record.model, body_net)
        if key in seen:
            continue
        seen.add(key)
        terminal_counts = source_terminal_counts[key]
        body_count = terminal_counts.get("B", 0)
        non_body_count = sum(count for role, count in terminal_counts.items() if role != "B")
        extracted_same_name_body_count = extracted_body_counts.get(record.model, Counter()).get(body_net, 0)
        has_equivalent_renamed_body_net = has_equivalent_internal_body_signature(
            record.model,
            body_net,
            source_terminal_counts,
            extracted_body_counts,
            extracted_terminal_counts,
            supply_nets,
        )
        if body_count and non_body_count and extracted_same_name_body_count != body_count and not has_equivalent_renamed_body_net:
            mismatches.append(
                {
                    "model": record.model,
                    "source_body_net": record.body,
                    "source_body_terminal_count": body_count,
                    "source_non_body_terminal_count": non_body_count,
                    "source_terminal_counts": dict(terminal_counts),
                    "extracted_body_terminal_count_for_same_name": extracted_same_name_body_count,
                }
            )
    return mismatches


def parse_short_warnings(log_text: str) -> list[dict[str, str]]:
    shorts: list[dict[str, str]] = []
    for match in SHORT_RE.finditer(log_text):
        shorts.append({"net_a": match.group(1), "net_b": match.group(2)})
    return shorts


def parse_magic_ext_evidence(magic_ext: Path | None) -> tuple[list[str], list[dict[str, str]]]:
    if magic_ext is None:
        return [], []
    if not magic_ext.is_file():
        raise FileNotFoundError(magic_ext)
    substrate_nets: list[str] = []
    equiv_pairs: list[dict[str, str]] = []
    for line in magic_ext.read_text(encoding="utf-8", errors="replace").splitlines():
        substrate_match = SUBSTRATE_RE.match(line)
        if substrate_match:
            substrate_nets.append(substrate_match.group(1))
            continue
        equiv_match = EQUIV_RE.match(line)
        if equiv_match:
            equiv_pairs.append({"net_a": equiv_match.group(1), "net_b": equiv_match.group(2)})
    return substrate_nets, equiv_pairs


def lower_set(values: list[str]) -> set[str]:
    return {value.lower() for value in values}


def read_route_report(route_report: Path | None) -> dict[str, Any]:
    if route_report is None:
        return {}
    if not route_report.is_file():
        raise FileNotFoundError(route_report)
    return json.loads(route_report.read_text(encoding="utf-8"))


def parse_magical_gr_shapes(magical_gr: Path | None) -> dict[int, dict[str, Any]]:
    if magical_gr is None:
        return {}
    if not magical_gr.is_file():
        raise FileNotFoundError(magical_gr)
    shapes: dict[int, dict[str, Any]] = {}
    for line in magical_gr.read_text(encoding="utf-8", errors="replace").splitlines():
        tokens = line.split()
        if len(tokens) < 7:
            continue
        try:
            pin_index = int(tokens[1])
            db_layer = int(tokens[2])
            shape = [int(tokens[3]), int(tokens[4]), int(tokens[5]), int(tokens[6])]
        except ValueError:
            continue
        shapes[pin_index] = {"net": tokens[0], "pin_index": pin_index, "db_layer": db_layer, "shape": shape}
    return shapes


def parse_magical_psub_route_evidence(
    magical_run_log: Path | None,
    magical_gr: Path | None,
) -> list[dict[str, Any]]:
    if magical_run_log is None and magical_gr is None:
        return []
    if magical_run_log is None or magical_gr is None:
        return []
    if not magical_run_log.is_file():
        raise FileNotFoundError(magical_run_log)
    gr_shapes = parse_magical_gr_shapes(magical_gr)
    psub_pin_indices: list[int] = []
    psub_shapes_by_order: list[dict[str, Any]] = []
    for line in magical_run_log.read_text(encoding="utf-8", errors="replace").splitlines():
        pin_match = PSUB_PIN_RE.search(line)
        if pin_match:
            psub_pin_indices.append(int(pin_match.group(1)))
            continue
        shape_match = PSUB_SHAPE_RE.search(line)
        if shape_match:
            router_layer = int(shape_match.group(1))
            router_shape = [int(shape_match.group(i)) for i in range(2, 6)]
            db_shape = [value // 2 for value in router_shape]
            psub_shapes_by_order.append({"router_layer": router_layer, "shape": db_shape})

    evidence: list[dict[str, Any]] = []
    for order, pin_index in enumerate(psub_pin_indices):
        gr_shape = gr_shapes.get(pin_index)
        if not gr_shape:
            continue
        item = {
            "net": gr_shape["net"],
            "pin_index": pin_index,
            "db_layer": gr_shape["db_layer"],
            "router_layer": gr_shape["db_layer"] - 1,
            "shape": gr_shape["shape"],
        }
        if order < len(psub_shapes_by_order):
            item["router_layer"] = psub_shapes_by_order[order]["router_layer"]
            item["shape"] = psub_shapes_by_order[order]["shape"]
        evidence.append(item)
    return evidence


def diagnose(
    source: Path,
    extracted: Path,
    magic_log: Path,
    vdd: str,
    vss: str,
    magic_ext: Path | None = None,
    magical_run_log: Path | None = None,
    magical_gr: Path | None = None,
    route_report: Path | None = None,
) -> dict[str, Any]:
    source_lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
    extracted_lines = extracted.read_text(encoding="utf-8", errors="replace").splitlines()
    log_text = magic_log.read_text(encoding="utf-8", errors="replace")

    source_ports = parse_subckt_ports(source_lines)
    extracted_ports = parse_subckt_ports(extracted_lines)
    source_counts = parse_device_counts(source_lines)
    extracted_counts = parse_device_counts(extracted_lines)
    source_body_nets = parse_body_net_counts(source_lines)
    extracted_body_nets = parse_body_net_counts(extracted_lines)
    source_mos_records = parse_mos_records(source_lines)
    extracted_mos_records = parse_mos_records(extracted_lines)
    source_terminal_counts = terminal_counts_by_model_net(source_mos_records)
    extracted_terminal_counts = terminal_counts_by_model_net(extracted_mos_records)
    body_mismatches = find_body_domain_mismatches(
        source_body_nets,
        extracted_body_nets,
        source_terminal_counts,
        extracted_terminal_counts,
        vdd,
        vss,
    )
    internal_body_net_mismatches = find_internal_body_net_mismatches(
        source_mos_records,
        extracted_mos_records,
        vdd,
        vss,
    )
    shorts = parse_short_warnings(log_text)
    substrate_nets, equiv_pairs = parse_magic_ext_evidence(magic_ext)
    psub_route_evidence = parse_magical_psub_route_evidence(magical_run_log, magical_gr)
    route = read_route_report(route_report)

    extracted_port_names = lower_set(extracted_ports)
    missing_ports = [port for port in source_ports if port.lower() not in extracted_port_names]

    issue_codes: list[str] = []
    short_pairs = {frozenset((item["net_a"].lower(), item["net_b"].lower())) for item in shorts}
    if shorts:
        issue_codes.append("top_port_short")
    if frozenset((vdd.lower(), vss.lower())) in short_pairs:
        issue_codes.append("power_ground_short")
    if missing_ports:
        issue_codes.append("missing_extracted_ports")
    if source_counts.get("cfmom_2t", 0) > 0 and extracted_counts.get("cfmom_2t", 0) == 0:
        issue_codes.append("missing_extracted_capacitor_proxy")

    source_mos = sum(count for model, count in source_counts.items() if model.startswith("sky130_fd_pr__"))
    extracted_mos = sum(count for model, count in extracted_counts.items() if model.startswith("sky130_fd_pr__"))
    if source_mos and extracted_mos and source_mos != extracted_mos:
        issue_codes.append("mos_instance_count_mismatch")
    if body_mismatches:
        issue_codes.append("body_domain_mismatch")
    if internal_body_net_mismatches:
        issue_codes.append("internal_body_net_connectivity_mismatch")
    substrate_names = {item.lower() for item in substrate_nets}
    equiv_name_pairs = {frozenset((item["net_a"].lower(), item["net_b"].lower())) for item in equiv_pairs}
    if vdd.lower() in substrate_names or frozenset((vdd.lower(), vss.lower())) in equiv_name_pairs:
        issue_codes.append("substrate_power_domain_conflict")
    psub_route_nets = {item["net"].lower() for item in psub_route_evidence}
    if (
        vss.lower() in psub_route_nets
        and (vdd.lower() in substrate_names or frozenset((vdd.lower(), vss.lower())) in equiv_name_pairs)
    ):
        issue_codes.append("psub_magic_substrate_disagreement")
    if route and not route.get("final_flow_allowed", False):
        issue_codes.append("route_not_final")

    return {
        "schema_version": "lvs_decomposition_diagnosis.v1",
        "status": "pass" if not issue_codes else "fail",
        "source": str(source),
        "extracted": str(extracted),
        "magic_log": str(magic_log),
        "vdd": vdd,
        "vss": vss,
        "issue_codes": issue_codes,
        "source_ports": source_ports,
        "extracted_ports": extracted_ports,
        "missing_extracted_ports": missing_ports,
        "magic_short_warnings": shorts,
        "top_port_short_warnings": shorts,
        "route_report": str(route_report) if route_report else "",
        "route_status": route.get("status", ""),
        "route_failed_nets": route.get("failed_route_nets", []),
        "route_last_unrouted_nets": route.get("last_unrouted_nets", []),
        "route_final_flow_allowed": route.get("final_flow_allowed", None) if route else None,
        "source_device_counts": dict(source_counts),
        "extracted_device_counts": dict(extracted_counts),
        "source_mos_count": source_mos,
        "extracted_mos_count": extracted_mos,
        "source_body_nets": {model: dict(counts) for model, counts in source_body_nets.items()},
        "extracted_body_nets": {model: dict(counts) for model, counts in extracted_body_nets.items()},
        "body_domain_mismatches": body_mismatches,
        "internal_body_net_mismatches": internal_body_net_mismatches,
        "magic_ext": str(magic_ext) if magic_ext else "",
        "magic_ext_substrate_nets": substrate_nets,
        "magic_ext_equiv_pairs": equiv_pairs,
        "magical_run_log": str(magical_run_log) if magical_run_log else "",
        "magical_gr": str(magical_gr) if magical_gr else "",
        "magical_psub_route_evidence": psub_route_evidence,
    }


def main() -> int:
    args = parse_args()
    report = diagnose(
        args.source,
        args.extracted,
        args.magic_log,
        args.vdd,
        args.vss,
        args.magic_ext,
        args.magical_run_log,
        args.magical_gr,
        args.route_report,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"missing_extracted_ports={','.join(report['missing_extracted_ports']) or 'none'}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
