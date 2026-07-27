import gzip
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "stacks_to_radsex.py"


def load_converter_module():
    assert SCRIPT.is_file(), f"missing converter implementation: {SCRIPT}"
    spec = importlib.util.spec_from_file_location("stacks_to_radsex", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class StacksToRadsexTests(unittest.TestCase):
    def test_matches_sum_haplotype_depth_by_catalog_locus(self):
        converter = load_converter_module()
        with tempfile.TemporaryDirectory() as directory:
            matches = Path(directory) / "sample.matches.tsv.gz"
            with gzip.open(matches, "wt") as stream:
                stream.write("# sstacks version 1.30\n")
                stream.write("0\t1\t7\t28\t180\tGA\t13\t-4.21\n")
                stream.write("0\t1\t7\t28\t180\tGC\t9\t-4.21\n")
                stream.write("0\t1\t8\t28\t181\tconsensus\t6\t0\n")

            self.assertEqual(converter.read_match_depths(matches), {7: 22, 8: 6})

    def test_cli_writes_marker_table_and_population_map(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stacks = root / "stacks"
            stacks.mkdir()
            catalog = stacks / "batch_1.catalog.tags.tsv.gz"
            with gzip.open(catalog, "wt") as stream:
                stream.write("# cstacks version 1.30\n")
                stream.write(
                    "0\t1\t7\t\t0\t+\tconsensus\t0\t1_10\tAAAA\t0\t0\t0\t0\n"
                )
                stream.write(
                    "0\t1\t8\t\t0\t+\tconsensus\t0\t1_11\tCCCC\t0\t0\t0\t0\n"
                )

            for sample, rows in {
                "alice": [(7, 13), (7, 9), (8, 6)],
                "bob": [(8, 4)],
            }.items():
                with gzip.open(stacks / f"{sample}.matches.tsv.gz", "wt") as stream:
                    stream.write("# sstacks version 1.30\n")
                    for catalog_id, depth in rows:
                        stream.write(
                            f"0\t1\t{catalog_id}\t1\t1\tconsensus\t{depth}\t0\n"
                        )

            sex_info = root / "sex_info.txt"
            sex_info.write_text("alice\tM\t1\nbob\tF\t2\n")
            marker_table = root / "markers_table.tsv"
            popmap = root / "popmap.tsv"
            provenance = root / "provenance.json"

            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--catalog",
                    str(catalog),
                    "--matches-dir",
                    str(stacks),
                    "--sex-info",
                    str(sex_info),
                    "--marker-table",
                    str(marker_table),
                    "--popmap",
                    str(popmap),
                    "--provenance",
                    str(provenance),
                ],
                check=True,
            )

            self.assertEqual(
                marker_table.read_text().splitlines(),
                [
                    "#Number of markers : 2",
                    "id\tsequence\talice\tbob",
                    "7\tAAAA\t22\t0",
                    "8\tCCCC\t6\t4",
                ],
            )
            self.assertEqual(popmap.read_text(), "alice\tmale\nbob\tfemale\n")
            provenance_data = json.loads(provenance.read_text())
            self.assertEqual(provenance_data["marker_count"], 2)
            self.assertEqual(provenance_data["sample_count"], 2)
            self.assertEqual(
                provenance_data["depth_semantics"],
                "sum of sstacks haplotype stack depths",
            )
            self.assertEqual(
                provenance_data["catalog"]["path"],
                "batch_1.catalog.tags.tsv.gz",
            )
            self.assertEqual(provenance_data["sex_info"]["path"], "sex_info.txt")
            self.assertEqual(
                provenance_data["matches"]["alice"]["path"],
                "alice.matches.tsv.gz",
            )


if __name__ == "__main__":
    unittest.main()
