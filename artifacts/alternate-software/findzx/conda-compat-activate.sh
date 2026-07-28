environment_path=$1
frontend_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
export CONDA_PREFIX=${environment_path}
export PATH=${environment_path}/bin:${PATH}
export PYTHONPATH=${frontend_root}/pycompat${PYTHONPATH:+:${PYTHONPATH}}

if [[ -d ${environment_path}/etc/conda/activate.d ]]; then
  for activation_script in "${environment_path}"/etc/conda/activate.d/*.sh; do
    if [[ -f ${activation_script} ]]; then
      source "${activation_script}"
    fi
  done
fi
