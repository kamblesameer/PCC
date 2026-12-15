# Release Gate

Answers one question from public evidence: **should this version ship?** The result is Go, Conditional or No-Go, with a source link for each check. Decisions use fixed rules in `rules.md`; no AI is involved.

This is an independent demo. It is not linked to the projects it reads.

## Run it on GitHub (free for public repositories)
1. Create a public repository and upload these files, including the `.github` folder.
2. Open **Settings > Pages** and set **Source** to **GitHub Actions**.
3. Open **Actions > Release Gate > Run workflow**. Tick **Also replay past releases** the first time.
4. The page link appears in the finished run. It then refreshes daily.

## Run it on your computer
Needs Python 3.11+ and Git.

    python run.py gate --no-api      # history checks only, no token needed
    python run.py gate               # all checks; set GITHUB_TOKEN first
    python run.py backtest --last 5
    pip install pytest && pytest

## Change it
- Limits, the quick-fix window (14 days now) and sampling: `rules.md`
- Repositories and their critical-bug labels and publishing jobs: `repos.json`

## How it is tested
- **Rules:** every limit is tested on both sides, with known answers.
- **Bad data:** missing, empty or failed replies must never give a Go.
- **Connector:** tested with made-up GitHub replies.
- **Back-test:** replays past releases and compares the warnings with what happened next.

## Back-test finding, 15 December 2026
140 Streamlit feature releases (1.67.0 and earlier); 47 had a patch within 14 days.

| Late-changes rule | Result |
|---|---|
| Patched, when the rule warned | 26.2% |
| Patched, when it did not warn | 43.3% |
| Rule correct | 39.3% |
| Always saying "Go" correct | 66.4% |

The rule did not help, so it is shown for information only. Other limits and windows did not beat "always Go" either.

## Known limits
- A quick patch is only a sign of trouble, not proof.
- Past critical bugs use today's labels, because labels may have changed since.
- Publishing jobs named in `repos.json` are not counted as tests, because they run after the decision to ship.
- Old test results may no longer be available from GitHub.
- Reviews and issue links use a sample of up to 30 changes per release. Changes made by bots are left out of both, and approvals given by bots do not count.
- AI use is counted only when a commit names the tool as co-author.
