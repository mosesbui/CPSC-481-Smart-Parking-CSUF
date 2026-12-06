"""Rebuild results.csv with measured search data for six campus scenarios."""

import csv
from itertools import product
from math import isclose
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from campus import BUILDINGS, ENTRANCES, adjacency
from simulation import DEFAULT_WEIGHTS, conditions_for, recommend, search_leg

RESULTS_PATH = Path(__file__).with_name('results.csv')
ALGORITHMS = ('astar', 'ucs')
SCENARIOS = {
    'Normal': [],
    'Midday rush': [{'kind': 'rush'}],
    'Parking closure': [{'kind': 'close_parking', 'target': 'nutwood'}],
    'Road closure': [{'kind': 'close_road', 'target': 'folino_link'}],
    'Heavy traffic': [{'kind': 'traffic', 'target': 'nutwood_access'}],
    'Campus event': [{'kind': 'campus_event', 'target': 'library'}],
}


def measure(run, repetitions):
    """Warm both algorithms, then alternate execution order on the same inputs."""
    samples = {name: [] for name in ALGORITHMS}
    outputs = {name: run(name) for name in ALGORITHMS}
    for repeat in range(repetitions):
        for name in (ALGORITHMS if repeat % 2 == 0 else ALGORITHMS[::-1]):
            started = perf_counter_ns()
            run(name)
            samples[name].append(perf_counter_ns() - started)
    return outputs, {name: median(values) / 1000 for name, values in samples.items()}


def compare_route(entrance, destination, garage, conditions, weights, repetitions=31):
    graph = adjacency(conditions, weights)
    comparison = {}
    for mode, start, end in (('drive', entrance, garage), ('walk', garage, destination)):
        def run(name):
            return search_leg(graph, name, mode, start, end, weights)
        _, timing = measure(run, repetitions)
        comparison[mode] = {}
        for name in ALGORITHMS:
            result = search_leg(graph, name, mode, start, end, weights, trace=True)
            result['median_us'] = timing[name]
            comparison[mode][name] = result
    return comparison


def benchmark(repetitions=101):
    rows = []
    for (scenario, events), entrance, destination in product(SCENARIOS.items(), ENTRANCES, BUILDINGS):
        conditions = conditions_for('midday', events)

        def run(name):
            return recommend(entrance, destination, conditions, DEFAULT_WEIGHTS, name)

        outputs, timing = measure(run, repetitions)
        best = {name: (result['options'] or [None])[0] for name, result in outputs.items()}
        if best['astar'] is not None and best['ucs'] is not None:
            assert isclose(best['astar']['score'], best['ucs']['score'], rel_tol=1e-12)
        else:
            assert best['astar'] == best['ucs']
        for name, option in best.items():
            rows.append({'scenario': scenario, 'period': 'midday', 'entrance': entrance,
                         'destination': destination, 'algorithm': name, 'repeats': repetitions,
                         'median_us': round(timing[name], 3), 'nodes_expanded': outputs[name]['expanded'],
                         'best_garage': option['garage'] if option else '',
                         'optimal_score': round(option['score'], 9) if option else ''})
    with RESULTS_PATH.open('w', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f'Wrote {len(rows)} measured rows to {RESULTS_PATH.name}.')


def scenario_summary():
    with RESULTS_PATH.open(newline='', encoding='utf-8') as source:
        rows = list(csv.DictReader(source))
        
    def med(scenario, name, column):
        values = [float(row[column]) for row in rows if row['scenario'] == scenario and row['algorithm'] == name and row[column] != '']
        return median(values)
    summary = []
    for scenario in SCENARIOS:
        entry = {'scenario': scenario, 'searches': med(scenario, 'astar', 'searches')}
        for name in ALGORITHMS:
            entry[name] = med(scenario, name, 'median_us')
            entry[f'{name}_per_search'] = med(scenario, name, 'us_per_search')
            entry[f'{name}_expanded_per_search'] = med(scenario, name, 'expanded_per_search')
        summary.append(entry)
    return summary 

def setup_time(conditions, weights, repetitions):
    adjacency(conditions, weights)
    samples = []
    for _ in range(repetitions):
        started = perf_counter_ns()
        adjacency(conditions, weights)
        samples.append(perf_counter_ns() - started)
    return median(samples) / 1000

if __name__ == '__main__':
    benchmark()
