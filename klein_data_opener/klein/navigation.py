"""Navigation from the embedded ``$PAUV`` sentences.

These files carry no POS MV record; instead each page's SDFX trailer holds ten
``REC_GENERIC_STRING`` (0x205) records, each an ASCII ``$PAUV`` NMEA-style
sentence::

    $PAUV,122529.7100,A,4739.891085,N,00327.428583,W,1.607,264.110,-0.208,-4.448,0.150,1.000,11032025
          hhmmss.ssss  ok  ddmm.mmmmmm N  dddmm.mmmmmm W  speed heading  pitch  field10 ...   DDMMYYYY

Decoded lat/lon/heading match the page header's ship position exactly. Only the
standard NMEA fields (time, lat, lon, speed, heading) are interpreted with
confidence; the remaining numeric fields are kept verbatim in ``extra``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import sdf_format as fmt
from .sdf_reader import Page, iter_sdfx_records


@dataclass
class PauvFix:
    """A single navigation fix decoded from a ``$PAUV`` sentence."""

    seconds_of_day: float    # UTC hh*3600 + mm*60 + ss.sss
    lat: float               # decimal degrees (+N)
    lon: float               # decimal degrees (+E)
    speed: float             # as transmitted
    heading: float           # degrees (0..360, from north, clockwise)
    extra: list[float] = field(default_factory=list)


def _nmea_deg(value: str, hemi: str) -> float:
    """Convert NMEA ``[d]ddmm.mmmm`` + hemisphere to signed decimal degrees."""
    if not value:
        return math.nan
    dot = value.find(".")
    deg_digits = dot - 2 if dot >= 2 else 0
    degrees = float(value[:deg_digits] or 0)
    minutes = float(value[deg_digits:])
    dec = degrees + minutes / 60.0
    if hemi in ("S", "W"):
        dec = -dec
    return dec


def parse_pauv(sentence: str) -> PauvFix | None:
    """Parse one ``$PAUV`` sentence; returns None if it is not a valid fix."""
    s = sentence.strip().split("*")[0]  # drop any checksum suffix
    parts = s.split(",")
    if len(parts) < 9 or not parts[0].endswith("PAUV"):
        return None
    try:
        t = parts[1]
        sod = float(t[0:2]) * 3600 + float(t[2:4]) * 60 + float(t[4:])
        lat = _nmea_deg(parts[3], parts[4])
        lon = _nmea_deg(parts[5], parts[6])
        speed = float(parts[7])
        heading = float(parts[8]) % 360.0
        extra = []
        for p in parts[9:]:
            try:
                extra.append(float(p))
            except ValueError:
                pass
    except (ValueError, IndexError):
        return None
    if math.isnan(lat) or math.isnan(lon):
        return None
    return PauvFix(sod, lat, lon, speed, heading, extra)


def fixes_from_page(page: Page) -> list[PauvFix]:
    """Decode all ``$PAUV`` fixes carried in a single page's SDFX trailer."""
    fixes: list[PauvFix] = []
    for rid, _rv, payload in iter_sdfx_records(page):
        if rid != fmt.REC_GENERIC_STRING:
            continue
        # generic string: U32 bufferSize, U32 tpuMsgRcvdTimeRefCount,
        # U32 tpuMsgIndex, U8 infoType[32], then the message text.
        text = payload[44:].split(b"\x00", 1)[0].decode("latin1", "replace")
        fix = parse_pauv(text)
        if fix is not None:
            fixes.append(fix)
    return fixes


def _circular_mean_deg(angles: np.ndarray) -> float:
    rad = np.radians(angles)
    return float(np.degrees(math.atan2(np.sin(rad).mean(), np.cos(rad).mean())) % 360.0)


def aggregate(fixes: list[PauvFix]) -> PauvFix | None:
    """Collapse a page's fixes into one representative pose (mean position,
    circular-mean heading)."""
    if not fixes:
        return None
    lat = float(np.mean([f.lat for f in fixes]))
    lon = float(np.mean([f.lon for f in fixes]))
    speed = float(np.mean([f.speed for f in fixes]))
    heading = _circular_mean_deg(np.array([f.heading for f in fixes]))
    sod = float(np.mean([f.seconds_of_day for f in fixes]))
    return PauvFix(sod, lat, lon, speed, heading)


def pose_for_page(page: Page) -> PauvFix | None:
    """Best single pose for a page: aggregate its embedded ``$PAUV`` fixes,
    falling back to the header ship position/heading if none are present."""
    pose = aggregate(fixes_from_page(page))
    if pose is not None:
        return pose
    h = page.header
    lat, lon = math.degrees(h["shipLat"]), math.degrees(h["shipLon"])
    if lat == 0.0 and lon == 0.0:
        return None
    return PauvFix(0.0, lat, lon, h.get("speed", 0.0), h.get("shipHeading", 0.0) % 360.0)
