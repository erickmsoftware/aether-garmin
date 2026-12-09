#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_NAME="${1:-aether-garmin}"

cd "$REPO_DIR"

if ! gh auth status >/dev/null 2>&1; then
  echo "GitHub CLI is not authenticated yet."
  echo "Run: gh auth login"
  echo "Then re-run: ./publish_to_github.sh"
  exit 1
fi

LOGIN="$(gh api user --jq .login)"
FULL_REPO="${LOGIN}/${REPO_NAME}"

echo "Authenticated as: ${LOGIN}"
echo "Target public repository: https://github.com/${FULL_REPO}"

if gh repo view "${FULL_REPO}" >/dev/null 2>&1; then
  if ! git remote get-url origin >/dev/null 2>&1; then
    git remote add origin "https://github.com/${FULL_REPO}.git"
  fi
  git push -u origin main
else
  gh repo create "${REPO_NAME}" \
    --public \
    --description "Aether Suite (Aether Chrono & Aether AI) for Garmin Connect IQ — self-hosted HTTPS bridge, setup docs & privacy policy" \
    --source=. \
    --remote=origin \
    --push
fi

echo "Configuring GitHub Pages (GitHub Actions workflow from docs/)..."
gh api -X POST "repos/${FULL_REPO}/pages" -f build_type=workflow >/dev/null 2>&1 \
  || gh api -X PUT "repos/${FULL_REPO}/pages" -f build_type=workflow >/dev/null 2>&1 \
  || true

gh workflow run pages.yml --repo "${FULL_REPO}" >/dev/null 2>&1 || true

echo ""
echo "=================================================================="
echo "  PUBLIC REPO & DOCS URLS READY FOR GARMIN CONNECT IQ STORE"
echo "=================================================================="
echo "  GitHub Repo:        https://github.com/${FULL_REPO}"
echo "  Website URL:        https://${LOGIN}.github.io/${REPO_NAME}/"
echo "  Privacy Policy URL: https://${LOGIN}.github.io/${REPO_NAME}/privacy.html"
echo "  Support URL:        https://${LOGIN}.github.io/${REPO_NAME}/support.html"
echo "=================================================================="
echo "(GitHub Pages workflow finishes deploying in ~30-60 seconds.)"
