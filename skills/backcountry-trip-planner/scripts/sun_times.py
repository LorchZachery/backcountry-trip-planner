#!/usr/bin/env python3
"""Sunrise, sunset, civil twilight, latest start and turnaround time.

Uses the NOAA solar calculator equations (accurate to about a minute between
the polar circles, for a flat horizon). Python 3 standard library only.

Examples:
  python3 sun_times.py --lat 46.786 --lon -121.735 --date 2026-07-18 --tz America/Los_Angeles
  python3 sun_times.py --lat 39.12 --lon -106.45 --date 2026-08-02 --tz America/Denver \
      --trip-hours 7.5 --return-hours 3 --summit-by 11:00 --to-high-point-hours 4.5
"""
import argparse
import datetime as dt
import json
import math
import re
import sys

SUN_ZENITH = 90.833    # geometric horizon + refraction + solar radius
CIVIL_ZENITH = 96.0    # sun 6 degrees below the horizon


def _solar(jd):
    """Equation of time (minutes) and declination (degrees) at Julian day jd."""
    t = (jd - 2451545.0) / 36525.0
    l0 = (280.46646 + t * (36000.76983 + 0.0003032 * t)) % 360
    m = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    mr = math.radians(m)
    c = (math.sin(mr) * (1.914602 - t * (0.004817 + 0.000014 * t))
         + math.sin(2 * mr) * (0.019993 - 0.000101 * t) + math.sin(3 * mr) * 0.000289)
    omega = math.radians(125.04 - 1934.136 * t)
    app_long = math.radians(l0 + c - 0.00569 - 0.00478 * math.sin(omega))
    eps0 = 23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60
    eps = math.radians(eps0 + 0.00256 * math.cos(omega))
    decl = math.degrees(math.asin(math.sin(eps) * math.sin(app_long)))
    y = math.tan(eps / 2) ** 2
    l0r = math.radians(l0)
    eqt = 4 * math.degrees(y * math.sin(2 * l0r) - 2 * e * math.sin(mr) + 4 * e * y * math.sin(mr) * math.cos(2 * l0r)
                           - 0.5 * y * y * math.sin(4 * l0r) - 1.25 * e * e * math.sin(2 * mr))
    return eqt, decl


def _event_utc_minutes(jd0, lat, lon, zenith, rising):
    """Minutes after 00:00 UTC on the date for a rise/set at the given zenith, or None."""
    minutes = 720 - 4 * lon  # start at approximate solar noon
    for _ in range(3):  # refine at the event time itself
        eqt, decl = _solar(jd0 + minutes / 1440.0)
        latr, dr = math.radians(lat), math.radians(decl)
        cos_h = (math.cos(math.radians(zenith)) - math.sin(latr) * math.sin(dr)) / (math.cos(latr) * math.cos(dr))
        if not -1 <= cos_h <= 1:
            return None
        ha = math.degrees(math.acos(cos_h))
        minutes = 720 - 4 * (lon + (ha if rising else -ha)) - eqt
    return minutes


def sun_times(lat, lon, date, tz):
    """Return dict of local datetimes (None when the event does not happen that day)."""
    jd0 = date.toordinal() + 1721424.5  # Julian day at 00:00 UTC
    midnight = dt.datetime(date.year, date.month, date.day, tzinfo=dt.timezone.utc)

    def at(minutes):
        return None if minutes is None else (midnight + dt.timedelta(minutes=round(minutes))).astimezone(tz)

    eqt, decl = _solar(jd0 + (720 - 4 * lon) / 1440.0)
    noon = 720 - 4 * lon - eqt
    eqt, decl = _solar(jd0 + noon / 1440.0)
    noon = 720 - 4 * lon - eqt
    out = {
        "civil_dawn": at(_event_utc_minutes(jd0, lat, lon, CIVIL_ZENITH, True)),
        "sunrise": at(_event_utc_minutes(jd0, lat, lon, SUN_ZENITH, True)),
        "solar_noon": at(noon),
        "sunset": at(_event_utc_minutes(jd0, lat, lon, SUN_ZENITH, False)),
        "civil_dusk": at(_event_utc_minutes(jd0, lat, lon, CIVIL_ZENITH, False)),
    }
    if out["sunrise"] is None:
        # Sun stays up or down all day: noon altitude tells which.
        noon_alt = 90 - abs(lat - decl)
        out["polar"] = "sun never sets (midnight sun)" if noon_alt > 0 else "sun never rises (polar night)"
    return out


def parse_tz(name, offset):
    if name:
        try:
            from zoneinfo import ZoneInfo
            return ZoneInfo(name), name
        except Exception:  # no tz database on this machine (e.g. Windows without tzdata)
            if offset is None:
                raise ValueError("Time zone %r not available here; pass --utc-offset instead (e.g. -7)." % name)
    if offset is not None:
        return dt.timezone(dt.timedelta(hours=offset)), "UTC%+g" % offset
    return dt.timezone.utc, "UTC (no --tz given: times are UTC, not local!)"


def parse_hhmm(s):
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(?:([ap])\.?m\.?)?", s.strip().lower())
    h, mi = (int(m.group(1)), int(m.group(2) or 0)) if m else (99, 0)
    if m and m.group(3):
        h = h % 12 + (12 if m.group(3) == "p" else 0) if 1 <= h <= 12 else 99
    if not m or not (m.group(2) or m.group(3)) or h > 23 or mi > 59:
        raise ValueError("Time must look like 06:30, 6:30am or 18:30, got %r" % s)
    return h, mi


def plan(lat, lon, date, tz, moving_hours=None, return_hours=None, buffer_min=60, start=None,
         summit_by=None, to_high_point_hours=None):
    """Sun times plus latest start / turnaround. Hours are elapsed time including breaks."""
    s = sun_times(lat, lon, date, tz)
    r = {"sun": s, "notes": []}
    sunset = s["sunset"]
    if sunset is None:
        r["notes"].append("No sunset/sunrise on this date (%s); plan by the clock and your own limits." % s.get("polar"))
    else:
        r["buffer_min"] = buffer_min
        r["back_by"] = _minus(sunset, minutes=buffer_min)
        if moving_hours is not None:
            r["latest_start"] = _minus(r["back_by"], hours=moving_hours)
            if s["civil_dawn"] and r["latest_start"] < s["civil_dawn"]:
                r["notes"].append("NOT ENOUGH DAYLIGHT: the latest start is before civil dawn. Plan a headlamp start, "
                                  "a shorter objective, or an overnight.")
        if return_hours is not None:
            r["turnaround"] = _minus(r["back_by"], hours=return_hours)
    if summit_by:
        h, m = parse_hhmm(summit_by)
        sb = dt.datetime(date.year, date.month, date.day, h, m, tzinfo=tz)
        r["summit_by"] = sb
        r["turnaround"] = min(r.get("turnaround", sb), sb)
        if to_high_point_hours is not None:
            r["start_for_summit_by"] = _minus(sb, hours=to_high_point_hours)
    starts = [v for k, v in r.items() if k in ("latest_start", "start_for_summit_by")]
    if starts:
        r["start_no_later_than"] = min(starts)
        if s["civil_dawn"] and r["start_no_later_than"] < s["civil_dawn"]:
            r["notes"].append("You need to start before civil dawn (%s): headlamps from the car."
                              % s["civil_dawn"].strftime("%H:%M"))
    if start and moving_hours is None:
        r["notes"].append("--start was not checked: also pass --trip-hours to compare the finish with sunset.")
    if start and moving_hours is not None:
        h, m = parse_hhmm(start)
        st = dt.datetime(date.year, date.month, date.day, h, m, tzinfo=tz)
        r["planned_start"] = st
        r["planned_finish"] = _minus(st, hours=-moving_hours)
        if sunset:
            margin = (sunset.astimezone(dt.timezone.utc) - r["planned_finish"]).total_seconds() / 60
            r["margin_before_sunset_min"] = round(margin)
            if margin < buffer_min:
                r["notes"].append("Planned finish is less than %d min before sunset (%d min). Start earlier or cut the route."
                                  % (buffer_min, margin))
    summer = 5 <= date.month <= 9 if lat >= 0 else (date.month >= 11 or date.month <= 3)
    if summer and not summit_by:
        r["notes"].append("Summer: in many mountain ranges thunderstorms build by early afternoon. If the forecast "
                          "shows any thunder, consider --summit-by 11:00 and be off ridges and summits by then.")
    r["notes"].append("Times are for a flat horizon. In valleys and on slopes facing away from the sun, usable light "
                      "ends earlier. Civil dusk is the last usable light without a headlamp.")
    return r


def _minus(t, hours=0, minutes=0):
    """t minus a real duration. Plain aware-datetime math is wall-clock and slips an hour across a DST change."""
    return (t.astimezone(dt.timezone.utc) - dt.timedelta(hours=hours, minutes=minutes)).astimezone(t.tzinfo)


def _fmt(v):
    if isinstance(v, dt.datetime):
        return (v + dt.timedelta(seconds=30)).strftime("%H:%M")  # round to the nearest minute
    return "-" if v is None else v


def to_markdown(r, lat, lon, date, tz_label):
    s = r["sun"]
    out = ["# Daylight for %.4f, %.4f on %s (%s)" % (lat, lon, date.isoformat(), tz_label), "",
           "| Event | Time |", "|---|---|"]
    for key, label in (("civil_dawn", "Civil dawn (first light)"), ("sunrise", "Sunrise"), ("solar_noon", "Solar noon"),
                       ("sunset", "Sunset"), ("civil_dusk", "Civil dusk (last light)")):
        out.append("| %s | %s |" % (label, _fmt(s.get(key))))
    if s.get("sunrise") and s.get("sunset"):
        day = s["sunset"] - s["sunrise"]
        out.append("| Daylight | %d h %02d min |" % (day.seconds // 3600, day.seconds % 3600 // 60))
    rows = [("start_no_later_than", "START NO LATER THAN (estimate)"), ("latest_start", "Latest start to finish %d min before sunset" % r.get("buffer_min", 60)),
            ("start_for_summit_by", "Start to reach high point by the summit-by time"),
            ("turnaround", "HARD TURNAROUND (head back at this time wherever you are)"),
            ("back_by", "Be back at the car by"), ("planned_start", "Planned start"), ("planned_finish", "Planned finish (estimate)")]
    plan_rows = [(label, _fmt(r[k])) for k, label in rows if k in r]
    if "margin_before_sunset_min" in r:
        plan_rows.append(("Margin before sunset", "%d min" % r["margin_before_sunset_min"]))
    if plan_rows:
        out += ["", "## Start and turnaround", "", "| | |", "|---|---|"] + ["| %s | %s |" % row for row in plan_rows]
    out += [""] + ["- %s" % n for n in r["notes"]]
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--lon", type=float, required=True, help="longitude, negative west of Greenwich")
    p.add_argument("--date", required=True, help="YYYY-MM-DD (local date of the trip)")
    p.add_argument("--tz", help="IANA time zone, e.g. America/Denver")
    p.add_argument("--utc-offset", type=float, help="hours from UTC if --tz is unavailable, e.g. -6")
    p.add_argument("--trip-hours", "--moving-hours", dest="moving_hours", type=float,
                   help="total trip time in hours, breaks included (route_stats.py 'With breaks'); --moving-hours is an old alias")
    p.add_argument("--return-hours", type=float, help="hours from the high point / turnaround spot back to the car")
    p.add_argument("--buffer-min", type=int, default=60, help="minutes of daylight to keep in reserve (default 60)")
    p.add_argument("--start", help="planned start HH:MM to check against sunset")
    p.add_argument("--summit-by", help="be heading down by HH:MM (summer thunderstorms)")
    p.add_argument("--to-high-point-hours", type=float, help="hours from start to the high point (with --summit-by)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        date = dt.date.fromisoformat(a.date)
        tz, tz_label = parse_tz(a.tz, a.utc_offset)
        r = plan(a.lat, a.lon, date, tz, a.moving_hours, a.return_hours, a.buffer_min, a.start, a.summit_by,
                 a.to_high_point_hours)
    except ValueError as exc:
        print("sun_times: %s" % exc, file=sys.stderr)
        return 1
    if a.json:
        iso = lambda v: v.isoformat(timespec="minutes") if isinstance(v, dt.datetime) else v
        flat = {k: iso(v) for k, v in r.items() if k != "sun"}
        flat["sun"] = {k: iso(v) for k, v in r["sun"].items()}
        flat["timezone"] = tz_label
        print(json.dumps(flat, indent=2))
    else:
        print(to_markdown(r, a.lat, a.lon, date, tz_label))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
