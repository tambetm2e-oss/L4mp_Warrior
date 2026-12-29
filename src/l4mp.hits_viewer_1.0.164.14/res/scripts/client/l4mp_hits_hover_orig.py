"""Inspect armor layers through the Battle Hits cursor."""
from __future__ import print_function
import json
import logging
import math

from l4mp_hits_view_data import finite

_log = logging.getLogger('L4mp.HitsViewer')
_RAY_LENGTH = 120.0


class PreviewCollision(object):
    def __init__(self, scene):
        from vehicle_systems import model_assembler
        self.engine = scene.engine
        self.space = scene.space.id
        self.model = scene.model
        self.vehicle = scene.vehicle
        self.object = self.component = self.task = None
        self.closed = False
        assembler = model_assembler.prepareCollisionAssembler(self.vehicle, False, self.space)
        self.task = self.engine.loadResourceListBG((assembler,), self.loaded)

    def loaded(self, refs):
        self.task = None
        if self.closed or not self.engine.isClientSpace(self.space):
            return
        try:
            if refs.failedIDs:
                raise RuntimeError('Preview collision resources did not load')
            import CGF
            queue = CGF.CommandQueue(self.space)
            self.object = queue.createGameObject('L4mp.BattleHits.CursorCollision')
            queue.createComponent(self.object, self.engine.CollisionComponent,
                                  self.space, refs['collisionAssembler'])
            self.object.activate()
        except Exception:
            self.close()
            _log.exception('Battle Hits preview collision initialization failed')

    def ready(self):
        if self.closed or self.object is None or not self.object.valid:
            return False
        if self.component is None:
            from vehicle_systems.tankStructure import ColliderTypes, TankPartNames
            component = self.object.findWrite(self.engine.CollisionComponent)
            if not component:
                return False
            parts = [(0, self.model.matrix)]
            for index, part in enumerate(TankPartNames.ALL[1:], 1):
                name = TankPartNames.getActualNodeNameByPartName(part)
                node = self.model.node(name)
                if node is None and name != part:
                    node = self.model.node(part)
                if node is None:
                    raise RuntimeError('Missing preview collision node: ' + part)
                parts.append((index, node))
            for index, _ in enumerate(self.vehicle.chassis.trackPairs[1:], len(TankPartNames.ALL)):
                parts.append((index, self.model.matrix))
            component.connect(2147483646, ColliderTypes.VEHICLE_COLLIDER, tuple(parts))
            self.component = component
        return True

    def close(self):
        self.closed = True
        if self.task is not None:
            self.engine.stopLoadResourceListBGTask(self.task)
            self.task = None
        if self.object is not None and self.object.valid and self.engine.isClientSpace(self.space):
            import CGF
            CGF.CommandQueue(self.space).removeGameObject(self.object)
        self.component = self.object = None


def release(controller):
    collision = getattr(controller, '_cursor_collision', None)
    if collision is not None:
        controller._cursor_collision = None
        try:
            collision.close()
        except Exception:
            _log.exception('Battle Hits preview collision cleanup failed')


def inspect(collision, x, y, ray_from_screen):
    from vehicle_systems.tankStructure import TankPartNames
    direction, start = ray_from_screen(2.0 * x - 1.0, 1.0 - 2.0 * y)
    direction.normalise()
    end = start + direction * _RAY_LENGTH
    contacts = collision.component.collideAllWorld(start, end)
    if not contacts:
        return None
    parts = TankPartNames.ALL
    layers = []
    seen = set()
    complete = False
    for distance, cosine, material_id, index in sorted(contacts, key=lambda hit: hit[0]):
        if finite(distance, _RAY_LENGTH) is None or distance < 0:
            continue
        key = (index, material_id)
        if key in seen:
            continue
        part, material = find_material(collision, parts, index, material_id)
        armor = finite(getattr(material, 'armor', None), 10000)
        if armor is None or armor < 0:
            break
        cosine = finite(cosine, 1.0001)
        cosine = min(abs(cosine), 1.0) if cosine is not None else None
        angle = math.degrees(math.acos(cosine)) if cosine is not None else None
        if armor == 0 or not material.useHitAngle:
            thickness = armor
        else:
            thickness = armor / cosine if cosine is not None and cosine >= 0.001 else None
        layers.append(dict(part=part, nominal=armor, angle=angle, lineOfSight=thickness))
        if material.vehicleDamageFactor > 0:
            complete = True
            break
        if material.collideOnceOnly:
            seen.add(key)
    if not layers:
        return None
    nominal = sum(layer['nominal'] for layer in layers)
    values = [layer['lineOfSight'] for layer in layers]
    return dict(layers=layers, nominal=nominal, complete=complete,
                lineOfSight=sum(values) if None not in values else None)


def find_material(collision, parts, index, material_id):
    if index < 0:
        return None, None
    if index < len(parts):
        part = parts[index]
        data = getattr(collision.vehicle, part)
    else:
        tracks = collision.vehicle.chassis.trackPairs
        track_index = index - len(parts) + 1
        if track_index >= len(tracks):
            return None, None
        part, data = 'chassis', tracks[track_index]
    return part, data.materials.get(material_id)


def report(controller, args):
    if not controller.alive or not controller.started:
        return
    x, y = finite(args.get('x'), 1), finite(args.get('y'), 1)
    sequence = finite(args.get('sequence'), 2147483647)
    if sequence is None or x is None or y is None or min(x, y) < 0:
        return
    revision = finite(args.get('stateRevision'), 2147483647)
    if revision != controller.state_revision:
        return
    armor = None
    pending = False
    try:
        from AvatarInputHandler.cameras import getWorldRayAndPoint
        scene = controller.session.scene
        if not scene.closed and scene.model is not None and scene.vehicle is not None and scene.owns_camera():
            collision = getattr(controller, '_cursor_collision', None)
            if collision is None or collision.model is not scene.model:
                release(controller)
                collision = controller._cursor_collision = PreviewCollision(scene)
            if collision.ready():
                armor = inspect(collision, x, y, getWorldRayAndPoint)
            else:
                pending = not collision.closed
    except Exception:
        if not getattr(controller, '_hover_trace_failed', False):
            controller._hover_trace_failed = True
            _log.exception('Battle Hits cursor collision query failed')
    packet = dict(hoverOnly=True, hoverArmor=armor, sequence=sequence,
                  stateRevision=controller.state_revision, hoverPending=pending)
    controller.model.sendProjection(json.dumps(packet, allow_nan=False))
