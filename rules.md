# Release Gate rules

This file is the only place where rules are kept. Edit a value, commit, and the next run uses it.

**How the decision is made**
- **No-Go**: any blocking check fails.
- **Conditional**: no blocking check fails, but something needs attention or has no data.
- **Go**: every deciding check passes. Missing data can never give a Go.

## Checks

`max` = lower is better. `min` = higher is better.
`blocking`: `yes` can stop a release, `no` can only make it Conditional, `info` is shown but never affects the decision.

`late_changes_pct` is `info` because it did not predict quick fixes in our back-test (see README).

| check | type | pass | warn | blocking | meaning |
|---|---|---|---|---|---|
| critical_bugs | max | 0 | 0 | yes | Critical bugs still open on release day |
| tests_passed_pct | min | 100 | 100 | yes | Automated checks that passed on the release version |
| reviewed_pct | min | 95 | 80 | no | Changes approved by a person other than the author |
| issue_linked_pct | min | 80 | 50 | no | Changes linked to an issue that explains why |
| late_changes_pct | max | 10 | 25 | info | Share of changes added just before release |

## Settings

| setting | value | meaning |
|---|---|---|
| late_window_days | 3 | Changes within this many days of release count as late |
| quick_fix_days | 14 | A patch within this many days counts as a quick fix (back-test only) |
| max_prs | 30 | Pull requests sampled per release, to stay within free API limits |
| issue_pattern | (?:clos\w*\|fix\w*\|resolv\w*):?\s+(?:[\w./-]*#\|https://\S+/issues/)\d+ | What counts as an issue link |
