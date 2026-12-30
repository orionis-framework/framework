#!/usr/bin/env bash
# Run inside tests/inertia/browser after npm ci on GitHub-hosted Linux runners.
set -euo pipefail

# A stalled Ubuntu mirror must not consume the entire browser test timeout.
for attempt in 1 2; do
  if timeout --kill-after=30s 4m ./node_modules/.bin/playwright install-deps chromium firefox webkit; then
    exit 0
  else
    status=$?
  fi
  if [[ $attempt == 2 ]]; then
    exit "$status"
  fi
  echo "::warning::Browser dependency installation exited with $status. Retrying once."
  sleep 5
done
