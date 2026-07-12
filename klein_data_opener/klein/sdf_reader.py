"""Low-level streaming reader for Klein SDF/SDFX files.

Walks a ``.sdf`` file page by page without loading it all into memory, decodes
the 512-byte header, the count-prefixed int16 channel arrays, and the SDFX
extension records that trail each page.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import numpy as np

from . import sdf_format as fmt


@dataclass
class Page:
    """A single decoded data page (header + raw bytes, channels decoded lazily)."""

    offset: int          # byte offset of the 0xFFFFFFFF marker
    version: int         # pageVersion
    header: dict         # decoded header fields (see fmt.HEADER_FIELDS)
    body: bytes          # everything after the header, length numberBytes-512


def parse_header(buf: bytes) -> dict:
    """Decode the 512-byte data page header into a dict of named fields."""
    if len(buf) < fmt.HEADER_SIZE:
        raise ValueError(f"header too short: {len(buf)} < {fmt.HEADER_SIZE}")
    out: dict = {}
    for name, (sfmt, off) in fmt.HEADER_FIELDS.items():
        (out[name],) = struct.unpack_from(sfmt, buf, off)
    return out


def iter_pages(path: str | Path) -> Iterator[Page]:
    """Yield every data page in the file in order.

    Stops cleanly at EOF or on a truncated/garbled final page (e.g. a partial
    write) rather than raising.
    """
    path = Path(path)
    with open(path, "rb") as fh:
        offset = 0
        while True:
            fh.seek(offset)
            marker_bytes = fh.read(fmt.MARKER_SIZE)
            if len(marker_bytes) < fmt.MARKER_SIZE:
                return
            (marker,) = struct.unpack("<I", marker_bytes)
            if marker != fmt.PAGE_MARKER:
                return  # lost sync -> assume end of valid data
            header_bytes = fh.read(fmt.HEADER_SIZE)
            if len(header_bytes) < fmt.HEADER_SIZE:
                return
            header = parse_header(header_bytes)
            number_bytes = header["numberBytes"]
            body_len = number_bytes - fmt.HEADER_SIZE
            if body_len < 0:
                return
            body = fh.read(body_len)
            if len(body) < body_len:
                return  # truncated final page
            yield Page(offset=offset, version=header["pageVersion"],
                       header=header, body=body)
            offset += fmt.MARKER_SIZE + number_bytes


def parse_channels(body: bytes, names: tuple[str, ...]) -> dict[str, np.ndarray]:
    """Decode consecutive count-prefixed int16 channels from a page body.

    Each channel = int16 sample count, then that many little-endian int16.
    """
    out: dict[str, np.ndarray] = {}
    pos = 0
    n = len(body)
    for name in names:
        if pos + 2 > n:
            out[name] = np.empty(0, dtype="<i2")
            continue
        (count,) = struct.unpack_from("<h", body, pos)
        pos += 2
        if count < 0:
            count = 0
        nbytes = 2 * count
        out[name] = np.frombuffer(body, dtype="<i2", count=count, offset=pos)
        pos += nbytes
    return out


def iter_sdfx_records(page: Page) -> Iterator[tuple[int, int, bytes]]:
    """Yield ``(recordId, recordVersion, payload)`` for the page's SDFX records.

    The SDFX trailer occupies the last ``sdfExtensionSize`` bytes of the page
    (its first 4 bytes repeat that size). ``payload`` excludes the 64-byte
    record header. Iteration stops at the end record (0xEEEEEEEE).
    """
    size = page.header.get("sdfExtensionSize", 0)
    if not size or size > len(page.body):
        return
    blob = page.body[len(page.body) - size:]
    pos = 4  # skip the leading size U32
    while pos + fmt.SDFX_RECORD_HEADER_SIZE <= len(blob):
        rid, rnb, _hv, rv = fmt.SDFX_RECORD_HEADER.unpack_from(blob, pos)
        if rid == fmt.REC_END:
            return
        if rnb < fmt.SDFX_RECORD_HEADER_SIZE or pos + rnb > len(blob):
            return
        payload = blob[pos + fmt.SDFX_RECORD_HEADER_SIZE: pos + rnb]
        yield rid, rv, payload
        pos += rnb


def parse_bathy_settings(payload: bytes, record_version: int) -> fmt.Scales | None:
    """Extract XYZ/angle/etc. scale factors from a Bathy Processed Settings record.

    Field layout differs slightly between recordVersion 1/2/3 (spec 2.3.4); we
    read the leading float scale factors which are sufficient for geometry. The
    files here use recordVersion 3. Returns None if the payload is too short.
    """
    floats = payload[: 4 * 12]
    vals = np.frombuffer(floats, dtype="<f4")
    s = fmt.Scales()
    try:
        if record_version >= 2:
            # v2/v3: intensity, angle, quality1[, quality2], uncertainty, ...,
            # xyz, roll, ... -- read by name where stable.
            s.angle = float(vals[1]) or s.angle
            # xyz sits at index 6 (v3) / 5 (v2); guard with a sane range.
            for idx in (6, 5):
                cand = float(vals[idx])
                if 1.0 <= cand <= 1e6:
                    s.xyz = cand
                    break
        else:
            s.angle = float(vals[0]) or s.angle
            s.quality = float(vals[1]) or s.quality
            s.xyz = float(vals[2]) or s.xyz
            s.roll = float(vals[3]) or s.roll
    except (IndexError, ValueError):
        return None
    return s
