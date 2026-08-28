#!/usr/bin/env python3
"""Static regression checks for MAGICAL PnR psub router binding."""

from __future__ import annotations

import unittest
from pathlib import Path


PNR = Path("flow/python/PnR.py")


class PnrPsubRouterNetBindingTest(unittest.TestCase):
    def test_synthetic_psub_pin_uses_router_net_index(self) -> None:
        text = PNR.read_text(encoding="utf-8")

        self.assertIn("router.addPin2Net(pinName[netIdx]['sub'], routerNetIdx)", text)
        self.assertNotIn("router.addPin2Net(pinName[netIdx]['sub'], netIdx)", text)


if __name__ == "__main__":
    unittest.main()
