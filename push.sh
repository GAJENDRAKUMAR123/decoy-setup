#!/bin/bash

set -e

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$REPO_DIR"

BRANCH="main"
MSG="${1:-Update decoy-setup}"

echo "=== Git Status ==="
git status -s

if [ -z "$(git status --porcelain)" ]; then
    echo "Nothing to commit. Working tree is clean."
    exit 0
fi

echo "=== Staging changes ==="
git add .

echo "=== Committing: $MSG ==="
git commit -m "$MSG"

echo "=== Syncing with origin/$BRANCH ==="
git pull --rebase origin "$BRANCH"

echo "=== Pushing to origin/$BRANCH ==="
git push origin "$BRANCH"

echo "=== Done! ==="
