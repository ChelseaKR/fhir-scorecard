#!/usr/bin/env bash
# Probe all enabled registry endpoints from an independent off-network vantage and
# publish the timestamped probe artifact onto origin/external-probes via git plumbing,
# without touching main or data/history.json. See docs/independent-vantage.md.
set -euo pipefail

VANTAGE="${FHIR_VANTAGE:-davis-ca/residential}"
OUT_FILE="${FHIR_PROBE_OUT:-.cache/probes-davis-ca-residential.json}"
DEST_NAME="$(basename "$OUT_FILE")"

mkdir -p "$(dirname "$OUT_FILE")"
.venv/bin/fhir-scorecard probe \
  --registry data/registry.json \
  --vantage "$VANTAGE" \
  --out "$OUT_FILE"

stamped="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
blob="$(git hash-object -w "$OUT_FILE")"
tree="$(printf '100644 blob %s\t%s\n' "$blob" "$DEST_NAME" | git mktree)"
commit="$(git commit-tree "$tree" -m "probe($VANTAGE): $stamped")"
git push origin "$commit:refs/heads/external-probes" --force
printf 'Published %s (%s) to origin/external-probes at %s\n' "$DEST_NAME" "$VANTAGE" "$commit"
