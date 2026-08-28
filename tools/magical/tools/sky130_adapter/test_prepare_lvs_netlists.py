#!/usr/bin/env python3
"""Tests for LVS netlist preparation."""

from __future__ import annotations

import unittest

from prepare_lvs_netlists import source_to_connectivity


class PrepareLvsNetlistsTest(unittest.TestCase):
    def test_source_generic_capacitor_pins_are_flattened_for_netgen(self) -> None:
        source = [
            ".subckt top net050 vout\n",
            "C0 (net050 vout) generic_cap c=1f\n",
            ".ends top\n",
        ]

        output, saw_subckt, saw_ends = source_to_connectivity(source)

        self.assertTrue(saw_subckt)
        self.assertTrue(saw_ends)
        self.assertIn("C0 net050 vout generic_cap c=1f\n", output)
        self.assertNotIn("vout)", "".join(output))
        self.assertNotIn("(net050", "".join(output))

    def test_source_cfmom_proxy_is_omitted_for_connectivity_lvs(self) -> None:
        source = [
            ".subckt top net050 vout\n",
            "C0 (net050 vout) cfmom_2t nr=15 lr=30u w=70n\n",
            ".ends top\n",
        ]

        output, saw_subckt, saw_ends = source_to_connectivity(source)

        self.assertTrue(saw_subckt)
        self.assertTrue(saw_ends)
        self.assertNotIn("cfmom_2t", "".join(output))

    def test_source_mos_nf_two_is_expanded_for_connectivity_lvs(self) -> None:
        source = [
            ".subckt top Y A VGND\n",
            "M0 (Y A VGND VGND) sky130_fd_pr__nfet_01v8 l=150n w=1u multi=4 nf=2\n",
            ".ends top\n",
        ]

        output, saw_subckt, saw_ends = source_to_connectivity(source)

        self.assertTrue(saw_subckt)
        self.assertTrue(saw_ends)
        self.assertIn("X0_nf0 Y A VGND VGND sky130_fd_pr__nfet_01v8 w=0.5 l=0.15\n", output)
        self.assertIn("X0_nf1 Y A VGND VGND sky130_fd_pr__nfet_01v8 w=0.5 l=0.15\n", output)
        self.assertNotIn("multi=", "".join(output))
        self.assertNotIn("nf=", "".join(output))


if __name__ == "__main__":
    unittest.main()
