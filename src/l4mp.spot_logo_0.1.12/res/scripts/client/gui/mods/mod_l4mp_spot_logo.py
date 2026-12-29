# -*- coding: utf-8 -*-
# L4mp Spot Logo 0.1.12 - own code. Shows the lamp when the game itself reports
# the sixth sense event. Rules: always the same burn time (_DURATION), works while
# alive, dead and while watching another vehicle; nothing but the game's own event is used.
import BigWorld
import GUI
import logging
import time

_DURATION = 13.0
_TEXTURE = 'gui/maps/icons/l4mp/spot_logo_dark.png'
_log = logging.getLogger(__name__)
_hooks = []
_owner = None
_logo = None
_expiry = None
_shown_at = 0.0


def _note(msg):
    # diagnostic line into python.log (own mod events only)
    try:
        from debug_utils import LOG_NOTE
        LOG_NOTE('[L4mp spot_logo] ' + msg)
    except Exception:
        try:
            _log.info('[L4mp spot_logo] ' + msg)
        except Exception:
            pass


def _viewed_vehicle_id():
    try:
        p = BigWorld.player()
        v = getattr(p, 'getVehicleAttached', None)
        v = v() if v else getattr(p, 'vehicle', None)
        return getattr(v, 'id', None)
    except Exception:
        return None


def _own_alive():
    try:
        p = BigWorld.player()
        return bool(getattr(p, 'isVehicleAlive', True))
    except Exception:
        return True


def _clear(why='clear'):
    global _owner, _logo, _expiry
    if _expiry is not None:
        BigWorld.cancelCallback(_expiry)
        _expiry = None
    logo = _logo
    _owner = _logo = None
    if logo is not None:
        _note('lamp removed (%s) after %.1f s' % (why, time.time() - _shown_at))
        logo.visible = False
        GUI.delRoot(logo)


def _expire():
    global _expiry
    _expiry = None
    _clear('timer')


def init():
    if _hooks:
        return
    from gui.Scaleform.daapi.view.battle.shared.indicators import SixthSenseIndicator
    cls = SixthSenseIndicator
    toggle = cls._sixthSenseToggle
    dispose = cls._dispose

    def toggle_hook(self, visible, force=False):
        if not visible:
            return toggle(self, visible, force)
        _note('sixth sense event: viewed=%s own_alive=%s' % (_viewed_vehicle_id(), _own_alive()))
        try:
            self._sound.play()
        except Exception:
            _log.exception('L4mp spot logo sound failed')
        try:
            self.as_hideS(True)
        except Exception:
            pass
        try:
            global _logo, _owner, _expiry, _shown_at
            _clear('restart')
            logo = GUI.Simple(_TEXTURE)
            logo.materialFX = GUI.Simple.eMaterialFX.BLEND
            logo.widthMode = GUI.Simple.eSizeMode.PIXEL
            logo.heightMode = GUI.Simple.eSizeMode.PIXEL
            logo.size = (128, 128)
            logo.position = (0.0, 0.4, 0.1)
            logo.visible = True
            GUI.addRoot(logo)
            _logo = logo
            _owner = self
            _shown_at = time.time()
            _expiry = BigWorld.callback(_DURATION, _expire)
        except Exception:
            _clear('error')
            _log.exception('L4mp spot logo could not be displayed')

    def dispose_hook(self):
        try:
            if _owner is self:
                _clear('battle end')
        finally:
            return dispose(self)

    for name, orig, repl in (('_sixthSenseToggle', toggle, toggle_hook), ('_dispose', dispose, dispose_hook)):
        _hooks.append((cls, name, getattr(orig, 'im_func', orig), repl))
        setattr(cls, name, repl)
    _note('hooks installed (0.1.12)')


def fini():
    _clear('fini')
    for cls, name, orig, repl in _hooks:
        cur = getattr(cls, name)
        if getattr(cur, 'im_func', cur) is repl:
            setattr(cls, name, orig)
    del _hooks[:]
