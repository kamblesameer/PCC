"""Collect facts for one release. Git gives history; the GitHub API gives bugs, tests and reviews.
Anything that cannot be read becomes None ("Not available"), never zero."""
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

AI_TRAILER = re.compile(r"^co-authored-by:.*\b(claude|copilot|cursor|codex|devin|gemini)\b", re.I | re.M)
GOOD = {"success", "neutral", "skipped"}


def pct(part, whole):
    return round(100 * part / whole, 1) if whole else None


# ---------- git ----------
def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stdout


def clone(repo, root="data"):
    """History only, no file contents, so even large repos stay small."""
    folder = Path(root) / (repo.replace("/", "__") + ".git")
    if folder.exists():
        git(folder, "fetch", "-q", "--tags", "origin")
    else:
        folder.parent.mkdir(exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--bare", "--filter=tree:0",
                        f"https://github.com/{repo}", str(folder)], check=True)
    return folder


def releases(folder, tag_pattern):
    """All matching releases, oldest version first."""
    found = []
    for tag in git(folder, "tag").split():
        if re.fullmatch(tag_pattern, tag):
            sha, when = git(folder, "log", "-1", "--format=%H %cI", f"{tag}^{{commit}}").split()
            found.append({"tag": tag, "version": tuple(map(int, re.findall(r"\d+", tag))),
                          "sha": sha, "date": datetime.fromisoformat(when)})
    return sorted(found, key=lambda r: r["version"])


def commits(folder, old, new):
    raw = git(folder, "log", "--first-parent", "--format=%H%x1f%cI%x1f%s%x1f%b%x1e", f"{old}..{new}")
    result = []
    for entry in filter(str.strip, raw.split("\x1e")):
        sha, when, subject, body = entry.strip("\n").split("\x1f")
        prs = re.findall(r"\(#(\d+)\)", subject)
        result.append({"sha": sha, "date": datetime.fromisoformat(when), "pr": int(prs[-1]) if prs else None,
                       "ai": bool(AI_TRAILER.search(body))})
    return result


# ---------- GitHub API ----------
def api(path, **params):
    url = f"https://api.github.com/{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "release-gate"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as reply:
        return json.load(reply)


def pages(path, key=None, **params):
    page = 1
    while True:
        data = api(path, per_page=100, page=page, **params)
        items = data[key] if key else data
        yield from items
        if len(items) < 100:
            return
        page += 1


def critical_bugs(repo, labels, when):
    """Bugs open on the release date. Uses today's labels, as GitHub does not list past ones here."""
    if not labels:
        return None, "No critical-bug label is set for this repo"
    open_then = set()
    for label in labels:
        api(f"repos/{repo}/labels/{urllib.parse.quote(label, safe='')}")  # a wrong label must not look like zero bugs
        found = [*pages(f"repos/{repo}/issues", labels=label, state="open"),
                 *pages(f"repos/{repo}/issues", labels=label, state="closed",
                        since=when.astimezone().isoformat())]
        for i in found:
            closed = i["closed_at"] and datetime.fromisoformat(i["closed_at"])
            if "pull_request" not in i and datetime.fromisoformat(i["created_at"]) <= when \
                    and (not closed or closed > when):
                open_then.add(i["number"])
    return len(open_then), ", ".join(f"#{n}" for n in sorted(open_then)[:10]) or "None open"


def tests_passed(repo, sha, publish_jobs=()):
    """Publishing jobs run after the decision to ship, so they are not evidence for it."""
    found = list(pages(f"repos/{repo}/commits/{sha}/check-runs", key="check_runs"))
    runs = [r for r in found if r["name"] not in publish_jobs]
    if not runs:
        return None, "No automated check results found for this version"
    bad = [f"{r['name']} ({r['conclusion'] or 'not finished'})" for r in runs if r["conclusion"] not in GOOD]
    good = len(runs) - len(bad)
    return pct(good, len(runs)), f"{good} of {len(runs)} checks passed" + (
        f". Not passed: {', '.join(bad[:5])}" if bad else "") + (
        f". {len(found) - len(runs)} publishing jobs left out" if len(found) > len(runs) else "")


def sample(items, limit):
    """Evenly spaced and repeatable, so two runs always check the same items."""
    return items if len(items) <= limit else [items[i * len(items) // limit] for i in range(limit)]


def review_and_links(repo, changes, limit, issue_pattern, when):
    """A change with no pull request counts as not reviewed and not linked.
    Only approvals by people count. Changes made by bots are left out of both."""
    chosen, reviewed, linked, bots = sample(changes, limit), 0, 0, 0
    for c in chosen:
        if c["pr"] is None:
            continue
        pr = api(f"repos/{repo}/pulls/{c['pr']}")
        if pr["user"].get("type") == "Bot":
            bots += 1
            continue
        linked += bool(re.search(issue_pattern, pr["body"] or "", re.I))
        reviewed += any(r["state"] == "APPROVED" and r["user"] and r["user"].get("type") != "Bot"
                        and r["user"]["login"] != pr["user"]["login"]
                        and datetime.fromisoformat(r["submitted_at"]) <= when
                        for r in pages(f"repos/{repo}/pulls/{c['pr']}/reviews"))
    people = len(chosen) - bots
    note = f"{bots} bot changes left out; sample from {len(changes)} changes"
    return ((pct(reviewed, people), f"{reviewed} of {people} approved by a person, {note}"),
            (pct(linked, people), f"{linked} of {people} linked, {note}"))


def collect(config, folder, previous, release, settings, use_api=True):
    repo, when = config["repo"], release["date"]
    web = f"https://github.com/{repo}"
    changes = commits(folder, previous["tag"], release["tag"])
    late = sum(c["date"] > when - timedelta(days=settings["late_window_days"]) for c in changes)
    ai = sum(c["ai"] for c in changes)
    compare = f"{web}/compare/{previous['tag']}...{release['tag']}"
    facts = {"late_changes_pct": {"value": pct(late, len(changes)), "url": compare,
                                  "note": f"{late} of {len(changes)} changes"}}

    def add(names, read, url):
        try:
            answers = read() if use_api else [(None, "GitHub API not used")] * len(names)
        except (urllib.error.URLError, TimeoutError, KeyError, TypeError, ValueError) as error:
            answers = [(None, f"Could not read: {error}")] * len(names)
        for name, (value, note) in zip(names, answers):
            facts[name] = {"value": value, "note": note, "url": url}

    add(["critical_bugs"], lambda: [critical_bugs(repo, config["critical_labels"], when)], f"{web}/issues")
    add(["tests_passed_pct"], lambda: [tests_passed(repo, release["sha"], config.get("publish_jobs", ()))], f"{web}/commit/{release['sha']}")
    add(["reviewed_pct", "issue_linked_pct"], lambda: review_and_links(
        repo, changes, settings["max_prs"], settings["issue_pattern"], when), compare)
    return facts, {"changes": len(changes), "ai_labelled": ai, "ai_labelled_pct": pct(ai, len(changes))}
