# -*- coding: utf-8 -*-
"""Own MoE presentation data. No borrowed calculator and no invented thresholds.

Native dossier damageRating is stored in hundredths of a percentage point.
Thresholds are regional statistical observations, not guaranteed awards.
"""
import math


def number(value, maximum=None):
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    if math.isnan(result) or math.isinf(result) or result < 0:
        return None
    if maximum is not None and result > maximum:
        return None
    return result


def native_snapshot(dossier, tank_id):
    """Read only the current user's cached native vehicle dossier."""
    rating = number(dossier.getRecordValue('achievements', 'damageRating'), 10000)
    average = number(dossier.getRecordValue('achievements', 'movingAvgDamage'))
    return {'tank_id': int(tank_id),
            'rating': None if rating is None else rating / 100.0,
            'average': average}


def combined(damage, spotting, tracking):
    values = [number(v) for v in (damage, spotting, tracking)]
    if any(v is None for v in values):
        return None
    return int(values[0] + max(values[1:]))


def thresholds(cache, tank_id, region, now, max_age=86400 * 7):
    """Reject missing, stale, wrong-region or invalid threshold observations."""
    empty = {'marks': [None] * 3, 'mastery': [None] * 3, 'source': None}
    if not isinstance(cache, dict) or cache.get('region') != region:
        return empty
    tanks = cache.get('tanks')
    if not isinstance(tanks, dict):
        return empty
    tank = tanks.get(str(tank_id))
    if not isinstance(tank, dict):
        return empty
    source = cache.get('source')
    if not isinstance(source, (str, type(u''))) or not source.strip():
        return empty
    def ordered(key, descending=False):
        timestamp = number(cache.get(key + '_updated_at', cache.get('updated_at')))
        if timestamp is None or not 0 <= now - timestamp <= max_age:
            return [None] * 3
        values = tank.get(key)
        if not isinstance(values, (list, tuple)) or len(values) != 3:
            return [None] * 3
        values = [number(v) for v in values]
        if any(v is None or v <= 0 for v in values):
            return [None] * 3
        if values != sorted(values, reverse=descending):
            return [None] * 3
        return [int(v) for v in values]
    # Mark order: 65,85,95. Mastery order: Ace,I,II.
    return {'marks': ordered('marks'), 'mastery': ordered('mastery', True),
            'source': source}


class ConfirmedRatings(object):
    """Keep server-confirmed deltas separate from live estimates."""
    def __init__(self, saved=None):
        self.records = saved if isinstance(saved, dict) else {}

    def update(self, snapshot):
        key = str(snapshot['tank_id'])
        rating = number(snapshot.get('rating'), 100)
        if rating is None:
            return None
        previous = self.records.get(key)
        delta = None
        if isinstance(previous, dict):
            old = number(previous.get('rating'), 100)
            if old is not None:
                delta = previous.get('delta') if old == rating else round(rating - old, 2)
        self.records[key] = {'rating': rating, 'delta': delta}
        return dict(self.records[key])
