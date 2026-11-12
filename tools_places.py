"""Google Maps tools — place search, opening hours, travel times, transit directions,
route ordering, KML export.

Cost rules (see maps_budget.py for the spending guard and cache):
- Coordinates: OpenStreetMap (Nominatim, free) first; Google Text Search Pro only as fallback.
- Opening hours: Google Place Details Enterprise, looked up via a free IDs-only Text Search.
- Walking and public transport times: Google Routes, Essentials tier only (no traffic).
- Driving / taxi times: OSRM (free, OpenStreetMap) × a city factor. Google is never
  used for driving.

The Google key is read from GOOGLE_MAPS_API_KEY, either from the environment or
from the gitignored .env file next to this module.
"""

import itertools
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

import maps_budget as budget

PLACES_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
PLACES_DETAILS_URL = "https://places.googleapis.com/v1/places/"
MATRIX_URL = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = os.environ.get("OSRM_URL", "https://router.project-osrm.org")
USER_AGENT = "google-workspace-mcp/0.1 (personal trip planning)"

MODES = ("WALK", "TRANSIT", "DRIVE")
TRANSIT_VEHICLES = ("BUS", "SUBWAY", "TRAIN", "LIGHT_RAIL", "RAIL")
BRUTE_FORCE_LIMIT = 8
DEFAULT_TAXI_TIME_FACTOR = 1.3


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


def _http_json(req: urllib.request.Request, label: str):
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        raise RuntimeError(f"{label} error {e.code}: {detail}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"{label} unreachable: {e.reason}") from None


def _google(url: str, field_mask: str, body: dict | None = None):
    headers = {"X-Goog-Api-Key": _api_key(), "X-Goog-FieldMask": field_mask}
    if body is None:
        req = urllib.request.Request(url, headers=headers, method="GET")
    else:
        headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            url, data=json.dumps(body).encode(), headers=headers, method="POST"
        )
    return _http_json(req, "Google Maps API")


_nominatim_lock = threading.Lock()
_nominatim_last = 0.0


def _nominatim(query: str, limit: int):
    global _nominatim_last
    params = urllib.parse.urlencode(
        {"q": query, "format": "jsonv2", "limit": limit, "addressdetails": 0}
    )
    with _nominatim_lock:
        # Nominatim usage policy: max 1 request per second.
        wait = 1.05 - (time.monotonic() - _nominatim_last)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(
            f"{NOMINATIM_URL}?{params}", headers={"User-Agent": USER_AGENT}
        )
        try:
            return _http_json(req, "Nominatim")
        finally:
            _nominatim_last = time.monotonic()


def _latlng(p: dict) -> tuple[float, float]:
    if p.get("lat") is None or p.get("lng") is None:
        raise ValueError(
            f"Place {p.get('name', p)} needs lat and lng (use places_search)."
        )
    return round(float(p["lat"]), 5), round(float(p["lng"]), 5)


def _waypoint(p: dict) -> dict:
    lat, lng = _latlng(p)
    return {"location": {"latLng": {"latitude": lat, "longitude": lng}}}


def _seconds(duration: str | None) -> int | None:
    # Routes API durations look like "1234s"
    return int(duration.rstrip("s")) if duration else None


def _minutes(seconds: float | None) -> int | None:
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


def _maps_search_url(name: str, lat=None, lng=None) -> str:
    q = name if lat is None else f"{name} {lat},{lng}"
    return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(q)


# ── Place search ─────────────────────────────────────────────────────────────


def places_search(
    query: str, max_results: int = 3, language: str = "en", source: str = "auto"
) -> str:
    """Find places by text. source: auto (OSM first, Google if OSM finds nothing),
    osm, or google."""
    source = source.lower()
    if source not in ("auto", "osm", "google"):
        raise ValueError("source must be auto, osm or google")

    if source in ("auto", "osm"):
        key = {"q": query, "n": max_results}
        results = budget.cache_get("osm_search", key)
        cached = results is not None
        if not cached:
            results = [
                {
                    "source": "osm",
                    "name": r.get("name") or r.get("display_name", "").split(",")[0],
                    "address": r.get("display_name", ""),
                    "lat": float(r["lat"]),
                    "lng": float(r["lon"]),
                    "maps_url": _maps_search_url(
                        r.get("name") or query, r["lat"], r["lon"]
                    ),
                    "osm_type": r.get("category", ""),
                }
                for r in _nominatim(query, max_results)
            ]
            budget.cache_put("osm_search", key, results)
        if results or source == "osm":
            return json.dumps(
                {"source": "osm", "cached": cached, "results": results},
                indent=2,
                ensure_ascii=False,
            )

    key = {"q": query, "n": max_results, "lang": language}
    results = budget.cache_get("google_search", key)
    cached = results is not None
    if not cached:
        budget.charge("text_search_pro", 1)
        fields = "places.id,places.displayName,places.formattedAddress,places.location,places.googleMapsUri"
        data = _google(
            PLACES_SEARCH_URL,
            fields,
            {"textQuery": query, "pageSize": max_results, "languageCode": language},
        )
        results = []
        for p in data.get("places", []):
            loc = p.get("location", {})
            results.append(
                {
                    "source": "google",
                    "place_id": p.get("id"),
                    "name": p.get("displayName", {}).get("text", ""),
                    "address": p.get("formattedAddress", ""),
                    "lat": loc.get("latitude"),
                    "lng": loc.get("longitude"),
                    "maps_url": p.get("googleMapsUri", ""),
                }
            )
        budget.cache_put("google_search", key, results)
    return json.dumps(
        {"source": "google", "cached": cached, "results": results},
        indent=2,
        ensure_ascii=False,
    )


def places_opening_hours(name: str, lat: float, lng: float, place_id: str = "") -> str:
    """Weekly opening hours from Google. Finds the place_id with a free IDs-only search
    near lat/lng if none is given; the hours lookup itself is Place Details Enterprise."""
    if not place_id:
        key = {"name": name, "lat": round(lat, 4), "lng": round(lng, 4)}
        place_id = budget.cache_get("place_id", key)
        if not place_id:
            budget.charge("text_search_ids_only", 1)
            data = _google(
                PLACES_SEARCH_URL,
                "places.id",
                {
                    "textQuery": name,
                    "pageSize": 1,
                    "locationBias": {
                        "circle": {
                            "center": {"latitude": lat, "longitude": lng},
                            "radius": 500.0,
                        }
                    },
                },
            )
            places = data.get("places", [])
            if not places:
                return json.dumps({"name": name, "found": False, "opening_hours": []})
            place_id = places[0]["id"]
            budget.cache_put("place_id", key, place_id)

    hours = budget.cache_get("hours", place_id)
    cached = hours is not None
    if not cached:
        budget.charge("place_details_enterprise", 1)
        data = _google(
            PLACES_DETAILS_URL + urllib.parse.quote(place_id),
            "displayName,regularOpeningHours.weekdayDescriptions",
        )
        hours = {
            "google_name": data.get("displayName", {}).get("text", ""),
            "opening_hours": data.get("regularOpeningHours", {}).get(
                "weekdayDescriptions", []
            ),
        }
        budget.cache_put("hours", place_id, hours)
    return json.dumps(
        {"name": name, "place_id": place_id, "found": True, "cached": cached, **hours},
        indent=2,
        ensure_ascii=False,
    )


# ── Travel times ─────────────────────────────────────────────────────────────


def _pair_key(mode: str, a: dict, b: dict, departure: str):
    return {"m": mode, "a": _latlng(a), "b": _latlng(b), "t": departure}


def _google_pairs(
    points: list[dict], pairs: list[tuple[int, int]], mode: str, departure: str = ""
) -> tuple[dict, dict]:
    """Seconds per (i, j) for WALK or TRANSIT, using the cache and only paying for
    missing pairs. Returns (seconds_by_pair, stats)."""
    dep = departure if mode == "TRANSIT" else ""
    result, missing = {}, {}
    for i, j in pairs:
        hit = budget.cache_get("pair", _pair_key(mode, points[i], points[j], dep))
        if hit is not None:
            result[(i, j)] = hit["s"]
        else:
            missing.setdefault(i, []).append(j)

    paid = sum(len(js) for js in missing.values())
    if paid:
        # Check the whole batch up front so a day is never half-fetched.
        budget.charge("route_matrix_essentials", paid)
    for i, js in missing.items():
        body = {
            "origins": [{"waypoint": _waypoint(points[i])}],
            "destinations": [{"waypoint": _waypoint(points[j])} for j in js],
            "travelMode": mode,
        }
        if dep:
            body["departureTime"] = dep
        data = _google(MATRIX_URL, "destinationIndex,duration,condition", body)
        for el in data if isinstance(data, list) else []:
            j = js[el.get("destinationIndex", 0)]
            sec = (
                _seconds(el.get("duration"))
                if el.get("condition") == "ROUTE_EXISTS"
                else None
            )
            result[(i, j)] = sec
            budget.cache_put(
                "pair", _pair_key(mode, points[i], points[j], dep), {"s": sec}
            )
    return result, {"cached": len(pairs) - paid, "paid_elements": paid}


def _osrm_drive(
    points: list[dict], pairs: list[tuple[int, int]], factor: float
) -> tuple[dict, dict]:
    """Free-flow driving seconds from OSRM, multiplied by `factor` for city traffic."""
    result, missing = {}, []
    for i, j in pairs:
        hit = budget.cache_get("pair", _pair_key("OSRM", points[i], points[j], ""))
        if hit is not None:
            result[(i, j)] = hit["s"]
        else:
            missing.append((i, j))
    if missing:
        idx = sorted({k for p in missing for k in p})
        pos = {k: n for n, k in enumerate(idx)}
        coords = ";".join(
            f"{_latlng(points[k])[1]},{_latlng(points[k])[0]}" for k in idx
        )
        sources = ";".join(str(pos[i]) for i in sorted({i for i, _ in missing}))
        dests = ";".join(str(pos[j]) for j in sorted({j for _, j in missing}))
        src_list = sorted({i for i, _ in missing})
        dst_list = sorted({j for _, j in missing})
        url = (
            f"{OSRM_URL}/table/v1/driving/{coords}"
            f"?annotations=duration&sources={sources}&destinations={dests}"
        )
        data = _http_json(
            urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), "OSRM"
        )
        if data.get("code") != "Ok":
            raise RuntimeError(
                f"OSRM error: {data.get('code')} {data.get('message', '')}"
            )
        for si, i in enumerate(src_list):
            for di, j in enumerate(dst_list):
                if i == j:
                    continue
                sec = data["durations"][si][di]
                budget.cache_put(
                    "pair", _pair_key("OSRM", points[i], points[j], ""), {"s": sec}
                )
                if (i, j) in missing:
                    result[(i, j)] = sec
    scaled = {k: (None if v is None else v * factor) for k, v in result.items()}
    return scaled, {
        "source": "osrm",
        "factor": factor,
        "cached": len(pairs) - len(missing),
    }


def maps_route_matrix(
    places: list[dict],
    mode: str = "WALK",
    departure_time: str = "",
    taxi_time_factor: float = DEFAULT_TAXI_TIME_FACTOR,
) -> str:
    """Travel time in minutes between every pair of places for one mode."""
    mode = mode.upper()
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    n = len(places)
    pairs = [(i, j) for i in range(n) for j in range(n) if i != j]
    if mode == "DRIVE":
        secs, stats = _osrm_drive(places, pairs, taxi_time_factor)
    else:
        secs, stats = _google_pairs(places, pairs, mode, departure_time)
    names = [p.get("name", str(i)) for i, p in enumerate(places)]
    legs = [
        {
            "from": names[i],
            "to": names[j],
            "minutes": _minutes(secs.get((i, j))),
            "route_exists": secs.get((i, j)) is not None,
        }
        for i, j in pairs
    ]
    return json.dumps(
        {"mode": mode, "departure_time": departure_time, "usage": stats, "legs": legs},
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

    cached = budget.cache_get("transit", body)
    if cached is not None:
        return json.dumps({**cached, "cached": True}, indent=2, ensure_ascii=False)

    budget.charge("compute_routes_essentials", 1)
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
    data = _google(ROUTES_URL, fields, body)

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
    if routes:
        result = {"routes": routes}
    else:
        result = {
            "routes": [],
            "note": "No public transport route found for this time. "
            "Timetables may not be published yet for this date.",
        }
    budget.cache_put("transit", body, result)
    return json.dumps({**result, "cached": False}, indent=2, ensure_ascii=False)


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


def _needed_pairs(n: int) -> list[tuple[int, int]]:
    """Legs that can appear in a route: start → place, place → place, place → end.
    Start → end only when there are no places."""
    if n == 2:
        return [(0, 1)]
    middle = range(1, n - 1)
    origins = [0, *middle]
    dests = [*middle, n - 1]
    return [(i, j) for i in origins for j in dests if i != j and (i, j) != (0, n - 1)]


def maps_optimize_route(
    start: dict,
    places: list[dict],
    end: dict = None,
    start_time: str = "09:00",
    date: str = "",
    utc_offset_hours: float = 0,
    end_by: str = "",
    rules: dict = None,
    dry_run: bool = False,
) -> str:
    """Order places to minimise travel time, choosing walk / transit / taxi per leg."""
    rules = rules or {}
    end = end or start
    points = [start] + places + [end]
    n = len(points)
    if n > 10:
        raise ValueError("At most 8 places per day (10 points incl. start and end).")
    max_walk = rules.get("max_walk_minutes", 20)
    factor = rules.get("taxi_time_factor", DEFAULT_TAXI_TIME_FACTOR)

    departure = ""
    if date:
        local = datetime.fromisoformat(f"{date}T{start_time}:00")
        departure = (local - timedelta(hours=utc_offset_hours)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

    pairs = _needed_pairs(n)

    if dry_run:
        walk_missing = [
            p
            for p in pairs
            if not budget.cache_has(
                "pair", _pair_key("WALK", points[p[0]], points[p[1]], "")
            )
        ]
        transit_missing = [
            p
            for p in pairs
            if not budget.cache_has(
                "pair", _pair_key("TRANSIT", points[p[0]], points[p[1]], departure)
            )
        ]
        return json.dumps(
            {
                "dry_run": True,
                "legs_considered": len(pairs),
                "google_route_matrix_elements": {
                    "walk": len(walk_missing),
                    "transit_at_most": len(transit_missing),
                    "note": "Transit is only fetched for legs over "
                    f"{max_walk} min on foot, so the real number is usually lower.",
                },
                "driving": "OSRM (free)",
                "usage_so_far": budget.usage_report(),
            },
            indent=2,
        )

    walk, walk_stats = _google_pairs(points, pairs, "WALK")
    far = [p for p in pairs if walk.get(p) is None or walk[p] / 60 > max_walk]
    transit, transit_stats = ({}, {"cached": 0, "paid_elements": 0})
    warnings = {}
    if far:
        if departure:
            transit, transit_stats = _google_pairs(points, far, "TRANSIT", departure)
        else:
            warnings["transit"] = "No date given, so public transport was not checked."
    drive, drive_stats = ({}, {"source": "osrm", "factor": factor, "cached": 0})
    if far:
        drive, drive_stats = _osrm_drive(points, far, factor)

    leg = [[("NONE", None)] * n for _ in range(n)]
    for i, j in pairs:
        leg[i][j] = _choose_mode(
            _minutes(walk.get((i, j))),
            _minutes(transit.get((i, j))),
            _minutes(drive.get((i, j))),
            rules,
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

    if len(middle) <= 1:
        best, method = middle, "single"
    elif len(middle) <= BRUTE_FORCE_LIMIT:
        best = min((list(o) for o in itertools.permutations(middle)), key=score)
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
            "walk": _minutes(walk.get((i, j))),
            "transit": _minutes(transit.get((i, j))),
            "taxi": _minutes(drive.get((i, j))),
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
        "transit_times_based_on": departure or "not checked (no date)",
        "taxi_times": f"OSRM free-flow × {factor}",
        "usage": {"walk": walk_stats, "transit": transit_stats, "drive": drive_stats},
    }
    if warnings:
        result["warnings"] = warnings
    if not ok:
        result["note"] = (
            "No order meets every fixed time / opening window. The schedule shows "
            "the least-bad order; check which stop runs late."
        )
    return json.dumps(result, indent=2, ensure_ascii=False)


# ── Usage ────────────────────────────────────────────────────────────────────


def maps_usage() -> str:
    """Month-to-date Google Maps usage per SKU against the guard and free allowance."""
    return json.dumps(budget.usage_report(), indent=2)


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
