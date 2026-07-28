#!/bin/bash
#SBATCH --job-name=findzx-literature
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:30:00
#SBATCH --output=/users/home/rog32/rsx-resubmission-bin/findzx-slurm-%j.out

set -euo pipefail

artifact_dir=/users/home/rog32/rsx-resubmission-bin
source_dir=${artifact_dir}/findZX-src
work_dir=$(mktemp -d /tmp/findzx-literature.XXXXXX)
env_dir=${work_dir}/findzx-env
frontend_dir=${work_dir}/frontend
run_dir=${work_dir}/findZX

hostname
date --iso-8601=seconds
cp -a "${source_dir}" "${run_dir}"
cd "${run_dir}"
source_revision=e926637ac341815cc3cb7b425e15be5fe2016951
echo "findZX_revision=${source_revision}"
patch -p1 < "${artifact_dir}/findzx-dependency-compat.patch"
sha256sum "${artifact_dir}/findzx-dependency-compat.patch"
sha256sum .test/AloPal_v1_subset.fasta .test/subset_SRR96551*.fq.gz .test/units.tsv

export MAMBA_ROOT_PREFIX=${work_dir}/mamba-root
/users/home/rog32/.local/bin/micromamba create -y -p "${env_dir}" \
  -c conda-forge -c bioconda \
  python=3.10 setuptools=59.8.0 snakemake=6.4.0 \
  snakemake-wrapper-utils=0.2.0

eval "$(/users/home/rog32/.local/bin/micromamba shell hook -s bash)"
micromamba activate "${env_dir}"
mkdir -p "${frontend_dir}"
install -m 0755 "${artifact_dir}/micromamba-compat-wrapper.sh" "${frontend_dir}/mamba"
install -m 0755 "${artifact_dir}/micromamba-compat-wrapper.sh" "${frontend_dir}/conda"
mkdir -p "${frontend_dir}/bin"
install -m 0644 "${artifact_dir}/conda-compat-activate.sh" "${frontend_dir}/bin/activate"
mkdir -p "${frontend_dir}/pycompat"
ln -s "${env_dir}/lib/python3.10/site-packages/setuptools/_distutils" \
  "${frontend_dir}/pycompat/distutils"
export PATH=${frontend_dir}:${PATH}
export CONDA_CHANNEL_PRIORITY=flexible
export MAMBA_DOWNLOAD_THREADS=1
python --version
snakemake --version
mamba --version

/usr/bin/time -v snakemake \
  -s workflow/findZX \
  --configfile .test/config.yml \
  --cores 4 \
  -R all \
  --use-conda

find results/howler_monkey_test_dataset/output -type f -printf '%P\t%s\n' | sort
tar -czf "${artifact_dir}/findzx-${SLURM_JOB_ID}-results.tar.gz" \
  results/howler_monkey_test_dataset/output \
  .snakemake/log
sha256sum "${artifact_dir}/findzx-${SLURM_JOB_ID}-results.tar.gz"
date --iso-8601=seconds
