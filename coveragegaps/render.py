"""Render the coverage timeline report as text, JSON, CSV or a dashboard."""

from __future__ import annotations

import csv
import datetime as dt
import html
import io
import json
from typing import List, Optional, Sequence, Tuple

from . import __version__
from .analyze import ERROR, INFO, WARNING, Finding, Patient, Report
from .intervals import Span

THEME_CSS = """/* ---- Codifyre AI · craft pass ---------------------------------------------
   Light-first craft layer. Off-white canvas, flat white surfaces with no
   border and no shadow (separation is the surface step alone), one accent,
   Geist type with tracking that tightens as size grows, a 4/8/16/24/32/48
   spacing rhythm, pill controls, tabular numerals, visible focus.
   Codifyre name, logo and data stay as they are; only the craft changes.
   Appended after each dashboard's own CSS so it wins on equal specificity.
   -------------------------------------------------------------------------- */
:root{
  color-scheme:light;
  --canvas:#f6f6f4; --surface:#ffffff; --fill:#f0f0ee;
  --text:#0e0e0e; --secondary:#6b6b6b; --border:#e4e4e2;
  --accent:#fece00; --accent-ink:#0e0e0e; --accent-soft:rgba(254,206,0,.18);
  --ok:#1a7f37; --warn:#9a6700; --bad:#c02b1d;
  /* aliases: the dashboard CSS and markup already speak these names */
  --bg:var(--canvas); --panel:var(--surface); --panel2:var(--fill); --panel-2:var(--fill);
  --border-subtle:var(--border); --muted:var(--secondary);
  --high:#c02b1d; --medium:#9a6700; --low:#6b6b6b;
  --brand:var(--accent); --brand-2:var(--accent);
  --radius-card:24px; --radius-pill:999px; --radius-sm:12px;
  --space-1:4px; --space-2:8px; --space-3:16px; --space-4:24px; --space-5:32px; --space-6:48px;
  --shadow:none;
  --font-sans:"Geist",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  --font-mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}
body.dark{
  color-scheme:dark;
  --canvas:#0e0e0e; --surface:#161616; --fill:#1e1e1c;
  --text:#f6f6f4; --secondary:#9b9b96; --border:#2a2a28;
  --accent:#fece00; --accent-ink:#0e0e0e; --accent-soft:rgba(254,206,0,.2);
  --ok:#5fbf7a; --warn:#e0b341; --bad:#f2726a;
  --high:#f2726a; --medium:#e0b341; --low:#9b9b96;
  --shadow:none;
}
html,body{background:var(--canvas);}
body{
  font-family:var(--font-sans); font-size:16px; line-height:24px; letter-spacing:-.16px;
  color:var(--text); -webkit-font-smoothing:antialiased; text-rendering:optimizeLegibility;
  transition:background-color .2s ease,color .2s ease;
}
.wrap{max-width:1200px; margin:0 auto; padding:0 20px 96px;}
/* top bar: one hairline, generous air */
.topbar{display:flex; align-items:center; gap:12px; padding:28px 0 24px; border-bottom:1px solid var(--border); margin-bottom:48px;}
.brand{gap:12px;}
.logo{width:36px; height:36px; border-radius:12px; background:var(--accent); color:var(--accent-ink);
  font-size:16px; font-weight:600; letter-spacing:-.03em; box-shadow:none;}
.brand-name{font-size:16px; line-height:24px; font-weight:500; letter-spacing:-.03em;}
.brand-sub{font-size:13px; line-height:20px; color:var(--secondary); letter-spacing:-.13px;}
/* controls: pill, quiet hover, visible focus */
.toggle,.btn,button.toggle{
  border:1px solid var(--border); background:var(--surface); color:var(--text);
  border-radius:var(--radius-pill); padding:8px 16px; font-size:14px; line-height:20px;
  font-weight:500; letter-spacing:-.14px; font-family:inherit; cursor:pointer;
  transition:background-color .18s ease,border-color .18s ease,color .18s ease;
}
.toggle:hover,.btn:hover{background:var(--fill); border-color:var(--border);}
:focus-visible{outline:2px solid var(--accent); outline-offset:2px; border-radius:12px;}
/* display and section type: weight 500, tracking tightens with size */
h1{font-size:clamp(2rem,4.4vw,3.25rem); line-height:1.05; font-weight:500; letter-spacing:-.04em; margin:0 0 12px;}
.sub{color:var(--secondary); font-size:16px; line-height:24px; letter-spacing:-.16px; margin:0 0 32px; font-variant-numeric:tabular-nums;}
section{margin-bottom:48px;}
section>h2,section h2{font-size:1.5rem; line-height:1.15; font-weight:500; letter-spacing:-.03em;
  text-transform:none; color:var(--text); margin:0 0 20px;}
h3{font-size:17px; line-height:24px; font-weight:500; letter-spacing:-.03em;}
a{color:inherit; text-decoration:underline; text-underline-offset:3px; text-decoration-thickness:1px;
  text-decoration-color:var(--border);}
a:hover{text-decoration-color:var(--text);}
/* stat cards: flat white on off-white, no border, no shadow */
.grid{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px; margin-bottom:48px;}
@media (max-width:900px){.grid{grid-template-columns:repeat(2,minmax(0,1fr));}}
.card,.panel,.group,.issue,.day,.stat{
  background:var(--surface); border:none; border-radius:var(--radius-card); box-shadow:none;
}
.card{padding:24px 24px 22px;}
.card .k{font-size:11px; line-height:16px; font-weight:600; text-transform:uppercase; letter-spacing:.09em; color:var(--secondary);}
.card .v{font-size:2rem; line-height:1.1; font-weight:500; letter-spacing:-.03em; margin:12px 0 4px; font-variant-numeric:tabular-nums;}
.card .n{font-size:13px; line-height:20px; color:var(--secondary); letter-spacing:-.13px; overflow-wrap:anywhere;}
/* panels */
.panel{overflow:hidden; margin-bottom:16px;}
.panel h3{margin:0; padding:20px 24px; background:transparent; border-bottom:1px solid var(--border);
  display:flex; gap:12px; align-items:center; flex-wrap:wrap;}
.panel h3 .muted{color:var(--secondary); font-weight:400; font-size:13px; line-height:20px; letter-spacing:-.13px;}
/* tables: hairline rows, tabular figures, no vertical rules */
table{width:100%; border-collapse:collapse; font-size:14px; line-height:22px;}
th,td{text-align:left; padding:12px 24px; border-bottom:1px solid var(--border); white-space:nowrap;
  font-variant-numeric:tabular-nums;}
th{background:transparent; color:var(--secondary); font-size:11px; line-height:16px; font-weight:600;
  text-transform:uppercase; letter-spacing:.09em; border-bottom:1px solid var(--border);}
tbody tr{transition:background-color .15s ease;}
tbody tr:hover td{background:var(--fill);}
tbody tr:last-child td{border-bottom:none;}
.mono,code,pre{font-family:var(--font-mono);}
td.mono{font-size:13px; letter-spacing:-.1px;}
.note{padding:12px 24px; color:var(--secondary); font-size:13px; line-height:20px; letter-spacing:-.13px;
  border-top:1px solid var(--border);}
.panel>.note:first-child{border-top:none;}
.sample{border-top:1px solid var(--border);}
/* pills */
.tag,.badge,.chip{display:inline-flex; align-items:center; height:22px; padding:0 10px;
  border-radius:var(--radius-pill); border:none; background:var(--fill); color:var(--text);
  font-size:11px; line-height:16px; font-weight:500; letter-spacing:.02em; text-transform:none;}
.tag.pk{background:var(--accent); color:var(--accent-ink); font-weight:600; letter-spacing:.04em;}
.badge.high{background:rgba(192,43,29,.12); color:var(--high);}
.badge.medium{background:rgba(154,103,0,.12); color:var(--medium);}
.badge.low{background:var(--fill); color:var(--secondary);}
.chip{background:var(--fill); color:var(--text);}
.null{color:var(--secondary); font-style:normal;}
.scroll{overflow-x:auto;}
.track,.bar,.meter{border-radius:var(--radius-pill); background:var(--fill); overflow:hidden;}
.track>i,.bar>i,.meter>i{border-radius:var(--radius-pill);}
footer{border-top:1px solid var(--border); color:var(--secondary); font-size:13px; line-height:20px;
  letter-spacing:-.13px; padding-top:24px; margin-top:8px;}
.empty,.empty-state{color:var(--secondary); padding:24px;}
@media (max-width:640px){
  .wrap{padding:0 16px 64px;}
  .topbar{padding:20px 0 16px; margin-bottom:32px;}
  .grid{grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; margin-bottom:32px;}
  .card{padding:20px; border-radius:20px;}
  .card .v{font-size:1.65rem; margin:8px 0 2px;}
  .panel{border-radius:20px;}
  .panel h3{padding:16px;}
  th,td{padding:10px 16px;}
  .note{padding:10px 16px;}
  section{margin-bottom:32px;}
}
@media (prefers-reduced-motion:reduce){*{transition:none !important; animation:none !important;}}"""

DASH_CSS = """
*{box-sizing:border-box}
body{margin:0}
.page{max-width:1200px;margin:0 auto;padding:0 20px 96px}
.topbar{display:flex;align-items:center;gap:12px;padding:28px 0 24px;border-bottom:1px solid var(--border);margin-bottom:48px}
.brand{display:flex;align-items:center;gap:12px}
.logo{width:36px;height:36px;border-radius:12px;background:var(--accent);color:var(--accent-ink);display:flex;align-items:center;justify-content:center;font-size:16px;font-weight:600;letter-spacing:-.03em}
.brand-name{font-size:16px;line-height:24px;font-weight:500;letter-spacing:-.03em}
.brand-sub{font-size:13px;line-height:20px;color:var(--secondary);letter-spacing:-.13px}
.spacer{flex:1}
.toggle{border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:var(--radius-pill);padding:8px 16px;font-size:14px;line-height:20px;font-weight:500;font-family:inherit;cursor:pointer;letter-spacing:-.14px}
.toggle:hover{background:var(--fill)}
h1{font-size:clamp(2rem,4.4vw,3.25rem);line-height:1.05;font-weight:500;letter-spacing:-.04em;margin:0 0 12px}
.sub{color:var(--secondary);font-size:16px;line-height:24px;margin:0 0 32px;font-variant-numeric:tabular-nums}
section{margin-bottom:48px}
section h2{font-size:1.5rem;line-height:1.15;font-weight:500;letter-spacing:-.03em;margin:0 0 20px;display:flex;align-items:center;gap:12px}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-bottom:48px}
@media (max-width:900px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
.card{background:var(--surface);border-radius:var(--radius-card);padding:24px 24px 22px}
.card .k{font-size:11px;line-height:16px;font-weight:600;text-transform:uppercase;letter-spacing:.09em;color:var(--secondary)}
.card .v{font-size:2rem;line-height:1.1;font-weight:500;letter-spacing:-.03em;margin:12px 0 4px;font-variant-numeric:tabular-nums}
.card .n{font-size:13px;line-height:20px;color:var(--secondary);letter-spacing:-.13px}
.panel{background:var(--surface);border-radius:var(--radius-card);overflow:hidden;margin-bottom:16px}
.panel h3{margin:0;padding:20px 24px;border-bottom:1px solid var(--border);display:flex;gap:12px;align-items:center;flex-wrap:wrap;font-size:17px;font-weight:500;letter-spacing:-.03em}
.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:14px;line-height:22px}
th,td{text-align:left;padding:12px 24px;border-bottom:1px solid var(--border);white-space:nowrap;font-variant-numeric:tabular-nums}
th{color:var(--secondary);font-size:11px;line-height:16px;font-weight:600;text-transform:uppercase;letter-spacing:.09em}
tbody tr:hover td{background:var(--fill)}
tbody tr:last-child td{border-bottom:none}
td.num{text-align:right}
td.cellwrap{white-space:normal;min-width:280px;max-width:560px;line-height:21px}
.mono{font-family:var(--font-mono);font-size:13px}
.tag{display:inline-flex;align-items:center;height:22px;padding:0 10px;border-radius:var(--radius-pill);background:var(--fill);color:var(--text);font-size:11px;line-height:16px;font-weight:500}
.pill{display:inline-flex;align-items:center;height:22px;padding:0 10px;border-radius:var(--radius-pill);font-size:11px;line-height:16px;font-weight:600;letter-spacing:.02em}
.pill.error{background:rgba(192,43,29,.12);color:var(--bad)}
.pill.warning{background:rgba(154,103,0,.12);color:var(--warn)}
.pill.clean{background:var(--fill);color:var(--secondary)}
.timeline{display:flex;height:14px;border-radius:var(--radius-pill);overflow:hidden;background:var(--fill);min-width:220px}
.timeline span{display:block;height:14px}
.timeline .covered{background:var(--ok)}
.timeline .gap{background:var(--bad)}
.timeline .overlap{background:var(--accent)}
.note{padding:12px 24px;color:var(--secondary);font-size:13px;line-height:20px;border-top:1px solid var(--border)}
.panel>.note:first-child{border-top:none}
.legend{display:flex;gap:16px;flex-wrap:wrap;padding:12px 24px;color:var(--secondary);font-size:13px;border-top:1px solid var(--border)}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}
footer{border-top:1px solid var(--border);color:var(--secondary);font-size:13px;line-height:20px;padding-top:24px;margin-top:8px}
@media (max-width:640px){
  .page{padding:0 16px 64px}.topbar{padding:20px 0 16px;margin-bottom:32px}
  .grid{gap:12px;margin-bottom:32px}.card{padding:20px;border-radius:20px}
  .card .v{font-size:1.65rem;margin:8px 0 2px}.panel{border-radius:20px}
  .panel h3{padding:16px}th,td{padding:10px 16px}.note{padding:10px 16px}
}
@media (prefers-reduced-motion:reduce){*{transition:none !important}}
"""

DASH_JS = """
(function(){var KEY='codifyre-coveragegaps-theme';var btn=document.getElementById('theme-toggle');
try{if(window.localStorage.getItem(KEY)==='dark'){document.body.classList.add('dark');}}catch(e){}
function label(){btn.textContent=document.body.classList.contains('dark')?'Light mode':'Dark mode';}
label();
btn.addEventListener('click',function(){var dark=document.body.classList.toggle('dark');
try{window.localStorage.setItem(KEY,dark?'dark':'light');}catch(e){}label();});})();
"""


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def days_text(value: int) -> str:
    return f"{value} day" if value == 1 else f"{value} days"


def render_text(report: Report) -> str:
    counts = report.counts()
    status = report.status_counts()
    lines = [f"coveragegaps {__version__}  as of {report.as_of.isoformat()}"]
    with_gaps = sum(1 for patient in report.patients if patient.gaps)
    with_overlaps = sum(1 for patient in report.patients if patient.overlaps)
    with_dos = sum(1 for patient in report.patients
                   if any(item.rule == "dos_uncovered" for item in patient.findings))
    lines.append(
        f"{len(report.patients)} patients: {len(report.clean_patients())} clean, "
        f"{with_gaps} with gaps, {with_overlaps} with overlaps, "
        f"{with_dos} with an uncovered service"
    )
    lines.append(f"{counts.get(ERROR, 0)} errors, {counts.get(WARNING, 0)} warnings")
    lines.append("verdict: " + ("coverage timelines agree" if report.ready() else "fix the errors first"))
    for patient in report.sorted_patients():
        if not patient.findings:
            continue
        lines.append("")
        first = patient.first_day.isoformat() if patient.first_day else "-"
        last = patient.last_day.isoformat() if patient.last_day else "-"
        lines.append(f"{patient.patient_id}  {first} to {last}  {patient.status()}")
        for finding in patient.findings:
            lines.append(f"  {finding.severity:<7} {finding.label}: {finding.message}")
    if report.problems:
        lines.append("")
        lines.append(f"rows that could not be read ({len(report.problems)})")
        for problem in report.problems:
            lines.append(f"  {problem}")
    return "\n".join(lines)


def render_json(report: Report) -> str:
    counts = report.counts()
    payload = {
        "tool": "coveragegaps",
        "version": __version__,
        "as_of": report.as_of.isoformat(),
        "totals": {
            "patients": len(report.patients),
            "errors": counts.get(ERROR, 0),
            "warnings": counts.get(WARNING, 0),
            "clean": len(report.clean_patients()),
            "ready": report.ready(),
        },
        "status": report.status_counts(),
        "by_rule": [{"rule": rule, "severity": severity, "count": count}
                    for rule, severity, count in report.by_rule()],
        "patients": [
            {
                "patient_id": patient.patient_id,
                "status": patient.status(),
                "first_day": patient.first_day.isoformat() if patient.first_day else None,
                "last_day": patient.last_day.isoformat() if patient.last_day else None,
                "covered_days": patient.covered_days,
                "gap_days": patient.gap_days,
                "overlap_days": patient.overlap_days,
                "spans": [
                    {"payer": record.payer, "product": record.product, "member_id": record.member_id,
                     "start": record.start.isoformat(),
                     "end": record.end.isoformat() if record.end else None}
                    for record in patient.records
                ],
                "gaps": [{"start": gap.start.isoformat(), "end": gap.end.isoformat(), "days": gap.days}
                         for gap in patient.gaps],
                "overlaps": [{"start": shared.start.isoformat(), "end": shared.end.isoformat(),
                              "days": shared.days} for shared in patient.overlaps],
                "findings": [
                    {"severity": f.severity, "rule": f.rule, "label": f.label, "message": f.message}
                    for f in patient.findings
                ],
            }
            for patient in report.sorted_patients()
        ],
        "problems": list(report.problems),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def render_csv(report: Report) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["patient_id", "status", "severity", "rule", "message", "start", "end"])
    for patient in report.sorted_patients():
        if not patient.findings:
            continue
        for finding in patient.findings:
            writer.writerow([patient.patient_id, patient.status(), finding.severity, finding.rule,
                             finding.message, "", ""])
        for gap in patient.gaps:
            writer.writerow([patient.patient_id, patient.status(), ERROR, "gap_span",
                             f"{days_text(gap.days)} uncovered", gap.start.isoformat(), gap.end.isoformat()])
    return buffer.getvalue()


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]], empty: str,
           numeric: Sequence[int] = (), wrapped: Sequence[int] = ()) -> str:
    if not rows:
        return f'<div class="note">{_esc(empty)}</div>'
    head = "".join(f"<th>{_esc(name)}</th>" for name in headers)
    body = []
    for row in rows:
        cells = []
        for index, cell in enumerate(row):
            classes = []
            if index in numeric:
                classes.append("num")
            if index in wrapped:
                classes.append("cellwrap")
            attr = f' class="{" ".join(classes)}"' if classes else ""
            cells.append(f"<td{attr}>{cell}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (
        '<div class="scroll"><table><thead><tr>' + head + "</tr></thead><tbody>"
        + "".join(body) + "</tbody></table></div>"
    )


def segments(patient: Patient) -> List[Tuple[dt.date, dt.date, str]]:
    """Break the patient's window into covered, gap and overlap stretches."""
    if not patient.spans:
        return []
    points = set()
    for span in patient.spans:
        points.add(span.start)
        points.add(span.end + dt.timedelta(days=1))
    ordered = sorted(points)
    out: List[Tuple[dt.date, dt.date, str]] = []
    for start, next_point in zip(ordered, ordered[1:]):
        end = next_point - dt.timedelta(days=1)
        if end < start:
            continue
        count = sum(1 for span in patient.spans if span.contains(start))
        kind = "overlap" if count > 1 else ("covered" if count == 1 else "gap")
        if out and out[-1][2] == kind and out[-1][1] + dt.timedelta(days=1) == start:
            out[-1] = (out[-1][0], end, kind)
        else:
            out.append((start, end, kind))
    return out


def _timeline(patient: Patient) -> str:
    parts = segments(patient)
    if not parts:
        return '<span class="note" style="border:none">no coverage rows</span>'
    total = sum((end - start).days + 1 for start, end, _ in parts) or 1
    pieces = []
    for start, end, kind in parts:
        width = ((end - start).days + 1) / total * 100
        title = f"{kind} {start.isoformat()} to {end.isoformat()}"
        pieces.append(f'<span class="{kind}" style="width:{width:.2f}%" title="{_esc(title)}"></span>')
    return '<div class="timeline">' + "".join(pieces) + "</div>"


def _pill(patient: Patient) -> str:
    if patient.errors:
        return '<span class="pill error">' + _esc(patient.status()) + "</span>"
    if patient.warnings:
        return '<span class="pill warning">' + _esc(patient.status()) + "</span>"
    return '<span class="pill clean">clean</span>'


def build_html(report: Report, source: str = "", generated_at: Optional[dt.datetime] = None) -> str:
    """Self-contained dashboard: light by default, dark with a toggle."""
    stamp = generated_at or dt.datetime.now()
    counts = report.counts()
    status = report.status_counts()
    gap_days = sum(patient.gap_days for patient in report.patients)
    overlap_days = sum(patient.overlap_days for patient in report.patients)

    with_gaps = sum(1 for patient in report.patients if patient.gaps)
    with_overlaps = sum(1 for patient in report.patients if patient.overlaps)
    cards = [
        ("Patients", str(len(report.patients)), f"{len(report.clean_patients())} clean"),
        ("Gap days", str(gap_days), f"{with_gaps} patients with a gap"),
        ("Overlap days", str(overlap_days), f"{with_overlaps} patients double-covered"),
        ("Verdict", "Clean" if report.ready() else "Fix first",
         "no errors" if report.ready() else f"{counts.get(ERROR, 0)} errors"),
    ]
    card_html = "".join(
        '<div class="card"><div class="k">' + _esc(k) + '</div><div class="v">' + _esc(v)
        + '</div><div class="n">' + _esc(n) + "</div></div>"
        for k, v, n in cards
    )

    rows = []
    for patient in report.sorted_patients():
        detail = " · ".join(f"{finding.label}: {finding.message}" for finding in patient.findings) or "no findings"
        rows.append([
            f'<span class="mono">{_esc(patient.patient_id)}</span>',
            _esc(patient.first_day.isoformat() if patient.first_day else "-"),
            _esc(patient.last_day.isoformat() if patient.last_day else "-"),
            _esc(str(patient.covered_days)),
            _esc(str(patient.gap_days)),
            _esc(str(patient.overlap_days)),
            _pill(patient),
            _esc(detail),
        ])
    patient_panel = (
        '<div class="panel"><h3>Patients<span class="tag">' + _esc(str(len(rows))) + "</span></h3>"
        + _table(["patient", "from", "to", "covered", "gap", "overlap", "status", "what is wrong"], rows,
                 "No coverage rows in the file.", numeric=(3, 4, 5), wrapped=(7,))
        + "</div>"
    )

    timeline_rows = [
        [f'<span class="mono">{_esc(patient.patient_id)}</span>',
         _esc(", ".join(sorted({record.payer for record in patient.records})) or "-"),
         _timeline(patient)]
        for patient in report.sorted_patients()
    ]
    timeline_panel = (
        '<div class="panel"><h3>Timelines<span class="tag">' + _esc(str(len(timeline_rows))) + "</span></h3>"
        + _table(["patient", "payers", "coverage"], timeline_rows, "Nothing to draw.", wrapped=(2,))
        + '<div class="legend"><span><i style="background:var(--ok)"></i>covered</span>'
        '<span><i style="background:var(--bad)"></i>gap</span>'
        '<span><i style="background:var(--accent)"></i>overlap</span>'
        '<span>hover a block for its dates</span></div></div>'
    )

    rule_rows = [
        [_esc(_label_for(rule)), f'<span class="mono">{_esc(rule)}</span>',
         f'<span class="pill {_esc(severity)}">{_esc(severity)}</span>', _esc(str(count))]
        for rule, severity, count in report.by_rule()
    ]
    rule_panel = (
        '<div class="panel"><h3>Findings by rule<span class="tag">' + _esc(str(len(rule_rows))) + "</span></h3>"
        + _table(["finding", "rule", "severity", "count"], rule_rows, "Nothing found on this file.", numeric=(3,))
        + '<div class="note">An open span (no end date) is treated as running through the as-of date. '
        "Gaps and overlaps are only counted between a patient's own spans, not before the first or after the last.</div></div>"
    )

    problem_panel = ""
    if report.problems:
        items = "".join('<div class="note">' + _esc(problem) + "</div>" for problem in report.problems)
        problem_panel = (
            '<section><h2>Rows that could not be read<span class="tag">'
            + _esc(str(len(report.problems))) + '</span></h2><div class="panel">' + items + "</div></section>"
        )

    head = (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        "<title>coveragegaps - coverage timelines, gaps and overlaps</title>\n"
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400..800&display=swap" rel="stylesheet">\n'
        "<style>" + THEME_CSS + DASH_CSS + "</style>\n</head>\n<body>\n"
    )
    body = (
        '<div class="page">'
        '<div class="topbar"><div class="brand"><div class="logo">C</div>'
        '<div><div class="brand-name">Codifyre AI</div>'
        '<div class="brand-sub">coveragegaps ' + _esc(__version__) + "</div></div></div>"
        '<div class="spacer"></div>'
        '<button class="toggle" id="theme-toggle" type="button">Dark mode</button></div>'
        "<h1>Coverage timelines</h1>"
        '<p class="sub">' + (_esc(source) + " &middot; " if source else "") + "as of "
        + _esc(report.as_of.isoformat()) + " &middot; generated "
        + _esc(stamp.strftime("%Y-%m-%d %H:%M")) + "</p>"
        '<div class="grid">' + card_html + "</div>"
        "<section><h2>Who needs a look</h2>" + patient_panel + "</section>"
        "<section><h2>Coverage over time</h2>" + timeline_panel + "</section>"
        "<section><h2>Which rules fired</h2>" + rule_panel + "</section>"
        + problem_panel
        + "<footer>Built by Codifyre AI &middot; coveragegaps " + _esc(__version__)
        + " &middot; MIT licensed &middot; the file decides the timeline, not this tool.</footer>"
        "</div>"
    )
    return head + body + "\n<script>" + DASH_JS + "</script>\n</body>\n</html>\n"


def _label_for(rule: str) -> str:
    from .analyze import RULE_LABEL

    return RULE_LABEL.get(rule, rule)
