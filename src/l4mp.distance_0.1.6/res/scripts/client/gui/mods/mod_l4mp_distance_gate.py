# -*- coding: utf-8 -*-
"""L4mp Distance gate: no distance label (ours or the native one) before the battle has started."""
import logging

_log = logging.getLogger('L4mp.Distance')


def _in_battle():
    import BigWorld
    from constants import ARENA_PERIOD
    arena = getattr(BigWorld.player(), 'arena', None)
    return arena is not None and arena.period == ARENA_PERIOD.BATTLE


def init():
    try:
        import gui.mods.mod_l4mp_distance as m
    except Exception:
        _log.exception('Distance gate: module not found')
        return
    if getattr(m, '_l4mp_gate', False):
        return
    original = m._show

    def show(owner, distance):
        try:
            if not _in_battle():
                m._clear(owner)
                return True      # True also hides the native label (same as when our label is shown)
        except Exception:
            pass
        return original(owner, distance)

    m._show = show
    m._l4mp_gate = True
    _log.info('L4mp Distance 0.1.6: hidden until the battle starts')


def fini():
    pass
