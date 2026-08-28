"""Read committed candidate evidence and classify post-layout label validity."""

from __future__ import annotations

import argparse
import gzip
import json
import math
import subprocess
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "post_layout_validity_audit.v1"
_REQUIRED_ARTIFACTS = (
    "source_netlist",
    "raw_pex_netlist",
    "post_hybrid_netlist",
    "pre_ac_testbench",
    "post_ac_testbench",
    "pre_ac_log",
    "post_ac_log",
    "post_ac_sweep",
)


def audit_revision(
    revision: str, candidate_paths: list[str], repo_root: Path
) -> dict[str, Any]:
    """Audit explicit candidate directories stored at a Git *revision*.

    The function only reads Git objects.  It intentionally does not read a
    matching working-tree path, because an audit must be tied to a commit.
    """
    resolved_revision = _git_text(repo_root, "rev-parse", "--verify", f"{revision}^{{commit}}").strip()
    records = [
        _audit_candidate(resolved_revision, _clean_candidate_path(path), repo_root)
        for path in candidate_paths
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "revision": resolved_revision,
        "requested_revision": revision,
        "records": records,
        "counts": {
            classification: sum(record["classification"] == classification for record in records)
            for classification in ("trusted", "needs_diagnosis", "missing_evidence")
        },
    }


def write_audit_report(report: dict[str, Any], json_path: Path, markdown_path: Path) -> None:
    """Write deterministic report formats outside historical evidence trees."""
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    rows = [
        "# Post-layout validity audit",
        "",
        f"- Git revision: `{report['revision']}`",
        "- Scope: read-only committed-evidence audit; it does not establish performance feasibility.",
        "",
        "| Design | Candidate | Classification | Reasons |",
        "| --- | --- | --- | --- |",
    ]
    for record in report["records"]:
        reasons = ", ".join(record["reason_codes"]) or "—"
        rows.append(
            f"| {record['design_id']} | {record['candidate_id']} | {record['classification']} | {reasons} |"
        )
    markdown_path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def _audit_candidate(revision: str, candidate_path: str, repo_root: Path) -> dict[str, Any]:
    paths = _tree_paths(repo_root, revision, candidate_path)
    state_path = f"{candidate_path}/state.json"
    if state_path not in paths:
        return {
            "candidate_path": candidate_path,
            "candidate_id": Path(candidate_path).name,
            "design_id": Path(candidate_path).parent.name,
            "classification": "missing_evidence",
            "reason_codes": ["state_json_missing"],
            "artifact_paths": {},
            "missing_artifacts": list(_REQUIRED_ARTIFACTS),
        }
    state = json.loads(_blob_text(repo_root, revision, state_path))
    evidence = {item.get("stage"): item for item in state.get("evidence", [])}
    pre = evidence.get("pre_sim", {})
    post = evidence.get("post_sim", {})
    pre_artifacts = pre.get("artifacts", {})
    post_artifacts = post.get("artifacts", {})
    artifact_paths = _artifact_paths(paths, candidate_path)
    missing = [name for name in _REQUIRED_ARTIFACTS if not artifact_paths[name]]
    source_current_count = _internal_current_source_count(
        repo_root,
        revision,
        [f"{candidate_path}/{path}" for path in artifact_paths["source_netlist"]],
    )
    post_hybrid_current_count = _internal_current_source_count(
        repo_root,
        revision,
        [f"{candidate_path}/{path}" for path in artifact_paths["post_hybrid_netlist"]],
    )
    reason_codes: list[str] = []
    if not pre or not post:
        reason_codes.append("pre_or_post_state_evidence_missing")
    if pre_artifacts.get("measurement_contract") != post_artifacts.get("measurement_contract"):
        reason_codes.append("measurement_contract_mismatch")
    if pre_artifacts.get("simulation_template") != post_artifacts.get("simulation_template"):
        reason_codes.append("simulation_template_mismatch")
    if missing:
        reason_codes.append("required_raw_evidence_missing")
    if source_current_count > 0 and post_hybrid_current_count == 0:
        reason_codes.append("source_current_overlay_missing")
    post_metrics = post.get("metrics", {})
    sweep_upper_bound = _sweep_upper_bound(
        repo_root,
        revision,
        [f"{candidate_path}/{path}" for path in artifact_paths["post_ac_sweep"]],
    )
    post_gbw = _number(post_metrics.get("GBW"))
    if sweep_upper_bound is not None and post_gbw is not None and math.isclose(
        post_gbw, sweep_upper_bound, rel_tol=1e-9, abs_tol=1e-12
    ):
        reason_codes.append("gbw_at_sweep_upper_bound")
    reason_codes.extend(_pre_post_discontinuities(pre.get("metrics", {}), post_metrics))
    classification = (
        "missing_evidence"
        if missing or not pre or not post
        else "needs_diagnosis"
        if reason_codes
        else "trusted"
    )
    return {
        "candidate_path": candidate_path,
        "candidate_id": str(state.get("candidate_id", Path(candidate_path).name)),
        "design_id": str(state.get("design_id", Path(candidate_path).parent.name)),
        "classification": classification,
        "reason_codes": sorted(set(reason_codes)),
        "artifact_paths": artifact_paths,
        "missing_artifacts": missing,
        "measurement_contract": {
            "pre_layout": pre_artifacts.get("measurement_contract"),
            "post_layout": post_artifacts.get("measurement_contract"),
        },
        "simulation_template": {
            "pre_layout": pre_artifacts.get("simulation_template"),
            "post_layout": post_artifacts.get("simulation_template"),
        },
        "ac_sweep_upper_bound_hz": sweep_upper_bound,
        "source_internal_current_count": source_current_count,
        "post_hybrid_internal_current_count": post_hybrid_current_count,
        "pre_metrics": _key_metrics(pre.get("metrics", {})),
        "post_metrics": _key_metrics(post_metrics),
    }


def _artifact_paths(paths: list[str], candidate_path: str) -> dict[str, list[str]]:
    relative = lambda path: path.removeprefix(candidate_path + "/")
    selected = {
        "source_netlist": [
            relative(path)
            for path in paths
            if "/case/" in path and path.endswith(".sp") and ".layout_mos_only." not in path
        ],
        "raw_pex_netlist": [relative(path) for path in paths if "/layout/" in path and path.endswith("_extracted.raw.spice")],
        "post_hybrid_netlist": [relative(path) for path in paths if "/sim/post_layout/" in path and "hybrid_passives" in path and path.endswith(".spice")],
        "pre_ac_testbench": [relative(path) for path in paths if "/sim/pre_layout/" in path and path.endswith("ACDC.cir")],
        "post_ac_testbench": [relative(path) for path in paths if "/sim/post_layout/" in path and path.endswith("ACDC.cir")],
        "pre_ac_log": [relative(path) for path in paths if "/sim/pre_layout/" in path and _is_ac_log(path)],
        "post_ac_log": [relative(path) for path in paths if "/sim/post_layout/" in path and _is_ac_log(path)],
        "post_ac_sweep": [relative(path) for path in paths if "/sim/post_layout/" in path and path.endswith("ACDC_SWEEP")],
    }
    return {name: sorted(values) for name, values in selected.items()}


def _is_ac_log(path: str) -> bool:
    return path.endswith("ACDC.log") or path.endswith("ACDC.log.gz")


def _sweep_upper_bound(repo_root: Path, revision: str, paths: list[str]) -> float | None:
    if not paths:
        return None
    text = _blob_text(repo_root, revision, paths[0])
    frequencies: list[float] = []
    for line in text.splitlines():
        tokens = line.split()
        if not tokens:
            continue
        value = _number(tokens[0])
        if value is not None:
            frequencies.append(value)
    return max(frequencies) if frequencies else None


def _internal_current_source_count(repo_root: Path, revision: str, paths: list[str]) -> int:
    """Count independent I-elements in the first top-level subcircuit blob."""
    if not paths:
        return 0
    active = False
    count = 0
    for line in _blob_text(repo_root, revision, paths[0]).splitlines():
        tokens = line.split()
        if not tokens or tokens[0].startswith("*"):
            continue
        directive = tokens[0].lower()
        if directive == ".subckt":
            active = True
            continue
        if directive == ".ends" and active:
            break
        if active and directive.startswith("i"):
            count += 1
    return count


def _pre_post_discontinuities(pre_metrics: dict[str, Any], post_metrics: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    pre_gain = _number(pre_metrics.get("dcgain"))
    post_gain = _number(post_metrics.get("dcgain"))
    if pre_gain is not None and post_gain is not None and abs(post_gain - pre_gain) >= 20.0:
        reasons.append("dcgain_pre_post_discontinuity")
    pre_gbw = _number(pre_metrics.get("GBW"))
    post_gbw = _number(post_metrics.get("GBW"))
    if pre_gbw is not None and post_gbw is not None and min(pre_gbw, post_gbw) > 0:
        if max(pre_gbw, post_gbw) / min(pre_gbw, post_gbw) >= 10.0:
            reasons.append("gbw_pre_post_discontinuity")
    return reasons


def _key_metrics(metrics: dict[str, Any]) -> dict[str, float]:
    return {key: value for key in ("dcgain", "GBW", "phase_margin", "Power", "settlingTime") if (value := _number(metrics.get(key))) is not None}


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _tree_paths(repo_root: Path, revision: str, candidate_path: str) -> list[str]:
    output = _git_text(repo_root, "ls-tree", "-r", "--name-only", revision, "--", candidate_path)
    return [line for line in output.splitlines() if line]


def _blob_text(repo_root: Path, revision: str, relative_path: str) -> str:
    data = _git_bytes(repo_root, "show", f"{revision}:{relative_path}")
    if relative_path.endswith(".gz"):
        data = gzip.decompress(data)
    return data.decode("utf-8", errors="replace")


def _git_text(repo_root: Path, *args: str) -> str:
    return _git_bytes(repo_root, *args).decode("utf-8", errors="strict")


def _git_bytes(repo_root: Path, *args: str) -> bytes:
    result = subprocess.run(
        ["git", *args], cwd=repo_root, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace").strip())
    return result.stdout


def _clean_candidate_path(path: str) -> str:
    clean = path.strip().strip("/")
    if not clean or clean == "." or ".." in Path(clean).parts:
        raise ValueError(f"unsafe candidate path: {path!r}")
    return clean


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="Git commit or ref to audit")
    parser.add_argument("--candidate", action="append", required=True, help="candidate directory relative to repo root")
    parser.add_argument("--output-dir", required=True, type=Path, help="directory for report.json and report.md")
    parser.add_argument("--repo-root", default=Path.cwd(), type=Path, help="repository containing the revision")
    args = parser.parse_args(argv)
    report = audit_revision(args.revision, args.candidate, args.repo_root)
    write_audit_report(report, args.output_dir / "report.json", args.output_dir / "report.md")
    print(json.dumps(report["counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
