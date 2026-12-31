# Turning grade-history recording on and off

Recording is built and **off**. Merging the change that added this page changes nothing on the
live site. The decision is `docs/adr/0008-grade-history.md`; this page is the operating
procedure for the switch.

## What the switch is

One job-level variable in `.github/workflows/pages.yml`, `RECORD_GRADE_HISTORY`, in the `grade`
job. It is `true` only when one of these holds, and `false` otherwise:

- the repository variable `GRADE_HISTORY_RECORDING` is exactly `true`. This covers the scheduled
  daily run.
- the run was started with `workflow_dispatch` and the `record_grade_history` box ticked. The box
  defaults to unticked. This covers a one-off run and does not persist to later runs.

It is read by three steps, all in the `grade` job: restoring the record, passing the flag, and
persisting the file. The `probe` jobs never see it, and they never pass `--grade-history`,
because each grades one vantage and must not write the record.

## Turn it on

1. Optional rehearsal, writes only to the branch: run `grade-and-publish` by hand from the
   Actions tab with `record_grade_history` ticked. This publishes the site and starts the record
   on that day.
2. For the daily run, set the repository variable (Settings, Secrets and variables, Actions,
   Variables tab): name `GRADE_HISTORY_RECORDING`, value `true`. Or with the CLI,
   `gh variable set GRADE_HISTORY_RECORDING --body true`.
3. After the next run, check that the `capability-history` branch has `grade-history.json` beside
   `history.json`, and that `https://chelseakr.github.io/fhir-scorecard/api/grade-history/` files exist for the
   endpoints graded. The record starts on that run's date and says nothing about earlier days.
4. Revisit the sentences that say the record "has never retained a grade" (`/over-time/` and the
   README). They stay true of `data/history.json`, and ADR 0008 asks that they say a separate
   record starts on its first date.

## Turn it off

Delete the variable (`gh variable delete GRADE_HISTORY_RECORDING`) or set it to anything other
than `true`, and do not tick the box. The next run passes no flag, publishes output identical to
a run before ADR 0008 (the `grade_change` keys and `api/grade-history/` files disappear from the
site), and carries the existing `grade-history.json` on the branch forward untouched. Switching
off never deletes the record. Turning it on again continues it; a run dated before its newest row
is refused.

To remove the record itself, that is a separate, deliberate edit of the `capability-history`
branch, and the ADR's reversal list applies.

## What it stores

- File: `grade-history.json` at the root of the `capability-history` branch, restored to
  `data/grade-history.json` during the run. Nothing else is written, and the persist step writes
  only `history.json` and this file.
- Per endpoint id, rows of `{"date", "grade"}` and nothing else: the date of the run and the
  letter it published, or the literal `not observed` where it published none. Absence is that
  literal, never a zero and never a failing letter, and a run that observed nothing is not read
  as a fall.
- No score, finding, latency, vantage, name, URL or free text. The ids are the registry's
  endpoint ids. This is endpoint metadata only; it holds nothing about a person and no health
  information, because the scorecard grades a server's public CapabilityStatement and never a
  patient record.
- A secret is never read or written by these steps. The push uses the credential the existing
  history step already used.

## Size (assumed)

ADR 0008 measured about 2.2 MB a year at 88 endpoints with one row a day in the repository's
`indent=2` style. The registry now lists 125 endpoints, so the same arithmetic gives roughly
3.1 MB a year. Both figures are assumed, not measured on live data: rows are unbounded by design,
and nothing here has been run against the real branch. Compact serialization or run-length rows
are the options if it matters.

## If a run fails after you turn it on

- "exists but is not readable JSON", or a schema version newer than the tool reads: the restore
  step stopped the run on purpose. Fix or inspect the file on the branch; do not delete it to get
  a green run.
- "written by an offline run": a fixture grade reached the live record. Same advice.
- Either failure blocks the daily publish until the variable is removed, so removing the variable
  is the fast way back to a normal run.
