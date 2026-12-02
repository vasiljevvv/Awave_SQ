"""Stable per-user storage locations for AwaveSQ."""
from __future__ import annotations

import os
from pathlib import Path


def user_data_dir() -> Path:
    """Return the stable AwaveSQ data root, independent of Qt app metadata."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        root = Path(local_app_data) / "AwaveSQ"
    else:
        profile = os.environ.get("USERPROFILE")
        root = (Path(profile) if profile else Path.home()) / "AppData" / "Local" / "AwaveSQ"
    root.mkdir(parents=True, exist_ok=True)
    return root
