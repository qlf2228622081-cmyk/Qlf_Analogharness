#!/usr/bin/env python3
"""Summarize electrical semantics along a traced layout connectivity path.

This diagnostic sits below LVS and above raw geometry tracing.  It asks whether
a problematic geometric path crosses device body domains that should remain
electrically distinct, and names the source instances involved.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize layout semantic path evidence.")
    parser.add_argument("--psub-diagnosis", type=Path, required=True)
    parser.add_argument("--device-mapping", type=Path, required=True)
    parser.add_argument("--path-key", default="psub_to_vdd_path")
    parser.add_argument("--vdd", required=True)
    parser.add_argument("--vss", required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def normalize_net(net: str) -> str:
    return str(net).strip().lower()


def source_signal_nets(instance: dict[str, Any], vdd: str, vss: str) -> dict[str, str]:
    supply_nets = {normalize_net(vdd), normalize_net(vss)}
    result: dict[str, str] = {}
    for net in instance.get("source_terminals", []):
        normalized = normalize_net(str(net))
        if normalized and normalized not in supply_nets:
            result[normalized] = str(net)
    return result


def build_instance_lookup(mapping_report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(instance.get("source_instance", "")): instance
        for instance in mapping_report.get("instances", [])
        if instance.get("source_instance")
    }


def count_path_instances(path: list[dict[str, Any]]) -> tuple[Counter[str], dict[str, set[str]], dict[str, list[int]]]:
    counts: Counter[str] = Counter()
    layers_by_instance: dict[str, set[str]] = defaultdict(set)
    steps_by_instance: dict[str, list[int]] = defaultdict(list)
    for step_index, step in enumerate(path):
        layer_name = str(step.get("name", ""))
        seen_in_step: set[str] = set()
        for overlap in step.get("overlapping_instances", []) or []:
            instance_name = str(overlap.get("source_instance", ""))
            if not instance_name or instance_name in seen_in_step:
                continue
            seen_in_step.add(instance_name)
            counts[instance_name] += 1
            layers_by_instance[instance_name].add(layer_name)
            steps_by_instance[instance_name].append(step_index)
    return counts, layers_by_instance, steps_by_instance


def summarize_instance(
    name: str,
    count: int,
    layers: set[str],
    steps: list[int],
    instance_lookup: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    instance = instance_lookup.get(name, {})
    alignment = instance.get("terminal_alignment", {})
    return {
        "source_instance": name,
        "path_overlap_count": count,
        "path_step_indices": steps,
        "overlapped_layers": sorted(layers),
        "source_model": instance.get("source_model", ""),
        "source_terminals": instance.get("source_terminals", []),
        "expected_body_net": instance.get("expected_body_net", ""),
        "extracted_body_nets": instance.get("extracted_body_nets", []),
        "body_mismatch_count": int(instance.get("body_mismatch_count", 0) or 0),
        "terminal_mismatch_count": int(alignment.get("total_terminal_mismatch_count", 0) or 0),
        "role_mismatch_counts": alignment.get("role_mismatch_counts", {}),
    }


def build_domain_bridge_candidates(
    top_instances: list[dict[str, Any]],
    instance_lookup: dict[str, dict[str, Any]],
    vdd: str,
    vss: str,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for left_index, left in enumerate(top_instances):
        for right in top_instances[left_index + 1 :]:
            left_body = normalize_net(str(left.get("expected_body_net", "")))
            right_body = normalize_net(str(right.get("expected_body_net", "")))
            if not left_body or not right_body or left_body == right_body:
                continue
            left_signals = source_signal_nets(instance_lookup.get(str(left["source_instance"]), {}), vdd, vss)
            right_signals = source_signal_nets(instance_lookup.get(str(right["source_instance"]), {}), vdd, vss)
            shared_keys = sorted(left_signals.keys() & right_signals.keys())
            if not shared_keys:
                continue
            candidates.append(
                {
                    "from_instance": left["source_instance"],
                    "to_instance": right["source_instance"],
                    "expected_body_nets": sorted({left["expected_body_net"], right["expected_body_net"]}),
                    "shared_nets": [left_signals[key] for key in shared_keys],
                    "reason": "same traced path overlaps devices with different expected body domains and shared signal nets",
                }
            )
    return candidates


def summarize_layout_semantic_path(
    psub_report: dict[str, Any],
    mapping_report: dict[str, Any],
    path_key: str,
    vdd: str,
    vss: str,
    top_limit: int = 12,
) -> dict[str, Any]:
    path = list(psub_report.get(path_key, []) or [])
    layer_counts = Counter(str(step.get("name", "")) for step in path)
    counts, layers_by_instance, steps_by_instance = count_path_instances(path)
    instance_lookup = build_instance_lookup(mapping_report)
    top_instances = [
        summarize_instance(
            name,
            count,
            layers_by_instance.get(name, set()),
            steps_by_instance.get(name, []),
            instance_lookup,
        )
        for name, count in counts.most_common(top_limit)
    ]
    domain_bridge_candidates = build_domain_bridge_candidates(top_instances, instance_lookup, vdd, vss)
    body_mismatch_instances = [
        item["source_instance"]
        for item in top_instances
        if int(item.get("body_mismatch_count", 0)) > 0
    ]
    issue_codes: list[str] = []
    if domain_bridge_candidates:
        issue_codes.append("semantic_path_crosses_body_domains")
    if body_mismatch_instances:
        issue_codes.append("body_mismatch_instance_on_semantic_path")
    if any(item.get("terminal_mismatch_count", 0) for item in top_instances):
        issue_codes.append("terminal_mismatch_instance_on_semantic_path")

    return {
        "schema_version": "layout_semantic_path_summary.v1",
        "status": "fail" if issue_codes else "pass",
        "issue_codes": issue_codes,
        "inputs": {
            "path_key": path_key,
            "vdd": vdd,
            "vss": vss,
        },
        "path": {
            "step_count": len(path),
            "layer_counts": dict(sorted(layer_counts.items())),
            "active_layer_step_count": sum(
                count for layer, count in layer_counts.items() if layer in {"diff.drawing", "tap.drawing", "licon1.drawing"}
            ),
            "source_issue_codes": psub_report.get("issue_codes", []),
        },
        "top_overlapping_instances": top_instances,
        "domain_bridge_candidates": domain_bridge_candidates,
        "body_mismatch_instances_on_path": body_mismatch_instances,
    }


def main() -> int:
    args = parse_args()
    psub_report = json.loads(args.psub_diagnosis.read_text(encoding="utf-8"))
    mapping_report = json.loads(args.device_mapping.read_text(encoding="utf-8"))
    report = summarize_layout_semantic_path(
        psub_report,
        mapping_report,
        path_key=args.path_key,
        vdd=args.vdd,
        vss=args.vss,
    )
    report["inputs"]["psub_diagnosis"] = str(args.psub_diagnosis)
    report["inputs"]["device_mapping"] = str(args.device_mapping)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
