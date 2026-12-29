# coding: utf-8
"""L4mp Hits: Tank / Armor view switch. Uses the game's own Armor Inspector on the garage tank.
For shots you dealt, the garage tank is swapped to the enemy tank while the Armor view is on."""
import logging
_log = logging.getLogger('L4mp.HitsViewer')
_state = {'on': False, 'orig': None}
_ctx = {'session': None}
_swap = {'active': False, 'orig': None, 'orig_type': None, 'cd': None, 'type_id': None, 'phase': None, 'scene': None, 
   'hangar': None, 'unsub': False, 'closing': False, 'enemy': True, 'requested': None, 
   't0': 0.0, 'sent_at': 0.0, 'pose': None, 'key': None}
_poll = {'t': None}
_TIMEOUT = 25.0

def _say(text):
    _log.info(text)
    try:
        session = _ctx.get('session')
        if session is not None:
            session.set_status(text)
    except Exception:
        _log.exception('Armor status failed')




_KINDS = {0: 'HOLLOW_CHARGE', 1: 'HIGH_EXPLOSIVE', 2: 'ARMOR_PIERCING', 3: 'ARMOR_PIERCING_HE', 4: 'ARMOR_PIERCING_CR'}

def _selected_caliber():
    """(event, point) of the selected shot."""
    try:
        sel = _ctx['session'].selection
        event = sel.events[sel.event_index]
        pts = event.get('points') or []
        pt = pts[min(sel.point_index, len(pts) - 1)] if pts else {}
        return (event, pt)
    except Exception:
        return (None, None)




def _tank_descr(name, event, point):
    """Descriptor of tank `name` with the gun and shell that fired the selected shot.
    Scored by caliber, shell kind and effects index recorded with the hit."""
    from items import vehicles as _veh
    from gui.shared.gui_items.Vehicle import Vehicle as _V
    point = point or {}
    event = event or {}
    caliber = point.get('caliber')
    kind = _KINDS.get(point.get('shell_type'))
    effects = event.get('effects_index')
    descr = _V(typeCompDescr=_veh.makeVehicleTypeCompDescrByName(name)).descriptor
    best, best_score = (None, -1)
    for turret in reversed(descr.type.turrets[0]):
        for gun in reversed(turret.guns):
            for index, shot in enumerate(gun.shots):
                try:
                    shell = shot.shell
                    score = 0
                    if caliber and abs(float(shell.caliber) - float(caliber)) < 0.6:
                        score += 4
                    if kind and str(shell.kind) == kind:
                        score += 2
                    if effects is not None and getattr(shell, 'effectsIndex', None) == effects:
                        score += 8
                except Exception:
                    continue

                if score > best_score:
                    best, best_score = (
                     turret, gun, index), score

    if best is None:
        turret = descr.type.turrets[0][-1]
        best = (turret, turret.guns[-1], 0)
    turret, gun, index = best
    if descr.turret.compactDescr != turret.compactDescr:
        descr.installTurret(turret.compactDescr, gun.compactDescr)
    elif descr.gun.compactDescr != gun.compactDescr:
        descr.installComponent(gun.compactDescr)
    try:
        descr.activeGunShotIndex = index
    except Exception:
        pass

    try:
        shell = descr.shot.shell
        _tank_descr.info = '%s %s cal=%s' % (gun.name if hasattr(gun, 'name') else '?', shell.kind, shell.caliber)
    except Exception:
        _tank_descr.info = '?'

    return descr


def _own_shot_params(scene, out):
    """Attacker for the colours. Received hits: garage default attacker. Dealt hits: own gun."""
    from gui.impl.lobby.vehicle_hub.sub_presenters.armor.penetration_utils import setShellParamsFromVehicle
    spaceID = scene.hangar.spaceID
    if _swap['active'] and _swap['enemy']:
        descr = None
        try:
            from l4mp_hits_review_data import own_snapshot
            from items import vehicles as _veh
            from gui.shared.gui_items.Vehicle import Vehicle as _V
            session = _ctx.get('session')
            snap = own_snapshot(session.data) if session is not None else None
            name = (snap or {}).get('tank_type')
            if name:
                event, pt = _selected_caliber()
                descr = _tank_descr(name, event, pt)
                out.append('attacker=battle tank %s %s' % (name, _tank_descr.info))
        except Exception as error:
            _log.exception('Own battle tank failed')
            descr = None
            out.append('battle tank ERR %s' % error)

        if descr is None and _swap['orig'] is not None:
            descr = _swap['orig'].descriptor
            out.append('attacker=garage gun')
        if descr is not None:
            setShellParamsFromVehicle(descr.shot, spaceID)
            return
    try:
        event, pt = _selected_caliber()
        name = (event or {}).get('attacker_tank_type')
        if name and (event or {}).get('relation') == 'incoming':
            descr = _tank_descr(name, event, pt)
            setShellParamsFromVehicle(descr.shot, spaceID)
            out.append('attacker=%s %s' % (name, _tank_descr.info))
            return
    except Exception as error:
        _log.exception('Recorded attacker failed')
        out.append('attacker ERR %s, default' % error)

    from gui.impl.lobby.vehicle_hub.sub_presenters.armor.utils import getArmorInspectorAttackerVehicleConfig
    from gui.shared.gui_items.Vehicle import Vehicle
    entity = scene.hangar.getVehicleEntity()
    level = entity.typeDescriptor.level
    config = getArmorInspectorAttackerVehicleConfig(level)
    vehicle = Vehicle(typeCompDescr=config.compactDescr)
    descr = vehicle.descriptor
    top_turret = descr.type.turrets[0][-1]
    if descr.turret.compactDescr != top_turret.compactDescr:
        descr.installTurret(top_turret.compactDescr, top_turret.guns[-1].compactDescr)
    gun_cd = config.gunCompactDescr
    if gun_cd is None:
        gun_cd = top_turret.guns[-1].compactDescr
    for turret in reversed(descr.type.turrets[0]):
        for gun in turret.guns:
            if gun.compactDescr == gun_cd and descr.gun.compactDescr != gun.compactDescr:
                descr.installComponent(gun.compactDescr)

    descr.activeGunShotIndex = config.activeGunShotIndex
    setShellParamsFromVehicle(descr.shot, spaceID)
    out.append('attacker=%s' % descr.type.name)



def _set_attacker(scene, out):
    try:
        _own_shot_params(scene, out)
    except Exception as error:
        _log.exception('Armor attacker failed')
        out.append('attacker=ERR %s' % error)




def _manager_handlers(attach):
    """The viewer closes itself when the hangar vehicle changes; pause that while we swap."""
    try:
        import l4mp_hits_viewer_base as base
        manager = getattr(base, '_manager', None)
        if manager is None:
            return
        hangar = manager.hangar
        if attach:
            if _swap['unsub']:
                hangar.onVehicleChangeStarted += manager.close_viewer
                hangar.onVehicleChanged += manager.enter
                _swap['unsub'] = False
        elif not _swap['unsub']:
            hangar.onVehicleChangeStarted -= manager.close_viewer
            hangar.onVehicleChanged -= manager.enter
            _swap['unsub'] = True
    except Exception:
        _log.exception('Armor manager handlers failed')




def _remove_inspector(scene):
    try:
        from cgf_components.armor_inspector_component import ArmorInspectorComponent
        entity = (_swap['hangar'] or scene.hangar).getVehicleEntity()
        go = getattr(getattr(entity, 'appearance', None), 'gameObject', None)
        if go is not None:
            comp = go.findWrite(ArmorInspectorComponent)
            if comp is not None:
                comp.fadeOnRemove = False
                go.removeComponent(ArmorInspectorComponent)
    except Exception:
        _log.exception('Armor inspector removal failed')




def _refresh_attacker(scene, out):
    """New shot: set the attacker and re-add the inspector so the colours are recomputed."""
    _set_attacker(scene, out)
    try:
        from cgf_components.armor_inspector_component import ArmorInspectorComponent
        hangar = (_swap['hangar'] if _swap['active'] else None) or scene.hangar
        entity = hangar.getVehicleEntity()
        go = getattr(getattr(entity, 'appearance', None), 'gameObject', None)
        if go is not None:
            comp = go.findWrite(ArmorInspectorComponent)
            if comp is not None:
                comp.fadeOnRemove = False
                go.removeComponent(ArmorInspectorComponent)
            comp = ArmorInspectorComponent()
            comp.showProbability = True
            go.assignComponent(comp)
            out.append('inspector=refreshed')
    except Exception as error:
        _log.exception('Armor inspector refresh failed')
        out.append('inspector refresh ERR %s' % error)




def _match_pose(scene, model, out):
    """Give the garage model the same turret and gun direction as the Tank view."""
    try:
        from gun_rotation_shared import decodeGunAngles
        from gui.simple_turret_rotator import SimpleTurretRotator
        from vehicle_systems.tankStructure import TankNodeNames, TankPartNames
        import Math
        own = scene.model
        if own is not None:
            copied = 0
            for name in (TankPartNames.TURRET, TankNodeNames.GUN_INCLINATION):
                src = own.node(name)
                dst = model.node(name)
                if src is not None and dst is not None:
                    matrix = Math.Matrix()
                    matrix.set(src.localMatrix)
                    dst.localMatrix = matrix
                    copied += 1

            if copied == 2:
                out.append('turret=copied rec=%s ang=%s' % (getattr(scene, 'pose_recorded', None), getattr(scene, 'applied_pose', None)))
                return
        applied = getattr(scene, 'applied_pose', None)
        packed = applied[0] if isinstance(applied, tuple) and applied else None
        vehicle = scene.vehicle
        if getattr(scene, 'pose_recorded', False) and packed is not None:
            yaw, pitch = decodeGunAngles(packed, vehicle.gun.pitchLimits['absolute'])
        else:
            yaw, pitch = (0.0, 0.0)
        rot = SimpleTurretRotator(model, yaw, vehicle.hull.turretPositions[0], vehicle.hull.turretPitches[0])
        _state['rot'] = rot
        node = model.node(TankNodeNames.GUN_INCLINATION)
        if node is None:
            node = model.node(TankPartNames.GUN)
        if node is not None:
            node.localMatrix = _rot_matrix(pitch)
        out.append('turret=ok')
    except Exception as error:
        out.append('turret=ERR %s' % error)




def _rot_matrix(pitch):
    import Math
    return Math.createRotationMatrix((0.0, pitch, 0.0))


def _mat_info(label, m):
    try:
        t = m.translation
        return '%s[y=%.2f p=%.2f r=%.2f t=(%.2f,%.2f,%.2f)]' % (label, m.yaw, m.pitch, m.roll, t.x, t.y, t.z)
    except Exception as error:
        return '%s[ERR %s]' % (label, error)




def _hull_yaw(model):
    """World yaw of the hull node (what is really drawn), or None."""
    try:
        import Math
        from vehicle_systems.tankStructure import TankPartNames
        node = model.node(TankPartNames.HULL)
        if node is None:
            return
        return Math.Matrix(node).yaw
    except Exception:
        return




def _wrap(a):
    import math
    return math.atan2(math.sin(a), math.cos(a))


def _log_matrices(scene, native, own, tag):
    try:
        ent = scene.hangar.getVehicleEntity()
        info = [tag, _mat_info('review', own.matrix) if own is not None else 'review[none]',
         _mat_info('native', native.matrix) if native is not None else 'native[none]',
         'hullYaw review=%s native=%s' % (_hull_yaw(own) if own is not None else None, _hull_yaw(native) if native is not None else None)]
        try:
            info.append('entity yaw=%.2f' % ent.yaw)
        except Exception:
            pass

        _log.info('ARMOR MATRIX ' + (' ').join(info))
    except Exception:
        _log.exception('matrix log failed')




def _node_world(model, name):
    try:
        import Math
        node = model.node(name)
        if node is None:
            return
        return Math.Matrix(node)
    except Exception:
        return




def _force_pose(own, native):
    """Set the drawn turret yaw and gun pitch straight from the Tank view model (no waiting a tick)."""
    try:
        import Math
        from vehicle_systems.tankStructure import TankNodeNames, TankPartNames
        if own is None:
            return
        for name, attr in ((TankPartNames.TURRET, 'yaw'), (TankNodeNames.GUN_INCLINATION, 'pitch')):
            ref = _node_world(own, name)
            node = native.node(name)
            if ref is None or node is None:
                continue
            base = Math.Matrix()
            base.set(node.localMatrix)
            value = getattr(ref, attr)
            m = Math.Matrix()
            if attr == 'yaw':
                m.setRotateYPR((value, base.pitch, base.roll))
            else:
                m.setRotateYPR((base.yaw, value, base.roll))
            m.translation = base.translation
            node.localMatrix = m

    except Exception:
        _log.exception('Armor force pose failed')




def _pose_step(scene, native, holder):
    """Copy the Tank view pose once per shot, then measure the drawn turret and gun and correct them."""
    try:
        import Math
        from vehicle_systems.tankStructure import TankNodeNames, TankPartNames
        own = scene.model
        pose = getattr(scene, 'applied_pose', None)
        if pose != holder.get('pose_done'):
            out = []
            _match_pose(scene, native, out)
            _force_pose(own, native)
            holder['pose_done'] = pose
            holder['pfix'] = 0
            holder['plog'] = None
            return
        if own is None or holder.get('pfix', 0) >= 6:
            return
        info = []
        changed = False
        for name, attr in ((TankPartNames.TURRET, 'yaw'), (TankNodeNames.GUN_INCLINATION, 'pitch')):
            ref = _node_world(own, name)
            cur = _node_world(native, name)
            if ref is None or cur is None:
                continue
            d = _wrap(getattr(ref, attr) - getattr(cur, attr))
            info.append('%s ref=%.2f native=%.2f' % (name, getattr(ref, attr), getattr(cur, attr)))
            if abs(d) > 0.03:
                node = native.node(name)
                base = Math.Matrix()
                base.set(node.localMatrix)
                m = Math.Matrix()
                if attr == 'yaw':
                    m.setRotateYPR((base.yaw + d, base.pitch, base.roll))
                else:
                    m.setRotateYPR((base.yaw, base.pitch + d, base.roll))
                m.translation = base.translation
                node.localMatrix = m
                changed = True

        if changed:
            holder['pfix'] = holder.get('pfix', 0) + 1
            _log.info('ARMOR POSE corrected %s fix=%d' % ((' | ').join(info), holder['pfix']))
        elif holder.get('plog') != tuple(info):
            holder['plog'] = tuple(info)
            _log.info('ARMOR POSE ok %s' % (' | ').join(info))
    except Exception:
        _log.exception('Armor pose step failed')




def _calibrate(scene, native, holder):
    """The drawn hull must face the same way as in the Tank view; correct the yaw if not."""
    try:
        import Math
        ny = _hull_yaw(native)
        if ny is None:
            return
        ry = holder.get('ref')
        if ry is None:
            ry = 0.0
        d = _wrap(ry - ny)
        if abs(d) > 0.05 and holder.get('fix', 0) < 3:
            base = Math.Matrix()
            base.set(native.matrix)
            m = Math.Matrix()
            m.setRotateYPR((base.yaw + d, base.pitch, base.roll))
            m.translation = base.translation
            native.matrix = m
            holder['fix'] = holder.get('fix', 0) + 1
            _log.info('ARMOR CAL corrected ref=%.2f native=%.2f delta=%.2f fix=%d' % (ry, ny, d, holder['fix']))
        elif holder.get('logged') != round(ny, 2):
            holder['logged'] = round(ny, 2)
            _log.info('ARMOR CAL ok ref=%.2f native=%.2f' % (ry, ny))
    except Exception:
        _log.exception('Armor calibrate failed')




def _apply_enemy(scene):
    from cgf_components.armor_inspector_component import ArmorInspectorComponent
    out = ['enemy']
    entity = scene.hangar.getVehicleEntity()
    go = getattr(getattr(entity, 'appearance', None), 'gameObject', None)
    model = getattr(entity, 'model', None)
    own = scene.model
    _swap['cal'] = {'ref': (_hull_yaw(own) if own is not None else None), 'fix': 0}
    if go is None or model is None:
        raise ValueError('enemy go=%s model=%s' % (go is not None, model is not None))
    scene.native_model = model
    matrix = getattr(own, 'matrix', None)
    _log_matrices(scene, model, own, 'enemy-before')
    if matrix is not None:
        model.matrix = matrix
        out.append('moved=matrix')
    _log_matrices(scene, model, own, 'enemy-after')
    _match_pose(scene, model, out)
    _force_pose(own, model)
    model.visible = True
    _swap['pose'] = getattr(scene, 'applied_pose', None)
    _set_attacker(scene, out)
    if not go.hasComponent(ArmorInspectorComponent):
        comp = ArmorInspectorComponent()
        comp.showProbability = True
        go.assignComponent(comp)
        out.append('inspector=added')
    _state['on'] = True
    out.append('model_visible=%s' % getattr(model, 'visible', None))
    out.append('own_visible=%s' % getattr(own, 'visible', None))
    out.append('ents=%s' % _entities_text())
    if own is not None and own is not model:
        own.visible = False
    _start_proj()
    _start_guard()
    _say('ARMOR DIAG ' + (' ').join(out))



def _now():
    import BigWorld
    return BigWorld.time()


def _cancel_poll():
    try:
        if _poll['t'] is not None:
            import BigWorld
            BigWorld.cancelCallback(_poll['t'])
    except Exception:
        pass

    _poll['t'] = None



def _start_poll(delay):
    _cancel_poll()
    try:
        import BigWorld
        _poll['t'] = BigWorld.callback(delay, _tick)
    except Exception:
        _log.exception('Armor poll failed')




def _entity_state():
    entity = _swap['hangar'].getVehicleEntity()
    tid = None
    try:
        tid = entity.typeDescriptor.type.compactDescr
    except Exception:
        pass

    go = getattr(getattr(entity, 'appearance', None), 'gameObject', None)
    model = getattr(entity, 'model', None)
    return (tid, go, model)


def _request(vehicle, type_id):
    _swap['requested'] = type_id
    _swap['sent_at'] = _now()
    _swap['hangar'].updateVehicle(vehicle)



def _send_enemy():
    from gui.shared.gui_items.Vehicle import Vehicle
    _request(Vehicle(strCompactDescr=_swap['cd']), _swap['type_id'])



def _tick():
    """Wait until the garage really shows the wanted tank (no reliance on events), then apply."""
    _poll['t'] = None
    if not _swap['active']:
        return
    scene = _swap['scene']
    phase = _swap['phase']
    try:
        if phase == 'enemy':
            d = scene.vehicle
            if d is not None:
                _swap['cd'] = d.makeCompactDescr()
                _swap['type_id'] = d.type.compactDescr
        tid, go, model = _entity_state()
        now = _now()
        settled = tid is not None and tid == _swap['requested'] and go is not None and model is not None
        if now - _swap['t0'] > _TIMEOUT:
            _say('ARMOR enemy ERR timeout, restoring')
            if phase == 'restore':
                _finish_restore(scene)
            else:
                _end_enemy(scene, False)
            return
        if model is not None and model is not scene.model and phase in ('enemy',
                                                                        'restore') and not settled:
            model.visible = False
        if phase == 'enemy':
            if settled:
                if _swap['requested'] != _swap['type_id']:
                    _send_enemy()
                else:
                    _apply_enemy(scene)
                    _swap['phase'] = 'ready'
                    return
            elif now - _swap['sent_at'] > 4.0 and tid != _swap['type_id']:
                _send_enemy()
        elif phase == 'restore':
            if settled:
                _finish_restore(scene)
                return
            if now - _swap['sent_at'] > 4.0 and tid != _swap['orig_type']:
                _request(_swap['orig'], _swap['orig_type'])
        _start_poll(0.05)
    except Exception as error:
        _log.exception('Armor swap failed')
        _say('ARMOR enemy ERR %s' % error)
        try:
            if phase == 'restore':
                _finish_restore(scene)
            else:
                _end_enemy(scene, False)
        except Exception:
            _log.exception('Armor swap cleanup failed')

    return


def own_visible_hide(scene):
    try:
        if scene.model is not None:
            scene.model.visible = False
    except Exception:
        pass

    return True


def _entities_text():
    try:
        import BigWorld
        found = []
        for entity in BigWorld.entities.values():
            td = getattr(entity, 'typeDescriptor', None)
            model = getattr(entity, 'model', None)
            if td is not None and model is not None:
                found.append('%s:%d' % (td.type.name.split(':')[-1][:10], int(bool(model.visible))))

        return (',').join(found) or 'none'
    except Exception as error:
        return 'ERR %s' % error




_guard = {'t': None}

def _sel_key():
    try:
        sel = _ctx['session'].selection
        return (sel.event_index, sel.point_index)
    except Exception:
        return None




_nguard = {'t': None, 'key': None, 'scene': None}

def _native_tick():
    _nguard['t'] = None
    scene = _nguard['scene']
    if scene is None or not _state['on'] or _swap['active']:
        return
    try:
        key = (
         _sel_key(), getattr(scene, 'applied_pose', None))
        wanted = scene.vehicle.type.compactDescr if scene.vehicle is not None else None
        shown = _entity_state_of(scene.hangar)[0]
        if wanted is not None and shown is not None and shown != wanted:
            _armor_set(scene, False)
            _begin_enemy(scene, _nguard.get('enemy', False))
            return
        if scene.native_model is not None and scene.model is not None and scene.model is not scene.native_model:
            scene.model.visible = False
        native = scene.native_model
        if native is not None:
            native.visible = True
            _calibrate(scene, native, _nguard.setdefault('cal', {'ref': None, 'fix': 0}))
            _pose_step(scene, native, _nguard['cal'])
            if key != _nguard['key']:
                _nguard['key'] = key
                out = []
                _refresh_attacker(scene, out)
                _say('ARMOR DIAG shot ' + (' ').join(out))
    except Exception:
        _log.exception('Armor native guard failed')

    try:
        import BigWorld
        _nguard['t'] = BigWorld.callback(0.1, _native_tick)
    except Exception:
        pass




_ptk = {'t': None, 'sig': None, 'logged': False, 'n': 0, 'ticks': 0, 'none': 0}

def _proj_tick():
    """Armor view: the game's own camera turns the picture, so re-project the hit point every time it moves."""
    _ptk['t'] = None
    _ptk['ticks'] += 1
    if not _state['on']:
        _ptk['sig'] = None
        return
    try:
        import BigWorld
        session = _ctx.get('session')
        scene = getattr(session, 'scene', None) if session is not None else None
        cam = BigWorld.camera()
        if scene is not None and cam is not None and getattr(scene, 'model', None) is not None:
            import Math
            m = Math.Matrix(cam.matrix)
            sig = (tuple(round(v, 5) for axis in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)) for v in m.applyPoint(Math.Vector3(*axis))), _sel_key(), id(scene.model), scene.vehicle.type.compactDescr)
            if not _ptk['logged']:
                _ptk['logged'] = True
                _say('ARMOR CAM same=%s' % (cam == scene.camera))
                _log.info('PROJ start same_cam=%s cam=%s scene_cam=%s' % (cam == scene.camera, type(cam).__name__, type(scene.camera).__name__))
            if sig != _ptk['sig']:
                old = scene.camera
                scene.camera = cam
                try:
                    proj = scene.projection(session.selection.point())
                finally:
                    scene.camera = old

                _ptk['n'] += 1
                if proj is None:
                    _ptk['none'] += 1
                if _ptk['n'] <= 6 or _ptk['n'] % 40 == 0:
                    _log.info('PROJ change #%d none=%d ticks=%d end=%s t=%.3f' % (_ptk['n'], _ptk['none'], _ptk['ticks'], (proj or {}).get('end'), BigWorld.time()))
                session.projection = proj
                session.send()
                if proj is not None:
                    _ptk['sig'] = sig
    except Exception:
        _log.exception('Armor projection tick failed')

    try:
        import BigWorld
        if _state['on']:
            _ptk['t'] = BigWorld.callback(0.0, _proj_tick)
    except Exception:
        pass

    return


def _start_proj():
    if _ptk['t'] is None:
        try:
            import BigWorld
            _ptk['t'] = BigWorld.callback(0.0, _proj_tick)
        except Exception:
            _log.exception('Armor projection start failed')




def _start_native_guard(scene):
    _start_proj()
    _nguard['scene'] = scene
    _nguard['key'] = (_sel_key(), getattr(scene, 'applied_pose', None))
    if _nguard['t'] is None:
        try:
            import BigWorld
            _nguard['t'] = BigWorld.callback(0.1, _native_tick)
        except Exception:
            _log.exception('Armor native guard start failed')




def _start_guard():
    try:
        import BigWorld
        if _guard['t'] is None:
            _guard['t'] = BigWorld.callback(0.1, _guard_tick)
    except Exception:
        _log.exception('Armor guard failed')




def _guard_tick():
    _guard['t'] = None
    if not _swap['active'] or _swap['phase'] != 'ready':
        return
    scene = _swap['scene']
    try:
        d = scene.vehicle if scene is not None else None
        if d is not None and d.makeCompactDescr() != _swap['cd']:
            _begin_enemy(scene, _swap['enemy'])
            return
        native = getattr(scene, 'native_model', None) if scene is not None else None
        if native is not None:
            native.visible = True
            if scene.model is not None and native is not scene.model:
                scene.model.visible = False
            _calibrate(scene, native, _swap.setdefault('cal', {'ref': None, 'fix': 0}))
            _pose_step(scene, native, _swap['cal'])
            _swap['pose'] = getattr(scene, 'applied_pose', None)
            key = _sel_key()
            if key != _swap.get('key'):
                _swap['key'] = key
                out = []
                _refresh_attacker(scene, out)
                _say('ARMOR DIAG shot ' + (' ').join(out))
    except Exception:
        _log.exception('Armor guard failed')

    _start_guard()



def _begin_enemy(scene, enemy=True):
    from CurrentVehicle import g_currentVehicle
    hangar = scene.hangar
    descr = getattr(scene, 'vehicle', None)
    if descr is None:
        _say('ARMOR enemy ERR no descriptor')
        return
    if not hasattr(hangar, 'updateVehicle'):
        _say('ARMOR enemy ERR hangar has no updateVehicle')
        return
    if scene.model is not None:
        scene.model.visible = True
    cd = descr.makeCompactDescr()
    type_id = descr.type.compactDescr
    if not _swap['active']:
        orig = g_currentVehicle.item
        _swap['orig'] = orig
        _swap['orig_type'] = orig.descriptor.type.compactDescr
        _swap['hangar'] = hangar
        _swap['closing'] = False
        _swap['active'] = True
        _manager_handlers(False)
        tid, go, model = (None, None, None)
        try:
            tid, go, model = _entity_state_of(hangar)
        except Exception:
            _log.exception('Armor entity state failed')

        _swap['requested'] = tid
        delay = 0.05
    else:
        delay = 0.4
    _swap['scene'] = scene
    _swap['enemy'] = enemy
    _swap['cd'] = cd
    _swap['type_id'] = type_id
    _swap['phase'] = 'enemy'
    _swap['t0'] = _now()
    _state['on'] = True
    _start_poll(delay)
    return


def _entity_state_of(hangar):
    entity = hangar.getVehicleEntity()
    tid = None
    try:
        tid = entity.typeDescriptor.type.compactDescr
    except Exception:
        pass

    go = getattr(getattr(entity, 'appearance', None), 'gameObject', None)
    return (tid, go, getattr(entity, 'model', None))


def _end_enemy(scene, closing):
    if not _swap['active']:
        return
    _remove_inspector(scene)
    _swap['scene'] = scene
    _swap['phase'] = 'restore'
    _swap['closing'] = closing
    _swap['t0'] = _now()
    tid = None
    try:
        tid = _entity_state_of(_swap['hangar'])[0]
    except Exception:
        pass

    _swap['requested'] = _swap['orig_type']
    if tid != _swap['orig_type']:
        _request(_swap['orig'], _swap['orig_type'])
    _start_poll(0.1)
    return


def _finish_restore(scene):
    _cancel_poll()
    try:
        model = getattr(_swap['hangar'].getVehicleEntity(), 'model', None)
        if model is not None:
            model.visible = bool(_swap['closing'])
            if not _swap['closing']:
                scene.native_model = model
    except Exception:
        _log.exception('Armor restore failed')

    _manager_handlers(True)
    _swap['active'] = False
    _swap['orig'] = None
    _swap['cd'] = None
    _swap['phase'] = None
    _swap['requested'] = None
    _state['on'] = False
    if not _swap['closing']:
        try:
            if scene.model is not None:
                scene.model.visible = True
        except Exception:
            pass

    _say('ARMOR enemy off')



def _armor_set(scene, on, enemy=False):
    """Returns a short diagnostic text (shown on screen)."""
    mismatch = False
    if on and not _swap['active']:
        try:
            from CurrentVehicle import g_currentVehicle
            item = g_currentVehicle.item
            mismatch = item is None or item.intCD != scene.vehicle.type.compactDescr
        except Exception:
            _log.exception('Armor tank check failed')

    if _swap['active'] or mismatch:
        if on:
            _begin_enemy(scene, bool(enemy) or _swap['active'] and _swap['enemy'])
            return 'ARMOR swap start'
        _end_enemy(scene, False)
        return 'ARMOR enemy stop'
    out = []
    entity = scene.hangar.getVehicleEntity()
    appearance = getattr(entity, 'appearance', None)
    game_object = getattr(appearance, 'gameObject', None)
    native = scene.native_model
    out.append('go=%s native=%s' % (game_object is not None, native is not None))
    if game_object is None or native is None:
        return 'ARMOR not available: ' + (' ').join(out)
    from cgf_components.armor_inspector_component import ArmorInspectorComponent
    own = scene.model
    if on:
        _nguard['cal'] = {'ref': (_hull_yaw(own) if own is not None else None), 'fix': 0}
        if own is not None and own is not native:
            own.visible = False
        native.visible = True
        try:
            import Math
            matrix = getattr(own, 'matrix', None)
            if matrix is None:
                out.append('moved=no-matrix')
            else:
                if _state.get('orig') is None:
                    saved = Math.Matrix()
                    saved.set(native.matrix)
                    _state['orig'] = saved
                _log_matrices(scene, native, own, 'native-before')
                native.matrix = matrix
                out.append('moved=matrix')
                _log_matrices(scene, native, own, 'native-after')
        except Exception as error:
            out.append('moved=ERR %s' % error)

        _match_pose(scene, native, out)
        _set_attacker(scene, out)
        try:
            if not game_object.hasComponent(ArmorInspectorComponent):
                comp = ArmorInspectorComponent()
                comp.showProbability = True
                game_object.assignComponent(comp)
                out.append('inspector=added')
            else:
                out.append('inspector=already')
        except Exception as error:
            out.append('inspector=ERR %s' % error)

        _state['on'] = True
        _nguard['enemy'] = bool(enemy)
        _start_native_guard(scene)
    else:
        _nguard['scene'] = None
        try:
            comp = game_object.findWrite(ArmorInspectorComponent)
            if comp is not None:
                comp.fadeOnRemove = False
                game_object.removeComponent(ArmorInspectorComponent)
        except Exception as error:
            out.append('inspector-off=ERR %s' % error)

        try:
            if _state.get('orig') is not None:
                native.matrix = _state['orig']
        except Exception as error:
            out.append('unmove=ERR %s' % error)

        _state['orig'] = None
        try:
            if _state.get('rot') is not None:
                _state['rot'].start(0.0, rotationTime=0.0)
                _state['rot'] = None
        except Exception as error:
            out.append('turret-reset=ERR %s' % error)

        native.visible = False
        if own is not None:
            own.visible = True
        _state['on'] = False
        out.append('off')
    text = 'ARMOR ' + (' ').join(out)
    _log.info(text)
    return text


def _standoff(shell):
    try:
        if not shell.active or shell.pose is None or shell.model is None:
            return
        position, direction, caliber, path = shell.pose
        maths = shell.maths
        point = maths.Vector3(*position)
        d = maths.Vector3(*direction)
        d.normalise()
        size = max(0.6, min(2.2, caliber / 90.0))
        rot = (d.yaw, d.pitch, 0.0)
        center = point - d * (0.205 * size + 0.012)
        shell.matrix.setScale((size, size, size))
        shell.matrix.postMultiply(maths.createRTMatrix(rot, center))
        if shell.trail is not None:
            shell.trail.visible = False
            if False:
                shell.trail_matrix.setScale((1.0, 1.0, (4.0 - 0.41 * size - 0.07) / 2.08))
                shell.trail_matrix.postMultiply(maths.createRTMatrix(rot, point - d * 4.0))
        if not getattr(shell, '_l4mp_test_logged', False):
            shell._l4mp_test_logged = True
            _log.info('L4mp shell 158 V model=%s scale=%.3f trailReady=%s', path, size, shell.trail is not None)
    except Exception:
        _log.exception('L4mp shell 158 placement error')




def _install():
    import l4mp_hits_viewer_base as base_module, l4mp_hits_scene as scene_module
    controller_cls = base_module.HitController
    scene_cls = scene_module.NativeScene
    if getattr(controller_cls, '_l4mp_armor_patched', False):
        return
    original_action = controller_cls.action
    original_loaded = scene_cls.loaded
    original_close = scene_cls.close
    original_projection = scene_cls.projection

    def projection(self, point):
        armor = bool(_state['on'] and _swap.get('phase') != 'restore')
        anchor = self.native_model if armor else self.model
        if armor and _swap['active'] and _swap.get('phase') != 'ready':
            anchor = None
        if getattr(self, '_l4mp_impact_model', None) is not anchor or getattr(self, '_l4mp_impact_armor', None) != armor:
            self.contact.key = None
        self._l4mp_impact_model = anchor
        self._l4mp_impact_armor = armor
        return original_projection(self, point)

    scene_cls.projection = projection
    import l4mp_hits_marker as marker_module
    original_place = marker_module.ContactShell.place

    def place(self, *args, **kwargs):
        result = original_place(self, *args, **kwargs)
        _standoff(self)
        return result

    marker_module.ContactShell.place = place

    def action(self, args):
        name = args.get('action') if hasattr(args, 'get') else None
        if name == 'armor':
            text = 'ARMOR no scene'
            try:
                session = getattr(self, 'session', None)
                _ctx['session'] = session
                scene = getattr(session, 'scene', None)
                if scene is not None:
                    text = _armor_set(scene, args.get('value') == 'on', bool(args.get('enemy')))
            except Exception as error:
                _log.exception('Armor view switch failed')
                text = 'ARMOR FAILED: %s' % error

            try:
                self.session.set_status(text)
            except Exception:
                _log.exception('Armor status failed')

            return
        return original_action(self, args)

    def loaded(self, *args, **kwargs):
        result = original_loaded(self, *args, **kwargs)
        if _state['on'] or _swap['active']:
            try:
                if getattr(self, 'model', None) is not None:
                    self.model.visible = True
                if _swap['active'] and _swap['phase'] in ('enemy', 'ready'):
                    old = getattr(self, 'native_model', None)
                    if old is not None and old is not self.model:
                        old.visible = False
                    _begin_enemy(self, _swap['enemy'])
            except Exception:
                _log.exception('Armor view could not follow the new model')

        return result

    def close(self, *args, **kwargs):
        if _swap['active']:
            try:
                _end_enemy(self, True)
                self.native_model = None
            except Exception:
                _log.exception('Armor enemy could not be switched off')

        elif _state['on']:
            try:
                _armor_set(self, False)
            except Exception:
                _log.exception('Armor view could not be switched off')

            _state['on'] = False
        return original_close(self, *args, **kwargs)

    controller_cls.action = action
    scene_cls.loaded = loaded
    scene_cls.close = close
    controller_cls._l4mp_armor_patched = True
    _log.info('Tank / Armor switch installed')



def init():
    try:
        _install()
    except Exception:
        _log.exception('Tank / Armor switch could not be installed')




def fini():
    pass



_fgn = {'n': 0}

def _fg_log(text):
    _fgn['n'] += 1
    if _fgn['n'] <= 8 or _fgn['n'] % 120 == 0:
        _log.info('FG #%d %s' % (_fgn['n'], text))



def foreground(scene, packet):
    return None


# --- Shell projection and cleanup ---
_base_install = _install
def _release_shell_collision(scene):
    collision = getattr(scene, '_shell_collision', None)
    if collision is not None:
        scene._shell_collision = None
        collision.close()

def _shell_color(scene,packet):
    from AvatarInputHandler import cameras
    s=scene.contact
    s._vmesh=False
    if not packet or not s.active or not s.pose or not s.added or s.model is None:
        return
    math=s.maths
    world=math.Matrix(s.matrix)
    view=math.Matrix(scene.camera.matrix)
    view.postMultiply(cameras.getProjectionMatrix())
    kind=str(s.pose[3]).rsplit('/',1)[-1].split('.')[0].lower()
    if kind not in ('ap','apcr','heat','he'):
        return
    axes=[]
    for xyz in ((0,0,0),(1,0,0),(0,1,0),(0,0,1)):
        p=world.applyPoint(math.Vector3(*xyz))
        c=view.applyV4Point(math.Vector4(p.x,p.y,p.z,1.0))
        axes.append([float(c.x),float(c.y),float(c.w)])
    if axes[0][2]<=0.001:
        return
    packet['mesh160']=[kind,axes]
    s._vmesh=True
    if getattr(s,'_vlast',None)!=(kind,bool(_state['on'])):
        s._vlast=(kind,bool(_state['on']))
        _log.info('L4mp V160 kind=%s armor=%s space=%s',kind,_state['on'],s.space_id)

def _install():
    _base_install()
    import l4mp_hits_scene
    cls = l4mp_hits_scene.NativeScene
    if getattr(cls, '_shell_color_installed', False):
        return
    previous = cls.projection
    previous_close = cls.close
    def projection(scene, point):
        packet = previous(scene,point)
        try:
            _shell_color(scene,packet)
        except Exception:
            if not getattr(scene,'_shell_color_error',False):
                scene._shell_color_error=True
                _log.exception('Battle Hits shell colour visibility failed')
        return packet
    def close(scene,*args,**kwargs):
        try:
            _release_shell_collision(scene)
        finally:
            return previous_close(scene,*args,**kwargs)
    cls.projection = projection
    cls.close = close
    cls._shell_color_installed = True


# --- Synchronize the world model and projected shell ---
_install_with_shell_mesh = _install


def _sync_world_shell(contact):
    contact._l4mp_armor_overlay_only = False
    if contact.added and contact.model is not None and contact.active:
        contact.model.visible = not getattr(contact,"_vmesh",False)

def _install():
    _install_with_shell_mesh()
    from l4mp_hits_marker import ContactShell
    from l4mp_hits_scene import NativeScene

    if getattr(NativeScene, '_l4mp_armor_overlay_only_installed', False):
        return
    previous_projection = NativeScene.projection
    previous_place = ContactShell.place

    def place(contact, *args, **kwargs):
        result = previous_place(contact, *args, **kwargs)
        _sync_world_shell(contact)
        return result

    def projection(scene, *args, **kwargs):
        # Use the same Armor/return-to-Tank state as the existing projection.
        # Keep the attached model's matrix for the shell overlay and trajectory.
        contact = scene.contact
        armor = bool(_state['on'] and _swap.get('phase') != 'restore')
        contact._l4mp_armor_overlay_only = armor
        try:
            return previous_projection(scene, *args, **kwargs)
        finally:
            _sync_world_shell(contact)

    ContactShell.place = place
    NativeScene.projection = projection
    NativeScene._l4mp_armor_overlay_only_installed = True


# --- Foreground and armor projection ---
def _textured_foreground(scene,packet):
    return None

_install_armor_overlay = _install

def _install():
    _install_armor_overlay()
    from l4mp_hits_scene import NativeScene
    if getattr(NativeScene, '_l4mp_textured_foreground_installed', False):
        return
    previous = NativeScene.projection

    def projection(scene, *args, **kwargs):
        shell = scene.contact
        armor = bool(_state['on'] and _swap.get('phase') != 'restore')
        packet = previous(scene, *args, **kwargs)
        foreground = None
        try:
            if armor:
                foreground = _textured_foreground(scene, packet)
                if foreground is not None:
                    packet['texturedShell'] = foreground
        except Exception:
            if not getattr(scene, '_l4mp_textured_foreground_error', False):
                scene._l4mp_textured_foreground_error = True
                _log.exception('Textured Armor shell projection failed')
        finally:
            shell._l4mp_armor_overlay_only = foreground is not None
            _sync_world_shell(shell)
        return packet

    NativeScene.projection = projection
    NativeScene._l4mp_textured_foreground_installed = True
