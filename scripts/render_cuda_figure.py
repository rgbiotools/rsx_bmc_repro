#!/usr/bin/env python3
"""Render the A100 crossover figure as TikZ from the tracked summary.

Drawing from the summary rather than shipping a plot image keeps the figure and
the tables from drifting, and needs no plotting dependency in the build
environment.
"""

import argparse
import csv
import math
from pathlib import Path

A100 = "NVIDIA A100-PCIE-40GB"
CONSUMER = "NVIDIA GeForce RTX 5070"


def series(rows, device):
    points = sorted(
        (int(r["markers"]), float(r["total_speedup"]))
        for r in rows
        if r["device"] == device and r["kernel"] == "ChiSquared"
    )
    return points


def render(summary_path):
    with open(summary_path, newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))

    a100 = series(rows, A100)
    consumer = series(rows, CONSUMER)
    smallest = min(markers for markers, _ in a100)
    largest = max(markers for markers, _ in a100)
    ceiling = max(speedup for _, speedup in a100 + consumer)

    # Log-spaced x, linear y, both scaled to a single-column figure.
    span = math.log10(largest / smallest)
    x_scale = 6.4 / span
    y_top = 5 * math.ceil(ceiling / 5) + 5
    y_scale = 4.6 / y_top

    def x_of(markers):
        return math.log10(markers / smallest)

    def ticks():
        labels = []
        for markers, _ in a100:
            exponent = int(math.log10(markers))
            if markers == 10**exponent:
                text = {3: "1k", 4: "10k", 5: "100k", 6: "1M", 7: "10M"}.get(
                    exponent, f"$10^{{{exponent}}}$"
                )
            else:
                text = f"{markers // 10**6}M"
            labels.append(f"{x_of(markers):.4f}/{{{text}}}")
        return ", ".join(labels)

    def plot(points, colour):
        coordinates = " ".join(f"({x_of(m):.4f},{s:.3f})" for m, s in points)
        dots = "\n".join(
            f"  \\fill[{colour}] ({x_of(m):.4f},{s:.3f}) circle (1.6pt);" for m, s in points
        )
        return f"  \\draw[very thick,{colour}] plot coordinates {{{coordinates}}};\n{dots}"

    y_ticks = [y for y in range(0, y_top + 1, 10)]
    return f"""\\begin{{figure}}[htbp]
\\centering
\\begin{{tikzpicture}}[x={x_scale:.4f}cm,y={y_scale:.4f}cm]
  \\draw[->] (0,0) -- ({span + 0.25:.4f},0) node[right] {{markers per retained batch}};
  \\draw[->] (0,0) -- (0,{y_top}) node[above] {{total speedup}};
  \\foreach \\x/\\label in {{{ticks()}}} {{
    \\draw (\\x,0) -- (\\x,{-y_top * 0.015:.4f}) node[below] {{\\label}};
  }}
  \\foreach \\y in {{{", ".join(str(y) for y in y_ticks)}}} {{
    \\draw (0,\\y) -- ({-span * 0.012:.4f},\\y) node[left] {{\\y}};
  }}
  \\draw[dashed,gray] (0,10) -- ({span:.4f},10) node[right,black] {{$10\\times$}};
{plot(a100, "blue")}
{plot(consumer, "orange")}
  \\draw[very thick,blue] ({span * 0.06:.4f},{y_top - 4}) -- ({span * 0.14:.4f},{y_top - 4})
    node[right,black] {{A100-PCIE-40GB}};
  \\draw[very thick,orange] ({span * 0.52:.4f},{y_top - 4}) -- ({span * 0.60:.4f},{y_top - 4})
    node[right,black] {{RTX 5070}};
\\end{{tikzpicture}}
\\caption{{Five-repetition CUDA p-value crossover on both devices, including
host--device transfers and synchronization. The dashed line marks ten-fold
total speedup. The accelerated region is the batched Yates statistic and erfc
evaluation; marker parsing, group counting, correction, filtering, and file
output remain on the CPU and are not included in these batch speedups. Drawn
from the same summary as Tables \\ref{{tab:cuda_elja}} and
\\ref{{tab:cuda_devices}}.}}
\\label{{fig:cuda_crossover}}
\\end{{figure}}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    arguments.output.write_text(render(arguments.summary) + "\n")
    print(f"wrote {arguments.output}")


if __name__ == "__main__":
    main()
