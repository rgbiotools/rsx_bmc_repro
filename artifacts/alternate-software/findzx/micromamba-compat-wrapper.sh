#!/bin/bash
set -euo pipefail

frontend=$(basename "$0")
if [[ ${1:-} == --version ]]; then
  printf '%s 4.2.0\n' "${frontend}"
  exit 0
fi

if [[ ${1:-} == info && ${2:-} == --json ]]; then
  printf '{"conda_prefix":"%s"}\n' "$(dirname "$0")"
  exit 0
fi

if [[ ${1:-} == env && ${2:-} == create ]]; then
  arguments=("$@")
  target_prefix=
  for ((index = 0; index < ${#arguments[@]}; index++)); do
    if [[ ${arguments[index]} == --prefix ]]; then
      target_prefix=${arguments[index + 1]}
      break
    fi
  done
  if [[ -n ${target_prefix} && -f ${target_prefix}/env_setup_start ]]; then
    start_marker=${target_prefix}.env_setup_start
    mv "${target_prefix}/env_setup_start" "${start_marker}"
    rmdir "${target_prefix}"
    set +e
    /users/home/rog32/.local/bin/micromamba "${arguments[@]}" --channel-priority flexible
    status=$?
    set -e
    mkdir -p "${target_prefix}"
    mv "${start_marker}" "${target_prefix}/env_setup_start"
    exit "${status}"
  fi
fi

exec /users/home/rog32/.local/bin/micromamba "$@"
