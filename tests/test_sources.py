"""Made-up GitHub replies with known answers; no network needed."""
import re
import urllib.error
from datetime import datetime, timedelta, timezone

import pytest
import sources
from backtest import feature_releases, score
from gate import evaluate, load_rules

CHECKS, SETTINGS = load_rules()
DAY = datetime(2026, 6, 30, tzinfo=timezone.utc)


def issue(n, created, closed=None, **extra):
    return {"number": n, "created_at": created, "closed_at": closed, **extra}


def fake_api(replies):
    def call(path, **params):
        key = f"{path}?{params['state']}" if "state" in params else path
        if key not in replies:
            raise urllib.error.HTTPError(path, 404, "Not Found", {}, None)
        return replies[key]
    return call


def test_bugs_are_counted_as_of_release_day(monkeypatch):
    monkeypatch.setattr(sources, "api", fake_api({"repos/o/r/labels/P0": {}, "repos/o/r/issues?open": [
        issue(1, "2026-06-01T00:00:00Z"), issue(2, "2026-07-05T00:00:00Z"),
        issue(3, "2026-06-01T00:00:00Z", pull_request={})],
        "repos/o/r/issues?closed": [issue(4, "2026-06-01T00:00:00Z", "2026-07-02T00:00:00Z"),
                                    issue(5, "2026-06-01T00:00:00Z", "2026-06-20T00:00:00Z")]}))
    assert sources.critical_bugs("o/r", ["P0"], DAY) == (2, "#1, #4")


def test_tests_passed(monkeypatch):
    runs = [{"name": "build", "conclusion": c} for c in ("success", "skipped", "failure", None)]
    monkeypatch.setattr(sources, "api", fake_api({"repos/o/r/commits/abc/check-runs": {"check_runs": runs}}))
    assert sources.tests_passed("o/r", "abc") == (
        50, "2 of 4 checks passed. Not passed: build (failure), build (not finished)")
    monkeypatch.setattr(sources, "api", fake_api({"repos/o/r/commits/abc/check-runs": {"check_runs": []}}))
    assert sources.tests_passed("o/r", "abc")[0] is None


def test_self_approval_late_approval_and_missing_pr_do_not_count(monkeypatch):
    def review(who, when="2026-06-01T00:00:00Z", state="APPROVED"):
        return {"state": state, "user": {"login": who}, "submitted_at": when}
    replies = {}
    for n, body, reviews in [(1, "Closes #9", [review("bob")]), (2, None, [review("amy")]),
                             (3, "see #9", [review("bob", "2026-07-09T00:00:00Z")]),
                             (4, "Fixes https://github.com/o/r/issues/7", [review("bob", state="COMMENTED")])]:
        replies[f"repos/o/r/pulls/{n}"] = {"body": body, "user": {"login": "amy"}}
        replies[f"repos/o/r/pulls/{n}/reviews"] = reviews
    monkeypatch.setattr(sources, "api", fake_api(replies))
    changes = [{"pr": n} for n in (1, 2, 3, 4, None)]
    reviewed, linked = sources.review_and_links("o/r", changes, 30, SETTINGS["issue_pattern"], DAY)
    assert (reviewed[0], linked[0]) == (20, 40)


@pytest.mark.parametrize("error", [urllib.error.HTTPError("", 403, "rate limit", {}, None), TimeoutError(), KeyError("x")])
def test_failed_calls_become_not_available(monkeypatch, error):
    def broken(*_, **__):
        raise error
    monkeypatch.setattr(sources, "api", broken)
    monkeypatch.setattr(sources, "commits", lambda *_: [{"date": DAY - timedelta(days=9), "pr": 1, "ai": False}])
    release = {"tag": "1.1.0", "sha": "abc", "date": DAY}
    facts, _ = sources.collect({"repo": "o/r", "critical_labels": ["P0"]}, "", {"tag": "1.0.0"}, release, SETTINGS)
    assert facts["critical_bugs"]["value"] is None
    assert evaluate(facts, CHECKS)[0] == "Conditional"


def test_bot_changes_are_left_out_and_bot_approvals_do_not_count(monkeypatch):
    bot = {"login": "helper[bot]", "type": "Bot"}
    approval = [{"state": "APPROVED", "user": bot, "submitted_at": "2026-06-01T00:00:00Z"}]
    monkeypatch.setattr(sources, "api", fake_api({
        "repos/o/r/pulls/1": {"body": "Fixes #1 in some library", "user": bot},
        "repos/o/r/pulls/2": {"body": "Fixes #2", "user": {"login": "amy", "type": "User"}},
        "repos/o/r/pulls/2/reviews": approval}))
    reviewed, linked = sources.review_and_links("o/r", [{"pr": 1}, {"pr": 2}], 30, SETTINGS["issue_pattern"], DAY)
    assert (reviewed[0], linked[0]) == (0, 100)


def test_publishing_jobs_are_not_tests(monkeypatch):
    runs = [{"name": "unit", "conclusion": "success"}, {"name": "Send tweet", "conclusion": "failure"}]
    monkeypatch.setattr(sources, "api", fake_api({"repos/o/r/commits/abc/check-runs": {"check_runs": runs}}))
    assert sources.tests_passed("o/r", "abc", ["Send tweet"])[0] == 100
    assert sources.tests_passed("o/r", "abc")[0] == 50
    assert sources.tests_passed("o/r", "abc", ["unit", "Send tweet"])[0] is None


def test_sample_is_spread_and_repeatable():
    assert sources.sample(list(range(100)), 4) == [0, 25, 50, 75]


def test_quick_fix_days_is_respected():
    def rel(v, day):
        return {"version": v, "date": DAY + timedelta(days=day)}
    history = [rel((1, 0, 0), 0), rel((1, 1, 0), 10), rel((1, 1, 1), 20), rel((1, 2, 0), 95)]
    now = DAY + timedelta(days=100)
    assert [fix for *_, fix in feature_releases(history, 14, now)] == [True]  # 1.2.0 is too recent to judge
    assert [fix for *_, fix in feature_releases(history, 7, now)] == [False]


def test_score():
    s = score([(True, True), (True, False), (False, False), (False, True)])
    assert (s["correct_pct"], s["always_go_pct"]) == (50, 50)


def test_ai_label_is_read_from_co_author_line_only():
    assert re.search(sources.AI_TRAILER, "text\nCo-authored-by: Claude <x@y.z>")
    assert not re.search(sources.AI_TRAILER, "Fix the cursor position")
