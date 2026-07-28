#!/bin/bash
set -euo pipefail

source_dir=${1:-$(git rev-parse --show-toplevel)}
output_file=${source_dir}/terra-cuda-final-validation.log
benchmark=${source_dir}/target/release/examples/benchmark_compute_backends

exec > >(tee "${output_file}") 2>&1

echo "rsx_revision=e65a0b83e0241f51e439c7691c5f27590276e20d"
hostname
nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv,noheader
sha256sum "${benchmark}" | sed "s#${source_dir}/##"
"${benchmark}" 1000000 5
