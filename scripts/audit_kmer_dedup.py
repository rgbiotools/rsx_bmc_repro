#!/usr/bin/env python3
"""Measure single-substitution recall of rsx canonical k-mer min-hash."""

import argparse
import csv
from pathlib import Path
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


def read_marker_sequences(path: Path) -> list[str]:
    sequences = []
    sequence_index = None
    with path.open() as stream:
        for line in stream:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if sequence_index is None:
                sequence_index = fields.index("sequence")
                continue
            sequences.append(fields[sequence_index])
    return sequences


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--k", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    result = audit_sequences(read_marker_sequences(args.input), args.k)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "input",
                "k",
                "sequence_count",
                "substitution_cases",
                "recovered",
                "missed",
                "recall",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "input": args.input,
                "k": args.k,
                "sequence_count": result.sequence_count,
                "substitution_cases": result.substitution_cases,
                "recovered": result.recovered,
                "missed": result.missed,
                "recall": f"{result.recall:.12g}",
            }
        )


if __name__ == "__main__":
    main()
