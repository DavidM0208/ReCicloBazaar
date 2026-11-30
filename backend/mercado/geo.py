"""Cálculo de distancia aproximada entre localidades (fórmula de Haversine)."""
from math import asin, cos, radians, sin, sqrt


def distancia_km(a, b):
    """Distancia en km entre dos localidades con latitud y longitud."""
    lat1, lon1, lat2, lon2 = map(radians, (a.latitud, a.longitud, b.latitud, b.longitud))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return round(2 * 6371 * asin(sqrt(h)), 1)
