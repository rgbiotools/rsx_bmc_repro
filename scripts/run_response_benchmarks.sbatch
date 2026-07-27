#!/usr/bin/env bash
#SBATCH --job-name=rsx-response-bench
#SBATCH --cpus-per-task=16
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --output=logs/response-bench-%j.out
#SBATCH --error=logs/response-bench-%j.err

set -euo pipefail

repo_root="${SLURM_SUBMIT_DIR:?submit from the rsx_bmc_repro repository}"
host_label="${RSX_BENCH_HOST:?set RSX_BENCH_HOST to terra or elja}"

cd "${repo_root}"
mkdir -p logs "results/response/${host_label}"

export PATH="${HOME}/.pixi/bin:${PATH}"
command -v pixi
pixi run build-rsx
pixi run build-radsex

pixi run python scripts/run_response_benchmarks.py \
  --config config/response_benchmarks.json \
  --output-dir "results/response/${host_label}"
