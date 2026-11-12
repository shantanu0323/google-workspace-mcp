"""Google Maps tools — place search, travel times, transit directions, route ordering, KML export.

Uses the Places API (New) and Routes API with an API key (not OAuth).
The key is read from GOOGLE_MAPS_API_KEY, either from the environment or from
the gitignored .env file next to this module.
"""

import itertools
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

PLACES_URL = "https://places.googleapis.com/v1/places:searchText"
MATRIX_URL = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"

MODES = ("WALK", "TRANSIT", "DRIVE")
TRANSIT_VEHICLES = ("BUS", "SUBWAY", "TRAIN", "LIGHT_RAIL", "RAIL")
BRUTE_FORCE_LIMIT = 8


# ── Plumbing ─────────────────────────────────────────────────────────────────


def _api_key() -> str:
    key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if key:
        return key
    env_file = Path(__file__).parent / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GOOGLE_MAPS_API_KEY" and value.strip():
                return value.strip().strip('"').strip("'")
    raise RuntimeError(
        "GOOGLE_MAPS_API_KEY is not set. Copy .env.example to .env and fill it in "
        f"({env_file}). See README → Maps."
    )


def _post(url: str, body: dict, field_mask: str):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": _api_key(),
            "X-Goog-FieldMask": field_mask,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        raise RuntimeError(f"Google Maps API error {e.code}: {detail}") from None


def _waypoint(p: dict) -> dict:
    if p.get("place_id"):
        return {"placeId": p["place_id"]}
    return {
        "location": {
            "latLng": {"latitude": float(p["lat"]), "longitude": float(p["lng"])}
        }
    }


def _seconds(duration: str | None) -> int | None:
    # Routes API durations look like "1234s"
    return int(duration.rstrip("s")) if duration else None


def _minutes(seconds: int | None) -> int | None:
    return None if seconds is None else round(seconds / 60)


def _hhmm_to_min(value: str) -> int:
    h, m = value.split(":")
    return int(h) * 60 + int(m)


def _min_to_hhmm(value: float) -> str:
    value = int(round(value))
    return f"{value // 60:02d}:{value % 60:02d}"


def _local_time(rfc3339: str | None) -> str:
    if not rfc3339:
        return ""
    try:
        return datetime.fromisoformat(rfc3339.replace("Z", "+00:00")).isoformat()
    except ValueError:
        return rfc3339


# ── Place search ─────────────────────────────────────────────────────────────


def places_search(query: str, max_results: int = 3, language: str = "en") -> str:
    """Find places by text and return id, address, coordinates, Maps link and opening hours."""
    fields = ",".join(
        f"places.{f}"
        for f in (
            "id",
            "displayName",
            "formattedAddress",
            "location",
            "googleMapsUri",
            "regularOpeningHours.weekdayDescriptions",
            "types",
        )
    )
    data = _post(
        PLACES_URL,
        {"textQuery": query, "pageSize": max_results, "languageCode": language},
        fields,
    )
    results = []
    for p in data.get("places", []):
        loc = p.get("location", {})
        results.append(
            {
                "place_id": p.get("id"),
                "name": p.get("displayName", {}).get("text", ""),
                "address": p.get("formattedAddress", ""),
                "lat": loc.get("latitude"),
                "lng": loc.get("longitude"),
                "maps_url": p.get("googleMapsUri", ""),
                "opening_hours": p.get("regularOpeningHours", {}).get(
                    "weekdayDescriptions", []
                ),
                "types": p.get("types", []),
            }
        )
    return json.dumps(results, indent=2, ensure_ascii=False)


# ── Travel time matrix ───────────────────────────────────────────────────────


def _matrix(
    points: list[dict], mode: str, departure_time: str = ""
) -> list[list[int | None]]:
    body = {
        "origins": [{"waypoint": _waypoint(p)} for p in points],
        "destinations": [{"waypoint": _waypoint(p)} for p in points],
        "travelMode": mode,
    }
    if mode == "DRIVE":
        body["routingPreference"] = (
            "TRAFFIC_AWARE" if departure_time else "TRAFFIC_UNAWARE"
        )
    if departure_time and mode in ("DRIVE", "TRANSIT"):
        body["departureTime"] = departure_time
    data = _post(MATRIX_URL, body, "originIndex,destinationIndex,duration,condition")
    n = len(points)
    grid: list[list[int | None]] = [
        [0 if i == j else None for j in range(n)] for i in range(n)
    ]
    for el in data if isinstance(data, list) else []:
        i, j = el.get("originIndex", 0), el.get("destinationIndex", 0)
        if i != j and el.get("condition") == "ROUTE_EXISTS":
            grid[i][j] = _seconds(el.get("duration"))
    return grid


def maps_route_matrix(
    places: list[dict], mode: str = "TRANSIT", departure_time: str = ""
) -> str:
    """Travel time in minutes between every pair of places for one mode."""
    mode = mode.upper()
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if mode == "TRANSIT" and len(places) > 10:
        raise ValueError("TRANSIT matrix supports at most 10 places per call")
    grid = _matrix(places, mode, departure_time)
    names = [p.get("name", str(i)) for i, p in enumerate(places)]
    rows = []
    for i, row in enumerate(grid):
        for j, sec in enumerate(row):
            if i != j:
                rows.append(
                    {
                        "from": names[i],
                        "to": names[j],
                        "minutes": _minutes(sec),
                        "route_exists": sec is not None,
                    }
                )
    return json.dumps(
        {"mode": mode, "departure_time": departure_time, "legs": rows},
        indent=2,
        ensure_ascii=False,
    )


# ── Transit directions ───────────────────────────────────────────────────────


def maps_transit_directions(
    origin: dict,
    destination: dict,
    departure_time: str = "",
    arrival_time: str = "",
    vehicle_types: list[str] = None,
    preference: str = "",
    alternatives: bool = False,
) -> str:
    """Step-by-step public transport route with lines, stops and scheduled times."""
    body = {
        "origin": _waypoint(origin),
        "destination": _waypoint(destination),
        "travelMode": "TRANSIT",
        "computeAlternativeRoutes": alternatives,
    }
    if departure_time:
        body["departureTime"] = departure_time
    if arrival_time:
        body["arrivalTime"] = arrival_time
    prefs = {}
    if vehicle_types:
        bad = [v for v in vehicle_types if v.upper() not in TRANSIT_VEHICLES]
        if bad:
            raise ValueError(
                f"vehicle_types must be from {TRANSIT_VEHICLES}, got {bad}"
            )
        prefs["allowedTravelModes"] = [v.upper() for v in vehicle_types]
    if preference:
        prefs["routingPreference"] = (
            preference.upper()
        )  # LESS_WALKING or FEWER_TRANSFERS
    if prefs:
        body["transitPreferences"] = prefs

    fields = ",".join(
        (
            "routes.duration",
            "routes.distanceMeters",
            "routes.legs.steps.travelMode",
            "routes.legs.steps.staticDuration",
            "routes.legs.steps.distanceMeters",
            "routes.legs.steps.transitDetails",
        )
    )
    data = _post(ROUTES_URL, body, fields)

    routes = []
    for r in data.get("routes", []):
        steps, walk_sec = [], 0
        for leg in r.get("legs", []):
            for s in leg.get("steps", []):
                if s.get("travelMode") == "WALK":
                    walk_sec += _seconds(s.get("staticDuration")) or 0
                    continue
                td = s.get("transitDetails")
                if not td:
                    continue
                if walk_sec:
                    steps.append({"type": "WALK", "minutes": _minutes(walk_sec)})
                    walk_sec = 0
                line = td.get("transitLine", {})
                stops = td.get("stopDetails", {})
                local = td.get("localizedValues", {})
                dep_local = local.get("departureTime", {})
                arr_local = local.get("arrivalTime", {})
                steps.append(
                    {
                        "type": line.get("vehicle", {}).get("type", "TRANSIT"),
                        "line": line.get("nameShort") or line.get("name", ""),
                        "line_name": line.get("name", ""),
                        "agency": ", ".join(
                            a.get("name", "") for a in line.get("agencies", [])
                        ),
                        "headsign": td.get("headsign", ""),
                        "from_stop": stops.get("departureStop", {}).get("name", ""),
                        "to_stop": stops.get("arrivalStop", {}).get("name", ""),
                        "departs_local": dep_local.get("time", {}).get("text", ""),
                        "arrives_local": arr_local.get("time", {}).get("text", ""),
                        "time_zone": dep_local.get("timeZone", ""),
                        "departs_utc": _local_time(stops.get("departureTime")),
                        "arrives_utc": _local_time(stops.get("arrivalTime")),
                        "stop_count": td.get("stopCount"),
                        "minutes": _minutes(_seconds(s.get("staticDuration"))),
                    }
                )
        if walk_sec:
            steps.append({"type": "WALK", "minutes": _minutes(walk_sec)})
        routes.append(
            {
                "total_minutes": _minutes(_seconds(r.get("duration"))),
                "distance_km": round(r.get("distanceMeters", 0) / 1000, 1),
                "steps": steps,
            }
        )
    if not routes:
        return json.dumps(
            {
                "routes": [],
                "note": "No public transport route found for this "
                "time. Timetables may not be published yet for this date.",
            }
        )
    return json.dumps({"routes": routes}, indent=2, ensure_ascii=False)


# ── Route ordering ───────────────────────────────────────────────────────────


def _choose_mode(walk, transit, drive, rules: dict):
    """Return (mode, minutes) for one leg using the skill's decision rules."""
    max_walk = rules.get("max_walk_minutes", 20)
    ratio = rules.get("taxi_if_transit_ratio", 1.5)
    min_saving = rules.get("taxi_min_saving_minutes", 15)
    transit_buffer = rules.get("transit_buffer_minutes", 10)
    taxi_buffer = rules.get("taxi_buffer_minutes", 5)

    if walk is not None and walk <= max_walk:
        return "WALK", walk
    t = transit + transit_buffer if transit is not None else None
    d = drive + taxi_buffer if drive is not None else None
    if t is None and d is None:
        return ("WALK", walk) if walk is not None else ("NONE", None)
    if t is None:
        return "TAXI", d
    if d is None:
        return "TRANSIT", t
    if transit > ratio * drive and (t - d) >= min_saving:
        return "TAXI", d
    return "TRANSIT", t


def _simulate(order, stops, leg, start_min, end_fixed):
    """Walk the day in this order. Returns (feasible, travel_min, wait_min, timeline)."""
    clock, travel, wait, timeline, ok = start_min, 0, 0, [], True
    prev = 0
    for idx in order:
        mode, mins = leg[prev][idx]
        if mins is None:
            return False, float("inf"), 0, []
        clock += mins
        travel += mins
        s = stops[idx]
        arrive = clock
        earliest = s.get("_open")
        fixed = s.get("_fixed")
        if fixed is not None:
            if clock > fixed:
                ok = False
            earliest = fixed
        if earliest is not None and clock < earliest:
            wait += earliest - clock
            clock = earliest
        start = clock
        clock += s.get("stay_minutes", 60)
        close = s.get("_close")
        if close is not None and clock > close:
            ok = False
        timeline.append(
            {
                "stop": idx,
                "travel_mode": mode,
                "travel_minutes": mins,
                "arrive": arrive,
                "start": start,
                "leave": clock,
            }
        )
        prev = idx
    mode, mins = leg[prev][len(stops) - 1]
    if mins is None:
        return False, float("inf"), 0, []
    clock += mins
    travel += mins
    if end_fixed is not None and clock > end_fixed:
        ok = False
    timeline.append(
        {
            "stop": len(stops) - 1,
            "travel_mode": mode,
            "travel_minutes": mins,
            "arrive": clock,
            "start": clock,
            "leave": clock,
        }
    )
    return ok, travel, wait, timeline


def _two_opt(order, cost):
    best, best_cost = order[:], cost(order)
    improved = True
    while improved:
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                cand = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                c = cost(cand)
                if c < best_cost:
                    best, best_cost, improved = cand, c, True
    return best


def maps_optimize_route(
    start: dict,
    places: list[dict],
    end: dict = None,
    start_time: str = "09:00",
    date: str = "",
    utc_offset_hours: float = 0,
    end_by: str = "",
    rules: dict = None,
) -> str:
    """Order places to minimise travel time, choosing walk / transit / taxi per leg."""
    rules = rules or {}
    end = end or start
    points = [start] + places + [end]
    if len(points) > 10:
        raise ValueError("At most 8 places per day (10 points incl. start and end).")

    departure = ""
    if date:
        local = datetime.fromisoformat(f"{date}T{start_time}:00")
        departure = (local - timedelta(hours=utc_offset_hours)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

    grids = {}
    for mode in MODES:
        try:
            grids[mode] = _matrix(points, mode, departure if mode != "WALK" else "")
        except RuntimeError as e:
            if mode == "WALK":
                raise
            grids[mode] = [[None] * len(points) for _ in points]
            grids[f"{mode}_error"] = str(e)

    n = len(points)
    leg = [[("NONE", None)] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                leg[i][j] = _choose_mode(
                    *(_minutes(grids[m][i][j]) for m in MODES), rules
                )

    stops = [dict(p) for p in points]
    for s in stops:
        if s.get("open"):
            s["_open"] = _hhmm_to_min(s["open"])
        if s.get("close"):
            s["_close"] = _hhmm_to_min(s["close"])
        if s.get("fixed_time"):
            s["_fixed"] = _hhmm_to_min(s["fixed_time"])

    start_min = _hhmm_to_min(start_time)
    end_fixed = _hhmm_to_min(end_by) if end_by else None
    middle = list(range(1, n - 1))

    def score(order):
        ok, travel, wait, _ = _simulate(order, stops, leg, start_min, end_fixed)
        return (0 if ok else 1, travel, wait)

    if len(middle) <= BRUTE_FORCE_LIMIT:
        best = min(
            (list(o) for o in itertools.permutations(middle)), key=score, default=[]
        )
        method = "exhaustive"
    else:
        best = _two_opt(middle, score)
        method = "2-opt"

    ok, travel, wait, timeline = _simulate(best, stops, leg, start_min, end_fixed)
    given_ok, given_travel, _, _ = _simulate(middle, stops, leg, start_min, end_fixed)

    schedule = [{"place": start.get("name", "Start"), "leave": start_time}]
    for t in timeline:
        p = points[t["stop"]]
        schedule.append(
            {
                "travel_mode": t["travel_mode"],
                "travel_minutes": t["travel_minutes"],
                "place": p.get("name", ""),
                "arrive": _min_to_hhmm(t["arrive"]),
                "start": _min_to_hhmm(t["start"]),
                "leave": _min_to_hhmm(t["leave"]),
            }
        )

    raw_minutes = {}
    for k in range(len(timeline)):
        i = 0 if k == 0 else timeline[k - 1]["stop"]
        j = timeline[k]["stop"]
        raw_minutes[f"{points[i].get('name', i)} → {points[j].get('name', j)}"] = {
            m.lower(): _minutes(grids[m][i][j]) for m in MODES
        }

    result = {
        "feasible": ok,
        "method": method,
        "total_travel_minutes": travel,
        "total_wait_minutes": wait,
        "input_order_travel_minutes": given_travel if given_ok else None,
        "minutes_saved_vs_input_order": (given_travel - travel) if given_ok else None,
        "schedule": schedule,
        "leg_options_minutes": raw_minutes,
        "transit_times_based_on": departure
        or "no departure time (timetable not applied)",
    }
    errors = {k: v for k, v in grids.items() if k.endswith("_error")}
    if errors:
        result["warnings"] = errors
    if not ok:
        result["note"] = (
            "No order meets every fixed time / opening window. The schedule shows "
            "the least-bad order; check which stop runs late."
        )
    return json.dumps(result, indent=2, ensure_ascii=False)


# ── KML export ───────────────────────────────────────────────────────────────


def maps_export_kml(title: str, layers: list[dict], output_path: str) -> str:
    """Write a KML file for Google My Maps. One folder (layer) per entry in layers."""
    if len(layers) > 10:
        raise ValueError("Google My Maps supports at most 10 layers.")
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<kml xmlns="http://www.opengis.net/kml/2.2">',
        "  <Document>",
        f"    <name>{escape(title)}</name>",
    ]
    count = 0
    for layer in layers:
        out += ["    <Folder>", f"      <name>{escape(layer['name'])}</name>"]
        for p in layer.get("places", []):
            desc = p.get("description", "")
            if p.get("maps_url"):
                desc = f"{desc} · {p['maps_url']}" if desc else p["maps_url"]
            out += [
                "      <Placemark>",
                f"        <name>{escape(p['name'])}</name>",
                f"        <description>{escape(desc)}</description>",
                f"        <Point><coordinates>{float(p['lng'])},{float(p['lat'])},0</coordinates></Point>",
                "      </Placemark>",
            ]
            count += 1
        out.append("    </Folder>")
    out += ["  </Document>", "</kml>", ""]
    path = Path(output_path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8")
    return json.dumps({"path": str(path), "layers": len(layers), "placemarks": count})
