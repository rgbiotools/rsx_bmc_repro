#!/bin/bash
#SBATCH --job-name=rsx-cuda-build
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=01:30:00
#SBATCH --output=cuda-build-slurm-%j.out

set -euo pipefail

artifact_dir=${1:-$PWD}
source_dir=${RSX_SOURCE_DIR:-${artifact_dir}/rsx-rs-src}
work_dir=$(mktemp -d /tmp/rsx-cuda-build.XXXXXX)
run_dir=${work_dir}/rsx-rs
micromamba_bin=${MICROMAMBA:-micromamba}

hostname
date --iso-8601=seconds
cp -a "${source_dir}" "${run_dir}"
cd "${run_dir}"
source_revision=e65a0b83e0241f51e439c7691c5f27590276e20d
echo "rsx_revision=${source_revision}"
sha256sum rsxcore/src/commands/process.rs rsxcore/src/commands/pca.rs

export MAMBA_ROOT_PREFIX=${work_dir}/mamba-root
"${micromamba_bin}" create -y -p "${work_dir}/toolchain" \
  -c conda-forge rust=1.89 bzip2=1.0.8 xz zlib pkg-config git c-compiler
eval "$("${micromamba_bin}" shell hook -s bash)"
micromamba activate "${work_dir}/toolchain"
export CARGO_HOME=${work_dir}/cargo-home
export CARGO_TARGET_DIR=${work_dir}/cargo-target
export CARGO_NET_GIT_FETCH_WITH_CLI=true
export GIT_CONFIG_GLOBAL=/dev/null
export GIT_CONFIG_NOSYSTEM=1
cargo --version
rustc --version
git --version

cargo test -p rsxcore --test test_compute_backend \
  --no-default-features --features cuda --no-run
cargo test -p rsxcore --lib \
  --no-default-features --features cuda --no-run
cargo build -p rsx-cli --release \
  --no-default-features --features cuda
cargo build -p rsxcore --release --example benchmark_compute_backends \
  --no-default-features --features cuda

test_binary=$(find "${CARGO_TARGET_DIR}/debug/deps" -maxdepth 1 -type f -executable \
  -name 'test_compute_backend-*' | head -1)
core_tests=$(find "${CARGO_TARGET_DIR}/debug/deps" -maxdepth 1 -type f -executable \
  -name 'rsx_core-*' | head -1)
cp "${test_binary}" "${artifact_dir}/rsx-test-compute-backend"
cp "${core_tests}" "${artifact_dir}/rsx-core-tests"
cp "${CARGO_TARGET_DIR}/release/rsx" "${artifact_dir}/rsx-cuda"
cp "${CARGO_TARGET_DIR}/release/examples/benchmark_compute_backends" \
  "${artifact_dir}/rsx-benchmark-compute"
chmod 755 "${artifact_dir}"/rsx-test-compute-backend \
  "${artifact_dir}"/rsx-core-tests \
  "${artifact_dir}"/rsx-cuda \
  "${artifact_dir}"/rsx-benchmark-compute
sha256sum "${artifact_dir}"/rsx-test-compute-backend \
  "${artifact_dir}"/rsx-core-tests \
  "${artifact_dir}"/rsx-cuda \
  "${artifact_dir}"/rsx-benchmark-compute
date --iso-8601=seconds
