#!/bin/bash

set -euo pipefail
cd "$(dirname "$0")"

IMAGE=ghcr.io/uptech-io/npa
version=$(sed -n 's/^version = "\(.*\)"$/\1/p' rootfs/app/pyproject.toml)

commit=$(git rev-parse --short=12 HEAD)
changed=$(git status --porcelain -- Dockerfile .dockerignore build rootfs)

ignored=$(
    git ls-files --others --ignored --exclude-standard \
        -- build rootfs \
        ':(exclude)rootfs/app/.venv' \
        ':(exclude,glob)**/__pycache__/**' \
        ':(exclude,glob)**/.env'
)

if [ -n "$changed$ignored" ]; then
    commit="$commit-dirty"
fi

docker build --pull \
    -t "$IMAGE:$version-$commit" \
    -t "$IMAGE:${version%%.*}" \
    .

echo "imagem: $IMAGE:$version-$commit (tambem marcada como $IMAGE:${version%%.*})"
