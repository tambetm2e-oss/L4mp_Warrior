# -*- coding: utf-8 -*-
"""Range-only updates; native vehicle marker owns text positioning/rendering."""
import logging
_log = logging.getLogger('L4mp.OverheadDistance')
_hooks = []
_plugins = set()
_values = {}
_timer = None
_failed = False
_METHOD = 'l4mpSetDistance'


def _cancel():
    global _timer
    if _timer is not None:
        import BigWorld
        BigWorld.cancelCallback(_timer)
        _timer = None


def _erase(key):
    old = _values.pop(key, None)
    if old is None:
        return
    plugin, vehicle_id = key
    marker = plugin._markers.get(vehicle_id)
    if marker is not None and marker.getMarkerID() == old[0]:
        plugin._invokeMarker(old[0], _METHOD, '')


def _tick():
    global _timer, _failed
    _timer = None
    live = set()
    try:
        from gui.battle_control import avatar_getter
        for plugin in list(_plugins):
            for vehicle_id, marker in list(plugin._markers.items()):
                if not marker.isActive() or not marker.isAlive():
                    continue
                entity = marker.getVehicleEntity()
                if entity is None:
                    continue
                distance = avatar_getter.getDistanceToTarget(entity)
                if not 0 < distance < 10000:
                    continue
                key = (plugin, vehicle_id)
                value = (marker.getMarkerID(), int(distance))
                live.add(key)
                if _values.get(key) != value:
                    plugin._invokeMarker(value[0], _METHOD, '%d m' % value[1])
                    _values[key] = value
        _failed = False
    except Exception:
        if not _failed:
            _log.exception('Native distance update failed')
        _failed = True
    for key in list(_values):
        if key not in live:
            try:
                _erase(key)
            except Exception:
                _values.pop(key, None)
    if _plugins:
        import BigWorld
        _timer = BigWorld.callback(0.25, _tick)


def _start_hook(original):
    def start(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        _plugins.add(self)
        _log.info('Native marker range updates started')
        if _timer is None:
            _tick()
        return result
    return start


def _stop_hook(original):
    def stop(self, *args, **kwargs):
        _plugins.discard(self)
        for key in list(_values):
            if key[0] is self:
                try:
                    _erase(key)
                except Exception:
                    _values.pop(key, None)
        if not _plugins:
            _cancel()
        return original(self, *args, **kwargs)
    return stop


def init():
    if _hooks:
        return
    from gui.Scaleform.daapi.view.battle.shared.markers2d.vehicle_plugins import VehicleMarkerPlugin
    for name, factory in [('start', _start_hook), ('stop', _stop_hook)]:
        original = getattr(VehicleMarkerPlugin, name)
        wrapped = factory(original)
        setattr(VehicleMarkerPlugin, name, wrapped)
        _hooks.append((VehicleMarkerPlugin, name, original, wrapped))
    _log.info('L4mp Overhead Distance 0.3.0 loaded (native text field)')


def fini():
    _plugins.clear()
    _cancel()
    for key in list(_values):
        try:
            _erase(key)
        except Exception:
            _values.pop(key, None)
    for cls, name, original, wrapped in reversed(_hooks):
        current = getattr(cls, name)
        if getattr(current, 'im_func', current) is wrapped:
            setattr(cls, name, original)
    del _hooks[:]
