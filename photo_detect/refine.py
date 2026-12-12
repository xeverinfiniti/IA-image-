import math


def haversine(lat1, lon1, lat2, lon2):
    R = 6371
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def _weighted_centroid(points):
    x = y = z = 0.0
    for lat, lon, weight in points:
        lat_r, lon_r = math.radians(lat), math.radians(lon)
        x += weight * math.cos(lat_r) * math.cos(lon_r)
        y += weight * math.cos(lat_r) * math.sin(lon_r)
        z += weight * math.sin(lat_r)
    total = sum(weight for _, _, weight in points)
    x /= total
    y /= total
    z /= total
    hyp = math.sqrt(x * x + y * y)
    return math.degrees(math.atan2(z, hyp)), math.degrees(math.atan2(y, x))


def refine_predictions(predictions, radius_km=750):
    """Regroupe les prédictions géographiquement et retient la zone dominante.

    predictions : liste de dicts {latitude, longitude, confidence}
    Retourne : {latitude, longitude, coherence, n_members, cluster}
    """
    if not predictions:
        return None

    if len(predictions) == 1:
        p = predictions[0]
        return {
            "latitude": p["latitude"],
            "longitude": p["longitude"],
            "coherence": 1.0,
            "n_members": 1,
            "cluster": [p],
        }

    best = None
    for seed in predictions:
        cluster = [
            p for p in predictions
            if haversine(seed["latitude"], seed["longitude"], p["latitude"], p["longitude"]) <= radius_km
        ]
        weight = sum(p["confidence"] for p in cluster)
        if best is None or weight > best[0]:
            best = (weight, cluster)

    weight, cluster = best
    points = [(p["latitude"], p["longitude"], p["confidence"]) for p in cluster]
    lat, lon = _weighted_centroid(points)
    total = sum(p["confidence"] for p in predictions)

    return {
        "latitude": lat,
        "longitude": lon,
        "coherence": round(weight / total, 3),
        "n_members": len(cluster),
        "cluster": cluster,
    }
