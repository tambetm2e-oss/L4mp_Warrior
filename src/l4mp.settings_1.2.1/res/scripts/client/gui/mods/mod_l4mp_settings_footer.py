# -*- coding: utf-8 -*-
# L4mp Settings footer button 1.2.1 (TEST). Own code only.
# The button lives in the game's own footer row (so it moves with the footer), but it is added by this module alone:
# it hooks the footer's view model through OpenWG Gameface (gf_mod_inject, the same way L4mp Missions does it),
# so no footer.html is replaced and no other L4mp module is needed. Does not touch other mods' footer code.
import sys
import logging
import BigWorld

_log = logging.getLogger('L4mp.SettingsFooter')
_MAIN = 'gui.mods.mod_l4mp_settings'
_URL = 'coui://gui/gameface/mods/l4mp/settings/SettingsFooter.js'
TICK = 0.5
_hooks = []
_state = {'run': False, 'timer': None, 'vms': [], 'last': None}


def _manager():
    main = sys.modules.get(_MAIN)
    return getattr(main, '_manager', None) if main is not None else None


class _NoFooter(object):
    """Replaces the old footer binding of the Settings module (it replaced the game's footer model)."""
    def __init__(self, *args, **kwargs):
        self.ready = set()
        self.module = None

    def mounted(self, *args, **kwargs):
        pass

    def set_visible(self, *args, **kwargs):
        pass

    def uninstall(self, *args, **kwargs):
        pass


def _detach_old_footer():
    main = sys.modules.get(_MAIN)
    if main is None:
        _log.warning('Settings footer: main Settings module not found')
        return
    old = getattr(main, '_FooterBinding', None)
    main._FooterBinding = _NoFooter
    mgr = getattr(main, '_manager', None)
    footer = getattr(mgr, 'footer', None) if mgr is not None else None
    if footer is not None and not isinstance(footer, _NoFooter):
        try:
            footer.uninstall()
        except Exception:
            _log.exception('Settings footer: old footer binding could not be removed')
        mgr.footer = _NoFooter()
    _log.info('Settings footer: old footer binding switched off (was %s)', getattr(old, '__name__', old))


def _make_model():
    from frameworks.wulf import ViewModel

    class L4mpSettingsFooterModel(ViewModel):
        __slots__ = ('onAction',)

        def __init__(self):
            super(L4mpSettingsFooterModel, self).__init__(properties=1, commands=1)

        def _initialize(self):
            super(L4mpSettingsFooterModel, self)._initialize()
            self._addBoolProperty('visible', False)
            self.onAction = self._addCommand('onAction')

        def set_visible(self, value):
            with self.transaction():
                self._setBool(0, bool(value))

    return L4mpSettingsFooterModel


def _on_action(args):
    try:
        data = dict(args) if hasattr(args, 'keys') else {}
        act = str(data.get('action', ''))
        if act == 'open':
            mgr = _manager()
            if mgr is not None:
                mgr.open_or_close_panel()
        elif act == 'mounted':
            _log.info('Settings footer button mounted in the footer (%s)', data.get('where', ''))
        elif act == 'nofooter':
            _log.warning('Settings footer: JS could not find the footer row')
    except Exception:
        _log.exception('Settings footer: action failed')


def _push_visible():
    mgr = _manager()
    visible = False
    try:
        visible = bool(mgr is not None and mgr.in_garage())
    except Exception:
        visible = False
    alive = []
    for vm in _state['vms']:
        try:
            vm.set_visible(visible)
            alive.append(vm)
        except Exception:
            pass
    _state['vms'] = alive
    if visible != _state['last']:
        _state['last'] = visible
        _log.info('Settings footer: visible=%s models=%s', visible, len(alive))


def _tick():
    _state['timer'] = None
    try:
        _push_visible()
    except Exception:
        _log.exception('Settings footer: tick failed')
    if _state['run']:
        try:
            _state['timer'] = BigWorld.callback(TICK, _tick)
        except Exception:
            pass


def _footer_base():
    # The footer page itself is not a sub view of its own page, so OpenWG cannot inject into its root model.
    # The footer's children (server info, session statistics, contacts ... registered in LobbyFooter._initChildren)
    # are sub views of that page: we use the server info child, which exists in the whole lobby footer.
    from gui.impl.gen.view_models.views.lobby.page.footer.server_info_model import ServerInfoModel
    return ServerInfoModel


def init():
    if _hooks:
        return
    _detach_old_footer()
    try:
        from openwg_gameface import gf_mod_inject
        host = _footer_base()
    except Exception:
        _log.exception('Settings footer: OpenWG or the footer model not found; button disabled')
        return
    original = host._initialize

    def initialize(model):
        original(model)
        try:
            gf_mod_inject(model, 'l4mp_settings_footer', modules=[_URL])
            vm = _make_model()()
            vm.onAction += _on_action
            model._addViewModelProperty('L4mpSettingsFooterModel', vm)
            _state['vms'].append(vm)
            _state['vms'] = _state['vms'][-4:]
            _state['last'] = None
        except Exception:
            _log.exception('Settings footer: injection failed; native footer preserved')

    _hooks.append((host, '_initialize', original, initialize))
    setattr(host, '_initialize', initialize)
    _state['run'] = True
    _tick()
    _log.info('L4mp Settings footer button 1.2.1 loaded (hooked %s.%s)', host.__module__, host.__name__)


def fini():
    _state['run'] = False
    try:
        if _state.get('timer') is not None:
            BigWorld.cancelCallback(_state['timer'])
    except Exception:
        pass
    _state['timer'] = None
    for cls, name, original, replacement in reversed(_hooks):
        try:
            current = getattr(cls, name)
            if getattr(current, 'im_func', current) is replacement:
                setattr(cls, name, original)
        except Exception:
            _log.exception('Settings footer: cleanup failed')
    del _hooks[:]
    _state['vms'] = []
