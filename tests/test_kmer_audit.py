import importlib.util
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "audit_kmer_dedup.py"


def load_audit_module():
    assert SCRIPT.is_file(), f"missing audit implementation: {SCRIPT}"
    spec = importlib.util.spec_from_file_location("audit_kmer_dedup", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class KmerAuditTests(unittest.TestCase):
    def test_rolling_signature_matches_direct_window_encoding(self):
        audit = load_audit_module()
        for sequence in ("ACGTTGCAACGT", "TTTTAAAACCCC", "GATTACAGATTACA"):
            for k in (4, 8):
                direct = min(
                    min(
                        audit.encode_kmer(sequence[start : start + k]),
                        audit.encode_kmer(
                            audit.reverse_complement(sequence[start : start + k])
                        ),
                    )
                    for start in range(len(sequence) - k + 1)
                )
                self.assertEqual(audit.canonical_min_signature(sequence, k), direct)

    def test_reverse_complements_share_a_signature(self):
        audit = load_audit_module()
        sequence = "ACGTTGCAACGT"
        reverse_complement = "ACGTTGCAACGT"[::-1].translate(
            str.maketrans("ACGT", "TGCA")
        )
        self.assertEqual(
            audit.canonical_min_signature(sequence, 5),
            audit.canonical_min_signature(reverse_complement, 5),
        )

    def test_audit_counts_every_single_base_substitution(self):
        audit = load_audit_module()
        result = audit.audit_sequences(["ACGTTGCA"], 4)
        self.assertEqual(result.sequence_count, 1)
        self.assertEqual(result.substitution_cases, 8 * 3)
        self.assertEqual(result.recovered + result.missed, result.substitution_cases)
        self.assertAlmostEqual(
            result.recall,
            result.recovered / result.substitution_cases,
        )

    def test_short_sequences_are_rejected(self):
        audit = load_audit_module()
        with self.assertRaisesRegex(ValueError, "shorter than k"):
            audit.audit_sequences(["ACG"], 4)

    def test_marker_sampling_is_seeded_and_bounded(self):
        audit = load_audit_module()
        with tempfile.TemporaryDirectory() as directory:
            marker_table = Path(directory) / "markers.tsv"
            rows = ["#Number of markers: 20", "id\tsequence\tsample"]
            rows.extend(
                f"{index}\tACGTTG{index % 10}A\t1" for index in range(20)
            )
            marker_table.write_text("\n".join(rows) + "\n")

            first = audit.read_marker_sequences(marker_table, sample_size=5, seed=17)
            repeated = audit.read_marker_sequences(marker_table, sample_size=5, seed=17)
            different = audit.read_marker_sequences(marker_table, sample_size=5, seed=19)

            self.assertEqual(len(first), 5)
            self.assertEqual(first, repeated)
            self.assertNotEqual(first, different)

    def test_cli_writes_a_machine_readable_audit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker_table = root / "markers.tsv"
            output = root / "audit.csv"
            marker_table.write_text(
                "#Number of markers: 2\n"
                "id\tsequence\tsample\n"
                "1\tACGTTGCA\t4\n"
                "2\tTTGCAACG\t3\n"
            )
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--input",
                    str(marker_table),
                    "--k",
                    "4",
                    "--k",
                    "5",
                    "--sample-size",
                    "1",
                    "--seed",
                    "17",
                    "--output",
                    str(output),
                ],
                check=True,
            )
            self.assertTrue(output.is_file(), "CLI did not create the audit CSV")
            with output.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 2)
            self.assertEqual({row["k"] for row in rows}, {"4", "5"})
            for row in rows:
                self.assertEqual(row["sequence_count"], "1")
                self.assertEqual(row["sample_size"], "1")
                self.assertEqual(row["seed"], "17")
                self.assertEqual(row["substitution_cases"], str(8 * 3))
                self.assertEqual(
                    int(row["recovered"]) + int(row["missed"]),
                    8 * 3,
                )


if __name__ == "__main__":
    unittest.main()
