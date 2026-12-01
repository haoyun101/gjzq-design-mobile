#!/usr/bin/env bash
# Netlify: 0 skips, nonzero builds. Unknown baselines must build.
base="${CACHED_COMMIT_REF:-}"
current="${COMMIT_REF:-HEAD}"
if [ -z "$base" ] || [ "$base" = "$current" ]; then
  echo "No usable cached baseline; continue deployment."
  exit 1
fi
if ! git cat-file -e "$base^{commit}" 2>/dev/null || ! git cat-file -e "$current^{commit}" 2>/dev/null; then
  echo "Baseline unavailable; continue deployment."
  exit 1
fi
git diff --quiet "$base" "$current" -- site/
result=$?
if [ "$result" -eq 0 ]; then
  echo "site/ unchanged; skip deployment."
  exit 0
fi
echo "site/ changed or comparison unavailable; continue deployment."
exit 1
