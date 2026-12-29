"""Independent garage/battle panel positions; Python 2.7 compatible.

The UI adapter must persist dump() on drag completion, not on battle exit.
Positions are fractions of available travel so resizing keeps panels visible.
"""
import math


class Layout(object):
    def __init__(self, saved=None):
        self._positions = {}
        if isinstance(saved, dict):
            for view in ('garage', 'battle'):
                pair = saved.get(view)
                if isinstance(pair, (list, tuple)) and len(pair) == 2:
                    try:
                        self._positions[view] = [self._fraction(v) for v in pair]
                    except (ValueError, TypeError, OverflowError):
                        pass

    @staticmethod
    def _fraction(value):
        value = float(value)
        if math.isnan(value) or math.isinf(value):
            raise ValueError('Non-finite position')
        return min(1.0, max(0.0, value))

    @staticmethod
    def _travel(screen, panel):
        return [max(0.0, float(screen[i]) - float(panel[i])) for i in (0, 1)]

    @staticmethod
    def _view(view):
        if view not in ('garage', 'battle'):
            raise ValueError('Unknown view')

    def drop(self, view, position, screen, panel):
        self._view(view)
        travel = self._travel(screen, panel)
        self._positions[view] = [self._fraction(float(position[i]) / travel[i])
                                 if travel[i] else 0.0 for i in (0, 1)]
        return self.dump()

    def pixels(self, view, screen, panel):
        self._view(view)
        travel = self._travel(screen, panel)
        pair = self._positions.get(view, (0.72, 0.70))
        return tuple(int(round(pair[i] * travel[i])) for i in (0, 1))

    def dump(self):
        return dict((key, list(value)) for key, value in self._positions.items())
