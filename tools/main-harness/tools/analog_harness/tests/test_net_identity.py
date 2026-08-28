from __future__ import annotations

import unittest

from tools.analog_harness.net_identity import (
    audit_router_gr_net_identity,
    canonicalize_formal_port_nets,
)


class NetIdentityCanonicalizationTest(unittest.TestCase):
    def test_canonicalizes_formal_power_and_signal_port_terminals(self) -> None:
        source = (
            ".subckt amp gnda vdda vinn vinp vout\n"
            "xm0 VOUT VINP GNDA GNDA sky130_fd_pr__nfet_01v8 l=1u w=1u\n"
            "xm1 VOUT VINN VDDA VDDA sky130_fd_pr__pfet_01v8 l=1u w=1u\n"
            "C0 VOUT GNDA 1p\n"
            "I0 net1 GNDA 10u\n"
            ".ends amp\n"
        )

        canonical, audit = canonicalize_formal_port_nets(
            source,
            "amp",
            {"vdd": "vdda", "vss": "gnda"},
        )

        self.assertIn("xm0 vout vinp gnda gnda", canonical)
        self.assertIn("xm1 vout vinn vdda vdda", canonical)
        self.assertIn("C0 vout gnda 1p", canonical)
        self.assertIn("I0 net1 gnda 10u", canonical)
        self.assertEqual(
            audit["canonical_mapping"],
            {"GNDA": "gnda", "VDDA": "vdda", "VINN": "vinn", "VINP": "vinp", "VOUT": "vout"},
        )
        self.assertEqual(audit["unresolved_split_power_nets"], [])
        self.assertEqual(audit["ambiguous_aliases"], {})
        self.assertEqual(audit["ports_with_no_connected_device_terminals"], [])
        self.assertIn("gnda", audit["casefold_equivalence_classes"])

    def test_preserves_internal_signal_without_formal_alias(self) -> None:
        source = (
            ".subckt amp gnda vdda out\n"
            "xm0 out Internal gnda gnda sky130_fd_pr__nfet_01v8 l=1u w=1u\n"
            ".ends amp\n"
        )

        canonical, audit = canonicalize_formal_port_nets(
            source,
            "amp",
            {"vdd": "vdda", "vss": "gnda"},
        )

        self.assertIn("Internal", canonical)
        self.assertNotIn("Internal", audit["canonical_mapping"])

    def test_rejects_ambiguous_non_port_case_alias(self) -> None:
        source = (
            ".subckt amp gnda vdda out\n"
            "xm0 out NetX gnda gnda sky130_fd_pr__nfet_01v8 l=1u w=1u\n"
            "xm1 out netx vdda vdda sky130_fd_pr__pfet_01v8 l=1u w=1u\n"
            ".ends amp\n"
        )

        with self.assertRaisesRegex(ValueError, "non-port terminal aliases"):
            canonicalize_formal_port_nets(
                source,
                "amp",
                {"vdd": "vdda", "vss": "gnda"},
            )

    def test_rejects_formal_ports_differing_only_by_case(self) -> None:
        source = (
            ".subckt amp gnda GNDA vdda out\n"
            "xm0 out out gnda gnda sky130_fd_pr__nfet_01v8 l=1u w=1u\n"
            ".ends amp\n"
        )

        with self.assertRaisesRegex(ValueError, "multiple formal ports"):
            canonicalize_formal_port_nets(
                source,
                "amp",
                {"vdd": "vdda", "vss": "gnda"},
            )

    def test_rejects_power_name_without_formal_port_provenance(self) -> None:
        source = (
            ".subckt amp ground supply out\n"
            "xm0 out out ground ground sky130_fd_pr__nfet_01v8 l=1u w=1u\n"
            ".ends amp\n"
        )

        with self.assertRaisesRegex(ValueError, "does not match a formal port"):
            canonicalize_formal_port_nets(
                source,
                "amp",
                {"vdd": "vdda", "vss": "gnda"},
            )

    def test_gr_audit_proves_single_power_router_identity(self) -> None:
        audit = audit_router_gr_net_identity(
            "\n".join(
                [
                    "gridStep 200",
                    "gnda 0 6 0 0 10 10 1 0",
                    "gnda 1 6 0 20 10 30 1 1",
                    "vdda 2 6 0 40 10 50 1 1",
                    "signal 3 1 0 60 10 70 0 0",
                ]
            ),
            {"vdd": "vdda", "vss": "gnda"},
        )

        self.assertEqual(audit["router_net_count"], 3)
        self.assertEqual(audit["power_pin_record_counts"]["vss"], 2)
        self.assertTrue(audit["all_power_records_marked_power"])

    def test_gr_audit_rejects_split_power_and_signal_aliases(self) -> None:
        with self.assertRaisesRegex(ValueError, "split or missing"):
            audit_router_gr_net_identity(
                "\n".join(
                    [
                        "gnda 0 6 0 0 10 10 1 1",
                        "GNDA 1 1 0 20 10 30 0 0",
                        "vdda 2 6 0 40 10 50 1 1",
                    ]
                ),
                {"vdd": "vdda", "vss": "gnda"},
            )
        with self.assertRaisesRegex(ValueError, "ordinary signal"):
            audit_router_gr_net_identity(
                "\n".join(
                    [
                        "gnda 0 6 0 0 10 10 1 1",
                        "vdda 1 6 0 20 10 30 1 1",
                        "Signal 2 1 0 40 10 50 0 0",
                        "signal 3 1 0 60 10 70 0 0",
                    ]
                ),
                {"vdd": "vdda", "vss": "gnda"},
            )


if __name__ == "__main__":
    unittest.main()
