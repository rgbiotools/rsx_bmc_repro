#!/usr/bin/env python3
"""Run repeated cross-host timing and resource measurements."""

import statistics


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
