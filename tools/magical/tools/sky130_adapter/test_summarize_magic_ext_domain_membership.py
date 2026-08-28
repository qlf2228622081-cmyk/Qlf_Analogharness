#!/usr/bin/env python3
"""Tests for Magic .ext substrate-domain membership summaries."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from summarize_magic_ext_domain_membership import summarize_ext_domain


class SummarizeMagicExtDomainMembershipTest(unittest.TestCase):
    def test_counts_substrate_net_device_terminal_roles(self) -> None:
        ext_text = (
            'substrate "anon#" 0 0 0 0 nw\n'
            'device msubckt sky130_fd_pr__nfet_01v8 10 20 11 21 l=1 w=2 "anon#" "gate" 400 0 "anon#" 10 1,2 "drain" 10 3,4\n'
            'device msubckt sky130_fd_pr__pfet_01v8 30 40 31 41 l=1 w=2 "src" "anon#" 400 0 "body" 10 1,2 "anon#" 10 3,4\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            ext_path = Path(tmp) / "case.ext"
            ext_path.write_text(ext_text, encoding="utf-8")

            report = summarize_ext_domain(ext_path, "anon#")

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["domain_net"], "anon#")
        self.assertEqual(report["device_count"], 2)
        self.assertEqual(report["devices_touching_domain"], 2)
        self.assertEqual(report["terminal_role_counts"], {"S": 1, "G": 1, "B": 1, "D": 1})
        self.assertIn("substrate_domain_touches_non_body_terminals", report["issue_codes"])
        self.assertIn("substrate_domain_touches_gate_terminals", report["issue_codes"])


if __name__ == "__main__":
    unittest.main()
