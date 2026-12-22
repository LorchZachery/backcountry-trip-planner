#!/usr/bin/env python3
"""Render a printable "leave-behind" trip plan for an emergency contact.

Input is a JSON file (see assets/example-plan.json). Output is markdown on
stdout, and optionally a print-friendly HTML file. Missing critical fields are
flagged as MISSING instead of being left blank. Python 3 standard library only.

Examples:
  python3 trip_plan.py plan.json                       # markdown to stdout
  python3 trip_plan.py plan.json --md plan.md --html plan.html
  python3 trip_plan.py --blank                         # empty fill-in template
"""
import argparse
import html
import json
import sys

PARTY_COLS = [("name", "Name"), ("age", "Age"), ("phone", "Phone"), ("experience", "Experience"),
              ("medical", "Medical / allergies / meds"), ("clothing", "Clothing and pack colors")]

SECTIONS = [
    ("Trip", [("Trip", "trip_name"), ("Date(s)", "dates"), ("Activity", "activity"), ("Plan written", "prepared")]),
    ("Party", "party"),
    ("Vehicle and trailhead", [("Vehicle (make, model, color)", "vehicle.description"), ("License plate", "vehicle.plate"),
                               ("Parked at", "vehicle.parked_at"), ("Trailhead", "trailhead.name"),
                               ("Trailhead coordinates", "trailhead.coordinates"), ("Other exit we might use", "trailhead.alternate_exit")]),
    ("Route", [("Route", "route.summary"), ("Distance / gain", "route.stats"), ("Map or track link", "route.map_link"),
               ("Camps / itinerary", "route.itinerary"), ("Bailout options", "route.bailout")]),
    ("Schedule (estimates)", [("Start", "schedule.start"), ("Hard turnaround", "schedule.turnaround"),
                              ("Expected back at the car", "schedule.expected_back"), ("Sunset", "schedule.sunset"),
                              ("CALL FOR HELP IF NOT BACK BY", "schedule.call_if_not_back_by")]),
    ("Communication", [("Satellite messenger", "communication.satellite"), ("Tracking / map share link", "communication.tracking_link"),
                       ("Personal locator beacon", "communication.plb"), ("Cell coverage", "communication.cell_coverage"),
                       ("Check-in plan", "communication.check_in")]),
    ("If we are overdue", [("Call first", "emergency.call_first"), ("County sheriff (non-emergency)", "emergency.sheriff"),
                           ("Land agency / ranger station", "emergency.land_agency"), ("Nearest hospital (ER)", "emergency.hospital"),
                           ("Notes for responders", "emergency.notes")]),
    ("Gear that helps searchers", [("Shelter (type, color)", "gear.shelter"), ("Emergency / overnight gear", "gear.emergency"),
                                   ("Food and water for", "gear.food_water"), ("Other", "gear.notes")]),
    ("Conditions when this plan was written", [("Checked at", "conditions.checked_at"), ("Weather", "conditions.weather"),
                                               ("Avalanche", "conditions.avalanche"), ("Permits / closures / fire", "conditions.permits"),
                                               ("Sources", "conditions.sources")]),
    ("Notes", [("Notes", "notes")]),
]
REQUIRED = ["dates", "party", "trailhead.name", "route.summary", "schedule.turnaround",
            "schedule.call_if_not_back_by", "emergency.call_first"]
BLANK = "________________"
FOOTER = ("Times are estimates, not guarantees. Conditions were checked when this plan was written and may have changed. "
          "Generated with the backcountry-trip-planner skill.")


def lookup(plan, path):
    v = plan
    for key in path.split("."):
        v = v.get(key) if isinstance(v, dict) else None
    if isinstance(v, list) and v and not isinstance(v[0], dict):
        v = "; ".join(str(x) for x in v)
    return v if v not in ("", [], {}) else None


def _named(p):
    return str((p.get("name") if isinstance(p, dict) else p) or "").strip() != ""


def missing(plan):
    gaps = [k for k in REQUIRED if lookup(plan, k) is None]
    people = plan.get("party")
    people = people if isinstance(people, list) else [people] if people else []
    if "party" not in gaps and not any(_named(p) for p in people):
        gaps.insert(REQUIRED.index("party"), "party")
    return gaps


def model(plan, blank=False):
    """Plan -> list of (title, header_row, rows). Empty values become MISSING, '-' or a blank line."""
    def val(path, v):
        if v is not None:
            return str(v)
        return BLANK if blank else ("MISSING" if path in REQUIRED else "-")

    out = []
    for title, spec in SECTIONS:
        if spec == "party":
            n, people = len(PARTY_COLS), plan.get("party") or []
            people = [p if isinstance(p, dict) else {"name": p} for p in (people if isinstance(people, list) else [people])]
            if blank:
                rows = [[BLANK] * n for _ in range(4)]
            elif not people:
                rows = [["MISSING"] + ["-"] * (n - 1)]
            else:
                rows = [[str(p[k]) if str(p.get(k) or "").strip() else ("MISSING" if k == "name" else "-")
                         for k, _ in PARTY_COLS] for p in people]
            out.append((title, [label for _, label in PARTY_COLS], rows))
        else:
            out.append((title, None, [[label, val(path, lookup(plan, path))] for label, path in spec]))
    return out


def headline(plan, blank=False):
    when = lookup(plan, "schedule.call_if_not_back_by") or (BLANK if blank else "MISSING")
    who = lookup(plan, "emergency.call_first") or (BLANK if blank else "MISSING")
    return "If we are not back by %s, call %s. Give them this sheet." % (when, who)


def _cell(s):
    return str(s).replace("|", "\\|").replace("\n", "<br>")


def to_markdown(plan, blank=False):
    name = lookup(plan, "trip_name") or ("" if blank else "unnamed trip")
    out = ["# Trip plan%s" % (": " + name if name else ""), "", "> **%s**" % headline(plan, blank), ""]
    gaps = [] if blank else missing(plan)
    if gaps:
        out += ["> **MISSING (fill in before sharing):** %s" % ", ".join(gaps), ""]
    for title, header, rows in model(plan, blank):
        out += ["## %s" % title, ""]
        cols = header or ["", ""]
        out += ["| %s |" % " | ".join(cols), "|" + "---|" * len(cols)]
        out += ["| %s |" % " | ".join(_cell(c) for c in row) for row in rows]
        out.append("")
    out.append("<sub>%s</sub>" % FOOTER)
    return "\n".join(out) + "\n"


CSS = """body{font:11pt/1.35 system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;max-width:7.5in;margin:0 auto;padding:0.4in;color:#000}
h1{font-size:18pt;margin:0 0 8pt}h2{font-size:12pt;margin:14pt 0 4pt;border-bottom:1px solid #000}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #888;padding:3pt 5pt;text-align:left;vertical-align:top}
table.kv td:first-child{width:32%}th{background:#eee}.call{border:3px solid #000;padding:8pt;font-weight:700;font-size:13pt}
.missing{color:#b00000;font-weight:700}footer{margin-top:14pt;font-size:8pt;color:#444}
@page{margin:0.5in}@media print{body{padding:0}h2{break-after:avoid}table{break-inside:avoid}}"""


def to_html(plan, blank=False):
    e = html.escape
    name = lookup(plan, "trip_name") or ("" if blank else "unnamed trip")

    def cell(c, tag="td"):
        inner = '<span class="missing">MISSING</span>' if c == "MISSING" else e(str(c))
        return "<%s>%s</%s>" % (tag, inner, tag)

    out = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">', "<title>Trip plan %s</title>" % e(name),
           "<style>%s</style></head><body>" % CSS, "<h1>Trip plan%s</h1>" % e(": " + name if name else ""),
           '<p class="call">%s</p>' % e(headline(plan, blank))]
    gaps = [] if blank else missing(plan)
    if gaps:
        out.append('<p class="missing">MISSING (fill in before sharing): %s</p>' % e(", ".join(gaps)))
    for title, header, rows in model(plan, blank):
        out.append('<h2>%s</h2><table%s>' % (e(title), "" if header else ' class="kv"'))
        if header:
            out.append("<tr>%s</tr>" % "".join(cell(h, "th") for h in header))
        out += ["<tr>%s</tr>" % "".join(cell(c) for c in row) for row in rows]
        out.append("</table>")
    out.append("<footer>%s</footer></body></html>" % e(FOOTER))
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("plan", nargs="?", help="plan JSON file (see assets/example-plan.json)")
    p.add_argument("--blank", action="store_true", help="render an empty fill-in-by-hand template")
    p.add_argument("--md", help="write markdown to this file instead of stdout")
    p.add_argument("--html", help="also write print-friendly HTML to this file")
    a = p.parse_args(argv)
    if not a.plan and not a.blank:
        p.error("give a plan JSON file or --blank")
    try:
        if a.blank:
            plan = {}
        else:
            with open(a.plan, encoding="utf-8") as fh:
                plan = json.load(fh)
            if not isinstance(plan, dict):
                raise ValueError("the top level must be a JSON object like assets/example-plan.json")
    except (OSError, ValueError) as exc:
        print("trip_plan: cannot read %s: %s" % (a.plan, exc), file=sys.stderr)
        return 1
    md = to_markdown(plan, a.blank)
    if a.md:
        with open(a.md, "w", encoding="utf-8") as fh:
            fh.write(md)
    else:
        sys.stdout.write(md)
    if a.html:
        with open(a.html, "w", encoding="utf-8") as fh:
            fh.write(to_html(plan, a.blank))
    gaps = [] if a.blank else missing(plan)
    if gaps:
        print("trip_plan: MISSING critical fields: %s" % ", ".join(gaps), file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
