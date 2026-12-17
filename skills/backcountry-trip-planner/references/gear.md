# Gear checklists

Read this when building the gear list. Tailor it to the activity, season, forecast, trip length and party; do not paste the whole file. Quantities below are rules of thumb: label them that way.

## The Ten Essentials (systems approach)

Carry these on every trip, including short day hikes:

1. **Navigation**: map, compass, and a phone or GPS with the route and offline maps; spare battery.
2. **Headlamp**: plus spare batteries, even on a planned daylight trip.
3. **Sun protection**: sunglasses, sunscreen, lip balm, sun-protective clothing and hat.
4. **First aid**: kit sized to the party and trip, personal medications, blister care.
5. **Knife and repair kit**: tape, cord, and repair items for key gear.
6. **Fire**: lighter or waterproof matches and a fire starter (follow fire restrictions).
7. **Emergency shelter**: bivy sack or space blanket, even on day trips.
8. **Extra food**: beyond what you plan to eat.
9. **Extra water**: and a way to treat more (filter, chemical, or boiling).
10. **Extra clothes**: insulation and a rain shell for an unplanned night or a storm.

## Add by activity

- **Day hike**: the Ten Essentials, trail shoes or boots, layers, trekking poles if wanted, toilet kit (trowel or waste bag).
- **Backpacking**: shelter, sleep system (bag rated for the forecast low, pad), stove and fuel, cook kit, food storage (bear canister where required, otherwise bear bag or locker), water treatment, camp shoes optional, toilet kit, permit printout if required.
- **Trail run**: a vest with water and food, wind or rain shell, emergency blanket, headlamp, phone with offline map, small first-aid kit. Runners still need a minimal version of the essentials; a turned ankle turns a run into a slow walk out.
- **Snowshoe or winter hike**: insulated jacket, warm hat and spare gloves, goggles, insulated water bottle or thermos, traction (microspikes or crampons as the terrain needs), snowshoes, poles with snow baskets. Shorter daylight: headlamp is not optional.
- **Ski touring or splitboarding**: avalanche transceiver (worn, fresh batteries, checked at the trailhead), shovel, probe, skins, ski crampons for firm snow, repair kit and spare parts, helmet, goggles, extra warm layer, first aid suited to winter injuries. An avalanche airbag is optional extra protection, not a substitute. The whole party carries the rescue kit and is trained to use it.
- **Climbing approach**: helmet, harness, the rack and rope the route needs, approach shoes, topo of the route and descent, headlamp for the descent.

## Add by season and forecast

- **Hot weather**: more water, electrolytes, sun hat, earlier start, shade breaks.
- **Rain**: rain shell and pack cover or liner, dry bags for the sleeping bag and phone.
- **Cold or shoulder season**: warmer layers, gloves and hat, traction for icy patches.
- **Bugs**: head net and repellent.
- **Thunderstorms forecast**: no special gear; the plan is an early start and an early turnaround.

## Water plan

- Rule of thumb: about 0.5 L per hour of moderate activity in mild temperatures, up to about 1 L per hour in heat or on long climbs. Adjust for the person and conditions.
- List the water sources along the route and whether they are reliable for the season (recent trip reports, land agency pages). Late summer streams dry up.
- Treat all backcountry water (filter, chemical treatment or boiling).
- Winter: carry insulated bottles upside down so the cap does not freeze, or a thermos.

## Food

- Rule of thumb: about 200-300 kcal per hour on a day hike; about 2,500-4,500 kcal per day backpacking depending on effort and cold. Carry an extra meal or day of food beyond the plan.

## Pack weight from a CSV

`scripts/gear_list.py my-pack.csv` totals base weight (carried, not worn, not consumable), consumables (food, water, fuel), worn weight and skin-out weight, and breaks them down by category.

- LighterPack users: use LighterPack's CSV export; the columns (`Item Name, Category, desc, qty, weight, unit, url, price, worn, consumable`) are read as-is.
- Any other spreadsheet works if it has columns named `Item Name`, `weight` and `unit` (a header like `Weight (g)` is not read: rename it to `weight` and put `g` in a `unit` column); add `qty`, `category`, `worn` and `consumable` if you have them. The script warns when there is no `weight` column.
- Feed the pack weight back into `route_stats.py --pack-kg`.
