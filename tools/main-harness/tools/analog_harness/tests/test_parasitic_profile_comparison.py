from __future__ import annotations

import unittest
from pathlib import Path

from tools.analog_harness.parasitic_profile_comparison import (
    build_profile_comparison,
    discover_profile_metrics,
    write_profile_comparison,
)


class ParasiticProfileComparisonTest(unittest.TestCase):
    def test_discovers_profile_metrics_and_builds_flat_comparison(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        profile_root = _profile_root(repo_root)

        metric_paths = discover_profile_metrics(profile_root)
        comparison = build_profile_comparison(metric_paths)

        self.assertEqual(set(metric_paths), {"leaky_smoke_test", "no_total_cap_leakage", "structure_only"})
        self.assertEqual(comparison["schema_version"], "parasitic_profile_comparison.v1")
        self.assertEqual(comparison["counts"]["profiles"], 3)
        self.assertEqual(comparison["counts"]["rows"], 27)
        self.assertEqual(
            comparison["counts"]["profiles_by_default_order"],
            ["no_total_cap_leakage", "structure_only", "leaky_smoke_test"],
        )

        rows = comparison["rows"]
        no_leak_ridge_total = [
            row
            for row in rows
            if row["feature_profile"] == "no_total_cap_leakage"
            and row["model"] == "ridge_regression"
            and row["target"] == "total_cap_ff"
        ][0]
        self.assertAlmostEqual(no_leak_ridge_total["mae"], 33.939786346081966)
        self.assertEqual(no_leak_ridge_total["feature_count"], 12)
        self.assertEqual(no_leak_ridge_total["excluded_feature_count"], 5)

        structure_ridge_total = [
            row
            for row in rows
            if row["feature_profile"] == "structure_only"
            and row["model"] == "ridge_regression"
            and row["target"] == "total_cap_ff"
        ][0]
        self.assertGreater(structure_ridge_total["mae"], no_leak_ridge_total["mae"])

    def test_writes_profile_comparison_json_csv_and_markdown(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        comparison = build_profile_comparison(discover_profile_metrics(_profile_root(repo_root)))
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_parasitic_profile_comparison_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        outputs = write_profile_comparison(comparison, output_dir)

        self.assertTrue(outputs["json"].is_file())
        self.assertTrue(outputs["csv"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertIn("no_total_cap_leakage", outputs["markdown"].read_text(encoding="utf-8"))
        self.assertIn("structure_only", outputs["csv"].read_text(encoding="utf-8"))


def _profile_root(repo_root: Path) -> Path:
    return (
        repo_root
        / "generated"
        / "analog_harness"
        / "parasitic_modeling"
        / "graph_training_baseline_v1_20260816"
    )


def _remove_tree(path: Path) -> None:
    if not path.exists():
        return
    for child in sorted(path.glob("**/*"), reverse=True):
        if child.is_file() or child.is_symlink():
            child.unlink()
        elif child.is_dir():
            child.rmdir()
    path.rmdir()


if __name__ == "__main__":
    unittest.main()
