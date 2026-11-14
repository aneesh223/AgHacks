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
    # Appended, not prepended: python/pocketnav holds a run.py and other
    # generic module names that must not shadow this project's modules.
    if path not in sys.path:
        sys.path.append(path)


def load_bridge():
    """Import firmware/arduino/bridge.py (stdlib only) and return it."""
    _add(BRIDGE_DIR)
    import bridge  # noqa: E402
    if os.path.realpath(bridge.__file__) != os.path.realpath(
            os.path.join(BRIDGE_DIR, "bridge.py")):
        raise ImportError("imported bridge is not firmware/arduino/bridge.py: %s"
                          % bridge.__file__)
    return bridge


def load_gate():
    """Import pocketnav.gate read-only and return it."""
    _add(POCKETNAV_DIR)
    from pocketnav import gate  # noqa: E402
    if not os.path.realpath(gate.__file__).startswith(
            os.path.realpath(POCKETNAV_DIR) + os.sep):
        raise ImportError("imported pocketnav is not python/pocketnav: %s"
                          % gate.__file__)
    return gate
