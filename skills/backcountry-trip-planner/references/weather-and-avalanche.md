# Weather and avalanche forecasts

Read this when checking conditions, when a script could not reach its source, for trips outside the US, or when the user asks what a forecast means. Report what the official forecast says, with the source and the time you checked it. Do not upgrade or downgrade it with your own judgment, and never describe conditions as "safe".

## US weather: National Weather Service

`scripts/forecast.py --lat --lon [--date]` calls `api.weather.gov` (free, no key):

1. `/points/{lat},{lon}` gives the forecast office, grid cell, time zone and county.
2. `/gridpoints/{office}/{x},{y}/forecast` gives 12-hour periods; `/forecast/hourly` gives about 7 days of hours.
3. `/alerts/active?point={lat},{lon}` gives watches, warnings and advisories.

Tips:

- Run it for the **high point** as well as the trailhead when they differ by more than about 500 m (1,500 ft). The script prints the grid cell's elevation; the forecast is for that elevation.
- Temperature drops roughly 6.5 C per 1,000 m (about 3.5 F per 1,000 ft) of extra height. Ridges and summits are windier than the grid suggests.
- The human-readable page is `https://forecast.weather.gov/MapClick.php?lat=..&lon=..`. Its "Area Forecast Discussion" explains forecaster confidence; quote it when the forecast is uncertain.
- Forecasts more than 3 days out are low confidence. Tell the user to re-check the day before and the morning of.
- If the script exits 2 (offline sandbox, API down), browse the page above and say the script did not run.

### Thunderstorms

- In many ranges (US Rockies, Sierra, Cascades east side, Alps) summer storms build from late morning and peak in the afternoon. The usual plan: start early and be off summits and exposed ridges by late morning or noon.
- `forecast.py` lists the hours with thunder in the hourly forecast, and warns when the hourly data stops partway through the trip date (those hours are not checked, not storm-free). If any thunder appears on the trip date, use `sun_times.py --summit-by 11:00` (or the hour before the first thunder hour).
- If storms arrive anyway: get off ridges and summits, away from lone trees and open water, spread the group out. Lightning can strike well before the rain.

### Wind, cold and heat

- Gusts above about 40-50 km/h (25-30 mph) make exposed ridges hard work; above about 80 km/h (50 mph) walking becomes difficult.
- The NWS detailed text lists wind chill and gusts; quote them.
- Heat: plan water by the hour (see `gear.md`) and start early.

## Outside the US

`forecast.py` only covers US points. Browse the national service and, where offered, its mountain forecast:

| Country | Weather | Avalanche |
|---|---|---|
| Canada | weather.gc.ca | avalanche.ca (Avalanche Canada); Parks Canada for national parks |
| UK | metoffice.gov.uk (mountain forecasts), mwis.org.uk | sais.gov.uk (Scotland) |
| Ireland | met.ie | - |
| France | meteofrance.com (montagne) | meteofrance.com avalanche bulletins (BERA) |
| Switzerland | meteoswiss.admin.ch | slf.ch |
| Austria / Italy / Germany | geosphere.at, meteoam.it, dwd.de | all European services are linked from avalanches.org (EAWS) |
| Spain | aemet.es | via avalanches.org |
| Norway | yr.no | varsom.no |
| New Zealand | metservice.com (mountain forecasts) | avalanche.net.nz |
| Australia | bom.gov.au | - |
| Japan | jma.go.jp | - |

Model sites (for example mountain-forecast.com) are useful extra context but are raw model output, not a forecaster's product. Say which you used.

## US avalanche forecasts: avalanche.org

`scripts/avalanche.py --lat --lon` uses the public avalanche.org API that powers its map:

- `https://api.avalanche.org/v2/public/products/map-layer` returns every US forecast zone as GeoJSON with the zone's overall (highest) danger, travel advice, valid times (UTC) and a link to the full forecast.
- `https://api.avalanche.org/v2/public/product?type=forecast&center_id={CENTER}&zone_id={ID}` returns the zone's forecast: danger by elevation band (today and often tomorrow), avalanche problems, and the bottom line. Some centers publish ratings only on their own site; then the script shows the map-layer rating and the link, and warns that the detailed forecast was not loaded.

Run it at the route's high point and, if the route crosses zones, at other key points. Always open the full forecast link.

### Reading the forecast (say it in the center's words)

- **Danger scale** (North American Public Avalanche Danger Scale): 1 Low, 2 Moderate, 3 Considerable, 4 High, 5 Extreme. It is rated separately above treeline, near treeline and below treeline.
- **Avalanche problems**: wind slab, storm slab, persistent slab, deep persistent slab, loose dry, loose wet, wet slab, cornice, glide. Each has a likelihood, a size and the aspects and elevations where it is expected. Compare those aspects and elevations with the route.
- **No rating, off season, or outside any zone does not mean low danger.** Spring snowfields and early-season snow still avalanche.
- The script flags expired forecasts. Forecasts are usually issued each morning or the evening before: re-check before leaving.

### What the plan should say

- The zone, the rating by elevation band, the problems, the valid time, and the link.
- If the route enters avalanche terrain (slopes of about 30 degrees and steeper, and the runouts below them): everyone carries a transceiver, shovel and probe and knows how to use them. Recommend a recognized avalanche course (for example AIARE in the US or Avalanche Canada's AST) if the user has none.
- Terrain choices are the user's decision based on training. Do not tell them a slope or route is fine. You can point out what the forecast says about the aspects and elevations the route crosses.
- `route_stats.py` grades are averaged over 200 m legs and cannot identify avalanche terrain. Point the user to slope-angle shading in a mapping app and, in Canada, ATES terrain ratings.
