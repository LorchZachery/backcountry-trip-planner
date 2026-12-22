import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, "..", "skills", "backcountry-trip-planner")
sys.path.insert(0, os.path.join(SKILL, "scripts"))

import gear_list  # noqa: E402
import trip_plan  # noqa: E402


class TripPlan(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(SKILL, "assets", "example-plan.json")) as fh:
            self.plan = json.load(fh)

    def test_example_is_complete(self):
        self.assertEqual(trip_plan.missing(self.plan), [])
        md = trip_plan.to_markdown(self.plan)
        self.assertIn("If we are not back by 18:00", md)
        self.assertIn("| Hiker A | 34 | 555-0100 |", md)
        self.assertNotIn("MISSING", md)

    def test_missing_fields_are_called_out(self):
        md = trip_plan.to_markdown({"trip_name": "x"})
        self.assertIn("MISSING (fill in before sharing)", md)
        self.assertIn("schedule.call_if_not_back_by", md)

    def test_html_is_escaped_and_printable(self):
        plan = dict(self.plan, notes="<script>alert(1)</script>")
        out = trip_plan.to_html(plan)
        self.assertNotIn("<script>", out)
        self.assertIn("@media print", out)

    def test_blank_template_asset_is_in_sync(self):
        with open(os.path.join(SKILL, "assets", "trip-plan-template.md")) as fh:
            self.assertEqual(fh.read(), trip_plan.to_markdown({}, blank=True))

    def test_party_given_as_names(self):
        self.assertIn("| Alice | - |", trip_plan.to_markdown({"party": ["Alice", "Bob"]}))

    def test_party_with_blank_names_is_missing(self):
        for party in ([{"name": "", "phone": "555-0100"}], [{"name": None}], ["  "]):
            plan = dict(self.plan, party=party)
            self.assertIn("party", trip_plan.missing(plan))
            self.assertIn("| MISSING |", trip_plan.to_markdown(plan))

    def test_cli_writes_files(self):
        with tempfile.TemporaryDirectory() as d:
            md, html = os.path.join(d, "p.md"), os.path.join(d, "p.html")
            self.assertEqual(trip_plan.main([os.path.join(SKILL, "assets", "example-plan.json"), "--md", md, "--html", html]), 0)
            self.assertTrue(os.path.getsize(md) and os.path.getsize(html))


class GearList(unittest.TestCase):
    def test_lighterpack_totals(self):
        with open(os.path.join(HERE, "fixtures", "lighterpack.csv"), newline="") as fh:
            import csv
            t = gear_list.totals(csv.DictReader(fh))
        self.assertAlmostEqual(t["base_g"], 1000 + 600 + 60 + 8 * 28.349523125, places=3)
        self.assertAlmostEqual(t["consumable_g"], 3000)
        self.assertAlmostEqual(t["worn_g"], 1.5 * 453.59237, places=3)
        self.assertAlmostEqual(t["pack_g"], t["base_g"] + 3000)
        self.assertEqual(len(t["warnings"]), 1)  # the non-numeric row

    def test_csv_without_a_weight_column_is_flagged(self):
        t = gear_list.totals(csv.DictReader(io.StringIO("Item,Category,Heft,Qty\nTent,Shelter,1100,1\n")))
        self.assertEqual(t["base_g"], 0)
        self.assertIn("No 'weight' column", t["warnings"][0])

    def test_weight_header_with_a_unit(self):
        for head, cell in (("Weight (g)", "1100"), ("weight_oz", "38.8013"), ("Weight", "1,100 g"), ("Wt (lbs)", "2.425085"),
                           ("Weight", "2 lb 6.8013 oz")):
            t = gear_list.totals(csv.DictReader(io.StringIO('Item,%s\nTent,"%s"\n' % (head, cell))))
            self.assertEqual([], t["warnings"], head)
            self.assertAlmostEqual(1100, t["base_g"], delta=0.1, msg=head)

    def test_excel_on_windows_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "g.csv")
            with open(p, "wb") as f:
                f.write("Item,Weight (g)\nCaf\u00e9 press,300\n".encode("cp1252"))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(0, gear_list.main([p, "--json"]))
            self.assertEqual(300, json.loads(out.getvalue())["base_g"])

    def test_cli(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(gear_list.main([os.path.join(HERE, "fixtures", "lighterpack.csv")]), 0)
        self.assertIn("Base weight", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
