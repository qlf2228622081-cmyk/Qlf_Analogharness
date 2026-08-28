#!/usr/bin/env python3
"""Tests for MAGICAL netlist parsing around MOS terminals equal to bulk."""

from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
DESIGN_DB_PATH = REPO_ROOT / "flow/python/DesignDB.py"


def load_design_db_module():
    sys.modules.setdefault("magicalFlow", types.SimpleNamespace(DesignDB=lambda: object()))
    spec = importlib.util.spec_from_file_location("DesignDB_under_test", DESIGN_DB_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {DESIGN_DB_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeInst:
    def __init__(self, reference: str, pins: list[str]) -> None:
        self.reference = reference
        self.pins = pins


class DesignDbBulkEqualPinsTest(unittest.TestCase):
    def test_records_nmos_source_equal_bulk_without_dropping_source_pin(self) -> None:
        design_db = load_design_db_module()
        parser = design_db.Netlist_parser(None)
        inst = FakeInst("sky130_fd_pr__nfet_01v8", ["d", "g", "gnda", "gnda"])

        parser.intra_devcon(inst)

        self.assertEqual(inst.bulkCon, [2])
        self.assertEqual(inst.pins[2], "gnda")

    def test_default_behavior_removes_pmos_source_when_source_equals_bulk(self) -> None:
        design_db = load_design_db_module()
        parser = design_db.Netlist_parser(None)
        inst = FakeInst("sky130_fd_pr__pfet_01v8", ["d", "g", "net31", "net31"])

        parser.intra_devcon(inst)

        self.assertEqual(inst.bulkCon, [2])
        self.assertIsNone(inst.pins[2])

    def test_preserve_bulk_equal_pins_keeps_pmos_source_pin(self) -> None:
        design_db = load_design_db_module()
        parser = design_db.Netlist_parser(None, preserve_mos_bulk_equal_pins=True)
        inst = FakeInst("sky130_fd_pr__pfet_01v8", ["d", "g", "net31", "net31"])

        parser.intra_devcon(inst)

        self.assertEqual(inst.bulkCon, [2])
        self.assertEqual(inst.pins[2], "net31")
        self.assertTrue(inst.routeBulkEqualBodyPin)

    def test_can_preserve_source_but_skip_bulk_equal_body_route_pin(self) -> None:
        design_db = load_design_db_module()
        parser = design_db.Netlist_parser(
            None,
            preserve_mos_bulk_equal_pins=True,
            route_mos_bulk_equal_body_pins=False,
        )
        inst = FakeInst("sky130_fd_pr__pfet_01v8", ["d", "g", "net31", "net31"])

        parser.intra_devcon(inst)

        self.assertEqual(inst.bulkCon, [2])
        self.assertEqual(inst.pins[2], "net31")
        self.assertFalse(inst.routeBulkEqualBodyPin)


if __name__ == "__main__":
    unittest.main()
