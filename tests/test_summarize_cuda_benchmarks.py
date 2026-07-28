import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "summarize_cuda_benchmarks.py"


class SummarizeCudaBenchmarksTests(unittest.TestCase):
    def test_medians_and_crossovers(self):
        header = (
            "markers,cpu_total_s,cuda_setup_s,cuda_h2d_s,cuda_kernel_s,"
            "cuda_d2h_s,cuda_total_s,h2d_bytes,d2h_bytes,h2d_gb_s,d2h_gb_s,"
            "kernel_speedup,total_speedup,output_buffer_reused,max_abs_error,device\n"
        )
        rows = [
            "1000,1,0.5,0.1,2,0.1,3,8000,8000,1,1,0.5,0.3,0,1e-16,A100\n",
            "10000,4,0.5,0.1,2,0.1,3,80000,80000,2,2,2,1.3,0,2e-16,A100\n",
            "1000,3,0.7,0.2,2,0.2,4,8000,8000,3,3,2.0,0.7,1,3e-16,A100\n",
            "10000,6,0.7,0.2,2,0.2,4,80000,80000,4,4,3,1.7,1,4e-16,A100\n",
        ]
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            raw = directory / "raw.csv"
            raw.write_text(
                "# repetition=1\n"
                + header
                + "".join(rows[:2])
                + "# repetition=2\n"
                + header
                + "".join(rows[2:]),
                encoding="utf-8",
            )
            summary = directory / "summary.tsv"
            metadata = directory / "summary.json"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--input",
                    str(raw),
                    "--summary",
                    str(summary),
                    "--metadata",
                    str(metadata),
                ],
                check=True,
            )

            lines = summary.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 3)
            values = dict(
                zip(lines[0].split("\t"), lines[2].split("\t"), strict=True)
            )
            self.assertEqual(values["markers"], "10000")
            self.assertEqual(values["repetitions"], "2")
            self.assertEqual(float(values["total_speedup_median"]), 1.5)

            report = json.loads(metadata.read_text(encoding="utf-8"))
            self.assertEqual(report["kernel_crossover_markers"], 1000)
            self.assertEqual(report["total_crossover_markers"], 10000)
            self.assertIsNone(report["tenfold_total_crossover_markers"])
            self.assertEqual(report["largest_batch_markers"], 10000)
            self.assertEqual(report["largest_batch_reused_repetitions"], 1)
            self.assertEqual(report["max_abs_error"], 4e-16)


if __name__ == "__main__":
    unittest.main()
