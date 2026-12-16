# -*- coding: utf-8 -*-
"""Resolve renderer roots in both the source tree and shallow release installs."""
import os
from pathlib import Path


def studio_root(module_dir):
    """Return the checkout root in development, or game root in a release package."""
    here = Path(module_dir).resolve()
    try:
        candidate = here.parents[4]
    except IndexError:
        candidate = None
    if candidate is not None and (candidate / 'src' / 'shared' / 'base').is_dir():
        return candidate
    env = (os.environ.get('EF27_STUDIO_ROOT') or os.environ.get('EF27_GAME_ROOT') or '').strip()
    if env:
        return Path(env.strip('"'))
    return candidate or here.parent
