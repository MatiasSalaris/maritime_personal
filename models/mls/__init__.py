from __future__ import annotations

__all__ = ["run_mls_residual"]


def __getattr__(name: str):
    if name == "run_mls_residual":
        from models.mls.mls_residual import run_mls_residual

        return run_mls_residual
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
