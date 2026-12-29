# -*- coding: utf-8 -*-
"""Own battle totals and explicitly approximate MoE projection.

Uses the public 100-battle EMA model (2/101) and an independently implemented,
piecewise-linear statistical percentile curve anchored to the confirmed native
rating/average. Regional thresholds are observations, not a server oracle.
No calculation writes a result back into confirmed game state.
"""
from l4mp_moe_data import number


class BattleTotals(object):
    def __init__(self):
        self.values = dict(damage=0, spotting=0, tracking=0, stun=0)

    def add(self, kind, value):
        amount = number(value, 1000000)
        if kind not in self.values or amount is None:
            return False
        self.values[kind] += int(amount)
        return amount > 0

    def combined(self):
        return self.values['damage'] + max(self.values[k] for k in ('spotting','tracking','stun'))


def project(average, rating, combined, marks):
    average, rating, combined = number(average), number(rating,100), number(combined)
    if average is None or rating is None or combined is None:
        return None
    if average == 0 and rating != 0:
        return None
    if not isinstance(marks,(tuple,list)) or len(marks) != 3:
        return None
    points = []
    for value, percent in zip(marks,(65.,85.,95.)):
        value = number(value)
        if value is None or value <= 0:
            continue
        # Keep only knots consistent with the player's confirmed anchor.
        if (value < average and percent < rating or value > average and percent > rating):
            points.append((value,percent))
    if not points:
        return None
    points.append((average,rating))
    if average > 0 and rating > 0:
        points.append((0.,0.))
    points = sorted(set(points))
    if len(points)<2 or any(b[0]<=a[0] or b[1]<=a[1] for a,b in zip(points,points[1:])):
        return None
    predicted_average = average + (2.0/101.0)*(combined-average)
    left,right=points[0],points[1]
    for a,b in zip(points,points[1:]):
        left,right=a,b
        if predicted_average<=b[0]:break
    result=left[1]+(predicted_average-left[0])*(right[1]-left[1])/(right[0]-left[0])
    result=max(0.,min(100.,result))
    return dict(rating=round(result,2),delta=round(result-rating,2),average=predicted_average,
                hold=average,approximate=True)
