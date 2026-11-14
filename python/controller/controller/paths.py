"""Repo-relative paths and the two read-only sibling imports.

firmware/arduino/bridge.py (line parser and log writer) and
python/pocketnav (gate) are imported read-only; nothing here edits them.
"""

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
CONTROLLER_DIR = os.path.join(REPO_ROOT, "python", "controller")
BRIDGE_DIR = os.path.join(REPO_ROOT, "firmware", "arduino")
POCKETNAV_DIR = os.path.join(REPO_ROOT, "python", "pocketnav")
DEFAULT_LOG_DIR = os.path.join(CONTROLLER_DIR, "runs")
DEFAULT_RECEIVER_DIR = os.path.join(REPO_ROOT, "apps", "ios", "pocketnav-runs")


def _add(path):
    if path not in sys.path:
        sys.path.insert(0, path)


def load_bridge():
    """Import firmware/arduino/bridge.py (stdlib only) and return it."""
    _add(BRIDGE_DIR)
    import bridge  # noqa: E402
    return bridge


def load_gate():
    """Import pocketnav.gate read-only and return it."""
    _add(POCKETNAV_DIR)
    from pocketnav import gate  # noqa: E402
    return gate
