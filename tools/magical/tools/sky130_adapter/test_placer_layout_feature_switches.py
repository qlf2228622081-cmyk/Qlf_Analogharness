#!/usr/bin/env python3
"""Static tests for MAGICAL placement layout feature switches."""

from __future__ import annotations

import unittest
from pathlib import Path


PLACER = Path("flow/python/Placer.py")
DEVICE_GENERATOR = Path("flow/python/Device_generator.py")


class PlacerLayoutFeatureSwitchesTest(unittest.TestCase):
    def test_placer_reads_guardring_and_powerstripe_switches_from_params(self) -> None:
        text = PLACER.read_text(encoding="utf-8")

        self.assertIn("self.usePowerStripe = self.params.usePowerStripe", text)
        self.assertIn("self.useGuardRing = self.params.useGuardRing", text)
        self.assertIn("self.usePowerCurrentFlow = self.params.usePowerCurrentFlow", text)
        self.assertIn("if not self.usePowerCurrentFlow:", text)
        self.assertIn("and self.useGuardRing", text)

    def test_device_generator_can_enable_nmos_sub_guardring_from_params(self) -> None:
        text = DEVICE_GENERATOR.read_text(encoding="utf-8")

        self.assertIn("MosfetModule.SUB_GR = self.mDB.params.useDeviceSubGuardRing", text)

    def test_device_generator_does_not_route_nmos_bulk_without_sub_guardring_pin(self) -> None:
        text = DEVICE_GENERATOR.read_text(encoding="utf-8")

        self.assertIn("if not self.mDB.params.useDeviceSubGuardRing:", text)
        self.assertIn("bulkCon = []", text)


if __name__ == "__main__":
    unittest.main()
