#!/usr/bin/env python3
"""Pack weight totals from a gear CSV (LighterPack export compatible).

Columns (case-insensitive; LighterPack's export already has them):
  Item Name, Category, qty, weight, unit, worn, consumable
unit: g, kg, oz, lb (or gram/kilogram/ounce/pound). A "Weight (oz)" header or "14 oz" in the cell works too. worn/consumable: any
non-empty value other than no/false/0 counts as yes.

Base weight = everything carried that is not worn and not consumable.
Python 3 standard library only.

Example:
  python3 gear_list.py my-pack.csv
"""
import argparse
import csv
import io
import json
import re
import sys

GRAMS = {"g": 1.0, "gram": 1.0, "grams": 1.0, "kg": 1000.0, "kilogram": 1000.0, "kilograms": 1000.0,
         "oz": 28.349523125, "ounce": 28.349523125, "ounces": 28.349523125,
         "lb": 453.59237, "lbs": 453.59237, "pound": 453.59237, "pounds": 453.59237}


def _yes(v):
    return (v or "").strip().lower() not in ("", "no", "false", "0", "n")


def _weight(v):
    """'1,020 g' -> (1020.0, 'g'); '14.5' -> (14.5, ''); '2 lb 3 oz' -> (992.2, 'g'). Raises ValueError."""
    parts = re.findall(r"([\d.,]+)\s*([a-z]*)\.?", v.lower()) if v else []
    if not v:
        return 0.0, ""
    if not parts or re.sub(r"([\d.,]+)\s*([a-z]*)\.?", "", v.lower()).strip():
        raise ValueError(v)
    nums = []
    for n, u in parts:
        n = re.sub(r",(?=\d{3}(\D|$))", "", n).replace(",", ".")  # 1,020 = thousands; 14,5 = decimal comma
        nums.append((float(n), u))
    if len(nums) == 1:
        return nums[0]
    if any(u not in GRAMS for _, u in nums):
        raise ValueError(v)
    return sum(n * GRAMS[u] for n, u in nums), "g"


def totals(rows):
    out = {"base_g": 0.0, "consumable_g": 0.0, "worn_g": 0.0, "categories": {}, "warnings": []}
    for n, row in enumerate(rows, start=2):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if not isinstance(v, list)}
        for k in list(r):  # "Weight (oz)", "Weight_g", "weight in grams"
            m = re.fullmatch(r"(?:item |unit )?(?:weight|wt)\.?[\s_]*(?:in )?\(?([a-z]+)\)?", k)
            if m and m.group(1) in GRAMS and "weight" not in r:
                r["weight"] = r[k]
                r["unit"] = r.get("unit") or m.group(1)
        if "weight" not in r:
            out["warnings"].append("No 'weight' column, so nothing was added up (columns found: %s). Use the columns "
                                   "Item Name, weight, unit (LighterPack export style)." % ", ".join(r))
            break
        name = r.get("item name") or r.get("name") or r.get("item") or "line %d" % n
        try:
            qty = float(r.get("qty") or r.get("quantity") or 1)
            weight, own_unit = _weight(r.get("weight"))
        except ValueError:
            out["warnings"].append("Skipped %s: weight or qty is not a number." % name)
            continue
        unit = own_unit or (r.get("unit") or "g").lower().rstrip(".")
        if unit not in GRAMS:
            out["warnings"].append("Skipped %s: unknown unit %r." % (name, unit))
            continue
        grams = weight * qty * GRAMS[unit]
        kind = "worn_g" if _yes(r.get("worn")) else "consumable_g" if _yes(r.get("consumable")) else "base_g"
        out[kind] += grams
        cat = r.get("category") or "Uncategorized"
        out["categories"][cat] = out["categories"].get(cat, 0.0) + grams
    out["pack_g"] = out["base_g"] + out["consumable_g"]
    out["skin_out_g"] = out["pack_g"] + out["worn_g"]
    return out


def fmt(g):
    return "%.2f kg (%.2f lb)" % (g / 1000, g / 453.59237)


def to_markdown(t):
    out = ["# Pack weight", "", "| | |", "|---|---|",
           "| Base weight (carried, not worn, not consumable) | %s |" % fmt(t["base_g"]),
           "| Consumables (food, water, fuel) | %s |" % fmt(t["consumable_g"]),
           "| **Pack weight (base + consumables)** | **%s** |" % fmt(t["pack_g"]),
           "| Worn | %s |" % fmt(t["worn_g"]),
           "| Skin-out (everything) | %s |" % fmt(t["skin_out_g"]), "", "## By category", "",
           "| Category | Weight |", "|---|---|"]
    out += ["| %s | %s |" % (c, fmt(g)) for c, g in sorted(t["categories"].items(), key=lambda x: -x[1])]
    out += [""] + ["> **Warning:** %s" % w for w in t["warnings"]]
    out.append("\nUse the pack weight with route_stats.py --pack-kg.")
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv", help="gear CSV file")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        with open(a.csv, "rb") as fh:
            raw = fh.read()
        try:
            text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
        except UnicodeDecodeError:  # saved by Excel on Windows
            text = raw.decode("cp1252", "replace")
        t = totals(csv.DictReader(io.StringIO(text, newline="")))
    except (OSError, csv.Error) as exc:
        print("gear_list: %s" % exc, file=sys.stderr)
        return 1
    print(json.dumps(t, indent=2) if a.json else to_markdown(t))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
