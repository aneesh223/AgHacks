# BiteCount Auto: world sim plan, South Farms

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15 2026.
Automation track, Challenge 1: robot localization under sensor
degradation. Finals Sun Nov 15, 1pm CT.

One line: a 3D model of a real UIUC agriculture area where the same
navigation core runs simulated missions with degraded sensors, as
proof of concept alongside the live outdoor demo. The sim is a
visualizer for real computed results, not a physics engine and not a
measurement.

No em dashes in this file, by team rule. Labels: PROVED means
measured on cited public data, a cited paper, a supplier page, or
our own run on ground truth. COMPUTED means derived from PROVED
inputs by code in this repo. DESIGN means the team's stated operating
choice. ASSUMED means a stated assumption with a value and a reason.
SYNTHETIC means generated data, never a measurement. DEMO means demo
hotspot data, never a real measurement.

## Scope decision: no ROS, no Gazebo

The team will NOT build a ROS/Gazebo simulation. Reasons, in order:

1. Time. It is Friday 9:45pm. Finals are Sunday 1pm. About 39 hours
   remain, minus sleep, minus the Friday night checklist, minus
   rehearsals. A ROS install plus a Gazebo world plus a robot model
   plus sensor plugins would consume the whole weekend on setup and
   produce nothing demoable.
2. The stack already exists. The map3d module already renders a 3D
   world in Three.js with no build step, vendored locally, with OSM
   satellite ground, ENU coordinates, hotspot pins, and a waypoint
   contract the navigation core already reads. The sim is an
   extension of that module, not a new stack.
3. The team is two people. One ROS expert does not exist on this
   team. Two people who can ship a Three.js visualizer in an
   afternoon do.
4. The judging rubric. Technical Implementation is 25 points, and
   it rewards a working system with measured numbers, not a second
   simulator. The sim's job is 40 seconds of scale storytelling in
   a 5 minute demo where presentation is 5 points. A Gazebo build
   would be the most expensive 5 points in the competition.

What gets built instead: "South Farms Sim", a Three.js scenario
player that reuses the map3d module, the pocketnav navigation core,
and the dispatch route. Estimated build time 4 to 6 hours on
Saturday (ASSUMED estimate, one person, based on the map3d module
taking a similar shape in one session). If it is not animating a
real trajectory file by Saturday 6pm, cut it per the cut rule below.

## The place: South Farms, and the CornBox

The sim models a real place: the Crop Sciences Research and
Education Center, known as South Farms, 4202 S. First Street,
Champaign, IL 61822, about 1,600 acres of research fields south of
campus (PROVED, UIUC Crop Sciences). The South First Street
Facility sits at lat 40.05894, lon -88.233207 (PROVED, place
listing). That coordinate is the sim origin.

UIUC already runs a digital agriculture sandbox in a live corn
field at South Farms, called the CornBox (PROVED, UIUC events
listing: "The CornBox is UIUC's version of a sandbox to test
innovations for digital agriculture in a live corn field"). The sim
is the digital twin of the CornBox idea: the same field, the same
sandbox purpose, in 3D on a laptop. Name the CornBox on the slide.
It tells the judges the team did its homework on UIUC agriculture
instead of inventing a generic farm.

Scope honesty: the sim covers one 200 m by 200 m hero block
(DESIGN), not the whole 1,600 acres. The slide says so. Modeling
1,600 acres in a weekend would be a flat texture with a label, not
a simulation. One hero block with real plot geometry is the honest
unit.

## What the sim is

A scenario player, not a physics engine. It does not simulate robot
dynamics, wheel slip, sensor rendering, or plant growth. It plays
back trajectories that the real pocketnav navigation core computed
in Python, and draws them on a 3D model of the hero block. The
division of labor:

- Python does the science: the integrity layer, the fusion, the
  quarantine decisions, the arrival confirmations, the ATE numbers.
  This code already exists in `python/pocketnav/` and is
  already tested (57 tests, all passing).
- Three.js does the seeing: the ground, the plots, the robot, the
  ghost, the pins, the play controls. This is the new code, and it
  is a visualizer only.

Every number the sim shows is either COMPUTED by the Python run or
SYNTHETIC scenario data, and the screen labels which. The sim never
claims a measurement. The live cart is the measurement; the sim is
the scale story.

## What gets built

All files live in `web/map3d/sim/`, reusing the vendored Three.js
in `web/map3d/vendor/`. No new dependencies, no build step, served
by the existing app server on port 8000.

| Piece | What it is | Source of truth | Label |
|---|---|---|---|
| Ground | OSM satellite tiles of the hero block, same loader as map.html, recentered on the South Farms origin | OpenStreetMap tiles (PROVED imagery) | PROVED imagery |
| Plot grid | Rectangular plots with row lines drawn as Three.js geometry over the satellite ground, aligned to the visible field boundaries | Hand placed from the satellite image (DESIGN) | SYNTHETIC layout |
| Hotspot pins | The same pins as the map, same colors, same heights, same error rings | `web/map3d/hotspots.json` | DEMO or REAL, per the file |
| Robot | A small 3D cart model (box body, 4 wheels, a phone mast) that drives the dispatch route | Trajectory JSON from the Python run | COMPUTED |
| Ghost | A second, red, translucent cart showing the naive fusion pose on the same run, diverging when a sensor dies | Trajectory JSON from the Python run | COMPUTED |
| Health strip | A timeline bar under the scene: green while all sources are healthy, red bands where a source is quarantined, with labels | Trajectory JSON health events | COMPUTED |
| Scenario picker | Buttons: Baseline, GPS denial, VIO blackout, LiDAR dropout, Combined | One trajectory file per scenario, all from `run_nav.py` | COMPUTED |
| Time controls | Play, pause, speed 1x, 5x, 10x, scrub bar | The trajectory file | n/a |
| ATE readout | Live absolute trajectory error for both poses, plus the final table | Trajectory JSON metrics | COMPUTED |

## Data flow

1. Saturday morning, run the navigation core once per scenario:
   `python3 run_nav.py` in `python/pocketnav/`, with the
   scenario flags the module already supports (GPS denial, VIO
   blackout, LiDAR dropout, combined). The module already produces
   these runs; the sim adds an export step, not a new simulation.
2. A small exporter (new, about 80 lines, `web/map3d/sim/
   export_trajectory.py`) reads the run output and writes one
   `trajectory_<scenario>.json` per scenario into
   `web/map3d/sim/trajectories/`.
3. `sim.html` loads a trajectory file and animates it. The page
   loads `hotspots.json` for the pins, same as the map.

### Trajectory JSON schema, version 1

```json
{
  "version": 1,
  "scenario": "vio_blackout",
  "source": "pocketnav run_nav.py, KITTI sequence 00 ground truth, SYNTHETIC sensor streams",
  "origin": {"lat": 40.05894, "lon": -88.233207, "label": "South Farms hero block"},
  "frames": [
    {
      "t": 0.0,
      "true_pose": {"x": 0.0, "y": 0.0, "heading_deg": 90.0},
      "quarantine_pose": {"x": 0.0, "y": 0.0},
      "naive_pose": {"x": 0.0, "y": 0.0},
      "health": {"gps": 1.0, "vio": 1.0, "lidar": 1.0},
      "quarantined": [],
      "event": null
    }
  ],
  "metrics": {
    "ate_rmse_quarantine_m": 2.58,
    "ate_rmse_naive_m": 49.27,
    "hotspots_confirmed_quarantine": 5,
    "hotspots_confirmed_naive": 3,
    "hotspots_total": 5
  }
}
```

Rules: `frames` carry poses in ENU metres about the sim origin.
`true_pose` is the ground truth from the Python run (KITTI
odometry ground truth, MEASURED). `quarantine_pose` and
`naive_pose` are the two fusion outputs (COMPUTED). `event` holds
strings like "vio_blackout_start" so the health strip can label the
red bands. The `source` field is printed on screen, so a judge can
see exactly what the sim is showing. The metrics block carries the
numbers from the Python run, unchanged; the sim never recomputes
them and never rounds them into a better story.

Frame rate: the Python run produces poses at 10 Hz (DESIGN). A
150 second mission is 1,500 frames, about 300 KB of JSON
(COMPUTED estimate). The page loads it once and plays it back; no
streaming is needed.

## Scenarios, and the honest one

| Scenario | What dies | What the sim shows | Honest note |
|---|---|---|---|
| Baseline | Nothing | Both robots arrive, ATE near 1.2 m each (COMPUTED, KITTI seq 00) | The control. Run it first so the kills mean something |
| GPS denial | GPS for 40 s | Quarantine 1.32 m vs naive 1.41 m (COMPUTED) | Small gap; GPS denial is the weakest kill, because VIO plus LiDAR carry the pose. Say so |
| VIO blackout | Camera plus loop closures | Quarantine 2.58 m vs naive 49.27 m (COMPUTED), 5 of 5 vs 3 of 5 confirmed | The headline kill. This is the scenario the stage demo plays |
| LiDAR dropout | LiDAR | Quarantine holds on VIO plus GPS; naive drifts | The gap is smaller than the VIO kill; report the real numbers, not the dramatic ones |
| Combined | All sources dead 40 s | Both modes fail, 36 to 59 m RMSE (COMPUTED) | The honest failure. Quarantine ATE max and RPE are worse than naive here, because snapping back to truth after re-acquisition looks worse on max error than staying smoothly wrong. The sim includes this scenario and the slide says the system fails here. A demo that shows its own failure is a demo the judges trust |

The stage demo plays the VIO blackout scenario only. The other four
exist in the picker for Q and A, when a judge asks "what about GPS?"
or "what breaks it?" The combined scenario is the answer to "what
breaks it", and having it ready is worth more than hiding it.

## What is feasible by Sunday 1pm, and what is not

Feasible, Saturday, one person, 4 to 6 hours (ASSUMED):

- Sim page scaffold copied from map.html, recentered on the South
  Farms origin, with the satellite ground and the OSM fallback.
- Plot grid geometry over the hero block, hand placed from the
  satellite image, labeled SYNTHETIC layout.
- Robot and ghost models, animated from the trajectory JSON.
- Health strip timeline with quarantine bands.
- Scenario picker and time controls.
- ATE readout and final metrics table.
- Hotspot pins loaded from the live `hotspots.json`.

Not feasible, cut explicitly:

- A physics-based robot simulator with dynamics, wheel slip, or
  terrain. Not needed: the Python core already computes the
  trajectories, and the sim plays them back.
- Rendered sensor data (synthetic camera images, synthetic LiDAR
  point clouds). The degradation is applied in the Python harness,
  where it is testable, not in the renderer.
- The full 1,600 acres. One 200 m by 200 m hero block only.
- Multi-robot missions. One robot, one ghost.
- A live link from the sim to the physical cart. The sim plays
  recorded trajectories; the live cart is a separate moment in the
  script. Merging them live is a Saturday-night integration risk
  with no payoff.
- A user-editable mission planner (click to add waypoints). The
  route comes from dispatch, not from the audience.

## Demo use, 40 seconds, inside the Model block

Exact placement is in VISION.md, 1:40 to 2:20. The lines:

"We cannot drive a robot across 1,600 acres on stage, so here is
the same navigation core running a mission on a 3D model of the
real South Farms plots, with the camera killed mid-route. The red
ghost is what happens when you trust a dead sensor. The green robot
is what happens when you quarantine it. These are the same numbers
as the offline run: quarantine confirms 5 of 5 hotspots, naive
confirms 3 of 5. The sim is a visualizer for that run, not a
measurement. The live cart in a minute is the measurement."

The sim tab must be open on the laptop before the slot starts, with
the VIO blackout trajectory loaded. No loading screens during the
demo. If the tab fails, skip to the live drive and say so; the sim
is a scale story, not a load-bearing proof.

## Build steps, Saturday, in order

1. Copy `map.html`, `map.js`, `styles.css` to `sim/sim.html`,
   `sim/sim.js`, `sim/sim.css`. Recenter the origin on South
   Farms, lat 40.05894, lon -88.233207. Confirm the satellite
   ground loads for the new area. (1 hour, ASSUMED)
2. Write `export_trajectory.py`. Run `run_nav.py` once per
   scenario, export the five trajectory files, and check the JSON
   against the schema above. (1 hour, ASSUMED)
3. Add the plot grid, the robot model, and the ghost model to the
   scene. Animate from the trajectory file at 10x speed. (1.5
   hours, ASSUMED)
4. Add the health strip, the scenario picker, the time controls,
   and the ATE readout. (1 hour, ASSUMED)
5. Load the live `hotspots.json` pins into the sim scene. Confirm
   the pins sit on the plots, not in the sky. (30 min, ASSUMED)
6. Rehearse the 40 second block twice on the laptop. Confirm the
   tab loads in under 5 seconds and the animation runs without
   stutter. (30 min, ASSUMED)

## Cut rule

If the sim is not animating a real trajectory file by Saturday
6pm, cut it. The fallback is one static slide: a screenshot of the
South Farms map with pins, 15 seconds, with the line "the same
navigation core runs missions on a 3D model of the real South
Farms plots; the live cart in a minute is the measurement." The
time goes back to the live drive block. Do not burn Saturday night
on the sim; Saturday night is for rehearsal, slides, and sleep.
