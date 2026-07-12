"""Binary layout constants for Klein SDF/SDFX sonar files.

All facts here are taken from the spec "15300018 REV 5.8 SDF/SDFX Data Page
Definitions" and confirmed by parsing the COMET-300 files in this folder.

File structure
--------------
A ``.sdf`` file is a concatenation of *data pages*. Each page is::

    [ U32 marker = 0xFFFFFFFF ]
    [ 512-byte data page header  (header version 4 = 128 x U32) ]
    [ data page channels ... ]              # length per header.numberBytes
    [ optional SDFX extension trailer ]     # length = header.sdfExtensionSize

``header.numberBytes`` (field 1) counts everything in the page *except* the
4-byte marker, so the next page starts at ``offset + 4 + numberBytes``.
"""

from __future__ import annotations

import struct

# --- page framing ---------------------------------------------------------
PAGE_MARKER = 0xFFFFFFFF
MARKER_SIZE = 4
HEADER_SIZE = 512  # header version 4 (128 x U32)

# --- pageVersion values (header field 2) ----------------------------------
PV_SIDESCAN_LF = 3501   # UUV-3500 / S4900 Low Frequency side scan
PV_BATHY_RAW = 3503     # UUV-3500 Bathy pulse-compressed staves (raw)
PV_BATHY_PROCESSED = 3511  # UUV-3500 Bathy *processed* -> XYZ point cloud

# --- NaN sentinel for processed bathy int16 values ------------------------
BATHY_NAN = -32768  # 0x8000

# --- header fields we need ------------------------------------------------
# Maps name -> (struct_format, byte_offset within the 512-byte header).
# Fields 1..36 are 4-byte (U32/float); fields 37..40 (ship/fish lat/lon) are
# doubles at 144/152/160/168; fields 41.. resume 4-byte at byte 176, so for a
# 4-byte field number N >= 41 the offset is 176 + (N - 41) * 4.
HEADER_FIELDS: dict[str, tuple[str, int]] = {
    "numberBytes": ("<I", 0),       # field 1
    "pageVersion": ("<I", 4),       # field 2
    "configuration": ("<I", 8),     # field 3
    "pingNumber": ("<I", 12),       # field 4
    "numSamples": ("<I", 16),       # field 5
    "errorFlags": ("<I", 24),       # field 7
    "range": ("<I", 28),            # field 8 (m)
    "speedSound": ("<I", 36),       # field 10 (cm/s)
    "year": ("<I", 68),             # field 18
    "month": ("<I", 72),            # field 19
    "day": ("<I", 76),              # field 20
    "hour": ("<I", 80),             # field 21
    "minute": ("<I", 84),           # field 22
    "second": ("<I", 88),           # field 23
    "hSecond": ("<I", 92),          # field 24 (hundredths)
    "fishHeading": ("<f", 108),     # field 28 (deg)
    "pitch": ("<f", 112),           # field 29 (deg)
    "roll": ("<f", 116),            # field 30 (deg)
    "depth": ("<f", 120),           # field 31
    "altitude": ("<f", 124),        # field 32 (m)
    "speed": ("<f", 132),           # field 34 (m/s)
    "shipHeading": ("<f", 136),     # field 35 (deg)
    "shipLat": ("<d", 144),         # field 37 (radians)
    "shipLon": ("<d", 152),         # field 38 (radians)
    "fishLat": ("<d", 160),         # field 39 (radians)
    "fishLon": ("<d", 168),         # field 40 (radians)
    "headerSize": ("<I", 180),      # field 42 (bytes)
    "sdfExtensionSize": ("<I", 360),  # field 87 (bytes)
}

# --- pageVersion 3511 channel order (Table 12) ----------------------------
# Each channel is an int16 array prefixed by an int16 sample count.
BATHY_PROCESSED_CHANNELS: tuple[str, ...] = (
    "PortIntensity", "PortAngle", "PortQuality", "PortX", "PortY", "PortZ",
    "StbdIntensity", "StbdAngle", "StbdQuality", "StbdX", "StbdY", "StbdZ",
    "rollVector", "pitchVector", "heaveVector",
    "PortSNR", "PortUncertainty", "StbdSNR", "StbdUncertainty",
    "reserved1", "reserved2",
)

# --- SDFX record framing --------------------------------------------------
SDFX_RECORD_HEADER = struct.Struct("<IIII")  # recordId, numBytes, hdrVer, recVer
SDFX_RECORD_HEADER_SIZE = 64  # 16 bytes above + 48 bytes reserved[12]

REC_BATHY_CALIBRATION = 0x2
REC_BATHY_ENGINE = 0x3
REC_BATHY_PROCESSED_SETTINGS = 0x4
REC_DIAGNOSTICS = 0x10
REC_GENERIC_STRING = 0x205  # carries the $PAUV navigation sentences here
REC_END = 0xEEEEEEEE


# --- bathy scale factors --------------------------------------------------
class Scales:
    """Scale factors applied to the int16 processed-bathy arrays.

    Defaults follow spec section 5.3 / Bathy Processed Settings Record. They
    are overridden when a ``REC_BATHY_PROCESSED_SETTINGS`` record is present.
    """

    def __init__(
        self,
        xyz: float = 100.0,          # divide -> metres (values are cm)
        angle: float = 10000.0,      # divide -> radians
        quality: float = 10000.0,    # divide -> 0..1 (raw = fraction x 10000)
        roll: float = 10000.0,       # divide -> radians
        snr: float = 100.0,          # divide -> dB
        uncertainty: float = 100000.0,  # divide -> radians
    ) -> None:
        self.xyz = xyz
        self.angle = angle
        self.quality = quality
        self.roll = roll
        self.snr = snr
        self.uncertainty = uncertainty

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (
            f"Scales(xyz={self.xyz}, angle={self.angle}, quality={self.quality}, "
            f"snr={self.snr}, uncertainty={self.uncertainty})"
        )
