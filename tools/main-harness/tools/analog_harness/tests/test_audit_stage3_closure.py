from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.audit_stage3_closure import _lvs_summary


class Stage3ClosureAuditTest(unittest.TestCase):
    def test_lvs_summary_preserves_connectivity_property_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            report = Path(tmpdir) / "lvs_result_summary.md"
            report.write_text(
                """# LVS Result Summary

- LVS status: **FAIL**
- Circuits match uniquely: yes
- Netlists match uniquely: yes
- Property mismatch detected: yes

| Metric | Source | Extracted |
| --- | --- | --- |
| Devices | 25 | 25 |
| Nets | 21 | 21 |
""",
                encoding="utf-8",
            )

            result = _lvs_summary(report)

        self.assertEqual(result["netgen_status"], "FAIL")
        self.assertTrue(result["circuits_match_uniquely"])
        self.assertTrue(result["netlists_match_uniquely"])
        self.assertTrue(result["property_mismatch"])
        self.assertEqual(result["device_counts"], (25, 25))
        self.assertEqual(result["net_counts"], (21, 21))


if __name__ == "__main__":
    unittest.main()
