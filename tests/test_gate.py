import pytest
from gate import FAIL, NA, PASS, WARN, evaluate, load_rules, status

CHECKS, SETTINGS = load_rules()
BY_NAME = {c["check"]: c for c in CHECKS}
GOOD = {"critical_bugs": 0, "tests_passed_pct": 100, "reviewed_pct": 95, "issue_linked_pct": 80, "late_changes_pct": 10}


def verdict(**changes):
    return evaluate({k: {"value": v, "note": ""} for k, v in {**GOOD, **changes}.items()}, CHECKS)[0]


@pytest.mark.parametrize("name,value,expected", [
    ("critical_bugs", 0, PASS), ("critical_bugs", 1, FAIL),
    ("tests_passed_pct", 100, PASS), ("tests_passed_pct", 99.9, FAIL),
    ("reviewed_pct", 95, PASS), ("reviewed_pct", 94.9, WARN), ("reviewed_pct", 80, WARN), ("reviewed_pct", 79.9, FAIL),
    ("issue_linked_pct", 80, PASS), ("issue_linked_pct", 50, WARN), ("issue_linked_pct", 49.9, FAIL),
    ("late_changes_pct", 10, PASS), ("late_changes_pct", 10.1, WARN), ("late_changes_pct", 25.1, FAIL),
    ("critical_bugs", None, NA)])
def test_limits(name, value, expected):
    assert status(value, BY_NAME[name]) == expected


@pytest.mark.parametrize("changes,expected", [
    ({}, "Go"), ({"critical_bugs": 1}, "No-Go"), ({"tests_passed_pct": 98}, "No-Go"),
    ({"reviewed_pct": 10}, "Conditional"), ({"late_changes_pct": 99}, "Go"), ({"issue_linked_pct": 60}, "Conditional"),
    ({"critical_bugs": 1, "reviewed_pct": None}, "No-Go")])
def test_decisions(changes, expected):
    assert verdict(**changes) == expected


@pytest.mark.parametrize("name", [n for n in GOOD if BY_NAME[n]["blocking"] != "info"])
def test_missing_data_never_gives_go(name):
    assert verdict(**{name: None}) == "Conditional"


def test_no_facts_at_all_is_not_go():
    assert evaluate({}, CHECKS)[0] == "Conditional"


@pytest.mark.parametrize("old,new", [("| max | 0 | 0 | yes", "| mox | 0 | 0 | yes"), ("| 95 | 80 |", "| 80 | 95 |")])
def test_bad_rules_are_rejected(tmp_path, old, new):
    text = open("rules.md", encoding="utf-8").read()
    assert old in text
    (tmp_path / "r.md").write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ValueError):
        load_rules(tmp_path / "r.md")
