#!/usr/bin/env python3
"""Convert Stacks v1 catalog matches into a RADSex marker-depth table."""

import argparse
import csv
import gzip
import hashlib
import json
from array import array
from pathlib import Path
from typing import Iterator, TextIO


SEX_LABELS = {"M": "male", "F": "female"}
DEPTH_SEMANTICS = "sum of sstacks haplotype stack depths"
STACKS_V1_FORMAT = "https://catchenlab.life.illinois.edu/stacks/manual-v1/"


def open_text(path: Path) -> TextIO:
    if path.suffix == ".gz":
        return gzip.open(path, "rt")
    return path.open()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_samples(path: Path) -> list[tuple[str, str]]:
    samples = []
    seen = set()
    with path.open() as stream:
        for line_number, line in enumerate(stream, start=1):
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 2:
                raise ValueError(f"{path}:{line_number}: expected sample and sex")
            sample, deposited_sex = fields[:2]
            if sample in seen:
                raise ValueError(f"{path}:{line_number}: duplicate sample {sample}")
            try:
                sex = SEX_LABELS[deposited_sex.upper()]
            except KeyError as error:
                raise ValueError(
                    f"{path}:{line_number}: unsupported sex label {deposited_sex}"
                ) from error
            seen.add(sample)
            samples.append((sample, sex))
    if not samples:
        raise ValueError(f"{path}: no samples")
    return samples


def read_catalog(path: Path) -> list[tuple[int, str]]:
    loci = []
    seen = set()
    with open_text(path) as stream:
        for line_number, line in enumerate(stream, start=1):
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 10 or fields[6] != "consensus":
                continue
            catalog_id = int(fields[2])
            sequence = fields[9].upper()
            if catalog_id in seen:
                raise ValueError(f"{path}:{line_number}: duplicate catalog ID {catalog_id}")
            if not sequence or set(sequence) - set("ACGTN"):
                raise ValueError(
                    f"{path}:{line_number}: invalid consensus sequence for {catalog_id}"
                )
            seen.add(catalog_id)
            loci.append((catalog_id, sequence))
    if not loci:
        raise ValueError(f"{path}: no catalog consensus loci")
    return loci


def iter_match_depths(path: Path) -> Iterator[tuple[int, int]]:
    with open_text(path) as stream:
        for line_number, line in enumerate(stream, start=1):
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 8:
                raise ValueError(f"{path}:{line_number}: expected eight sstacks fields")
            catalog_id = int(fields[2])
            depth = int(fields[6])
            if depth < 0:
                raise ValueError(f"{path}:{line_number}: negative stack depth")
            yield catalog_id, depth


def read_match_depths(path: Path) -> dict[int, int]:
    depths: dict[int, int] = {}
    for catalog_id, depth in iter_match_depths(path):
        depths[catalog_id] = depths.get(catalog_id, 0) + depth
    return depths


def build_depth_arrays(
    matches_dir: Path,
    samples: list[tuple[str, str]],
    maximum_catalog_id: int,
) -> tuple[list[array], dict[str, dict[str, str]]]:
    columns = []
    sources = {}
    for sample, _sex in samples:
        matches_path = matches_dir / f"{sample}.matches.tsv.gz"
        if not matches_path.is_file():
            uncompressed = matches_path.with_suffix("")
            if not uncompressed.is_file():
                raise FileNotFoundError(f"missing sstacks matches for {sample}")
            matches_path = uncompressed
        depths = array("I", [0]) * (maximum_catalog_id + 1)
        for catalog_id, depth in iter_match_depths(matches_path):
            if catalog_id > maximum_catalog_id:
                raise ValueError(
                    f"{matches_path}: catalog ID {catalog_id} exceeds catalog maximum"
                )
            total = depths[catalog_id] + depth
            if total > 0xFFFFFFFF:
                raise OverflowError(
                    f"{matches_path}: depth for catalog ID {catalog_id} exceeds uint32"
                )
            depths[catalog_id] = total
        columns.append(depths)
        sources[sample] = {
            "path": matches_path.name,
            "sha256": sha256(matches_path),
        }
    return columns, sources


def write_marker_table(
    path: Path,
    loci: list[tuple[int, str]],
    samples: list[tuple[str, str]],
    depth_columns: list[array],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        stream.write(f"#Number of markers : {len(loci)}\n")
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["id", "sequence", *(sample for sample, _sex in samples)])
        for catalog_id, sequence in loci:
            writer.writerow(
                [
                    catalog_id,
                    sequence,
                    *(depths[catalog_id] for depths in depth_columns),
                ]
            )


def write_popmap(path: Path, samples: list[tuple[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerows(samples)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--matches-dir", type=Path, required=True)
    parser.add_argument("--sex-info", type=Path, required=True)
    parser.add_argument("--marker-table", type=Path, required=True)
    parser.add_argument("--popmap", type=Path, required=True)
    parser.add_argument("--provenance", type=Path, required=True)
    parser.add_argument("--dataset-doi")
    parser.add_argument("--archive-url")
    parser.add_argument("--archive-md5")
    args = parser.parse_args()

    samples = read_samples(args.sex_info)
    loci = read_catalog(args.catalog)
    maximum_catalog_id = max(catalog_id for catalog_id, _sequence in loci)
    depth_columns, match_sources = build_depth_arrays(
        args.matches_dir,
        samples,
        maximum_catalog_id,
    )
    write_marker_table(args.marker_table, loci, samples, depth_columns)
    write_popmap(args.popmap, samples)

    provenance = {
        "dataset_doi": args.dataset_doi,
        "archive_url": args.archive_url,
        "archive_md5": args.archive_md5,
        "catalog": {"path": args.catalog.name, "sha256": sha256(args.catalog)},
        "sex_info": {"path": args.sex_info.name, "sha256": sha256(args.sex_info)},
        "matches": match_sources,
        "marker_count": len(loci),
        "sample_count": len(samples),
        "depth_semantics": DEPTH_SEMANTICS,
        "stacks_v1_format_reference": STACKS_V1_FORMAT,
        "sex_label_mapping": SEX_LABELS,
    }
    args.provenance.parent.mkdir(parents=True, exist_ok=True)
    args.provenance.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
