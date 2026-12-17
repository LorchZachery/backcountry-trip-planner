import contextlib
import io
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
sys.path.insert(0, os.path.join(HERE, "..", "skills", "backcountry-trip-planner", "scripts"))

import route_stats as rs  # noqa: E402

# Fixture: out-and-back along lon -121.5 from 46.000 to 46.045 and back, 1000 m -> 1600 m -> 1000 m.
LEG_M = math.radians(0.045) * rs.EARTH_RADIUS_M  # 5003.9 m along a meridian


def fx(name):
    return os.path.join(FIX, name)


class Distance(unittest.TestCase):
    def test_one_degree_of_latitude(self):
        self.assertAlmostEqual(rs.haversine_m(0, 0, 1, 0), 111195.08, delta=1)

    def test_known_city_pair(self):
        # Nashville BNA -> Los Angeles LAX: 2887.26 km with R=6372.8 km (Rosetta Code), scaled to R=6371.0088.
        d = rs.haversine_m(36.12, -86.67, 33.94, -118.40) / 1000
        self.assertAlmostEqual(d, 2887.26 * 6371.0088 / 6372.8, delta=0.5)


class Parsing(unittest.TestCase):
    def test_gpx(self):
        pts, wps, fmt = rs.load_route(fx("summit.gpx"))
        self.assertEqual((fmt, len(pts), len(wps)), ("GPX", 181, 3))
        self.assertEqual(wps[2]["name"], "Summit")
        self.assertIsNotNone(pts[0][2])

    def test_gpx_without_elevation(self):
        pts, _, _ = rs.load_route(fx("summit_no_ele.gpx"))
        self.assertTrue(all(p[2] is None for p in pts))

    def test_kml(self):
        pts, wps, fmt = rs.load_route(fx("climb.kml"))
        self.assertEqual((fmt, len(pts), wps[0]["name"]), ("KML", 91, "Summit"))
        self.assertEqual(pts[-1][2], 1600)

    def test_kml_clamped_to_ground_means_no_elevation(self):
        pts, wps, _ = rs.load_route(fx("climb_clamped.kml"))
        self.assertFalse(rs.analyze(pts, wps)["has_elevation"])

    def test_all_zero_elevation_means_no_elevation_in_any_format(self):
        pts, wps, _ = rs.load_route(fx("summit.gpx"))  # e.g. a clamp-to-ground KML converted to GPX or GeoJSON
        r = rs.analyze([(lat, lon, 0.0) for lat, lon, _ in pts], wps)
        self.assertFalse(r["has_elevation"])
        self.assertTrue(any("NO ELEVATION" in w for w in r["warnings"]))

    def test_xml_entities_are_refused_before_parsing(self):
        with self.assertRaisesRegex(ValueError, "XML entities"):
            rs.load_route(fx("entity.gpx"))

    def test_geojson(self):
        pts, wps, fmt = rs.load_route(fx("summit.geojson"))
        self.assertEqual((fmt, len(pts), len(wps)), ("GeoJSON", 181, 1))


class Elevation(unittest.TestCase):
    def test_noisy_flat_track_has_no_gain(self):
        eles = [1000 + (2 if i % 2 else -2) for i in range(201)]  # starts and ends at 998
        self.assertGreater(rs.gain_loss(eles)[0], 300)  # raw noise looks like 400 m of climbing
        self.assertEqual(rs.gain_loss(rs.filter_elevation(eles, 5))[0], 0)

    def test_net_change_is_preserved(self):
        eles = [1000, 1003, 1001, 1010, 1007, 1020, 1018]
        gain, loss = rs.gain_loss(rs.filter_elevation(eles, 5))
        self.assertAlmostEqual(gain - loss, eles[-1] - eles[0])


class Methods(unittest.TestCase):
    def chunk(self, dist, up=0, down=0):
        return {"dist_m": dist, "up_m": up, "down_m": down, "net_m": up - down}

    def test_naismith(self):
        self.assertAlmostEqual(rs.naismith_hours(self.chunk(10000, up=600)), 3.0)

    def test_langmuir_gentle_and_steep_descent(self):
        self.assertAlmostEqual(rs.naismith_hours(self.chunk(5000, down=600)), 1.0 - 20 / 60)  # ~6.8 deg
        self.assertAlmostEqual(rs.naismith_hours(self.chunk(1000, down=300)), 0.2 + 10 / 60)  # ~16.7 deg

    def test_tobler_flat_speed(self):
        self.assertAlmostEqual(rs.tobler_hours(self.chunk(6000 * math.exp(-0.175))), 1.0, places=6)

    def test_munter(self):
        self.assertAlmostEqual(rs.munter_hours(self.chunk(4000, up=800), 4, 10), 3.0)
        self.assertAlmostEqual(rs.munter_hours(self.chunk(4000, down=1000), 4, 10), 1.4)


class Analyze(unittest.TestCase):
    def test_fixture_route(self):
        pts, wps, _ = rs.load_route(fx("summit.gpx"))
        r = rs.analyze(pts, wps, start="06:30", break_min_per_hour=0)
        self.assertAlmostEqual(r["distance_m"], 2 * LEG_M, delta=5)
        self.assertAlmostEqual(r["gain_m"], 600, delta=10)       # smoothed
        self.assertGreater(r["raw_gain_m"], 650)                 # GPS noise inflates raw gain
        self.assertEqual(r["max_ele_m"], 1600)
        self.assertAlmostEqual(r["high_point"]["distance_m"], LEG_M, delta=5)
        self.assertAlmostEqual(r["turnaround_km"], LEG_M / 1000, delta=0.01)  # the summit is also the farthest point
        # Naismith: 10.0 km / 5 + 600/600 - Langmuir 20 min for a gentle 600 m descent = 2.67 h
        self.assertAlmostEqual(r["estimates"]["naismith"]["moving_h"], 2 * LEG_M / 5000 + 1 - 1 / 3, delta=0.05)
        # Tobler at +/-12%: 5.004 km at 3.31 km/h + 5.004 km at 4.70 km/h = 2.58 h
        self.assertAlmostEqual(r["estimates"]["tobler"]["moving_h"], 2.58, delta=0.05)
        names = [s["name"] for s in r["stops"]]
        self.assertEqual(names, ["Trailhead", "Lake", "Summit", "Finish"])
        self.assertEqual(r["stops"][0]["eta"], "06:30")
        self.assertIn(r["stops"][2]["eta"], ("08:29", "08:30"))  # ~2 h of Naismith to the summit

    def test_no_elevation_is_flagged(self):
        pts, wps, _ = rs.load_route(fx("summit_no_ele.gpx"))
        r = rs.analyze(pts, wps)
        self.assertFalse(r["has_elevation"])
        self.assertTrue(any("NO ELEVATION" in w for w in r["warnings"]))
        self.assertNotIn("gain_m", r)

    def test_climb_only_file_is_flagged(self):
        pts, wps, _ = rs.load_route(fx("climb.kml"))
        r = rs.analyze(pts, wps)
        self.assertTrue(any("only the way up" in w for w in r["warnings"]))
        self.assertNotIn("return_h", r)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rs.main([fx("climb.kml")])
        self.assertNotIn("--return-hours", buf.getvalue().split("Next:")[1])  # never suggest --return-hours 0

    def test_manual_numbers(self):
        r = rs.analyze(distance_km=10, gain_m=600, break_min_per_hour=0)
        self.assertAlmostEqual(r["estimates"]["naismith"]["moving_h"], 3.0 - 20 / 60, places=6)
        self.assertTrue(any("round trip" in a for a in r["assumptions"]))

    def test_adjustments_multiply(self):
        base = rs.analyze(distance_km=10, gain_m=600, break_min_per_hour=0)["estimates"]["naismith"]["moving_h"]
        slow = rs.analyze(distance_km=10, gain_m=600, break_min_per_hour=0, pace_factor=1.2, pack_kg=20)
        self.assertAlmostEqual(slow["estimates"]["naismith"]["moving_h"], base * 1.2 * 1.1, places=6)

    def test_ski_tour_uses_munter_ski_rates(self):
        r = rs.analyze(distance_km=8, gain_m=1000, activity="ski-tour", break_min_per_hour=0)
        self.assertEqual(r["method_for_etas"], "munter")
        self.assertAlmostEqual(r["elapsed_h"], (4 + 10) / 4 + (4 + 10) / 10, places=6)

    def test_cli_markdown_and_json(self):
        for args in ([fx("summit.gpx"), "--start", "07:00"], [fx("climb.kml"), "--json"], [fx("summit.geojson")]):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(rs.main(args), 0)
            self.assertIn("Naismith", buf.getvalue())

    def test_cli_manual_numbers_prints_next_step_with_trip_hours(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(rs.main(["--distance-km", "10", "--gain-m", "600"]), 0)
        self.assertIn("sun_times.py --lat <trailhead lat> --lon <trailhead lon>", buf.getvalue())
        self.assertIn("--trip-hours", buf.getvalue())

    def test_cli_bad_file(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rs.main([fx("lighterpack.csv")]), 1)


def canyon():
    """Rim at 2100 m, 10 km down to a river at 800 m and back up; the GPS ends 1 m higher than it started."""
    dlat = 100 / 111195.0
    pts = [(36 + i * dlat, -112.1, 2100.0 - 13 * i) for i in range(101)]
    pts += [(36 + i * dlat, -112.1001, 2100.0 - 13 * i) for i in range(99, -1, -1)]
    pts[-1] = (pts[-1][0], pts[-1][1], 2101.0)
    return pts


def out_and_back(offset_m=8):
    """5 km north climbing 600 m, then back down a track offset_m east (a real recorded return, not a mirror)."""
    dlat = 1 / 111195.0
    dlon = dlat / math.cos(math.radians(40))
    up = [(40 + i * 100 * dlat, -105.0, 1000.0 + i * 12) for i in range(51)]
    down = [(40 + i * 100 * dlat, -105.0 + offset_m * dlon, 1000.0 + i * 12) for i in range(50, -1, -1)]
    return up + down, dlat, dlon


class FieldCases(unittest.TestCase):
    def test_waypoint_on_the_way_up_keeps_its_outbound_eta(self):
        pts, dlat, dlon = out_and_back()
        lake = {"name": "Lake", "lat": 40 + 2000 * dlat, "lon": -105.0 + 6 * dlon, "ele": None}  # closer to the return track
        r = rs.analyze(pts, [lake], start="07:00")
        stop = next(s for s in r["stops"] if s["name"] == "Lake")
        self.assertAlmostEqual(stop["distance_m"], 2000, delta=150)

    def test_canyon_return_is_the_climb_out(self):
        r = rs.analyze(canyon())
        self.assertAlmostEqual(r["turnaround_km"], 10, delta=0.1)  # the river, not the rim "high point" at the end
        self.assertGreater(r["return_h"], 4)                        # 1,300 m climb out

    def test_manual_round_trip_turns_around_half_way(self):
        r = rs.analyze(distance_km=20, gain_m=0, break_min_per_hour=0)
        self.assertAlmostEqual(r["return_h"], 2.0, places=6)
        self.assertTrue(any("goes down first" in a for a in r["assumptions"]))

    def test_separate_lines_joined_end_to_end_are_flagged(self):
        pts, wps, _ = rs.load_route(fx("summit.gpx"))
        self.assertFalse(any("jumps" in w for w in rs.analyze(pts, wps)["warnings"]))
        bailout = [(46.0225, -121.5 + i * 0.002, 1300.0 - i * 10) for i in range(21)]  # a 2nd track starting at the lake
        self.assertTrue(any("jumps 2.5 km" in w for w in rs.analyze(pts + bailout, wps)["warnings"]))

    def test_a_few_missing_elevations_are_filled(self):
        pts, _, _ = out_and_back()
        pts[0] = (pts[0][0], pts[0][1], None)  # no GPS fix yet at the trailhead
        r = rs.analyze(pts, [])
        self.assertTrue(r["has_elevation"])
        self.assertAlmostEqual(r["gain_m"], 600, delta=15)
        self.assertTrue(any("had no elevation" in w for w in r["warnings"]))


if __name__ == "__main__":
    unittest.main()
