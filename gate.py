"""Decision logic only: no network, no files except rules.md, no AI."""
import re
from pathlib import Path

PASS, WARN, FAIL, NA = "Pass", "Needs attention", "Fail", "Not available"


def _table(text, heading):
    """Read the markdown table under '## heading' into a list of dicts."""
    section = text.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
    rows = [[c.strip().replace(r"\|", "|") for c in re.split(r"(?<!\\)\|", line)[1:-1]]
            for line in section.splitlines() if line.startswith("|")]
    return [dict(zip(rows[0], row, strict=True)) for row in rows[2:]]


def load_rules(path="rules.md"):
    text = Path(path).read_text(encoding="utf-8")
    checks = _table(text, "Checks")
    for c in checks:
        c["pass"], c["warn"] = float(c["pass"]), float(c["warn"])
        if c["type"] not in ("min", "max") or c["blocking"] not in ("yes", "no", "info"):
            raise ValueError(f"rules.md: check the type and blocking values for {c['check']}")
        if (c["warn"] < c["pass"]) if c["type"] == "max" else (c["warn"] > c["pass"]):
            raise ValueError(f"rules.md: warn is stricter than pass for {c['check']}")
    if all(c["blocking"] == "info" for c in checks):
        raise ValueError("rules.md: at least one check must affect the decision")
    settings = {s["setting"]: s["value"] for s in _table(text, "Settings")}
    for key in ("late_window_days", "quick_fix_days", "max_prs"):
        settings[key] = int(settings[key])
    return checks, settings


def status(value, check):
    if value is None:
        return NA
    meets = (lambda limit: value <= limit) if check["type"] == "max" else (lambda limit: value >= limit)
    return PASS if meets(check["pass"]) else WARN if meets(check["warn"]) else FAIL


def evaluate(facts, checks):
    """facts: {check: {"value": number or None, "note": str, "url": str}}"""
    results = []
    for c in checks:
        fact = facts.get(c["check"], {"value": None, "note": "Not collected"})
        results.append({**c, **fact, "status": status(fact["value"], c)})
    deciding = [r for r in results if r["blocking"] != "info"]
    if any(r["status"] == FAIL and r["blocking"] == "yes" for r in deciding):
        return "No-Go", results
    return ("Go" if all(r["status"] == PASS for r in deciding) else "Conditional"), results
