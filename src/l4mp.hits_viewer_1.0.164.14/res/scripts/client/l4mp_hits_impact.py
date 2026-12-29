"""Describe a saved hit and look up its nominal armor in the client model."""
from __future__ import print_function
import logging
import math

from l4mp_hits_view_data import descriptor, finite, marker, vector

_log = logging.getLogger('L4mp.HitsViewer')
_ARMOR_PARTS = ('chassis', 'hull', 'turret', 'gun')
_TRACE_HALF_LENGTH = 0.10
_POINT_TOLERANCE = 0.03


def nominal_armor(scene, target, point):
    contact = marker(point)
    if contact is None or contact[0] not in _ARMOR_PARTS:
        return None
    raw = descriptor(target)
    if raw is None or raw != scene.model_raw or scene.vehicle is None:
        return None
    part, position, direction = contact
    normal = vector(point.get('normal'))
    if normal is None or point.get('normal_frame') != 'native_collision_component':
        return None
    from Math import Vector3
    component = getattr(scene.vehicle, part)
    manager = component.hitTesterManager
    tester = manager.modelHitTester if manager is not None else None
    if tester is None:
        return None
    if not tester.isBspModelLoaded():
        tester.loadBspModel()
    if not tester.isBspModelLoaded():
        return None
    hit = Vector3(*position)
    material_ids = set()
    for axis in (normal, direction):
        offset = Vector3(*axis) * _TRACE_HALF_LENGTH
        for start, end in ((hit + offset, hit - offset), (hit - offset, hit + offset)):
            for distance, surface_normal, _, material_id in tester.localHitTest(start, end) or ():
                if abs(distance - _TRACE_HALF_LENGTH) > _POINT_TOLERANCE:
                    continue
                alignment = sum(a * b for a, b in zip(normal, surface_normal))
                if abs(alignment) >= 0.95:
                    material_ids.add(material_id)
    if len(material_ids) != 1:
        return None
    material = component.materials.get(material_ids.pop())
    value = finite(getattr(material, 'armor', None), 10000)
    return value if value is not None and value > 0 else None


def impact(session, event, point):
    if event is None or point is None:
        return None
    position = vector(point.get('position'))
    component = point.get('component')
    recorded = finite(point.get('nominal_armor_mm'), 10000)
    result = dict(component=component if isinstance(component, basestring) else '',
                  position=position, nominalArmor=None, armorSource=None)
    if recorded is not None and recorded > 0:
        result.update(nominalArmor=recorded, armorSource='recorded')
        add_shot_geometry(result, point, recorded)
        return result
    if not session.active or not result['component']:
        return result
    target = event['target']
    scene = session.scene
    if scene.model_raw is None or scene.model_raw != descriptor(target):
        return result
    cache = getattr(session, '_impact_armor', {})
    key = (session.file_index, session.relation, session.selection.event_index,
           session.selection.point_index, scene.model_raw)
    saved = cache.get(key)
    if saved is None or saved[0] is not point:
        try:
            armor = nominal_armor(scene, target, point)
        except Exception:
            _log.debug('Collision armor lookup failed', exc_info=True)
            armor = None
        if len(cache) >= 128:
            cache.clear()
        cache[key] = (point, armor)
        session._impact_armor = cache
    result['nominalArmor'] = cache[key][1]
    if result['nominalArmor'] is not None:
        result['armorSource'] = 'model'
        add_shot_geometry(result, point, result['nominalArmor'])
    return result


def add_shot_geometry(result, point, armor):
    # A dynamic contact can store its normal in a different frame than its ray.
    if (point.get('dynamic_collision') or
            point.get('coordinate_frame') != 'native_named_component' or
            point.get('normal_frame') != 'native_collision_component'):
        return
    direction = vector(point.get('direction'))
    normal = vector(point.get('normal'))
    if direction is None or normal is None:
        return
    magnitude = math.sqrt(sum(n * n for n in normal) * sum(d * d for d in direction))
    if magnitude < 0.001:
        return
    cosine = min(abs(sum(n * d for n, d in zip(normal, direction))) / magnitude, 1.0)
    result['shotAngle'] = math.degrees(math.acos(cosine))
    if cosine >= 0.001:
        result['shotThickness'] = armor / cosine
