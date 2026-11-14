# BiteCount Auto: the story

Challenge 1, Automation track. Precision and Digital Agriculture Hackathon, UIUC, Nov 13-15 2026.

## The one-liner

Farmers spray entire fields because they cannot hear where the pests are. Our robot listens, and sprays only the spot.

## The pitch (60 seconds)

Farmers blanket spray because they cannot see the pest. They spray the whole field on a calendar schedule, which wastes product, breeds pesticide resistance, and runs off into soil and water. The pest was only ever in one corner.

Pests make sound. A flying insect hums at its own frequency. A grub chewing in grain clicks. Every phone already has the microphones, the LiDAR, and the compute to hear it.

So we built a robot that listens. Three phones, one machine. One phone hears the pests and names the species from the wingbeat. One maps the field in 3D with LiDAR and pins every hotspot on the map. One navigates, and when the GPS dies it steers by the sun and its own motion sensors. The robot drives to each hotspot and sprays only that spot. If a person walks in, the spray cuts instantly. When the job is done, the farmer orders the exact treatment in one tap, sized to the spots that need it.

The whole loop works, live, on hardware the farmer already owns.

## Why this helps farmers (the numbers)

- Corn rootworm costs about $2B a year in lost yield plus about $1B a year in control (Tabashnik and Carriere, PNAS 2025). One pest, one crop, three billion dollars.
- Pests eat 15 to 30 percent of potential yield in protected vegetable production (Horticulturae 2026).
- Scouting based IPM already saves $95 an acre and cuts sprays 25 to 40 percent, and that is humans walking rows checking sticky traps. We automate the scouting, so the savings scale to every acre.
- Blanket spraying is the most expensive way to miss. Targeted spraying spends product only where the pest is.

## How it works (the loop)

1. LISTEN. The phone hears pests: wingbeat ID for flying insects, impulse counting for feeding in grain, a $3 contact sensor clipped to the stem for root feeders.
2. MAP. Every listening session is pinned on a 3D map of the real field, colored by activity level.
3. DRIVE. The robot navigates to each hotspot. When GPS, camera, or LiDAR degrades, the integrity layer quarantines the dead sensor and keeps going on the rest. We prove it live by killing each sensor mid-route.
4. SPRAY ONLY THE SPOT. Treatment goes to the hotspot circle and nowhere else.
5. NEVER SPRAY A PERSON. The safety layer tracks people in 3D and cuts the spray the moment someone enters the zone.
6. ORDER IN ONE TAP. The treatment card shows the real product, the real supplier, the real price, and the exact quantity for the spots that need it.

## Why it wins

- Only entry in the room listening to anything. Everyone else is looking. We are listening, looking, and mapping at once.
- The kill tests are live, not a video. Judges watch us break the robot's senses and watch it keep going.
- The whole loop works end to end, not a slide deck. Map to dispatch to robot to spray to safety stop to order, 28 of 28 integration checks passing.
- Zero new hardware for the farmer. The phones are already in their pockets.
- Built on real UIUC ag research: Chowdhary's FRESH group solved under-canopy navigation without GPS (CropFollow++, RSS 2024). We solve the next failure mode, what the robot does when a sensor dies mid-row, and give it somewhere worth going, pest hotspots it heard. TerraSentia proved a small cheap under-canopy robot works at industrial scale (198,249 maize plots, 142 fields).

## What we never claim

- Never species ID from a crunching sound. Activity yes, species no.
- Never hearing through soil. The stem sensor hears vibration traveling up the plant.
- Never safety certification, ISO compliance, or collision prevention. We show a working interlock, not a certified system.
- Never that ARKit is our SLAM system. It is one sensor input to our own integrity layer.
- Never that phone accuracy transfers to a farm robot. The phone is the proof of concept; the integrity layer is the product.
