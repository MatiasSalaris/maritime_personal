"""Georeference towfish-frame fans into a world point cloud.

The towfish frame has X forward (along-track), Y to starboard, Z down. Given a
pose (lat/lon/heading) we rotate the across-track samples by the heading into a
local East-North-Up tangent plane anchored at an origin fix, then convert the
ENU offsets back to geographic coordinates.

ENU output (metres, origin at the first fix) is the primary product: it is the
``(N, 3)`` shape ``src/seabed`` expects. Lat/lon/depth is also provided.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .bathy import Fan
from .navigation import PauvFix

_WGS84_A = 6378137.0
_WGS84_E2 = 6.69437999014e-3


def meters_per_degree(lat_deg: float) -> tuple[float, float]:
    """Metres per degree of latitude and longitude at a given latitude."""
    lat = math.radians(lat_deg)
    s = math.sin(lat)
    w = math.sqrt(1 - _WGS84_E2 * s * s)
    m_per_deg_lat = (math.pi * _WGS84_A * (1 - _WGS84_E2)) / (180 * w**3)
    m_per_deg_lon = (math.pi * _WGS84_A * math.cos(lat)) / (180 * w)
    return m_per_deg_lat, m_per_deg_lon


@dataclass
class Origin:
    """Local tangent-plane anchor."""

    lat: float
    lon: float
    m_per_deg_lat: float
    m_per_deg_lon: float

    @classmethod
    def at(cls, lat: float, lon: float) -> "Origin":
        mlat, mlon = meters_per_degree(lat)
        return cls(lat, lon, mlat, mlon)


def to_world(
    fan: Fan, pose: PauvFix, origin: Origin, *, towfish_depth: float = 0.0
) -> dict[str, np.ndarray]:
    """Map a towfish-frame fan to world coordinates for one ping.

    Returns arrays: ``east``/``north``/``up`` (metres, ENU about *origin*),
    ``lat``/``lon`` (deg), ``depth`` (m below surface, +down), plus the
    passthrough ``quality``/``snr``/``side``.
    """
    n = len(fan)
    if n == 0:
        empty = np.empty(0)
        return {k: empty for k in
                ("east", "north", "up", "lat", "lon", "depth", "quality", "snr", "side")}

    theta = math.radians(pose.heading)
    sin_t, cos_t = math.sin(theta), math.cos(theta)
    # Forward axis points along heading; starboard axis is heading + 90 deg.
    east = fan.x * sin_t + fan.y * cos_t
    north = fan.x * cos_t - fan.y * sin_t

    # Position of this ping relative to the ENU origin.
    e0 = (pose.lon - origin.lon) * origin.m_per_deg_lon
    n0 = (pose.lat - origin.lat) * origin.m_per_deg_lat
    east = east + e0
    north = north + n0

    depth = fan.z + towfish_depth     # +down, below surface (or below towfish)
    up = -depth

    lat = origin.lat + north / origin.m_per_deg_lat
    lon = origin.lon + east / origin.m_per_deg_lon

    return {
        "east": east, "north": north, "up": up,
        "lat": lat, "lon": lon, "depth": depth,
        "quality": fan.quality, "snr": fan.snr, "side": fan.side.astype(np.float64),
    }
