# Juan Renteria
# November 10
# Serves the parking interface and handles campus data, recommendations, and CSV downloads.

"""Local Flask entry point for the campus parking demo."""

from math import isfinite

from flask import Flask, jsonify, render_template, request, send_file

from benchmark import RESULTS_PATH, compare_route, scenario_summary
from campus import BUILDINGS, EDGES, ENTRANCES, NODES, PARKING, ROADS
from simulation import DEFAULT_WEIGHTS, PROFILES, conditions_for, recommend

app = Flask(__name__)


@app.get('/')
def index():
    # Populate the page controls with the available campus choices.
    return render_template('index.html', nodes=NODES, entrances=ENTRANCES,
                           buildings=BUILDINGS, garages=PARKING, profiles=PROFILES, roads=ROADS)


@app.get('/api/campus')
def campus_data():
    # Send graph data and benchmark summaries to the browser.
    return jsonify(nodes=NODES, edges=EDGES, profiles=PROFILES, garages=PARKING,
                   scenarios=scenario_summary())


@app.post('/api/recommend')
def parking():
    data = request.get_json()
    try:
        entrance, destination, algorithm = data['entrance'], data['destination'], data['algorithm']
        if entrance not in ENTRANCES or destination not in BUILDINGS:
            raise ValueError('Choose a campus entrance and destination.')
        if algorithm not in ('astar', 'ucs'):
            raise ValueError('Choose A* or UCS.')
        # Convert and validate the preference weights before scoring routes.
        weights = {key: float(data['weights'][key]) for key in DEFAULT_WEIGHTS}
        if any(not isfinite(value) or not 0 <= value <= 5 for value in weights.values()):
            raise ValueError('Preference weights must be between 0 and 5.')
        # Rebuild conditions from the selected time period and events.
        conditions = conditions_for(data['period'], data.get('events', []))
    except (KeyError, ValueError, TypeError, OverflowError) as error:
        return jsonify(error=f'Invalid request. {error}'), 400
    result = recommend(entrance, destination, conditions, weights, algorithm)
    # Compare both searches on the top-ranked route when one exists.
    best = (result['options'] or [None])[0]
    comparison = compare_route(entrance, destination, best['garage'], conditions, weights) if best else {}
    return jsonify(**result, conditions=conditions, comparison=comparison)


@app.get('/results.csv')
def results():
    # Let the browser download the campus benchmark results.
    return send_file(RESULTS_PATH, as_attachment=True, download_name='results.csv')


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)
