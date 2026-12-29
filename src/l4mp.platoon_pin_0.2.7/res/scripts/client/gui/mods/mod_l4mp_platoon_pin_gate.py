# -*- coding: utf-8 -*-
# L4mp Platoon Card gate 0.2.7 - written by L4mp.
# The platoon members window is kept open only in the plain garage. While the
# Battle Hits viewer is open (e.g. when a platoon member presses "ready") it must
# stay out of the way; it comes back when the viewer is closed.
# 0.2.7: the window is also hidden in every lobby view other than the garage
# (Storage, Shop, ...) and comes back when the garage is shown again.
import logging

log = logging.getLogger('L4mp.PlatoonPinGate')
_state = {'orig_in_garage': None, 'orig_closed': None, 'closed_owner': None, 'blocked': False,
          'orig_keep': None, 'hidden_log': False}


def _viewer_open():
    try:
        import l4mp_hits_viewer_base as base
        manager = getattr(base, '_manager', None)
        return manager is not None and getattr(manager, 'viewer', None) is not None
    except Exception:
        return False


def _outside_garage(pin):
    # True only in the lobby, on a route that is not the plain garage.
    import BigWorld
    machine = getattr(pin, '_machine', None)
    if machine is None or not isinstance(BigWorld.player(), pin.PlayerAccount):
        return False
    if pin.dependency.instance(pin.IAppLoader).getSpaceID() != pin.GuiGlobalSpaceID.LOBBY:
        return False
    state = machine.visibleState
    if state is None:
        return False
    return not str(state.getStateID()).endswith('/hangar/{root}')


def _hide_member_window(pin):
    controller = pin.dependency.instance(pin.IPlatoonController)
    view = controller._PlatoonController__getView(pin.EPlatoonLayout.MEMBER)
    if not view:
        return
    window = view.getParentWindow()
    if window is not None and not window.isHidden():
        window.hide()
        if not _state['hidden_log']:
            _state['hidden_log'] = True
            log.info('Not in the garage: platoon window hidden')


def init():
    try:
        from gui.mods import mod_l4mp_platoon_pin as pin
        orig = pin._in_main_garage
        _state['orig_in_garage'] = orig

        def in_main_garage():
            if _viewer_open():
                if not _state['blocked']:
                    _state['blocked'] = True
                    log.info('Battle Hits is open: platoon window is not restored')
                return False
            _state['blocked'] = False
            return orig()

        pin._in_main_garage = in_main_garage
        _state['pin'] = pin
        orig_keep = pin._keep_open
        _state['orig_keep'] = orig_keep

        def keep_open():
            try:
                if _outside_garage(pin):
                    _hide_member_window(pin)
                else:
                    _state['hidden_log'] = False
            except Exception:
                log.exception('Platoon gate: could not hide the window')
            return orig_keep()

        pin._keep_open = keep_open
    except Exception:
        log.exception('Platoon gate: platoon mod not found')
        return
    try:
        import l4mp_hits_viewer_base as base
        owner = base.HitsManager
        orig_closed = owner.viewer_closed
        _state['closed_owner'] = owner
        _state['orig_closed'] = orig_closed

        def viewer_closed(self, *a, **kw):
            result = orig_closed(self, *a, **kw)
            _state['blocked'] = False
            log.info('Battle Hits closed: platoon window may return')
            try:
                _state['pin']._schedule()
            except Exception:
                log.exception('Platoon gate: could not bring the window back')
            return result

        owner.viewer_closed = viewer_closed
    except Exception:
        log.exception('Platoon gate: Battle Hits viewer not found')
    log.info('L4mp Platoon Card gate 0.2.7 active')


def fini():
    try:
        pin = _state.get('pin')
        if pin is not None and _state['orig_in_garage'] is not None:
            pin._in_main_garage = _state['orig_in_garage']
        if pin is not None and _state['orig_keep'] is not None:
            pin._keep_open = _state['orig_keep']
        if _state['closed_owner'] is not None:
            _state['closed_owner'].viewer_closed = _state['orig_closed']
    except Exception:
        pass
