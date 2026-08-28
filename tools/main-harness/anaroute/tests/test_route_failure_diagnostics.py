#!/usr/bin/env python3
"""Source-level guard for the detailed-router failure propagation contract."""

from pathlib import Path
import unittest


class RouteFailureDiagnosticsTest(unittest.TestCase):
    def test_failed_net_returns_status_instead_of_asserting(self) -> None:
        source = (
            Path(__file__).resolve().parents[1] / "src" / "dr" / "drGridRoute.cpp"
        ).read_text(encoding="utf-8")
        failure_block = source[source.index("ROUTE_FAILURE") - 300 : source.index("ROUTE_FAILURE") + 900]

        self.assertNotIn("assert(bSuccess)", source)
        self.assertIn("return false", failure_block)
        for field in (
            "net=%s",
            "net_index=%d",
            "pin_count=%d",
            "routable_count=%d",
            "power=%d",
            "phase=%s",
            "has_sym_net=%d",
            "self_sym=%d",
            "strict_attempt=failed",
            "nonstrict_attempt=failed",
            "owner=layout_optimizer",
        ):
            self.assertIn(field, failure_block)

    def test_second_stage_requeues_unrouted_nets(self) -> None:
        source = (
            Path(__file__).resolve().parents[1] / "src" / "dr" / "drGridRoute.cpp"
        ).read_text(encoding="utf-8")
        second_stage = source[source.index("Second Stage") : source.index("return false;", source.index("Second Stage"))]

        self.assertIn("addUnroutedNetsToPQ(pq, bPower)", second_stage)


if __name__ == "__main__":
    unittest.main()
