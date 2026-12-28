#!/usr/bin/env bash
# Membuat repo GitHub baru (privat). Perlu GitHub CLI: gh auth login
set -euo pipefail
git init -b main
git add .
git commit -m "Awal: AI Design Automation"
gh repo create "${1:-ai-design-automation}" --private --source=. --push
