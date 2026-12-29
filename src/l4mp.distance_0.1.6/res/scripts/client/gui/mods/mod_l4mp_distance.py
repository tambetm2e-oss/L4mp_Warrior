# -*- coding: utf-8 -*-
"""L4mp target distance: native game measurements, independent rendering."""
import logging

_hooks = []
_label = None
_owner = None
_panel = None
_timer = None
_poll_error = False
_log = logging.getLogger('L4mp.Distance')


def _clear(owner=None):
    global _label, _owner
    if owner is not None and owner is not _owner:
        return
    if _owner is not None:
        try:
            _owner.flashObject.l4mpSetRange('', 0x6ef53c, 0, 150)
        except Exception:
            pass
    _label = _owner = None


def _show(owner, distance):
    global _label, _owner
    from gui.battle_control.battle_constants import CROSSHAIR_VIEW_ID
    if (owner.getViewID() not in (CROSSHAIR_VIEW_ID.ARCADE, CROSSHAIR_VIEW_ID.SNIPER,
                                CROSSHAIR_VIEW_ID.STRATEGIC)
            or distance <= 0 or distance > 10000):
        _clear(owner)
        return False
    if _owner is not owner:
        _clear()
    value = '%d m' % int(distance)
    owner.flashObject.l4mpSetRange(value, 0x6ef53c, 0, 150)
    _label, _owner = value, owner
    return True


def _hook(cls, name, factory):
    old = getattr(cls, name)
    wrapped = factory(old)
    setattr(cls, name, wrapped)
    _hooks.append((cls, name, old, wrapped))


def _distance_hook(original):
    def set_distance(self, distance):
        result = original(self, distance)
        try:
            if _show(self, distance):
                # Preserve the game's distance cache but replace its label.
                self.as_clearDistanceS(True)
        except Exception:
            _clear(self)
            _log.exception('Distance label failed; native label remains available')
        return result
    return set_distance


def _clear_hook(original):
    def clear(self, *args, **kwargs):
        _clear(self)
        return original(self, *args, **kwargs)
    return clear


def _view_hook(original):
    def change(self, *args, **kwargs):
        _clear(self)
        return original(self, *args, **kwargs)
    return change


def _cancel_poll():
    global _timer
    if _timer is not None:
        import BigWorld
        BigWorld.cancelCallback(_timer)
        _timer = None


def _poll():
    global _timer, _poll_error
    import BigWorld
    _timer = None
    panel = _panel
    if panel is None:
        return
    try:
        from gui.battle_control import avatar_getter
        from gui.battle_control.battle_constants import CROSSHAIR_VIEW_ID
        view = panel.getViewID()
        if view in (CROSSHAIR_VIEW_ID.ARCADE, CROSSHAIR_VIEW_ID.SNIPER,
                    CROSSHAIR_VIEW_ID.STRATEGIC):
            target = BigWorld.target()
            # In both artillery cameras use the actual shell impact marker,
            # not a vehicle that the overhead cursor happens to pass over.
            if (view != CROSSHAIR_VIEW_ID.STRATEGIC and target is not None
                    and hasattr(target, 'typeDescriptor')):
                distance = avatar_getter.getDistanceToTarget(target)
            else:
                distance = avatar_getter.getDistanceToGunMarker()
            if _show(panel, distance):
                panel.as_clearDistanceS(True)
        else:
            _clear(panel)
        _poll_error = False
    except Exception:
        _clear(panel)
        if not _poll_error:
            _log.exception('Distance measurement unavailable')
            _poll_error = True
    if _panel is panel:
        _timer = BigWorld.callback(0.2, _poll)


def _populate_hook(original):
    def populate(self, *args, **kwargs):
        global _panel
        result = original(self, *args, **kwargs)
        _cancel_poll()
        _clear()
        _panel = self
        _poll()
        return result
    return populate


def _dispose_hook(original):
    def dispose(self, *args, **kwargs):
        global _panel
        if _panel is self:
            _panel = None
            _cancel_poll()
        _clear(self)
        return original(self, *args, **kwargs)
    return dispose


def init():
    if _hooks:
        return
    from gui.Scaleform.daapi.view.battle.shared.crosshair.container import CrosshairPanelContainer
    _hook(CrosshairPanelContainer, '_populate', _populate_hook)
    _hook(CrosshairPanelContainer, 'setViewID', _view_hook)
    _hook(CrosshairPanelContainer, '_dispose', _dispose_hook)
    _log.info('L4mp Distance 0.1.5 loaded (native range, artillery view enabled)')


def fini():
    global _panel
    _panel = None
    _cancel_poll()
    _clear()
    for cls, name, original, wrapped in reversed(_hooks):
        current = getattr(cls, name)
        if getattr(current, 'im_func', current) is wrapped:
            setattr(cls, name, original)
    del _hooks[:]
