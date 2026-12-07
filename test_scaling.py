import unittest
from math import dist

from algorithms import astar, uniform_cost
from scaling import SPEED, corner_pair, make_graph


class ScalingTests(unittest.TestCase):
    def test_astar_matches_ucs_and_heuristic_is_consistent(self):
        for seed in range(5):
            graph, points = make_graph(80, seed)
            start, goal = corner_pair(points)
            for u, edges in graph.items():
                for v, cost, _, _ in edges:
                    self.assertLessEqual(dist(points[u], points[goal]) / (SPEED * 60),
                                         cost + dist(points[v], points[goal]) / (SPEED * 60) + 1e-12)
            informed = astar(graph, start, goal, 'drive', 1, trace=False, locations=points, max_speed=SPEED)
            uninformed = uniform_cost(graph, start, goal, trace=False)
            if uninformed['cost'] is None:
                self.assertIsNone(informed['cost'])
            else:
                self.assertAlmostEqual(informed['cost'], uninformed['cost'])
                self.assertLessEqual(informed['expanded'], uninformed['expanded'])

    def test_graph_generation_is_reproducible(self):
        self.assertEqual(make_graph(60, 7)[0], make_graph(60, 7)[0])
