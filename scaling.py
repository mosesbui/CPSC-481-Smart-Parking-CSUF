"""Scaling experiment: A* vs UCS on random road-like graphs (kept apart from the campus graph).

Run:  python scaling.py          -> writes results_scaling.csv and prints a summary
      python scaling.py --quick  -> small sizes only (for development)
      python scaling.py --plot   -> also saves scaling.png (needs matplotlib)
"""

import csv
import random
import sys
from heapq import nsmallest
from itertools import product
from math import dist
from pathlib import Path
from statistics import median

from algorithms import astar, uniform_cost
from benchmark import measure
from campus import BUILDINGS, ENTRANCES, LOCATIONS, MAX_SPEED, PARKING, adjacency
from simulation import DEFAULT_WEIGHTS, conditions_for

RESULTS_PATH = Path(__file__).with_name('results_scaling.csv')
SIZES = (14, 25, 50, 200, 800, 3000, 8000) # 14 is about the campus size
SEEDS = (1, 2, 3, 4, 5) # different random graphs per size
RANDOM_PAIRS = 5 # random start/goal pairs per graph, besides the corner pair
SPEED = MAX_SPEED['drive'] # m/s; heuristic and edge costs share this bound
SPACING = 60.0 # average metres between neighbouring nodes
NEIGHBORS = 5 # each point has 5 nearest points linked as neighbors


def make_graph(n, seed):
    """Random points linked to nearby points. Edge cost >= straight-line time, so A* stays consistent."""
    rng = random.Random(seed)
    side = (n ** 0.5) * SPACING
    points = {i: (rng.uniform(0, side), rng.uniform(0, side)) for i in range(n)}
    cell = SPACING * 2
    buckets = {}
    for i, (x, y) in points.items():
        buckets.setdefault((int(x // cell), int(y // cell)), []).append(i)
    graph = {}
    for i, p in points.items():
        cx, cy = int(p[0] // cell), int(p[1] // cell)
        nearby = [j for dx in range(-2, 3) for dy in range(-2, 3)
                  for j in buckets.get((cx + dx, cy + dy), ()) if j != i]
        nearest_nodes = nsmallest(NEIGHBORS, nearby, key=lambda j: dist(p, points[j]))
        for j in nearest_nodes:
            minutes = dist(p, points[j]) / (SPEED * 60) * rng.uniform(1.0, 1.25)
            graph.setdefault(i, {})[j] = minutes
            graph.setdefault(j, {})[i] = minutes   # roads work both ways
    adjacency = {u: [(v, m, m, f'{u}>{v}') for v, m in nbrs.items()] for u, nbrs in graph.items()}
    return adjacency, points


def corner_pair(points):
    side = max(max(p) for p in points.values())
    start = min(points, key=lambda i: dist(points[i], (0, 0)))
    goal = min(points, key=lambda i: dist(points[i], (side, side)))
    return start, goal


def pick_pairs(points, seed, random_pairs):
    """[(kind, pair_id, start, goal)]: the long corner trip first, then random pairs of mixed length."""
    pairs = [('corner', 0, *corner_pair(points))]
    rng = random.Random(seed * 7919 + len(points))   # reproducible, differs per graph
    for pair_id in range(1, random_pairs + 1):
        start, goal = rng.sample(sorted(points), 2)
        pairs.append(('random', pair_id, start, goal))
    return pairs


def run_scaling(sizes=SIZES, seeds=SEEDS, random_pairs=RANDOM_PAIRS, path=RESULTS_PATH, repetitions=None):
    """Time both algorithms on every size, seed and pair. `repetitions` overrides the default (tests use few)."""
    rows = []
    for n in sizes:
        reps = repetitions or (31 if n <= 800 else 15 if n <= 3000 else 7)
        for seed in seeds:
            graph, points = make_graph(n, seed)
            for kind, pair_id, start, goal in pick_pairs(points, seed, random_pairs):

                def run(name):
                    if name == 'astar':
                        return astar(graph, start, goal, 'drive', 1, trace=False, locations=points, max_speed=SPEED)
                    return uniform_cost(graph, start, goal, trace=False)

                outputs, timing = measure(run, reps)
                if outputs['ucs']['cost'] is None:       # disconnected sample: skip it
                    continue
                assert abs(outputs['astar']['cost'] - outputs['ucs']['cost']) < 1e-9
                for name in ('astar', 'ucs'):
                    rows.append({'nodes': n, 'seed': seed, 'pair': kind, 'pair_id': pair_id,
                                 'algorithm': name, 'repeats': reps,
                                 'median_us': round(timing[name], 3),
                                 'nodes_expanded': outputs[name]['expanded'],
                                 'cost': round(outputs[name]['cost'], 9),
                                 # h(start) / true cost: 1 would be a perfect heuristic
                                 'tightness': round(dist(points[start], points[goal]) / (SPEED * 60)
                                                    / outputs['ucs']['cost'], 4)})
    with Path(path).open('w', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def scaling_summary(path=RESULTS_PATH):
    """Aggregate the CSV into one row per (graph size, pair kind).

    Every statistic is computed per SAMPLE first (one sample = one graph + one start/goal pair,
    where both algorithms saw identical input) and then summarized, so graph difficulty cancels:
        saved    = 1 - A* expansions / UCS expansions
        speedup  = UCS time / A* time          (above 1 means A* is faster)
    The spread (min and max of the speedup) shows how consistent the result is.
    Returns [] if the CSV does not exist yet, so the web page still loads.
    """
    if not Path(path).exists():
        return []
    with Path(path).open(newline='', encoding='utf-8') as source:
        rows = list(csv.DictReader(source))
    summary = []
    for n in sorted({int(r['nodes']) for r in rows}):
        for pair in sorted({r['pair'] for r in rows}):
            pick = lambda name: {(r['seed'], r['pair_id']): r for r in rows
                                 if int(r['nodes']) == n and r['pair'] == pair and r['algorithm'] == name}
            a, u = pick('astar'), pick('ucs')
            keys = sorted(a.keys() & u.keys())          # samples where both algorithms ran
            if not keys:
                continue
            get = lambda d, column: [float(d[k][column]) for k in keys]
            ae, ue, at, ut = (get(a, 'nodes_expanded'), get(u, 'nodes_expanded'),
                              get(a, 'median_us'), get(u, 'median_us'))
            saved = [1 - x / y for x, y in zip(ae, ue)]
            speedup = [y / x for x, y in zip(at, ut)]
            summary.append({'nodes': n, 'pair': pair, 'samples': len(keys),
                            'ucs_expanded': median(ue), 'astar_expanded': median(ae),
                            'saved': round(median(saved), 4),
                            'ucs_us': round(median(ut), 3), 'astar_us': round(median(at), 3),
                            'speedup': round(median(speedup), 4),
                            'speedup_min': round(min(speedup), 4), 'speedup_max': round(max(speedup), 4),
                            'tightness': round(median(get(a, 'tightness')), 3)})
    return summary


def campus_tightness():
    """Median h(start) / true cost over every campus drive and walk leg (Normal midday), to compare with the synthetic graphs."""
    graph = adjacency(conditions_for('midday', []), DEFAULT_WEIGHTS)
    values = []
    for mode, pairs in (('drive', product(ENTRANCES, PARKING)), ('walk', product(PARKING, BUILDINGS))):
        for start, goal in pairs:
            result = uniform_cost(graph[mode], start, goal, trace=False)
            if result['cost']:
                values.append(dist(LOCATIONS[start], LOCATIONS[goal]) / (MAX_SPEED[mode] * 60) / result['cost'])
    return median(values)


def summarize(summary):
    print(f"{'nodes':>6} {'pair':>7} {'n':>3} {'ucs exp':>8} {'A* exp':>8} {'saved':>6} "
          f"{'ucs us':>9} {'A* us':>9} {'tight':>6} {'speedup (min-max)':>20}")
    for row in summary:
        print(f"{row['nodes']:>6} {row['pair']:>7} {row['samples']:>3} {row['ucs_expanded']:>8.0f} "
              f"{row['astar_expanded']:>8.0f} {row['saved']:>6.0%} {row['ucs_us']:>9.0f} "
              f"{row['astar_us']:>9.0f} {row['tightness']:>6.2f} {row['speedup']:>8.2f}x "
              f"({row['speedup_min']:.2f}-{row['speedup_max']:.2f})")


def plot(summary, path=None, pair='random'):
    """Save scaling.png: nodes expanded and median time against graph size (log axes).

    `summary` comes from scaling_summary(). One line per algorithm, using one pair kind:
    'random' (default, trips of mixed length) or 'corner' (long corner-to-corner trips).
    """
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    rows = [row for row in summary if row['pair'] == pair]
    sizes = [row['nodes'] for row in rows]
    figure, axes = plt.subplots(1, 2, figsize=(10, 4))
    for name in ('ucs', 'astar'):
        for axis, key, label in ((axes[0], 'expanded', 'Nodes expanded'),
                                 (axes[1], 'us', 'Median time (µs)')):
            ys = [row[f'{name}_{key}'] for row in rows]
            axis.plot(sizes, ys, marker='o', label='A*' if name == 'astar' else 'UCS')
            axis.set(xscale='log', yscale='log', xlabel='Graph size (nodes)', ylabel=label)
    axes[0].legend()
    figure.tight_layout()
    path = Path(path) if path else Path(__file__).with_name('scaling.png')
    figure.savefig(path, dpi=150)
    plt.close(figure)
    print(f'Saved {path.name}')


if __name__ == '__main__':
    if '--quick' in sys.argv:
        run_scaling(sizes=(14, 50, 200), seeds=(1, 2), random_pairs=2)
    else:
        run_scaling()
    data = scaling_summary()
    summarize(data)
    print(f'Campus graph tightness (same measure, midday Normal): {campus_tightness():.2f}')
    if '--plot' in sys.argv:
        plot(data)
