"""Magic DRC, Netgen LVS, and PEX graph diagnostics."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

from ..design_init.netlist_parser import logical_lines, parse_subcircuit, spice_value
from ..models import EvidencePacket


GLOBAL_DRC_RE = re.compile(r"Total DRC errors found:\s*(\d+)", re.IGNORECASE)
CELL_DRC_RE = re.compile(
    r"Cell\s+(?P<cell>.+?)\s+has\s+(?P<count>\d+)\s+error tiles",
    re.IGNORECASE,
)
ANONYMOUS_NODE_RE = re.compile(
    r"^(?:a[_$]?\d+|anon(?:ymous)?[_$]?\d+|_anon.+)$",
    re.IGNORECASE,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_magic_drc(text_or_path: str | Path) -> dict[str, Any]:
    text = (
        text_or_path.read_text(encoding="utf-8", errors="replace")
        if isinstance(text_or_path, Path)
        else str(text_or_path)
    )
    global_matches = [int(item) for item in GLOBAL_DRC_RE.findall(text)]
    cells = [
        {"cell": match.group("cell").strip(), "error_tiles": int(match.group("count"))}
        for match in CELL_DRC_RE.finditer(text)
    ]
    if not global_matches or not cells:
        return {
            "status": "unknown",
            "reason_code": "drc_evidence_missing",
            "global_count": global_matches[-1] if global_matches else None,
            "cell_counts": cells,
        }
    if len(set(global_matches)) != 1:
        return {
            "status": "unknown",
            "reason_code": "drc_global_count_conflict",
            "global_count": global_matches[-1],
            "global_counts": global_matches,
            "cell_counts": cells,
        }
    global_count = global_matches[0]
    cell_total = sum(item["error_tiles"] for item in cells)
    if cell_total != global_count:
        return {
            "status": "unknown",
            "reason_code": "drc_count_conflict",
            "global_count": global_count,
            "cell_error_tile_total": cell_total,
            "cell_counts": cells,
        }
    return {
        "status": "pass" if global_count == 0 else "fail",
        "reason_code": "drc_clean" if global_count == 0 else "drc_errors_present",
        "global_count": global_count,
        "cell_error_tile_total": cell_total,
        "cell_counts": cells,
    }


def classify_netgen_lvs(text_or_path: str | Path) -> dict[str, Any]:
    text = (
        text_or_path.read_text(encoding="utf-8", errors="replace")
        if isinstance(text_or_path, Path)
        else str(text_or_path)
    )
    lowered = text.lower()
    match_patterns = (
        "circuits match uniquely",
        "netlists match uniquely",
        "lvs match: yes",
    )
    classification = "parse_failure"
    if any(pattern in lowered for pattern in ("extract failed", "extraction failed", "no extracted netlist")):
        classification = "extraction_failure"
    elif "port" in lowered and any(pattern in lowered for pattern in ("mismatch", "do not match", "unmatched")):
        classification = "port_mismatch"
    elif "model" in lowered and any(pattern in lowered for pattern in ("mismatch", "do not match", "unmatched")):
        classification = "model_mismatch"
    elif "device" in lowered and any(
        pattern in lowered for pattern in ("mismatch", "do not match", "unmatched", "different")
    ):
        classification = "device_mismatch"
    elif any(token in lowered for token in ("net mismatch", "network mismatch", "nets do not match", "net count mismatch")):
        classification = "network_mismatch"
    elif any(pattern in lowered for pattern in match_patterns):
        classification = "match"
    return {
        "status": "pass" if classification == "match" else "fail",
        "classification": classification,
        "reason_code": f"lvs_{classification}",
    }


def _normalized_instance(name: str) -> str:
    normalized = name.lower()
    return normalized[1:] if normalized.startswith("x") else normalized


def _mos_key(model: str, nodes: list[str] | tuple[str, ...]) -> tuple[Any, ...]:
    polarity = "p" if "pfet" in model.lower() or model.lower() in {"pmos", "pch", "pch_mac"} else "n"
    drain, gate, source, bulk = [str(node).lower() for node in nodes[:4]]
    return polarity, gate, bulk, tuple(sorted((drain, source)))


def _parse_extracted_components(text: str) -> dict[str, Any]:
    ports: list[str] = []
    mos: list[dict[str, Any]] = []
    resistors: list[dict[str, Any]] = []
    capacitors: list[dict[str, Any]] = []
    duplicate_instances: list[str] = []
    seen_instances: set[str] = set()
    active = False
    for line in logical_lines(text):
        tokens = line.strip().split()
        if not tokens or tokens[0].startswith("*"):
            continue
        directive = tokens[0].lower()
        if directive == ".subckt":
            active = True
            ports = tokens[2:]
            continue
        if directive == ".ends":
            break
        if not active or directive.startswith("."):
            continue
        instance = tokens[0]
        key = instance.lower()
        if key in seen_instances:
            duplicate_instances.append(instance)
        seen_instances.add(key)
        if key.startswith(("xm", "m")) and len(tokens) >= 6:
            mos.append(
                {
                    "instance": instance,
                    "nodes": tokens[1:5],
                    "model": tokens[5],
                    "params": tokens[6:],
                }
            )
        elif key.startswith("r") and len(tokens) >= 4:
            resistors.append(
                {
                    "instance": instance,
                    "nodes": tokens[1:3],
                    "value": tokens[3],
                }
            )
        elif key.startswith("c") and len(tokens) >= 4:
            capacitors.append(
                {
                    "instance": instance,
                    "nodes": tokens[1:3],
                    "value": tokens[3],
                }
            )
    return {
        "ports": ports,
        "mos": mos,
        "resistors": resistors,
        "capacitors": capacitors,
        "duplicate_instances": duplicate_instances,
    }


def build_pex_graph(
    candidate_id: str,
    extracted_netlist: Path,
    source_netlist: Path,
    *,
    output_path: Path | None = None,
    mos_mapping: dict[str, str] | None = None,
) -> dict[str, Any]:
    reason_codes: list[str] = []
    if not extracted_netlist.is_file():
        return {
            "candidate_id": candidate_id,
            "status": "fail",
            "reason_codes": ["pex_netlist_missing"],
        }
    extracted = _parse_extracted_components(
        extracted_netlist.read_text(encoding="utf-8", errors="replace")
    )
    try:
        source = parse_subcircuit(source_netlist)
    except ValueError:
        source = None
        reason_codes.append("source_netlist_parse_failure")

    critical_nodes = {
        node
        for device in extracted["mos"]
        for node in device["nodes"]
    }
    anonymous = sorted(node for node in critical_nodes if ANONYMOUS_NODE_RE.match(node))
    if anonymous:
        reason_codes.append("anonymous_critical_node")

    source_instances = (
        {_normalized_instance(device.instance) for device in source.mos_devices}
        if source is not None
        else set()
    )
    source_by_key: dict[tuple[Any, ...], list[str]] = {}
    if source is not None:
        for device in source.mos_devices:
            source_by_key.setdefault(
                _mos_key(device.model, device.terminals),
                [],
            ).append(_normalized_instance(device.instance))
    mapping = {
        _normalized_instance(key): _normalized_instance(value)
        for key, value in (mos_mapping or {}).items()
    }
    unmapped: list[str] = []
    mapped_source: list[str] = []
    for device in extracted["mos"]:
        extracted_name = _normalized_instance(device["instance"])
        source_name = mapping.get(extracted_name, extracted_name)
        if source_name not in source_instances:
            candidates = [
                name
                for name in source_by_key.get(
                    _mos_key(device["model"], device["nodes"]),
                    [],
                )
                if name not in mapped_source
            ]
            if len(candidates) == 1:
                source_name = candidates[0]
            else:
                unmapped.append(device["instance"])
                continue
        if source_name in mapped_source:
            unmapped.append(device["instance"])
        else:
            mapped_source.append(source_name)
    if unmapped:
        reason_codes.append("unmapped_mos")
    if source is not None and (
        len(extracted["mos"]) != len(source.mos_devices)
        or len(set(mapped_source)) != len(source.mos_devices)
    ):
        reason_codes.append("device_count_inconsistent")

    used_nodes = {
        node
        for kind in ("mos", "resistors", "capacitors")
        for device in extracted[kind]
        for node in device["nodes"]
    }
    dangling_ports = sorted(port for port in extracted["ports"] if port not in used_nodes)
    if dangling_ports:
        reason_codes.append("dangling_port")
    if extracted["duplicate_instances"]:
        reason_codes.append("duplicate_instance")

    unit_anomalies: list[dict[str, str]] = []
    for kind, lower, upper, unit in (
        ("resistors", 0.0, 1.0e12, ""),
        ("capacitors", 0.0, 1.0e-3, ""),
    ):
        for device in extracted[kind]:
            try:
                value = spice_value(device["value"], target_unit=unit)
            except ValueError:
                unit_anomalies.append(
                    {"instance": device["instance"], "value": device["value"]}
                )
                continue
            if not math.isfinite(value) or value <= lower or value > upper:
                unit_anomalies.append(
                    {"instance": device["instance"], "value": device["value"]}
                )
    if unit_anomalies:
        reason_codes.append("unit_anomaly")

    nodes = sorted(used_nodes | set(extracted["ports"]))
    graph = {
        "candidate_id": candidate_id,
        "graph_version": "magic_pex_graph_v1",
        "status": "fail" if reason_codes else "pass",
        "reason_codes": list(dict.fromkeys(reason_codes)),
        "verification_scope": "mos_only_projection",
        "node_count": len(nodes),
        "nodes": nodes,
        "port_count": len(extracted["ports"]),
        "ports": extracted["ports"],
        "mos_count": len(extracted["mos"]),
        "resistor_count": len(extracted["resistors"]),
        "capacitor_count": len(extracted["capacitors"]),
        "anonymous_critical_nodes": anonymous,
        "unmapped_mos": unmapped,
        "dangling_ports": dangling_ports,
        "unit_anomalies": unit_anomalies,
        "source_netlist_sha256": _sha256(source_netlist),
        "extracted_netlist_sha256": _sha256(extracted_netlist),
    }
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(graph, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return graph


def evaluate_post_sim_gate(
    *,
    drc: dict[str, Any],
    lvs: dict[str, Any],
    pex: dict[str, Any],
    mos_geometry: dict[str, Any],
    passive_overlay: dict[str, Any],
) -> dict[str, Any]:
    reasons: list[str] = []
    if drc.get("status") != "pass" or drc.get("global_count") != 0:
        reasons.append("drc_not_clean")
    if lvs.get("classification") != "match":
        reasons.append("lvs_not_match")
    if pex.get("status") != "pass":
        reasons.append("pex_graph_incomplete")
    geometry_status = mos_geometry.get("status") or mos_geometry.get(
        "postlayout_mos_geometry_status"
    )
    if geometry_status != "match":
        reasons.append("mos_geometry_mismatch")
    if passive_overlay.get("status") != "complete":
        reasons.append("passive_overlay_incomplete")
    return {
        "allowed": not reasons,
        "reason_codes": reasons,
        "gate_version": "hybrid_post_sim_gate_v1",
    }


def diagnose_layout_verification(
    layout_packet: EvidencePacket,
    source_netlist: Path,
) -> list[EvidencePacket]:
    """Complement the legacy layout packet with three independent packets."""

    out_dir = Path(layout_packet.artifacts.get("out_dir", ""))
    drc_path = out_dir / "magic_drc.log"
    lvs_path = out_dir / "netgen_lvs.log"
    extracted_raw = layout_packet.artifacts.get("raw_extracted_netlist")
    extracted_path = Path(extracted_raw) if extracted_raw else None

    drc = (
        parse_magic_drc(drc_path)
        if drc_path.is_file()
        else {
            "status": "unknown",
            "reason_code": "drc_evidence_missing",
            "global_count": None,
            "cell_counts": [],
        }
    )
    lvs = (
        classify_netgen_lvs(lvs_path)
        if lvs_path.is_file()
        else {
            "status": "fail",
            "classification": "parse_failure",
            "reason_code": "lvs_log_missing",
        }
    )
    packets = [
        EvidencePacket(
            candidate_id=layout_packet.candidate_id,
            stage="magic_drc",
            fidelity="E2",
            status=drc["status"],
            verification_scope="mos_only_projection",
            metrics=drc,
            artifacts={"magic_drc_log": str(drc_path)},
            artifact_hashes={"magic_drc_log": _sha256(drc_path)} if drc_path.is_file() else {},
        ),
        EvidencePacket(
            candidate_id=layout_packet.candidate_id,
            stage="netgen_lvs",
            fidelity="E2",
            status=lvs["status"],
            verification_scope="mos_only_projection",
            metrics=lvs,
            artifacts={"netgen_lvs_log": str(lvs_path)},
            artifact_hashes={"netgen_lvs_log": _sha256(lvs_path)} if lvs_path.is_file() else {},
        ),
    ]
    if (
        drc.get("status") == "pass"
        and drc.get("global_count") == 0
        and lvs.get("classification") == "match"
        and extracted_path is not None
    ):
        graph_path = out_dir / "diagnostics" / "pex_graph.json"
        pex = build_pex_graph(
            layout_packet.candidate_id,
            extracted_path,
            source_netlist,
            output_path=graph_path,
        )
        packets.append(
            EvidencePacket(
                candidate_id=layout_packet.candidate_id,
                stage="magic_pex",
                fidelity="E2",
                status=pex["status"],
                verification_scope="mos_only_projection",
                metrics=pex,
                artifacts={
                    "pex_graph": str(graph_path),
                    "raw_extracted_netlist": str(extracted_path),
                },
                artifact_hashes={
                    "pex_graph": _sha256(graph_path),
                    "raw_extracted_netlist": _sha256(extracted_path),
                },
            )
        )
    else:
        packets.append(
            EvidencePacket(
                candidate_id=layout_packet.candidate_id,
                stage="magic_pex",
                fidelity="E2",
                status="skipped",
                verification_scope="mos_only_projection",
                messages=["PEX graph blocked until DRC=0 and LVS=match"],
            )
        )
    return packets
