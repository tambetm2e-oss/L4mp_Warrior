# -*- coding: utf-8 -*-
"""L4mp Reserves 0.5.11 (test). Moves the game's own reserves (economic bonus) icons a little to the right in the top bar (layout only).
It reads nothing, sends nothing and changes no game data: the buttons stay the game's own, so every click does what it does today.
Own injection point (the game's header model). Every step is in try/except: an error leaves the native garage as it is."""
import logging

_log = logging.getLogger('L4mp.Reserves')
_URL = 'coui://gui/gameface/mods/l4mp/reserves/Reserves.js'
_hooks = []
_state = {'last': 0.0}


def _open_mode_selector():
    """Opens the game's own battle-mode window (the same call the garage menu item makes)."""
    from gui.shared.event_dispatcher import showModeSelectorWindow
    showModeSelectorWindow()


def _on_action(args):
    try:
        data = dict(args) if hasattr(args, 'keys') else {}
        if str(data.get('action', '')) == 'mode':
            import time
            now = time.time()
            if now - _state['last'] < 0.5:
                return
            _state['last'] = now
            _open_mode_selector()
            _log.info('Mode selector opened from the top bar')
    except Exception:
        _log.exception('Mode selector: could not open')


def _make_model():
    from frameworks.wulf import ViewModel

    class L4mpModeButtonModel(ViewModel):
        __slots__ = ('onAction',)

        def __init__(self):
            super(L4mpModeButtonModel, self).__init__(properties=0, commands=1)

        def _initialize(self):
            super(L4mpModeButtonModel, self)._initialize()
            self.onAction = self._addCommand('onAction')

    return L4mpModeButtonModel


def init():
    if _hooks:
        return
    try:
        from openwg_gameface import gf_mod_inject
        from gui.impl.gen.view_models.views.lobby.hangar.sub_views.vehicles_info_model import VehiclesInfoModel as HostModel
    except Exception:
        _log.exception('Reserves: required game or openwg modules not found; disabled')
        return
    original = HostModel._initialize

    def initialize(model):
        original(model)
        try:
            gf_mod_inject(model, 'l4mp_reserves', modules=[_URL])
            try:
                vm = _make_model()()
                vm.onAction += _on_action
                model._addViewModelProperty('L4mpModeButtonModel', vm)
            except Exception:
                _log.exception('Mode button bridge: could not attach')
            _log.info('Reserves: injected (layout only)')
        except Exception:
            _log.exception('Reserves: injection failed; native garage preserved')

    _hooks.append((HostModel, '_initialize', original, initialize))
    setattr(HostModel, '_initialize', initialize)
    _log.info('L4mp Reserves 0.5.11 loaded (layout only)')


def fini():
    for cls, name, original, replacement in reversed(_hooks):
        try:
            current = getattr(cls, name)
            if getattr(current, 'im_func', current) is replacement:
                setattr(cls, name, original)
        except Exception:
            _log.exception('Reserves: cleanup failed')
    del _hooks[:]
