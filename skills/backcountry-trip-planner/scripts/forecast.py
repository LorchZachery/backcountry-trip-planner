#!/usr/bin/env python3
"""US National Weather Service forecast for a trailhead or summit (api.weather.gov).

Prints active alerts, the 12-hour periods, and an hourly summary for the trip
date: temperature, wind, precipitation chance and thunderstorm hours. Also
prints the county (useful for finding the sheriff / search and rescue).

Works only for US points. Outside the US, or offline, it says so and exits 2:
then browse the national weather service for that country instead.
Python 3 standard library only.

Examples:
  python3 forecast.py --lat 46.786 --lon -121.735
  python3 forecast.py --lat 39.12 --lon -106.45 --date 2026-08-02 --json
"""
import argparse
import datetime as dt
import json
import re
import sys
import urllib.error
import urllib.request

USER_AGENT = "backcountry-trip-planner (github.com/LorchZachery/backcountry-trip-planner)"
API = "https://api.weather.gov"


class Unavailable(Exception):
    pass


def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json"})
    last = None
    for _ in range(2):  # NWS returns occasional 5xx; one retry
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise Unavailable("NWS has no forecast for this point (it covers the US and its territories only).")
            last = exc
        except (urllib.error.URLError, OSError, ValueError) as exc:
            last = exc
    raise Unavailable("Could not reach %s (%s). The sandbox may be offline." % (API, last))


def max_wind_mph(text):
    nums = [int(n) for n in re.findall(r"\d+", text or "")]
    return max(nums) if nums else None


def is_thunder(text):
    t = (text or "").lower()
    return "thunder" in t or "t-storm" in t


def hourly_summary(periods, date=None, block_hours=3):
    """Summarize hourly periods for one local date (default: the first 24 hours)."""
    rows = []
    for p in periods:
        start = dt.datetime.fromisoformat(p["startTime"])
        rows.append({"start": start, "temp": p.get("temperature"), "unit": p.get("temperatureUnit", "F"),
                     "pop": (p.get("probabilityOfPrecipitation") or {}).get("value") or 0,
                     "wind": max_wind_mph(p.get("windSpeed")), "dir": p.get("windDirection"),
                     "sky": p.get("shortForecast", ""), "thunder": is_thunder(p.get("shortForecast"))})
    if not rows:
        return None
    if date:
        rows = [r for r in rows if r["start"].date() == date]
        if not rows:
            return None
    else:
        rows = rows[:24]
    blocks = []
    for i in range(0, len(rows), block_hours):
        b = rows[i:i + block_hours]
        temps = [r["temp"] for r in b if r["temp"] is not None]
        winds = [r["wind"] for r in b if r["wind"] is not None]
        blocks.append({"from": b[0]["start"].strftime("%a %H:%M"), "to": (b[-1]["start"] + dt.timedelta(hours=1)).strftime("%H:%M"),
                       "temp_min": min(temps) if temps else None, "temp_max": max(temps) if temps else None,
                       "wind_max_mph": max(winds) if winds else None, "pop_max": max(r["pop"] for r in b),
                       "thunder": any(r["thunder"] for r in b), "sky": max(set(r["sky"] for r in b), key=[r["sky"] for r in b].count)})
    temps = [r["temp"] for r in rows if r["temp"] is not None]
    winds = [r["wind"] for r in rows if r["wind"] is not None]
    last = rows[-1]["start"]
    return {"date": rows[0]["start"].date().isoformat(), "unit": rows[0]["unit"],
            # the hourly feed ends ~6.5 days out: the trip date's last hours may be missing
            "data_ends": (last + dt.timedelta(hours=1)).strftime("%H:%M") if date and last.hour < 23 else None,
            "temp_min": min(temps) if temps else None, "temp_max": max(temps) if temps else None,
            "wind_max_mph": max(winds) if winds else None, "pop_max": max(r["pop"] for r in rows),
            "thunder_hours": [r["start"].strftime("%H:%M") for r in rows if r["thunder"]], "blocks": blocks}


def fetch(lat, lon, date=None):
    point = get_json("%s/points/%.4f,%.4f" % (API, lat, lon))["properties"]
    out = {"lat": lat, "lon": lon, "office": point.get("gridId"), "time_zone": point.get("timeZone"),
           "near": "%s, %s" % (point["relativeLocation"]["properties"]["city"], point["relativeLocation"]["properties"]["state"])
           if point.get("relativeLocation") else None,
           "forecast_page": "https://forecast.weather.gov/MapClick.php?lat=%.4f&lon=%.4f" % (lat, lon),
           "warnings": []}
    try:
        county = get_json(point["county"])["properties"]
        out["county"] = "%s, %s" % (county["name"], county.get("state", ""))
    except (Unavailable, KeyError):
        out["county"] = None
    try:
        alerts = get_json("%s/alerts/active?point=%.4f,%.4f" % (API, lat, lon))["features"]
        out["alerts"] = [{"event": a["properties"]["event"], "headline": a["properties"].get("headline"),
                          "ends": a["properties"].get("ends") or a["properties"].get("expires")} for a in alerts]
    except Unavailable as exc:
        out["alerts"] = None
        out["warnings"].append("Alerts not checked: %s" % exc)
    fc = get_json(point["forecast"])["properties"]
    out["updated"] = fc.get("updateTime")
    out["grid_elevation_m"] = (fc.get("elevation") or {}).get("value")
    out["periods"] = [{"name": p["name"], "temp": p["temperature"], "unit": p["temperatureUnit"],
                       "wind": "%s %s" % (p.get("windSpeed", ""), p.get("windDirection", "")),
                       "pop": (p.get("probabilityOfPrecipitation") or {}).get("value"),
                       "detail": p.get("detailedForecast")} for p in fc["periods"]]
    try:
        hourly = get_json(point["forecastHourly"])["properties"]["periods"]
        out["hourly"] = hourly_summary(hourly, date)
        if date and out["hourly"] is None:
            out["warnings"].append("No hourly forecast for %s yet (hourly covers about 7 days). Re-check closer to the trip." % date)
        elif out["hourly"] and out["hourly"]["data_ends"]:
            out["warnings"].append("Hourly forecast for %s stops at %s: thunder, wind and rain after that are NOT checked."
                                   % (date, out["hourly"]["data_ends"]))
    except Unavailable as exc:
        out["hourly"] = None
        out["warnings"].append("Hourly forecast not available: %s" % exc)
    if out["updated"]:
        age_h = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(out["updated"])).total_seconds() / 3600
        if age_h > 24:
            out["warnings"].append("Forecast was last updated %.0f hours ago: treat it as stale." % age_h)
    if date and (date - dt.date.today()).days > 3:
        out["warnings"].append("Trip is more than 3 days out: forecast confidence is low. Re-check the day before and the morning of.")
    return out


def to_markdown(f):
    out = ["# NWS forecast for %.4f, %.4f%s" % (f["lat"], f["lon"], " (near %s)" % f["near"] if f["near"] else ""), "",
           "Source: National Weather Service, office %s, updated %s. Time zone: %s. Forecast grid elevation: %s. Full page: %s" % (
               f["office"], f["updated"], f.get("time_zone"), "%d m (%d ft)" % (f["grid_elevation_m"], f["grid_elevation_m"] * 3.28084)
               if f["grid_elevation_m"] is not None else "unknown", f["forecast_page"])]
    if f.get("county"):
        out.append("County (or parish/borough): %s. Search and rescue is usually run by the county sheriff." % f["county"])
    out.append("")
    for w in f["warnings"]:
        out.append("> **Warning:** %s" % w)
    if f["alerts"]:
        out += ["## ACTIVE ALERTS", ""] + ["- **%s**: %s" % (a["event"], a["headline"]) for a in f["alerts"]] + [""]
    elif f["alerts"] == []:
        out += ["No active NWS alerts for this point.", ""]
    out += ["## Forecast periods", ""]
    for p in f["periods"]:
        out.append("- **%s**: %s" % (p["name"], p["detail"]))
    h = f.get("hourly")
    if h:
        out += ["", "## Hourly summary for %s" % h["date"], "",
                "Temp %s to %s %s, wind up to %s mph, precip chance up to %d%%. Thunder hours: %s." % (
                    h["temp_min"], h["temp_max"], h["unit"], h["wind_max_mph"], h["pop_max"],
                    ", ".join(h["thunder_hours"]) or ("none forecast before %s (later hours NOT checked)" % h["data_ends"]
                                                      if h.get("data_ends") else "none forecast")), "",
                "| Time | Temp | Wind max | Precip | Thunder | Sky |", "|---|---|---|---|---|---|"]
        for b in h["blocks"]:
            out.append("| %s-%s | %s to %s | %s mph | %d%% | %s | %s |" % (b["from"], b["to"], b["temp_min"], b["temp_max"],
                                                                     b["wind_max_mph"], b["pop_max"], "YES" if b["thunder"] else "-", b["sky"]))
    out += ["", "Mountain weather changes fast and summits differ from the forecast grid: temperature drops roughly "
            "6.5 C per 1000 m (3.5 F per 1000 ft) of extra height, and ridges are windier. Read the official forecast "
            "and re-check right before you leave."]
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--lon", type=float, required=True)
    p.add_argument("--date", help="trip date YYYY-MM-DD for the hourly summary (default: next 24 hours)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        date = dt.date.fromisoformat(a.date) if a.date else None
    except ValueError as exc:
        print("forecast: --date must look like 2026-07-18 (%s)" % exc, file=sys.stderr)
        return 1
    try:
        f = fetch(a.lat, a.lon, date)
    except Unavailable as exc:
        print("forecast: %s\nNext step: browse the official forecast instead (US: %s ; elsewhere: the national "
              "weather service, see references/weather-and-avalanche.md). Say in the plan how and when the forecast "
              "was checked." % (exc, "https://forecast.weather.gov/MapClick.php?lat=%.4f&lon=%.4f" % (a.lat, a.lon)))
        return 2
    print(json.dumps(f, indent=2) if a.json else to_markdown(f))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
