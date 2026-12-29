"""Keep the native members window open and remember where it was placed."""
import errno
import json
import logging
import os

import BigWorld
import GUI
from Account import PlayerAccount
from gui.game_control.platoon_controller import PlatoonController
from gui.impl.lobby.page.platoon_presenter import PlatoonPresenter
from gui.impl.lobby.platoon.platoon_config import EPlatoonLayout
from gui.impl.lobby.platoon.view.platoon_members_view import MembersWindow
from gui.impl.gen.view_models.views.lobby.platoon.chat_model import ChatModel
from gui.lobby_state_machine.lobby_state_machine import LobbyStateMachine
from helpers import dependency
from skeletons.gui.app_loader import GuiGlobalSpaceID, IAppLoader
from skeletons.gui.game_control import IPlatoonController


_log = logging.getLogger('L4mp.PlatoonPin')
_patches = []
_machine = None
_pending = None
_position_file = os.path.join(os.getcwdu(), 'mods', 'configs', 'l4mp', 'platoon_position.json')
_positions = {}
_position_save = None
_position_dirty = False


def _read_positions():
    for path in (_position_file, _position_file + '.bak'):
        try:
            with open(path, 'r') as stream:
                data = json.load(stream)
            if isinstance(data, dict):
                return {screen: tuple(position) for screen, position in data.iteritems()
                        if _valid_position(position)}
        except IOError as error:
            if error.errno != errno.ENOENT:
                _log.warning('Could not read the platoon window position: %s', error)
        except ValueError:
            _log.warning('Invalid platoon window position file')
    return {}


def _valid_position(position):
    return (isinstance(position, (list, tuple)) and len(position) == 2 and
            all(type(value) in (int, float) and -32768 <= value <= 32768
                for value in position))


def _save_positions():
    global _position_save, _position_dirty
    _position_save = None
    if not _position_dirty:
        return
    temporary = _position_file + '.tmp'
    backup = _position_file + '.bak'
    try:
        folder = os.path.dirname(_position_file)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with open(temporary, 'w') as stream:
            json.dump(_positions, stream, sort_keys=True)
        # Windows rename needs an empty destination. Retain the last position
        # so the next load can recover if the second rename is interrupted.
        if os.path.isfile(_position_file):
            if os.path.isfile(backup):
                os.remove(backup)
            os.rename(_position_file, backup)
        os.rename(temporary, _position_file)
        _position_dirty = False
    except (IOError, OSError):
        _log.exception('Could not save the platoon window position')


def _record_position(window_id, x, y):
    global _position_save, _position_dirty
    screen = '%dx%d' % tuple(GUI.screenResolution())
    position = (x, y)
    if _patches and _valid_position(position) and _positions.get(screen) != position:
        _positions[screen] = position
        _position_dirty = True
        if _position_save is not None:
            BigWorld.cancelCallback(_position_save)
        _position_save = BigWorld.callback(0.35, _save_positions)


def _restore_position(original):
    def wrapped(window):
        screen = '%dx%d' % tuple(GUI.screenResolution())
        position = _positions.get(screen)
        watch = getattr(window, '_l4mpWatchingPosition', False)
        if watch:
            window.onPositionChanged -= _record_position
        try:
            if position is not None and window.move(*position) is not False:
                return True
            return original(window)
        finally:
            window.onPositionChanged += _record_position
            window._l4mpWatchingPosition = True
    return wrapped


def _in_main_garage():
    if _machine is None or not isinstance(BigWorld.player(), PlayerAccount):
        return False
    if dependency.instance(IAppLoader).getSpaceID() != GuiGlobalSpaceID.LOBBY:
        return False
    state = _machine.visibleState
    return state is not None and str(state.getStateID()).endswith('/hangar/{root}')


def _keep_open():
    global _pending
    _pending = None
    if not _patches:
        return
    try:
        if not _in_main_garage():
            return
        controller = dependency.instance(IPlatoonController)
        if (controller.isInPlatoon() and not controller.isInQueue() and
                not controller.isInSearch() and not controller.isAnyPlatoonUIShown()):
            controller._PlatoonController__showWindow(EPlatoonLayout.MEMBER)
    except (AttributeError, RuntimeError):
        _log.exception('Could not restore the platoon members window')


def _schedule():
    global _pending
    if _patches and _pending is None:
        _pending = BigWorld.callback(0.1, _keep_open)


def _after_route(original):
    def wrapped(machine, *args, **kwargs):
        global _machine
        result = original(machine, *args, **kwargs)
        _machine = machine
        _schedule()
        return result
    return wrapped


def _after_update(original):
    def wrapped(presenter, *args, **kwargs):
        result = original(presenter, *args, **kwargs)
        _schedule()
        return result
    return wrapped


def _after_hide(original):
    def wrapped(controller, hideOnly=False):
        result = original(controller, hideOnly)
        _schedule()
        return result
    return wrapped


def _compact_member_window(original):
    def wrapped(model, *args, **kwargs):
        result = original(model, *args, **kwargs)
        try:
            from openwg_gameface import gf_mod_inject
            gf_mod_inject(model, 'l4mp_compact_platoon', styles=[
                'coui://gui/gameface/mods/l4mp/platoon/compact.css'], modules=['coui://gui/gameface/mods/l4mp/platoon/card.js'])
        except (ImportError, AttributeError, RuntimeError):
            _log.exception('Could not apply the compact platoon layout')
        return result
    return wrapped


def init():
    global _positions
    if _patches:
        return
    _positions = _read_positions()
    hooks = (
        (LobbyStateMachine, '_LobbyStateMachine__updateVisibleRoute', _after_route),
        (PlatoonPresenter, '_onUpdatePlatoon', _after_update),
        (PlatoonController, 'destroyUI', _after_hide),
        (ChatModel, '_initialize', _compact_member_window),
        (MembersWindow, 'center', _restore_position),
    )
    for owner, name, wrap in hooks:
        original = getattr(owner, name).im_func
        had_own_method = name in owner.__dict__
        replacement = wrap(original)
        setattr(owner, name, replacement)
        _patches.append((owner, name, original, replacement, had_own_method))
    _log.info('Platoon Card 0.2.5 active for the main garage')


def fini():
    global _pending, _machine, _position_save
    if _pending is not None:
        BigWorld.cancelCallback(_pending)
        _pending = None
    if _position_save is not None:
        BigWorld.cancelCallback(_position_save)
    _save_positions()
    while _patches:
        owner, name, original, replacement, had_own_method = _patches.pop()
        current = getattr(owner, name)
        if getattr(current, 'im_func', current) is replacement:
            if had_own_method:
                setattr(owner, name, original)
            else:
                delattr(owner, name)
    _machine = None



