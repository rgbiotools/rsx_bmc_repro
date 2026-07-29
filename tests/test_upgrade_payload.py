import csv
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RSX_REVISION = "b3ebcf26454cf9142e0ad25e15ad8aa92b0b38c8"


class UpgradePayloadTests(unittest.TestCase):
    def test_workflow_pins_verified_rsx_revision(self):
        for relative_path in ("README.org", "pixi.toml", "MANIFEST.txt"):
            with self.subTest(path=relative_path):
                self.assertIn(RSX_REVISION, (ROOT / relative_path).read_text())

    def test_cuda_and_posterior_artifacts_are_archived(self):
        expected = (
            "config/posterior_family_profiles.toml",
            "results/cuda/cuda_benchmark_elja_a100_raw.csv",
            "results/cuda/cuda_benchmark_elja_a100_summary.csv",
            "results/posterior/literature_posterior_family_sensitivity.csv",
            "results/figures/cuda_speedup.svg",
            "results/figures/cuda_timing.svg",
            "results/figures/literature_posterior_family_sensitivity.svg",
            "artifacts/cuda/elja/a100-20260729/slurm-1756063.out",
            "artifacts/cuda/elja/a100-20260729/slurm-1756063.err",
        )
        for relative_path in expected:
            with self.subTest(path=relative_path):
                path = ROOT / relative_path
                self.assertTrue(path.is_file())
                self.assertGreater(path.stat().st_size, 0)

    def test_a100_summary_records_total_and_kernel_speedups(self):
        path = ROOT / "results/cuda/cuda_benchmark_elja_a100_summary.csv"
        with path.open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual({row["markers"] for row in rows}, {"100000", "1000000", "10000000", "50000000"})
        self.assertGreater(float(rows[-1]["total_speedup"]), 10.0)
        self.assertGreater(float(rows[-1]["kernel_speedup"]), 10.0)

    def test_final_binding_and_arrow_verification_logs_are_archived(self):
        root = ROOT / "artifacts/software-verification/elja/final-20260729"
        readme = root / "README.org"
        stdout = root / "full-final-1756165.out"
        stderr = root / "full-final-1756165.err"
        for path in (readme, stdout, stderr):
            with self.subTest(path=path.name):
                self.assertTrue(path.is_file())
                self.assertGreater(path.stat().st_size, 0)

        stdout_text = stdout.read_text()
        stderr_text = stderr.read_text()
        self.assertIn(f"source_commit={RSX_REVISION}", stdout_text)
        self.assertIn("45 passed", stdout_text)
        self.assertIn("PASS 25", stdout_text)
        self.assertIn("143 tests run: 143 passed, 0 skipped", stderr_text)
        self.assertIn("speedup≈11.48x", stderr_text)


if __name__ == "__main__":
    unittest.main()
