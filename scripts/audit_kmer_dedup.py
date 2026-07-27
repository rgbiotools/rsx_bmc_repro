#!/usr/bin/env python3
"""Measure single-substitution recall of rsx canonical k-mer min-hash."""

import argparse
import csv
import random
from pathlib import Path
from typing import NamedTuple


DNA = "ACGT"
ENCODING = {base: value for value, base in enumerate(DNA)}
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
        value = (value << 2) | ENCODING[base]
    return value


def canonical_min_signature(sequence: str, k: int) -> int:
    sequence = sequence.upper()
    if not 1 <= k <= 32:
        raise ValueError("k must be between 1 and 32")
    if len(sequence) < k:
        raise ValueError("sequence is shorter than k")
    first = sequence[:k]
    forward = encode_kmer(first)
    reverse = encode_kmer(reverse_complement(first))
    signature = min(forward, reverse)
    mask = (1 << (2 * k)) - 1
    high_shift = 2 * (k - 1)
    for base in sequence[k:]:
        code = ENCODING[base]
        forward = ((forward << 2) & mask) | code
        reverse = (reverse >> 2) | ((3 - code) << high_shift)
        signature = min(signature, forward, reverse)
    return signature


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


def read_marker_sequences(
    path: Path,
    sample_size: int | None = None,
    seed: int = 0,
) -> list[str]:
    if sample_size is not None and sample_size < 1:
        raise ValueError("sample size must be positive")
    generator = random.Random(seed)
    sequences = []
    sequence_index = None
    seen = 0
    with path.open() as stream:
        for line in stream:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if sequence_index is None:
                sequence_index = fields.index("sequence")
                continue
            sequence = fields[sequence_index]
            seen += 1
            if sample_size is None or len(sequences) < sample_size:
                sequences.append(sequence)
                continue
            replacement = generator.randrange(seen)
            if replacement < sample_size:
                sequences[replacement] = sequence
    return sequences


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--k", type=int, action="append", required=True)
    parser.add_argument("--sample-size", type=int)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    sequences = read_marker_sequences(args.input, args.sample_size, args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "input",
                "k",
                "sample_size",
                "seed",
                "sequence_count",
                "substitution_cases",
                "recovered",
                "missed",
                "recall",
            ],
        )
        writer.writeheader()
        for k in args.k:
            result = audit_sequences(sequences, k)
            writer.writerow(
                {
                    "input": args.input,
                    "k": k,
                    "sample_size": args.sample_size or "all",
                    "seed": args.seed,
                    "sequence_count": result.sequence_count,
                    "substitution_cases": result.substitution_cases,
                    "recovered": result.recovered,
                    "missed": result.missed,
                    "recall": f"{result.recall:.12g}",
                }
            )


if __name__ == "__main__":
    main()
