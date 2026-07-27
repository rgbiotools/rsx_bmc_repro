import csv
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "compare_published_candidates.py"


def load_comparison_module():
    assert SCRIPT.is_file(), f"missing comparison implementation: {SCRIPT}"
    spec = importlib.util.spec_from_file_location("compare_candidates", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ComparePublishedCandidatesTests(unittest.TestCase):
    def test_parses_both_deposited_header_styles(self):
        comparison = load_comparison_module()
        self.assertEqual(
            comparison.parse_header("X_linkedLocusID_13778_Ylinked_tags"),
            (13778, "Ylinked_tags"),
        )
        self.assertEqual(
            comparison.parse_header("Z_linked|LocusID_198185_Wlinked_tags"),
            (198185, "Wlinked_tags"),
        )

    def test_cli_summarizes_overlap_by_direction_and_candidate_class(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            xy = root / "xy.fa"
            zw = root / "zw.fa"
            triage = root / "triage.tsv"
            output = root / "summary.tsv"
            xy.write_text(
                ">X_linkedLocusID_7_Ylinked_tags\nAAAA\n"
                ">X_linkedLocusID_8_Xlinked_het\nCCCC\n"
            )
            zw.write_text(
                ">Z_linked|LocusID_9_Wlinked_tags\nGGGG\n"
            )
            triage.write_text(
                "#source:rsx-triage\n"
                "id\tCandidate_Class\n"
                "7\tbayes_factor_only\n"
                "8\tposterior_supported\n"
            )

            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--published",
                    f"XY={xy}",
                    "--published",
                    f"ZW={zw}",
                    "--triage",
                    f"1={triage}",
                    "--output",
                    str(output),
                ],
                check=True,
            )

            with output.open(newline="") as stream:
                rows = list(csv.DictReader(stream, delimiter="\t"))
            by_direction = {row["direction"]: row for row in rows}
            self.assertEqual(by_direction["XY"]["published_count"], "2")
            self.assertEqual(by_direction["XY"]["triage_overlap"], "2")
            self.assertEqual(by_direction["XY"]["posterior_supported"], "1")
            self.assertEqual(by_direction["XY"]["bayes_factor_only"], "1")
            self.assertEqual(by_direction["ZW"]["published_count"], "1")
            self.assertEqual(by_direction["ZW"]["triage_overlap"], "0")


if __name__ == "__main__":
    unittest.main()
