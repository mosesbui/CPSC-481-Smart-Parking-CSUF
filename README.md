# CSUF Smart Parking

CPSC 481 · Artificial Intelligence

Choose your campus entrance and destination building. The app evaluates four garages, ranks up to three, and draws the recommended drive and walk separately on a Leaflet map. The occupancy, congestion, and travel times are classroom estimates.

## Run locally

Use Python 3.10 or newer. Unzip the archive and open a terminal in the folder containing `app.py`.

```sh
python -m pip install -r requirements.txt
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

## A* vs. UCS scaling experiment

Run the scaling benchmark from the folder containing `scaling.py`.

```sh
python scaling.py
```

The full run generates synthetic road-like graphs with 14, 25, 50, 200, 800, 3,000, and 8,000 nodes. It runs A* and UCS on the same start and goal pairs, records their route costs, node expansions, and median runtimes, and writes `results_scaling.csv`. The terminal summary separates random pairs from corner-to-corner pairs. This experiment times individual route searches. The campus benchmark in `benchmark.py` times full parking recommendations across multiple garages.

For a shorter run, use `python scaling.py --quick`. Quick and full runs write to the same CSV, so rerun the full benchmark after using quick mode if you need the complete results.

### Generate the scaling chart

```sh
python -m pip install matplotlib
python scaling.py --plot
```

Matplotlib is an optional dependency imported when `--plot` is used. The option runs the benchmark and saves `scaling.png` alongside the CSV. The PNG plots nodes expanded and median runtime for random start and goal pairs on logarithmic axes. Open it in any image viewer.

## Source files

| File | Purpose |
| --- | --- |
| `app.py` | Local Flask server, API, and CSV endpoint |
| `campus.py` | Geographic nodes, road and walking geometry, weighted adjacency |
| `algorithms.py` | Heap-based A*, UCS, and search trace |
| `simulation.py` | Occupancy profiles, campus events, and garage ranking |
| `benchmark.py` | Campus recommendation benchmark and CSV export |
| `scaling.py` | Synthetic graph benchmark and optional PNG chart |
| `results_scaling.csv`, `scaling.png` | Generated scaling measurements and chart |
| `templates/index.html`, `static/style.css`, `static/script.js` | Single-page interface |
| `tests/`, `results.csv` | Automated checks and measured results |

## Geography and dependencies

- Campus locations and road names were checked against the [official CSUF parking map](https://parking.fullerton.edu/_resources/pdfs/campus-parking-map.pdf) and [CSUF campus map](https://www.fullerton.edu/campusmap/).
- The geographic overlay and route coordinates reuse [OpenStreetMap contributors’ data](https://www.openstreetmap.org/copyright) from the previous project archive. The adapted campus geometry in `campus.py` and the bundled `static/basemap.geojson` are distributed under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). Extract bounds are west −117.892, south 33.8765, east −117.879, north 33.891.
- Leaflet 1.9.4 and Chart.js 4.5.1 are included under their respective licenses in `static/vendor/`.
- ChatGPT was used to improve code readability and project organization, refine the interface styling, and assist with map configuration.
