#!/usr/bin/env bash
# Keep one open issue in step with summary.md. Run by the Ordering guides workflow.
set -euo pipefail

label=ordering-guides
gh label create "$label" --description "Product pages behind Fortinet's ordering guides" --force
issue=$(gh issue list --label "$label" --state open --limit 1 --json number --jq '.[0].number // empty')

# The third column of the table: the current guide of each out-of-date page
stale_guides() { { grep -oE '\| \[[A-Za-z0-9 -]+\]\(' || true; } | tr -d '|[]( ' | sort -u; }
stale_guides < summary.md > new.txt

if [ ! -s new.txt ]; then
  # With failed checks, "nothing out of date" isn't known yet: leave the issue alone
  if [ -n "$issue" ] && [ "$CODE" = 0 ]; then
    gh issue close "$issue" --comment "All tracked pages match the current guides."
  fi
  exit 0
fi

{
  cat summary.md
  echo
  echo "[Part number differences for each page]($RUN_URL) · [How to update a page](https://github.com/$GH_REPO/blob/main/tools/ordering-guides/README.md)"
} > body.md

if [ -z "$issue" ]; then
  gh issue create --title "Product pages behind Fortinet's ordering guides" --label "$label" --body-file body.md
  exit 0
fi

gh issue view "$issue" --json body --jq .body | stale_guides > old.txt
gh issue edit "$issue" --body-file body.md
added=$(comm -13 old.txt new.txt)
# Edits don't notify anyone; a comment does
if [ -n "$added" ]; then
  gh issue comment "$issue" --body "Newly out of date: $(echo "$added" | paste -sd, | sed 's/,/, /g')"
fi
