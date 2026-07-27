#!/usr/bin/env python3
"""Run repeated cross-host timing and resource measurements."""

import argparse
import csv
import json
import os
import platform
import shutil
import statistics
import subprocess
import time
from collections import defaultdict
from pathlib import Path


def parse_gnu_time_record(record: str) -> dict[str, float | int]:
    parsed: dict[str, float | int] = {}
    for field in record.strip().split(","):
        key, value = field.split("=", 1)
        parsed[key] = int(value) if key == "max_rss_kb" else float(value)
    return parsed


def summarize_measurements(values: list[float]) -> dict[str, float | int]:
    return {
        "n": len(values),
        "median": statistics.median(values),
        "mean": statistics.mean(values),
        "stdev": statistics.stdev(values) if len(values) > 1 else 0.0,
    }


def hardware_metadata(host_label: str, output_dir: Path) -> dict[str, object]:
    cpu_model = "unknown"
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text(errors="replace").splitlines():
            if line.startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    memory_kb = None
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        for line in meminfo.read_text(errors="replace").splitlines():
            if line.startswith("MemTotal:"):
                memory_kb = int(line.split()[1])
                break
    disk = shutil.disk_usage(output_dir)
    return {
        "host": host_label,
        "hostname": platform.node(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_model": cpu_model,
        "logical_cpus": os.cpu_count(),
        "memory_kb": memory_kb,
        "filesystem_total_bytes": disk.total,
        "filesystem_free_bytes": disk.free,
    }


def expanded_argv(
    argv: list[str],
    output_dir: Path,
    repetition: int,
    threads: int | str,
) -> list[str]:
    values = {
        "output_dir": str(output_dir),
        "rep": repetition,
        "threads": threads,
    }
    return [argument.format(**values) for argument in argv]


def run_case(case: dict[str, object], host: str, repetition: int, output_dir: Path) -> dict[str, object]:
    configured_threads = case.get("threads")
    threads: int | str = (
        "default" if configured_threads is None else int(configured_threads)
    )
    argv = expanded_argv(list(case["argv"]), output_dir, repetition, threads)
    stem = "_".join(
        [
            str(case["dataset"]),
            str(case["implementation"]),
            str(case["command"]),
            f"t{threads}",
            f"r{repetition}",
        ]
    )
    timing_path = output_dir / f"{stem}.time"
    stdout_path = output_dir / f"{stem}.stdout"
    stderr_path = output_dir / f"{stem}.stderr"
    with stdout_path.open("w") as stdout, stderr_path.open("w") as stderr:
        started = time.perf_counter()
        process = subprocess.Popen(
            argv,
            stdout=stdout,
            stderr=stderr,
        )
        _, status, usage = os.wait4(process.pid, 0)
        process.returncode = os.waitstatus_to_exitcode(status)
        wall_seconds = time.perf_counter() - started
    measurement = {
        "wall_seconds": wall_seconds,
        "user_seconds": usage.ru_utime,
        "system_seconds": usage.ru_stime,
        "max_rss_kb": usage.ru_maxrss,
    }
    timing_path.write_text(
        ",".join(f"{key}={value}" for key, value in measurement.items()) + "\n"
    )
    row = {
        "host": host,
        "dataset": case["dataset"],
        "implementation": case["implementation"],
        "command": case["command"],
        "threads": threads,
        "repetition": repetition,
        **measurement,
        "exit_code": process.returncode,
    }
    if process.returncode != 0:
        raise subprocess.CalledProcessError(process.returncode, argv)
    return row


RAW_FIELDS = [
    "host",
    "dataset",
    "implementation",
    "command",
    "threads",
    "repetition",
    "wall_seconds",
    "user_seconds",
    "system_seconds",
    "max_rss_kb",
    "exit_code",
]


def write_csv(path: Path, fields: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def summarize_rows(rows: list[dict[str, object]]) -> tuple[list[str], list[dict[str, object]]]:
    grouped: dict[tuple[object, ...], list[dict[str, object]]] = defaultdict(list)
    keys = ("host", "dataset", "implementation", "command", "threads")
    for row in rows:
        grouped[tuple(row[key] for key in keys)].append(row)

    metrics = ("wall_seconds", "user_seconds", "system_seconds", "max_rss_kb")
    fields = list(keys) + ["n"]
    for metric in metrics:
        fields.extend(f"{metric}_{name}" for name in ("median", "mean", "stdev"))
    output = []
    for group_key, group_rows in sorted(grouped.items()):
        row = dict(zip(keys, group_key, strict=True))
        row["n"] = len(group_rows)
        for metric in metrics:
            summary = summarize_measurements([float(item[metric]) for item in group_rows])
            for name in ("median", "mean", "stdev"):
                row[f"{metric}_{name}"] = summary[name]
        output.append(row)
    return fields, output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    config = json.loads(args.config.read_text())
    args.output_dir.mkdir(parents=True, exist_ok=True)
    host = os.environ.get("RSX_BENCH_HOST", str(config["host_label"]))
    repetitions = int(config.get("repetitions", 3))
    rows = []
    for case in config["cases"]:
        for repetition in range(1, repetitions + 1):
            rows.append(run_case(case, host, repetition, args.output_dir))

    write_csv(args.output_dir / "response_benchmarks_raw.csv", RAW_FIELDS, rows)
    summary_fields, summary_rows = summarize_rows(rows)
    write_csv(
        args.output_dir / "response_benchmarks_summary.csv",
        summary_fields,
        summary_rows,
    )
    (args.output_dir / "hardware.json").write_text(
        json.dumps(hardware_metadata(host, args.output_dir), indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
