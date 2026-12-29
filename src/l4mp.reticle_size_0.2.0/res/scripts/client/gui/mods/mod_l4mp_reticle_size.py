# -*- coding: utf-8 -*-
"""Own BRS-like display calibration; extra reduction is a separate option.

The public 1.71 display ratio is a numerical observation published by Jak_Atackka,
not copied implementation code. Native collision/shot inputs and replay sizes
remain untouched; only projection results inside native non-SPG updates scale.
"""
import json
import logging
import math
import os
import sys
_log = logging.getLogger('L4mp.ReticleSize')
_PATH = os.path.join('mods', 'configs', 'l4mp', 'reticle_size.json')
_hooks = []
_contexts = []
_active = False
_scale = 1.0
_warned = False
_DISPLAY_RATIO = 1.71


def _options(raw):
    enabled = True
    extra = 0.0
    if isinstance(raw, dict):
        if isinstance(raw.get('enabled'), bool):
            enabled = raw['enabled']
        # Old reductionPercent meant a percentage of the uncorrected native
        # circle. Do not silently reinterpret it as an additional reduction.
        value = raw.get('extraReductionPercent', 0)
        if isinstance(value, (int, long, float)) and not isinstance(value, bool):
            if not math.isnan(value) and not math.isinf(value) and 0.0 <= value <= 50.0:
                extra = float(value)
    return enabled, (1.0 / _DISPLAY_RATIO) * (1.0 - extra / 100.0)


def _another_resizer_loaded():
    # Do not import or call another mod. A stale installed binary must not result
    # in two independent scaling stages. Removal is required for this own trial.
    return any(name in sys.modules for name in
               ('gui.mods.mod_betterReticleSize', 'mod_betterReticleSize'))


def init():
    global _active, _scale
    if _active:
        return
    try:
        with open(_PATH, 'rb') as stream:
            raw = json.loads(stream.read().decode('utf-8-sig'))
    except (IOError, ValueError):
        raw = {}
    enabled, _scale = _options(raw)
    if not enabled:
        return
    import BigWorld
    from AvatarInputHandler.gun_marker_ctrl import _DefaultGunMarkerController
    original_update = _DefaultGunMarkerController.update
    original_projection = BigWorld.markerHelperScale
    function = getattr(original_update, 'im_func', original_update)
    code = getattr(function, 'func_code', None)
    if code is None or 'markerHelperScale' not in code.co_names:
        _log.warning('Native projection path changed or already wrapped; L4mp calibration not installed')
        return

    def projection(*args, **kwargs):
        value = original_projection(*args, **kwargs)
        return value * _scale if _active and _contexts else value

    def update(self, markerType, gunMarkerInfo, supportMarkersInfo, relaxTime):
        global _warned
        if not _active:
            return original_update(self, markerType, gunMarkerInfo, supportMarkersInfo, relaxTime)
        if _another_resizer_loaded():
            if not _warned:
                _log.warning('Another reticle resizer is loaded; L4mp calibration bypassed. Keep one resizer only.')
                _warned = True
            return original_update(self, markerType, gunMarkerInfo, supportMarkersInfo, relaxTime)
        _contexts.append(self)
        try:
            return original_update(self, markerType, gunMarkerInfo, supportMarkersInfo, relaxTime)
        finally:
            _contexts.pop()

    # The current native update looks up markerHelperScale twice after selecting
    # its normal/dual-accuracy size and replay data. Scoping projection here keeps
    # the native GunMarkerInfo, replay writer, world position and timings intact.
    try:
        for owner, name, original, replacement in (
                (BigWorld, 'markerHelperScale', original_projection, projection),
                (_DefaultGunMarkerController, 'update', original_update, update)):
            _hooks.append((owner, name, original, replacement))
            setattr(owner, name, replacement)
    except Exception:
        fini()
        _log.exception('Calibration installation failed; original hooks restored')
        return
    _active = True
    if isinstance(raw, dict) and 'reductionPercent' in raw:
        _log.info('Legacy reductionPercent ignored; extraReductionPercent defaults to zero')
    _log.info('L4mp Reticle Size 0.2.0: BRS-like base 1/1.71, total visual scale %.6f; extra reduction separate', _scale)


def fini():
    global _active, _scale, _warned
    _active = False
    for owner, name, original, replacement in reversed(_hooks):
        current = getattr(owner, name)
        if getattr(current, 'im_func', current) is replacement:
            setattr(owner, name, original)
    del _hooks[:]
    _scale = 1.0
    _warned = False
