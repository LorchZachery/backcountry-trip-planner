#!/usr/bin/env python3
"""US avalanche forecast lookup for a point (avalanche.org public API).

Finds the avalanche center forecast zone that contains the point, then prints
the danger rating, danger by elevation band, avalanche problems, the bottom
line, the forecast's valid time, and a link to the full forecast.

This is a lookup, not an assessment: always open and read the full forecast.
Outside the US, offline, or outside any forecast zone it says so and exits 2.
Python 3 standard library only.

Example:
  python3 avalanche.py --lat 46.786 --lon -121.735
"""
import argparse
import datetime as dt
import html
import json
import re
import sys
import urllib.error
import urllib.request

USER_AGENT = "backcountry-trip-planner (github.com/LorchZachery/backcountry-trip-planner)"
MAP_LAYER = "https://api.avalanche.org/v2/public/products/map-layer"
PRODUCT = "https://api.avalanche.org/v2/public/product?type=forecast&center_id=%s&zone_id=%s"
DANGER = {1: "1 - Low", 2: "2 - Moderate", 3: "3 - Considerable", 4: "4 - High", 5: "5 - Extreme"}
BANDS = (("upper", "Above treeline"), ("middle", "Near treeline"), ("lower", "Below treeline"))


class Unavailable(Exception):
    pass


def get_json(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise Unavailable("Could not reach api.avalanche.org (%s). The sandbox may be offline." % exc)


def _in_ring(lon, lat, ring):
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def contains(geometry, lat, lon):
    polys = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    for rings in polys:
        if _in_ring(lon, lat, [tuple(p[:2]) for p in rings[0]]) and \
                not any(_in_ring(lon, lat, [tuple(p[:2]) for p in hole]) for hole in rings[1:]):
            return True
    return False


def find_zone(features, lat, lon):
    for f in features:
        if f.get("geometry") and contains(f["geometry"], lat, lon):
            return f
    return None


def danger_label(level):
    return DANGER.get(level, "No rating")


def _parse_time(s):
    if not s:
        return None
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t.replace(tzinfo=dt.timezone.utc) if t.tzinfo is None else t


def summarize(feature, product=None, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    p = feature["properties"]
    out = {"zone": p.get("name"), "zone_id": feature.get("id"), "center": p.get("center"), "center_id": p.get("center_id"),
           "state": p.get("state"), "danger": danger_label(p.get("danger_level")), "danger_level": p.get("danger_level"),
           "travel_advice": p.get("travel_advice"), "link": p.get("link"), "off_season": p.get("off_season"),
           "valid_from_utc": p.get("start_date"), "valid_to_utc": p.get("end_date"),
           "warning": (p.get("warning") or {}).get("product"), "warnings": []}
    end = _parse_time(p.get("end_date"))  # map-layer times are UTC without an offset
    if p.get("off_season"):
        out["warnings"].append("The center is OFF SEASON: no regular forecast is being issued.")
    if p.get("danger_level") in (None, -1, 0):
        out["warnings"].append("No danger rating is published for this zone right now. That does NOT mean low danger.")
    if end and end < now:
        out["warnings"].append("This forecast EXPIRED at %s UTC. Do not use it; check the center for a current one." % p["end_date"])
    if product:
        out["published"] = product.get("published_time")
        out["expires"] = product.get("expires_time")
        exp = _parse_time(product.get("expires_time"))
        if exp and exp < now and not (end and end < now):
            out["warnings"].append("The detailed forecast expired at %s." % product["expires_time"])
        out["bands"] = [{"day": d.get("valid_day"), **{label: danger_label(d.get(key)) for key, label in BANDS}}
                        for d in product.get("danger") or []]
        out["problems"] = [{"name": pr.get("name"), "likelihood": pr.get("likelihood"),
                            "size": "-".join(str(s) for s in pr.get("size") or [])}
                           for pr in sorted(product.get("forecast_avalanche_problems") or [], key=lambda x: x.get("rank") or 99)]
        areas = sorted({z.get("name") for z in product.get("forecast_zone") or [] if z.get("name")})
        generic = not out["zone"] or out["zone"].lower().endswith(" zone")
        if len(areas) > 1:  # e.g. CAIC: one forecast covers a region made of several named ranges
            out["zone"] = "%s forecast region covering %s" % (out["center_id"] or "Center", ", ".join(areas))
        elif areas and generic:
            out["zone"] = areas[0]
        bottom = re.sub(r"<[^>]+>", " ", product.get("bottom_line") or "")
        out["bottom_line"] = re.sub(r"\s+", " ", html.unescape(bottom)).strip()
    else:
        if not out["zone"] or out["zone"].lower().endswith(" zone"):
            out["zone"] = "%s forecast zone (name not given; see the link)" % (out["center_id"] or "unnamed")
        out["warnings"].append("The detailed forecast (danger by elevation, avalanche problems, bottom line) was NOT "
                               "loaded: read it at %s." % p.get("link"))
    return out


def to_markdown(s, lat, lon):
    out = ["# Avalanche forecast for %.4f, %.4f" % (lat, lon), "",
           "**Zone:** %s (%s, %s). **Overall danger: %s** (highest rating on the avalanche.org map)." % (
               s["zone"], s["center"], s["state"], s["danger"]),
           "Valid (UTC): %s to %s. Full forecast: %s" % (s["valid_from_utc"] or "not given", s["valid_to_utc"] or "not given", s["link"]), ""]
    out += ["> **Warning:** %s" % w for w in s["warnings"]]
    if s.get("warning"):
        out.append("> **AVALANCHE WARNING / WATCH IN EFFECT:** %s" % s["warning"])
    if s.get("bands"):
        out += ["", "| Day | Above treeline | Near treeline | Below treeline |", "|---|---|---|---|"]
        out += ["| %s | %s | %s | %s |" % (b["day"], b["Above treeline"], b["Near treeline"], b["Below treeline"]) for b in s["bands"]]
    if s.get("problems"):
        out += ["", "Avalanche problems: " + "; ".join("%s (likelihood %s, size %s)" % (p["name"], p["likelihood"], p["size"])
                                                     for p in s["problems"])]
    if s.get("bottom_line"):
        out += ["", "Bottom line (from the center): " + s["bottom_line"]]
    if s.get("travel_advice"):
        out += ["", "Travel advice: " + s["travel_advice"]]
    out += ["", "This is a summary of a public forecast, not an assessment of your route. Read the full forecast, "
            "match the problems to the aspects and elevations you will travel, and carry beacon, shovel and probe with "
            "trained partners. Danger scale: 1 Low, 2 Moderate, 3 Considerable, 4 High, 5 Extreme."]
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--lon", type=float, required=True)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        feature = find_zone(get_json(MAP_LAYER).get("features", []), a.lat, a.lon)
        if feature is None:
            print("avalanche: this point is not inside any US avalanche center forecast zone.\n"
                  "No zone does not mean no avalanche hazard. Outside the US see Avalanche Canada (avalanche.ca), "
                  "EAWS members in Europe (avalanches.org) or the NZ Avalanche Advisory (avalanche.net.nz); "
                  "in the US, check the nearest center at https://avalanche.org/.")
            return 2
        try:
            product = get_json(PRODUCT % (feature["properties"]["center_id"], feature["id"]))
        except Unavailable:
            product = None
    except Unavailable as exc:
        print("avalanche: %s\nNext step: browse https://avalanche.org/ (US) or the regional service and read the "
              "full forecast. Say in the plan how and when it was checked." % exc)
        return 2
    s = summarize(feature, product if isinstance(product, dict) else None)
    print(json.dumps(s, indent=2) if a.json else to_markdown(s, a.lat, a.lon))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
