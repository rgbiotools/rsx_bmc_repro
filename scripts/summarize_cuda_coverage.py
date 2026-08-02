#!/usr/bin/env python3
"""Derive the CUDA summary from the raw per-repetition measurements.

Medians run over all five repetitions. The first pays CUDA context creation and
the runtime kernel compilation, but with five samples that one outlier cannot
move the median, so no repetition is discarded and every table in the
manuscript uses the same convention.
"""

import argparse
import csv
import statistics
from pathlib import Path

KERNEL_ORDER = ["ChiSquared", "Fisher", "GTest", "Posterior", "BayesFactor", "Gram"]
FIELDS = [
    "host",
    "device",
    "kernel",
    "markers",
    "repetitions",
    "cpu_median_s",
    "cuda_kernel_median_s",
    "cuda_median_s",
    "kernel_speedup",
    "total_speedup",
    "h2d_gb_s",
    "d2h_gb_s",
    "max_abs_diff",
    "max_rel_diff",
]


def rate(byte_count, seconds):
    """Transfer rate in GB/s, or an empty cell when the stage is not timed."""
    if seconds <= 0.0:
        return ""
    return f"{byte_count / seconds / 1e9:.2f}"


def summarize(paths):
    rows = []
    for path in paths:
        with open(path, newline="") as handle:
            rows.extend(csv.DictReader(handle))

    # The Gram rows of early runs carried no device name; take it from the
    # other rows the same host produced.
    devices = {r["host"]: r["device"] for r in rows if r["device"].lower() != "cuda"}

    grouped = {}
    for row in rows:
        device = devices.get(row["host"], row["device"])
        key = (row["host"], device, row["kernel"], int(row["markers"]))
        grouped.setdefault(key, []).append(row)

    summary = []
    for key in sorted(grouped, key=lambda k: (k[1], KERNEL_ORDER.index(k[2]), k[3])):
        host, device, kernel, markers = key
        group = grouped[key]

        def median(column, group=group):
            return statistics.median(float(r[column]) for r in group)

        cpu = median("cpu_s")
        total = median("cuda_total_s")
        kernel_seconds = median("cuda_kernel_s")
        h2d = median("cuda_h2d_s")
        d2h = median("cuda_d2h_s")
        summary.append(
            {
                "host": host,
                "device": device,
                "kernel": kernel,
                "markers": markers,
                "repetitions": len(group),
                "cpu_median_s": f"{cpu:.6f}",
                "cuda_kernel_median_s": f"{kernel_seconds:.6f}",
                "cuda_median_s": f"{total:.6f}",
                "kernel_speedup": f"{cpu / kernel_seconds:.2f}" if kernel_seconds > 0 else "",
                "total_speedup": f"{cpu / total:.2f}",
                "h2d_gb_s": rate(float(group[0]["h2d_bytes"]), h2d),
                "d2h_gb_s": rate(float(group[0]["d2h_bytes"]), d2h),
                "max_abs_diff": max((r["max_abs_diff"] for r in group), key=float),
                "max_rel_diff": max((r["max_rel_diff"] for r in group), key=float),
            }
        )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()

    summary = summarize(arguments.raw)
    with open(arguments.output, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t")
        writer.writeheader()
        writer.writerows(summary)
    print(f"{len(summary)} summary rows -> {arguments.output}")


if __name__ == "__main__":
    main()
