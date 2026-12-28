#!/usr/bin/env bash
# Fails if a saved record was changed, renamed or deleted between two commits.
# Usage: check_records.sh <old> [<new>]   With one argument, compares with the staged files.
set -euo pipefail
folders=(data/public/forecasts data/public/official data/public/wind_solar data/public/scores)
if [ $# -eq 2 ]; then range=("$1" "$2"); else range=(--cached "$1"); fi
changed=$(git diff --no-renames --diff-filter=a --name-only "${range[@]}" -- "${folders[@]}")
if [ -n "$changed" ]; then
  echo "Saved records must never change:"
  echo "$changed"
  exit 1
fi
echo "No saved record was changed."
