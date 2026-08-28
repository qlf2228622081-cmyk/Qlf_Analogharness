#!/usr/bin/env python3
"""Run explicitly separated PCS Sky130 adapter test suites."""

from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path


# Several legacy adapter tests intentionally import their sibling command-line
# modules by filename. Preserve unittest-discovery semantics when suites are
# loaded by fully qualified module name.
ADAPTER_DIR = Path(__file__).resolve().parent
if str(ADAPTER_DIR) not in sys.path:
    sys.path.insert(0, str(ADAPTER_DIR))


SUITES: dict[str, tuple[str, ...]] = {
    "production": (
        "tools.sky130_adapter.test_add_passive_identity_labels_to_gds",
        "tools.sky130_adapter.test_analyze_passive_abstraction",
        "tools.sky130_adapter.test_build_lvs_iopin",
        "tools.sky130_adapter.test_filter_gds_layers",
        "tools.sky130_adapter.test_geometry_utils",
        "tools.sky130_adapter.test_magic_pex_contract",
        "tools.sky130_adapter.test_mosfet_leaf_regressions",
        "tools.sky130_adapter.test_params_json_overrides",
        "tools.sky130_adapter.test_pcs_physical_acceptance",
        "tools.sky130_adapter.test_pin_top_port_filter",
        "tools.sky130_adapter.test_power_pin_utils",
        "tools.sky130_adapter.test_prepare_lvs_netlists",
        "tools.sky130_adapter.test_prepare_passive_aware_lvs_netlists",
        "tools.sky130_adapter.test_reconstruct_passive_identity",
        "tools.sky130_adapter.test_reextract_existing_gds",
        "tools.sky130_adapter.test_remap_gds_to_sky130",
        "tools.sky130_adapter.test_run_sky130_case_pipeline",
        "tools.sky130_adapter.test_signal_path_utils",
        "tools.sky130_adapter.test_sky130_case_pipeline_helpers",
        "tools.sky130_adapter.test_sky130_production_pin_layer_maps",
        "tools.sky130_adapter.test_strip_passive_geometry_from_gds",
        "tools.sky130_adapter.test_summarize_magic_pex",
        "tools.sky130_adapter.test_verify_passive_abstraction_packet",
        "tools.sky130_adapter.test_verify_passive_lvs_evidence",
    ),
    "setup": (
        "tools.sky130_adapter.test_generate_magical_sky130_pdk",
    ),
    "diagnostic": (
        "tools.sky130_adapter.test_add_local_power_stripe_to_gds",
        "tools.sky130_adapter.test_add_mos_route_bridges_to_gds",
        "tools.sky130_adapter.test_add_net_labels_from_gr_to_gds",
        "tools.sky130_adapter.test_collect_sky130_case_summaries",
        "tools.sky130_adapter.test_compare_mos_connectivity",
        "tools.sky130_adapter.test_diagnose_power_short_gds",
        "tools.sky130_adapter.test_diagnose_well_substrate_ext",
        "tools.sky130_adapter.test_inspect_gds_structure",
        "tools.sky130_adapter.test_prepare_native_passive_retarget_lvs",
        "tools.sky130_adapter.test_prepare_sky130_native_cap_replacement",
        "tools.sky130_adapter.test_probe_gds_element_short_subsets",
        "tools.sky130_adapter.test_probe_sky130_native_cap_gencell",
        "tools.sky130_adapter.test_probe_sky130_native_passive_capability",
        "tools.sky130_adapter.test_replace_native_cap_in_flat_gds",
        "tools.sky130_adapter.test_sky130_pin_layer_maps",
    ),
}


def modules_for(suite: str) -> tuple[str, ...]:
    if suite == "all":
        return tuple(module for name in SUITES for module in SUITES[name])
    return SUITES[suite]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=(*SUITES, "all"))
    parser.add_argument("--list", action="store_true", help="print modules without running them")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    modules = modules_for(args.suite)
    if args.list:
        print("\n".join(modules))
        return 0

    tests = unittest.defaultTestLoader.loadTestsFromNames(modules)
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(tests)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
