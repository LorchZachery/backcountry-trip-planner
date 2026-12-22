import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "backcountry-trip-planner", "scripts")
sys.path.insert(0, SCRIPTS)


def run(script, *args, env=None):
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args], capture_output=True, text=True,
                       encoding="utf-8", env=dict(os.environ, **(env or {})))
    return p.returncode, p.stdout, p.stderr


import route_stats  # noqa: E402
import sun_times  # noqa: E402


class Input(unittest.TestCase):
    def test_times_people_write(self):
        for text, want in (("6:30am", (6, 30)), ("6:30 PM", (18, 30)), ("12am", (0, 0)), ("5 a.m.", (5, 0)), ("06:30", (6, 30))):
            self.assertEqual(want, sun_times.parse_hhmm(text), text)
            self.assertEqual(want[0] * 60 + want[1], route_stats.parse_hhmm(text), text)
        for bad in ("6", "25:00", "13pm", "6:75", "soon"):
            for mod in (sun_times, route_stats):
                with self.assertRaises(ValueError, msg=bad):
                    mod.parse_hhmm(bad)

    def test_negative_numbers_are_refused(self):
        for args in (["--distance-km", "-5"], ["--distance-km", "0"], ["--distance-km", "5", "--gain-m", "-100"]):
            code, out, err = run("route_stats.py", *args)
            self.assertEqual((1, ""), (code, out), args)


class WindowsOutput(unittest.TestCase):
    def test_every_script_prints_utf8(self):
        """A Windows pipe is cp1252 by default: one emoji used to crash the report."""
        for name in os.listdir(SCRIPTS):
            if name.endswith(".py"):
                with open(os.path.join(SCRIPTS, name), encoding="utf-8") as f:
                    text = f.read()
                if "\nif __name__ == \"__main__\":" in text:
                    self.assertIn("reconfigure(encoding", text, name)


if __name__ == "__main__":
    unittest.main()
