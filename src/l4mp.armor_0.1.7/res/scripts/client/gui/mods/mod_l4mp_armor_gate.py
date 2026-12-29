# -*- coding: utf-8 -*-
"""L4mp Armor gate 0.1.7 (auto-aim fix): own watcher. Clears the armour label whenever the label is visible but the
reticle is not on the enemy the label belongs to (arcade and sniper), without relying on _show being patched."""
import logging
import sys

_log = logging.getLogger('L4mp.Armor')
_STALE = 0.5
_PERIOD = 0.15
_HOLD = 0.6
_state = {'timer': None, 'miss': {}, 'vis': {}, 'err': False, 'owners': [], 'last_owner': None, 'sweep': 0.0, 'dbg': 0.0, 'dbgn': 0, 'on_enemy': 0.0, 'mem': None, 'held': False, 'held_logged': 0}


def _armor_modules():
    out = []
    for name, mod in list(sys.modules.items()):
        if mod is None or not name.endswith('mod_l4mp_armor'):
            continue
        if hasattr(mod, '_clear') and hasattr(mod, '_owner'):
            out.append((name, mod))
    return out


def _remember(owner):
    lst = _state['owners']
    for o in lst:
        if o is owner:
            return
    lst.append(owner)
    del lst[:-4]
    try:
        vid = owner.getViewID()
    except Exception:
        vid = '?'


def _sweep(m, why):
    # Send an empty label to every crosshair panel that ever showed one. Harmless if already empty.
    cfg = getattr(m, '_config', {}) or {}
    for o in list(_state['owners']):
        try:
            o.flashObject.l4mpSetArmor('', 16777215, cfg.get('x', 65), cfg.get('y', 34))
        except Exception:
            pass


def _flash_clear(m, owner):
    # The module's own _clear() swallows flash errors and forgets the label anyway; do it here
    # visibly so a failed clear shows up in the log.
    try:
        cfg = getattr(m, '_config', {}) or {}
        owner.flashObject.l4mpSetArmor('', 16777215, cfg.get('x', 65), cfg.get('y', 34))
    except Exception:
        _log.exception('Armor gate: flash clear failed')


def _check(BigWorld, name, m):
    owner = getattr(m, '_owner', None)
    key = name
    if owner is not None and owner is not _state['last_owner']:
        _remember(owner)
    if owner is None:
        _state['miss'][key] = 0
        mem = _state['mem']
        if mem is not None:
            m_owner, m_last, m_ts, m_entity = mem
            alive_m = m_entity is not None and getattr(m_entity, 'health', 0) > 0
            if alive_m and BigWorld.time() - m_ts < _HOLD:
                # The module dropped the label for a moment (auto-aim flickers between 'enemy' and
                # 'no enemy'). Keep showing it until the hold time is over.
                if not _state['held']:
                    _state['held'] = True
                    try:
                        value, colour = m_last
                        rgb = (colour[0] << 16) | (colour[1] << 8) | colour[2]
                        cfg = getattr(m, '_config', {}) or {}
                        m_owner.flashObject.l4mpSetArmor(value, rgb, cfg.get('x', 65), cfg.get('y', 34))
                        if _state['held_logged'] < 20:
                            _state['held_logged'] += 1
                            _log.info('Armor label held: %s', value)
                    except Exception:
                        _log.exception('Armor gate: hold failed')
                return
            _state['mem'] = None
        _state['held'] = False
        if _state['vis'].get(key) or _state['last_owner'] is not None:
            _log.info('Armor label hidden by module: %.2f s after the reticle was last on the enemy',
                      BigWorld.time() - _state['on_enemy'])
            _sweep(m, 'owner_none')
        _state['vis'][key] = False
        now = BigWorld.time()
        if now - _state['sweep'] > 0.5:
            _state['sweep'] = now
            _sweep(m, 'periodic')
        _state['last_owner'] = None
        return
    _state['last_owner'] = owner
    if not _state['vis'].get(key):
        _state['vis'][key] = True
        _state['miss'][key] = 0
        _state['dbgn'] = 0
        _state['dbg'] = 0.0
    entity = getattr(m, '_target', None)
    current = BigWorld.target()
    alive = entity is not None and getattr(entity, 'health', 0) > 0
    upd = getattr(m, '_updated', -1.0)
    age = (BigWorld.time() - upd) if upd >= 0 else -1.0
    stale = upd >= 0 and age > _STALE
    now = BigWorld.time()
    # The game's own shot-result events (fresh _updated) are the proof that an enemy is under the
    # gun marker. BigWorld.target() is only the camera ray and is None while auto-aim is on, so it
    # must not veto a fresh label.
    if entity is not None and alive and not stale:
        _state['on_enemy'] = now
        _state['miss'][key] = 0
        _state['held'] = False
        last = getattr(m, '_last', None)
        if last is not None:
            _state['mem'] = (owner, last, now, entity)
        return
    _state['miss'][key] = _state['miss'].get(key, 0) + 1
    if _state['miss'][key] >= 2:
        if entity is None:
            reason = 'no_target'
        elif stale:
            reason = 'stale'
        else:
            reason = 'dead'
        _log.info('Armor label cleared: reason=%s target_is_entity=%s alive=%s age=%.2f off_enemy=%.2f s',
                  reason, current is entity, alive, age, now - _state['on_enemy'])
        _state['mem'] = None
        _state['held'] = False
        _flash_clear(m, owner)
        m._clear()
        _sweep(m, 'cleared')
        _state['miss'][key] = 0
        _state['vis'][key] = False




def _wrap_update(m):
    # Auto-aim: accept the game's own enemy hit on the other marker type.
    if getattr(m, '_l4mp_upd_wrapped', False):
        return
    original = m._update

    def update(plugin, marker_type, marker, captured):
        try:
            import BigWorld
            from aih_constants import GUN_MARKER_TYPE
            now = BigWorld.time()
            player = BigWorld.player()
            lock = getattr(getattr(player, 'autoAimVehicle', None), 'id', None)
            # Auto-aim switches the gun rotator to server mode, so the game may send the hit data on the
            # other marker type than the one the module listens to. Accept an enemy hit from either
            # marker while auto-aim holds an enemy; the data is still the game's own result for the marker.
            if lock is not None:
                try:
                    primary = GUN_MARKER_TYPE.SERVER if m._core.getSetting('useServerAim') else GUN_MARKER_TYPE.CLIENT
                except Exception:
                    primary = marker_type
                if marker_type != primary:
                    coll = getattr(marker, 'collData', None)
                    ent = getattr(coll, 'entity', None)
                    if ent is not None and getattr(ent, 'health', 0) > 0:
                        marker_type = primary
        except Exception:
            pass
        return original(plugin, marker_type, marker, captured)

    m._update = update
    m._l4mp_upd_wrapped = True


def _watch():
    _state['timer'] = None
    try:
        import BigWorld
        for name, m in _armor_modules():
            try:
                _check(BigWorld, name, m)
            except Exception:
                if not _state['err']:
                    _state['err'] = True
                    _log.exception('Armor gate: check failed')
        _state['timer'] = BigWorld.callback(_PERIOD, _watch)
    except Exception:
        _log.exception('Armor gate: watcher stopped')


def init():
    try:
        import BigWorld
        mods = _armor_modules()
        if not mods:
            try:
                import gui.mods.mod_l4mp_armor  # noqa
            except Exception:
                _log.exception('Armor gate: module not found')
                return
            mods = _armor_modules()
        for _n, _m in mods:
            try:
                _wrap_update(_m)
            except Exception:
                _log.exception('Armor gate: update wrap failed')
        _log.info('L4mp Armor 0.1.7: watcher started; armor modules: %s',
                  ', '.join('%s#%d' % (n, id(m)) for n, m in mods) or 'none')
        if _state['timer'] is None:
            _state['timer'] = BigWorld.callback(_PERIOD, _watch)
    except Exception:
        _log.exception('Armor gate: init failed')


def fini():
    try:
        import BigWorld
        if _state['timer'] is not None:
            BigWorld.cancelCallback(_state['timer'])
            _state['timer'] = None
        del _state['owners'][:]
        _state['mem'] = None
        _state['last_owner'] = None
    except Exception:
        pass
