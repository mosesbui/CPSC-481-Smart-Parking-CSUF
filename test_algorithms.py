import unittest
from itertools import product
from math import dist, isclose

from algorithms import astar, uniform_cost
from benchmark import SCENARIOS
from campus import BUILDINGS, EDGES, ENTRANCES, LOCATIONS, MAX_SPEED, PARKING, adjacency
from simulation import conditions_for


class AlgorithmTests(unittest.TestCase):
    def test_ucs_recovers_a_cheaper_path_and_records_the_frontier(self):
        graph = {'s': [('a', 8, 8, 'sa'), ('b', 1, 1, 'sb')],
                 'b': [('a', 2, 2, 'ba')], 'a': [('g', 8, 8, 'ag')]}
        result = uniform_cost(graph, 's', 'g')
        self.assertEqual(result['path'], ['s', 'b', 'a', 'g'])
        self.assertEqual(result['cost'], 11)
        self.assertEqual(result['expanded'], 4)
        self.assertEqual([row['node'] for row in result['history'][0]['frontier']], ['b', 'a'])
        self.assertEqual(result['history'][-1]['current']['h'], 0)
        self.assertGreater(result['runtime_ns'], 0)

    def test_start_equals_goal_and_unreachable(self):
        result = uniform_cost({}, 's', 's')
        self.assertEqual(result['path'], ['s'])
        self.assertEqual(result['cost'], 0)
        result = uniform_cost({}, 's', 'end')
        self.assertEqual(result['path'], [])
        self.assertIsNone(result['cost'])

    def test_all_campus_legs_match_and_heuristic_is_consistent(self):
        for events, weight in product(SCENARIOS.values(), (0, 1, 3.25)):
            weights = dict(drive=weight, walk=weight)
            graph = adjacency(conditions_for('midday', events), weights)
            for mode, pairs in [('drive', product(ENTRANCES, PARKING)),
                                ('walk', product(PARKING, BUILDINGS))]:
                for start, goal in pairs:
                    with self.subTest(mode=mode, start=start, goal=goal, weight=weight, events=events):
                        informed = astar(graph[mode], start, goal, mode, weight)
                        uninformed = uniform_cost(graph[mode], start, goal)
                        if uninformed['cost'] is None:
                            self.assertIsNone(informed['cost'])
                        else:
                            self.assertTrue(isclose(informed['cost'], uninformed['cost'], abs_tol=1e-10))
                        self.check_consistency(graph[mode], mode, goal, weight)

    def check_consistency(self, graph, mode, goal, weight):
        def heuristic(node):
            return weight * dist(LOCATIONS[node], LOCATIONS[goal]) / (MAX_SPEED[mode] * 60)

        for start, edges in graph.items():
            for end, cost, _, key in edges:
                self.assertLessEqual(heuristic(start), cost + heuristic(end) + 1e-10)
                self.assertEqual(EDGES[key]['mode'], mode)
