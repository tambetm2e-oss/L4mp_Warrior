# -*- coding: utf-8 -*-
"""L4mp Battle Hits extras (own code): game-localised tank names and per-hit shell data.

Runs inside the WoT client (Python 2.7). It only reads the game's own vehicle
data and wraps two functions of l4mp_hits_review_data; it does not write anything.
"""
import base64
import logging
import math

_log = logging.getLogger('L4mp.HitsViewer')

# shell_type index used by the recorder -> game shell kinds
_KINDS = {
    0: ('HOLLOW_CHARGE',),
    1: ('HIGH_EXPLOSIVE',),
    2: ('ARMOR_PIERCING',),
    3: ('ARMOR_PIERCING_HE',),
    4: ('ARMOR_PIERCING_CR',),
}
# recorded shell speed = game speed * this factor (measured: 1336.77 / 1480 and 808.4 / 895)
_SPEED_FACTOR = 0.9032
# measured ratios 0.903 (Object 590) and 0.874 (Saryuda): accept this band, pick the closest
_SPEED_RATIO_MIN = 0.70
_SPEED_RATIO_MAX = 1.05

_names = {}
_vehicles_cache = {}
_notes = [0]


def _note(text):
    if _notes[0] < 60:
        _notes[0] += 1
        _log.info('Hits extras: %s', text)


def _vehicle_type(tank_type):
    from items import vehicles
    nation_id, inner_id = vehicles.g_list.getIDsByName(tank_type)
    return vehicles.getVehicleType(1 | (nation_id << 4) | (inner_id << 8))


def localized_name(tank_type):
    """Name exactly as the game shows it (e.g. 'Object 590'), or None."""
    if not tank_type or ':' not in str(tank_type):
        return None
    key = str(tank_type)
    if key in _names:
        return _names[key]
    name = None
    try:
        vtype = _vehicle_type(key)
        name = getattr(vtype, 'userString', None) or getattr(vtype, 'shortUserString', None)
        if name:
            if not isinstance(name, str):
                name = name.encode('utf-8')
            name = name.replace('\x00', '')[:120]
    except Exception:
        name = None
    _names[key] = name
    return name


def _all_shots(tank_type):
    """(gun, shot) for every gun the vehicle can carry."""
    key = str(tank_type)
    if key in _vehicles_cache:
        return _vehicles_cache[key]
    shots = []
    try:
        vtype = _vehicle_type(key)
        seen = set()
        for turrets in vtype.turrets:
            for turret in turrets:
                for gun in turret.guns:
                    for shot in gun.shots:
                        mark = (id(gun), id(shot))
                        if mark not in seen:
                            seen.add(mark)
                            shots.append(shot)
    except Exception:
        _log.exception('Hits extras: reading guns of %s failed', key)
        shots = []
    _note('%s: %d shots found' % (key, len(shots)))
    _vehicles_cache[key] = shots
    return shots


def _own_shots(own):
    """Shots of the gun that was actually installed on the own tank."""
    encoded = own.get('vehicle_descriptor_b64')
    if not encoded:
        return []
    try:
        from items import vehicles
        descriptor = vehicles.VehicleDescr(compactDescr=base64.b64decode(encoded))
        return list(descriptor.gun.shots)
    except Exception:
        return []


def _pair(value):
    try:
        return float(value[0])
    except Exception:
        try:
            return float(value)
        except Exception:
            return None


def _pick(shots, kinds, caliber, velocity):
    best = None
    best_error = None
    candidates = []
    for shot in shots:
        shell = getattr(shot, 'shell', None)
        if shell is None or getattr(shell, 'kind', None) not in kinds:
            continue
        if caliber and abs(float(getattr(shell, 'caliber', 0)) - float(caliber)) > 0.6:
            continue
        candidates.append(shot)
        speed = getattr(shot, 'speed', None)
        if velocity and speed:
            ratio = float(velocity) / float(speed)
            if _SPEED_RATIO_MIN <= ratio <= _SPEED_RATIO_MAX:
                error = abs(ratio - _SPEED_FACTOR)
                if best_error is None or error < best_error:
                    best, best_error = shot, error
    if best is not None:
        return best
    pens = set(_pair(getattr(s, 'piercingPower', None)) for s in candidates)
    if len(candidates) > 0 and len(pens) == 1:
        return candidates[0]
    try:
        _note('candidates: %s' % [(float(getattr(c, 'speed', 0)), _pair(getattr(c, 'piercingPower', None))) for c in candidates])
    except Exception:
        pass
    return None


def shot_stats(relation, event, own, known_tanks):
    points = event.get('points') or [{}]
    point = points[0] if points else {}
    kinds = _KINDS.get(point.get('shell_type'))
    if not kinds:
        return {}
    velocity = event.get('native_velocity_scalar')
    caliber = point.get('caliber')
    shot = None
    if relation == 'outgoing':
        shot = _pick(_own_shots(own), kinds, caliber, velocity)
        if shot is None and own.get('tank_type'):
            shot = _pick(_all_shots(own.get('tank_type')), kinds, caliber, velocity)
    else:
        tank_type = event.get('attacker_tank_type') or known_tanks.get(event.get('attacker_entity_id'))
        if tank_type:
            shot = _pick(_all_shots(tank_type), kinds, caliber, velocity)
    if shot is None:
        _note('no shot matched: relation=%s kinds=%s caliber=%s velocity=%s' % (relation, kinds, caliber, velocity))
        return {}
    shell = shot.shell
    pen = _pair(getattr(shot, 'piercingPower', None))
    result = {}
    if pen is not None and pen > 0:
        result['pen'] = round(pen, 1)
    spread = getattr(shell, 'piercingPowerRandomization', None)
    if isinstance(spread, (int, float)):
        result['penSpread'] = float(spread)
    stype = getattr(shell, 'type', None)
    cos_value = getattr(stype, 'ricochetAngleCos', None)
    if cos_value is None:
        cos_value = getattr(shell, 'ricochetAngleCos', None)
    if isinstance(cos_value, (int, float)) and 0.0 < cos_value < 1.0:
        result['ricochetAngle'] = round(math.degrees(math.acos(cos_value)), 1)
    norm = getattr(stype, 'normalizationAngle', None)
    if norm is None:
        norm = getattr(shell, 'normalizationAngle', None)
    if isinstance(norm, (int, float)):
        result['normAngle'] = round(math.degrees(norm), 1)
    return result


def _install():
    import l4mp_hits_review_data as data
    original_rows = data.ReviewSelection.rows
    original_type_name = data.type_name

    def type_name(tank_type):
        name = localized_name(tank_type)
        return name if name else original_type_name(tank_type)

    def rows(self):
        result = original_rows(self)
        try:
            own = (self.data.get('metadata') or {}).get('own_vehicle') or {}
            for row, event in zip(result, self.events):
                try:
                    row.update(shot_stats(self.relation, event, own, self.known_tanks))
                except Exception:
                    pass
                try:
                    pts = event.get('points') or []
                    comp = pts[0].get('component') if pts else None
                    if comp and not row.get('points'):
                        row['points'] = [{'component': comp}]
                except Exception:
                    pass
        except Exception:
            _log.exception('Battle Hits shell data skipped')
        return result

    data.type_name = type_name
    data.ReviewSelection.rows = rows


try:
    _install()
    _log.info('Own Battle Hits extras ready: game tank names and shell penetration')
except Exception:
    _log.exception('Own Battle Hits extras not installed')


def init():
    pass


def fini():
    pass
