#!/usr/bin/env python3
"""Tests for Magic .ext naming probe summaries."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from summarize_magic_ext_naming_probes import summarize_probes


class SummarizeMagicExtNamingProbesTest(unittest.TestCase):
    def test_label_only_reveals_anonymous_vdd_vss_equivalence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            no_pin = root / "no_pin"
            label_only = root / "label_only"
            no_pin.mkdir()
            label_only.mkdir()
            (no_pin / "case.ext").write_text(
                'substrate "w_n115_n75#" 0 0 -115 -75 nw\n',
                encoding="utf-8",
            )
            (label_only / "case.ext").write_text(
                'substrate "gnda" 0 0 -115 -75 nw\n'
                'equiv "gnda" "vdda"\n',
                encoding="utf-8",
            )

            report = summarize_probes({"no_pin": no_pin, "label_only": label_only}, "vdda", "gnda")

            self.assertEqual(report["status"], "fail")
            self.assertIn("label_only_reveals_anonymous_vdd_vss_equiv", report["issue_codes"])
            self.assertFalse(report["cases"]["no_pin"]["has_vdd_vss_equiv"])
            self.assertTrue(report["cases"]["label_only"]["has_vdd_vss_equiv"])
            self.assertEqual(report["cases"]["no_pin"]["substrate_nets"], ["w_n115_n75#"])


if __name__ == "__main__":
    unittest.main()
