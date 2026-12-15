#!/usr/bin/env bash
# usage: ./scripts/set-repo-url.sh <github-username>
set -euo pipefail

USERNAME="${1:?usage: $0 <github-username>}"
# GHCR wants lowercase
LOWER="$(printf '%s' "$USERNAME" | tr '[:upper:]' '[:lower:]')"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

replace() { # sed -i that works on both Linux and macOS
  local pattern="$1"; shift
  for f in "$@"; do
    sed -i.bak "$pattern" "$f" && rm -f "$f.bak"
  done
}

replace "s/YOUR_GITHUB_USERNAME/${USERNAME}/g" "$ROOT"/argocd/*.yaml "$ROOT"/argocd/apps/*.yaml "$ROOT/README.md"
replace "s/your_github_username/${LOWER}/g" "$ROOT"/charts/demo-app/values*.yaml

echo "Updated repo URLs to github.com/${USERNAME} and images to ghcr.io/${LOWER}."
echo "Commit and push these changes before running 'make up'."
