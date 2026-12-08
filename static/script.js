"use strict";

const byId = id => document.getElementById(id);
const labels = {astar: "A* Search", ucs: "Uniform Cost Search"};
const colors = {
  drive: "#205cb5", walk: "#18825b", available: "#18825b", limited: "#e68423",
  full: "#cf3542", closed: "#cf3542", entrance: "#1e497e", building: "#52708c",
  junction: "#697d91", current: "#eab51c", frontier: "#894fc4", expanded: "#5f7895"
};
const baseStyles = {
  green: {stroke: false, color: "#d8e8cf", fillOpacity: .85},
  building: {color: "#9eacbb", weight: 1, fillColor: "#c7d0d9", fillOpacity: .82},
  major: {color: "#fff", weight: 4, opacity: .95},
  road: {color: "#fff", weight: 2, opacity: .93},
  path: {color: "#b8b6ad", weight: 1, opacity: .55}
};
const garageLabels = {nutwood: "Nutwood", state: "State College", east_s: "Eastside South", east_n: "Eastside North"};
const weightKeys = ["drive", "walk", "park"];
const charts = {};
const events = [];
let campus, basemap, navigator, result, selectedTrip;
let activePanel = "planner";
let graphVisible = false;
let searchMaps = {};
let step = -1;
let timer = null;
let requestNumber = 0;

const format = (value, digits = 2) => Number(value).toFixed(digits);
const nameOf = key => campus.nodes[key].name;
const shortName = key => garageLabels[key] || nameOf(key);
const statusText = key => key[0].toUpperCase() + key.slice(1);

function makeMap(id) {
  const map = L.map(id, {zoomSnap: .25, scrollWheelZoom: false, maxZoom: 20, minZoom: 14});
  map.attributionControl.addAttribution('<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>');
  for (const [kind, style] of Object.entries(baseStyles)) {
    L.geoJSON(basemap, {filter: feature => feature.properties.kind === kind,
      style, interactive: false}).addTo(map);
  }
  const network = L.layerGroup().addTo(map);
  const route = L.layerGroup().addTo(map);
  const nodes = L.layerGroup().addTo(map);
  return {map, network, route, nodes};
}

function fit(holder, points = []) {
  const all = points.length ? points : Object.values(campus.nodes).map(node => node.point);
  holder.map.fitBounds(all, {padding: [29, 31], maxZoom: 17.95, animate: false});
}

function line(layer, edge, style) {
  L.polyline(edge.geometry, {...style, interactive: false}).addTo(layer);
}

function drawNetwork(holder, mode) {
  holder.network.clearLayers();
  for (const edge of Object.values(campus.edges)) {
    if (mode && edge.mode !== mode) continue;
    if (edge.mode === "walk" && edge.start > edge.end) continue;
    const closed = result?.conditions.closed_roads.includes(edge.road);
    const slowed = edge.mode === "drive" && result?.conditions.traffic[edge.road] > 1;
    line(holder.network, edge, {
      color: closed ? colors.closed : slowed ? colors.limited : "#728294",
      weight: closed ? 3 : 2, opacity: .72, dashArray: closed ? "2 7" : null
    });
  }
}

function drawRoute(holder, leg, mode) {
  const edges = leg.edges.map(id => campus.edges[id]);
  for (const edge of edges) line(holder.route, edge, {color: "white", weight: 8, opacity: .88});
  for (const edge of edges) {
    line(holder.route, edge, {color: colors[mode], weight: 5, dashArray: mode === "walk" ? "8 8" : null});
  }
  return edges.flatMap(edge => edge.geometry);
}

function availability(key) {
  const conditions = result?.conditions;
  if (conditions?.closed_parking.includes(key)) return "closed";
  const occupancy = conditions?.occupancy[key] ?? 0;
  if (occupancy >= 100) return "full";
  return occupancy >= 75 ? "limited" : "available";
}

function drawNavigator(refit) {
  const best = result?.options[0];
  const modeLayers = navigator;
  modeLayers.nodes.clearLayers();
  modeLayers.route.clearLayers();
  if (graphVisible) drawNetwork(modeLayers);
  else modeLayers.network.clearLayers();
  if (best) {
    drawRoute(modeLayers, best.drive, "drive");
    drawRoute(modeLayers, best.walk, "walk");
  }
  const important = [selectedTrip?.entrance, selectedTrip?.destination, best?.garage];
  for (const [key, node] of Object.entries(campus.nodes)) {
    if (node.type === "junction" && !graphVisible) continue;
    const state = node.type === "parking" ? availability(key) : node.type;
    const active = important.includes(key);
    const marker = L.circleMarker(node.point, {radius: active ? 8 : 5, color: "white",
      weight: active ? 2.5 : 1.5, fillColor: colors[state], fillOpacity: 1}).addTo(modeLayers.nodes);
    marker.bindTooltip(shortName(key), {direction: key === "east_s" ? "bottom" : "top",
      permanent: node.type === "parking" || key === selectedTrip?.destination, className: "map-label"});
    const popup = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = node.name;
    popup.append(title);
    if (node.type === "parking" && result) {
      popup.append(document.createElement("br"),
        `${statusText(state)} · ${result.conditions.occupancy[key]}% occupied (simulated)`);
      if (result.unavailable[key] && !["full", "closed"].includes(state)) {
        popup.append(document.createElement("br"), result.unavailable[key]);
      }
    }
    marker.bindPopup(popup);
  }
  if (refit) {
    const points = best
      ? [...Object.values(campus.nodes).map(node => node.point),
         ...[...best.drive.edges, ...best.walk.edges].flatMap(id => campus.edges[id].geometry)]
      : [];
    fit(navigator, points);
  }
}

function renderRecommendations() {
  byId("recommendations").innerHTML = result.options.map((option, index) => {
    const state = availability(option.garage);
    return `<li class="recommendation">
      <div class="option-head"><b class="rank">${index + 1}</b>
      <div><strong>${nameOf(option.garage)}</strong><span class="option-state"><i class="dot ${state}"></i>
        ${statusText(state)} · ${result.conditions.occupancy[option.garage]}% occupied</span></div>
      <strong class="score">${format(option.score, 1)}<small>weighted trip score</small></strong></div>
      <dl class="metrics">
        <div><dt>Drive</dt><dd>${format(option.drive.minutes, 1)} min</dd></div>
        <div><dt>Walk</dt><dd>${format(option.walk.minutes, 1)} min</dd></div>
        <div><dt>Find a spot</dt><dd>${format(option.parking, 1)} min</dd></div>
      </dl><p class="option-bottom"><strong>${format(option.minutes, 1)} min</strong> estimated trip time</p></li>`;
  }).join("");
  for (const key of campus.garages) {
    byId(`occupancy-${key}`).value = result.conditions.occupancy[key];
    byId(`availability-${key}`).textContent = result.unavailable[key] || statusText(availability(key));
  }
}

async function findParking(reason = "") {
  const number = ++requestNumber;
  const previous = result?.options[0]?.garage;
  const trip = {
    entrance: byId("entrance").value, destination: byId("destination").value,
    period: byId("period").value, algorithm: byId("algorithm").value,
    weights: Object.fromEntries(weightKeys.map(key => [key, Number(byId(`weight-${key}`).value)])),
    events
  };
  try {
    const response = await fetch("/api/recommend", {method: "POST",
      headers: {"Content-Type": "application/json"}, body: JSON.stringify(trip)});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    if (number !== requestNumber) return;
    result = data;
    selectedTrip = trip;
    const best = result.options[0]?.garage;
    let explanation = best ? `${nameOf(best)} has the lowest score.` : "No parking is available for this trip.";
    if (reason && previous && best && previous !== best) {
      const cause = result.unavailable[previous];
      const previousStatus = cause === "No walking route"
        ? `${shortName(previous)} has no walking route to the destination.`
        : `${shortName(previous)} is ${cause?.toLowerCase()}.`;
      explanation = `${nameOf(best)} replaces ${shortName(previous)}. ` +
        (cause ? previousStatus : "It now has the lowest weighted score.");
    }
    byId("route-status").textContent = reason ? `${reason} — ${explanation}` : explanation;
    renderRecommendations();
    drawNavigator(true);
    resetSearch();
    if (activePanel === "performance") drawCharts();
  } catch (error) {
    if (number === requestNumber) byId("route-status").textContent = error.message;
  }
}

function currentSearch() {
  return result?.comparison[byId("leg").value];
}

function drawTrace() {
  const searches = currentSearch();
  const mode = byId("leg").value;
  const best = result?.options[0];
  const max = searches ? Math.max(...Object.values(searches).map(run => run.history.length)) : 0;
  byId("search-route").textContent = best ? (mode === "drive"
    ? `${nameOf(selectedTrip.entrance)} → ${shortName(best.garage)}`
    : `${shortName(best.garage)} → ${nameOf(selectedTrip.destination)}`) : "No route available";
  byId("step-status").textContent = max ? `Step ${step + 1} of ${max} · g, h and f are weighted minutes` : "";
  byId("play").disabled = !max || timer !== null || step >= max - 1;
  byId("pause").disabled = timer === null;
  byId("next").disabled = !max || step >= max - 1;
  byId("restart").disabled = !max;
  for (const algorithm of Object.keys(labels)) {
    const holder = searchMaps[algorithm];
    if (!holder) continue;
    holder.nodes.clearLayers();
    holder.route.clearLayers();
    drawNetwork(holder, mode);
    const run = searches?.[algorithm];
    const summary = byId(`summary-${algorithm}`);
    const trace = byId(`trace-${algorithm}`);
    if (!run) {
      summary.textContent = "";
      trace.textContent = "Find an available route to replay its search.";
      continue;
    }
    const frame = step >= 0 ? run.history[Math.min(step, run.history.length - 1)] : null;
    const finished = step >= run.history.length - 1;
    summary.textContent = finished ? `${run.expanded} expanded · ${format(run.cost)} optimal leg cost` :
      algorithm === "astar" ? "Priority g(n) + h(n)" : "Priority g(n)";
    if (finished) drawRoute(holder, run, mode);
    const frontier = new Set(frame?.frontier.map(row => row.node));
    const relevant = new Set(Object.values(campus.edges).filter(edge => edge.mode === mode)
      .flatMap(edge => [edge.start, edge.end]));
    for (const key of relevant) {
      let state = "junction";
      if (frame?.expanded.includes(key)) state = "expanded";
      if (frontier.has(key) || (!frame && key === run.path[0])) state = "frontier";
      if (frame?.current.node === key) state = "current";
      L.circleMarker(campus.nodes[key].point, {radius: state === "current" ? 8 : 5,
        color: "white", weight: 1.5, fillColor: colors[state], fillOpacity: 1})
        .bindTooltip(shortName(key)).addTo(holder.nodes);
    }
    if (!frame) {
      trace.textContent = "Press Play or Next step to expand the start node.";
      continue;
    }
    const rowMarkup = (row, state) => `<tr><td>${state}</td><td>${shortName(row.node)}</td>
      <td>${format(row.g)}</td><td>${format(row.h)}</td><td>${format(row.f)}</td></tr>`;
    trace.innerHTML = `<p><strong>Expanded:</strong> ${frame.expanded.map(shortName).join(" → ")}</p>
      <table><thead><tr><th>State</th><th>Node</th><th>g(n)</th><th>h(n)</th><th>f(n)</th></tr></thead>
      <tbody>${rowMarkup(frame.current, "Current")}${frame.frontier.map(row => rowMarkup(row, "Frontier")).join("")}</tbody></table>
      ${finished ? `<p><strong>Final path:</strong> ${run.path.map(shortName).join(" → ")}</p>` : ""}`;
  }
}

function fitSearch() {
  const mode = byId("leg").value;
  const run = currentSearch()?.astar;
  const points = Object.values(campus.edges).filter(edge => edge.mode === mode)
    .flatMap(edge => [campus.nodes[edge.start].point, campus.nodes[edge.end].point]);
  if (run) points.push(...run.edges.flatMap(id => campus.edges[id].geometry));
  for (const holder of Object.values(searchMaps)) {
    holder.map.invalidateSize();
    fit(holder, points);
  }
}

function stopPlayback() {
  clearInterval(timer);
  timer = null;
}

function resetSearch() {
  stopPlayback();
  step = -1;
  if (activePanel === "search") {
    fitSearch();
    drawTrace();
  }
}

function advance() {
  const runs = currentSearch();
  if (!runs) return;
  const last = Math.max(...Object.values(runs).map(run => run.history.length)) - 1;
  if (step < last) step++;
  if (step >= last) stopPlayback();
  drawTrace();
}

function drawCharts() {
  const best = result?.options[0];
  const options = result?.options || [];
  const algorithms = Object.keys(labels);
  const modes = ["drive", "walk"];
  const palette = ["#205cb5", "#18825b", "#c4681e", "#8552b0"];
  const optionsByLeg = getValues => modes.map((mode, index) => ({
    label: mode === "drive" ? "Driving" : "Walking", backgroundColor: palette[index],
    data: best ? algorithms.map(algorithm => getValues(result.comparison[mode][algorithm])) : []
  }));
  const algorithmSets = getValues => algorithms.map((algorithm, index) => ({
    label: labels[algorithm], backgroundColor: palette[index], data: getValues(algorithm)
  }));

  function chart(key, captions, datasets, {type = "bar", stacked = false, max} = {}) {
    const data = {labels: captions, datasets};
    if (charts[key]) {
      charts[key].data = data;
      charts[key].update("none");
      return;
    }
    charts[key] = new Chart(byId(`chart-${key}`), {type, data,
      options: {responsive: true, maintainAspectRatio: false, animation: false,
        scales: {x: {stacked, ticks: {autoSkip: false}}, y: {beginAtZero: true, stacked, max}},
        plugins: {legend: {position: "bottom", labels: {boxWidth: 12}}}
      }
    });
  }

  chart("time", Object.values(labels), optionsByLeg(run => run.median_us));
  chart("nodes", Object.values(labels), optionsByLeg(run => run.expanded));
  const tripScores = best ? algorithms.map(algorithm => {
    const {drive, walk} = result.comparison;
    return drive[algorithm].cost + walk[algorithm].cost
      + selectedTrip.weights.park * best.parking;
  }) : [];
  byId("route-cost-summary").textContent = best
    ? `Weighted trip score for ${shortName(best.garage)}. ${algorithms.map((algorithm, index) =>
      `${labels[algorithm]} ${format(tripScores[index], 1)}`).join(" · ")}`
    : "No trip score is available for these conditions.";
  chart("components", options.map(option => shortName(option.garage)), [
    {label: "Driving", backgroundColor: palette[0], data: options.map(option => option.drive.minutes)},
    {label: "Walking", backgroundColor: palette[1], data: options.map(option => option.walk.minutes)},
    {label: "Parking search", backgroundColor: palette[2], data: options.map(option => option.parking)}
  ], {stacked: true});
  const periods = ["morning", "midday", "afternoon", "evening"];
  chart("occupancy", periods.map(statusText), campus.garages.map((garage, index) => ({
    label: shortName(garage), borderColor: palette[index], backgroundColor: palette[index],
    data: periods.map(period => campus.profiles[period][garage])
  })), {type: "line", max: 100});
  chart("scenarios", campus.scenarios.map(row => row.scenario.replace(" ", "\n").split("\n")),
    algorithmSets(algorithm => campus.scenarios.map(row => row[algorithm])));
}

function openPanel(panel) {
  activePanel = panel;
  stopPlayback();
  for (const tab of document.querySelectorAll("[data-panel]")) {
    const active = tab.dataset.panel === panel;
    tab.setAttribute("aria-selected", active);
    tab.tabIndex = active ? 0 : -1;
    byId(tab.dataset.panel).hidden = !active;
  }
  if (panel === "planner") navigator.map.invalidateSize();
  if (panel === "search") {
    if (!searchMaps.astar) {
      searchMaps = Object.fromEntries(Object.keys(labels).map(key => [key, makeMap(`map-${key}`)]));
    }
    fitSearch();
    drawTrace();
  }
  if (panel === "performance") drawCharts();
}

async function loadJSON(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Could not load ${url}.`);
  return response.json();
}

async function init() {
  [campus, basemap] = await Promise.all([loadJSON("/api/campus"), loadJSON("/static/basemap.geojson")]);
  navigator = makeMap("campus-map");
  drawNavigator(true);

  const tabs = [...document.querySelectorAll("[data-panel]")];
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => openPanel(tab.dataset.panel));
    tab.addEventListener("keydown", event => {
      const offset = {ArrowLeft: -1, ArrowRight: 1}[event.key];
      if (offset === undefined) return;
      event.preventDefault();
      const next = tabs[(index + offset + tabs.length) % tabs.length];
      openPanel(next.dataset.panel);
      next.focus();
    });
  });
  byId("trip").addEventListener("submit", event => {
    event.preventDefault();
    findParking();
  });
  byId("period").addEventListener("change", () => {
    events.length = 0;
    findParking(`${statusText(byId("period").value)} baseline restored.`);
  });
  byId("graph-toggle").addEventListener("click", event => {
    graphVisible = !graphVisible;
    event.currentTarget.textContent = graphVisible ? "Hide graph" : "Show graph";
    event.currentTarget.setAttribute("aria-pressed", graphVisible);
    drawNavigator(false);
  });
  for (const key of weightKeys) {
    const slider = byId(`weight-${key}`);
    slider.addEventListener("input", () => { byId(`value-${key}`).value = slider.value; });
    slider.addEventListener("change", () => findParking("Route preferences updated."));
  }
  for (const garage of campus.garages) {
    const input = byId(`occupancy-${garage}`);
    input.addEventListener("change", () => {
      if (input.value === "" || !input.reportValidity()) {
        if (result) input.value = result.conditions.occupancy[garage];
        return;
      }
      events.push({kind: "occupancy", target: garage, value: Number(input.value)});
      findParking(`${shortName(garage)} occupancy updated.`);
    });
  }
  for (const button of document.querySelectorAll("[data-event]")) {
    button.addEventListener("click", () => {
      const target = button.dataset.target ? byId(button.dataset.target).value : undefined;
      events.push({kind: button.dataset.event, target});
      const detail = target ? ` at ${campus.nodes[target] ? shortName(target) :
        byId("road-target").selectedOptions[0].textContent}` : "";
      findParking(`${button.textContent}${detail}.`);
    });
  }
  byId("reset").addEventListener("click", () => {
    events.length = 0;
    findParking("Baseline conditions restored.");
  });
  byId("leg").addEventListener("change", resetSearch);
  byId("play").addEventListener("click", () => {
    if (timer === null) timer = setInterval(advance, 750);
    advance();
  });
  byId("pause").addEventListener("click", () => { stopPlayback(); drawTrace(); });
  byId("next").addEventListener("click", () => { stopPlayback(); advance(); });
  byId("restart").addEventListener("click", resetSearch);
  await findParking();
}

init().catch(error => { byId("route-status").textContent = error.message; });
