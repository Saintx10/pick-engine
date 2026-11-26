"""Open-Meteo (free, no key): stadium coordinates, kickoff weather, altitude."""
from __future__ import annotations

import urllib.parse
from datetime import datetime
from zoneinfo import ZoneInfo

from . import isolated
from .http import get


@isolated
def place(city: str | None) -> dict | None:
    if not city:
        return None
    body, _ = get("https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name": city, "count": 1}))
    g = (body.get("results") or [None])[0]
    return g and {"lat": g["latitude"], "lon": g["longitude"], "altitude_m": g.get("elevation"), "country": g.get("country")}


@isolated
def weather(lat: float, lon: float, kickoff: datetime) -> dict | None:
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "timezone": "UTC",
                                "hourly": "precipitation,wind_speed_10m,temperature_2m,relative_humidity_2m",
                                "start_date": kickoff.date().isoformat(), "end_date": kickoff.date().isoformat()})
    body, _ = get(f"https://api.open-meteo.com/v1/forecast?{q}")
    h = body["hourly"]
    i = min(kickoff.astimezone(ZoneInfo("UTC")).hour, len(h["time"]) - 1)
    return {"kickoff_temp_c": h["temperature_2m"][i], "wind_kmh": h["wind_speed_10m"][i],
            "precip_mm": h["precipitation"][i], "humidity_pct": h["relative_humidity_2m"][i], "is_forecast": 1}
