# Juan Renteria
# November 10
# Runs A* and Uniform Cost Search and records steps for the search visualization.

"""Heap-based Uniform Cost Search and A* over the same adjacency lists."""

from heapq import heappop, heappush
from itertools import count
from math import dist
from time import perf_counter_ns

from campus import LOCATIONS, MAX_SPEED


def uniform_cost(graph, start, goal, trace=True):
    # UCS ranks nodes by the cost so far because its heuristic is zero.
    return search(graph, start, goal, lambda node: 0.0, trace)


def astar(graph, start, goal, mode, weight, trace=True, *, locations=None, max_speed=None):
    # Use campus coordinates by default and allow synthetic benchmark graphs.
    locations = LOCATIONS if locations is None else locations
    max_speed = MAX_SPEED[mode] if max_speed is None else max_speed
    # Convert straight-line distance to weighted travel minutes.
    def heuristic(node):
        return weight * dist(locations[node], locations[goal]) / (max_speed * 60)

    return search(graph, start, goal, heuristic, trace)


def search(graph, start, goal, heuristic, trace=True):
    """Return the optimal path, timing, and snapshots taken after each pop."""
    started = perf_counter_ns()
    # Break equal-priority ties in insertion order.
    order = count()
    queue = [(heuristic(start), next(order), start, 0.0)]
    costs = {start: 0.0}
    frontier = {start}
    parents = {}
    expanded = []
    history = []

    def values(node):
        g = costs[node]
        h = heuristic(node)
        return {'node': node, 'g': g, 'h': h, 'f': g + h}

    while queue:
        _, _, current, cost = heappop(queue)
        # Skip heap entries superseded by a cheaper path.
        if cost != costs[current]:
            continue
        frontier.discard(current)
        expanded.append(current)
        if current != goal:
            for neighbor, edge_cost, minutes, edge_id in graph.get(current, ()):
                # Update the route only when this path improves the cost so far.
                candidate = cost + edge_cost
                if neighbor not in costs or candidate < costs[neighbor]:
                    costs[neighbor] = candidate
                    parents[neighbor] = (current, minutes, edge_id)
                    frontier.add(neighbor)
                    heappush(queue, (candidate + heuristic(neighbor), next(order), neighbor, candidate))
        # Save the current step for replay in the browser.
        if trace:
            history.append({'current': values(current), 'expanded': expanded.copy(),
                            'frontier': sorted((values(node) for node in frontier),
                                               key=lambda row: (row['f'], row['node']))})
        if current == goal:
            # Follow parent links backward, summing unweighted travel minutes.
            path, edges, minutes = [goal], [], 0.0
            while path[-1] != start:
                previous, edge_minutes, edge_id = parents[path[-1]]
                path.append(previous)
                edges.append(edge_id)
                minutes += edge_minutes
            return {'path': path[::-1], 'edges': edges[::-1], 'cost': cost, 'minutes': minutes,
                    'expanded': len(expanded), 'history': history,
                    'runtime_ns': perf_counter_ns() - started}

    return {'path': [], 'edges': [], 'cost': None, 'minutes': None, 'expanded': len(expanded),
            'history': history, 'runtime_ns': perf_counter_ns() - started}
