# -*- coding: utf-8 -*-
"""L4mp garage clock: operating-system local time, no fixed timezone."""
import logging
import time
import BigWorld
import GUI

_loader = None
_text = None
_weight = None
_weight2 = None
_timer = None
_attached = False
_log = logging.getLogger('L4mp.Clock')


def _hide():
    global _attached
    if _attached:
        GUI.delRoot(_text)
        GUI.delRoot(_weight)
        GUI.delRoot(_weight2)
        _attached = False


def _garage():
    from skeletons.gui.app_loader import GuiGlobalSpaceID
    if _loader is None or _loader.getSpaceID() != GuiGlobalSpaceID.LOBBY:
        return False
    from gui.Scaleform.lobby_entry import getLobbyStateMachine
    machine = getLobbyStateMachine()
    state = machine.visibleState if machine is not None else None
    if state is None:
        return False
    state_id = str(state.getStateID()).lower()
    return (state_id.endswith('/hangar/{root}') or state_id == 'hangar' or
            'HangarState' in type(state).__name__)


def _update():
    global _timer, _text, _weight, _weight2, _attached
    _timer = None
    try:
        if _garage():
            if _text is None:
                _text = GUI.Text('')
                _text.font = 'system_large.font'
                _text.horizontalAnchor = GUI.Simple.eHAnchor.RIGHT
                _text.verticalAnchor = GUI.Simple.eVAnchor.TOP
                _text.colour = (235, 244, 255, 255)
                # Three adjacent strokes give a modest bold weight.
                _weight = GUI.Text('')
                _weight.font = _text.font
                _weight.horizontalAnchor = GUI.Simple.eHAnchor.RIGHT
                _weight.verticalAnchor = GUI.Simple.eVAnchor.TOP
                _weight.colour = _text.colour
                _weight2 = GUI.Text('')
                _weight2.font = _text.font
                _weight2.horizontalAnchor = GUI.Simple.eHAnchor.RIGHT
                _weight2.verticalAnchor = GUI.Simple.eVAnchor.TOP
                _weight2.colour = _text.colour
            label = time.strftime('%H:%M', time.localtime())
            for component in (_text, _weight, _weight2):
                component.text = label
                component.widthMode = GUI.Simple.eSizeMode.PIXEL
                component.heightMode = GUI.Simple.eSizeMode.PIXEL
                component.explicitSize = True
                # Never multiply the previous frame's GUI dimensions.
                component.size = (100, 26)
            width, height = GUI.screenResolution()[:2]
            scale = max(0.75, height / 1080.0)
            _text.position = (1.0 - 2.0 * 30 * scale / width,
                              1.0 - 2.0 * 72 * scale / height, 0.1)
            _weight.position = (_text.position[0] + 2.0 / width,
                                _text.position[1], 0.1)
            _weight2.position = (_text.position[0] + 4.0 / width,
                                 _text.position[1], 0.1)
            if not _attached:
                GUI.addRoot(_text)
                GUI.addRoot(_weight)
                GUI.addRoot(_weight2)
                _attached = True
        else:
            _hide()
    except Exception:
        _hide()
        _log.exception('Clock update failed')
    if _loader is not None:
        _timer = BigWorld.callback(1.0, _update)


def _space_changed(*args):
    global _timer
    _hide()
    if _timer is not None:
        BigWorld.cancelCallback(_timer)
        _timer = None
    _update()


def init():
    global _loader
    if _loader is not None:
        return
    from helpers import dependency
    from skeletons.gui.app_loader import IAppLoader
    _loader = dependency.instance(IAppLoader)
    _loader.onGUISpaceEntered += _space_changed
    _loader.onGUISpaceLeft += _space_changed
    _update()


def fini():
    global _loader, _timer, _text, _weight, _weight2
    if _loader is not None:
        _loader.onGUISpaceEntered -= _space_changed
        _loader.onGUISpaceLeft -= _space_changed
        _loader = None
    if _timer is not None:
        BigWorld.cancelCallback(_timer)
        _timer = None
    _hide()
    _text = None
    _weight = None
    _weight2 = None
