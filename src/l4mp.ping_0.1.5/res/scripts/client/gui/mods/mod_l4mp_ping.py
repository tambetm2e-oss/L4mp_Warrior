# -*- coding: utf-8 -*-
# L4mp Ping 0.1.5 - own code. Shows the EU server ping in the hangar only.
# 0.1.1: hidden while the hangar is covered: other lobby view (shop, depot, ...), game menu,
# or any window (Battle Hits, L4mp Settings, ...). If detection fails the old behaviour (show) is kept.
# 0.1.2/0.1.3: also hidden on the Equipment / loadout screen (it is a hangar sub-state, the view alias stays 'hangar').
# 0.1.5: the Platoon window does not hide the ping any more; the window that hides it is logged in 'Ping hidden (...)'.
# 0.1.3: finds the lobby state machine getter at run time (no fixed import path); logs 'Ping route: ...' on changes.
import logging
import BigWorld
import GUI

_log = logging.getLogger('L4mp.Ping')
_REFRESH = 0.5
_ASK_EVERY = 60.0
_text = None
_shadow = None
_bold = None
_timer = None
_attached = False
_last_ask = 0.0
_loader = None
_mgr = None
_why = None
_GREEN = (90, 235, 110, 255)
_RED = (255, 70, 60, 255)
_WAIT = 15.0
_FONT = 'default_medium.font'
_NEUTRAL = (200, 210, 225, 255)
_HANGAR = 'hangar'
_WINDOW_LAYERS = ('WINDOW', 'FULLSCREEN_WINDOW', 'TOP_WINDOW', 'OVERLAY')


_state = {'route': None, 'lsm': None}


def _route_text():
    # Text of the lobby state machine's visible route, e.g. "GeneratedEquipmentLoadoutState(subScope/subLayer/hangar/loadout/equipment)".
    import sys
    getter = _state['lsm']
    if getter is None:
        for mod in list(sys.modules.values()):
            fn = getattr(mod, 'getLobbyStateMachine', None)
            if callable(fn):
                getter = _state['lsm'] = fn
                break
    if getter is None:
        return ''
    machine = getter()
    parts = []
    info = getattr(machine, 'visibleRouteInfo', None)
    for obj, name in ((info, 'state'), (machine, 'visibleState'), (machine, 'currentVisibleState')):
        try:
            value = getattr(obj, name, None) if obj is not None else None
            if value is not None:
                parts.append(str(value))
        except Exception:
            pass
    return ' | '.join(parts)


_PLATOON_WORDS = ('platoon', 'squad', 'prebattle', 'prb_')


def _describe(obj):
    # Class name, module, alias/unique name of a view or window. Read only.
    parts = []
    try:
        parts.append(type(obj).__name__)
        parts.append(getattr(type(obj), '__module__', '') or '')
    except Exception:
        pass
    for n in ('alias', 'uniqueName', 'viewAlias'):
        try:
            v = getattr(obj, n, None)
            if v:
                parts.append(str(v))
        except Exception:
            pass
    for n in ('content', '_content', 'viewModel'):
        try:
            c = getattr(obj, n, None)
            if c is not None:
                parts.append(type(c).__name__)
                parts.append(getattr(type(c), '__module__', '') or '')
        except Exception:
            pass
    return ' '.join(parts)


def _is_platoon(obj):
    t = _describe(obj).lower()
    for w in _PLATOON_WORDS:
        if w in t:
            return True
    return False


def _views_of(cont):
    for n in ('getAllViews', 'getViews'):
        fn = getattr(cont, n, None)
        if fn is None:
            continue
        try:
            v = fn()
            if isinstance(v, dict):
                v = list(v.values())
            return list(v)
        except Exception:
            continue
    return None


def _hide():
    global _attached
    if _attached:
        for w in (_text, _shadow, _bold):
            try:
                GUI.delRoot(w)
            except Exception:
                pass
        _attached = False


def _in_garage():
    from skeletons.gui.app_loader import GuiGlobalSpaceID
    return _loader is not None and _loader.getSpaceID() == GuiGlobalSpaceID.LOBBY


def _cover():
    # Returns a short text when something covers the hangar, else None.
    try:
        text = _route_text()
        if text != _state['route']:
            _state['route'] = text
            _log.info('Ping route: %s', text)
        if '/loadout' in text or 'loadout' in text.lower():
            return 'route:loadout'
    except Exception:
        _log.debug('route cover check failed', exc_info=True)
    try:
        from helpers import dependency
        from frameworks.wulf import WindowLayer
        from skeletons.gui.app_loader import IAppLoader
        app = dependency.instance(IAppLoader).getDefLobbyApp()
        if app is not None:
            cm = app.containerManager
            sub = cm.getContainer(WindowLayer.SUB_VIEW)
            view = sub.getView() if sub is not None else None
            alias = getattr(view, 'alias', None) if view is not None else None
            if alias is not None and _HANGAR not in str(alias).lower():
                return 'view:%s' % alias
            for name in _WINDOW_LAYERS:
                layer = getattr(WindowLayer, name, None)
                if layer is None:
                    continue
                cont = cm.getContainer(layer)
                if cont is not None and cont.getViewCount() > 0:
                    views = _views_of(cont)
                    if views:
                        others = [v for v in views if not _is_platoon(v)]
                        if not others:
                            continue
                        return 'flash:%s %s' % (name, _describe(others[0])[:120])
                    return 'flash:%s' % name
    except Exception:
        _log.debug('flash cover check failed', exc_info=True)
    try:
        from frameworks.wulf import WindowLayer
        from skeletons.gui.impl import IGuiLoader
        from helpers import dependency
        wm = dependency.instance(IGuiLoader).windowsManager
        layers = [getattr(WindowLayer, n, None) for n in _WINDOW_LAYERS]
        found = wm.findWindows(lambda w: getattr(w, 'layer', None) in layers and getattr(w, 'layer', None) is not None)
        found = [w for w in found if not _is_platoon(w)]
        if found:
            return 'wulf:%s %s' % (getattr(found[0], 'layer', '?'), _describe(found[0])[:120])
    except Exception:
        _log.debug('wulf cover check failed', exc_info=True)
    return None


def _make(shadow):
    t = GUI.Text('')
    t.font = _FONT
    t.horizontalAnchor = GUI.Simple.eHAnchor.LEFT
    t.verticalAnchor = GUI.Simple.eVAnchor.TOP
    t.colour = (0, 0, 0, 220) if shadow else _NEUTRAL
    return t


def _place():
    sw, sh = BigWorld.screenSize()
    x = -1.0 + 2.0 * 0.021 * sw / sw
    y = 1.0 - 2.0 * (0.094 if sw >= 1500 else 0.135) * sh / sh
    d = max(1.0, round(sh / 720.0))
    _text.position = (x, y, 0.1)
    _shadow.position = (x + 2.0 * d / sw, y - 2.0 * d / sh, 0.1)
    _bold.position = (x + 1.0 * d / sw, y, 0.1)


def _ping():
    from predefined_hosts import g_preDefinedHosts
    now = BigWorld.time()
    if now - _last_ask >= _ASK_EVERY:
        globals()['_last_ask'] = now
        try:
            g_preDefinedHosts.requestPing(True)
        except Exception:
            _log.exception('ping request failed')
    data = g_preDefinedHosts.getHostPingData(_mgr.url)
    return data.value, data.status


def _update():
    global _timer, _text, _shadow, _bold, _attached, _why
    _timer = None
    try:
        if not _in_garage():
            _hide()
        else:
            why = _cover()
            if why != _why:
                _why = why
                _log.info('Ping %s', 'hidden (%s)' % why if why else 'shown')
            if why:
                _hide()
            else:
                if _text is None:
                    _text = _make(False)
                    _shadow = _make(True)
                    _bold = _make(False)
                val, status = _ping()
                if val is not None and val >= 0:
                    msg, col = 'Ping: %d ms' % val, _GREEN
                elif BigWorld.time() - _last_ask < _WAIT:
                    msg, col = 'Ping: ...', _NEUTRAL
                else:
                    msg, col = 'Ping: viga', _RED
                _text.text = msg
                _shadow.text = msg
                _text.colour = col
                _bold.text = msg
                _bold.colour = col
                _place()
                if not _attached:
                    GUI.addRoot(_shadow)
                    GUI.addRoot(_bold)
                    GUI.addRoot(_text)
                    _attached = True
    except Exception:
        _log.exception('Ping update failed')
    _timer = BigWorld.callback(_REFRESH, _update)


def _space_changed(*args):
    global _timer
    _hide()
    if _timer is not None:
        BigWorld.cancelCallback(_timer)
        _timer = None
    _update()


def init():
    global _loader, _mgr
    from helpers import dependency
    from skeletons.gui.app_loader import IAppLoader
    from skeletons.connection_mgr import IConnectionManager
    _loader = dependency.instance(IAppLoader)
    _mgr = dependency.instance(IConnectionManager)
    _loader.onGUISpaceEntered += _space_changed
    _loader.onGUISpaceLeft += _space_changed
    _update()


def fini():
    global _loader, _timer, _text, _shadow, _bold
    if _loader is not None:
        _loader.onGUISpaceEntered -= _space_changed
        _loader.onGUISpaceLeft -= _space_changed
        _loader = None
    if _timer is not None:
        BigWorld.cancelCallback(_timer)
        _timer = None
    _hide()
    _text = _shadow = _bold = None
