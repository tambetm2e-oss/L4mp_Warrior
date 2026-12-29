# -*- coding: utf-8 -*-
"""Observe native penetration checks; no extra tracing, no input automation.
0.1.3: the crosshair label can also show the penetration of the loaded shell: "armour/penetration"."""
import json
import logging
import os

from l4mp_armor_model import evaluate, text, colour

_log = logging.getLogger('L4mp.Armor')
_hooks = []
_capture = []
_owner = None
_target = None
_last = None
_updated = -1.0
_failed = False
_config = dict(enabled=True, effective=True, pen=True, x=65, y=34)
_core = None


def _clear(owner=None):
    global _owner, _target, _last, _updated
    if owner is not None and owner is not _owner:
        return
    if _owner is not None:
        try:
            _owner.flashObject.l4mpSetArmor('', 0xFFFFFF, _config['x'], _config['y'])
        except Exception:
            pass
    _owner = _target = _last = None
    _updated = -1.0


def _show(owner, value, colour):
    global _owner, _last
    if _owner is not owner:
        _clear()
    if _owner is owner and _last == (value, colour):
        return
    rgb = (colour[0] << 16) | (colour[1] << 8) | colour[2]
    owner.flashObject.l4mpSetArmor(value, rgb, _config['x'], _config['y'])
    _owner = owner
    _last = (value, colour)


def _shell_power(plugin, marker, player):
    """The loaded shell and its penetration at the current aim distance (average, no randomisation)."""
    from AvatarInputHandler.gun_marker_ctrl import computePiercingPowerAtDist
    descriptor = player.getVehicleDescriptor()
    slot = descriptor.gunInstallations[marker.gunInstallationIndex]
    shot = descriptor.shot if slot.isMainInstallation() else slot.gun.shots[0]
    distance = (marker.position - player.getOwnVehiclePosition()).length
    multiplier = getattr(plugin, '_ShotResultIndicatorPlugin__piercingMultiplier', 1.0)
    power = computePiercingPowerAtDist(shot.piercingPower, distance, shot.maxDistance, multiplier)
    return shot, power


def _update(plugin, marker_type, marker, captured):
    import BigWorld
    from aih_constants import GUN_MARKER_TYPE, SHOT_RESULT
    from gui.battle_control.battle_constants import CROSSHAIR_VIEW_ID
    from gui.battle_control import avatar_getter
    global _target, _updated
    owner = plugin._parentObj
    if owner.getViewID() not in (CROSSHAIR_VIEW_ID.ARCADE, CROSSHAIR_VIEW_ID.SNIPER):
        _clear(owner)
        return
    primary = GUN_MARKER_TYPE.SERVER if _core.getSetting('useServerAim') else GUN_MARKER_TYPE.CLIENT
    if marker_type != primary:
        return
    collision = getattr(marker, 'collData', None)
    entity = getattr(collision, 'entity', None)
    if (entity is None or not hasattr(entity, 'typeDescriptor') or getattr(entity, 'health', 0) <= 0
            or entity.publicInfo['team'] == avatar_getter.getPlayerTeam()):
        _clear(owner)
        return
    if _target is not entity:
        _clear(owner)
        _target = entity
    now = BigWorld.time()
    if now >= _updated and now - _updated < 0.2:
        return
    assessment = None
    pen = None
    details = captured.get('details')
    player = BigWorld.player()
    shot = None
    power = None
    if (_config['effective'] and details is not None) or _config['pen']:
        try:
            shot, power = _shell_power(plugin, marker, player)
        except Exception:
            shot = None
            power = None
    if _config['effective'] and details is not None and captured.get('entity') is entity and shot is not None:
        from AvatarInputHandler.gun_marker_ctrl import _CrosshairShotResults
        from constants import SHELL_TYPES, SHELL_MECHANICS_TYPE
        from items.components.component_constants import (MODERN_HE_PIERCING_POWER_REDUCTION_FACTOR_FOR_SHIELDS,
                                                          MODERN_HE_DAMAGE_ABSORPTION_FACTOR)
        shell = shot.shell
        modern_he = shell.kind == SHELL_TYPES.HIGH_EXPLOSIVE and shell.type.mechanics == SHELL_MECHANICS_TYPE.MODERN
        assessment = evaluate(details, shell, power, _CrosshairShotResults._computePenetrationArmor,
                              _CrosshairShotResults._shouldRicochet, modern_he=modern_he,
                              shield_factor=MODERN_HE_PIERCING_POWER_REDUCTION_FACTOR_FOR_SHIELDS,
                              absorption_factor=MODERN_HE_DAMAGE_ABSORPTION_FACTOR)
    if _config['pen'] and power is not None and power > 0:
        pen = int(power + 0.5)
    value = text(getattr(collision, 'armor', None), assessment)
    if value is None:
        _clear(owner)
        return
    if pen is not None:
        value = '%s/%d' % (value, pen)
    if assessment:
        tint = colour(assessment.get('chance'), assessment.get('ricochet', False))
    else:
        tint = colour(None)
    _show(owner, value, tint)
    _target = entity
    _updated = now


def _event_hook(original):
    def event(self, marker_type, marker, support):
        captured = {}
        _capture.append(captured)
        try:
            result = original(self, marker_type, marker, support)
        finally:
            _capture.pop()
        try:
            _update(self, marker_type, marker, captured)
        except Exception:
            global _failed
            _clear(getattr(self, '_parentObj', None))
            if not _failed:
                _log.exception('Own armor label unavailable; native crosshair unchanged')
                _failed = True
        return result
    return event


def _view_hook(original):
    def view(self, *args, **kwargs):
        _clear(self)
        return original(self, *args, **kwargs)
    return view


def _hook(cls, name, factory):
    old = getattr(cls, name)
    wrapped = factory(old)
    setattr(cls, name, wrapped)
    _hooks.append((cls, name, old, old, wrapped, False))


def init():
    global _core
    if _hooks:
        return
    path = os.path.join('mods', 'configs', 'l4mp', 'armor.json')
    try:
        with open(path, 'rb') as stream:
            raw = json.load(stream)
        if isinstance(raw, dict):
            for key in ('enabled', 'effective', 'pen'):
                if isinstance(raw.get(key), bool):
                    _config[key] = raw[key]
            for key in ('x', 'y'):
                if isinstance(raw.get(key), (int, long)) and -600 <= raw[key] <= 600:
                    _config[key] = raw[key]
    except (IOError, ValueError):
        pass
    if not _config['enabled']:
        return
    from helpers import dependency
    from skeletons.account_helpers.settings_core import ISettingsCore
    _core = dependency.instance(ISettingsCore)
    from AvatarInputHandler.gun_marker_ctrl import _CrosshairShotResults
    from gui.Scaleform.daapi.view.battle.shared.crosshair.plugins import ShotResultIndicatorPlugin
    from gui.Scaleform.daapi.view.battle.shared.crosshair.container import CrosshairPanelContainer
    cls = _CrosshairShotResults
    name = '_getAllCollisionDetails'
    descriptor = cls.__dict__[name]
    original = getattr(cls, name)

    def observe(cls, point, direction, entity):
        result = original(point, direction, entity)
        if _capture and isinstance(result, (tuple, list)):
            _capture[-1].update(details=result, entity=entity)
        return result

    setattr(cls, name, classmethod(observe))
    _hooks.append((cls, name, descriptor, original, observe, True))
    _hook(ShotResultIndicatorPlugin, '_ShotResultIndicatorPlugin__onGunMarkerStateChanged', _event_hook)
    _hook(CrosshairPanelContainer, 'setViewID', _view_hook)
    _hook(CrosshairPanelContainer, '_dispose', _view_hook)
    _log.info('L4mp Armor 0.1.3 loaded (native hit data; no extra collision queries)')


def fini():
    global _core, _failed
    _clear()
    for cls, name, descriptor, old, wrapped, is_classmethod in reversed(_hooks):
        current = getattr(cls, name)
        if getattr(current, 'im_func', current) is wrapped:
            setattr(cls, name, descriptor)
    del _hooks[:]
    del _capture[:]
    _core = None
    _failed = False
