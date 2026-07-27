#!/usr/bin/env python3
"""Summarize amphibian candidate calls and deposited-marker overlap by depth."""

import argparse
import csv
from collections import Counter
from pathlib import Path


CANDIDATE_CLASSES = ("strict", "posterior_supported", "bayes_factor_only")


def parse_assignment(value: str) -> tuple[str, Path]:
    try:
        label, path = value.split("=", 1)
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected LABEL=PATH") from error
    if not label or not path:
        raise argparse.ArgumentTypeError("expected LABEL=PATH")
    return label, Path(path)


def data_rows(path: Path) -> tuple[str, list[dict[str, str]]]:
    with path.open() as stream:
        metadata = ""
        lines = []
        for line in stream:
            if line.startswith("#"):
                if not metadata:
                    metadata = line.rstrip("\n")
                continue
            if line.strip():
                lines.append(line)
    if not lines:
        raise ValueError(f"{path}: missing table header")
    return metadata, list(csv.DictReader(lines, delimiter="\t"))


def metadata_value(metadata: str, key: str) -> str:
    prefix = f"{key}:"
    for field in metadata.lstrip("#").split(";"):
        if field.startswith(prefix):
            return field[len(prefix) :]
    raise ValueError(f"metadata missing {key}: {metadata}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--triage", action="append", type=parse_assignment, required=True)
    parser.add_argument("--signif", action="append", type=parse_assignment, required=True)
    parser.add_argument("--overlap", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    triage = {}
    for depth, path in args.triage:
        metadata, rows = data_rows(path)
        counts = Counter(row["Candidate_Class"] for row in rows)
        triage[depth] = {
            "n_markers": metadata_value(metadata, "n_markers"),
            **{candidate_class: counts[candidate_class] for candidate_class in CANDIDATE_CLASSES},
        }

    procedure_counts: dict[str, dict[str, int]] = {}
    procedure_names = set()
    for label, path in args.signif:
        try:
            procedure, depth = label.rsplit("_", 1)
        except ValueError as error:
            raise ValueError(f"signif label must end in _DEPTH: {label}") from error
        _metadata, rows = data_rows(path)
        procedure_counts.setdefault(depth, {})[procedure] = len(rows)
        procedure_names.add(procedure)

    overlaps: dict[str, dict[str, dict[str, str]]] = {}
    with args.overlap.open(newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            overlaps.setdefault(row["depth"], {})[row["direction"].lower()] = row

    procedures = sorted(procedure_names)
    fieldnames = [
        "depth",
        "n_markers",
        *CANDIDATE_CLASSES,
        *procedures,
        "published_xy",
        "overlap_xy",
        "published_zw",
        "overlap_zw",
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for depth in sorted(triage, key=int):
            xy = overlaps[depth]["xy"]
            zw = overlaps[depth]["zw"]
            row = {
                "depth": depth,
                **triage[depth],
                **{name: procedure_counts.get(depth, {}).get(name, 0) for name in procedures},
                "published_xy": xy["published_count"],
                "overlap_xy": xy["triage_overlap"],
                "published_zw": zw["published_count"],
                "overlap_zw": zw["triage_overlap"],
            }
            writer.writerow(row)


if __name__ == "__main__":
    main()
