import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from tools.common.iot_workspace.data import export_dfcfc2, inspect_dfcfc2, migrate_legacy


ROOT = Path(__file__).resolve().parents[3]


class Dfcfc2DataTests(unittest.TestCase):
    def test_canonical_dfcfc2_dataset_is_complete(self):
        report = inspect_dfcfc2(ROOT)

        self.assertTrue(report.ok)
        self.assertEqual(report.record_count, 95)
        self.assertEqual(report.pex_count, 95)
        self.assertEqual(report.state_count, 95)
        self.assertEqual(report.step300_count, 64)
        self.assertEqual(report.checksum_failures, [])

    def test_migrate_legacy_preserves_payloads_and_record_values(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            legacy = root / "legacy"
            legacy.mkdir()
            samples = []
            node_features = []
            capacitor_edges = []
            payloads = {}
            for index in range(1, 3):
                legacy_id = f"legacy-run-{index}/cand_0001"
                pex = legacy / f"sample-{index}.spice"
                state = legacy / f"state-{index}.json"
                pex.write_bytes(f"* pex {index}\nC{index} a b {index}f\n".encode())
                state.write_bytes(f'{{"score":{index}.25}}\n'.encode())
                payloads[index] = (pex.read_bytes(), state.read_bytes())
                samples.append(
                    {
                        "sample_id": legacy_id,
                        "batch": "trained-step300" if index == 1 else "control",
                        "run_id": f"legacy-run-{index}",
                        "candidate_id": "cand_0001",
                        "graph": {"node_count": 1, "edge_count_all": index},
                        "observations": {"reward": index + 0.125},
                        "sizing": [index * 0.5],
                        "provenance": {
                            "raw_pex": str(pex),
                            "raw_pex_sha256": hashlib.sha256(pex.read_bytes()).hexdigest(),
                            "state_path": str(state),
                            "state_sha256": hashlib.sha256(state.read_bytes()).hexdigest(),
                        },
                    }
                )
                node_features.append(
                    {"sample_id": legacy_id, "node": "vout", "incident_cap_ff": index + 0.25}
                )
                capacitor_edges.append(
                    {
                        "sample_id": legacy_id,
                        "cap_id": f"C{index}",
                        "capacitance_ff": index + 0.5,
                        "raw_spice_path_reported": str(pex),
                    }
                )

            source = legacy / "dataset.json"
            source.write_text(
                json.dumps(
                    {
                        "schema_version": "fixture.v1",
                        "samples": samples,
                        "node_features": node_features,
                        "capacitor_edges": capacitor_edges,
                    }
                ),
                encoding="utf-8",
            )
            step_source = legacy / "step300.json"
            step_source.write_text(
                json.dumps(
                    {
                        "samples": [
                            {
                                key: value
                                for key, value in samples[0].items()
                                if key not in {"batch", "sample_id", "provenance"}
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            destination = root / "data" / "dfcfc2" / "modeling"

            report = migrate_legacy(source, step_source, destination)

            self.assertTrue(report.ok)
            self.assertEqual(
                (report.record_count, report.pex_count, report.state_count, report.step300_count),
                (2, 2, 2, 1),
            )
            records = [
                json.loads(line)
                for line in (destination / "samples.jsonl").read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual([record["sample_id"] for record in records], ["dfcfc2-0001", "dfcfc2-0002"])
            self.assertEqual(records[0]["legacy_sample_id"], "legacy-run-1/cand_0001")
            self.assertEqual(records[0]["observations"], {"reward": 1.125})
            self.assertEqual(records[0]["node_features"][0]["incident_cap_ff"], 1.25)
            self.assertEqual(records[0]["capacitor_edges"][0]["capacitance_ff"], 1.5)
            self.assertEqual(records[0]["pex"], "samples/dfcfc2-0001/pex.spice")
            self.assertEqual(records[0]["state"], "samples/dfcfc2-0001/state.json")
            self.assertEqual((destination / records[0]["pex"]).read_bytes(), payloads[1][0])
            self.assertEqual((destination / records[0]["state"]).read_bytes(), payloads[1][1])
            self.assertEqual(
                (destination / "splits" / "step300.txt").read_text(encoding="utf-8"),
                "dfcfc2-0001\n",
            )

    def test_export_csv_derives_sample_node_and_edge_tables(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            modeling = root / "data" / "dfcfc2" / "modeling"
            modeling.mkdir(parents=True)
            record = {
                "sample_id": "dfcfc2-0001",
                "legacy_sample_id": "legacy/one",
                "pex": "samples/dfcfc2-0001/pex.spice",
                "state": "samples/dfcfc2-0001/state.json",
                "observations": {"reward": 1.25},
                "node_features": [
                    {"sample_id": "dfcfc2-0001", "node": "vout", "incident_cap_ff": 2.5}
                ],
                "capacitor_edges": [
                    {
                        "sample_id": "dfcfc2-0001",
                        "cap_id": "C1",
                        "node_1": "vout",
                        "node_2": "gnd",
                        "capacitance_ff": 2.5,
                    }
                ],
            }
            (modeling / "samples.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
            output = root / "runs" / "data-export"

            result = export_dfcfc2(root, output, "csv")

            self.assertEqual(result, output)
            self.assertEqual(
                sorted(path.name for path in output.glob("*.csv")),
                ["capacitor_edges.csv", "node_features.csv", "samples.csv"],
            )
            with (output / "samples.csv").open(newline="", encoding="utf-8") as stream:
                sample_rows = list(csv.DictReader(stream))
            self.assertEqual(sample_rows[0]["sample_id"], "dfcfc2-0001")
            self.assertEqual(sample_rows[0]["observations"], '{"reward":1.25}')
            with (output / "node_features.csv").open(newline="", encoding="utf-8") as stream:
                node_rows = list(csv.DictReader(stream))
            self.assertEqual(node_rows[0]["incident_cap_ff"], "2.5")

            with self.assertRaisesRegex(ValueError, "unsupported export format"):
                export_dfcfc2(root, output, "parquet")

    def test_inspector_rejects_duplicate_payload_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            modeling = root / "data" / "dfcfc2" / "modeling"
            payload_root = modeling / "samples" / "shared"
            payload_root.mkdir(parents=True)
            (modeling / "splits").mkdir()
            pex = payload_root / "pex.spice"
            state = payload_root / "state.json"
            pex.write_text("* shared pex\n", encoding="utf-8")
            state.write_text("{}\n", encoding="utf-8")
            records = [
                {
                    "sample_id": f"dfcfc2-{index:04d}",
                    "pex": "samples/shared/pex.spice",
                    "state": "samples/shared/state.json",
                }
                for index in range(1, 3)
            ]
            (modeling / "samples.jsonl").write_text(
                "".join(json.dumps(record) + "\n" for record in records), encoding="utf-8"
            )
            (modeling / "splits" / "all.txt").write_text(
                "dfcfc2-0001\ndfcfc2-0002\n", encoding="utf-8"
            )
            (modeling / "splits" / "step300.txt").write_text("", encoding="utf-8")
            (modeling / "checksums.sha256").write_text(
                f"{hashlib.sha256(pex.read_bytes()).hexdigest()}  samples/shared/pex.spice\n"
                f"{hashlib.sha256(state.read_bytes()).hexdigest()}  samples/shared/state.json\n",
                encoding="utf-8",
            )

            report = inspect_dfcfc2(root)

            self.assertFalse(report.ok)


if __name__ == "__main__":
    unittest.main()
