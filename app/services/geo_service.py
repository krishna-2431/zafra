import math

AREA_COORDS = {
    "Indiranagar": (12.9784, 77.6408),
    "Koramangala": (12.9352, 77.6245),
    "Jayanagar": (12.9308, 77.5838),
    "HSR Layout": (12.9121, 77.6446),
    "Whitefield": (12.9698, 77.7500),
    "Malleshwaram": (13.0031, 77.5643),
    "Church Street": (12.9752, 77.6048),
    "MG Road": (12.9756, 77.6066),
    "Lavelle Road": (12.9716, 77.5965),
    "BTM Layout": (12.9166, 77.6101),
    "Marathahalli": (12.9591, 77.6974),
    "Ulsoor": (12.9817, 77.6285),
    "Hebbal": (13.0358, 77.5970),
    "Yelahanka": (13.1007, 77.5963),
    "Bellandur": (12.9259, 77.6762),
    "Sarjapur Road": (12.9102, 77.6845),
    "Banashankari": (12.9255, 77.5468),
    "Rajajinagar": (12.9982, 77.5530),
    "Sadashivanagar": (13.0068, 77.5813),
    "Frazer Town": (12.9980, 77.6140),
    "Richmond Town": (12.9660, 77.6010),
    "JP Nagar": (12.9063, 77.5857),
    "Electronic City": (12.8456, 77.6603),
    "Kalyan Nagar": (13.0221, 77.6403),
    # Vijayawada areas
    "Benz Circle": (16.4983, 80.6485),
    "Labbipet": (16.5042, 80.6410),
    "Governorpet": (16.5131, 80.6258),
    "Patamata": (16.4956, 80.6645),
    "Suryaraopet": (16.5135, 80.6352),
    "Bhavanipuram": (16.5262, 80.5882),
    "Poranki": (16.4730, 80.7033),
    "Autonagar": (16.4988, 80.6805),
    "Gunadala": (16.5240, 80.6615),
    "Mogalrajapuram": (16.5082, 80.6462),
    "MG Road (VJA)": (16.5062, 80.6480),
}

DEFAULT_BENGALURU = (12.9716, 77.5946)


def coords_for_area(area: str | None, jitter_seed: int = 0) -> tuple[float, float]:
    base_lat, base_lng = AREA_COORDS.get((area or "").strip(), DEFAULT_BENGALURU)
    # Small deterministic spread so multiple kitchens in one area remain distinct pins.
    lat_offset = ((jitter_seed * 37) % 19 - 9) * 0.0014
    lng_offset = ((jitter_seed * 53) % 19 - 9) * 0.0014
    return round(base_lat + lat_offset, 6), round(base_lng + lng_offset, 6)


def validate_coords(lat_raw, lng_raw) -> tuple[tuple[float, float] | None, str | None]:
    try:
        lat = float(lat_raw)
        lng = float(lng_raw)
    except (TypeError, ValueError):
        return None, "Latitude and longitude must be valid numbers."
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lng <= 180.0):
        return None, "Coordinates are out of valid bounds."
    return (round(lat, 6), round(lng, 6)), None


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 2)


def compute_bearing(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lng2 - lng1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return round((math.degrees(math.atan2(y, x)) + 360.0) % 360.0, 1)


def build_route_points(
    start: tuple[float, float],
    end: tuple[float, float],
    steps: int = 16,
) -> list[tuple[float, float, float]]:
    lat1, lng1 = start
    lat2, lng2 = end
    mid_lat = (lat1 + lat2) / 2.0
    mid_lng = (lng1 + lng2) / 2.0
    # Slight curved offset to mimic city road routing instead of a ruler line.
    d_lat = lat2 - lat1
    d_lng = lng2 - lng1
    ctrl_lat = mid_lat - d_lng * 0.14
    ctrl_lng = mid_lng + d_lat * 0.14

    pts = []
    for i in range(steps + 1):
        t = i / steps
        lat = ((1 - t) ** 2) * lat1 + 2 * (1 - t) * t * ctrl_lat + (t ** 2) * lat2
        lng = ((1 - t) ** 2) * lng1 + 2 * (1 - t) * t * ctrl_lng + (t ** 2) * lng2
        pts.append((round(lat, 6), round(lng, 6)))

    result = []
    for idx, (lat, lng) in enumerate(pts):
        nxt = pts[min(idx + 1, len(pts) - 1)]
        heading = compute_bearing(lat, lng, nxt[0], nxt[1]) if idx < len(pts) - 1 else 0.0
        result.append((lat, lng, heading))
    return result


def decode_polyline(encoded: str) -> list[tuple[float, float]]:
    if not encoded:
        return []
    points = []
    index = 0
    lat = 0
    lng = 0
    length = len(encoded)
    while index < length:
        shift = 0
        result = 0
        while index < length:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        lat += ~(result >> 1) if (result & 1) else (result >> 1)

        shift = 0
        result = 0
        while index < length:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        lng += ~(result >> 1) if (result & 1) else (result >> 1)

        points.append((round(lat / 1e5, 6), round(lng / 1e5, 6)))
    return points


def fetch_ola_route(
    start: tuple[float, float],
    end: tuple[float, float],
    api_key: str,
) -> dict | None:
    if not api_key:
        return None
    import json
    import urllib.parse
    import urllib.request

    params = urllib.parse.urlencode(
        {
            "origin": f"{start[0]},{start[1]}",
            "destination": f"{end[0]},{end[1]}",
            "api_key": api_key,
        }
    )
    url = f"https://api.olamaps.io/routing/v1/directions?{params}"
    req = urllib.request.Request(url, method="POST", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        routes = data.get("routes") or []
        if not routes:
            return None
        route = routes[0]
        encoded = route.get("overview_polyline") or ""
        coords = decode_polyline(encoded)
        if not coords:
            return None
        legs = route.get("legs") or []
        dist_m = sum(leg.get("distance", 0) for leg in legs)
        dur_s = sum(leg.get("duration", 0) for leg in legs)
        result = []
        for idx, (lat, lng) in enumerate(coords):
            nxt = coords[min(idx + 1, len(coords) - 1)]
            heading = compute_bearing(lat, lng, nxt[0], nxt[1]) if idx < len(coords) - 1 else 0.0
            result.append((lat, lng, heading))
        return {
            "source": "ola",
            "points": result,
            "distance_km": round(dist_m / 1000.0, 2) if dist_m else haversine_km(start[0], start[1], end[0], end[1]),
            "eta_mins": max(1, round(dur_s / 60.0)) if dur_s else max(1, round(haversine_km(start[0], start[1], end[0], end[1]) * 4.2)),
        }
    except Exception:
        return None


def get_route_with_fallback(
    start: tuple[float, float],
    end: tuple[float, float],
    api_key: str = "",
) -> dict:
    ola = fetch_ola_route(start, end, api_key)
    if ola is not None:
        return ola
    pts = build_route_points(start, end, steps=18)
    dist = haversine_km(start[0], start[1], end[0], end[1])
    return {
        "source": "fallback",
        "points": pts,
        "distance_km": dist,
        "eta_mins": max(1, round(dist * 4.2)),
    }


def _parse_ola_components(components: list | None, formatted_address: str = "", fallback_name: str = "") -> dict:
    city = ""
    area = ""
    pincode = ""
    line1 = fallback_name or ""
    for comp in (components or []):
        if not isinstance(comp, dict):
            continue
        types = comp.get("types") or []
        name = (comp.get("long_name") or comp.get("short_name") or "").strip()
        if not name:
            continue
        if "postal_code" in types and not pincode:
            pincode = name
        elif "locality" in types and not city:
            city = name
        elif ("sublocality" in types or "sublocality_level_1" in types or "postal_town" in types or "neighborhood" in types) and not area:
            area = name
        elif ("route" in types or "premise" in types or "street_address" in types) and not line1:
            line1 = name
    if not pincode and formatted_address:
        import re
        m = re.search(r"\b(\d{6})\b", formatted_address)
        if m:
            pincode = m.group(1)
    if not line1 and formatted_address:
        line1 = formatted_address.split(",")[0].strip()
    return {
        "line1": line1[:200],
        "area": (area or line1)[:120],
        "city": (city or "Bengaluru")[:80],
        "pincode": pincode[:10],
        "formatted_address": (formatted_address or fallback_name)[:260],
    }


def ola_autocomplete(query: str, api_key: str = "") -> list[dict]:
    q = (query or "").strip()
    if len(q) < 2:
        return []
    if api_key:
        import json
        import urllib.parse
        import urllib.request

        params = urllib.parse.urlencode({"input": q, "api_key": api_key})
        url = f"https://api.olamaps.io/places/v1/autocomplete?{params}"
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            results = []
            for p in (data.get("predictions") or [])[:6]:
                sf = p.get("structured_formatting") or {}
                loc = ((p.get("geometry") or {}).get("location") or {})
                results.append(
                    {
                        "source": "ola",
                        "place_id": p.get("place_id", ""),
                        "main_text": sf.get("main_text") or (p.get("description") or "").split(",")[0],
                        "secondary_text": sf.get("secondary_text") or p.get("description") or "",
                        "description": p.get("description") or "",
                        "lat": loc.get("lat"),
                        "lng": loc.get("lng"),
                    }
                )
            if results:
                return results
        except Exception:
            pass

    # Fallback local match if key missing/unavailable
    ql = q.lower()
    fallback = []
    for area_name, (lat, lng) in AREA_COORDS.items():
        if ql in area_name.lower() or ql in "bengaluru":
            fallback.append(
                {
                    "source": "local",
                    "place_id": "",
                    "main_text": area_name,
                    "secondary_text": f"{area_name}, Bengaluru",
                    "description": f"{area_name}, Bengaluru",
                    "lat": lat,
                    "lng": lng,
                }
            )
    if "vijay" in ql or "benz" in ql:
        fallback.insert(
            0,
            {
                "source": "local",
                "place_id": "",
                "main_text": "Benz Circle, Vijayawada",
                "secondary_text": "MG Road, Vijayawada, Andhra Pradesh 520010",
                "description": "Benz Circle, Vijayawada, Andhra Pradesh 520010",
                "lat": 16.4983,
                "lng": 80.6485,
            },
        )
    return fallback[:6]


def ola_place_details(place_id: str, api_key: str = "") -> dict | None:
    if not place_id or not api_key:
        return None
    import json
    import urllib.parse
    import urllib.request

    params = urllib.parse.urlencode({"place_id": place_id, "api_key": api_key})
    url = f"https://api.olamaps.io/places/v1/details?{params}"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        res = data.get("result") or {}
        loc = ((res.get("geometry") or {}).get("location") or {})
        parsed = _parse_ola_components(
            res.get("address_components"),
            res.get("formatted_address", ""),
            res.get("name", ""),
        )
        parsed["lat"] = loc.get("lat")
        parsed["lng"] = loc.get("lng")
        return parsed
    except Exception:
        return None


def ola_reverse_geocode(lat: float, lng: float, api_key: str = "") -> dict:
    if api_key:
        import json
        import urllib.parse
        import urllib.request

        params = urllib.parse.urlencode({"latlng": f"{lat},{lng}", "api_key": api_key})
        url = f"https://api.olamaps.io/places/v1/reverse-geocode?{params}"
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            results = data.get("results") or []
            if results:
                r0 = results[0]
                parsed = _parse_ola_components(
                    r0.get("address_components"),
                    r0.get("formatted_address", ""),
                    r0.get("name", ""),
                )
                parsed["lat"] = round(lat, 6)
                parsed["lng"] = round(lng, 6)
                parsed["source"] = "ola"
                return parsed
        except Exception:
            pass

    return {
        "source": "fallback",
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "line1": "",
        "area": f"{lat:.4f}, {lng:.4f}",
        "city": "",
        "pincode": "",
        "formatted_address": f"Pinned location ({lat:.5f}, {lng:.5f})",
    }
