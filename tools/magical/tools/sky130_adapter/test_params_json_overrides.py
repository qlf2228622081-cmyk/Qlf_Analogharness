#!/usr/bin/env python3
"""Regression tests for MAGICAL JSON parameter overrides used by Sky130 cases."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "flow" / "python"))

from Params import Params  # noqa: E402


class ParamsJsonOverridesTest(unittest.TestCase):
    def test_json_can_override_routing_capacity_tables(self) -> None:
        params = Params()

        params.fromJson(
            {
                "blockSpacingFromAreaTableX": [[0.0, 1.2], [100.0, 2.4]],
                "blockSpacingFromAreaTableY": [[0.0, 0.8], [100.0, 1.6]],
                "guardRingMarginUm": 0.42,
                "smallModuleAreaThreshold": 12,
                "signalAnalogWireWidthTable": [[0, 0.08], [80, 0.12]],
                "signalAnalogViaCutsTable": [[0, 1, 1, 1], [80, 2, 1, 2]],
                "powerWireWidthTable": [[0, 0.4]],
                "powerViaCutsTable": [[0, 4, 2, 2], [80, 6, 2, 3]],
                "powerLayer": 5,
                "psubLayer": 5,
                "useGuardRing": False,
                "usePowerStripe": False,
                "usePowerCurrentFlow": False,
                "useDeviceSubGuardRing": True,
                "preserveMosBulkEqualPins": True,
                "routeMosBulkEqualBodyPins": False,
                "excludeSymNetNames": ["net31", "vb3"],
                "excludeSymInstNames": ["Leung_DFCFC2_Pin_3_M4"],
            }
        )

        self.assertEqual(params.blockSpacingFromAreaTableX, [[0.0, 1.2], [100.0, 2.4]])
        self.assertEqual(params.blockSpacingFromAreaTableY, [[0.0, 0.8], [100.0, 1.6]])
        self.assertEqual(params.guardRingMarginUm, 0.42)
        self.assertEqual(params.smallModuleAreaThreshold, 12)
        self.assertEqual(params.signalAnalogWireWidthTable, [[0, 0.08], [80, 0.12]])
        self.assertEqual(params.signalAnalogViaCutsTable, [[0, 1, 1, 1], [80, 2, 1, 2]])
        self.assertEqual(params.powerWireWidthTable, [[0, 0.4]])
        self.assertEqual(params.powerViaCutsTable, [[0, 4, 2, 2], [80, 6, 2, 3]])
        self.assertEqual(params.powerLayer, 5)
        self.assertEqual(params.psubLayer, 5)
        self.assertFalse(params.useGuardRing)
        self.assertFalse(params.usePowerStripe)
        self.assertFalse(params.usePowerCurrentFlow)
        self.assertTrue(params.useDeviceSubGuardRing)
        self.assertTrue(params.preserveMosBulkEqualPins)
        self.assertFalse(params.routeMosBulkEqualBodyPins)
        self.assertEqual(params.excludeSymNetNames, ["net31", "vb3"])
        self.assertEqual(params.excludeSymInstNames, ["Leung_DFCFC2_Pin_3_M4"])


if __name__ == "__main__":
    unittest.main()
