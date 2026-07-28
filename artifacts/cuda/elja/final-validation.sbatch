#!/bin/bash
#SBATCH --job-name=rsx-cuda-validate
#SBATCH --partition=gpu-1xA100
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:20:00
#SBATCH --output=slurm-%j.out

set -euo pipefail

artifact_dir=${1:-$PWD}
runtime_dir=$(mktemp -d /tmp/rsx-cuda-runtime.XXXXXX)
micromamba_bin=${MICROMAMBA:-micromamba}

echo "rsx_revision=e65a0b83e0241f51e439c7691c5f27590276e20d"
hostname
nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv,noheader
export MAMBA_ROOT_PREFIX=${runtime_dir}/mamba-root
"${micromamba_bin}" create -y -p "${runtime_dir}/runtime" \
  -c conda-forge bzip2=1.0.8 xz zlib cuda-nvrtc=12.2
export LD_LIBRARY_PATH=${runtime_dir}/runtime/lib${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}
ldconfig -p | grep -E 'libcuda'
ls -l "${runtime_dir}/runtime/lib"/libnvrtc.so* "${runtime_dir}/runtime/lib"/libbz2.so*
sha256sum \
  "${artifact_dir}/rsx-test-compute-backend" \
  "${artifact_dir}/rsx-core-tests" \
  "${artifact_dir}/rsx-cuda" \
  "${artifact_dir}/rsx-benchmark-compute" \
  "${artifact_dir}/rana_markers_table.tsv" \
  "${artifact_dir}/rana_popmap.tsv"
export RUST_LOG=info
"${artifact_dir}/rsx-test-compute-backend" --nocapture
"${artifact_dir}/rsx-core-tests" \
  commands::signif::tests::signif_cuda_matches_cpu_output \
  --exact --nocapture

"${artifact_dir}/rsx-benchmark-compute" 1000000 5

/usr/bin/time -v "${artifact_dir}/rsx-cuda" signif \
  --markers-table "${artifact_dir}/rana_markers_table.tsv" \
  --popmap "${artifact_dir}/rana_popmap.tsv" \
  --output-file "${runtime_dir}/rana-cpu.tsv" \
  --min-depth 1 \
  --groups male,female \
  --correction fdr \
  --test chisq \
  --backend cpu

/usr/bin/time -v "${artifact_dir}/rsx-cuda" signif \
  --markers-table "${artifact_dir}/rana_markers_table.tsv" \
  --popmap "${artifact_dir}/rana_popmap.tsv" \
  --output-file "${runtime_dir}/rana-cuda.tsv" \
  --min-depth 1 \
  --groups male,female \
  --correction fdr \
  --test chisq \
  --backend cuda

cmp "${runtime_dir}/rana-cpu.tsv" "${runtime_dir}/rana-cuda.tsv"
sha256sum "${runtime_dir}/rana-cpu.tsv" "${runtime_dir}/rana-cuda.tsv"
