#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT_VENDOR="$PROJECT_ROOT/vendor/GroupMemBench"
PROJECT_COMMIT="461f00c3e8a1a4a3a2ed5814b729014502c4702f"
if [ ! -d "$PROJECT_VENDOR/.git" ]; then
  if [ -e "$PROJECT_VENDOR" ]; then
    printf 'The target already exists without Git metadata: %s\n' "$PROJECT_VENDOR" >&2
    exit 1
  fi
  mkdir -p "$PROJECT_ROOT/vendor"
  git init "$PROJECT_VENDOR"
  git -C "$PROJECT_VENDOR" remote add origin https://github.com/UCSB-NLP-Chang/GroupMemBench.git
  git -C "$PROJECT_VENDOR" fetch --depth 1 origin "$PROJECT_COMMIT"
  git -C "$PROJECT_VENDOR" checkout --detach FETCH_HEAD
fi
if [ "$(git -C "$PROJECT_VENDOR" rev-parse HEAD)" != "$PROJECT_COMMIT" ]; then
  printf 'Existing upstream checkout has a different version; no files changed.\n' >&2
  exit 1
fi
git -C "$PROJECT_VENDOR" diff --exit-code --quiet
printf 'Official source and data ready at %s\n' "$PROJECT_COMMIT"
