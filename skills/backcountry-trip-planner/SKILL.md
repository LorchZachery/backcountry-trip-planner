---
name: backcountry-trip-planner
description: "Hiking time calculator and backcountry trip planner with tested scripts. Use it instead of answering from memory, even for a quick question: how long does it take to hike 10 miles with 2500 ft of gain, a Naismith's rule, Tobler or Munter method calculator, a ski tour time calculator, what time to start a hike or turn around before sunset, or what to bring hiking and a Ten Essentials checklist. The scripts give a time range for the party's pace from the real distance and gain, and a gear list fitted to the activity, season and forecast. It also plans hikes, backpacking, trail runs, snowshoe trips, ski tours and climbing approaches from a GPX/KML/GeoJSON route or a described trail: GPX elevation gain and elevation profile, sunrise, sunset and daylight, mountain weather and avalanche forecasts, permits, closures and fire restrictions, pack weight from a LighterPack CSV, and a trip plan template to leave with someone (emergency contact, when to call SAR). Never calls a route or conditions safe."
license: MIT
compatibility: Python 3.9+ standard library for the scripts. Network access is optional (api.weather.gov, api.avalanche.org); without it, browse the official sources.
metadata:
  author: Lorch Labs LLC
  version: "1.0.3"
---

# Backcountry Trip Planner

Turn a route, a date, a party and an activity into:

1. a **trip brief** in the chat: distance, gain, time estimates, start time, hard turnaround, weather, avalanche, permits and closures, gear, and what was not checked;
2. a **printable leave-behind plan** for an emergency contact ("if we're not back by X, call Y").

This skill supports planning. It is not a substitute for training, experience, current local information or judgment in the field.

## Ground rules (always)

- **Never call a route, slope, plan or conditions "safe"** (or "fine", "no problem"). Say what the official forecast says, what the estimate is, and what the risks are. The decision belongs to the party.
- **Label every number**: "estimate (Naismith)", "NWS forecast, checked 2026-07-16 19:30", "from the GPX file", "published trail figure".
- **Say missing or stale data out loud.** If a script failed, a source did not load, or a forecast is old or more than 3 days out, put it under "Not checked". Never fill a gap silently or from memory.
- **Official sources first** (NWS, avalanche centers, land agencies). Link them. Do not invent phone numbers, permit rules, closures or fire restrictions.
- Keep the party's personal details out of web searches and URLs.

## Running the scripts

Scripts live in `scripts/` next to this file and need only Python 3 (standard library). Paths in this file are relative to this skill's folder (the folder containing this SKILL.md): run from there, or use the full path, for example `python3 scripts/route_stats.py route.gpx`. Every script has `--help` and prints markdown by default; all except `trip_plan.py` print JSON with `--json`. On Windows, use `py` (or `python`) if `python3` isn't found.

- Network scripts (`forecast.py`, `avalanche.py`) exit with code 2 and a message when offline, outside the US, or outside any forecast zone. Then browse the official source yourself and say the script did not run.
- No code tool available? Do the math by hand with `references/time-estimation.md` and say so.

## Workflow

### 1. Gather the basics

Ask once, briefly, only for what is missing:

- **Route**: a GPX/KML/GeoJSON file, or a trail name and trailhead, objective and route variant.
- **Date(s)** and whether it is a day trip or overnight.
- **Activity**: hike, backpack, trail-run, snowshoe, ski-tour, splitboard, climb-approach.
- **Party**: number of people, the slowest member's usual pace (or a recent trip to calibrate from), experience, pack weight.
- **Emergency contact**: the user fills this in; you only need to know there is one.

Defaults when the user does not know: pace factor 1.0, breaks 10 min per hour, 60 min daylight buffer. State the defaults you used.

**Described route, no file**: research the trailhead coordinates, distance, gain and high point from the land agency or another reliable source, cite them, and flag disagreements between sources. Use `--distance-km` and `--gain-m` (add `--loss-m` for one-way routes).

### 2. Distance, gain and time

```bash
python3 scripts/route_stats.py route.gpx --activity hike --pack-kg 9 --start 06:30
python3 scripts/route_stats.py --distance-km 14 --gain-m 1100 --activity backpack --pack-kg 16
```

It prints distance, smoothed and raw gain/loss, high point, steepest legs, moving time by Naismith + Langmuir, Tobler and Munter, time with breaks, time to the high point, the return time from the turnaround spot (the point farthest from the trailhead), and ETAs per waypoint. It also prints the `sun_times.py` command to run next.

- Lead with the method that fits the activity (Naismith for hiking and backpacking, Tobler with a pace factor for trail running, Munter for ski touring, splitboarding and snowshoeing) and show the others as a range.
- If the script says the track jumps several km between two points, the file holds more than one line (alternates, bail-outs, other days): ask which line is the plan before trusting distance and times.
- If the file has no elevation (or 0 m everywhere), the script says so loudly and its times are a floor. Look up the published gain and re-run with `--gain-m`, or ask for a file with elevation.
- If smoothed gain is far from the published figure, say so (see `references/time-estimation.md`).
- Snow, altitude, off-trail travel, heat and big groups are not modeled: mention them when they apply.

Read `references/time-estimation.md` when the user asks how the methods work, the methods disagree a lot, the route is off-trail or snowy, or you are doing the math by hand.

### 3. Daylight, start time and turnaround

```bash
python3 scripts/sun_times.py --lat 46.786 --lon -121.735 --date 2026-07-18 --tz America/Los_Angeles \
  --trip-hours 6.5 --return-hours 2.4 --summit-by 11:00 --to-high-point-hours 4.1
```

Use the trailhead coordinates and the elapsed hours (breaks included) from step 2. It returns civil dawn, sunrise, sunset and civil dusk, "start no later than", a **hard turnaround** (sunset minus buffer minus the return time, or the summit-by time if earlier) and warnings such as "not enough daylight".

- Get the IANA time zone from the "Time zone" in `forecast.py` output (US) or from the location; use `--utc-offset` if the zone database is missing.
- Summer mountains: if the forecast shows any thunder, add `--summit-by` (usually 11:00-12:00, or before the first thunder hour).
- Multi-day trips: run it for each day with that day's leg.
- Then re-run `route_stats.py --start HH:MM` so the ETAs match the chosen start.

### 4. Conditions

**Weather (US):**

```bash
python3 scripts/forecast.py --lat 46.786 --lon -121.735 --date 2026-07-18
```

It returns active alerts, the 12-hour forecast, an hourly summary for the date (temperature, wind, precipitation chance, thunder hours; it warns when the hourly data stops partway through the day), the time zone, the forecast grid's elevation and the county. Run it for the high point too when it is much higher than the trailhead. Outside the US, browse the national weather service.

**Avalanche** (any trip on or below snow-covered slopes, usually November to June in the northern hemisphere):

```bash
python3 scripts/avalanche.py --lat 46.852 --lon -121.760
```

It returns the US forecast zone, overall danger, danger by elevation band, avalanche problems, the bottom line, the valid time and the link. Report it in the center's words. Flag "no rating", off-season or expired forecasts as unknown danger, not low danger. Recommend the full forecast, rescue gear and training. Outside the US, browse the regional service.

Read `references/weather-and-avalanche.md` for non-US sources, thunderstorm timing, and how to read a forecast.

**Permits, closures, fire restrictions, roads, snow and water:** browse the official pages and report each item with its source and check date, or "not verified". Read `references/permits-and-closures.md` for the checklist and where to look.

### 5. Gear

Build a list tailored to the activity, season, forecast and trip length from `references/gear.md`: the Ten Essentials first, then additions (avalanche rescue gear for ski touring, bear canister where required, and so on), plus a water plan with sources.

If the user has a gear spreadsheet or LighterPack export:

```bash
python3 scripts/gear_list.py my-pack.csv
```

Feed the pack weight back into step 2 with `--pack-kg`.

### 6. Trip brief (in the chat)

Use this shape and keep it scannable:

```markdown
## Trip brief: <route> on <date>
**Bottom line:** <estimated time; start no later than; hard turnaround; the 1-3 biggest concerns>

### Route (<source: file / researched, with links>)
Distance, gain/loss, high point, steepest legs.

### Time estimates (estimates, not promises)
Table of methods, chosen method, adjustments used, ETAs per waypoint.

### Daylight and schedule
Civil dawn, sunrise, sunset, civil dusk; start no later than; HARD TURNAROUND; back at the car by.

### Weather (<source>, checked <date time>)
Alerts, trip-day summary, thunder hours, wind, temperature at the high point.

### Avalanche (<center, zone>, valid until <time>)    [winter or snow only]

### Permits, closures, fire restrictions, access (each with source and date, or "not verified")

### Gear and water

### Leave No Trace (3-5 points for this trip)

### Not checked / assumptions
```

### 7. Leave-behind plan

1. Copy `assets/example-plan.json`, fill it with this trip's details, and leave fields the user has not given empty (they become **MISSING**, which is the point).
2. Look up the county sheriff's non-emergency number (county from `forecast.py`) and the nearest 24/7 emergency department on official sites. Never guess a number.
3. Suggest a "call if not back by" time with the user (expected return plus a few hours of slack, set before an injured person would face an extra night).
4. Render it:

```bash
python3 scripts/trip_plan.py plan.json --md trip-plan.md --html trip-plan.html
```

The HTML prints cleanly to paper or PDF. `python3 scripts/trip_plan.py --blank` (or `assets/trip-plan-template.md`) gives an empty form to fill by hand. Tell the user to send it to their contact before leaving and to check in when back.

Read `references/emergency.md` for who runs search and rescue, satellite messengers and PLBs, and emergency numbers outside the US.

Close every plan with a short, trip-specific Leave No Trace section from `references/leave-no-trace.md`.

## Reference files

| File | Read when |
|---|---|
| `references/time-estimation.md` | Explaining or hand-computing times; methods disagree; snow, altitude, off-trail; elevation data looks wrong |
| `references/weather-and-avalanche.md` | Checking weather or avalanche conditions, especially outside the US or when a script failed |
| `references/permits-and-closures.md` | Writing the permits, closures, fire restriction and access section |
| `references/gear.md` | Building the gear list, water plan, or reading a gear CSV |
| `references/emergency.md` | Filling in the leave-behind plan; who to call; satellite messengers and PLBs |
| `references/leave-no-trace.md` | Writing the Leave No Trace section |
| `assets/example-plan.json` | Starting point for `trip_plan.py` input |
| `assets/trip-plan-template.md` | Blank fill-in-by-hand trip plan |

## Edge cases

- **Out-and-back**: the return time is the time from the turnaround spot to the finish. The script takes the point farthest from the trailhead: the summit on most hikes, the bottom on a canyon hike (where the return is the climb out). With `--distance-km` and `--gain-m` the model climbs first; for a route that goes down first, use the time to the high point as `--return-hours`. If the file stops at the summit (the script warns), the descent is missing: re-run with `--distance-km` and `--gain-m` for the round trip, or estimate the descent separately.
- **Loop or traverse**: there is no simple turnaround; give the latest time to leave the last bail-out point and name that point. On a loop the script's return time is from the point farthest from the trailhead; on a one-way route it gives none.
- **Point-to-point**: use `--loss-m`, and put both trailheads and the shuttle plan in the leave-behind plan.
- **Waypoints**: ETAs use waypoints within 500 m of the track. On an out-and-back, a waypoint is matched to the first time the track passes it.
- **Non-US trips**: route, time and daylight work anywhere; weather, avalanche and emergency numbers come from local sources.
- **Units**: scripts show metric and imperial; answer in the user's units.
