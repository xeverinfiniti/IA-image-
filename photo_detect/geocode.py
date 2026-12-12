import os

import requests

NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
HEADERS = {"User-Agent": "photo-detect-ia/1.0 (educational project)"}

_geo_cache = {}
GEO_CACHE_MAX = 200


def _limit_threads():
    os.environ.setdefault("OMP_NUM_THREADS", "4")
    os.environ.setdefault("MKL_NUM_THREADS", "4")


_limit_threads()


def reverse_geocode(latitude, longitude):
    key = (round(latitude, 4), round(longitude, 4))
    if key in _geo_cache:
        return _geo_cache[key]

    response = requests.get(
        NOMINATIM_URL,
        params={
            "lat": latitude,
            "lon": longitude,
            "format": "json",
            "accept-language": "fr",
        },
        headers=HEADERS,
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()

    address = data.get("address", {})
    parts = [
        address.get("road"),
        address.get("city") or address.get("town") or address.get("village"),
        address.get("state"),
        address.get("country"),
    ]
    result = {
        "display_name": data.get("display_name"),
        "summary": ", ".join(p for p in parts if p),
    }

    if len(_geo_cache) >= GEO_CACHE_MAX:
        _geo_cache.pop(next(iter(_geo_cache)))
    _geo_cache[key] = result
    return result


def build_map(latitude, longitude, label="Photo", output="map.html"):
    import folium

    location_map = folium.Map(
        location=[latitude, longitude],
        zoom_start=14,
        tiles="Esri WorldStreetMap",
        attr="Tiles © Esri",
    )
    folium.Marker(
        [latitude, longitude],
        popup=label,
        tooltip="Position estimee",
    ).add_to(location_map)
    location_map.save(output)
    return output
