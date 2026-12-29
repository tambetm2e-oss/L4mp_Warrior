# -*- coding: utf-8 -*-
"""Own current-only HP bars; native Flash renderers own layout and visibility."""
import logging
from l4mp_health_state import HealthState
_log = logging.getLogger('L4mp.HP')
_hooks = []
_states = {}
_timers = {}
_failed = set()
_missing = {}
_render_status = {}
ALLY = 0x3c8035
ENEMY = 0xf02d35


def _side(dp, info):
    if info.isObserver():
        return None
    if dp.isPlayerObserver():
        from gui.battle_control import avatar_getter
        return avatar_getter.getPlayerTeam() == info.team
    return dp.isAllyTeam(info.team)


def _send(panel, vehicle_id, initial_health=None):
    state = _states.get(panel)
    if state is None or panel in _failed or not panel._isDAAPIInited():
        return
    try:
        dp = panel.sessionProvider.getArenaDP()
        info = dp.getVehicleInfo(vehicle_id)
        ally = _side(dp, info)
        if ally is None:
            return
        data = state.display(vehicle_id, ally)
        if not data['known'] and initial_health:
            data = {'text': str(initial_health), 'ratio': 1.0, 'known': True}
        ratio = data['ratio']
        colour = (ALLY if ally else ENEMY) if data['known'] else 0x888888
        player = getattr(info, 'player', None)
        name = getattr(player, 'name', '') or ''
        status = panel.flashObject.l4mpSetHP(bool(ally), str(vehicle_id), name, data['text'],
                                            ratio if ratio is not None else 0.0, colour)
        statuses = _render_status.setdefault(panel, {})
        current = status, data['known']
        if statuses.get(vehicle_id) != current:
            statuses[vehicle_id] = current
            _log.info('HP renderer: vehicle=%s side=%s health=%s result=%s',
                      vehicle_id, 'ally' if ally else 'enemy', data['text'], status)
    except Exception:
        _failed.add(panel)
        _log.exception('HP native bridge unavailable; stopped custom updates for this panel')


def _refresh(panel):
    state = _states.get(panel)
    if state is None or panel in _failed:
        return
    try:
        import BigWorld
        from constants import ARENA_PERIOD
        controller = panel.sessionProvider.dynamic.battleField
        if controller is not None:
            allies, enemies = controller.getAliveVehicles()
            for collection in (allies, enemies):
                for vehicle_id, health in collection.items():
                    state.update(vehicle_id, health[0], health[1])
        arena = getattr(BigWorld.player(), 'arena', None)
        prebattle = getattr(arena, 'period', None) == ARENA_PERIOD.PREBATTLE
        missing = set()
        for info in panel.sessionProvider.getArenaDP().getVehiclesInfoIterator():
            if info.isObserver():
                continue
            vehicle_id = info.vehicleID
            if not info.isAlive():
                state.update(vehicle_id, 0, destroyed=True)
            initial = None
            if not state.display(vehicle_id, False)['known']:
                if prebattle and info.isAlive():
                    initial = getattr(getattr(info, 'vehicleType', None), 'maxHealth', None)
                if not initial:
                    missing.add(vehicle_id)
            _send(panel, vehicle_id, initial if isinstance(initial, (int, long)) and initial > 0 else None)
        if missing != _missing.get(panel, set()):
            _missing[panel] = missing
            _log.info('HP rows awaiting native health: %s', sorted(missing))
    except Exception:
        _log.exception('HP initial client-state refresh failed')


def _later(panel, delay):
    import BigWorld
    holder = []
    def run():
        timers = _timers.get(panel)
        if timers is None:
            return
        if holder[0] in timers:
            timers.remove(holder[0])
        _refresh(panel)
    holder.append(BigWorld.callback(delay, run))
    _timers.setdefault(panel, []).append(holder[0])


def _clear(panel):
    import BigWorld
    for token in _timers.pop(panel, []):
        BigWorld.cancelCallback(token)
    _states.pop(panel, None)
    _missing.pop(panel, None)
    _render_status.pop(panel, None)
    _failed.discard(panel)


def _populate(original):
    def wrapped(self, *args, **kwargs):
        _clear(self)
        _states[self] = HealthState()
        result = original(self, *args, **kwargs)
        _refresh(self)
        for delay in (0.25, 1.0, 3.0, 6.0, 12.0, 22.0, 40.0):
            _later(self, delay)
        _log.info('L4mp own HP renderer connected')
        return result
    return wrapped


def _dispose(original):
    def wrapped(self, *args, **kwargs):
        _clear(self)
        return original(self, *args, **kwargs)
    return wrapped


def _health(original):
    def wrapped(self, vehicleID, newHealth, maxHealth):
        result = original(self, vehicleID, newHealth, maxHealth)
        state = _states.get(self)
        if state is not None and state.update(vehicleID, newHealth, maxHealth):
            _send(self, vehicleID)
        return result
    return wrapped


def _dead(original):
    def wrapped(self, aliveAllies, deadAllies, aliveEnemies, deadEnemies):
        result = original(self, aliveAllies, deadAllies, aliveEnemies, deadEnemies)
        state = _states.get(self)
        if state is not None:
            for vehicle_id in set(deadAllies) | set(deadEnemies):
                state.update(vehicle_id, 0, destroyed=True)
                _send(self, vehicle_id)
        return result
    return wrapped


def _mode(original):
    def wrapped(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        if self in _states:
            _later(self, 0.1)
        return result
    return wrapped


def init():
    if _hooks:
        return
    from gui.Scaleform.daapi.view.battle.classic.players_panel import PlayersPanel
    for name, factory in [('_populate', _populate), ('_dispose', _dispose),
                          ('updateVehicleHealth', _health), ('updateDeadVehicles', _dead),
                          ('as_setPanelModeS', _mode)]:
        original = getattr(PlayersPanel, name)
        wrapped = factory(original)
        setattr(PlayersPanel, name, wrapped)
        _hooks.append((PlayersPanel, name, original, wrapped))
    _log.info('L4mp HP 0.1.11 loaded (row placeholders and renderer diagnostics)')


def fini():
    for panel in list(_states):
        _clear(panel)
    for cls, name, original, wrapped in reversed(_hooks):
        current = getattr(cls, name)
        if getattr(current, 'im_func', current) is wrapped:
            setattr(cls, name, original)
    del _hooks[:]


