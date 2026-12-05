"""
RhythiaFinder - Cross-Environment Path Utilities
Resolves bundled read-only assets cleanly in both Python source mode and frozen PyInstaller .exe builds,
and locates writable application storage (.cache) reliably.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_app_base_dir() -> Path:
    """
    Returns the root directory where the application lives:
    - When frozen (.exe): directory containing RhythiaFinder.exe
    - When running from source: repository root (D:/RhythiaFinder)
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def get_resource_base_dir() -> Path:
    """
    Returns the directory containing bundled read-only assets:
    - When frozen (--onefile or --onedir): sys._MEIPASS if present, else executable dir
    - When running from source: repository root
    """
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def get_asset_path(filename: str) -> str:
    """Returns forward-slash absolute path to a bundled asset (safe for Qt stylesheets & QPixmap)."""
    p = get_resource_base_dir() / "assets" / filename
    if not p.exists():
        alt = get_app_base_dir() / "assets" / filename
        if alt.exists():
            return alt.as_posix()
    return p.as_posix()


def get_cache_dir() -> Path:
    """
    Returns writable .cache directory.
    Prefers <app_base_dir>/.cache if writable (keeps settings, index & collections portable),
    otherwise falls back cleanly to %LOCALAPPDATA%/RhythiaFinder/.cache.
    """
    preferred = get_app_base_dir() / ".cache"
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        probe = preferred / ".write_test"
        probe.touch(exist_ok=True)
        probe.unlink(missing_ok=True)
        return preferred
    except Exception:
        local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        fallback = Path(local_app) / "RhythiaFinder" / ".cache"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def get_sample_maps_dir() -> Path:
    """Returns the sample_maps fallback directory (writable if possible, else resource dir)."""
    app_samples = get_app_base_dir() / "sample_maps"
    if app_samples.exists():
        return app_samples
    res_samples = get_resource_base_dir() / "sample_maps"
    if res_samples.exists():
        return res_samples
    fallback = get_cache_dir() / "beatmaps"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback
