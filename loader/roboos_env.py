# SPDX-License-Identifier: GPL-3.0
"""Resolve the RoboOS install prefix for TUI modules and plugins."""

from __future__ import annotations

import os
from pathlib import Path


def _default_prefix() -> Path:
    root = Path(__file__).resolve().parent.parent
    # Only infer from the module's own install layout, not an ancestor's state directory.
    if root.name == "robopi-tui" and root.parent.name == "lib":
        return root.parent.parent
    return Path("/opt/roboparty")


ROBOOS_PREFIX = Path(os.environ.get("ROBOOS_PREFIX") or _default_prefix())
