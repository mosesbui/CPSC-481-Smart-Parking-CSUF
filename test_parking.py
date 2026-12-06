import csv
import unittest
from io import StringIO

from app import app
from campus import EDGES, NODES, PARKING
from simulation import DEFAULT_WEIGHTS, conditions_for, recommend


def plan(events=(), destination='library', weights=DEFAULT_WEIGHTS):
    return recommend('west', destination, conditions_for('midday', events), weights, 'astar')


class ParkingTests(unittest.TestCase):
    def test_routes_connect_their_endpoints_and_use_correct_modes(self):
        options = plan()['options']
        self.assertEqual(len(options), 3)
        self.assertEqual([item['score'] for item in options], sorted(item['score'] for item in options))
        for option in options:
            garage = option['garage']
            for mode, start, end in [('drive', 'west', garage), ('walk', garage, 'library')]:
                leg = option[mode]
                self.assertEqual((leg['path'][0], leg['path'][-1]), (start, end))
                for key, origin, target in zip(leg['edges'], leg['path'], leg['path'][1:]):
                    edge = EDGES[key]
                    self.assertEqual((edge['mode'], edge['start'], edge['end']), (mode, origin, target))
                    self.assertEqual(edge['geometry'][0], NODES[origin]['point'])
                    self.assertEqual(edge['geometry'][-1], NODES[target]['point'])
            self.assertAlmostEqual(option['minutes'], option['score'])

    def test_full_closed_and_unreachable_are_excluded(self):
        run = plan([{'kind': 'full', 'target': 'nutwood'},
                    {'kind': 'close_parking', 'target': 'east_n'},
                    {'kind': 'close_road', 'target': 'state_access'}])
        self.assertEqual([option['garage'] for option in run['options']], ['east_s'])
        self.assertEqual(run['unavailable'], {'nutwood': 'Full', 'east_n': 'Closed',
                                              'state': 'Unreachable by car'})

    def test_no_parking_available(self):
        run = plan([{'kind': 'full', 'target': garage} for garage in PARKING])
        self.assertEqual(run['options'], [])
        self.assertEqual(len(run['unavailable']), len(PARKING))

    def test_road_closure_uses_perimeter_and_changes_the_ranking(self):
        baseline = plan()
        closed = plan([{'kind': 'close_road', 'target': 'folino_link'}])
        self.assertNotEqual(baseline['options'][0]['garage'], closed['options'][0]['garage'])
        east_n = next(option for option in closed['options'] if option['garage'] == 'east_n')
        roads = [EDGES[key]['road'] for key in east_n['drive']['edges']]
        self.assertNotIn('folino_link', roads)
        self.assertIn('north_perimeter', roads)

    def test_midday_rush_and_preferences_change_the_winner(self):
        self.assertEqual(plan(destination='tsu')['options'][0]['garage'], 'state')
        self.assertNotEqual(plan([{'kind': 'rush'}], 'tsu')['options'][0]['garage'], 'state')
        weights = {'drive': 5, 'walk': 1, 'park': 1}
        changed = plan(weights=weights)['options'][0]
        self.assertEqual(changed['garage'], 'nutwood')
        self.assertGreater(changed['score'], changed['minutes'])

    def test_api_integration_and_csv(self):
        client = app.test_client()
        self.assertEqual(client.get('/').status_code, 200)
        campus = client.get('/api/campus').json
        self.assertEqual(len(campus['nodes']), 14)
        request = dict(entrance='west', destination='library', algorithm='astar',
                       period='midday', weights=DEFAULT_WEIGHTS)
        response = client.post('/api/recommend', json=request)
        self.assertEqual(response.status_code, 200)
        for leg in response.json['comparison'].values():
            self.assertAlmostEqual(leg['astar']['cost'], leg['ucs']['cost'])
            self.assertGreater(leg['astar']['median_us'], 0)
            self.assertTrue(leg['astar']['history'])
        request['weights'] = dict(drive=-1, walk=1, park=1)
        self.assertEqual(client.post('/api/recommend', json=request).status_code, 400)

        with client.get('/results.csv') as download:
            self.assertEqual(download.status_code, 200)
            rows = list(csv.DictReader(StringIO(download.get_data(as_text=True))))
        self.assertEqual(len(rows), 120)
        self.assertEqual(len({row['scenario'] for row in rows}), 6)
        self.assertTrue(all(float(row['median_us']) > 0 for row in rows))
