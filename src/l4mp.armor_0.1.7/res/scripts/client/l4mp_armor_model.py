# -*- coding: utf-8 -*-
"""Own numeric armour/penetration estimate from native collision materials."""
import math


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, long, float)):
        return None
    if math.isnan(value) or math.isinf(value) or value < 0:
        return None
    return float(value)


def chance_percent(power, required, randomization):
    power, required, spread = _number(power), _number(required), _number(randomization)
    if power is None or required is None or spread is None or power <= 0:
        return None
    if spread == 0:
        return 100 if power >= required else 0
    # Gaussian model used by native armour inspector: sigma = RNG range * .33.
    z = (required - power) / (power * spread * 0.33)
    probability = 50.0 * math.erfc(z / math.sqrt(2.0))
    return int(max(0, min(100, probability)) + 0.5)


def evaluate(details, shell, power, calculate, ricochets,
             modern_he=False, shield_factor=1.0, absorption_factor=0.0):
    power = _number(power)
    if power is None or power <= 0 or not details:
        return None
    remaining = power
    ignored = set()
    total = 0.0
    first = details[0].dist
    jet_start = None
    loss_per_metre = getattr(shell.type, 'piercingPowerLossFactorByDistance', 0.0) or 0.0
    absorption = 0.0
    for entry in details:
        material = getattr(entry, 'matInfo', None)
        if material is None or _number(getattr(material, 'armor', None)) is None:
            return None
        key = (entry.compName, material.kind)
        if key in ignored:
            continue
        cosine = abs(entry.hitAngleCos) if material.useHitAngle else 1.0
        if _number(cosine) is None or cosine > 1.00001:
            return None
        cosine = min(1.0, cosine)
        thickness = _number(calculate(shell, cosine, material))
        if thickness is None:
            return None
        if jet_start is None and ricochets(shell, cosine, material):
            return dict(armor=total + thickness, chance=0, ricochet=True)
        distance = entry.dist - first + 0.1
        if jet_start is not None and distance > jet_start:
            remaining *= max(0.0, 1.0 - (distance - jet_start) * loss_per_metre)
        total += thickness
        if material.vehicleDamageFactor:
            required = max(0.0, power - remaining + thickness)
            return dict(armor=required,
                        chance=chance_percent(power, required, shell.piercingPowerRandomization),
                        ricochet=False)
        if modern_he:
            if getattr(shell.type, 'shieldPenetration', False):
                remaining -= thickness * shield_factor
                absorption += thickness * absorption_factor
                if absorption >= (getattr(shell.type, 'maxDamage', None) or 0.0):
                    remaining = 0.0
            else:
                remaining = 0.0
        else:
            remaining -= thickness
        if material.collideOnceOnly:
            ignored.add(key)
        jet_start = distance + material.armor * 0.001 if loss_per_metre > 0 else None
    # Traces ending in external components do not imply vehicle HP penetration.
    return dict(armor=total, chance=0, ricochet=False)


def colour(chance, ricochet=False):
    if ricochet:
        return (190, 80, 255, 255)
    if chance is None:
        return (255, 255, 255, 255)
    for threshold, rgb in [(90,(70,245,65)), (80,(255,235,40)),
                           (70,(255,185,95)), (60,(235,125,25)),
                           (50,(250,80,35)), (30,(245,40,40)),
                           (0,(180,25,30))]:
        if chance >= threshold:
            return rgb + (255,)
    return (255,255,255,255)


def text(nominal, result=None):
    value = _number(result.get('armor')) if result is not None else _number(nominal)
    if value is None or value > 1000000:
        return None
    return str(int(value + 0.5))
