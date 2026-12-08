# CSUF Smart Parking

CPSC 481 · Artificial Intelligence

Choose your campus entrance and destination building. The app evaluates four garages, ranks up to three, and draws the recommended drive and walk separately on a Leaflet map. The occupancy, congestion, and travel times are classroom estimates.

## Run locally

Use Python 3.10 or newer. Unzip the archive and open a terminal in the folder containing `app.py`.

```sh
pip install -r requirements.txt
python app.py
```

With Flask running, open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser. Flask renders the page from `templates/index.html` and serves the map assets from `static/`. You can optionally create a virtual environment first with `python -m venv .venv`. Run `source .venv/bin/activate` on macOS or Linux, or `.venv\Scripts\Activate.ps1` in Windows PowerShell. On macOS, use `python3` if your installation provides that command. The geographic basemap, Leaflet, and Chart.js are bundled. The browser needs no external connection after Python dependencies are installed.

## Deploy online with Render

Connect this GitHub repository to Render and deploy the `update/parking-2-layout` branch. The included `render.yaml` configures a free web service, installs dependencies, and starts Flask with Gunicorn. Render provides the public URL after deployment finishes. Free services may sleep while idle and take a short time to start when opened.

## Classroom demo

1. Choose **State College Boulevard entrance**, **Titan Student Union**, and **Midday**. Leave all three weights at 1 and click **Find Parking**. State College ranks first.
2. Click **Sudden Midday Rush** under Campus events. The simulated rush fills State College and Nutwood, and the recommendation changes to Eastside North. Click a garage on the map to see its occupancy, or use **Show graph** to see the underlying connections.
3. Open **Search visualization**. Use **Next step** or **Play** to compare both searches on the current driving leg. Switch to **Walking** to replay the pedestrian leg. Purple marks the frontier, yellow marks the current node, and the final path is drawn after the goal is reached. The tables show the current and frontier nodes with their scores and list the expanded nodes in order.
4. Open **Performance comparison**. Check the median times, expansions, and equal optimal scores. Download **results.csv** for the experiment across all six fixed scenarios.

To show a road detour, return to **Parking navigation**, use **Reset Conditions**, and set the destination to **Engineering and Computer Science**. Submit the trip, then close **Folino Drive south approach**. With the default weights, Eastside North remains the best option and the driving route switches to the northern perimeter.

To adjust a garage manually, change its occupied percentage and leave the input or press Tab. A value of 100 marks the garage full. Closed garages stay closed until reset. Events apply in click order. Changing the time period or clicking **Reset Conditions** loads that period’s baseline and clears event and occupancy overrides.

## Graph and route scoring

The graph has 14 physical nodes. It includes two entrances, four parking structures, five building destinations, and three junctions. Edge polylines have intermediate shape points to follow approximate roads and walks without adding searchable nodes. The walking graph is bidirectional. Driving uses separate directed arcs. The campus graph is a simplified subset of the real network, so short paths outside its modeled corridors can exist.

For each available garage, the app searches the driving graph from the entrance to the garage and the walking graph from the garage to the building. It excludes a garage if either leg is unreachable. Congestion multiplies the base driving time of the chosen corridor. Closing a road removes both modeled directions of that corridor from the driving graph.

```text
edge time (min) = length (m) / speed (m/s) / 60 × congestion multiplier
parking time (min) = min(20, 0.5 + 1.5 × occupancy / (1 − occupancy))
recommendation score = wd × driving min + ww × walking min + wp × parking min
```

The base edge distance is the sum of projected polyline segments. Occupancy in the formula is a fraction below 1. The weight sliders range from 0 to 5 and default to 1. At zero weight, every reachable path for that leg is equally optimal under the weighted objective. The app displays the estimated elapsed minutes and the weighted score separately.

### Why A* returns an optimal path

Both searches use a Python heap and track the lowest known cumulative weighted cost and each node’s parent. UCS prioritizes `g(n)`. A* prioritizes `g(n) + h(n)` with

```text
h(n) = leg weight × Euclidean distance to goal in meters / (maximum mode speed × 60)
```

The local equirectangular projection gives approximate coordinates in meters. The same projection is used for edge length and heuristic distance, so each edge is at least as long as the straight line between its endpoints. No modeled edge is faster than the maximum mode speed, and congestion only adds time. The triangle inequality then makes the heuristic consistent and admissible. Both algorithms stop on a valid goal pop and reconstruct the path. A* and UCS can visit nodes in different orders and can choose different equal-cost paths.

## Tests and measurements

```sh
python -m unittest discover -s tests -v
python benchmark.py
```

`benchmark.py` rebuilds the downloadable `results.csv`. The included results were measured with Python 3.12 on Linux. Each benchmark uses Midday, default weights, and the same two entrances and five destinations for each scenario and algorithm. There are 120 CSV rows and 101 timed repetitions per row, following one warm-up per algorithm. The runner alternates algorithm order and uses `perf_counter_ns()`. It records median recommendation time, nodes expanded, the best garage, and its weighted score. Recommendation timing covers adjacency construction, route searches, and ranking. The scenario chart uses the median of the 10 trip medians per algorithm and scenario.

The current-route timing chart uses 31 runs per leg with history recording disabled and identical conditions for both algorithms. A valid goal pop counts as expanded, and stale heap entries do not count. Playback uses a separate traced run so recording the animation does not affect the timing comparison. The graph is small enough that heuristic overhead and system timing variation can outweigh reductions in expansions.

Automated tests cover optimal costs, heuristic consistency, route validity, event handling, preference changes, no-parking conditions, the Flask API, and the CSV. The interactive demo was tested in Chromium on Linux. Campus routes were checked against map data and modeled connectivity. Travel times and access rules were not field-tested.

## Worked example and benchmark results

Choose State College Boulevard entrance, Titan Student Union, and Midday. Set all weights to 1. Times below are estimates in minutes, rounded independently.

| Conditions | Garage | Drive | Walk | Find a spot | Total |
| --- | --- | ---: | ---: | ---: | ---: |
| Normal | State College | 1.21 | 4.06 | 9.71 | 14.99 |
| Normal | Eastside North | 3.34 | 10.51 | 3.17 | 17.02 |
| Sudden Midday Rush | Eastside North | 5.01 | 10.51 | 4.36 | 19.88 |
| Sudden Midday Rush | Eastside South | 4.76 | 11.13 | 5.82 | 21.71 |

The rush fills State College and Nutwood. Eastside North has the lowest estimated total among the garages with space.

In the saved campus benchmark, UCS and A* found the same optimal weighted score in all 60 matched trips. A* expanded fewer nodes in 58 of 60 trips, and UCS had the lower median end-to-end recommendation runtime in all 60. On the small campus graph, the heuristic can cost more to compute than the search work it saves.

The separate scaling experiment uses synthetic road graphs. In one Mac run with 3,000 nodes and 25 random trips, A* achieved a median paired speedup of 3.83×. Run `python scaling.py` to reproduce the experiment and measure timings on your own machine.

## Project contributions

| Area | Work in this project |
| --- | --- |
| Campus graph | Model separate driving and walking connections using campus maps and geographic data. |
| Search | Implement UCS, A*, heuristic scoring, and step-by-step search traces. |
| Parking recommendation | Simulate occupancy and traffic and rank garages by weighted driving, walking, and parking time. |
| Evaluation and interface | Compare matched searches and present routes and metrics using Leaflet and Chart.js. |

## Source files

| File | Purpose |
| --- | --- |
| `app.py` | Local Flask server, API, and CSV endpoint |
| `campus.py` | Geographic nodes, road and walking geometry, weighted adjacency |
| `algorithms.py` | Heap-based A*, UCS, and search trace |
| `simulation.py` | Occupancy profiles, campus events, and garage ranking |
| `benchmark.py` | Repeatable benchmark and CSV export |
| `templates/index.html`, `static/style.css`, `static/script.js` | Single-page interface |
| `tests/`, `results.csv` | Automated checks and measured results |

## Geography and dependencies

- Campus locations and road names were checked against the [official CSUF parking map](https://parking.fullerton.edu/_resources/pdfs/campus-parking-map.pdf) and [CSUF campus map](https://www.fullerton.edu/campusmap/).
- The geographic overlay and route coordinates reuse [OpenStreetMap contributors’ data](https://www.openstreetmap.org/copyright) from the previous project archive. The adapted campus geometry in `campus.py` and the bundled `static/basemap.geojson` are distributed under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). Extract bounds are west −117.892, south 33.8765, east −117.879, north 33.891.
- Leaflet 1.9.4 and Chart.js 4.5.1 are included under their respective licenses in `static/vendor/`.
- This project was developed with ChatGPT assistance.
