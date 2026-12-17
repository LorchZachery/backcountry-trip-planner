# Emergency plan and the leave-behind trip plan

Read this when filling in the leave-behind plan (`scripts/trip_plan.py`) or when the user asks who to call, how a satellite messenger or PLB works, or what to leave with someone at home.

## The leave-behind plan

Give it to one reliable person who is not on the trip and will be reachable until you check in. It must answer, at a glance:

- **When to call**: "If we are not back by X, call Y." This is the most important line. Pick X with the user: usually the expected return time plus a few hours of slack for slow travel, but not so late that an injured person faces an extra night. For overnight trips, give a date and time.
- **Who to call**: in the US, 911 (or the county sheriff's non-emergency line if the time has just passed and there is no sign of an emergency). Elsewhere, the local emergency number below.
- **What responders will ask**: names, ages, medical conditions and medications, experience, the route and bail-out options, the vehicle and plate and where it is parked, start and planned return times, the last check-in, what each person is wearing and what shelter they carry (colors help searchers), and the satellite messenger or tracking link.

Tell the contact: do not drive out to look yourself; call, then stay by the phone.

## Who runs search and rescue (US)

- In most US states the **county sheriff** is responsible for search and rescue and works with volunteer SAR teams. Exceptions exist (for example state troopers in Alaska, a state agency in New Hampshire, park rangers inside national parks). Calling 911 reaches the right agency either way.
- `scripts/forecast.py` prints the county for a point. Then search for "<county> sheriff non-emergency number" and take the number from the county's official site. Do not guess phone numbers.
- Text to 911 works in many but not all US areas; a text may get through when a call will not.

## Nearest hospital

Find the nearest **emergency department open 24/7** (not an urgent care clinic) to the trailhead, with its address and rough drive time. Note if a larger trauma center is further away. Verify on the hospital's own site.

## Satellite messengers, phones and beacons

- **Satellite messengers** (two-way devices from several makers) send SOS messages to a monitoring center that contacts local rescuers, and can share a live map link. They need an active subscription: check it before the trip and send a test message.
- **Satellite SOS on phones**: some recent phones can text emergency services by satellite in supported countries. Coverage and models vary: check before relying on it.
- **Personal locator beacons (PLBs)**: 406 MHz, no subscription, one-way SOS only. In the US the owner must register the beacon with NOAA (beaconregistration.noaa.gov) and keep the registration current; other countries have their own registries. Put the beacon's ID in the plan.
- Phones: carry a charged phone with offline maps and a battery pack, but plan as if there is no signal.

## Emergency numbers (verify for the destination)

| Where | Number |
|---|---|
| US, Canada, Mexico | 911 |
| European Union and many other countries | 112 |
| UK | 999 or 112 |
| Australia | 000 |
| New Zealand | 111 |
| Japan | 119 (fire and ambulance) |
| Switzerland | 112, or 1414 for Rega air rescue |

## Before you leave

- Send the plan (markdown, HTML or PDF) to the contact, plus the satellite map link.
- Confirm the contact has read the "call if not back by" line.
- Check in when you are back, every time, even if late. A forgotten check-in starts a search.
