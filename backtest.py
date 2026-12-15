"""Did past releases need a quick patch, and would our rules have warned us?"""
from datetime import timedelta
from itertools import pairwise


def features(all_releases):
    """Patch releases are left out: their fixes are copied in just before release, so they always look late."""
    return [r for r in all_releases if r["version"][-1] == 0]


def feature_releases(all_releases, days, now):
    """Feature releases (x.y.0) with the previous one. Skips those too recent to judge."""
    patches = {r["version"]: r["date"] for r in all_releases if r["version"][-1] == 1}
    result = []
    for previous, r in pairwise(features(all_releases)):
        if r["date"] + timedelta(days=days) <= now:
            patch = patches.get((*r["version"][:-1], 1))
            result.append((previous, r, bool(patch and patch - r["date"] <= timedelta(days=days))))
    return result


def score(flags):
    """flags: list of (warned, needed_fix). 'always_go' is what you get by never warning."""
    n = len(flags)
    if not n:
        return None
    warned = [fix for w, fix in flags if w]
    quiet = [fix for w, fix in flags if not w]
    return {"releases": n, "quick_fixes": sum(f for _, f in flags),
            "correct_pct": round(100 * sum(w == f for w, f in flags) / n, 1),
            "always_go_pct": round(100 * sum(not f for _, f in flags) / n, 1),
            "fix_rate_when_warned": round(100 * sum(warned) / len(warned), 1) if warned else None,
            "fix_rate_when_not_warned": round(100 * sum(quiet) / len(quiet), 1) if quiet else None}
