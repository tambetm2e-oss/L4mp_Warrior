# -*- coding: utf-8 -*-
# L4mp Minimap Grid 0.2.1 - written from scratch by L4mp.
# Draws a thin 10x10 grid with 1-0 / A-K labels over the battle minimap using
# GUI.Simple / GUI.Text overlays. The grid appears together with the game's own
# minimap, i.e. the moment the battle loading screen is gone, never on the loading screen.
from __future__ import division
import os
import json
import logging

log = logging.getLogger('L4mp.MinimapGrid')

VERSION = '0.2.1'
CFG_PATH = os.path.join('mods', 'configs', 'l4mp', 'minimap_grid.json')

TEX_LINE = 'gui/maps/icons/l4mp/l4mp_grid_line.png'
TEX_FRAME = 'gui/maps/icons/l4mp/l4mp_grid_frame.png'
TEX_STRIP = 'gui/maps/icons/l4mp/l4mp_grid_strip.png'

MAP_SIZES = (210, 260, 310, 390, 490, 610)  # minimap size by game setting index
MARGIN = 17.0       # label strip thickness (px)
LINE_SHIFT = 2      # game draws minimap lines 2 px left/up of the exact cell edge
COLS = '1234567890'
ROWS = 'ABCDEFGHJK'
FONT_CANDIDATES = ('default_medium.font', 'default_small.font', 'default_smaller.font',
                   'system_large.font', 'system_medium.font', 'system_small.font')
PREBATTLE = 2       # fallback for constants.ARENA_PERIOD.PREBATTLE
BATTLE = 3
POLL_SEC = 0.25
REDRAW_AFTER = (2.0, 5.0, 9.0, 14.0)  # minimap may settle its size after the first draw

_cfg = {'enabled': True, 'labels': True, 'line_px': 1.0, 'label_max_px': 15.0,
        'label_colour': [255, 255, 255, 255]}
_st = {'items': [], 'size_index': None, 'menus': 0, 'minimap_on': True,
       'font': None, 'drawn': False, 'loaded': False, 'poll_token': 0, 'redraw_token': 0}
_patched = {}


def _load_config():
    try:
        with open(CFG_PATH, 'rb') as f:
            data = json.loads(f.read().decode('utf-8'))
        for key in ('enabled', 'labels'):
            if key in data:
                _cfg[key] = bool(data[key])
        for key in ('line_px', 'label_max_px'):
            if key in data:
                _cfg[key] = float(data[key])
        col = data.get('label_colour')
        if isinstance(col, list) and len(col) == 4:
            _cfg['label_colour'] = [int(v) for v in col]
    except Exception:
        pass  # missing / broken file -> defaults


def _screen():
    import GUI
    w, h = GUI.screenResolution()[:2]
    return float(w), float(h)


def _clear():
    import GUI
    for comp in _st['items']:
        try:
            GUI.delRoot(comp)
        except Exception:
            pass
    _st['items'] = []
    _st['drawn'] = False


def _to_clip(x, y, W, H):
    return (-1.0 + 2.0 * x / W, 1.0 - 2.0 * y / H, 0.1)


def _rect(tex, x, y, w, h, W, H):
    import GUI
    s = GUI.Simple(tex)
    s.materialFX = GUI.Simple.eMaterialFX.BLEND
    s.widthMode = GUI.Simple.eSizeMode.PIXEL
    s.heightMode = GUI.Simple.eSizeMode.PIXEL
    s.horizontalAnchor = GUI.Simple.eHAnchor.LEFT
    s.verticalAnchor = GUI.Simple.eVAnchor.TOP
    s.size = (w, h)
    s.position = _to_clip(x, y, W, H)
    GUI.addRoot(s)
    _st['items'].append(s)
    return s


def _label_font():
    if _st['font']:
        return _st['font']
    import GUI
    best, best_h = None, 0.0
    for name in FONT_CANDIDATES:
        try:
            t = GUI.Text('0')
            t.font = name
            h = float(t.stringDimensions('0')[1])
            if 0 < h <= _cfg['label_max_px'] and h > best_h:
                best, best_h = name, h
        except Exception:
            continue
    _st['font'] = best or 'default_small.font'
    log.info('Label font %s (height %.1f)', _st['font'], best_h)
    return _st['font']


def _label(ch, cx, cy, W, H, colour, dx=0.0, dy=0.0):
    import GUI
    t = GUI.Text(ch)
    t.font = _label_font()
    t.horizontalAnchor = GUI.Simple.eHAnchor.LEFT
    t.verticalAnchor = GUI.Simple.eVAnchor.TOP
    try:
        w, h = t.stringDimensions(ch)[:2]
    except Exception:
        w, h = 8.0, 12.0
    t.colour = tuple(colour)
    t.position = _to_clip(cx - float(w) / 2.0 + dx, cy - float(h) / 2.0 + dy, W, H)
    GUI.addRoot(t)
    _st['items'].append(t)


def _period_ok():
    """True when the loading screen is gone (the game's minimap is on screen)."""
    if _st['loaded']:
        return True
    try:
        import BigWorld
        arena = getattr(BigWorld.player(), 'arena', None)
        if arena is None:
            return False
        period = arena.period
    except Exception:
        return False
    try:
        from constants import ARENA_PERIOD
        first, last = ARENA_PERIOD.PREBATTLE, ARENA_PERIOD.BATTLE
    except Exception:
        first, last = PREBATTLE, BATTLE
    return first <= period <= last


def _on_loading_finished():
    _st['loaded'] = True
    log.info('Battle loading finished: minimap visible, size_index=%s', _st['size_index'])
    if _st['size_index'] is not None:
        _start_waiting()


def _draw():
    _clear()
    idx = _st['size_index']
    if idx is None or not _cfg['enabled'] or _st['menus'] > 0 or not _st['minimap_on']:
        return
    if not _period_ok():
        return
    try:
        _paint(idx)
        _st['drawn'] = True
    except Exception:
        log.exception('Grid draw failed')
        _clear()


def _paint(idx):
    W, H = _screen()
    size = float(MAP_SIZES[idx])
    x0, y0 = W - size, H - size
    cell = size / 10.0
    lw = max(1.0, _cfg['line_px'])
    labels = _cfg['labels']

    if labels:  # dark strips for the labels (top and left of the minimap)
        _rect(TEX_STRIP, x0 - MARGIN, y0 - MARGIN, size + MARGIN, MARGIN, W, H)
        _rect(TEX_STRIP, x0 - MARGIN, y0, MARGIN, size, W, H)

    edges_x = [x0] + [round(x0 + k * cell) - LINE_SHIFT for k in range(1, 10)] + [x0 + size]
    edges_y = [y0] + [round(y0 + k * cell) - LINE_SHIFT for k in range(1, 10)] + [y0 + size]
    for k in range(1, 10):
        _rect(TEX_LINE, edges_x[k], y0, lw, size, W, H)
        _rect(TEX_LINE, x0, edges_y[k], size, lw, W, H)

    _rect(TEX_FRAME, x0, y0, size, lw, W, H)
    _rect(TEX_FRAME, x0, H - lw, size, lw, W, H)
    _rect(TEX_FRAME, x0, y0, lw, size, W, H)
    _rect(TEX_FRAME, W - lw, y0, lw, size, W, H)

    if labels:
        col = _cfg['label_colour']
        for k in range(10):
            cx = (edges_x[k] + edges_x[k + 1]) / 2.0
            cy = y0 - MARGIN / 2.0
            _label(COLS[k], cx, cy, W, H, (0, 0, 0, 255), 1.0, 1.0)
            _label(COLS[k], cx, cy, W, H, col)
            _label(COLS[k], cx, cy, W, H, col, 1.0, 0.0)
            lx = x0 - MARGIN / 2.0
            ly = (edges_y[k] + edges_y[k + 1]) / 2.0
            _label(ROWS[k], lx, ly, W, H, (0, 0, 0, 255), 1.0, 1.0)
            _label(ROWS[k], lx, ly, W, H, col)
            _label(ROWS[k], lx, ly, W, H, col, 1.0, 0.0)
    log.info('Grid drawn: screen=%dx%d index=%d size=%d', W, H, idx, size)


# ---- timing: wait for the countdown, then redraw a few times as the minimap settles

def _poll(token):
    if token != _st['poll_token'] or _st['size_index'] is None:
        return
    import BigWorld
    if _period_ok():
        _draw()
        _schedule_redraws()
        return
    BigWorld.callback(POLL_SEC, lambda: _poll(token))


def _start_waiting():
    _st['poll_token'] += 1
    token = _st['poll_token']
    _clear()
    if _period_ok():
        _draw()
        _schedule_redraws()
    else:
        import BigWorld
        BigWorld.callback(POLL_SEC, lambda: _poll(token))


def _schedule_redraws():
    import BigWorld
    _st['redraw_token'] += 1
    token = _st['redraw_token']

    def again():
        if token == _st['redraw_token'] and _st['size_index'] is not None:
            _redraw()

    for delay in REDRAW_AFTER:
        BigWorld.callback(delay, again)


def _redraw():
    if _st['size_index'] is not None and _period_ok():
        _draw()


def _on_resize(*args):
    _st['font'] = None
    _redraw()


def _menu_open():
    _st['menus'] += 1
    _clear()


def _menu_close():
    _st['menus'] = max(0, _st['menus'] - 1)
    if _st['menus'] == 0:
        _redraw()


# ---- hooks

def _hook(cls, name, make):
    orig = getattr(cls, name)
    _patched[(cls, name)] = orig
    setattr(cls, name, make(orig))


def _make_apply(orig):
    def applyNewSize(self, size, *a, **kw):
        result = orig(self, size, *a, **kw)
        try:
            _st['minimap_on'] = True
            _st['size_index'] = max(0, min(len(MAP_SIZES) - 1, int(round(float(size)))))
            _start_waiting()
        except Exception:
            log.exception('apply hook failed')
        return result
    return applyNewSize


def _make_dispose(orig):
    def _dispose(self, *a, **kw):
        try:
            _st['poll_token'] += 1
            _st['redraw_token'] += 1
            _clear()
            _st['size_index'] = None
            _st['menus'] = 0
            _st['minimap_on'] = True
            _st['loaded'] = False
        except Exception:
            pass
        return orig(self, *a, **kw)
    return _dispose


def _make_loaded(orig):
    def logBattleLoadingFinished(self, *a, **kw):
        result = orig(self, *a, **kw)
        try:
            _on_loading_finished()
        except Exception:
            log.exception('loading hook failed')
        return result
    return logBattleLoadingFinished


def _make_visible(orig):
    def as_setVisibleS(self, isVisible, *a, **kw):
        result = orig(self, isVisible, *a, **kw)
        try:
            _st['minimap_on'] = bool(isVisible)
            _redraw()
        except Exception:
            log.exception('visible hook failed')
        return result
    return as_setVisibleS


def _make_populate(orig):
    def _populate(self, *a, **kw):
        try:
            _menu_open()
        except Exception:
            log.exception('menu hide failed')
        return orig(self, *a, **kw)
    return _populate


def _make_window_dispose(orig):
    def _dispose(self, *a, **kw):
        try:
            _menu_close()
        except Exception:
            log.exception('menu show failed')
        return orig(self, *a, **kw)
    return _dispose


def _hook_window(cls):
    _hook(cls, '_populate', _make_populate)
    _hook(cls, '_dispose', _make_window_dispose)


def init():
    _load_config()
    if not _cfg['enabled']:
        log.info('L4mp Minimap Grid disabled in %s', CFG_PATH)
        return
    try:
        from gui.Scaleform.daapi.view.battle.classic.minimap import ClassicMinimapComponent as C
        _hook(C, 'applyNewSize', _make_apply)
        _hook(C, '_dispose', _make_dispose)
        try:
            import Avatar
            _hook(Avatar.PlayerAvatar, 'logBattleLoadingFinished', _make_loaded)
        except Exception:
            log.exception('loading hook not available, using arena period only')
        if hasattr(C, 'as_setVisibleS'):
            _hook(C, 'as_setVisibleS', _make_visible)
        else:
            log.info('as_setVisibleS not found, grid stays when the minimap is hidden')
        try:
            from gui.Scaleform.daapi.view.battle.shared.ingame_menu import IngameMenu
            _hook_window(IngameMenu)
        except Exception:
            log.exception('IngameMenu hook failed')
        try:
            from gui.Scaleform.daapi.view.common.settings.SettingsWindow import SettingsWindow
            _hook_window(SettingsWindow)
        except Exception:
            log.exception('SettingsWindow hook failed')
        try:
            from gui import g_guiResetters
            g_guiResetters.add(_on_resize)
        except Exception:
            log.exception('resetters not available')
        log.info('L4mp Minimap Grid %s loaded', VERSION)
    except Exception:
        log.exception('Minimap Grid hooks failed')


def fini():
    try:
        _st['poll_token'] += 1
        _st['redraw_token'] += 1
        _clear()
        for (cls, name), orig in list(_patched.items()):
            setattr(cls, name, orig)
        _patched.clear()
        from gui import g_guiResetters
        g_guiResetters.discard(_on_resize)
    except Exception:
        pass
