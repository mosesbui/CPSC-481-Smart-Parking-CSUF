"""Simulated campus conditions and garage scoring."""

from math import dist, isfinite

from algorithms import astar, uniform_cost
from campus import BUILDINGS, LOCATIONS, PARKING, ROADS, adjacency

PROFILES = {
    'morning': {'nutwood': 42, 'state': 54, 'east_s': 32, 'east_n': 36},
    'midday': {'nutwood': 78, 'state': 86, 'east_s': 68, 'east_n': 64},
    'afternoon': {'nutwood': 67, 'state': 60, 'east_s': 73, 'east_n': 78},
    'evening': {'nutwood': 24, 'state': 19, 'east_s': 42, 'east_n': 34},
}
DEFAULT_WEIGHTS = {'drive': 1, 'walk': 1, 'park': 1}


def conditions_for(period, events=()):
    conditions = {'occupancy': PROFILES[period].copy(), 'traffic': {},
                  'closed_roads': [], 'closed_parking': []}
    for event in events:
        apply_event(conditions, event)
    return conditions


def apply_event(conditions, event):
    kind, target = event['kind'], event.get('target')
    occupancy, traffic = conditions['occupancy'], conditions['traffic']

    def increase_demand(key, increment):
        occupancy[key] = min(100, occupancy[key] + increment)

    if kind == 'rush':
        for garage, increase in zip(PARKING, (25, 16, 10, 8)):
            increase_demand(garage, increase)
        for road in ROADS:
            traffic[road] = max(traffic.get(road, 1), 1.5)
    elif kind == 'campus_event' and target in BUILDINGS:
        nearby = sorted(PARKING, key=lambda key: dist(LOCATIONS[key], LOCATIONS[target]))
        for garage, increase in zip(nearby, (35, 18)):
            increase_demand(garage, increase)
    elif kind == 'close_parking' and target in PARKING:
        if target not in conditions['closed_parking']:
            conditions['closed_parking'].append(target)
    elif kind == 'full' and target in PARKING:
        occupancy[target] = 100
    elif kind == 'occupancy' and target in PARKING:
        value = float(event['value'])
        if not isfinite(value) or not 0 <= value <= 100:
            raise ValueError('Occupancy must be between 0 and 100.')
        occupancy[target] = value
    elif kind == 'traffic' and target in ROADS:
        traffic[target] = max(traffic.get(target, 1), 2.5)
    elif kind == 'close_road' and target in ROADS:
        if target not in conditions['closed_roads']:
            conditions['closed_roads'].append(target)
    else:
        raise ValueError('Choose a valid event and target.')


def search_leg(graph, algorithm, mode, start, goal, weights, trace=False):
    if algorithm == 'astar':
        return astar(graph[mode], start, goal, mode, weights[mode], trace)
    return uniform_cost(graph[mode], start, goal, trace)


def recommend(entrance, destination, conditions, weights, algorithm):
    graph = adjacency(conditions, weights)
    options, unavailable = [], {}
    expanded = 0
    for garage in PARKING:
        occupancy = conditions['occupancy'][garage]
        if garage in conditions['closed_parking'] or occupancy == 100:
            unavailable[garage] = 'Closed' if garage in conditions['closed_parking'] else 'Full'
            continue
        drive = search_leg(graph, algorithm, 'drive', entrance, garage, weights)
        expanded += drive['expanded']
        if not drive['path']:
            unavailable[garage] = 'Unreachable by car'
            continue
        walk = search_leg(graph, algorithm, 'walk', garage, destination, weights)
        expanded += walk['expanded']
        if not walk['path']:
            unavailable[garage] = 'No walking route'
            continue
        ratio = occupancy / 100
        # Simulate longer searches near full occupancy and cap the wait at 20 minutes.
        parking = min(20, 0.5 + 1.5 * ratio / (1 - ratio))
        estimated_minutes = drive['minutes'] + walk['minutes'] + parking
        weighted_score = drive['cost'] + walk['cost'] + weights['park'] * parking
        options.append({'garage': garage, 'drive': drive, 'walk': walk, 'parking': parking,
                        'minutes': estimated_minutes, 'score': weighted_score})
    options.sort(key=lambda option: (round(option['score'], 10), option['garage']))
    return {'options': options[:3], 'unavailable': unavailable, 'expanded': expanded}
