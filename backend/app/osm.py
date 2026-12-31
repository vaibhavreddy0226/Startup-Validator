"""Real nearby businesses from OpenStreetMap. Coverage in small towns is often incomplete."""
import os
import re

import httpx

KEYS = {"amenity", "shop", "craft", "office", "leisure"}
AGENT = {"User-Agent": "pakka-hackathon-prototype/0.2"}


async def nearby(place: str, tags: list) -> dict:
    wanted = []
    for t in tags if isinstance(tags, list) else []:
        key, _, value = str(t).partition("=")
        if key in KEYS and re.fullmatch(r"[a-z_]{2,30}", value):
            wanted.append((key, value))
    if not place.strip() or not wanted or os.getenv("PAKKA_OFFLINE_MAPS"):
        return {"available": False}
    try:
        async with httpx.AsyncClient(timeout=20, headers=AGENT) as client:
            r = await client.get("https://nominatim.openstreetmap.org/search",
                                 params={"q": place + ", India", "format": "json", "limit": 1})
            r.raise_for_status()
            spot = r.json()[0]
            lat, lon = float(spot["lat"]), float(spot["lon"])
            parts = "".join(f'nwr["{k}"="{v}"](around:3000,{lat},{lon});' for k, v in wanted[:5])
            r = await client.post("https://overpass-api.de/api/interpreter",
                                  data={"data": f"[out:json][timeout:15];({parts});out center 60;"})
            r.raise_for_status()
            elements = r.json()["elements"]
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError):
        return {"available": False}
    names = [e.get("tags", {}).get("name") for e in elements]
    return {"available": True, "count": len(elements), "names": [n for n in names if n][:25],
            "radius_km": 3, "area": str(spot.get("display_name", place))[:160],
            "url": f"https://www.openstreetmap.org/#map=14/{lat}/{lon}"}
