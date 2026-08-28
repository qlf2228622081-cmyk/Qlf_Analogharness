#!/usr/bin/env python3
"""Tests for minimal power/ground semantic extraction summaries."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from summarize_minimal_power_semantics import summarize_case, summarize_cases


class SummarizeMinimalPowerSemanticsTest(unittest.TestCase):
    def test_summarizes_clean_power_ground_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            case_dir = Path(tmp) / "clean"
            case_dir.mkdir()
            (case_dir / "demo.ext").write_text(
                'port "vdda" 1 0 0 1 1 m1\n'
                'port "gnda" 2 2 0 3 1 m1\n'
                'node "vdda" 0 1 0 0 m1\n'
                'substrate "gnda" 0 0 0 0 m1\n',
                encoding="utf-8",
            )
            (case_dir / "magic_create_extract.log").write_text("", encoding="utf-8")
            (case_dir / "demo.spice").write_text(
                ".subckt demo vdda gnda\nC0 vdda gnda 1f\n.ends\n",
                encoding="utf-8",
            )

            summary = summarize_case("clean", case_dir)

            self.assertEqual(summary["status"], "pass")
            self.assertFalse(summary["has_vdd_vss_equiv"])
            self.assertEqual(summary["substrate_nets"], ["gnda"])

    def test_flags_equiv_and_short_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            case_dir = Path(tmp) / "bad"
            case_dir.mkdir()
            (case_dir / "demo.ext").write_text('equiv "vdda" "gnda"\n', encoding="utf-8")
            (case_dir / "magic_create_extract.log").write_text(
                'Warning:  Ports "vdda" and "gnda" are electrically shorted.\n',
                encoding="utf-8",
            )

            summary = summarize_cases([("bad", case_dir)])

            self.assertEqual(summary["status"], "fail")
            self.assertIn("minimal_case_vdd_vss_equiv", summary["issue_codes"])
            self.assertIn("minimal_case_magic_short_warning", summary["issue_codes"])

    def test_expected_fail_collision_is_recorded_without_failing_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            case_dir = Path(tmp) / "bad_control"
            case_dir.mkdir()
            (case_dir / "demo.ext").write_text('equiv "vdda" "gnda"\n', encoding="utf-8")
            (case_dir / "magic_create_extract.log").write_text(
                'Warning:  Ports "vdda" and "gnda" are electrically shorted.\n',
                encoding="utf-8",
            )

            summary = summarize_cases([("bad_control", case_dir, True)])

            self.assertEqual(summary["status"], "pass")
            self.assertIn("expected_fail_control_reproduced_vdd_vss_equiv", summary["issue_codes"])
            self.assertTrue(summary["cases"][0]["expected_fail"])


if __name__ == "__main__":
    unittest.main()
