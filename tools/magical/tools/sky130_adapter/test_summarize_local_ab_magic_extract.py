#!/usr/bin/env python3
"""Tests for local A/B Magic extraction summaries."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from summarize_local_ab_magic_extract import summarize_run


class SummarizeLocalAbMagicExtractTest(unittest.TestCase):
    def test_summarizes_short_and_substrate_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case_dir = root / "baseline"
            case_dir.mkdir()
            log = case_dir / "magic_extract.log"
            ext = case_dir / "demo.ext"
            log.write_text('Warning:  Ports "vdda" and "gnda" are electrically shorted.\n', encoding="utf-8")
            ext.write_text('substrate "vdda"\nequiv "vdda" "gnda"\n', encoding="utf-8")
            summary = root / "run_summary.json"
            summary.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "magic_log": str(log),
                                "magic_ext": str(ext),
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            result = summarize_run(summary, vdd="vdda", vss="gnda")

            self.assertEqual(result["cases"][0]["variant"], "baseline")
            self.assertTrue(result["cases"][0]["log_has_vdd_vss_short"])
            self.assertTrue(result["cases"][0]["ext_has_vdd_vss_equiv"])
            self.assertTrue(result["cases"][0]["ext_substrate_on_vdd"])
            self.assertIn("vdda_gnda_short_persists_in_all_cases", result["issue_codes"])


if __name__ == "__main__":
    unittest.main()
