#!/usr/bin/env python3
"""Summarize repeated rsx CPU/CUDA crossover measurements."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path


METRICS = (
    "cpu_total_s",
    "cuda_setup_s",
    "cuda_h2d_s",
    "cuda_kernel_s",
    "cuda_d2h_s",
    "cuda_total_s",
    "h2d_gb_s",
    "d2h_gb_s",
    "kernel_speedup",
    "total_speedup",
)


def read_rows(path: Path) -> list[dict[str, str]]:
    lines = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    ]
    if not lines:
        raise ValueError(f"no benchmark rows in {path}")
    header = lines[0]
    rows = list(csv.DictReader([header, *[line for line in lines[1:] if line != header]]))
    if not rows:
        raise ValueError(f"no data rows in {path}")
    return rows


def summarize(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    grouped: dict[int, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[int(row["markers"])].append(row)

    summaries = []
    for markers in sorted(grouped):
        group = grouped[markers]
        devices = {row["device"] for row in group}
        if len(devices) != 1:
            raise ValueError(f"mixed devices for {markers} markers: {sorted(devices)}")
        summary: dict[str, object] = {
            "markers": markers,
            "repetitions": len(group),
            "device": devices.pop(),
        }
        for metric in METRICS:
            summary[f"{metric}_median"] = statistics.median(
                float(row[metric]) for row in group
            )
        summary["output_buffer_reused_repetitions"] = sum(
            int(row.get("output_buffer_reused", "0")) for row in group
        )
        summary["setup_repetitions"] = sum(
            float(row["cuda_setup_s"]) > 0.0 for row in group
        )
        summary["max_abs_error_max"] = max(
            float(row["max_abs_error"]) for row in group
        )
        summaries.append(summary)
    return summaries


def first_crossover(
    summaries: list[dict[str, object]], metric: str, threshold: float = 1.0
) -> int | None:
    for summary in summaries:
        if float(summary[metric]) > threshold:
            return int(summary["markers"])
    return None


def format_value(value: object) -> str:
    if isinstance(value, float):
        return f"{value:.9g}"
    return str(value)


def write_summary(path: Path, summaries: list[dict[str, object]]) -> None:
    fields = [
        "markers",
        "repetitions",
        *[f"{metric}_median" for metric in METRICS],
        "output_buffer_reused_repetitions",
        "setup_repetitions",
        "max_abs_error_max",
        "device",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t")
        writer.writeheader()
        for summary in summaries:
            writer.writerow({field: format_value(summary[field]) for field in fields})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    args = parser.parse_args()

    rows = read_rows(args.input)
    summaries = summarize(rows)
    write_summary(args.summary, summaries)
    largest = summaries[-1]
    metadata = {
        "input": str(args.input),
        "device": largest["device"],
        "sizes": [summary["markers"] for summary in summaries],
        "repetitions_per_size": [summary["repetitions"] for summary in summaries],
        "kernel_crossover_markers": first_crossover(
            summaries, "kernel_speedup_median"
        ),
        "total_crossover_markers": first_crossover(
            summaries, "total_speedup_median"
        ),
        "tenfold_total_crossover_markers": first_crossover(
            summaries, "total_speedup_median", threshold=10.0
        ),
        "largest_batch_markers": largest["markers"],
        "largest_batch_reused_repetitions": largest[
            "output_buffer_reused_repetitions"
        ],
        "largest_batch_h2d_gb_s_median": largest["h2d_gb_s_median"],
        "largest_batch_d2h_gb_s_median": largest["d2h_gb_s_median"],
        "max_abs_error": max(summary["max_abs_error_max"] for summary in summaries),
    }
    args.metadata.parent.mkdir(parents=True, exist_ok=True)
    args.metadata.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
