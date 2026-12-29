# coding: utf-8
"""Own review mesh and camera in the existing garage world.

Never creates/maps/destroys a hangar, selects a tank, or changes its equipment.
Game implementation and assets are not redistributed.
"""
import logging, math
from collections import OrderedDict
from l4mp_hits_view_data import descriptor, marker, project_clip, contact_facing, vector
from l4mp_hits_marker import ContactShell
_log = logging.getLogger('L4mp.HitsViewer')
_cached_scene = None
_MODEL_FIELDS = ('model', 'rotator', 'resources', 'spline_tracks', 'vehicle', 'model_raw',
                 'pose_recorded', 'applied_pose')

def acquire_scene(engine, maths, notify):
    global _cached_scene
    if _cached_scene is None:
        _cached_scene = NativeScene(engine, maths, notify)
    else:
        _cached_scene.notify = notify
    return _cached_scene


class ReviewSpace(object):

    def __init__(self, identity):
        self.id = identity
        return


class NativeScene(object):

    def __init__(self, engine, maths, notify):
        self.engine, self.maths, self.notify = engine, maths, notify
        self.hangar = None
        self.space = self.camera = self.previous_camera = None
        self.model = self.rotator = self.resources = None
        self.vehicle = self.spline_tracks = self.model_raw = self.applied_pose = None
        self.model_added = self.pose_recorded = False
        self.models = OrderedDict()
        self.contact = ContactShell(engine, maths)
        self.last_motion_publish = -1.0
        self.native_model = self.native_visibility = None
        self.load_task = self.loading_raw = self.camera_task = None
        self.motion_task = self.motion_target = self.motion_time = None
        self.camera_systems = []
        self.original_space_id = None
        self.allow_camera = lambda : True
        self.camera_reclaims = 0
        self.closed, self.generation, self.ready = True, 0, False
        self.backdrop = []
        self.snapshot = None
        self.position = (0.0, 0.0, 0.0)
        self.eye = (0.0, 0.0, 0.0)
        self.yaw, self.pitch, self.distance = (0.7, 0.28, 14.0)
        self.status = 'Preparing tank review.'
        return

    def report(self, message):
        self.status = message
        self.notify()
        return

    def valid_space(self):
        return self.space is not None and self.hangar is not None and self.hangar.inited and self.hangar.spaceID == self.space.id and self.engine.isClientSpace(self.space.id)

    def open(self):
        if not self.closed:
            return
        try:
            if not self.allow_camera() or self.hangar is None or not self.hangar.inited:
                raise ValueError('The garage is not ready')
            identity = self.hangar.spaceID
            if identity is None or not self.engine.isClientSpace(identity):
                raise ValueError('No live garage world')
            if self.space is not None and self.space.id != identity:
                self.models.clear()
                for name in _MODEL_FIELDS:
                    setattr(self, name, None)

                self.model_added = False
            self.space = ReviewSpace(identity)
            self.original_space_id = identity
            from gui import ClientHangarSpace
            self.position = tuple(ClientHangarSpace.hangarCFG().get('v_start_pos', (0.0,
                                                                                    0.0,
                                                                                    0.0)))
            self.previous_camera = self.engine.camera()
            if getattr(self.previous_camera, 'spaceID', None) != identity:
                raise ValueError('Garage camera/world mismatch')
            self.closed = False
            entity = self.hangar.getVehicleEntity()
            self.native_model = getattr(entity, 'model', None)
            if self.native_model is not None:
                self.native_visibility = self.native_model.visible
                self.native_model.visible = False
            self.attach_camera_system()
            self.camera = self.engine.FreeCamera()
            self.camera.spaceID = identity
            self.update_camera()
            self.engine.camera(self.camera)
            self.contact.open(identity)
            self.open_backdrop()
            self.ready = True
            self.guard_camera()
            self.report('Choose a battle and hit.')
        except Exception:
            self.fail('The 3D scene could not be opened. Close and reopen after the garage loads.')

        return

    def fail(self, message):
        _log.exception('Own review stopped; restoring the existing garage')
        notify = self.notify
        self.close()
        self.notify = notify
        self.report(message)
        return

    def device_reset_restorer(self):
        identity, camera = self.original_space_id, self.previous_camera
        systems = list(self.camera_systems)

        def restore():
            if not self.closed or not self.allow_camera() or not self.valid_space() or self.hangar.spaceID != identity or camera is None or self.engine.camera() != camera:
                return
            self.engine.worldDrawEnabled(True)
            for system, _, __ in systems:
                if getattr(system, '_HangarCameraSystem__isActive', False):
                    system.resetCameraTarget(duration=0, resetRotation=False, resetDistance=False)

            return

        return restore

    def owns_camera(self):
        return not self.closed and self.valid_space() and self.camera is not None and self.engine.camera() == self.camera and self.camera.spaceID == self.space.id

    def attach_camera_system(self):
        if self.camera_systems:
            return
        import CGF
        from cgf_components.hangar_camera_manager import HangarCameraSystem
        system = CGF.getSystem(self.space.id, HangarCameraSystem)
        if system is None or not getattr(system, '_HangarCameraSystem__isActive', False):
            return
        rotation = bool(getattr(system, '_HangarCameraSystem__rotationEnabled', True))
        zoom = bool(getattr(system, '_HangarCameraSystem__zoomEnabled', True))
        self.camera_systems.append((system, rotation, zoom))
        system.onCameraSwitched += self.camera_switched
        system.enableMovementByMouse(False, False)
        return

    def camera_switched(self, *args):
        if not self.closed and self.allow_camera():
            self.claim_camera()
        return

    def claim_camera(self):
        if self.closed or self.camera is None or not self.allow_camera() or not self.valid_space():
            return False
        current = self.engine.camera()
        if current != self.camera:
            if getattr(current, 'spaceID', None) != self.space.id:
                return False
            self.engine.camera(self.camera)
            self.camera_reclaims += 1
        return self.owns_camera()

    def guard_camera(self):
        self.camera_task = None
        if self.closed:
            return
        if not self.allow_camera() or not self.valid_space():
            self.close()
            return
        try:
            self.attach_camera_system()
            if not self.claim_camera():
                self.close()
                self.report('The review scene changed. Return to the garage and reopen L4mp Hits.')
                return
            self.camera_task = self.engine.callback(0.05, self.guard_camera)
        except Exception:
            self.fail('The review camera stopped. Close this page to return to the garage.')

        return

    def cancel_load(self):
        self.generation += 1
        if self.load_task is not None:
            self.engine.stopLoadResourceListBGTask(self.load_task)
        self.load_task = self.loading_raw = None
        return

    def detach_model(self):
        if self.model is not None:
            self.model.visible = False
        if self.model_added and self.model is not None:
            self.engine.delModel(self.model)
            self.model_added = False
        return

    def destroy_entry(self, entry):
        if entry.get('rotator') is not None:
            entry['rotator'].destroy()
        return

    def park_model(self):
        if self.model is None:
            return
        self.detach_model()
        entry = dict((name, getattr(self, name)) for name in _MODEL_FIELDS)
        self.models[self.model_raw] = entry
        for name in _MODEL_FIELDS:
            setattr(self, name, None)

        while len(self.models) > 2:
            _, evicted = self.models.popitem(last=False)
            self.destroy_entry(evicted)

        return

    def drop_model(self):
        if self.model is None:
            return
        self.detach_model()
        self.destroy_entry(dict((name, getattr(self, name)) for name in _MODEL_FIELDS))
        for name in _MODEL_FIELDS:
            setattr(self, name, None)

        return

    def select(self, snapshot):
        if not self.closed:
            self.snapshot = snapshot
            if self.ready:
                self.load_snapshot(snapshot)
        return

    def load_snapshot(self, snapshot):
        raw = descriptor(snapshot)
        if raw is None:
            self.cancel_load()
            self.park_model()
            self.report('The recorded tank descriptor is missing. No substitute tank is shown.')
            return
        if raw == self.model_raw and self.model is not None:
            try:
                self.apply_pose(snapshot)
                self.notify()
            except Exception:
                self.fail('Recorded tank pose could not be applied.')

            return
        if raw == self.loading_raw and self.load_task is not None:
            return
        try:
            self.cancel_load()
            cached = self.models.pop(raw, None)
            self.park_model()
            if cached is not None:
                for name in _MODEL_FIELDS:
                    setattr(self, name, cached[name])

                self.engine.addModel(self.model, self.space.id)
                self.model_added = True
                self.model.visible = True
                self.apply_pose(snapshot)
                self.report('Drag the tank view to rotate. Scroll to zoom.')
                return
            from items import vehicles
            from vehicle_systems import model_assembler
            from vehicle_systems.tankStructure import ModelsSetParams
            vehicle = vehicles.VehicleDescr(compactDescr=raw)
            assembler = model_assembler.prepareCompoundAssembler(vehicle, ModelsSetParams('default', 'undamaged', ()), self.space.id)
            resources = [assembler]
            spline = vehicle.chassis.splineDesc
            if spline is not None:
                for track in spline.trackPairs.values():
                    for getter in (track.segmentModelLeft, track.segmentModelRight,
                     track.segment2ModelLeft, track.segment2ModelRight):
                        name = getter('default')
                        if name is not None and name not in resources:
                            resources.append(name)

            generation = self.generation
            name = getattr(vehicle.type, 'shortUserString', u'recorded tank')
            if isinstance(name, str):
                name = name.decode('utf-8', 'replace')
            self.report(u'Loading ' + unicode(name) + u'...')
            self.loading_raw = raw
            self.load_task = self.engine.loadResourceListBG(tuple(resources), (lambda refs: self.loaded(generation, vehicle, raw, refs)))
        except Exception:
            self.fail('The recorded tank could not be loaded in this client version.')

        return

    def loaded(self, generation, vehicle, raw, refs):
        if self.closed or generation != self.generation or self.space is None:
            return
        self.load_task = self.loading_raw = None
        try:
            from vehicle_systems import model_assembler
            from vehicle_systems.tankStructure import VehiclePartsTuple
            if refs.failedIDs:
                raise ValueError('One or more native model resources failed')
            self.resources = refs
            self.model = refs[vehicle.name]
            fashions = VehiclePartsTuple(self.engine.WGVehicleFashion(), self.engine.WGBaseFashion(), self.engine.WGBaseFashion(), self.engine.WGBaseFashion())
            model_assembler.setupTracksFashion(vehicle, fashions.chassis)
            self.model.setupFashions(fashions)
            self.spline_tracks = model_assembler.setupSplineTracks(fashions.chassis, vehicle, self.model, refs, 'default')
            world = self.maths.createRTMatrix((0.0, 0.0, 0.0), self.position)
            self.model.setWorldTransform(world)
            self.model.matrix = world
            self.engine.addModel(self.model, self.space.id)
            self.model_added = True
            self.model.visible = True
            self.vehicle, self.model_raw = vehicle, raw
            self.applied_pose = None
            self.apply_pose(self.snapshot)
            self.report('Drag the tank view to rotate. Scroll to zoom.')
            _log.info('Own review model attached and active: tank=%s space=%s', vehicle.type.compactDescr, self.space.id)
        except Exception:
            self.fail('Tank preview assembly failed. Close the page to return to the garage.')

        return

    def apply_pose(self, snapshot):
        from gun_rotation_shared import decodeGunAngles
        from gui.simple_turret_rotator import SimpleTurretRotator
        from vehicle_systems.tankStructure import TankNodeNames, TankPartNames
        packed = snapshot.get('gunAnglesPacked')
        if self.applied_pose == (packed,):
            return
        self.pose_recorded = isinstance(packed, (int, long)) and not isinstance(packed, bool) and 0 <= packed <= 65535
        yaw, pitch = decodeGunAngles(packed, self.vehicle.gun.pitchLimits['absolute']) if self.pose_recorded else (0.0,
                                                                                                                   0.0)
        if self.rotator is None:
            self.rotator = SimpleTurretRotator(self.model, yaw, self.vehicle.hull.turretPositions[0], self.vehicle.hull.turretPitches[0])
        else:
            self.rotator.start(yaw, rotationTime=0.0)
        node = self.model.node(TankNodeNames.GUN_INCLINATION)
        if node is None:
            node = self.model.node(TankPartNames.GUN)
        if node is not None:
            node.localMatrix = self.maths.createRotationMatrix((0.0, pitch, 0.0))
        self.applied_pose = (
         packed,)
        return

    def open_backdrop(self):
        garage_position = self.position
        self.review_groups = []
        try:
            import Hangar
            from gui import ClientHangarSpace
            config = ClientHangarSpace.customizationHangarCFG()
            if config is None or config.get('v_start_pos') is None:
                raise ValueError('The game did not provide an armor preview position')
            self.position = tuple(config['v_start_pos'])
            for group in ('VehicleHubGroup', 'VehicleHubArmorLargeTankGroup'):
                Hangar.activateGroup(self.space.id, group)
                self.review_groups.append(group)

            model = self.engine.Model('objects/l4mp/hits/backdrop/matte.model')
            matrix = self.maths.Matrix()
            model.addMotor(self.engine.Servo(matrix))
            model.visible = False
            self.engine.addModel(model, self.space.id)
            self.backdrop.append((model, matrix))
            self.update_camera()
            if not self.backdrop:
                raise ValueError('Night backdrop did not initialize')
        except Exception:
            self.close_backdrop()
            self.position = garage_position
            _log.exception('L4mp Hits night backdrop unavailable')
            raise

        return

    def place_backdrop(self, eye):
        if not self.backdrop:
            return
        target = self.maths.Vector3(*self.position) + self.maths.Vector3(0.0, 1.5, 0.0)
        direction = target - eye
        direction.normalise()
        depth = self.distance + 15.0
        aspect = self.engine.getAspectRatio()
        image_aspect = 1.7768331562167907
        half_height = depth * math.tan(self.engine.projection().fov * 0.5)
        half_height *= 1.04 * max(1.0, aspect / image_aspect)
        half_width = half_height * image_aspect
        model, matrix = self.backdrop[0]
        matrix.setScale((half_width / 80.0, half_height / 60.0, 1.0))
        matrix.postMultiply(self.maths.createRTMatrix((
         direction.yaw, direction.pitch, 0.0), target + direction * 15.0))
        model.visible = True
        return

    def close_backdrop(self):
        entries, self.backdrop = self.backdrop, []
        groups = getattr(self, 'review_groups', [])
        self.review_groups = []
        if not self.valid_space():
            return
        for model, _ in entries:
            try:
                model.visible = False
                self.engine.delModel(model)
            except Exception:
                _log.exception('L4mp Hits night backdrop cleanup failed')

        if groups:
            import Hangar
            for group in reversed(groups):
                try:
                    Hangar.deactivateGroup(self.space.id, group)
                except Exception:
                    _log.exception('L4mp Hits armor preview group cleanup failed')

        return

    def update_camera(self):
        if self.camera is None:
            return
        target = self.maths.Vector3(*self.position) + self.maths.Vector3(0.0, 1.5, 0.0)
        offset = self.maths.Vector3(math.sin(self.yaw) * math.cos(self.pitch) * self.distance, math.sin(self.pitch) * self.distance, math.cos(self.yaw) * math.cos(self.pitch) * self.distance)
        eye = target + offset
        self.eye = tuple(eye)
        direction = target - eye
        world = self.maths.createRTMatrix((direction.yaw, direction.pitch, 0.0), eye)
        world.invert()
        self.camera.set(world)
        try:
            self.place_backdrop(eye)
        except Exception:
            self.close_backdrop()
            _log.exception('L4mp Hits matte backdrop transform failed')

        if self.space is not None and not self.closed:
            self.claim_camera()
        return

    def orbit(self, dx, dy):
        if self.closed:
            return
        yaw, pitch, distance = self.motion_target or (self.yaw, self.pitch, self.distance)
        yaw += max(-500.0, min(500.0, dx)) * 0.008
        pitch = max(-0.1, min(1.25, pitch + max(-500.0, min(500.0, dy)) * 0.006))
        self.move_to((yaw, pitch, distance))
        return

    def zoom(self, delta):
        if not self.closed:
            yaw, pitch, distance = self.motion_target or (self.yaw, self.pitch, self.distance)
            self.move_to((yaw, pitch, max(5.0, min(35.0, distance + max(-10.0, min(10.0, delta))))))
        return

    def move_to(self, target):
        self.motion_target = target
        if self.motion_task is None:
            self.motion_time = self.engine.time()
            self.motion_task = self.engine.callback(0.0, self.motion_step)
        return

    def motion_step(self):
        self.motion_task = None
        if self.closed or self.motion_target is None or not self.allow_camera():
            self.motion_target = None
            return
        try:
            now = self.engine.time()
            dt = max(0.001, min(0.05, now - self.motion_time))
            self.motion_time = now
            alpha = 1.0 - math.exp(-dt * 24.0)
            values = (self.yaw, self.pitch, self.distance)
            result = tuple(value + (target - value) * alpha for value, target in zip(values, self.motion_target))
            settled = all(abs(value - target) < 0.0005 for value, target in zip(result, self.motion_target))
            self.yaw, self.pitch, self.distance = self.motion_target if settled else result
            if settled:
                self.motion_target = None
            self.update_camera()
            if settled or now - self.last_motion_publish >= 1.0 / 60.0 - 0.001:
                self.last_motion_publish = now
                self.notify()
            if self.motion_target is not None:
                self.motion_task = self.engine.callback(0.0, self.motion_step)
        except Exception:
            self.cancel_motion()
            self.fail('Tank rotation stopped. Close and reopen L4mp Hits.')

        return

    def cancel_motion(self):
        if self.motion_task is not None:
            self.engine.cancelCallback(self.motion_task)
        self.motion_task = self.motion_target = self.motion_time = None
        return

    def reset_camera(self):
        self.cancel_motion()
        self.yaw, self.pitch, self.distance = (0.7, 0.28, 14.0)
        self.update_camera()
        self.notify()
        return

    def projection(self, point):
        geometry = marker(point) if point else None
        if self.closed or self.model is None or geometry is None or not self.owns_camera():
            self.contact.hide()
            return
        component, position, direction = geometry
        anchor = getattr(self, '_l4mp_impact_model', self.model)
        node = anchor.node(component) if anchor is not None else None
        if node is None:
            self.contact.hide()
            return
        from AvatarInputHandler import cameras
        matrix = self.maths.Matrix(node)
        world_contact = matrix.applyPoint(self.maths.Vector3(*position))
        world_direction = matrix.applyVector(self.maths.Vector3(*direction))
        world_direction.normalise()
        self.contact.update(tuple(world_contact), tuple(world_direction), point.get('caliber'), point.get('shell_type'))
        view = self.maths.Matrix(self.camera.matrix)
        view.postMultiply(cameras.getProjectionMatrix())

        def projected(distance):
            local = tuple(p - distance * d for p, d in zip(position, direction))
            world = matrix.applyPoint(self.maths.Vector3(*local))
            return project_world(world)

        def project_world(world):
            clip = view.applyV4Point(self.maths.Vector4(world.x, world.y, world.z, 1.0))
            xy = project_clip((clip.x, clip.y, clip.z, clip.w))
            if xy is not None:
                return [round((xy[0] + 1.0) * 0.5, 6), round((1.0 - xy[1]) * 0.5, 6)]
            return

        end = projected(0.0)
        if end is None:
            return
        start = None
        for length in (4.0, 2.0, 1.0, 0.5, 0.25, 0.125):
            start = projected(length)
            if start is not None:
                break

        trail = None
        if self.contact.added and self.contact.matrix is not None:
            shell_matrix = self.maths.Matrix(self.contact.matrix)
            tail = project_world(shell_matrix.applyPoint(self.maths.Vector3(0.0, 0.0, -0.24)))
            if tail is not None:
                for distance in (2.5, 1.25, 0.625, 0.3125):
                    back = project_world(shell_matrix.applyPoint(self.maths.Vector3(0.0, 0.0, -0.24 - distance)))
                    if back is not None:
                        trail = [
                         back, tail]
                        break

        normal = vector(point.get('normal'))
        world_normal = tuple(matrix.applyVector(self.maths.Vector3(*normal))) if normal is not None else None
        return dict(start=start or end, end=end, trail=trail, poseRecorded=self.pose_recorded, labelVisible=contact_facing(tuple(world_contact), self.eye, tuple(world_direction), world_normal))

    def restore_render(self):
        if not self.allow_camera() or not self.valid_space():
            return
        if self.engine.camera() != self.previous_camera:
            return
        self.engine.worldDrawEnabled(True)
        for system, _, __ in self.camera_systems:
            if getattr(system, '_HangarCameraSystem__isActive', False):
                system.resetCameraTarget(duration=0, resetRotation=True, resetDistance=True)

        return

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.ready = False
        self.cancel_motion()
        self.close_backdrop()
        try:
            self.contact.close()
        except Exception:
            _log.exception('Own contact shell cleanup failed')

        if self.camera_task is not None:
            self.engine.cancelCallback(self.camera_task)
            self.camera_task = None
        self.cancel_load()
        try:
            if self.valid_space():
                self.park_model()
        except Exception:
            _log.exception('Own preview model parking failed')

        try:
            if self.valid_space() and self.native_model is not None:
                self.native_model.visible = self.native_visibility
            if self.valid_space() and self.camera is not None and self.engine.camera() == self.camera:
                self.engine.camera(self.previous_camera)
            self.restore_render()
        except Exception:
            _log.exception('Own review garage rendering restore failed')

        input_restored = False
        for system, rotation, zoom in self.camera_systems:
            try:
                if self.valid_space() and getattr(system, '_HangarCameraSystem__isActive', False):
                    system.enableMovementByMouse(rotation, zoom)
                    input_restored = True
            except Exception:
                _log.exception('Own review garage mouse restore failed')

            try:
                system.onCameraSwitched -= self.camera_switched
            except Exception:
                _log.exception('Own review camera listener cleanup failed')

        self.camera_systems = []
        self.native_model = self.native_visibility = None
        self.previous_camera = None
        self.notify = lambda : None
        _log.info('Own review closed: garage mouse settings restored=%s', input_restored)
        return
