import unittest

from app import app
from benchmark import SCENARIOS
from campus import BUILDINGS, ENTRANCES
from simulation import DEFAULT_WEIGHTS, conditions_for, recommend


class ExtraTests(unittest.TestCase):
    def test_ucs_and_astar_recommend_the_same_best_garage(self):
        for events in SCENARIOS.values():
            conditions = conditions_for('midday', events)
            for entrance in ENTRANCES:
                for destination in BUILDINGS:
                    a = recommend(entrance, destination, conditions, DEFAULT_WEIGHTS, 'astar')['options']
                    u = recommend(entrance, destination, conditions, DEFAULT_WEIGHTS, 'ucs')['options']
                    self.assertEqual(bool(a), bool(u))
                    if a:
                        self.assertAlmostEqual(a[0]['score'], u[0]['score'])

    def test_event_validation(self):
        with self.assertRaises(ValueError):
            conditions_for('midday', [{'kind': 'occupancy', 'target': 'nutwood', 'value': 101}])
        with self.assertRaises(ValueError):
            conditions_for('midday', [{'kind': 'close_parking', 'target': 'nowhere'}])
        self.assertEqual(conditions_for('midday', [{'kind': 'traffic', 'target': 'nutwood_access'}])
                         ['traffic']['nutwood_access'], 2.5)

    def test_every_period_and_bad_period(self):
        client = app.test_client()
        body = dict(entrance='west', destination='library', algorithm='ucs', weights=DEFAULT_WEIGHTS)
        for period in ('morning', 'midday', 'afternoon', 'evening'):
            self.assertEqual(client.post('/api/recommend', json={**body, 'period': period}).status_code, 200)
        self.assertEqual(client.post('/api/recommend', json={**body, 'period': 'night'}).status_code, 400)
