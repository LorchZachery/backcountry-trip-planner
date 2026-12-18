# Backcountry & Hiking Trip Planner: Hiking Time Calculator, GPX Elevation Gain, Turnaround Time & Trip Plan Template

An open-source **AI agent skill** that plans hikes, backpacking trips, trail runs, snowshoe outings, ski tours, splitboard tours and climbing approaches. Give your AI assistant a GPX, KML or GeoJSON route (or just a trail name and trailhead), a date and your party, and it works out how long the trip will take, when to start, when to turn around, what the weather and avalanche forecasts say, what to check for permits and closures, what to bring, and a printable trip plan to leave with someone at home.

**[Hiking time calculator guide and FAQ on lorchlabs.com](https://lorchlabs.com/skills/backcountry-trip-planner)**

Works with **Claude Code, Claude.ai, ChatGPT, OpenAI Codex, Cursor, GitHub Copilot, Gemini CLI** and any agent that supports the open [Agent Skills](https://agentskills.io) format. The scripts are plain Python 3 with no dependencies.

**Quick install** for Claude Code, Codex, Cursor, GitHub Copilot, Gemini CLI and other agents:

```bash
npx skills add LorchZachery/backcountry-trip-planner
```

The Claude Code plugin, Claude.ai and ChatGPT steps are under [Install](#install).

## Questions it answers

- **How long does it take to hike** this trail? How long will it take to hike 10 miles with 3,000 ft of gain? (hiking time calculator and hike time estimate using Naismith's rule, Tobler's hiking function and the Munter method)
- Is there a **trail time calculator** or **backpacking time calculator** that counts pack weight, breaks and off-trail travel? What is the **hiking time formula**?
- **Naismith's rule calculator**, **Munter method calculator** and **ski tour time calculator** for ski touring and splitboarding.
- What is the **GPX elevation gain** and **elevation profile** of my route, and why does my watch say more? (GPS elevation smoothing)
- What time should I start my hike, and what is my **turnaround time**? When are sunrise, sunset and civil twilight at the trailhead?
- What is the mountain weather forecast for the trailhead and the summit? When are afternoon thunderstorms likely?
- What is the avalanche forecast for my route? (US avalanche centers via avalanche.org)
- Do I need a permit? Are there trail closures or fire restrictions? Is the road to the trailhead open?
- **What to bring hiking**: a **Ten Essentials hiking checklist** (10 essentials hiking list), backpacking gear list, avalanche gear for ski touring, water plan.
- What does my pack weigh? (base weight from a LighterPack CSV export)
- **Who should you leave a trip plan with**, and what goes in it? (**hiking trip plan template** with "if we're not back by X, call Y")

A **hiking trip planner**, **backpacking trip planner** and **backcountry trip planner** in one skill.

## What you get

1. **A trip brief** in the chat: distance, elevation gain and loss, high point, steepest legs, moving-time estimates by three methods, ETAs per waypoint, sunrise and sunset, "start no later than", a hard turnaround time, weather and alerts, avalanche danger by elevation, permits and closures to verify, a gear list, and a list of anything that could not be checked.
2. **A printable leave-behind trip plan** (Markdown and print-friendly HTML / PDF): party, vehicle and plate, trailhead, route and bail-outs, schedule, satellite messenger or PLB details, who to call and when, nearest hospital.

## Example output

From the test route in `tests/fixtures/summit.gpx` (a 10 km out-and-back with 600 m of climbing), `route_stats.py --start 06:30`:

```text
| Distance       | 10.0 km (6.2 mi)                                        |
| Elevation gain | 597 m (1,960 ft) (unsmoothed GPS: 717 m (2,354 ft))     |
| High point     | 1,600 m (5,249 ft) at km 5.0                            |

| Method                              | Moving time | With breaks |
| Naismith + Langmuir (used for ETAs) | 2:40        | 3:07        |
| Tobler hiking function              | 2:33        | 2:59        |
| Munter method                       | 4:33        | 5:19        |

| Point     | km   | Elevation          | Elapsed | ETA   |
| Trailhead | 0.0  | 1,000 m (3,281 ft) | 0:00    | 06:30 |
| Lake      | 2.5  | 1,304 m (4,278 ft) | 1:10    | 07:40 |
| Summit    | 5.0  | 1,600 m (5,249 ft) | 2:19    | 08:49 |
| Finish    | 10.0 | 1,000 m (3,281 ft) | 3:07    | 09:37 |
```

Then `sun_times.py --lat 46.0 --lon -121.5 --tz America/Los_Angeles --date 2026-07-18 --trip-hours 3.12 --return-hours 0.8 --summit-by 11:00 --to-high-point-hours 2.33`:

```text
| Civil dawn (first light)       | 04:57 |
| Sunrise                        | 05:33 |
| Sunset                         | 20:51 |
| Civil dusk (last light)        | 21:27 |
| START NO LATER THAN (estimate) | 08:40 |
| HARD TURNAROUND                | 11:00 |
```

## Install

### Claude Code, Codex, Cursor, GitHub Copilot, Gemini CLI and other agents

```bash
npx skills add LorchZachery/backcountry-trip-planner
```

This uses the open-source [`skills`](https://github.com/vercel-labs/skills) installer (needs Node.js) and asks which agents to install for.

### Claude Code plugin

```text
/plugin marketplace add LorchZachery/backcountry-trip-planner
/plugin install backcountry-trip-planner@backcountry-trip-planner
```

### Claude.ai and the Claude desktop app

1. Download `backcountry-trip-planner.zip` from this repo's [Releases](https://github.com/LorchZachery/backcountry-trip-planner/releases) page.
2. In Claude, open **Customize > Skills** (on some plans and versions this is under **Settings**), choose **Add**, then **Upload skill**, and select the zip.
3. Turn the skill on. Skills need code execution enabled; on Team and Enterprise plans an admin may need to allow uploads.

### ChatGPT

1. Download `backcountry-trip-planner.zip` from [Releases](https://github.com/LorchZachery/backcountry-trip-planner/releases).
2. In ChatGPT, open **Skills** (at the time of writing: **Plugins** in the sidebar, then the **Skills** tab), choose **Add**, then **Upload from your computer**.
3. Skills in ChatGPT are currently available on Business, Enterprise, Healthcare and Edu workspaces, and a workspace admin may need to enable skill uploads. Menu names change; check OpenAI's help center if yours differ.

### Remote MCP server: ChatGPT, Claude and other apps, nothing to install

The same scripts also run as a free remote MCP server. No account, no sign-in:

```text
https://backcountry-mcp.lorchlabs.com/mcp
```

- **ChatGPT**: open **Plugins**, choose **+**, then **Add custom MCP server**, paste the URL and pick **No authentication**.
- **Claude**: **Customize > Connectors > Add custom connector**, paste the URL, choose **No sign-in**.
- **Claude Code**: `claude mcp add --transport http backcountry-trip-planner https://backcountry-mcp.lorchlabs.com/mcp`
- **Codex**: `codex mcp add backcountry-trip-planner --url https://backcountry-mcp.lorchlabs.com/mcp`

Files are processed in memory and deleted when the tool finishes. Setup for VS Code, Cursor and other clients: [lorchlabs.com/mcp](https://lorchlabs.com/mcp).

### Manual install

Copy the `skills/backcountry-trip-planner` folder into your agent's skills folder (for example `~/.claude/skills/` for Claude Code).

## How to use it

Just ask, for example:

- "How long will this hike take? Two of us, day packs, starting around 7." (attach a GPX)
- "Plan a ski tour up Mount Example on Saturday: what time should we start and what does the avalanche forecast say?"
- "Make a trip plan I can leave with my partner for a 3-day backpacking trip in the Example Wilderness."
- "What should I bring for a winter snowshoe hike? Here's my LighterPack export."

## The scripts

All in `skills/backcountry-trip-planner/scripts/`, Python 3.9+ standard library only, each with `--help` (and `--json`, except `trip_plan.py`):

| Script | What it does |
|---|---|
| `route_stats.py` | Parses GPX, KML and GeoJSON; distance (haversine), smoothed elevation gain and loss, high point, steepest legs; time by Naismith + Langmuir, Tobler and Munter with pace, pack-weight, break and off-trail adjustments; ETAs per waypoint. Also works from plain numbers (`--distance-km --gain-m`). |
| `sun_times.py` | NOAA solar equations: civil dawn, sunrise, solar noon, sunset, civil dusk; latest start, hard turnaround and thunderstorm "summit by" time. |
| `forecast.py` | US National Weather Service (api.weather.gov): alerts, 12-hour forecast, hourly summary with thunderstorm hours, county for search and rescue. |
| `avalanche.py` | US avalanche forecast zone, danger by elevation band, avalanche problems and bottom line from avalanche.org, with expired-forecast warnings. |
| `trip_plan.py` | Renders the leave-behind trip plan to Markdown and print-friendly HTML from a JSON file; flags missing critical fields. |
| `gear_list.py` | Base, consumable, worn and skin-out weight from a gear CSV (LighterPack export compatible). |

Network scripts fail gracefully when offline or outside the US and tell the agent to check the official source in a browser instead.

Run the tests with `python3 -m unittest discover -s tests`.

## FAQ

**How long does it take to hike 10 miles?**
On flat trail, about 3 hours 15 minutes of walking by Naismith's rule (16 km at 5 km/h). Add 1 hour for every 2,000 ft (600 m) you climb, plus breaks: 10 miles with 2,000 ft of gain is about 4 h 15 min moving and close to 5 hours with stops. Give the skill your GPX and it does this leg by leg for your party.

**Who should you leave a trip plan with?**
Someone reliable at home who will actually act: a partner, family member or friend who knows the exact time to call for help and who to call (usually the county sheriff, who runs search and rescue). Not someone on the trip with you.

**How is hiking time calculated?**
Naismith's rule allows 1 hour per 5 km plus 1 hour per 600 m of ascent, with Langmuir's corrections for descents. Tobler's hiking function sets walking speed from the slope. The Munter method, popular for ski touring, counts 1 unit per km plus 1 per 100 m of vertical and divides by a rate (4 uphill, 10 downhill on skis). The skill shows all three and explains which fits your trip.

**Why is the elevation gain from my GPX higher than the trail description?**
GPS elevation is noisy, and adding up every small wiggle inflates the total. The skill ignores changes under 5 m (adjustable) and shows both numbers.

**What is a turnaround time?**
The time you head back no matter where you are, so you reach the trailhead before dark with a buffer (or get off exposed terrain before afternoon storms). The skill calculates it from sunset, your return time and a safety buffer.

**Does it work outside the US?**
Route statistics, time estimates and sunrise/sunset work anywhere. Weather and avalanche scripts use US services; elsewhere the skill points your agent to the national weather and avalanche services.

**Does it need an API key or an account?**
No. The National Weather Service and avalanche.org APIs are free and public. The skill sends a generic User-Agent and no personal data.

**What should a backcountry trip plan include?**
Who is going, the route and bail-out options, the vehicle and where it is parked, start and turnaround times, when you expect to be back, the exact time your contact should call for help and who to call, and your satellite messenger or PLB details. The included template covers all of it.

## Safety

This skill helps you plan; it does not make decisions for you and it never calls a route or conditions "safe". Every time is an estimate. Forecasts change, data can be missing or out of date, and the skill tells you when it could not check something. Always read the official weather and avalanche forecasts, check land agency pages for closures and restrictions, carry the Ten Essentials, leave a trip plan with someone, and get proper training (for example an avalanche course) for the terrain you plan to enter. Practice Leave No Trace.

## License

[MIT](LICENSE)

More free skills from Lorch Labs: [GPX file fixer (merge GPX files, FIT and KML to GPX)](https://github.com/LorchZachery/gpx-file-fixer) · [Printable topo map (GPX to PDF map)](https://github.com/LorchZachery/printable-topo-map) · [App store age verification (Texas SB 2420, California AB 1043)](https://github.com/LorchZachery/app-store-age-verification) · [App business review (legal review and launch checklist)](https://github.com/LorchZachery/app-business-review) · [Android developer verification (package name and signing key)](https://github.com/LorchZachery/android-developer-verification)

<sub>Made by Lorch Labs LLC · [lorchlabs.com](https://lorchlabs.com) · [admin@lorchlabs.com](mailto:admin@lorchlabs.com)</sub>
