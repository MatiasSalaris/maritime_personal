"""Open and analyze Klein SDF/SDFX sonar files and extract 3D point clouds.

Typical use::

    from klein.pointcloud import build, save_xyz
    cloud = build("file.sdf", ping_stride=10)
    save_xyz(cloud.enu, "out.xyz")

See ``extract_pointcloud.py`` for a command-line front end.
"""

from __future__ import annotations

from . import sdf_format, sdf_reader  # noqa: F401

__all__ = ["sdf_format", "sdf_reader"]
