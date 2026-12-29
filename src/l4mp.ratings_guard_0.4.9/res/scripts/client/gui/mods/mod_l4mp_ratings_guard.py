# -*- coding: utf-8 -*-
# L4mp Ratings Guard 0.4.9 - hides the garage WN8/WNX text while the settings window is open
# and keeps the WN8/WNX lettering in one typeface family (default_*) at every resolution.
from __future__ import print_function
import logging
log = logging.getLogger('L4mp.RatingsGuard')
_state = {'open': 0, 'saved': None}


def _ratings():
    try:
        from gui.mods import mod_l4mp_ratings as m
        return m
    except Exception:
        return None


def _opened():
    _state['open'] += 1
    if _state['open'] != 1:
        return
    m = _ratings()
    if m is None:
        return
    _state['saved'] = m._state.get('hangar')
    m._state['hangar'] = False
    m._garage_update()


def _closed():
    _state['open'] = max(0, _state['open'] - 1)
    if _state['open'] != 0:
        return
    m = _ratings()
    if m is None:
        return
    if _state['saved'] is not None:
        m._state['hangar'] = _state['saved']
    _state['saved'] = None
    m._garage_update()


GARAGE_FONT = 'default_medium.font'
GARAGE_DY = 14.0
BATTLE_DY_MAX_H = 800.0   # only 1366x768 / 1280x768 / 1280x800 get the drop; other sizes stay as they were
BATTLE_DY = 0.043   # battle text drop below the top panel, as a fraction of the screen height (screens < 1440 p)
BATTLE_FONT = 'default_medium.font'   # battle WN8/WNX text: the same largest face at every resolution
GAP_PX = 23.0
SIDE_GAP = 26.0
COLUMN_BELOW_W = 1500.0   # below this screen width WN8/WNX are drawn one under the other
STACK = 1
FREE_SPOT = False   # True: use FREE_X/FREE_Y instead of the spot under the player name
FREE_X = 0.215
FREE_Y = 0.092
_fx = {'done': False, 'bold': None}


def _screen_h():
    try:
        import GUI
        return float(GUI.screenResolution()[1])
    except Exception:
        return 1440.0


_dbg = {'last': None}
_own = {'objs': [], 'sig': None}


def _drop_own():
    try:
        import GUI
        for o in _own['objs']:
            try:
                GUI.delRoot(o)
            except Exception:
                pass
    except Exception:
        pass
    _own['objs'] = []
    _own['sig'] = None


def _side_by_side(lines):
    # The garage text is drawn here with fresh text objects (created complete, once, the same way the
    # probe strings were - those came out bright). The Ratings mod's own garage texts are blanked.
    import GUI
    W, H = [float(v) for v in GUI.screenResolution()[:2]]
    rows = lines.texts
    if len(rows) < 2 or rows[0][0] is None or rows[1][0] is None:
        return
    r0, r1 = rows[0][0], rows[1][0]
    t0, t1 = r0.text, r1.text
    if t0 and t1:
        sig = (t0, t1, tuple(r0.colour), tuple(r1.colour), str(r0.font), W, H)
        if sig != _own['sig']:
            _drop_own()
            _own['sig'] = sig
            if FREE_SPOT:
                x0 = round(FREE_X * W)
                y0 = round(FREE_Y * H)
            else:   # under the player name, where the Ratings mod puts its garage text
                q = r0.position
                x0 = round((q[0] + 1.0) / 2.0 * W)
                y0 = round((1.0 - q[1]) / 2.0 * H)
            ty = 1.0 - 2.0 * y0 / H

            def make(text, colour, px, py=None):
                o = GUI.Text(text)
                o.font = str(r0.font)
                o.horizontalAnchor = GUI.Simple.eHAnchor.LEFT
                o.verticalAnchor = GUI.Simple.eVAnchor.TOP
                o.colour = tuple(int(v) for v in colour)
                o.position = (-1.0 + 2.0 * px / W, ty if py is None else 1.0 - 2.0 * py / H, 0.1)
                GUI.addRoot(o)
                _own['objs'].append(o)
                return o
            o0 = make(t0, r0.colour, x0)
            try:
                w = float(o0.stringDimensions(t0)[0])
            except Exception:
                w = 91.0
            if W < COLUMN_BELOW_W:   # very small screens: WN8 and WNX in a column (WNX under WN8), not side by side
                try:
                    dy = (float(r0.position[1]) - float(r1.position[1])) / 2.0 * H
                except Exception:
                    dy = 0.0
                make(t1, r1.colour, x0, y0 + max(dy, 20.0))
            else:
                make(t1, r1.colour, x0 + round(w + SIDE_GAP))
            log.info('garage text drawn: %r + %r at %d,%d px, WN8 width %.1f', t0, t1, x0, y0, w)
    for row in rows[:2]:
        for t in row:
            if t is not None and t.text:
                t.text = ''


def _wrap_show(m):
    # Garage rows: keep the line gap at a fixed pixel size (the bitmap font does not shrink with
    # the resolution, the gap did), force the colour opaque, and log what is drawn.
    try:
        cls = m.Lines
        base = cls.show

        def show(self, *a, **kw):
            horizontal = kw.get('horizontal', a[6] if len(a) > 6 else False)
            if horizontal:
                # battle text: below the top score panel on small screens only (height <= BATTLE_DY_MAX_H)
                try:
                    sz = m._scale_and_size()
                    if sz and sz[1] <= BATTLE_DY_MAX_H and sz[2] > 0:
                        dy = BATTLE_DY * float(sz[1]) / float(sz[2])
                        if len(a) > 1:
                            a = list(a)
                            a[1] = float(a[1]) + dy
                        elif 'y_px' in kw:
                            kw['y_px'] = float(kw['y_px']) + dy
                except Exception:
                    log.exception('battle offset failed')
            if not horizontal:
                try:
                    sz = m._scale_and_size()
                    if sz and sz[2] > 0:
                        m._cfg['line_gap'] = max(34.0, GAP_PX / float(sz[2]))
                except Exception:
                    log.exception('gap failed')
            res = base(self, *a, **kw)
            if not horizontal:
                try:
                    info = []
                    for i, row in enumerate(self.texts):
                        for j, t in enumerate(row):
                            if t is None:
                                continue
                            c = tuple(t.colour)
                            if len(c) == 4 and c[:3] != (0, 0, 0) and c[3] != 255:
                                t.colour = (c[0], c[1], c[2], 255)
                            info.append((i, j, tuple(t.colour), tuple(t.position), str(t.font)))
                    key = repr(info)
                    if key != _dbg['last']:
                        _dbg['last'] = key
                        log.info('garage rows: %s', key)
                except Exception:
                    log.exception('garage row fix failed')
            if not horizontal:
                try:
                    _side_by_side(self)
                except Exception:
                    log.exception('side by side failed')
            return res
        cls.show = show
        base_close = cls.close

        def close(self, *a, **kw):
            try:
                _drop_own()
            except Exception:
                log.exception('own text close failed')
            return base_close(self, *a, **kw)
        cls.close = close
    except Exception:
        log.exception('show wrap failed')


def _apply_fonts():
    # Garage text: always the largest bitmap font; bold only on tall screens.
    # Battle text keeps the Ratings mod's own choices.
    try:
        m = _ratings()
        if m is None or _fx['done']:
            return
        _fx['done'] = True
        _fx['bold'] = m._cfg.get('bold')
        orig = m._pick_font

        def _pick_font():
            try:
                if not getattr(m, '_drawing_battle_ratings', False):
                    m._cfg['bold'] = bool(_screen_h() >= 1400.0)
                    if m._cfg['bold']:
                        m._cfg['bold_px'] = 1.0
                    return GARAGE_FONT
                m._cfg['bold'] = _fx['bold']
                return BATTLE_FONT
            except Exception:
                log.exception('garage font failed')
            return orig()
        m._pick_font = _pick_font
        _wrap_show(m)
        m._cfg['garage_y'] = float(m._cfg.get('garage_y', 0.0)) + GARAGE_DY
        m._state['font_h'] = None
        log.info('Ratings garage lettering: %s, y+%d', GARAGE_FONT, GARAGE_DY)
    except Exception:
        log.exception('Ratings font setup failed')


_poll = {'blocked': False, 'last': None, 'wlast': None, 'gc_t': 0.0}


def _layers():
    # number of open views per window layer; any window on top of the garage (ESC menu, settings,
    # other dialogs) hides the garage text
    from helpers import dependency
    from skeletons.gui.app_loader import IAppLoader
    from frameworks.wulf import WindowLayer
    app = dependency.instance(IAppLoader).getApp()
    if app is None or getattr(app, 'containerManager', None) is None:
        return {}
    cm = app.containerManager
    out = {}
    for name in ('WINDOW', 'FULLSCREEN_WINDOW', 'TOP_WINDOW', 'OVERLAY'):
        layer = getattr(WindowLayer, name, None)
        if layer is None:
            continue
        c = cm.getContainer(layer)
        if c is not None:
            out[name] = int(c.getViewCount())
    return out


def _l4mp_windows():
    # L4mp's own Gameface windows (Battle Hits viewer). They are not in the Scaleform containers
    # that _layers() counts, so the garage text stayed on top of the Battle Hits screen.
    # Returns a list of (class, launcher, fullscreen, stopping) for every live L4mp window.
    wins = None
    try:
        from helpers import dependency
        from skeletons.gui.impl import IGuiLoader
        wm = getattr(dependency.instance(IGuiLoader), 'windowsManager', None)
        if wm is not None and hasattr(wm, 'findWindows'):
            wins = list(wm.findWindows(lambda w: True))
    except Exception:
        wins = None
    if wins is None:
        # fallback: scan live objects (throttled)
        import time
        import gc
        now = time.time()
        if now - _poll['gc_t'] < 1.2:
            return _poll.get('gc_last', [])
        _poll['gc_t'] = now
        wins = []
        for o in gc.get_objects():
            try:
                if type(o).__name__ == 'L4mpWindow':
                    wins.append(o)
            except Exception:
                pass
        out = _filter_l4mp(wins)
        _poll['gc_last'] = out
        return out
    return _filter_l4mp(wins)


def _filter_l4mp(wins):
    out = []
    for w in wins:
        try:
            t = type(w)
            if t.__name__ != 'L4mpWindow' and getattr(t, '__module__', '') != 'l4mp_window':
                continue
            out.append((t.__name__, bool(getattr(w, 'launcher', False)),
                        bool(getattr(w, 'fullscreen', False)), bool(getattr(w, 'stopping', False))))
        except Exception:
            pass
    return out


def _poll_tick():
    try:
        import BigWorld
        BigWorld.callback(0.4, _poll_tick)
    except Exception:
        pass
    try:
        counts = _layers()
        blocked = any(v > 0 for v in counts.values())
        try:
            ws = _l4mp_windows()
            if ws != _poll['wlast']:
                _poll['wlast'] = ws
                log.info('L4mp windows: %s', ws)
            # any L4mp window that is not the small launcher button (Battle Hits full view)
            if any((not w[1]) and (not w[3]) for w in ws):
                blocked = True
        except Exception:
            if not _poll.get('werr'):
                _poll['werr'] = True
                log.exception('L4mp window check failed')
        if counts != _poll['last']:
            _poll['last'] = counts
            log.info('window layers: %s', counts)
        if blocked and not _poll['blocked']:
            _poll['blocked'] = True
            _opened()
        elif not blocked and _poll['blocked']:
            _poll['blocked'] = False
            _closed()
    except Exception:
        if not _poll.get('err'):
            _poll['err'] = True
            log.exception('window layer check failed')


def _hook(cls):
    def mk_pop(orig):
        def _populate(self, *a, **kw):
            try:
                _opened()
            except Exception:
                log.exception('guard hide failed')
            return orig(self, *a, **kw)
        return _populate

    def mk_dis(orig):
        def _dispose(self, *a, **kw):
            try:
                _closed()
            except Exception:
                log.exception('guard show failed')
            return orig(self, *a, **kw)
        return _dispose
    cls._populate = mk_pop(cls._populate)
    cls._dispose = mk_dis(cls._dispose)


def init():
    for path in ('gui.Scaleform.daapi.view.battle.shared.ingame_menu',
                 'gui.Scaleform.daapi.view.common.ingame_menu',
                 'gui.Scaleform.daapi.view.lobby.ingame_menu'):
        try:
            mod = __import__(path, fromlist=['IngameMenu'])
            _hook(mod.IngameMenu)
            log.info('menu hook: %s', path)
        except Exception:
            pass
    try:
        from gui.Scaleform.daapi.view.common.settings.SettingsWindow import SettingsWindow
        _hook(SettingsWindow)
        log.info('L4mp Ratings Guard 0.4.9 loaded')
    except Exception:
        log.exception('Ratings Guard hook failed')
    try:
        import BigWorld
        BigWorld.callback(2.0, _apply_fonts)
        BigWorld.callback(3.0, _poll_tick)
    except Exception:
        log.exception('Ratings font timer failed')


def fini():
    pass
