# -*- coding: utf-8 -*-
"""Own HP display model; accepts only health values supplied by the client."""
import math


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, long, float)):
        return None
    if math.isnan(value) or math.isinf(value):
        return None
    return int(value)


class HealthState(object):
    def __init__(self):
        self._vehicles = {}

    def clear(self):
        self._vehicles.clear()

    def update(self, vehicle_id, current, maximum=None, destroyed=False):
        current = _number(current)
        maximum = _number(maximum)
        old = self._vehicles.get(vehicle_id, {})
        if maximum is None or maximum <= 0:
            maximum = old.get('maximum')
        if destroyed:
            current = 0
        elif current is None or current < 0:
            # Unknown is not full HP and is not a destroyed tank.
            return False
        if maximum:
            current = min(current, maximum)
        self._vehicles[vehicle_id] = dict(current=current, maximum=maximum)
        return True

    def display(self, vehicle_id, ally=True):
        state = self._vehicles.get(vehicle_id)
        if state is None:
            return dict(text='--', ratio=None, known=False, colour='unknown')
        current, maximum = state['current'], state['maximum']
        return dict(text=str(current), ratio=(float(current) / maximum if maximum else None),
                    known=True, colour=('ally' if ally else 'enemy'))


class SmoothValue(object):
    """Bounded transition independent of frame rate; display text stays current."""
    def __init__(self, value=0.0):
        self.value = self.target = max(0.0, min(1.0, value))

    def set_target(self, value):
        if value is not None:
            self.target = max(0.0, min(1.0, value))

    def advance(self, elapsed):
        elapsed = max(0.0, min(1.0, elapsed))
        weight = 1.0 - math.exp(-elapsed / 0.12)
        self.value += (self.target - self.value) * weight
        if abs(self.target - self.value) < 0.0001:
            self.value = self.target
        return self.value
