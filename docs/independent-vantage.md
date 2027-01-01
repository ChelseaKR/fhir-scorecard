# Operating an independent off-network vantage

The three GitHub-hosted probing jobs (`ubuntu-latest`, `macos-latest`, `windows-latest`) run on
one cloud provider's address space (`github-actions/*`). An endpoint whose edge WAF or ASN policy
blocks cloud-datacenter addresses fails on all three at once while answering residential or
other-ISP clients normally (measured on `ambetter-centene-provider-directory`, HTTP 403 across all
three CI hosts vs. HTTP 200 with a valid R4 CapabilityStatement from `davis-ca/residential`).

This document describes the off-network probe pipeline that feeds `.github/workflows/pages.yml`
without exposing secrets to the `grade` job or mutating `main`.

## How it works

1. **Probe only, touch nothing else.** An off-network machine runs `fhir-scorecard probe`:

   ```bash
   .venv/bin/fhir-scorecard probe \
     --registry data/registry.json \
     --vantage davis-ca/residential \
     --out .cache/probes-davis-ca-residential.json
   ```

   This performs only the two unauthenticated discovery GETs per enabled registry entry, writes a
   UTC-timestamped `generated_at` envelope, and neither reads `data/history.json` nor builds HTML.

2. **Publish to `origin/external-probes` via git plumbing.** Commit the single file onto the
   orphan/data branch `external-probes` (for example at `13:45 UTC`, 32 minutes before the daily
   `14:17 UTC` `grade-and-publish` schedule):

   ```bash
   blob="$(git hash-object -w .cache/probes-davis-ca-residential.json)"
   tree="$(printf '100644 blob %s\tprobes-davis-ca-residential.json\n' "$blob" | git mktree)"
   commit="$(git commit-tree "$tree" -m "probe(davis-ca/residential): $(date -u +%Y-%m-%dT%H:%M:%SZ)")"
   git push origin "$commit:refs/heads/external-probes" --force
   ```

3. **Validated admission in `pages.yml`.** During the daily `grade` job, the step
   `Restore external off-network vantage probes` fetches `origin/external-probes` and checks every
   `probes-*.json` through `fhir_scorecard.vantage.external_probe_rejection`:
   - **Freshness bound (36 hours):** stale files from a sleeping laptop or retired runner are
     skipped with a log message and never merged into today's consensus.
   - **Future-skew guard (5 minutes):** timestamps in the future are refused.
   - **Namespace isolation:** any external file claiming the reserved `github-actions` network
     prefix (at top level or inside any entry) is refused so an external branch can never spoof a
     CI runner.

4. **Network-split accounting.** Whenever probes from two or more distinct `<network>/<host>`
   networks reconcile, `vantage.compute_network_split` detects whole-network disagreements—cases
   where every reporting host on one network failed (e.g. `github-actions` `forbidden`) while
   another network retrieved the conformance document (`davis-ca` `200 OK`), or vice versa
   (vantage-local TLS interception)—and publishes the structured `network_split` record in
   `api/endpoint/<id>.json` and `network_splits_count` in `api/index.json`.

## One-command publish script (`scripts/publish-external-probe.sh`)

Run `scripts/publish-external-probe.sh` directly or from `launchd` / `cron` to probe all enabled
registry endpoints (including CORS and HSTS response headers) and push the timestamped
`probes-davis-ca-residential.json` artifact onto `origin/external-probes`:

```bash
./scripts/publish-external-probe.sh
```

## macOS `launchd` schedule (`~/Library/LaunchAgents/com.chelseakr.fhir-scorecard-probe.plist`)

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.chelseakr.fhir-scorecard-probe</string>
  <key>WorkingDirectory</key>
  <string>/Users/chelsea/portfolio/fhir-scorecard</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>-lc</string>
    <string>set -euo pipefail; git fetch origin main; .venv/bin/fhir-scorecard probe --registry data/registry.json --vantage davis-ca/residential --out .cache/probes-davis-ca-residential.json; blob=$(git hash-object -w .cache/probes-davis-ca-residential.json); tree=$(printf '100644 blob %s\tprobes-davis-ca-residential.json\n' "$blob" | git mktree); commit=$(git commit-tree "$tree" -m "probe(davis-ca/residential): $(date -u +%Y-%m-%dT%H:%M:%SZ)"); git push origin "$commit:refs/heads/external-probes" --force</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>5</integer>
    <key>Minute</key>
    <integer>45</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>/Users/chelsea/portfolio/fhir-scorecard/.cache/external-probe.log</string>
  <key>StandardErrorPath</key>
  <string>/Users/chelsea/portfolio/fhir-scorecard/.cache/external-probe.err</string>
</dict>
</plist>
```
