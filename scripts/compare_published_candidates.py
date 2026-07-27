#!/usr/bin/env python3
"""Compare rsx triage classes with published locus IDs from FASTA files."""

import argparse
import csv
import re
from pathlib import Path


HEADER_PATTERN = re.compile(r"LocusID[_|](\d+)[_|](.+)$")
CLASSES = ("strict", "posterior_supported", "bayes_factor_only")


def parse_header(header: str) -> tuple[int, str]:
    match = HEADER_PATTERN.search(header)
    if match is None:
        raise ValueError(f"unrecognized published candidate header: {header}")
    return int(match.group(1)), match.group(2)


def read_published(path: Path) -> dict[int, str]:
    candidates = {}
    with path.open() as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.startswith(">"):
                continue
            catalog_id, candidate_type = parse_header(line[1:].strip())
            if catalog_id in candidates:
                raise ValueError(
                    f"{path}:{line_number}: duplicate catalog ID {catalog_id}"
                )
            candidates[catalog_id] = candidate_type
    if not candidates:
        raise ValueError(f"{path}: no published candidate headers")
    return candidates


def read_triage(path: Path) -> dict[int, str]:
    with path.open() as stream:
        rows = (line for line in stream if line.strip() and not line.startswith("#"))
        reader = csv.DictReader(rows, delimiter="\t")
        if reader.fieldnames is None or not {"id", "Candidate_Class"}.issubset(
            reader.fieldnames
        ):
            raise ValueError(f"{path}: missing id or Candidate_Class column")
        candidates = {}
        for row in reader:
            catalog_id = int(row["id"])
            candidate_class = row["Candidate_Class"]
            if candidate_class not in CLASSES:
                raise ValueError(
                    f"{path}: unsupported candidate class {candidate_class}"
                )
            candidates[catalog_id] = candidate_class
    return candidates


def parse_assignment(value: str) -> tuple[str, Path]:
    try:
        label, path = value.split("=", 1)
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected LABEL=PATH") from error
    if not label or not path:
        raise argparse.ArgumentTypeError("expected LABEL=PATH")
    return label, Path(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--published",
        action="append",
        type=parse_assignment,
        required=True,
        metavar="DIRECTION=FASTA",
    )
    parser.add_argument(
        "--triage",
        action="append",
        type=parse_assignment,
        required=True,
        metavar="DEPTH=TSV",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    published = {
        direction: read_published(path) for direction, path in args.published
    }
    triage = {depth: read_triage(path) for depth, path in args.triage}

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "depth",
        "direction",
        "published_count",
        "triage_overlap",
        "overlap_fraction",
        *CLASSES,
    ]
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=fieldnames,
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        for depth in sorted(triage, key=int):
            triage_classes = triage[depth]
            for direction in sorted(published):
                locus_ids = published[direction]
                overlaps = {
                    catalog_id: triage_classes[catalog_id]
                    for catalog_id in locus_ids
                    if catalog_id in triage_classes
                }
                row = {
                    "depth": depth,
                    "direction": direction,
                    "published_count": len(locus_ids),
                    "triage_overlap": len(overlaps),
                    "overlap_fraction": f"{len(overlaps) / len(locus_ids):.12g}",
                }
                row.update(
                    {
                        candidate_class: sum(
                            value == candidate_class for value in overlaps.values()
                        )
                        for candidate_class in CLASSES
                    }
                )
                writer.writerow(row)


if __name__ == "__main__":
    main()
