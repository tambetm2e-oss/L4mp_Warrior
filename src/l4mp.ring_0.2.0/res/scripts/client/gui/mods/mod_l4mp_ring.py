# -*- coding: utf-8 -*-
"""L4mp Ring 0.2.0: optional own reticle rings I-IV (display only).

Needs the matching battleCrosshairsApp.swf (marker string l4mpRingTint).
The ring colour and thickness are read from mods/configs/l4mp/settings.json
(reticle_color, reticle_thick), written by the L4mp Settings window.
With thickness 0 and no colour the game's own reticle is left completely untouched.
This module only changes how the ring is drawn; aiming, dispersion and shot results are the game's.
"""
import json
import logging
import os
import re
import zlib

import BigWorld

_log = logging.getLogger('L4mp.Ring')
_HEX = re.compile(r'^#[0-9A-Fa-f]{6}$')
_cache = {'mtime': None, 'data': {}}


def _config_file():
    base = os.getcwd()
    for root in (base, os.path.dirname(base)):
        folder = os.path.join(root, 'mods', 'configs', 'l4mp')
        if os.path.isdir(folder):
            return os.path.join(folder, 'settings.json')
    return os.path.join(os.path.dirname(base), 'mods', 'configs', 'l4mp', 'settings.json')


def _settings():
    path = _config_file()
    try:
        mtime = os.path.getmtime(path)
    except Exception:
        _cache['mtime'] = None
        _cache['data'] = {}
        return _cache['data']
    if mtime != _cache['mtime']:
        try:
            with open(path, 'rb') as handle:
                data = json.loads(handle.read().decode('utf-8'))
            _cache['data'] = data if isinstance(data, dict) else {}
        except Exception:
            _cache['data'] = {}
        _cache['mtime'] = mtime
    return _cache['data']


def _thick(settings):
    value = settings.get('reticle_thick')
    if isinstance(value, int) and not isinstance(value, bool):
        return max(0, min(59, value))
    return 0


def _test_file():
    # TEST ONLY: mods/configs/l4mp/ring_style_test.txt with lines style=1..4, color=#RRGGBB, thick=0..59
    path = os.path.join(os.path.dirname(_config_file()), 'ring_style_test.txt')
    out = {}
    try:
        with open(path, 'rb') as handle:
            for line in handle.read().decode('utf-8', 'ignore').splitlines():
                if '=' in line:
                    key, val = line.split('=', 1)
                    out[key.strip().lower()] = val.strip()
    except Exception:
        return {}
    return out


def _tint():
    # '#RRGGBB' + NN (thickness 00..59) + S (style 1..4); None = module inactive, game reticle untouched
    settings = _settings()
    test = _test_file()
    style = test.get('style', settings.get('reticle_style'))
    try:
        style = int(style)
    except Exception:
        style = None
    if style not in (1, 2, 3, 4):
        style = None
    value = test.get('color', settings.get('reticle_color'))
    colour = value.upper() if isinstance(value, basestring) and _HEX.match(value) else None
    try:
        thick = max(0, min(59, int(test['thick']))) if 'thick' in test else _thick(settings)
    except Exception:
        thick = _thick(settings)
    if style is None and colour is None and thick == 0:
        return None
    if colour is None:
        colour = '#6EF53C'
    return '%s%02d%d' % (colour, thick, style or 4)


def _swf_patched():
    base = os.getcwd()
    for root in (base, os.path.dirname(base)):
        res_mods = os.path.join(root, 'res_mods')
        if not os.path.isdir(res_mods):
            continue
        for ver in os.listdir(res_mods):
            path = os.path.join(res_mods, ver, 'gui', 'flash', 'battleCrosshairsApp.swf')
            if os.path.isfile(path):
                try:
                    with open(path, 'rb') as handle:
                        data = handle.read()
                    if data[:3] == 'CWS':
                        data = zlib.decompress(data[8:])
                    if 'l4mpRingTint' in data:
                        return True
                except Exception:
                    pass
    return False


class _RingHook(object):
    def __init__(self):
        from gui.Scaleform.daapi.view.meta import CrosshairPanelContainerMeta as meta
        self.cls = meta.CrosshairPanelContainerMeta
        self.original = self.cls.as_setGunMarkerColorS
        self.patched = None
        original = self.original

        def set_color(container, marker, color, *rest):
            result = original(container, marker, color, *rest)
            try:
                tint = _tint()
                if tint is not None:
                    if self.patched is None:
                        self.patched = _swf_patched()
                        if not self.patched:
                            _log.warning('L4mp Ring: patched battleCrosshairsApp.swf not installed; ring colour ignored')
                    if self.patched:
                        # the SWF draws our own ring (style I-IV) over the game's marker;
                        # the game's own ring settings are never changed from here
                        original(container, marker, tint, *rest)
            except Exception:
                _log.exception('L4mp Ring: tint failed')
            return result

        self.wrapper = set_color
        self.cls.as_setGunMarkerColorS = set_color
        _log.info('L4mp Ring hook installed')

    def uninstall(self):
        if getattr(self.cls.as_setGunMarkerColorS, 'im_func', None) is self.wrapper:
            self.cls.as_setGunMarkerColorS = self.original.im_func


_hook = None


def _install():
    global _hook
    if _hook is not None:
        return
    try:
        _hook = _RingHook()
    except Exception:
        _hook = None
        _log.exception('L4mp Ring disabled; game reticle unaffected')


def init():
    BigWorld.callback(2.0, _install)
    _log.info('L4mp Ring 0.2.0 started')


def fini():
    global _hook
    hook, _hook = _hook, None
    if hook is not None:
        hook.uninstall()
