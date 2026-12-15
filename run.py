"""python run.py gate      -> decision for the latest feature release (x.y.0) of each repo, writes site/index.html
python run.py backtest  -> replays past releases, writes backtest.json
Options: --no-api (git history only), --last N (back-test releases per repo)"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from backtest import feature_releases, features, score
from gate import NA, PASS, evaluate, load_rules
from report import page
from sources import clone, collect, releases


def run_gate(repos, checks, settings, use_api):
    cards = []
    for config in repos:
        folder = clone(config["repo"])
        previous, latest = features(releases(folder, config["tag_pattern"]))[-2:]
        facts, info = collect(config, folder, previous, latest, settings, use_api)
        verdict, results = evaluate(facts, checks)
        cards.append({"repo": config["repo"], "tag": latest["tag"], "previous": previous["tag"],
                      "date": f"{latest['date']:%d %b %Y}", "verdict": verdict, "results": results, "info": info})
        print(f"{config['repo']} {latest['tag']}: {verdict}")
        for r in results:
            print(f"   {r['status']:16} {r['check']:18} {r['value']}  ({r['note']})")
    Path("site").mkdir(exist_ok=True)
    Path("site/index.html").write_text(page(cards, datetime.now(timezone.utc)), encoding="utf-8")


def run_backtest(repos, checks, settings, use_api, last):
    rows, now = [], datetime.now(timezone.utc)
    for config in repos:
        folder = clone(config["repo"])
        history = feature_releases(releases(folder, config["tag_pattern"]), settings["quick_fix_days"], now)
        for previous, release, needed_fix in history[-last:]:
            facts, _ = collect(config, folder, previous, release, settings, use_api)
            verdict, results = evaluate(facts, checks)
            rows.append({"repo": config["repo"], "tag": release["tag"], "verdict": verdict, "needed_fix": needed_fix,
                         "checks": {r["check"]: {"status": r["status"], "value": r["value"]} for r in results}})
    summary = {}
    for repo in [c["repo"] for c in repos]:
        mine = [r for r in rows if r["repo"] == repo]
        summary[repo] = {}
        for c in checks:
            known = [(r["checks"][c["check"]]["status"] != PASS, r["needed_fix"]) for r in mine
                     if r["checks"][c["check"]]["status"] != NA]
            summary[repo][c["check"]] = {"data_found": f"{len(known)} of {len(mine)}", "score": score(known)}
    Path("backtest.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("command", choices=["gate", "backtest"])
    args.add_argument("--no-api", action="store_true")
    args.add_argument("--last", type=int, default=5)
    a = args.parse_args()
    setup = json.loads(Path("repos.json").read_text(encoding="utf-8")), *load_rules(), not a.no_api
    run_gate(*setup) if a.command == "gate" else run_backtest(*setup, a.last)
