import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "summarize_frog_validation.py"


class SummarizeFrogValidationTests(unittest.TestCase):
    def test_cli_combines_candidate_and_procedure_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            triage = root / "triage.tsv"
            triage.write_text(
                "#source:rsx-triage;n_markers:12\n"
                "id\tCandidate_Class\n"
                "7\tstrict\n"
                "8\tbayes_factor_only\n"
            )
            signif = root / "signif.tsv"
            signif.write_text(
                "#source:rsx-signif;n_markers:12\n"
                "id\tsequence\n"
                "7\tAAAA\n"
            )
            overlap = root / "overlap.tsv"
            overlap.write_text(
                "depth\tdirection\tpublished_count\ttriage_overlap\t"
                "overlap_fraction\tstrict\tposterior_supported\t"
                "bayes_factor_only\n"
                "5\tXY\t3\t2\t0.666666666667\t1\t0\t1\n"
                "5\tZW\t2\t0\t0\t0\t0\t0\n"
            )
            output = root / "summary.tsv"

            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--triage",
                    f"5={triage}",
                    "--signif",
                    f"bonferroni_chisq_5={signif}",
                    "--overlap",
                    str(overlap),
                    "--output",
                    str(output),
                ],
                check=True,
            )

            with output.open(newline="") as stream:
                rows = list(csv.DictReader(stream, delimiter="\t"))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["depth"], "5")
            self.assertEqual(rows[0]["n_markers"], "12")
            self.assertEqual(rows[0]["strict"], "1")
            self.assertEqual(rows[0]["posterior_supported"], "0")
            self.assertEqual(rows[0]["bayes_factor_only"], "1")
            self.assertEqual(rows[0]["bonferroni_chisq"], "1")
            self.assertEqual(rows[0]["published_xy"], "3")
            self.assertEqual(rows[0]["overlap_xy"], "2")
            self.assertEqual(rows[0]["published_zw"], "2")
            self.assertEqual(rows[0]["overlap_zw"], "0")


if __name__ == "__main__":
    unittest.main()
