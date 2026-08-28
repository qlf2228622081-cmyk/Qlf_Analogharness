#!/usr/bin/env python3
"""CLI for the adaptive analog closure harness."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .adapters import supported_initialization_kinds
from .config import load_harness_config
from .controller import HarnessController
from .design_init.generator import initialize_design
from .l0_existing_l6_audit import audit_existing_l6_states, write_l0_existing_l6_audit
from .reference import ReferenceAudit
from .regression import DEFAULT_REGRESSION_MANIFEST, HarnessRegression
from .reachability import ReachabilityAudit
from .sample_admission_registry import build_sample_admission_registry, write_sample_admission_registry
from .pvt_search import PVTDirectedSearch
from .ac_search import ACDirectedSearch
from .sensitivity import OperatingPointSweep, SensitivityAudit
from .auto_close import AutoClosureRunner
from .search_benchmark import SearchBenchmarkRunner
from .sizing_candidate_manifest import prepare_sizing_candidate_replay


DEFAULT_CONFIG = "tools/analog_harness/configs/smcnr_se_2st_amp.yaml"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run or inspect the analog closure harness.")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run sizing, simulation, layout evidence collection, and feedback.")
    run.add_argument("--config", default=DEFAULT_CONFIG)
    run.add_argument("--max-candidates", type=int, default=1)
    run.add_argument("--batch-size", type=int, default=1)
    run.add_argument("--layout-budget", type=int, default=1)
    run.add_argument("--skip-layout", action="store_true")
    run.add_argument("--skip-sim", action="store_true")
    run.add_argument("--force-sizing", action="store_true", help="Ignore front-end results and call GRPO sizing first.")
    run.add_argument("--no-frontend-results", action="store_true", help="Disable front-end result reuse.")
    run.add_argument("--no-knowledge-archive", action="store_true", help="Do not update the GRPO warm-start archive.")
    run.add_argument(
        "--optimizer-backend",
        choices=("configured", "native_grpo", "analoggym_grpo", "deterministic_fallback", "random_local_search"),
        default="configured",
        help="Override optimizer.backend for this run without editing the source config.",
    )

    resume = sub.add_parser("resume", help="Resume a previous harness run from the configured run directory.")
    resume.add_argument("--config", default=DEFAULT_CONFIG)
    resume.add_argument("--max-candidates", type=int, default=1)
    resume.add_argument("--batch-size", type=int, default=1)
    resume.add_argument("--layout-budget", type=int, default=1)
    resume.add_argument("--skip-layout", action="store_true")
    resume.add_argument("--skip-sim", action="store_true")
    resume.add_argument("--force-sizing", action="store_true", help="Ignore front-end results and call GRPO sizing first.")
    resume.add_argument("--no-frontend-results", action="store_true", help="Disable front-end result reuse.")
    resume.add_argument("--no-knowledge-archive", action="store_true", help="Do not update the GRPO warm-start archive.")
    resume.add_argument(
        "--optimizer-backend",
        choices=("configured", "native_grpo", "analoggym_grpo", "deterministic_fallback", "random_local_search"),
        default="configured",
        help="Override optimizer.backend for this run without editing the source config.",
    )
    auto_close = sub.add_parser("auto-close", help="Run bounded native-GRPO performance and physical closure.")
    auto_close.add_argument("--config", default=DEFAULT_CONFIG)
    auto_close.add_argument(
        "--optimizer-backend",
        choices=("native_grpo",),
        default="native_grpo",
    )
    auto_close.add_argument("--candidate-budget", type=int)
    auto_close.add_argument("--batch-size", type=int)
    auto_close.add_argument("--layout-budget", type=int)
    auto_close.add_argument("--runtime-budget-seconds", type=float)
    auto_close.add_argument("--no-improvement-group-limit", type=int)
    auto_close.add_argument("--archive", action="store_true")
    benchmark = sub.add_parser(
        "benchmark-search",
        help="Compare native GRPO with the resumable random local-search baseline.",
    )
    benchmark.add_argument("--config", required=True)
    benchmark.add_argument(
        "--backends",
        default="random_local_search,native_grpo",
        help=(
            "Comma-separated backends; use random_local_search with native_grpo "
            "or experimental native_grpo_v2."
        ),
    )
    benchmark.add_argument("--seeds", default="152,153,154")
    benchmark.add_argument("--candidate-budget", type=int, default=16)
    benchmark.add_argument("--batch-size", type=int, default=4)
    benchmark.add_argument("--layout-budget", type=int, default=0)
    benchmark.add_argument("--max-workers", type=int, default=1)
    benchmark.add_argument("--output-dir", type=Path, required=True)

    summarize = sub.add_parser("summarize", help="Print the current run summary.")
    summarize.add_argument("--config", default=DEFAULT_CONFIG)
    regression = sub.add_parser("regression", help="Validate or execute all configured reference closures.")
    regression.add_argument("--manifest", default=str(DEFAULT_REGRESSION_MANIFEST))
    regression.add_argument("--execute", action="store_true", help="Clone and rerun each baseline candidate.")
    regression.add_argument("--design", action="append", default=[], help="Run one manifest case; repeat as needed.")
    regression.add_argument("--archive", action="store_true", help="Archive passing candidates during execution.")
    regression.add_argument(
        "--fresh-root",
        type=Path,
        help="Write isolated reruns and reports below this new directory.",
    )
    train = sub.add_parser("train-grpo", help="Prepare the GRPO warm-start long-training interface without running it.")
    train.add_argument("--config", default=DEFAULT_CONFIG)
    train.add_argument("--steps", type=int, default=300)
    init_design = sub.add_parser("init-design", help="Generate an editable harness config from a circuit netlist.")
    init_design.add_argument("--netlist", type=Path, required=True)
    init_design.add_argument("--top-cell", required=True)
    init_design.add_argument("--kind", required=True, choices=supported_initialization_kinds())
    init_design.add_argument("--source-config", type=Path)
    init_design.add_argument("--output", type=Path)
    sizing_replay = sub.add_parser(
        "prepare-sizing-replay",
        help="Validate a multi-candidate sizing manifest and export replay-ready source states.",
    )
    sizing_replay.add_argument("--manifest", type=Path, required=True)
    sizing_replay.add_argument("--output-dir", type=Path, required=True)
    l0_existing_l6 = sub.add_parser(
        "audit-existing-l6-l0",
        help="Backfill L0 ingest-contract records for existing L6 state.json files.",
    )
    l0_existing_l6.add_argument("--root", type=Path, default=Path("generated/analog_harness"))
    l0_existing_l6.add_argument("--output-dir", type=Path, required=True)
    sample_registry = sub.add_parser(
        "sample-admission-registry",
        help="Join L0/L6/graph/GRPO evidence into one sample admission table.",
    )
    sample_registry.add_argument("--l0-records-jsonl", type=Path, required=True)
    sample_registry.add_argument("--graphs-jsonl", type=Path, required=True)
    sample_registry.add_argument("--default-grpo-admission-json", type=Path)
    sample_registry.add_argument("--grpo-diagnostic-json", type=Path)
    sample_registry.add_argument("--output-dir", type=Path, required=True)
    sensitivity = sub.add_parser(
        "sensitivity",
        help="Run a pre-layout measurement audit with one-variable finite differences.",
    )
    sensitivity.add_argument("--config", default=DEFAULT_CONFIG)
    sensitivity.add_argument("--variables", help="Comma-separated sizing variable names.")
    sensitivity.add_argument("--fraction", type=float, default=0.1)
    sensitivity.add_argument("--base-candidate")
    op_sweep = sub.add_parser(
        "op-sweep",
        help="Scan common-mode voltage and bias current for valid DC operating points.",
    )
    op_sweep.add_argument("--config", default=DEFAULT_CONFIG)
    op_sweep.add_argument("--vcm-values", help="Comma-separated common-mode voltages in V.")
    op_sweep.add_argument("--bias-values", help="Comma-separated bias currents in uA.")
    op_sweep.add_argument("--base-candidate")
    reference = sub.add_parser(
        "reference-audit",
        help="Compare one sizing point across documented reference measurement conditions.",
    )
    reference.add_argument("--config", default=DEFAULT_CONFIG)
    reference.add_argument("--base-candidate")
    reachability = sub.add_parser(
        "reachability",
        help="Search a configured sizing envelope under hard non-objective constraints.",
    )
    reachability.add_argument("--config", default=DEFAULT_CONFIG)
    reachability.add_argument("--base-candidate")
    pvt_search = sub.add_parser(
        "pvt-search",
        help="Run a configured directed pre-layout PVT sizing search.",
    )
    pvt_search.add_argument("--config", default=DEFAULT_CONFIG)
    pvt_search.add_argument("--base-candidate")
    ac_search = sub.add_parser(
        "ac-search",
        help="Run a directed nominal-AC-only sizing screen before transient/PVT promotion.",
    )
    ac_search.add_argument("--config", default=DEFAULT_CONFIG)
    ac_search.add_argument("--base-candidate")
    ac_search.add_argument(
        "--coupled-points",
        help="JSON file containing explicit AC-search stages; replaces configured grid stages.",
    )
    ac_search.add_argument(
        "--upper-bound",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="Temporary legal upper bound for a sizing variable; repeatable.",
    )
    preflight = sub.add_parser(
        "preflight-candidate",
        help="Run one controlled candidate through pre-layout nominal and PVT only.",
    )
    preflight.add_argument("--config", default=DEFAULT_CONFIG)
    preflight.add_argument("--source-state", required=True)
    preflight.add_argument("--set", action="append", default=[], help="Sizing override NAME=VALUE; repeatable.")
    preflight.add_argument(
        "--allow-source-contract-change",
        action="store_true",
        help="Reuse sizing across an explicitly audited measurement-contract change.",
    )
    preflight.add_argument(
        "--skip-pvt",
        action="store_true",
        help="Screen nominal pre-layout transient first; do not treat this as PVT qualification.",
    )
    preflight.add_argument("--no-knowledge-archive", action="store_true")
    promote = sub.add_parser(
        "promote-candidate",
        help="Run layout, extraction, post-layout simulation, and PVT for an existing candidate.",
    )
    promote.add_argument("--config", default=DEFAULT_CONFIG)
    promote.add_argument("--candidate", required=True)
    promote.add_argument("--skip-passive-probe", action="store_true")
    promote.add_argument("--skip-pvt", action="store_true")
    promote.add_argument("--no-knowledge-archive", action="store_true")
    controlled = sub.add_parser(
        "run-candidate",
        help="Clone an existing candidate, apply sizing overrides, and run the full closure path.",
    )
    controlled.add_argument("--config", default=DEFAULT_CONFIG)
    controlled.add_argument("--base-candidate", required=True)
    controlled.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="Sizing override; repeat for multiple values.",
    )
    controlled.add_argument("--no-knowledge-archive", action="store_true")
    isolated = sub.add_parser(
        "promote-source-candidate",
        help="Clone sizing from an external candidate state and run a fresh full closure path.",
    )
    isolated.add_argument("--config", default=DEFAULT_CONFIG)
    isolated.add_argument("--source-state", type=Path, required=True)
    isolated.add_argument(
        "--allow-source-contract-change",
        action="store_true",
        help="Reuse sizing across an explicitly audited measurement-contract change.",
    )
    isolated.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="Optional sizing override; repeat for multiple values.",
    )
    isolated.add_argument(
        "--skip-sim",
        action="store_true",
        help="Reuse exact sizing for layout/DRC/LVS/PEX without pre/post simulation.",
    )
    isolated.add_argument("--no-knowledge-archive", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.command == "init-design":
        summary = initialize_design(
            netlist=args.netlist,
            top_cell=args.top_cell,
            kind=args.kind,
            source_config=args.source_config,
            output=args.output,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "prepare-sizing-replay":
        summary = prepare_sizing_candidate_replay(args.manifest, output_dir=args.output_dir)
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "audit-existing-l6-l0":
        audit = audit_existing_l6_states(args.root)
        outputs = write_l0_existing_l6_audit(audit, args.output_dir)
        print(json.dumps({"status": "pass", "counts": audit["counts"], "outputs": outputs}, indent=2, sort_keys=True))
        return 0
    if args.command == "sample-admission-registry":
        registry = build_sample_admission_registry(
            l0_records_jsonl=args.l0_records_jsonl,
            graphs_jsonl=args.graphs_jsonl,
            default_grpo_admission_json=args.default_grpo_admission_json,
            grpo_diagnostic_json=args.grpo_diagnostic_json,
        )
        outputs = write_sample_admission_registry(registry, args.output_dir)
        print(json.dumps({"status": "pass", "counts": registry["counts"], "outputs": outputs}, indent=2, sort_keys=True))
        return 0
    if args.command == "regression":
        summary = HarnessRegression(args.manifest).run(
            execute=bool(args.execute),
            designs=list(args.design),
            archive_good_models=bool(args.archive),
            fresh_root=args.fresh_root,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0 if summary["status"] == "pass" else 1
    config = load_harness_config(Path(args.config))
    if args.command == "benchmark-search":
        summary = SearchBenchmarkRunner(config, args.output_dir).run(
            backends=[item.strip() for item in args.backends.split(",") if item.strip()],
            seeds=[int(item.strip()) for item in args.seeds.split(",") if item.strip()],
            candidate_budget=args.candidate_budget,
            batch_size=args.batch_size,
            layout_budget=args.layout_budget,
            max_workers=args.max_workers,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return {
            "benchmark_complete": 0,
            "partially_complete": 2,
            "infrastructure_blocked": 3,
            "invalid_comparison": 4,
        }[summary["completion_status"]]
    if args.command == "auto-close":
        config.data.setdefault("optimizer", {})["backend"] = args.optimizer_backend
        summary = AutoClosureRunner(config).run(
            candidate_budget=args.candidate_budget,
            batch_size=args.batch_size,
            layout_budget=args.layout_budget,
            runtime_budget_seconds=args.runtime_budget_seconds,
            no_improvement_group_limit=args.no_improvement_group_limit,
            archive_good_models=bool(args.archive),
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0 if summary.get("termination_reason") == "joint_acceptance_reached" else 2
    if args.command in {"run", "resume"} and args.optimizer_backend != "configured":
        config.data.setdefault("optimizer", {})["backend"] = args.optimizer_backend
        if args.optimizer_backend == "native_grpo" and (args.batch_size < 2 or args.max_candidates < 2):
            parser_error = "native_grpo requires --batch-size >= 2 and --max-candidates >= 2"
            raise ValueError(parser_error)
    if args.command == "sensitivity":
        variables = None
        if args.variables:
            variables = [value.strip() for value in args.variables.split(",") if value.strip()]
        summary = SensitivityAudit(config).run(
            variables=variables,
            fraction=args.fraction,
            base_candidate=args.base_candidate,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "op-sweep":
        summary = OperatingPointSweep(config).run(
            vcm_values=_float_csv(args.vcm_values),
            bias_values_ua=_float_csv(args.bias_values),
            base_candidate=args.base_candidate,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "reference-audit":
        summary = ReferenceAudit(config).run(base_candidate=args.base_candidate)
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "reachability":
        summary = ReachabilityAudit(config).run(base_candidate=args.base_candidate)
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "pvt-search":
        summary = PVTDirectedSearch(config).run(base_candidate=args.base_candidate)
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "ac-search":
        for name, value in _sizing_overrides(args.upper_bound).items():
            variable = next(
                (item for item in config.data.get("sizing_variables", []) if item.get("name") == name),
                None,
            )
            if not isinstance(variable, dict):
                raise ValueError(f"unknown sizing variable for --upper-bound: {name}")
            if float(value) < float(variable["min"]):
                raise ValueError(f"upper bound below minimum for {name}")
            variable["max"] = value
        stages_override = None
        if args.coupled_points:
            stages_override = json.loads(Path(args.coupled_points).read_text(encoding="utf-8"))
            if not isinstance(stages_override, list):
                raise ValueError("--coupled-points must contain a JSON list of stage mappings")
        summary = ACDirectedSearch(config).run(
            base_candidate=args.base_candidate,
            stages_override=stages_override,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "preflight-candidate":
        if args.skip_pvt:
            config.data.setdefault("simulation", {})["run_pre_layout_pvt"] = False
        summary = HarnessController(config).run_candidate_from_state(
            Path(args.source_state),
            _sizing_overrides(args.set),
            archive_good_models=not bool(args.no_knowledge_archive),
            layout_budget=0,
            allow_contract_change=bool(args.allow_source_contract_change),
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "promote-candidate":
        summary = HarnessController(config).promote_candidate(
            args.candidate,
            run_passive_probe=not bool(args.skip_passive_probe),
            run_pvt=not bool(args.skip_pvt),
            archive_good_models=not bool(args.no_knowledge_archive),
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "run-candidate":
        summary = HarnessController(config).run_candidate_from_base(
            args.base_candidate,
            _sizing_overrides(args.set),
            archive_good_models=not bool(args.no_knowledge_archive),
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.command == "promote-source-candidate":
        summary = HarnessController(config).run_candidate_from_state(
            args.source_state,
            _sizing_overrides(args.set),
            archive_good_models=not bool(args.no_knowledge_archive),
            skip_sim=bool(args.skip_sim),
            allow_contract_change=bool(args.allow_source_contract_change),
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    controller = HarnessController(config)
    if args.command in {"run", "resume"}:
        summary = controller.run(
            max_candidates=max(1, args.max_candidates),
            batch_size=max(1, args.batch_size),
            layout_budget=max(0, args.layout_budget),
            skip_layout=bool(args.skip_layout),
            skip_sim=bool(args.skip_sim),
            use_frontend_results=not bool(args.no_frontend_results),
            force_sizing=bool(args.force_sizing),
            archive_good_models=not bool(args.no_knowledge_archive),
        )
    elif args.command == "summarize":
        summary = controller.summarize()
    elif args.command == "train-grpo":
        summary = controller.prepare_grpo_training(steps=max(1, args.steps))
    else:  # pragma: no cover
        raise AssertionError(args.command)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


def _float_csv(raw: str | None) -> list[float] | None:
    if not raw:
        return None
    return [float(value.strip()) for value in raw.split(",") if value.strip()]


def _sizing_overrides(items: list[str]) -> dict[str, float]:
    overrides: dict[str, float] = {}
    for item in items:
        name, separator, raw_value = item.partition("=")
        if not separator or not name.strip() or not raw_value.strip():
            raise ValueError(f"invalid --set value {item!r}; expected NAME=VALUE")
        overrides[name.strip()] = float(raw_value)
    return overrides


if __name__ == "__main__":
    raise SystemExit(main())
