# SPDX-License-Identifier: GPL-3.0
"""Resolve the RoboOS install prefix for TUI modules and plugins."""

from __future__ import annotations

import os
from pathlib import Path


def _default_prefix() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "lib" / "robopi-tui").is_dir():
            return parent
    return Path("/opt/roboparty")


ROBOOS_PREFIX = Path(os.environ.get("ROBOOS_PREFIX") or _default_prefix())
