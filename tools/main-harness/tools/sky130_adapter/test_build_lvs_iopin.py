import sys
import tempfile
import unittest
from pathlib import Path


THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from build_lvs_iopin import build_entries


class BuildLvsIoPinTest(unittest.TestCase):
    def test_signal_ports_come_from_gr_and_power_ports_keep_iopin_and_gr(self):
        raw_iopin = """\
-725 -3900 32100 33975
vdda 6 1900 32175 32100 33975
gnda 6 1900 -3900 32100 -2100
vin 1 17950 30550 26450 30650
vout 3 29950 1550 30050 15850
"""
        gr_text = """\
gridStep 200
Offset -600 -3000
symAxis 17000
vdda 0 6 7350 18350 18450 18450 1 0
vout 16 1 17950 16750 18050 17050 0 0
vout 17 1 17950 -50 18050 1450 0 0
vin 11 1 17950 30550 26450 30650 0 0
"""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            iopin_path = td_path / "raw.ioPin"
            gr_path = td_path / "case.gr"
            iopin_path.write_text(raw_iopin, encoding="utf-8")
            gr_path.write_text(gr_text, encoding="utf-8")

            entries = build_entries(
                raw_iopin=iopin_path,
                gr_file=gr_path,
                top_ports=["vdda", "gnda", "vin", "vout"],
                power_ports={"vdda", "gnda"},
            )

        self.assertEqual(
            [
                "vdda 6 1900 32175 32100 33975",
                "vdda 6 7350 18350 18450 18450",
                "gnda 6 1900 -3900 32100 -2100",
                "vin 1 17950 30550 26450 30650",
                "vout 1 17950 16750 18050 17050",
                "vout 1 17950 -50 18050 1450",
            ],
            entries,
        )

    def test_missing_signal_entries_do_not_break_power_entries(self):
        raw_iopin = """\
-10 -10 10 10
vdda 6 0 0 10 10
"""
        gr_text = """\
gridStep 200
"""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            iopin_path = td_path / "raw.ioPin"
            gr_path = td_path / "case.gr"
            iopin_path.write_text(raw_iopin, encoding="utf-8")
            gr_path.write_text(gr_text, encoding="utf-8")

            entries = build_entries(
                raw_iopin=iopin_path,
                gr_file=gr_path,
                top_ports=["vdda", "vout"],
                power_ports={"vdda"},
            )

        self.assertEqual(["vdda 6 0 0 10 10"], entries)

    def test_duplicate_power_entry_is_not_repeated(self):
        raw_iopin = """\
-10 -10 10 10
vdda 6 0 0 10 10
"""
        gr_text = """\
gridStep 200
vdda 0 6 0 0 10 10 1 0
vdda 1 6 20 0 30 10 1 0
"""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            iopin_path = td_path / "raw.ioPin"
            gr_path = td_path / "case.gr"
            iopin_path.write_text(raw_iopin, encoding="utf-8")
            gr_path.write_text(gr_text, encoding="utf-8")

            entries = build_entries(
                raw_iopin=iopin_path,
                gr_file=gr_path,
                top_ports=["vdda"],
                power_ports={"vdda"},
            )

        self.assertEqual(
            [
                "vdda 6 0 0 10 10",
                "vdda 6 20 0 30 10",
            ],
            entries,
        )


if __name__ == "__main__":
    unittest.main()
