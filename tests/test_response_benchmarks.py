import importlib.util
import csv
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "run_response_benchmarks.py"


def load_benchmark_module():
    assert SCRIPT.is_file(), f"missing benchmark implementation: {SCRIPT}"
    spec = importlib.util.spec_from_file_location("run_response_benchmarks", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ResponseBenchmarkTests(unittest.TestCase):
    def test_parse_gnu_time_record(self):
        benchmark = load_benchmark_module()
        record = benchmark.parse_gnu_time_record(
            "wall_seconds=1.25,user_seconds=2.5,system_seconds=0.125,max_rss_kb=4096"
        )
        self.assertEqual(
            record,
            {
                "wall_seconds": 1.25,
                "user_seconds": 2.5,
                "system_seconds": 0.125,
                "max_rss_kb": 4096,
            },
        )

    def test_summary_reports_median_and_sample_standard_deviation(self):
        benchmark = load_benchmark_module()
        summary = benchmark.summarize_measurements([1.0, 2.0, 4.0])
        self.assertEqual(summary["n"], 3)
        self.assertEqual(summary["median"], 2.0)
        self.assertAlmostEqual(summary["mean"], 7.0 / 3.0)
        self.assertAlmostEqual(summary["stdev"], math.sqrt(7.0 / 3.0))

    def test_cli_records_raw_summary_and_host_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.json"
            output_dir = root / "results"
            config.write_text(
                json.dumps(
                    {
                        "host_label": "fixture-host",
                        "repetitions": 2,
                        "cases": [
                            {
                                "dataset": "fixture",
                                "implementation": "fixture",
                                "command": "true",
                                "threads": None,
                                "argv": ["/usr/bin/true"],
                            }
                        ],
                    }
                )
            )
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--config",
                    str(config),
                    "--output-dir",
                    str(output_dir),
                ],
                check=True,
            )
            raw = output_dir / "response_benchmarks_raw.csv"
            summary = output_dir / "response_benchmarks_summary.csv"
            hardware = output_dir / "hardware.json"
            self.assertTrue(raw.is_file(), "runner did not create raw measurements")
            self.assertTrue(summary.is_file(), "runner did not create summaries")
            self.assertTrue(hardware.is_file(), "runner did not create hardware metadata")
            with raw.open(newline="") as stream:
                raw_rows = list(csv.DictReader(stream))
            self.assertEqual(len(raw_rows), 2)
            self.assertEqual({row["host"] for row in raw_rows}, {"fixture-host"})
            self.assertEqual({row["threads"] for row in raw_rows}, {"default"})
            with summary.open(newline="") as stream:
                summary_rows = list(csv.DictReader(stream))
            self.assertEqual(len(summary_rows), 1)
            self.assertEqual(summary_rows[0]["n"], "2")


if __name__ == "__main__":
    unittest.main()
