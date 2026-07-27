import importlib.util
import math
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


if __name__ == "__main__":
    unittest.main()
