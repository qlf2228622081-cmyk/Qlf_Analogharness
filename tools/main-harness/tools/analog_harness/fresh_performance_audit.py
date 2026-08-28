"""Summarize current-Harness post-layout evidence for explicit candidates."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "fresh_performance_audit.v1"


@dataclass(frozen=True)
class AuditInput:
    design_id: str
    replay_method: str
    state_path: Path


def build_performance_audit(records: list[AuditInput]) -> dict[str, Any]:
    """Build a deterministic audit report from explicit candidate states."""

    audited = [_audit_record(record) for record in records]
    return {
        "schema_version": SCHEMA_VERSION,
        "counts": {
            "total_records": len(audited),
            "l6_records": sum(record["closure_level"] == "L6_post_layout_pvt" for record in audited),
            "real_post_layout_pass": sum(
                record["post_layout"]["status"] == "pass" and record["post_layout"]["real_simulation"]
                for record in audited
            ),
            "proxy_post_layout": sum(record["post_layout"]["status"] == "proxy_fallback" for record in audited),
            "pvt_pass_3_of_3": sum(
                record["pvt"]["status"] == "pass"
                and record["pvt"]["passed_corners"] == 3
                and record["pvt"]["total_corners"] == 3
                for record in audited
            ),
            "layout_drc0_lvs_yes": sum(
                record["layout"]["status"] == "pass"
                and record["layout"]["drc_count"] == 0
                and record["layout"]["lvs_match"] == "yes"
                for record in audited
            ),
        },
        "records": audited,
    }


def write_performance_audit(report: dict[str, Any], output_root: Path, *, stem: str) -> dict[str, Path]:
    """Write JSON and Markdown summaries for an audit report."""

    output_root.mkdir(parents=True, exist_ok=True)
    json_path = output_root / f"{stem}.json"
    markdown_path = output_root / f"{stem}.md"
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_path.write_text(_markdown_report(report), encoding="utf-8")
    return {"json": json_path, "markdown": markdown_path}


def _audit_record(record: AuditInput) -> dict[str, Any]:
    state = json.loads(record.state_path.read_text(encoding="utf-8"))
    evidence = {
        item.get("stage"): item
        for item in state.get("evidence", [])
        if isinstance(item, dict) and item.get("stage")
    }
    layout = evidence.get("layout_verification", {})
    post = evidence.get("post_sim", {})
    pvt = evidence.get("pvt_sim", {})
    return {
        "design_id": str(state.get("design_id") or record.design_id),
        "expected_design_id": record.design_id,
        "candidate_id": str(state.get("candidate_id") or record.state_path.parent.name),
        "replay_method": record.replay_method,
        "state_path": str(record.state_path),
        "closure_level": state.get("closure_level"),
        "performance_feasible": state.get("performance_feasible"),
        "layout": _layout_summary(layout),
        "pex": _pex_summary(layout),
        "post_layout": _post_summary(post),
        "pvt": _pvt_summary(pvt),
    }


def _layout_summary(packet: dict[str, Any]) -> dict[str, Any]:
    metrics = packet.get("metrics") if isinstance(packet.get("metrics"), dict) else {}
    return {
        "status": packet.get("status", "missing"),
        "drc_count": _int_or_none(metrics.get("drc_count")),
        "lvs_match": metrics.get("lvs_match"),
        "layout_input_mode": metrics.get("layout_input_mode"),
        "dropped_passives": _int_or_none(metrics.get("layout_projection_dropped_passives")),
    }


def _pex_summary(packet: dict[str, Any]) -> dict[str, Any]:
    metrics = packet.get("metrics") if isinstance(packet.get("metrics"), dict) else {}
    artifacts = packet.get("artifacts") if isinstance(packet.get("artifacts"), dict) else {}
    return {
        "cap_count": _int_or_none(metrics.get("pex_caps")),
        "total_cap_ff": _float_or_none(metrics.get("pex_total_cap_ff")),
        "raw_sha256": artifacts.get("raw_extracted_netlist_sha256") or artifacts.get("raw_pex_sha256"),
    }


def _post_summary(packet: dict[str, Any]) -> dict[str, Any]:
    metrics = packet.get("metrics") if isinstance(packet.get("metrics"), dict) else {}
    status = packet.get("status", "missing")
    return {
        "status": status,
        "real_simulation": status == "pass",
        "metrics": _selected_metrics(metrics),
    }


def _pvt_summary(packet: dict[str, Any]) -> dict[str, Any]:
    metrics = packet.get("metrics") if isinstance(packet.get("metrics"), dict) else {}
    return {
        "status": packet.get("status", "missing"),
        "passed_corners": _int_or_none(metrics.get("pvt_passed_corners")),
        "total_corners": _int_or_none(metrics.get("pvt_total_corners")),
        "metrics": _selected_metrics(metrics, pvt=True),
    }


def _selected_metrics(metrics: dict[str, Any], *, pvt: bool = False) -> dict[str, float]:
    keys = [
        "dcgain",
        "GBW",
        "phase_margin",
        "phase_margin_at_closest_unity",
        "Power",
        "settlingTime",
    ]
    if pvt:
        keys.extend(["pvt_min_GBW", "pvt_max_Power", "pvt_min_phase_margin", "pvt_max_settlingTime"])
    selected: dict[str, float] = {}
    for key in keys:
        value = _float_or_none(metrics.get(key))
        if value is not None:
            selected[key] = value
    return selected


def _markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# Fresh performance audit",
        "",
        f"- Schema: `{report['schema_version']}`",
        f"- Total records: {report['counts']['total_records']}",
        f"- Real post-layout passes: {report['counts']['real_post_layout_pass']}",
        f"- Proxy post-layout records: {report['counts']['proxy_post_layout']}",
        f"- PVT 3/3 passes: {report['counts']['pvt_pass_3_of_3']}",
        "",
        "| Design | Method | Closure | DRC | LVS | PEX caps | PEX fF | Post | PVT | Performance feasible |",
        "| --- | --- | --- | --- | --- | ---: | ---: | --- | --- | --- |",
    ]
    for record in report["records"]:
        post_kind = "real" if record["post_layout"]["real_simulation"] else str(record["post_layout"]["status"])
        pvt = record["pvt"]
        pvt_label = (
            f"{pvt['passed_corners']}/{pvt['total_corners']}"
            if pvt["passed_corners"] is not None and pvt["total_corners"] is not None
            else str(pvt["status"])
        )
        lines.append(
            "| "
            + " | ".join(
                [
                    f"`{record['design_id']}`",
                    f"`{record['replay_method']}`",
                    f"`{record['closure_level']}`",
                    str(record["layout"]["drc_count"]),
                    str(record["layout"]["lvs_match"]),
                    str(record["pex"]["cap_count"]),
                    _format_number(record["pex"]["total_cap_ff"]),
                    post_kind,
                    pvt_label,
                    str(record["performance_feasible"]),
                ]
            )
            + " |"
        )
    return "\n".join(lines) + "\n"


def _format_number(value: float | None) -> str:
    return "None" if value is None else f"{value:.6g}"


def _float_or_none(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_record(raw: str) -> AuditInput:
    design_id, separator, rest = raw.partition(":")
    replay_method, separator2, state_path = rest.partition(":")
    if not separator or not separator2 or not design_id or not replay_method or not state_path:
        raise argparse.ArgumentTypeError("--record must be DESIGN:METHOD:STATE_PATH")
    return AuditInput(design_id=design_id, replay_method=replay_method, state_path=Path(state_path))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build a fresh post-layout performance audit from state JSON files.")
    parser.add_argument("--record", action="append", type=_parse_record, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--stem", default="fresh_performance_audit")
    args = parser.parse_args(argv)
    report = build_performance_audit(args.record)
    written = write_performance_audit(report, args.output_root, stem=args.stem)
    print(json.dumps({name: str(path) for name, path in written.items()}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
