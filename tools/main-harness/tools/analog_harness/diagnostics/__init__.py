"""Structured physical diagnostics and post-simulation trust gates."""

from .physical import (
    build_pex_graph,
    classify_netgen_lvs,
    diagnose_layout_verification,
    evaluate_post_sim_gate,
    parse_magic_drc,
)

__all__ = [
    "build_pex_graph",
    "classify_netgen_lvs",
    "diagnose_layout_verification",
    "evaluate_post_sim_gate",
    "parse_magic_drc",
]
