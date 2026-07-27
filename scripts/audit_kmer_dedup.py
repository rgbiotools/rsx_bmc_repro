#!/usr/bin/env python3
"""Measure single-substitution recall of rsx canonical k-mer min-hash."""

from typing import NamedTuple


DNA = "ACGT"
COMPLEMENT = str.maketrans("ACGT", "TGCA")


class AuditResult(NamedTuple):
    sequence_count: int
    substitution_cases: int
    recovered: int
    missed: int

    @property
    def recall(self) -> float:
        if self.substitution_cases == 0:
            return 0.0
        return self.recovered / self.substitution_cases


def reverse_complement(sequence: str) -> str:
    return sequence.translate(COMPLEMENT)[::-1]


def encode_kmer(kmer: str) -> int:
    value = 0
    for base in kmer:
        value = (value << 2) | DNA.index(base)
    return value


def canonical_min_signature(sequence: str, k: int) -> int:
    sequence = sequence.upper()
    if len(sequence) < k:
        raise ValueError("sequence is shorter than k")
    signatures = []
    for start in range(len(sequence) - k + 1):
        window = sequence[start : start + k]
        signatures.append(min(encode_kmer(window), encode_kmer(reverse_complement(window))))
    return min(signatures)


def audit_sequences(sequences: list[str], k: int) -> AuditResult:
    recovered = 0
    missed = 0
    for sequence in sequences:
        if len(sequence) < k:
            raise ValueError("sequence is shorter than k")
        reference = canonical_min_signature(sequence, k)
        for position, original in enumerate(sequence.upper()):
            for replacement in DNA:
                if replacement == original:
                    continue
                mutant = sequence[:position] + replacement + sequence[position + 1 :]
                if canonical_min_signature(mutant, k) == reference:
                    recovered += 1
                else:
                    missed += 1
    return AuditResult(len(sequences), recovered + missed, recovered, missed)
