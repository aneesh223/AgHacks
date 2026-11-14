"""The one local setting: where data, checkpoints and fixtures live (never in git).

Set OPENROVER_ML_DIR to a directory holding data/, runs/ and venv/. Paths stored in
manifests are relative to it, so manifests and cache names do not depend on a user's
home directory.
"""
import os
from pathlib import Path

ENV = 'OPENROVER_ML_DIR'


def ml_dir():
    value = os.environ.get(ENV)
    if not value:
        raise RuntimeError(f'{ENV} is not set: export {ENV}=<directory with data/ and runs/> '
                           '(see python/pest_audio/multiclass/README.md)')
    p = Path(value).expanduser()
    if not p.is_dir():
        raise RuntimeError(f'{ENV}={value} is not an existing directory')
    return p


def data_dir():
    return ml_dir() / 'data'


def runs_dir():
    return ml_dir() / 'runs'


def resolve(p):
    """A manifest path (relative to the ML directory) to an absolute path."""
    p = Path(p)
    return p if p.is_absolute() else ml_dir() / p


def relative(p):
    """An absolute path inside the ML directory to its portable relative form."""
    p = Path(p)
    return p.relative_to(ml_dir()) if p.is_absolute() else p
