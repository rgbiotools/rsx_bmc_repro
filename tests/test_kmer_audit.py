import importlib.util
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


if __name__ == "__main__":
    unittest.main()
