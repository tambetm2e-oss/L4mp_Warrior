# -*- coding: utf-8 -*-
"""L4mp Menu Top 0.1.31 (test). Moves the garage's own menu buttons into one row at the top (layout only).
It reads nothing, sends nothing and changes no game data: the buttons stay the game's own, so every click does what it does today.
Own injection point (the game's MainMenuModel). Every step is in try/except: an error leaves the native garage as it is."""
import logging

_log = logging.getLogger('L4mp.MenuTop')
_URL = 'coui://gui/gameface/mods/l4mp/menutop/MenuTop.js'
_hooks = []


def init():
    if _hooks:
        return
    try:
        from openwg_gameface import gf_mod_inject
        from gui.impl.gen.view_models.views.lobby.hangar.main_menu_model import MainMenuModel as HostModel
    except Exception:
        _log.exception('MenuTop: required game or openwg modules not found; disabled')
        return
    original = HostModel._initialize

    def initialize(model):
        original(model)
        try:
            gf_mod_inject(model, 'l4mp_menu_top', modules=[_URL])
            _log.info('MenuTop: injected into the main menu model')
        except Exception:
            _log.exception('MenuTop: injection failed; native garage preserved')

    _hooks.append((HostModel, '_initialize', original, initialize))
    setattr(HostModel, '_initialize', initialize)
    _log.info('L4mp Menu Top 0.1.31 loaded (layout only)')


def fini():
    for cls, name, original, replacement in reversed(_hooks):
        try:
            current = getattr(cls, name)
            if getattr(current, 'im_func', current) is replacement:
                setattr(cls, name, original)
        except Exception:
            _log.exception('MenuTop: cleanup failed')
    del _hooks[:]
