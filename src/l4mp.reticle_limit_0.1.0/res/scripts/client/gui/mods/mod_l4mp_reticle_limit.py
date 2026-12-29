# -*- coding: utf-8 -*-
"""Remove the native non-SPG display-size floor without scaling dispersion."""
import json
import logging
import os
_log = logging.getLogger('L4mp.ReticleLimit')
_PATH = os.path.join('mods', 'configs', 'l4mp', 'reticle_limit.json')
_saved = None
_active = False


def init():
    global _saved, _active
    if _active:
        return
    enabled = True
    try:
        with open(_PATH, 'rb') as stream:
            config = json.load(stream)
        if isinstance(config, dict) and isinstance(config.get('enabled'), bool):
            enabled = config['enabled']
    except (IOError, ValueError):
        pass
    if not enabled:
        return
    import aih_constants
    _saved = aih_constants.GUN_MARKER_MIN_SIZE
    aih_constants.GUN_MARKER_MIN_SIZE = 0.0
    _active = True
    _log.info('L4mp Reticle Limit 0.1.0: native display floor set to 0 px')


def fini():
    global _saved, _active
    if not _active:
        return
    import aih_constants
    if aih_constants.GUN_MARKER_MIN_SIZE == 0.0:
        aih_constants.GUN_MARKER_MIN_SIZE = _saved
    _saved = None
    _active = False
