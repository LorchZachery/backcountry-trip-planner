import datetime as dt
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skills", "backcountry-trip-planner", "scripts"))

import sun_times as st  # noqa: E402


def tz(hours):
    return dt.timezone(dt.timedelta(hours=hours))


class AgainstUSNO(unittest.TestCase):
    """Reference values from the US Naval Observatory API (aa.usno.navy.mil/api/rstt/oneday)."""

    def check(self, got, expected):
        for key, hhmm in expected.items():
            h, m = map(int, hhmm.split(":"))
            g = got[key]
            diff = abs((g.hour * 60 + g.minute + g.second / 60) - (h * 60 + m))
            self.assertLessEqual(diff, 2, "%s: got %s, USNO %s" % (key, g.strftime("%H:%M"), hhmm))

    def test_boulder_summer_solstice(self):
        s = st.sun_times(40.0150, -105.2705, dt.date(2026, 6, 21), tz(-6))
        self.check(s, {"civil_dawn": "05:00", "sunrise": "05:32", "solar_noon": "13:03",
                       "sunset": "20:33", "civil_dusk": "21:06"})

    def test_mount_rainier_winter_solstice(self):
        s = st.sun_times(46.7860, -121.7353, dt.date(2026, 12, 21), tz(-8))
        self.check(s, {"civil_dawn": "07:14", "sunrise": "07:49", "solar_noon": "12:05",
                       "sunset": "16:21", "civil_dusk": "16:57"})

    def test_local_date_is_kept_for_west_longitudes(self):
        s = st.sun_times(46.7860, -121.7353, dt.date(2026, 12, 21), tz(-8))
        self.assertEqual(s["sunset"].date(), dt.date(2026, 12, 21))  # 00:21 UTC next day

    def test_midnight_sun(self):
        s = st.sun_times(78.22, 15.65, dt.date(2026, 6, 21), tz(2))
        self.assertIsNone(s["sunset"])
        self.assertIn("never sets", s["polar"])


class Planning(unittest.TestCase):
    def test_latest_start_and_turnaround(self):
        r = st.plan(46.7860, -121.7353, dt.date(2026, 12, 21), tz(-8), moving_hours=6, return_hours=2, buffer_min=60)
        sunset = r["sun"]["sunset"]
        self.assertEqual(r["latest_start"], sunset - dt.timedelta(hours=7))
        self.assertEqual(r["turnaround"], sunset - dt.timedelta(hours=3))
        self.assertEqual(r["start_no_later_than"], r["latest_start"])

    def test_summit_by_caps_turnaround_and_start(self):
        r = st.plan(39.12, -106.45, dt.date(2026, 8, 2), tz(-6), moving_hours=9, return_hours=3.5,
                    summit_by="11:00", to_high_point_hours=5.5)
        self.assertEqual(r["turnaround"].strftime("%H:%M"), "11:00")
        self.assertEqual(r["start_no_later_than"].strftime("%H:%M"), "05:30")
        self.assertTrue(any("civil dawn" in n for n in r["notes"]))

    def test_not_enough_daylight(self):
        r = st.plan(46.7860, -121.7353, dt.date(2026, 12, 21), tz(-8), moving_hours=10)
        self.assertTrue(any("NOT ENOUGH DAYLIGHT" in n for n in r["notes"]))

    def test_late_start_warns(self):
        r = st.plan(46.7860, -121.7353, dt.date(2026, 12, 21), tz(-8), moving_hours=6, start="10:00")
        self.assertLess(r["margin_before_sunset_min"], 60)
        self.assertTrue(any("Start earlier" in n for n in r["notes"]))

    def test_start_without_moving_hours_says_so(self):
        r = st.plan(46.7860, -121.7353, dt.date(2026, 12, 21), tz(-8), start="10:00")
        self.assertTrue(any("--start was not checked" in n for n in r["notes"]))

    def test_midnight_sun_still_applies_summit_by(self):
        r = st.plan(68.0, -150.0, dt.date(2026, 6, 21), tz(-8), summit_by="11:00", to_high_point_hours=5)
        self.assertIn("never sets", r["sun"]["polar"])
        self.assertEqual(r["turnaround"].strftime("%H:%M"), "11:00")
        self.assertEqual(r["start_no_later_than"].strftime("%H:%M"), "06:00")

    def test_dst_day_counts_real_hours(self):
        try:
            from zoneinfo import ZoneInfo
            denver = ZoneInfo("America/Denver")
        except Exception:
            self.skipTest("no time zone database")
        r = st.plan(39.12, -106.45, dt.date(2026, 3, 8), denver, moving_hours=17)  # clocks jump at 02:00
        self.assertEqual(r["back_by"].astimezone(dt.timezone.utc) - r["latest_start"], dt.timedelta(hours=17))

    def test_cli(self):
        import contextlib
        import io
        for flag in ("--trip-hours", "--moving-hours"):  # --moving-hours is the old name
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(st.main(["--lat", "46.786", "--lon", "-121.7353", "--date", "2026-07-18",
                                          "--utc-offset", "-7", flag, "8", "--return-hours", "3"]), 0)
            self.assertIn("HARD TURNAROUND (head back", buf.getvalue())
            self.assertIn("thunderstorms", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
