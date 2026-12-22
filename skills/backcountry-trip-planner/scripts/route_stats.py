#!/usr/bin/env python3
"""Route statistics and moving-time estimates for a hiking / ski route.

Reads a GPX, KML or GeoJSON file (or plain numbers: --distance-km/--gain-m)
and prints distance, elevation gain/loss, high point, steepest legs, moving
time by three methods (Naismith + Langmuir, Tobler, Munter) and ETAs.

Every time is an estimate for a reasonably fit party on a normal trail.
Python 3 standard library only.

Examples:
  python3 route_stats.py route.gpx --activity hike --start 06:30
  python3 route_stats.py route.gpx --activity ski-tour --pack-kg 12 --json
  python3 route_stats.py --distance-km 14 --gain-m 1100 --activity backpack
"""
import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET

EARTH_RADIUS_M = 6371008.8  # IUGG mean radius
FT_PER_M = 3.28084
KM_PER_MI = 1.609344

# Default method and Munter rates (units per hour) by activity.
ACTIVITIES = {
    "hike": {"method": "naismith"},
    "backpack": {"method": "naismith"},
    "trail-run": {"method": "tobler"},
    "snowshoe": {"method": "munter", "up": 4, "down": 6},
    "ski-tour": {"method": "munter", "up": 4, "down": 10},
    "splitboard": {"method": "munter", "up": 4, "down": 10},
    "climb-approach": {"method": "naismith"},
}
METHOD_LABELS = {
    "naismith": "Naismith + Langmuir",
    "tobler": "Tobler hiking function",
    "munter": "Munter method",
}


# ---------------------------------------------------------------- parsing

def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _float(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def parse_gpx(root):
    track, route, waypoints = [], [], []
    for el in root.iter():
        tag = _local(el.tag)
        if tag not in ("trkpt", "rtept", "wpt"):
            continue
        lat, lon = _float(el.get("lat")), _float(el.get("lon"))
        if lat is None or lon is None:
            continue
        ele, name = None, None
        for child in el:
            ctag = _local(child.tag)
            if ctag == "ele":
                ele = _float(child.text)
            elif ctag == "name":
                name = (child.text or "").strip()
        if tag == "wpt":
            waypoints.append({"name": name or "Waypoint", "lat": lat, "lon": lon, "ele": ele})
        else:
            (track if tag == "trkpt" else route).append((lat, lon, ele))
    return (track or route), waypoints


def _kml_coords(text):
    pts = []
    for tup in (text or "").split():
        parts = tup.split(",")
        if len(parts) >= 2:
            lon, lat = _float(parts[0]), _float(parts[1])
            ele = _float(parts[2]) if len(parts) > 2 else None
            if lat is not None and lon is not None:
                pts.append((lat, lon, ele))
    return pts


def parse_kml(root):
    points, waypoints = [], []
    for pm in root.iter():
        if _local(pm.tag) != "Placemark":
            continue
        name = next((c.text or "" for c in pm.iter() if _local(c.tag) == "name"), "").strip()
        for geom in pm.iter():
            gtag = _local(geom.tag)
            if gtag == "LineString":
                for c in geom.iter():
                    if _local(c.tag) == "coordinates":
                        points += _kml_coords(c.text)
            elif gtag == "Point":
                for c in geom.iter():
                    if _local(c.tag) == "coordinates":
                        p = _kml_coords(c.text)
                        if p:
                            waypoints.append({"name": name or "Waypoint", "lat": p[0][0], "lon": p[0][1], "ele": p[0][2]})
            elif gtag == "Track":  # gx:Track uses "lon lat alt" in <gx:coord>
                for c in geom:
                    if _local(c.tag) == "coord":
                        v = [_float(x) for x in (c.text or "").split()]
                        if len(v) >= 2 and None not in v[:2]:
                            points.append((v[1], v[0], v[2] if len(v) > 2 else None))
    return points, waypoints


def parse_geojson(data):
    points, waypoints = [], []

    def pt(c):
        return (c[1], c[0], c[2] if len(c) > 2 else None)

    def walk(obj, props=None):
        if not isinstance(obj, dict):
            return
        t = obj.get("type")
        if t == "FeatureCollection":
            for f in obj.get("features", []):
                walk(f)
        elif t == "Feature":
            walk(obj.get("geometry"), obj.get("properties") or {})
        elif t == "GeometryCollection":
            for g in obj.get("geometries", []):
                walk(g, props)
        elif t == "LineString":
            points.extend(pt(c) for c in obj["coordinates"])
        elif t == "MultiLineString":
            for line in obj["coordinates"]:
                points.extend(pt(c) for c in line)
        elif t == "Point":
            lat, lon, ele = pt(obj["coordinates"])
            name = (props or {}).get("name") or (props or {}).get("title") or "Waypoint"
            waypoints.append({"name": str(name), "lat": lat, "lon": lon, "ele": ele})

    walk(data)
    return points, waypoints


def load_route(path):
    """Return (points, waypoints, format). points = [(lat, lon, ele_or_None)]."""
    with open(path, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8-sig", errors="replace").lstrip()
    if text.startswith("{"):
        pts, wps = parse_geojson(json.loads(text))
        return pts, wps, "GeoJSON"
    if b"<!ENTITY" in raw:  # entity expansion can eat all memory on older expat (macOS Python 3.9)
        raise ValueError("%s declares XML entities; route files never need them. Re-export it from your map app." % path)
    root = ET.fromstring(raw)
    kind = _local(root.tag).lower()
    if kind == "gpx":
        pts, wps = parse_gpx(root)
        return pts, wps, "GPX"
    if kind == "kml":
        pts, wps = parse_kml(root)
        return pts, wps, "KML"
    raise ValueError("Unrecognized file: expected GPX, KML or GeoJSON (root element: %s)" % kind)


# ---------------------------------------------------------------- geometry

def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, a)))


def cumulative_distance(points):
    d = [0.0]
    for a, b in zip(points, points[1:]):
        d.append(d[-1] + haversine_m(a[0], a[1], b[0], b[1]))
    return d


def filter_elevation(eles, threshold_m):
    """Hysteresis filter: a change only counts once it exceeds threshold_m.

    GPS elevation jitters by several metres; summing every wiggle inflates gain.
    The last point always keeps its real value, so gain - loss == end - start.
    """
    out, anchor = [], eles[0]
    for e in eles:
        if abs(e - anchor) >= threshold_m:
            anchor = e
        out.append(anchor)
    out[-1] = eles[-1]
    return out


def fill_gaps(eles):
    """Replace missing elevations with the previous known value (the first known one for leading gaps)."""
    last = next(e for e in eles if e is not None)
    out = []
    for e in eles:
        last = last if e is None else e
        out.append(last)
    return out


def gain_loss(eles):
    gain = sum(max(0.0, b - a) for a, b in zip(eles, eles[1:]))
    loss = sum(max(0.0, a - b) for a, b in zip(eles, eles[1:]))
    return gain, loss


def make_chunks(dist, eles, length_m):
    """Split the profile into consecutive chunks of >= length_m horizontal distance."""
    chunks, start = [], 0
    for i in range(1, len(dist)):
        if dist[i] - dist[start] >= length_m or i == len(dist) - 1:
            seg = eles[start:i + 1]
            up, down = gain_loss(seg)
            chunks.append({"start_m": dist[start], "end_m": dist[i], "dist_m": dist[i] - dist[start],
                           "up_m": up, "down_m": down, "net_m": seg[-1] - seg[0]})
            start = i
    return [c for c in chunks if c["dist_m"] > 0 or c["up_m"] or c["down_m"]]


# ---------------------------------------------------------------- time models (hours)

def naismith_hours(c):
    """Naismith: 5 km/h + 1 h per 600 m up. Langmuir descent corrections:
    -10 min per 300 m down at 5-12 degrees, +10 min per 300 m down steeper than 12."""
    t = c["dist_m"] / 5000.0 + c["up_m"] / 600.0
    if c["down_m"] > 0 and c["dist_m"] > 0:
        angle = math.degrees(math.atan(c["down_m"] / c["dist_m"]))
        if 5 <= angle <= 12:
            t -= (c["down_m"] / 300.0) * (10 / 60.0)
        elif angle > 12:
            t += (c["down_m"] / 300.0) * (10 / 60.0)
    return max(t, 0.0)


def tobler_hours(c):
    """Tobler: v = 6 * exp(-3.5 * |slope + 0.05|) km/h on a trail."""
    if c["dist_m"] <= 0:
        return 0.0
    slope = c["net_m"] / c["dist_m"]
    v = 6.0 * math.exp(-3.5 * abs(slope + 0.05))
    return (c["dist_m"] / 1000.0) / v


def munter_hours(c, up_rate=4.0, down_rate=6.0):
    """Munter: (km + vertical m / 100) / rate. Rate 4 uphill, 6 downhill on foot, 10 on skis."""
    units = c["dist_m"] / 1000.0 + (c["up_m"] + c["down_m"]) / 100.0
    return units / (up_rate if c["net_m"] >= 0 else down_rate)


def chunk_hours(c, method, up_rate, down_rate):
    if method == "naismith":
        return naismith_hours(c)
    if method == "tobler":
        return tobler_hours(c)
    return munter_hours(c, up_rate, down_rate)


def pack_factor(pack_kg):
    # shortcut: rule of thumb (~1% slower per kg above a 10 kg load), not a published model; calibrate with your own pace.
    return 1.0 + 0.01 * max(0.0, (pack_kg or 0) - 10.0)


# ---------------------------------------------------------------- analysis

def analyze(points=None, waypoints=None, distance_km=None, gain_m=None, loss_m=None,
            activity="hike", pace_factor=1.0, pack_kg=None, break_min_per_hour=10.0,
            off_trail=False, threshold_m=5.0, segment_m=200.0, method=None,
            up_rate=None, down_rate=None, start=None):
    preset = ACTIVITIES[activity]
    method = method or preset["method"]
    up_rate = up_rate or preset.get("up", 4)
    down_rate = down_rate or preset.get("down", 6)
    if min(gain_m or 0, loss_m or 0, pack_kg or 0) < 0:
        raise ValueError("--gain-m, --loss-m and --pack-kg can't be negative. Write a descent as --loss-m 300.")
    warnings, assumptions = [], []
    waypoints = waypoints or []

    if points:
        if len(points) < 2:
            raise ValueError("Route has fewer than 2 points.")
        dist = cumulative_distance(points)
        jump = max(b - a for a, b in zip(dist, dist[1:]))
        if jump > 1000:
            warnings.append("The track jumps %.1f km between two points: the file may hold several separate lines "
                            "(alternates, bail-outs, other days) joined end to end. Check the distance and times, or "
                            "keep only the planned line." % (jump / 1000))
        raw = [p[2] for p in points]
        if all(not e for e in raw):  # 0 m everywhere (KML clamp-to-ground, or GPX/GeoJSON converted from it): no data
            raw = [None] * len(raw)
        known = sum(e is not None for e in raw)
        if 0 < known < len(raw):
            if known >= 0.9 * len(raw):  # a few gaps (e.g. before the GPS fix): fill them
                raw = fill_gaps(raw)
                warnings.append("%d of %d points had no elevation; each was given the elevation of the point "
                                "before it (or after it, at the start)." % (len(raw) - known, len(raw)))
            else:
                warnings.append("Some points have no elevation; elevation was ignored for the whole route.")
        has_ele = all(e is not None for e in raw)
    else:
        if distance_km is None:
            raise ValueError("Give a route file or --distance-km.")
        if distance_km <= 0:
            raise ValueError("--distance-km must be more than 0.")
        dist, raw, has_ele = [0.0, distance_km * 1000.0], [None, None], False
        assumptions.append("No route file: distance and gain come from the numbers given, not a track.")

    total_m = dist[-1]
    result = {"distance_m": total_m, "has_elevation": has_ele, "activity": activity,
              "method_for_etas": method, "warnings": warnings, "assumptions": assumptions}

    if has_ele:
        filtered = filter_elevation(raw, threshold_m)
        gain, loss = gain_loss(filtered)
        raw_gain, raw_loss = gain_loss(raw)
        hi = max(range(len(raw)), key=lambda i: raw[i])
        result.update({
            "gain_m": gain, "loss_m": loss, "raw_gain_m": raw_gain, "raw_loss_m": raw_loss,
            "smoothing_threshold_m": threshold_m, "min_ele_m": min(raw), "max_ele_m": raw[hi],
            "start_ele_m": raw[0], "end_ele_m": raw[-1],
            "high_point": {"distance_m": dist[hi], "ele_m": raw[hi], "lat": points[hi][0], "lon": points[hi][1]},
        })
        chunks = make_chunks(dist, filtered, segment_m)
        hp_dist = dist[hi]
        if hp_dist >= 0.95 * total_m and raw[hi] - raw[0] > 100:
            warnings.append("The route ends at its high point. If you come back the same way, this file covers only "
                            "the way up: times, ETAs and the return time do not include the descent.")
    elif gain_m is not None:
        loss = gain_m if loss_m is None else loss_m
        if loss_m is None:
            assumptions.append("Descent assumed equal to gain (round trip). Pass --loss-m for a one-way route.")
        assumptions.append("Elevation modeled as one steady climb then one steady descent; real terrain varies. If the "
                           "route goes down first (canyon, lake below the road), the return is the climb: use the time "
                           "to the high point as --return-hours.")
        up_d = total_m * gain_m / (gain_m + loss) if gain_m + loss > 0 else total_m
        chunks = [{"start_m": 0.0, "end_m": up_d, "dist_m": up_d, "up_m": float(gain_m), "down_m": 0.0, "net_m": float(gain_m)},
                  {"start_m": up_d, "end_m": total_m, "dist_m": total_m - up_d, "up_m": 0.0, "down_m": float(loss), "net_m": -float(loss)}]
        result.update({"gain_m": float(gain_m), "loss_m": float(loss), "high_point": {"distance_m": up_d}})
        hp_dist = up_d
    else:
        warnings.append("NO ELEVATION DATA: gain, loss, grades and climbing time are missing, so every time below "
                        "is a FLOOR (flat-ground time). Re-export the route with elevation, or look up the published "
                        "gain and pass --gain-m.")
        chunks = [{"start_m": 0.0, "end_m": total_m, "dist_m": total_m, "up_m": 0.0, "down_m": 0.0, "net_m": 0.0}]
        hp_dist = None

    factor = pace_factor * pack_factor(pack_kg) * (1 / 0.6 if off_trail else 1.0)
    breaks = 1.0 + break_min_per_hour / 60.0
    result["adjustments"] = {"pace_factor": pace_factor, "pack_kg": pack_kg, "pack_factor": round(pack_factor(pack_kg), 3),
                             "off_trail": off_trail, "break_min_per_hour": break_min_per_hour,
                             "munter_rates": {"up": up_rate, "down": down_rate}, "total_time_factor": round(factor, 3)}
    if off_trail:
        assumptions.append("Off-trail: times divided by 0.6 (Tobler's off-path factor) for every method.")
    if activity == "trail-run":
        assumptions.append("Tobler is a walking model. Runners: set --pace-factor from a recent run on similar terrain (often 0.5-0.7).")

    estimates = {}
    for m in ("naismith", "tobler", "munter"):
        moving = sum(chunk_hours(c, m, up_rate, down_rate) for c in chunks) * factor
        estimates[m] = {"label": METHOD_LABELS[m], "moving_h": moving, "with_breaks_h": moving * breaks}
    result["estimates"] = estimates

    # Cumulative elapsed time (chosen method, adjusted, with breaks) at each chunk end.
    cum, t = [(0.0, 0.0)], 0.0
    for c in chunks:
        t += chunk_hours(c, method, up_rate, down_rate) * factor * breaks
        cum.append((c["end_m"], t))

    def time_at(d):
        for (d0, t0), (d1, t1) in zip(cum, cum[1:]):
            if d <= d1:
                return t0 + (t1 - t0) * ((d - d0) / (d1 - d0) if d1 > d0 else 1.0)
        return cum[-1][1]

    total_elapsed = cum[-1][1]
    result["elapsed_h"] = total_elapsed
    if hp_dist is not None:
        result["to_high_point_h"] = time_at(hp_dist)
        # The turnaround spot is the point farthest from the trailhead (the summit on most out-and-backs, the river
        # on a canyon hike), not the high point. Manual numbers: half way on a round trip, none one-way.
        if points:
            turn = dist[max(range(len(points)), key=lambda i: haversine_m(points[0][0], points[0][1], points[i][0], points[i][1]))]
        else:
            turn = total_m / 2 if loss_m is None else total_m
        if turn < 0.95 * total_m:
            result["turnaround_km"] = turn / 1000
            result["return_h"] = total_elapsed - time_at(turn)
        else:
            assumptions.append("The route ends at its farthest point (one-way, or the file covers only the way out): "
                               "no return time, so no --return-hours from this run.")

    # Steepest legs (by net grade over each chunk).
    if has_ele:
        legs = sorted(chunks, key=lambda c: abs(c["net_m"]) / c["dist_m"] if c["dist_m"] else 0, reverse=True)[:5]
        result["steepest_legs"] = [{"from_km": c["start_m"] / 1000, "to_km": c["end_m"] / 1000,
                                    "grade_pct": 100 * c["net_m"] / c["dist_m"],
                                    "angle_deg": math.degrees(math.atan(abs(c["net_m"]) / c["dist_m"]))}
                                   for c in legs if c["dist_m"]]

    # ETAs at waypoints and the high point. On out-and-backs the track passes a waypoint twice a few
    # metres apart: take the first pass within 25 m of the closest one, not the closest itself.
    stops = []
    if points:
        for w in waypoints:
            ds = [haversine_m(w["lat"], w["lon"], p[0], p[1]) for p in points]
            off = min(ds)
            i = next(k for k, d in enumerate(ds) if d <= off + 25)
            if off > 500:
                warnings.append("Waypoint '%s' is %.1f km from the track; left out of ETAs." % (w["name"], off / 1000))
                continue
            stops.append({"name": w["name"], "distance_m": dist[i], "ele_m": raw[i] if has_ele else w.get("ele")})
    if hp_dist is not None and not any(abs(s["distance_m"] - hp_dist) < 50 for s in stops):
        stops.append({"name": "High point", "distance_m": hp_dist, "ele_m": result.get("max_ele_m")})
    stops.append({"name": "Finish", "distance_m": total_m, "ele_m": result.get("end_ele_m")})
    stops.sort(key=lambda s: s["distance_m"])
    start_min = parse_hhmm(start) if start else None
    for s in stops:
        s["elapsed_h"] = time_at(s["distance_m"])
        if start_min is not None:
            s["eta"] = clock(start_min + s["elapsed_h"] * 60)
    result["stops"] = stops
    result["start"] = start
    return result


# ---------------------------------------------------------------- formatting

def parse_hhmm(s):
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(?:([ap])\.?m\.?)?", s.strip().lower())
    h, mi = (int(m.group(1)), int(m.group(2) or 0)) if m else (99, 0)
    if m and m.group(3):
        h = h % 12 + (12 if m.group(3) == "p" else 0) if 1 <= h <= 12 else 99
    if not m or not (m.group(2) or m.group(3)) or h > 23 or mi > 59:
        raise ValueError("Time must look like 06:30, 6:30am or 18:30, got %r" % s)
    return h * 60 + mi


def clock(minutes):
    minutes = int(round(minutes))
    day, rem = divmod(minutes, 1440)
    return "%02d:%02d%s" % (rem // 60, rem % 60, " (+%dd)" % day if day else "")


def hm(hours):
    total = int(round(hours * 60))
    return "%d:%02d" % (total // 60, total % 60)


def km_mi(m):
    return "%.1f km (%.1f mi)" % (m / 1000, m / 1000 / KM_PER_MI)


def m_ft(m):
    return "%s m (%s ft)" % (format(round(m), ","), format(round(m * FT_PER_M), ","))


def to_markdown(r, title):
    a = r["adjustments"]
    out = ["# Route stats: %s" % title, ""]
    for w in r["warnings"]:
        out.append("> **Warning:** %s" % w)
    if r["warnings"]:
        out.append("")
    out += ["| | |", "|---|---|", "| Distance | %s |" % km_mi(r["distance_m"])]
    if "gain_m" in r:
        raw = " (unsmoothed GPS: %s)" % m_ft(r["raw_gain_m"]) if "raw_gain_m" in r else ""
        out.append("| Elevation gain | %s%s |" % (m_ft(r["gain_m"]), raw))
        out.append("| Elevation loss | %s |" % m_ft(r["loss_m"]))
    if "max_ele_m" in r:
        out.append("| High point | %s at km %.1f |" % (m_ft(r["max_ele_m"]), r["high_point"]["distance_m"] / 1000))
        out.append("| Low point | %s |" % m_ft(r["min_ele_m"]))
        out.append("| Smoothing | changes under %g m ignored (GPS noise) |" % r["smoothing_threshold_m"])
    out += ["", "## Moving-time estimates (estimates, not promises)", "",
            "| Method | Moving time | With breaks |", "|---|---|---|"]
    for key, e in r["estimates"].items():
        mark = " (used for ETAs)" if key == r["method_for_etas"] else ""
        out.append("| %s%s | %s | %s |" % (e["label"], mark, hm(e["moving_h"]), hm(e["with_breaks_h"])))
    out += ["", "Adjustments: pace x%g, pack %s -> x%g, %s, breaks %g min per hour, Munter rates %g up / %g down." % (
        a["pace_factor"], ("%g kg" % a["pack_kg"]) if a["pack_kg"] else "not given", a["pack_factor"],
        "off-trail x1.67" if a["off_trail"] else "on trail", a["break_min_per_hour"],
        a["munter_rates"]["up"], a["munter_rates"]["down"])]
    if "to_high_point_h" in r:
        out.append("To high point: %s (use as --to-high-point-hours with --summit-by)." % hm(r["to_high_point_h"]))
    if "return_h" in r:
        out.append("Turnaround spot: km %.1f, the point farthest from the trailhead. From there to the finish: %s "
                   "(use as --return-hours)." % (r["turnaround_km"], hm(r["return_h"])))
    for s in r["assumptions"]:
        out.append("- Assumption: %s" % s)
    if r.get("steepest_legs"):
        out += ["", "## Steepest legs", "", "| From km | To km | Grade | Angle |", "|---|---|---|---|"]
        for leg in r["steepest_legs"]:
            out.append("| %.1f | %.1f | %+.0f%% | %.0f deg |" % (leg["from_km"], leg["to_km"], leg["grade_pct"], leg["angle_deg"]))
    out += ["", "## Timeline (%s%s)" % (METHOD_LABELS[r["method_for_etas"]], ", start %s" % r["start"] if r["start"] else ""), "",
            "| Point | km | Elevation | Elapsed | ETA |", "|---|---|---|---|---|"]
    for s in r["stops"]:
        ele = m_ft(s["ele_m"]) if s.get("ele_m") is not None else "-"
        out.append("| %s | %.1f | %s | %s | %s |" % (s["name"], s["distance_m"] / 1000, ele, hm(s["elapsed_h"]), s.get("eta", "give --start")))
    out += ["", "Estimates assume a reasonably fit party moving at the pace of its slowest member on the stated surface. "
            "Snow, heat, altitude, route-finding and fatigue can add a lot. Calibrate --pace-factor from your own past trips."]
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", nargs="?", help="GPX, KML or GeoJSON route file")
    p.add_argument("--distance-km", type=float, help="total distance in km when there is no route file")
    p.add_argument("--gain-m", type=float, help="total gain when there is no file or the file has no elevation")
    p.add_argument("--loss-m", type=float, help="total loss (default: same as gain, i.e. a round trip)")
    p.add_argument("--activity", choices=sorted(ACTIVITIES), default="hike")
    p.add_argument("--method", choices=sorted(METHOD_LABELS), help="method for ETAs (default depends on activity)")
    p.add_argument("--pace-factor", type=float, default=1.0, help="time multiplier: 1.2 = 20%% slower than the model")
    p.add_argument("--pack-kg", type=float, help="pack weight in kg (rule of thumb: +1%% time per kg over 10 kg)")
    p.add_argument("--break-min-per-hour", type=float, default=10.0, help="rest stops, minutes per hour (default 10)")
    p.add_argument("--off-trail", action="store_true", help="cross-country travel (times / 0.6)")
    p.add_argument("--up-rate", type=float, help="Munter uphill rate (default 4)")
    p.add_argument("--down-rate", type=float, help="Munter downhill rate (default 6 on foot, 10 on skis)")
    p.add_argument("--threshold-m", type=float, default=5.0, help="elevation smoothing threshold in m (default 5)")
    p.add_argument("--segment-m", type=float, default=200.0, help="leg length for grades and timing (default 200 m)")
    p.add_argument("--start", help="start time HH:MM for ETAs")
    p.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    args = p.parse_args(argv)

    try:
        points, waypoints, title = None, [], "manual numbers"
        if args.file:
            points, waypoints, fmt = load_route(args.file)
            if not points:
                raise ValueError("No track or route points found in %s." % args.file)
            title = "%s (%s, %d points, %d waypoints)" % (args.file, fmt, len(points), len(waypoints))
        r = analyze(points, waypoints, args.distance_km, args.gain_m, args.loss_m, args.activity,
                    args.pace_factor, args.pack_kg, args.break_min_per_hour, args.off_trail,
                    args.threshold_m, args.segment_m, args.method, args.up_rate, args.down_rate, args.start)
    except (OSError, ValueError, ET.ParseError, KeyError) as exc:
        print("route_stats: %s" % exc, file=sys.stderr)
        return 1
    if points:
        r["trailhead"] = {"lat": points[0][0], "lon": points[0][1]}
    print(json.dumps(r, indent=2) if args.json else to_markdown(r, title))
    if not args.json:
        where = "--lat %.5f --lon %.5f" % points[0][:2] if points else "--lat <trailhead lat> --lon <trailhead lon>"
        print("\nNext: python3 scripts/sun_times.py %s --date YYYY-MM-DD --tz <Area/City> --trip-hours %.2f%s" % (
            where, r["elapsed_h"], " --return-hours %.2f" % r["return_h"] if "return_h" in r else ""))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
