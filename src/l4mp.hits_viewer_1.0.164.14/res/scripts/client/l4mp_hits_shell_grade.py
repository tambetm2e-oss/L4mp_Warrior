"""Resolve a shell grade only when all matching native shell descriptors agree."""
from __future__ import print_function


def identify(record, point, prefab_effect, attacker):
    kind = {
        2: 'ARMOR_PIERCING',
        4: 'ARMOR_PIERCING_CR',
    }.get(point.get('shell_type'))
    effects = record.get('effects_index')
    caliber = point.get('caliber')
    descriptor = getattr(attacker, 'typeDescriptor', None)
    if kind is None or effects is None or caliber is None or descriptor is None:
        return None
    slot = record.get('gun_installation')
    installations = descriptor.gunInstallations
    if slot is None or not 0 <= slot < len(installations):
        return None
    grades = set()
    for shot in installations[slot].gun.shots:
        shell = shot.shell
        if shell.kind != kind or abs(shell.caliber - caliber) > 0.5:
            continue
        if effects != shell.effectsIndex and not any(
                effect.effectsIndex == effects for effect in shell.dynamicEffectsIndexes or ()):
            continue
        if prefab_effect is not None and prefab_effect >= 0 and shell.prefabEffectsIndex != prefab_effect:
            continue
        grade = getattr(shell, 'isGold', None)
        if grade is None:
            return None
        grades.add(bool(grade))
    return grades.pop() if len(grades) == 1 else None


def record_grade(record, points, prefab_effect):
    if not points or not record.get('attacker_entity_id'):
        return
    import BigWorld
    attacker = BigWorld.entity(record['attacker_entity_id'])
    grade = identify(record, points[0], prefab_effect, attacker)
    if grade is not None:
        record['shell_is_gold'] = grade


def shell_label(shell, event):
    if shell in ('AP', 'APCR') and event.get('shell_is_gold') is True:
        return shell + ' GOLD'
    return shell
