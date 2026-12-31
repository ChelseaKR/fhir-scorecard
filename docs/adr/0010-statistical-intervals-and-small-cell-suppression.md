# 0010. Statistical intervals and small-cell suppression on published shares

## Status

Accepted - 2026-12-31

## Context

`src/fhir_scorecard/statistics.py` shipped in `0.3.0` (`#103`) with 95% Wilson score confidence
interval arithmetic (`method="wilson-score"`), optional finite-population correction, and explicit
`Proportion` / `Refusal` return types, deliberately carrying no default threshold until a policy
decision fixed the small-cell floors for this observatory's two distinct kinds of published
proportions:

1. **Named-organization publishing shares** on `/coverage/`, `api/coverage.json`, and per-cohort
   pages (`/<cohort>/`), where the denominator is a roster of healthcare organizations (from 2
   issuers in a small state up to 176 across the PY2026 federal-marketplace frame).
2. **Per-endpoint rolling availability shares** on `/availability/`, `/history/<id>/`, and
   `api/history/<id>.json`, where the denominator is the number of daily observations recorded in
   `data/history.json`, already governed by `MIN_OBSERVATIONS_TO_REPORT = 14` (ADR 0005).

Publishing a bare percentage over a three-issuer state ("33.3%") implies precision a three-row
denominator does not have, while adding columns to `dataset.csv` or `scorecards.json` without a
migration reason would disturb downstream consumers and `tools/verify_live_site.py`.

## Decision

Wire `statistics.estimate_proportion` into the site and JSON API surfaces under four rules:

1. **Two explicit floors, each matching the unit being counted.**
   - **Organization shares (`ORG_SHARE_SUPPRESSION_THRESHOLD = 20`)** in `coverage.py` and
     `site.cohort_page`, matching `mrf-honest` ADR 0007: below 20 reviewed organizations a 95%
     Wilson interval at `p = 0.5` spans more than `0.401` of the probability scale, so raw counts
     (`k of n`) are printed and any percentage is suppressed (`Refusal(reason="below_threshold")`).
     At or above 20 reviewed organizations (California's 27-organization cohort and the national
     176-organization federal-marketplace frame), the point percentage and 95% Wilson score
     interval are published together.
   - **Per-endpoint availability shares (`MIN_OBSERVATIONS_TO_REPORT = 14`)** in `archive.py` and
     `leaderboard.py`, keeping the existing ADR 0005 observation floor and attaching the 95%
     Wilson score interval (`answered_estimate` in `api/history/<id>.json` and the `95% Wilson
     interval` column on `/availability/`) to every endpoint at or above 14 observations.
2. **Finite-population correction (`universe_size`) applies only to partial frame reviews.** When
   a subset `n < N` of a fixed frame of size `N` has been reviewed, `coverage.publishing_estimate`
   passes `universe_size=len(orgs)` so the Wilson margin contracts by `sqrt((N - n) / (N - 1))`.
   When all rows of the frame are reviewed (`n == N`, as in the completed 176-of-176 PY2026
   census), `statistics._fpc` returns `1.0` (`finite_population_correction=False`), leaving the
   standard superpopulation Wilson score interval intact rather than collapsing uncertainty to a
   degenerate zero-width point.
3. **Unreviewed rows never enter a numerator or denominator.** `coverage.publishing_estimate`
   computes its share strictly over `[org for org in orgs if org.reviewed]`, delegating to
   `coverage.publishing_rate` so the refusal against mixing unreviewed backlog with reviewed
   silence remains enforced.
4. **Machine-readable JSON exports, stable `dataset.csv` and `scorecards.json`.** Coverage
   intervals and per-state counts/refusals are exported at `api/coverage.json`, and per-endpoint
   availability intervals are exported as `answered_estimate` in `api/history/<id>.json`, leaving
   the 20-column `dataset.csv` schema and `scorecards.json` contract unchanged.

## Consequences

- Every individual state marketplace cohort (2 to 15 issuers) prints exact counts (`k of n`) and
  suppresses bare percentages both on its cohort page and in `api/coverage.json`, while the
  27-organization California cohort and the 176-organization national census publish percentages
  with 95% Wilson score intervals.
- `/availability/` orders endpoints above the 14-observation floor as before and now shows the
  95% Wilson interval alongside each point share, making sample-size differences between newly
  floored endpoints (`n = 14`) and long-running entries (`n = 90`) visible at a glance.
- Downstream consumers of `dataset.csv` and `scorecards.json` require zero schema changes.
