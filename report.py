"""One static page, no scripts, no external files."""
from html import escape

LABELS = {"critical_bugs": "Critical bugs open", "tests_passed_pct": "Tests passed", "reviewed_pct": "Changes reviewed",
          "issue_linked_pct": "Changes linked to an issue", "late_changes_pct": "Late changes"}
COLOUR = {"Go": "ok", "Pass": "ok", "Conditional": "warn", "Needs attention": "warn", "No-Go": "bad", "Fail": "bad"}
STYLE = """:root{color-scheme:light dark;--line:light-dark(#d5dae1,#3a414b);--soft:light-dark(#5a6472,#a3adba)}
body{font:16px/1.5 system-ui,sans-serif;max-width:860px;margin:auto;padding:24px;
background:light-dark(#fff,#15181d);color:light-dark(#1b2129,#e8ecf1)}
h1{font-size:26px;margin:0}h2{font-size:20px;margin:0}p{margin:4px 0}.soft{color:var(--soft);font-size:14px}
section{border-top:1px solid var(--line);padding:24px 0}table{width:100%;border-collapse:collapse;margin:16px 0 8px}
th,td{text-align:left;padding:8px 12px 8px 0;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:14px}
.ok{color:light-dark(#17703a,#6fd394)}.warn{color:light-dark(#8a5a00,#f0bd5a)}.bad{color:light-dark(#b3261e,#ff9a90)}
.verdict{font-size:22px;font-weight:700}a{color:light-dark(#1d5fbf,#8ab8ff)}.wrap{overflow-x:auto}"""


def row(r):
    unit = "%" if r["check"].endswith("_pct") else ""
    value = "Not available" if r["value"] is None else f"{r['value']:g}{unit}"
    target = f"{'at most' if r['type'] == 'max' else 'at least'} {r['pass']:g}{unit}"
    link = f' <a href="{escape(r["url"])}">Source</a>' if r.get("url") else ""
    info = "<div class=soft>Information only</div>" if r["blocking"] == "info" else ""
    return (f"<tr><td>{escape(LABELS.get(r['check'], r['check']))}<div class=soft>{escape(r['meaning'])}</div></td>"
            f"<td>{value}<div class=soft>Target: {target}</div></td>"
            f"<td class='{COLOUR.get(r['status'], 'soft')}'>{r['status']}{info}</td>"
            f"<td class=soft>{escape(r['note'])}{link}</td></tr>")


def card(c):
    info = c["info"]
    return (f"<section><h2>{escape(c['repo'])} {escape(c['tag'])}</h2>"
            f"<p class='verdict {COLOUR[c['verdict']]}'>{c['verdict']}</p>"
            f"<p class=soft>Released {c['date']}, compared with {escape(c['previous'])}</p>"
            f"<div class=wrap><table><tr><th>Check<th>Result<th>Status<th>Evidence</tr>"
            f"{''.join(map(row, c['results']))}</table></div>"
            f"<p class=soft>{info['ai_labelled']} of {info['changes']} changes name an AI tool as co-author. "
            f"For information only; unlabelled AI use cannot be seen.</p></section>")


def page(cards, now):
    return (f"<!DOCTYPE html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            f"<title>Release Gate</title><style>{STYLE}</style><h1>Release Gate</h1>"
            f"<p>Should this version ship? Each answer is worked out from public evidence, using fixed rules.</p>"
            f"<p class=soft>Independent demo, not linked to these projects. Updated {now:%d %b %Y %H:%M} UTC.</p>"
            f"{''.join(map(card, cards))}</html>")
