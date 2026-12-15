#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
test -f platform.bundle || { echo 'Missing platform.bundle'; exit 1; }
if [ ! -e .git ]; then git init -b main; fi
if git rev-parse --verify HEAD >/dev/null 2>&1 || git show-ref --quiet || ! git diff --cached --quiet; then
  echo 'Import requires an empty repository with no staged changes.'
  exit 1
fi
git symbolic-ref HEAD refs/heads/main
git fetch --atomic --update-head-ok ./platform.bundle 'refs/heads/*:refs/heads/*'
git reset --mixed HEAD
git status -sb
