#!/usr/bin/env python3
"""Regression tests for filtering generated MAGICAL symmetry-net constraints."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType


REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "flow" / "python"))
for module_name in ("magicalFlow", "S3DET", "ConstGenPy"):
    sys.modules.setdefault(module_name, ModuleType(module_name))

from Constraint import filter_symmetry_file, filter_symnet_file  # noqa: E402


class ConstraintSymNetFilterTest(unittest.TestCase):
    def test_filter_symmetry_file_removes_pair_and_self_constraints_by_inst_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sym = Path(tmp) / "top.sym"
            sym.write_text(
                "\n".join(
                    [
                        "top_M9 top_M8",
                        "top_M21 top_M20",
                        "top_M4",
                        "",
                    ]
                ),
                encoding="utf-8",
            )

            removed = filter_symmetry_file(sym, ["top_M9", "top_M4"])

            self.assertEqual(removed, ["top_M9 top_M8", "top_M4"])
            self.assertEqual(sym.read_text(encoding="utf-8"), "top_M21 top_M20\n")

    def test_filter_removes_single_and_pair_constraints_by_net_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            symnet = Path(tmp) / "top.symnet"
            symnet.write_text(
                "\n".join(
                    [
                        "net063 dm_2",
                        "vinp vinn",
                        "net31",
                        "vb3 vb4",
                        "",
                    ]
                ),
                encoding="utf-8",
            )

            removed = filter_symnet_file(symnet, ["net31", "vb3"])

            self.assertEqual(removed, ["net31", "vb3 vb4"])
            self.assertEqual(symnet.read_text(encoding="utf-8"), "net063 dm_2\nvinp vinn\n")

    def test_filter_is_noop_for_empty_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            symnet = Path(tmp) / "top.symnet"
            symnet.write_text("net31\n", encoding="utf-8")

            removed = filter_symnet_file(symnet, [])

            self.assertEqual(removed, [])
            self.assertEqual(symnet.read_text(encoding="utf-8"), "net31\n")


if __name__ == "__main__":
    unittest.main()
