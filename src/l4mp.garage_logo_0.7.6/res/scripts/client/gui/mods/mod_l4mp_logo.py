# -*- coding: utf-8 -*-
"""Local L4mp wordmark, visible in lobby space and closed before battle.
0.7.6: the player can drag the logo and hide it (a small dot stays to bring it back); the position is kept in
       mods/configs/l4mp/logo_ui.json and the size follows the page height. This needs net.openwg.gameface: without it
       the old fixed GUI.Simple logo is used exactly as before (no dependency).
0.4.9: the logo sits further right (clear of the centred garage menu row) and a little higher.
0.4.8: the logo is also hidden while a window / menu / popup is open on top of the hangar."""
import json
import logging
import os

import BigWorld
import GUI

_log = logging.getLogger('L4mp.Logo')
_URL = 'coui://gui/gameface/mods/l4mp/logo/LogoPanel.js'
_UI_PATH = os.path.join('mods', 'configs', 'l4mp', 'logo_ui.json')
_DEFAULT_TEXTURE = 'gui/maps/icons/l4mp/garage_logo.png'
_gf = {'vm': None, 'vms': {}, 'ui': None, 'last': None, 'texture': None, 'hook': None}

_loader = None
_window = None
_image = None
_pending = None
_attempts = 0
_machine = None
_tick_id = None
_overlay = False
_hits_visible = False
texture_provider = None  # set by L4mp Settings: returns the chosen logo texture path
_OVERLAY_LAYERS = ('TOP_WINDOW', 'WINDOW', 'FULLSCREEN_WINDOW', 'OVERLAY')


class _GfShim(object):
    """Stands in for the old GUI image so L4mp Settings can still set the logo colour (textureName)."""

    def _get(self):
        return _gf['texture'] or _DEFAULT_TEXTURE

    def _set(self, value):
        if value and value != _gf['texture']:
            _gf['texture'] = value
            _gf_push()

    textureName = property(_get, _set)


def _ui_clean(raw):
    out = {}
    pos = raw.get('pos')
    if isinstance(pos, dict):
        try:
            x = float(pos.get('x'))
            y = float(pos.get('y'))
            if -0.2 <= x <= 1.2 and -0.2 <= y <= 1.2:
                out['pos'] = {'x': x, 'y': y}
        except Exception:
            pass
    by = raw.get('posBy')
    if isinstance(by, dict):
        clean = {}
        for key, val in by.items():
            try:
                x = float(val.get('x'))
                y = float(val.get('y'))
                if -50 <= x <= 20000 and -50 <= y <= 20000 and len(str(key)) < 16:
                    clean[str(key)] = {'x': x, 'y': y}
            except Exception:
                pass
        out['posBy'] = clean
    out['hidden'] = bool(raw.get('hidden'))
    return out


def _ui_load():
    if _gf['ui'] is not None:
        return _gf['ui']
    ui = {'hidden': False}
    try:
        if os.path.isfile(_UI_PATH):
            with open(_UI_PATH, 'rb') as f:
                raw = json.loads(f.read().decode('utf-8'))
            if isinstance(raw, dict):
                ui = _ui_clean(raw)
    except Exception:
        _log.exception('Logo: could not read logo settings')
    _gf['ui'] = ui
    return ui


def _ui_save(ui):
    try:
        folder = os.path.dirname(_UI_PATH)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with open(_UI_PATH, 'wb') as f:
            f.write(json.dumps(ui, sort_keys=True).encode('utf-8'))
    except Exception:
        _log.exception('Logo: could not save logo settings')


def _gf_texture():
    if _gf['texture']:
        return _gf['texture']
    try:
        if texture_provider is not None:
            texture = texture_provider()
            if texture:
                return texture
    except Exception:
        pass
    return _DEFAULT_TEXTURE


def _gf_push():
    if _gf['vm'] is None:
        return
    try:
        text = json.dumps({'v': 1, 'visible': bool(_is_hangar()), 'texture': _gf_texture(), 'ui': _ui_load()}, sort_keys=True)
        if text == _gf['last']:
            return
        _gf['last'] = text
        # the header view and the main hangar view each show the logo in their own part of the screen
        for vm in list(_gf['vms'].values()) or [_gf['vm']]:
            try:
                vm.send(text)
            except Exception:
                _log.exception('Logo: could not send data to one logo panel')
    except Exception:
        _log.exception('Logo: could not send data to the logo panel')


def _gf_action(args):
    try:
        data = dict(args) if hasattr(args, 'keys') else {}
        act = str(data.get('action', ''))
        if act == 'ui':
            ui = _ui_clean(json.loads(data.get('ui') or '{}'))
            if ui != _gf['ui']:
                _gf['ui'] = ui
                _ui_save(ui)
                _gf['last'] = None
                _gf_push()
        elif act == 'mounted':
            _gf['last'] = None
            _gf_push()
    except Exception:
        _log.exception('Logo: action failed')


def _gf_make_model():
    from frameworks.wulf import ViewModel

    class L4mpLogoModel(ViewModel):
        __slots__ = ('onAction',)

        def __init__(self):
            super(L4mpLogoModel, self).__init__(properties=1, commands=1)

        def _initialize(self):
            super(L4mpLogoModel, self)._initialize()
            self._addStringProperty('payload', '{}')
            self.onAction = self._addCommand('onAction')

        def send(self, value):
            with self.transaction():
                self._setString(0, value)

    return L4mpLogoModel


_HOSTS = (
    ('gui.impl.gen.view_models.views.lobby.page.header.fight_start_model', 'FightStartModel'),
)


def _gf_install():
    """OpenWG allows one injection per model and the main menu model is taken by the menu module, so the logo panel script
    is injected through its own host models (the script guards against running twice)."""
    if _gf['hook']:
        return
    try:
        from openwg_gameface import gf_mod_inject
    except Exception:
        _log.info('Logo: openwg not available; the fixed logo is used')
        return
    hooks = []
    for mod_name, cls_name in _HOSTS:
        try:
            host = getattr(__import__(mod_name, fromlist=[cls_name]), cls_name)
        except Exception:
            _log.info('Logo: host %s not found', cls_name)
            continue
        original = host._initialize

        def make(original, cls_name):
            def initialize(model):
                original(model)
                try:
                    gf_mod_inject(model, 'l4mp_garage_logo', modules=[_URL])
                    vm = _gf_make_model()()
                    vm.onAction += _gf_action
                    model._addViewModelProperty('L4mpLogoModel', vm)
                    _gf['vm'] = vm
                    _gf['vms'][cls_name] = vm
                    _gf['last'] = None
                    global _window
                    _close()
                    _window = _GfShim()
                    _gf_push()
                    _log.info('Logo: movable logo panel attached to %s', cls_name)
                except Exception:
                    _log.exception('Logo: could not attach the movable logo to %s', cls_name)
            return initialize
        repl = make(original, cls_name)
        hooks.append((host, '_initialize', original, repl))
        setattr(host, '_initialize', repl)
    _gf['hook'] = hooks


def _gf_remove():
    for cls, name, original, replacement in (_gf['hook'] or []):
        try:
            current = getattr(cls, name)
            if getattr(current, 'im_func', current) is replacement:
                setattr(cls, name, original)
        except Exception:
            _log.exception('Logo: cleanup failed')
    _gf['hook'] = None
    _gf['vm'] = None
    _gf['vms'] = {}


def _overlay_open():
    """True when any window layer of the lobby holds a view (game menu, settings, dialogs ...)."""
    try:
        from frameworks.wulf import WindowLayer
        app = _loader.getApp() if _loader is not None else None
        manager = getattr(app, 'containerManager', None)
        if manager is None:
            return False
        for name in _OVERLAY_LAYERS:
            layer = getattr(WindowLayer, name, None)
            if layer is None:
                continue
            container = manager.getContainer(layer)
            if container is not None and container.getViewCount() > 0:
                return True
    except Exception:
        import traceback
        traceback.print_exc()
    return False


def _is_hangar():
    if _hits_visible or _overlay or _machine is None or _machine.visibleState is None:
        return False
    state = _machine.visibleState
    state_id = str(state.getStateID()).lower()
    return state_id.endswith('/hangar/{root}') or state_id == 'hangar' or 'HangarState' in type(state).__name__


def _route_changed(info):
    global _attempts, _pending
    if _gf['vm'] is not None:
        _gf_push()
        return
    if _is_hangar() and _window is not None:
        return
    _close()
    if _is_hangar():
        _attempts = 0
        _pending = BigWorld.callback(0.01, _show)


def _tick():
    global _tick_id, _overlay
    _tick_id = None
    try:
        from skeletons.gui.app_loader import GuiGlobalSpaceID
        if _loader is not None and _loader.getSpaceID() == GuiGlobalSpaceID.LOBBY:
            state = _overlay_open()
            if state != _overlay:
                _overlay = state
                _log.info('Garage logo %s (window open: %s)' % ('hidden' if state else 'shown', state))
                _route_changed(None)
        elif _overlay:
            _overlay = False
    except Exception:
        import traceback
        traceback.print_exc()
    if _loader is not None:
        _tick_id = BigWorld.callback(0.25, _tick)


def _attach_machine():
    global _machine
    from gui.Scaleform.lobby_entry import getLobbyStateMachine
    machine = getLobbyStateMachine()
    if machine is _machine:
        return
    if _machine is not None:
        _machine.onVisibleRouteChanged -= _route_changed
    _machine = machine
    if _machine is not None:
        _machine.onVisibleRouteChanged += _route_changed


def _show_image():
    global _image, _window
    if _image is None:
        logo = GUI.Simple('gui/maps/icons/l4mp/garage_logo.png')
        logo.materialFX = GUI.Simple.eMaterialFX.BLEND
        logo.widthMode = GUI.Simple.eSizeMode.PIXEL
        logo.heightMode = GUI.Simple.eSizeMode.PIXEL
        logo.size = (248, 83)
        _image = logo
    width, height = GUI.screenResolution()[:2]
    left = max(24, min(width - 312, int(width * 0.75) - 288))
    if texture_provider is not None:
        try:
            texture = texture_provider()
            if texture and getattr(_image, 'textureName', None) != texture:
                _image.textureName = texture
        except Exception:
            import traceback
            traceback.print_exc()
    _image.position = (2.0 * (left + 124) / width - 1.0, 1.0 - 2.0 * 44.0 / height, 0.1)
    GUI.addRoot(_image)
    _window = _image


def _close():
    global _pending, _window
    if _pending is not None:
        BigWorld.cancelCallback(_pending)
        _pending = None
    if _window is not None:
        if not isinstance(_window, _GfShim):
            GUI.delRoot(_window)
        _window = None


def _show():
    global _pending, _attempts
    _pending = None
    if _gf['vm'] is not None:
        return
    from skeletons.gui.app_loader import GuiGlobalSpaceID
    if _loader is None or _loader.getSpaceID() != GuiGlobalSpaceID.LOBBY:
        return
    try:
        _attach_machine()
        if _machine is not None and _machine.visibleState is not None:
            if _is_hangar() and _window is None:
                _show_image()
            return
    except Exception:
        import traceback
        traceback.print_exc()
    _attempts += 1
    if _attempts < 30:
        _pending = BigWorld.callback(0.1, _show)


def _entered(space_id):
    global _attempts, _pending
    from skeletons.gui.app_loader import GuiGlobalSpaceID
    _close()
    if space_id == GuiGlobalSpaceID.LOBBY:
        _attempts = 0
        _pending = BigWorld.callback(0.01, _show)


def _left(space_id):
    _gf['vm'] = None
    _gf['last'] = None
    _close()


def set_hits_visible(visible):
    global _hits_visible
    visible = bool(visible)
    if visible == _hits_visible:
        return
    _hits_visible = visible
    _route_changed(None)


def init():
    global _loader, _tick_id
    if _loader is not None:
        return
    from helpers import dependency
    from skeletons.gui.app_loader import IAppLoader
    _loader = dependency.instance(IAppLoader)
    _loader.onGUISpaceEntered += _entered
    _loader.onGUISpaceLeft += _left
    _gf_install()
    _entered(_loader.getSpaceID())
    _tick_id = BigWorld.callback(0.25, _tick)
    _log.info('Garage logo initialized')


def fini():
    global _hits_visible, _image, _loader, _machine, _tick_id, _overlay
    _hits_visible = False
    _overlay = False
    _gf_remove()
    if _tick_id is not None:
        BigWorld.cancelCallback(_tick_id)
        _tick_id = None
    _close()
    _image = None
    if _loader is not None:
        _loader.onGUISpaceEntered -= _entered
        _loader.onGUISpaceLeft -= _left
        _loader = None
    if _machine is not None:
        _machine.onVisibleRouteChanged -= _route_changed
        _machine = None
