"""Offline tests for forecast.py and avalanche.py (parsing only; no network)."""
import contextlib
import datetime as dt
import io
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
sys.path.insert(0, os.path.join(HERE, "..", "skills", "backcountry-trip-planner", "scripts"))

import avalanche  # noqa: E402
import forecast  # noqa: E402


def load(name):
    with open(os.path.join(FIX, name)) as fh:
        return json.load(fh)


DAYS = ["Tonight", "Thursday", "Thursday Night", "Friday", "Friday Night", "Saturday", "Saturday Night", "Sunday",
        "Sunday Night", "Monday", "Monday Night", "Tuesday", "Tuesday Night", "Wednesday"]


def fetch_offline(hourly_periods, date=dt.date(2026, 8, 2)):
    """forecast.fetch with every NWS call answered from memory: 14 twelve-hour periods (7 days) like the real API."""
    answers = {
        forecast.API + "/points/39.1200,-106.4500": {"properties": {
            "gridId": "BOU", "timeZone": "America/Denver", "relativeLocation": {"properties": {"city": "Leadville", "state": "CO"}},
            "county": "county", "forecast": "periods", "forecastHourly": "hourly"}},
        "county": {"properties": {"name": "Lake", "state": "CO"}},
        forecast.API + "/alerts/active?point=39.1200,-106.4500": {"features": []},
        "periods": {"properties": {"updateTime": dt.datetime.now(dt.timezone.utc).isoformat(), "elevation": {"value": 3100},
                                   "periods": [{"name": n, "temperature": 60, "temperatureUnit": "F", "detailedForecast": n + " detail"}
                                               for n in DAYS]}},
        "hourly": {"properties": {"periods": hourly_periods}},
    }
    with mock.patch.object(forecast, "get_json", side_effect=lambda url, timeout=20: answers[url]):
        return forecast.fetch(39.12, -106.45, date)


class Forecast(unittest.TestCase):
    def test_wind_and_thunder_parsing(self):
        self.assertEqual(forecast.max_wind_mph("10 to 25 mph"), 25)
        self.assertIsNone(forecast.max_wind_mph(""))
        self.assertTrue(forecast.is_thunder("Slight Chance Showers And Thunderstorms"))
        self.assertFalse(forecast.is_thunder("Mostly Sunny"))

    def test_hourly_summary_for_date(self):
        h = forecast.hourly_summary(load("nws_hourly.json")["properties"]["periods"], dt.date(2026, 8, 2))
        self.assertEqual(h["thunder_hours"], ["13:00", "14:00", "15:00", "16:00"])
        self.assertEqual((h["wind_max_mph"], h["pop_max"], h["temp_min"], h["temp_max"]), (25, 40, 45, 59))
        self.assertEqual(len(h["blocks"]), 8)
        self.assertIsNone(forecast.hourly_summary(load("nws_hourly.json")["properties"]["periods"], dt.date(2026, 8, 9)))

    def test_markdown_shows_every_period_and_the_time_zone(self):
        md = forecast.to_markdown(fetch_offline(load("nws_hourly.json")["properties"]["periods"]))
        self.assertIn("**Wednesday**: Wednesday detail", md)  # day 7: the trip day can be any of them
        self.assertIn("Time zone: America/Denver", md)        # SKILL.md sends the agent here for --tz

    def test_part_of_the_trip_day_missing_is_not_reported_as_no_thunder(self):
        periods = load("nws_hourly.json")["properties"]["periods"]
        self.assertIsNone(forecast.hourly_summary(periods, dt.date(2026, 8, 2))["data_ends"])
        f = fetch_offline([p for p in periods if p["startTime"] < "2026-08-02T10"])  # feed ends at 10:00
        self.assertEqual((f["hourly"]["thunder_hours"], f["hourly"]["data_ends"]), ([], "10:00"))
        self.assertTrue(any("stops at 10:00" in w for w in f["warnings"]))
        self.assertIn("none forecast before 10:00 (later hours NOT checked)", forecast.to_markdown(f))

    def test_bad_date_is_a_clear_error(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(forecast.main(["--lat", "40", "--lon", "-105", "--date", "2026-13-01"]), 1)
        self.assertIn("--date must look like", err.getvalue())

    def test_offline_exits_2_with_browse_hint(self):
        with mock.patch.object(forecast, "get_json", side_effect=forecast.Unavailable("offline")):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(forecast.main(["--lat", "46.8", "--lon", "-121.7"]), 2)
        self.assertIn("forecast.weather.gov", buf.getvalue())


class Avalanche(unittest.TestCase):
    def setUp(self):
        self.features = load("avy_map.json")["features"]

    def test_point_in_polygon_with_hole_and_multipolygon(self):
        self.assertEqual(avalanche.find_zone(self.features, 40.2, -109.8)["id"], 1)
        self.assertIsNone(avalanche.find_zone(self.features, 40.5, -109.5))  # inside the hole
        self.assertEqual(avalanche.find_zone(self.features, 40.2, -106.8)["id"], 2)  # second polygon
        self.assertIsNone(avalanche.find_zone(self.features, 45.0, -100.0))

    def test_summary_with_product(self):
        now = dt.datetime(2026, 12, 17, 18, tzinfo=dt.timezone.utc)
        s = avalanche.summarize(self.features[0], load("avy_product.json"), now)
        self.assertEqual(s["danger"], "3 - Considerable")
        self.assertEqual(s["bands"][0]["Above treeline"], "3 - Considerable")
        self.assertEqual(s["problems"][0]["name"], "Wind Slab")  # sorted by rank
        self.assertEqual(s["bottom_line"], "Watch for wind slabs & cornices.")
        self.assertEqual(s["warnings"], [])

    def test_expired_and_unrated_are_flagged(self):
        now = dt.datetime(2026, 12, 17, 18, tzinfo=dt.timezone.utc)
        s = avalanche.summarize(self.features[1], None, now)
        text = " ".join(s["warnings"])
        self.assertIn("EXPIRED", text)
        self.assertIn("does NOT mean low danger", text)

    def test_missing_detail_is_said_out_loud(self):
        s = avalanche.summarize(self.features[0], None, dt.datetime(2026, 12, 17, 18, tzinfo=dt.timezone.utc))
        self.assertIn("NOT loaded", " ".join(s["warnings"]))


    def test_region_names_replace_generic_zone_name(self):
        now = dt.datetime(2026, 12, 17, 18, tzinfo=dt.timezone.utc)
        feature = {"id": 2755, "properties": {"name": "CAIC zone", "center_id": "CAIC", "danger_level": 2}}
        product = {"forecast_zone": [{"id": 2755, "name": "Mosquito Range"}, {"id": 2756, "name": "Front Range"},
                                     {"id": 2757, "name": "Front Range"}]}
        s = avalanche.summarize(feature, product, now)
        self.assertEqual(s["zone"], "CAIC forecast region covering Front Range, Mosquito Range")
        one = avalanche.summarize(feature, {"forecast_zone": [{"id": 2755, "name": "Front Range"}]}, now)
        self.assertEqual(one["zone"], "Front Range")
        self.assertIn("name not given", avalanche.summarize(feature, None, now)["zone"])
    def test_offline_exits_2(self):
        with mock.patch.object(avalanche, "get_json", side_effect=avalanche.Unavailable("offline")):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(avalanche.main(["--lat", "46.8", "--lon", "-121.7"]), 2)
        self.assertIn("avalanche.org", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
