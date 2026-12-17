# Time estimation: formulas and when each fits

Read this when the user asks how a hiking time is calculated, when the methods disagree, when terrain is off-trail, snowy or at altitude, or when you have no code tool and must do the math by hand.

Every result is an **estimate** for a reasonably fit party on the stated surface. Say so in the output.

## The three methods in `route_stats.py`

| Method | Formula | Best fit | Watch out |
|---|---|---|---|
| Naismith + Langmuir | 1 h per 5 km (3 mi) + 1 h per 600 m (2,000 ft) of ascent. Descent: subtract 10 min per 300 m on 5-12 degree slopes, add 10 min per 300 m on slopes steeper than 12 degrees (Langmuir). | On-trail hiking and backpacking, climbing approaches. The classic "how long will my hike take" rule. | Optimistic for slow or heavily loaded parties; ignores rough ground. |
| Tobler hiking function | speed = 6 x e^(-3.5 x \|slope + 0.05\|) km/h, slope = rise / run. About 5.0 km/h on the flat, fastest (6 km/h) on a gentle 5% downhill. Off-trail: multiply speed by 0.6. | Rolling terrain; per-leg modeling; trail runners (with a pace factor). | Very steep climbs come out slow, steep descents fast-ish; it was fitted to walking data, not running. |
| Munter method | hours = (km + vertical m / 100) / rate. Typical rates: 4 uphill (skinning, hiking, boot pack), 6 downhill on foot, 10 downhill on skis, 2 bushwhacking. | Ski touring, splitboarding, snowshoeing, mountaineering. Common in avalanche courses. | Conservative for summer trail hiking. Calibrate the rate from your own tours. |

`route_stats.py` applies each method leg by leg (200 m legs by default), so the descent corrections and Tobler's slope use the real grade of each leg, not the trip average.

### Worked examples (match the unit tests)

- 10 km with 600 m gain and the same 600 m back down at about 7 degrees: Naismith = 2 h + 1 h - 20 min = **2 h 40 min** moving.
- Ski tour, 4 km and 1,000 m up, 4 km and 1,000 m down: Munter = (4 + 10) / 4 + (4 + 10) / 10 = 3.5 + 1.4 = **4 h 54 min** moving.

## Adjustments

All are multipliers on moving time; the script prints which ones it used.

- **Pace factor** (`--pace-factor`): the best adjustment there is. Calibrate it: actual moving time on a recent similar trip divided by what the model predicts for that trip. Use the slowest member of the party.
- **Pack weight** (`--pack-kg`): rule of thumb, not a published model: about 1% slower per kg above a 10 kg load (20 kg pack = 10% slower). Replace with a calibrated pace factor when you have one.
- **Breaks** (`--break-min-per-hour`, default 10): rest, food, photos, route-finding. Large groups and families take more.
- **Off-trail** (`--off-trail`): divides time by 0.6, Tobler's off-path factor. Talus, brush and route-finding can be much slower.
- Not modeled, say them out loud when they apply:
  - **Snow**: breaking trail can double times; firm snow or a skin track can be fast.
  - **Altitude**: above about 3,000 m (10,000 ft) most people slow down noticeably, more if not acclimatized.
  - **Heat, darkness, fatigue on day 2+, river crossings, scrambling** (class 3+ is often 150-300 m of vertical per hour).

Other rules people may ask about (not implemented, compute by hand if asked):

- **Tranter's corrections**: a table that adjusts Naismith for fitness and for long days.
- **DIN 33466** (German-speaking Alps): 4 km/h on the flat, 300 m/h up, 500 m/h down; total = the larger of the horizontal and vertical times plus half the smaller.

## Elevation data quality

- GPS-recorded tracks have noisy elevation: summing every wiggle inflates gain by 10-50%. `route_stats.py` ignores changes smaller than `--threshold-m` (default 5 m) using a hysteresis filter, and also prints the unsmoothed total so the difference is visible.
- The filter can undercount each real peak or dip by up to the threshold. For drawn routes (from a mapping app using a terrain model) a threshold of 2-3 m is fine; for a phone's GPS track 5-10 m is better.
- If the gain differs from the published trail figure by more than about 15%, say so and prefer the official or terrain-model figure (pass it as `--gain-m` with no file, or quote both).
- KML exported with "clamp to ground" stores 0 m everywhere, and GPX or GeoJSON converted from it keeps those zeros: the script treats 0 m at every point as no elevation.
- Steepest legs are averaged over each 200 m leg. Short steps and slope angles for avalanche terrain are steeper than that: never use these grades to judge avalanche terrain.

## Turning time into a schedule

1. `route_stats.py` gives elapsed time with breaks, time to the high point, and the return time: from the turnaround spot (the point farthest from the trailhead) to the finish. On a canyon hike that is the climb out.
2. `sun_times.py --trip-hours <elapsed with breaks> --return-hours <return time>` gives the latest start and a hard turnaround (sunset minus a buffer minus the return time).
3. Summer mountains with any thunderstorm chance: add `--summit-by 11:00` (or 12:00) and `--to-high-point-hours`; the turnaround becomes the earlier of the two.
4. Re-run `route_stats.py --start HH:MM` for ETAs at each waypoint.

For a loop or traverse, the "turnaround" is the latest time to leave the last bail-out point; say which point that is.
