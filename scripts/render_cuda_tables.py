#!/usr/bin/env python3
"""Render every CUDA table in the manuscript from one summary file.

All three tables and the abstract figures come from a single measurement
campaign, so they cannot drift apart. Emits LaTeX fragments plus the abstract
sentence, for pasting into the Org source.
"""

import argparse
import csv
from pathlib import Path

A100 = "NVIDIA A100-PCIE-40GB"
CONSUMER = "NVIDIA GeForce RTX 5070"
CROSSOVER_SIZES = [100_000, 1_000_000, 10_000_000, 50_000_000]

LABELS = {
    "ChiSquared": "Yates chi-squared",
    "Fisher": "Fisher exact",
    "GTest": "G-test",
    "BayesFactor": "Beta--Binomial Bayes factor",
    "Posterior": "Directional posterior",
    "Gram": "Sample-PCA Gram",
}
COVERAGE_ORDER = ["ChiSquared", "Fisher", "GTest", "BayesFactor", "Posterior", "Gram"]


def load(path):
    with open(path, newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    return {(r["device"], r["kernel"], int(r["markers"])): r for r in rows}


def first_above_ten(table, device, kernel="ChiSquared"):
    sizes = sorted(m for (d, k, m) in table if d == device and k == kernel)
    for markers in sizes:
        if float(table[(device, kernel, markers)]["total_speedup"]) > 10.0:
            return markers
    return None


def tolerance(value):
    mantissa, exponent = value.split("e")
    if float(mantissa) == 0.0:
        return "exact"
    return f"${float(mantissa):.1f}\\times10^{{{int(exponent)}}}$"


def crossover_table(table):
    lines = []
    for markers in CROSSOVER_SIZES:
        row = table[(A100, "ChiSquared", markers)]
        lines.append(
            f"{markers:,} & {float(row['cpu_median_s']) * 1000:.3f} &"
            f" {float(row['cuda_median_s']) * 1000:.3f} &"
            f" {float(row['kernel_speedup']):.2f}x &"
            f" {float(row['total_speedup']):.2f}x \\\\"
        )
    crossing = first_above_ten(table, A100)
    agreement = tolerance(table[(A100, "ChiSquared", CROSSOVER_SIZES[-1])]["max_abs_diff"])
    return f"""\\begin{{table}}[h]
\\centering
\\begin{{tabular}}{{rrrrr}}
\\toprule
Markers & CPU (ms) & CUDA total (ms) & Kernel speedup & Total speedup \\\\
\\midrule
{chr(10).join(lines)}
\\bottomrule
\\end{{tabular}}
\\caption{{Five-repetition CUDA crossover benchmark on an NVIDIA
A100-PCIE-40GB. Total time covers both transfer directions and synchronization
as well as kernel execution and retained-buffer bookkeeping. Medians run over
all five repetitions; the one-time setup falls in a single sample and so cannot
move a median of five. The largest absolute CPU/GPU p-value difference was
{agreement}; the {crossing:,}-marker batch is the first median total speedup
above ten-fold.}}
\\label{{tab:cuda_elja}}
\\end{{table}}"""


def devices_table(table):
    lines = []
    for device, name in [(A100, "A100-PCIE-40GB"), (CONSUMER, "RTX 5070")]:
        crossing = first_above_ten(table, device)
        cells = [
            f"{float(table[(device, 'ChiSquared', m)]['total_speedup']):.2f}x"
            for m in [1_000_000, 10_000_000, 50_000_000]
        ]
        largest = table[(device, "ChiSquared", 50_000_000)]
        lines.append(
            f"{name} & {crossing:,} & {' & '.join(cells)} &"
            f" {largest['h2d_gb_s']} & {largest['d2h_gb_s']} \\\\"
        )
    return f"""\\begin{{table*}}[t]
\\centering
\\small
\\setlength{{\\tabcolsep}}{{4pt}}
\\begin{{tabular}}{{lrrrrrr}}
\\toprule
Device & First $>10$x & 1M & 10M & 50M & H2D & D2H \\\\
\\midrule
{chr(10).join(lines)}
\\bottomrule
\\end{{tabular}}
\\caption{{CUDA critical size and retained-batch medians on the NVIDIA
A100-PCIE-40GB (Elja) and GeForce RTX 5070 (Terra). The three marker-count
columns give total speedup; H2D and D2H are GB/s at 50 million markers. The
data centre card crosses ten-fold an order of magnitude earlier because the
consumer card lacks full-rate binary64 arithmetic.}}
\\label{{tab:cuda_devices}}
\\end{{table*}}"""


def coverage_table(table):
    lines = []
    for kernel in COVERAGE_ORDER:
        sizes = sorted(m for (d, k, m) in table if d == A100 and k == kernel)
        markers = sizes[-1]
        a100 = table[(A100, kernel, markers)]
        consumer = table[(CONSUMER, kernel, markers)]
        lines.append(
            f"{LABELS[kernel]} & {markers:,} &"
            f" {float(a100['total_speedup']):.1f}x &"
            f" {float(consumer['total_speedup']):.1f}x &"
            f" {tolerance(a100['max_rel_diff'])} \\\\"
        )
    return f"""\\begin{{table}}[h]
\\centering
\\begin{{tabular}}{{lrrrr}}
\\toprule
Accelerated kernel & Markers & A100 & RTX 5070 & Agreement \\\\
\\midrule
{chr(10).join(lines)}
\\bottomrule
\\end{{tabular}}
\\caption{{Device total speedup for every accelerated kernel at the largest
measured batch, as the median of five repetitions. Total speedup covers both
transfer directions and synchronization, so these ratios are comparable with
the last column of Table \\ref{{tab:cuda_elja}} rather than with its kernel
column. Agreement is the worst relative
difference from the scalar path across the whole batch. Hosts are the Elja
A100-PCIE-40GB node and the Terra RTX 5070 workstation, both with 48
individuals. Every median here derives from the per-repetition rows deposited
as \\texttt{{cuda\\_coverage\\_elja\\_a100.csv}} and
\\texttt{{cuda\\_coverage\\_terra\\_rtx5070.csv}}, so each ratio can be
recomputed from the raw measurements.}}
\\label{{tab:cuda_coverage}}
\\end{{table}}"""


def abstract_sentence(table):
    a100_cross = first_above_ten(table, A100)
    consumer_cross = first_above_ten(table, CONSUMER)
    a100 = float(table[(A100, "ChiSquared", 1_000_000)]["total_speedup"])
    consumer = float(table[(CONSUMER, "ChiSquared", 1_000_000)]["total_speedup"])
    return (
        f"After one in-process initialization, the CUDA p-value backend crossed "
        f"10-fold total speedup at {a100_cross:,} markers on an NVIDIA A100 and at "
        f"{consumer_cross:,} markers on an RTX 5070. At one million markers the "
        f"respective speedups were {a100:.2f}-fold and {consumer:.2f}-fold."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    arguments = parser.parse_args()

    table = load(arguments.summary)
    arguments.output_dir.mkdir(parents=True, exist_ok=True)
    for name, content in [
        ("cuda_elja.tex", crossover_table(table)),
        ("cuda_devices.tex", devices_table(table)),
        ("cuda_coverage.tex", coverage_table(table)),
        ("cuda_abstract.txt", abstract_sentence(table)),
    ]:
        (arguments.output_dir / name).write_text(content + "\n")
        print(f"wrote {arguments.output_dir / name}")


if __name__ == "__main__":
    main()
