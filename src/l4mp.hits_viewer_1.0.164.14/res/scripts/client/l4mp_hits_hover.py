# -*- coding: utf-8 -*-
"""L4mp Hits 1.0.156: cursor armour hover also works in the Armor view.

The original hover module is kept unchanged as l4mp_hits_hover_orig.
Only the preview collision model is replaced: in the Armor view our own
review model is hidden and the game's own tank (scene.native_model) is the
visible one, so the cursor ray is traced against the visible tank.
Everything else (ray, layers, material lookup, report) is the original code.
"""
import logging

import l4mp_hits_hover_orig as _o
# PreviewCollision stays the ORIGINAL class: mod_l4mp_hits_armor imports it for the shell
# collision and assigns .model on it. Only the cursor hover uses CursorCollision below.
from l4mp_hits_hover_orig import inspect, find_material, release, PreviewCollision
from l4mp_hits_hover_orig import report as _orig_report

_log = logging.getLogger('L4mp.HitsViewer')
_STALE = object()


def _armor_on(native):
    """True only while the Armor view is really on (game tank visible, review tank hidden)."""
    import sys
    for name in ('gui.mods.mod_l4mp_hits_armor', 'mod_l4mp_hits_armor'):
        mod = sys.modules.get(name)
        if mod is None:
            continue
        try:
            st = getattr(mod, '_state', None)
            sw = getattr(mod, '_swap', None)
            if st is not None and sw is not None:
                return bool(st.get('on') or sw.get('active'))
        except Exception:
            pass
    try:
        return bool(native.visible)
    except Exception:
        return False


def _visible_model(scene):
    """The tank the player actually sees: game tank in Armor view, else review model."""
    native = getattr(scene, 'native_model', None)
    if native is not None and _armor_on(native):
        return native
    return scene.model


class CursorCollision(object):
    def __init__(self, scene):
        from vehicle_systems import model_assembler
        self.engine = scene.engine
        self.space = scene.space.id
        self._scene = scene
        self._review = scene.model
        self._src = _visible_model(scene)
        self.vehicle = scene.vehicle
        self.object = None
        self.component = None
        self.task = None
        self.closed = False
        self.used_native = self._src is not self._review
        assembler = model_assembler.prepareCollisionAssembler(self.vehicle, False, self.space)
        self.task = self.engine.loadResourceListBG((assembler,), self.loaded)

    @property
    def model(self):
        # report() recreates the collision when collision.model is not scene.model.
        # Returning a sentinel when the visible tank changed (Tank <-> Armor) forces that.
        try:
            if _visible_model(self._scene) is not self._src:
                return _STALE
        except Exception:
            return _STALE
        return self._review

    def loaded(self, refs):
        self.task = None
        if self.closed:
            return
        try:
            if refs.failedIDs:
                raise RuntimeError('Preview collision resources did not load')
            import CGF
            queue = CGF.CommandQueue(self.space)
            self.object = queue.createGameObject('L4mp.BattleHits.CursorCollision')
            queue.createComponent(self.object, self.engine.CollisionComponent, self.space,
                                  refs['collisionAssembler'])
            self.object.activate()
        except Exception:
            self.close()
            _log.exception('Battle Hits preview collision initialization failed')

    def _parts(self, model):
        from vehicle_systems.tankStructure import TankPartNames
        parts = [(0, model.matrix)]
        for index, part in enumerate(TankPartNames.ALL[1:], 1):
            name = TankPartNames.getActualNodeNameByPartName(part)
            node = model.node(name)
            if node is None and name != part:
                node = model.node(part)
            if node is None:
                raise RuntimeError('Missing preview collision node: ' + part)
            parts.append((index, node))
        for index, _ in enumerate(self.vehicle.chassis.trackPairs[1:], len(TankPartNames.ALL)):
            parts.append((index, model.matrix))
        return parts

    def ready(self):
        if self.closed or self.object is None or not self.object.valid:
            return False
        if self.component is None:
            from vehicle_systems.tankStructure import ColliderTypes
            component = self.object.findWrite(self.engine.CollisionComponent)
            if not component:
                return False
            try:
                parts = self._parts(self._src)
            except Exception:
                if self._src is self._review:
                    raise
                # the game's tank has no matching nodes: fall back to the review model
                _log.info('Battle Hits hover: game tank nodes missing, using review model')
                self._src = self._review
                self.used_native = False
                parts = self._parts(self._review)
            component.connect(2147483646, ColliderTypes.VEHICLE_COLLIDER, tuple(parts))
            self.component = component
            _log.info('Battle Hits hover: collision ready on %s model',
                      'game (Armor view)' if self.used_native else 'review')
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


# ---------------------------------------------------------------------------
# 1.0.156: Armor view reads the tank exactly like Wargaming's own armor inspector:
#   cursor ray -> the game tank's own appearance.collisions.collideAllWorld
#   -> WG getMatinfo / getMaterialsAtCursor (layers, screen/hull/chassis names, angles)
#   -> WG calculatePenetrationInfo with the shell params of the recorded shot
#      (AP/APCR normalization, ricochet, HEAT jet loss, HE shield rules, random sigma).
# Our own collision object is not used for this. If anything is missing, the old path runs.
# ---------------------------------------------------------------------------
_wg = {'params': None, 'hooked': False, 'ok_logged': False, 'err_logged': False}


def _hook_shell_params():
    """Remember the ShellParams that mod_l4mp_hits_armor builds for the current shot."""
    if _wg['hooked']:
        return
    try:
        from gui.impl.lobby.vehicle_hub.sub_presenters.armor import penetration_utils as pu
        orig = pu.setShellParamsFromVehicle
        if getattr(orig, '_l4mp_hook', False):
            _wg['hooked'] = True
            return

        def wrapped(shot, spaceID):
            result = orig(shot, spaceID)
            _wg['params'] = result
            return result
        wrapped._l4mp_hook = True
        pu.setShellParamsFromVehicle = wrapped
        _wg['hooked'] = True
    except Exception:
        _log.exception('Battle Hits hover: shell params hook failed')


def _part_name(tag):
    """VehicleArmorTags.SCREEN / 'screen' -> 'screen'."""
    value = getattr(tag, 'value', tag)
    text = str(getattr(tag, 'name', None) or value)
    return text.split('.')[-1].lower()


def _armor_mod():
    import sys
    for name in ('gui.mods.mod_l4mp_hits_armor', 'mod_l4mp_hits_armor'):
        mod = sys.modules.get(name)
        if mod is not None:
            return mod
    return None


_tv = {'key': None, 'params': None, 'err': False}


def _tank_view_params(scene):
    """Shell params of the selected hit, built by the same code the Armor view uses."""
    mod = _armor_mod()
    if mod is None:
        return None
    event, point = mod._selected_caliber()
    key = str(event) + str(point)
    if key == _tv['key'] and _tv['params'] is not None:
        return _tv['params']
    state = mod._swap
    saved = (state.get('active'), state.get('enemy'))
    before = _wg['params']
    _wg['params'] = None
    try:
        if (event or {}).get('relation') == 'outgoing':
            state['active'] = True
            state['enemy'] = True
        mod._own_shot_params(scene, [])
    finally:
        state['active'], state['enemy'] = saved
    params = _wg['params']
    if params is None:
        _wg['params'] = before
        return None
    _wg['params'] = before
    _tv['key'] = key
    _tv['params'] = params
    return params


def _tank_view_extras(collision, x, y, ray_from_screen, result):
    """Tank view: Wargaming screen label + Wargaming penetration chance on our own collision."""
    from gui.impl.lobby.vehicle_hub.sub_presenters.armor import utils as au
    from gui.impl.lobby.vehicle_hub.sub_presenters.armor import penetration_utils as pu
    from vehicle_systems.tankStructure import TankPartNames
    direction, start = ray_from_screen(2.0 * x - 1.0, 1.0 - 2.0 * y)
    direction.normalise()
    end = start + direction * _o._RAY_LENGTH
    raw = collision.component.collideAllWorld(start, end)
    if not raw:
        return result
    parts = TankPartNames.ALL
    results = []
    spaced = []
    seen = set()
    for dist, cosine, material_id, index in sorted(raw, key=lambda hit: hit[0]):
        part, material = _o.find_material(collision, parts, index, material_id)
        results.append(au.SegmentCollisionResultExt(dist, cosine, material, index))
        # same filtering as the original layer loop, to know which layers are screens
        if _o.finite(dist, _o._RAY_LENGTH) is None or dist < 0 or (index, material_id) in seen:
            continue
        if material is None:
            continue
        armor = _o.finite(getattr(material, 'armor', None), 10000)
        if armor is None or armor < 0:
            break
        spaced.append(getattr(material, 'vehicleDamageFactor', 1) == au.SPACED_ARMOR_DAMAGE_FACTOR)
        if getattr(material, 'vehicleDamageFactor', 0) > 0:
            break
        if getattr(material, 'collideOnceOnly', False):
            seen.add((index, material_id))
    layers = result.get('layers') or []
    if len(spaced) == len(layers):
        for layer, is_screen in zip(layers, spaced):
            if is_screen:
                layer['part'] = 'screen'
    params = _tank_view_params(collision._scene)
    if params is not None:
        info = pu.calculatePenetrationInfo(params, results)
        if info is not None:
            rt = str(getattr(getattr(info, 'resultType', None), 'name', '')).upper()
            result['penChance'] = float(info.chance)
            result['penType'] = ('ricochet' if 'RICOCHET' in rt else
                                 'noDamage' if ('NO_DAMAGE' in rt or 'NODAMAGE' in rt) else 'penetration')
            if not _tv['err']:
                _tv['err'] = True
                _log.info('Battle Hits hover: Wargaming penetration chance in Tank view (%s %s%%)',
                          result['penType'], result['penChance'])
    return result


def _wg_inspect(collision, x, y, ray_from_screen):
    params = _wg['params']
    if params is None or not getattr(collision, 'used_native', False):
        return None
    from gui.impl.lobby.vehicle_hub.sub_presenters.armor import utils as au
    from gui.impl.lobby.vehicle_hub.sub_presenters.armor import penetration_utils as pu
    scene = collision._scene
    entity = scene.hangar.getVehicleEntity()
    collisions = entity.appearance.collisions
    ray, start = ray_from_screen(2.0 * x - 1.0, 1.0 - 2.0 * y)
    ray.normalise()
    end = start + ray * au.COLLISION_RAY_LENGTH
    raw = collisions.collideAllWorld(start, end)
    if not raw:
        return None
    wheeled = entity.typeDescriptor.type.isWheeledVehicle
    results = []
    for dist, cosine, kind, index in sorted(raw, key=lambda hit: hit[0]):
        mat = au.getMatinfo(entity, index, kind, wheeled)
        results.append(au.SegmentCollisionResultExt(dist, cosine, mat, index))
    mats = au.getMaterialsAtCursor(entity, results, params)
    if not mats:
        return None
    stacked = au.stackMaterials(mats, entity.typeDescriptor.level)
    info = pu.calculatePenetrationInfo(params, results)
    nominal = float(sum(round(m.nominalArmor) for m in mats))
    effective = float(sum(m.resArmor for m in mats))
    layers = [dict(part=_part_name(m.partName), nominal=float(round(m.nominalArmor)),
                   angle=float(m.viewAngle), effective=float(m.resArmor),
                   spaced=bool(m.isSpacedArmor), count=int(getattr(m, 'count', 1) or 1))
              for m in stacked]
    pen_type = None
    chance = None
    if info is not None:
        chance = float(info.chance)
        rt = getattr(info, 'resultType', None)
        pen_type = str(getattr(rt, 'name', rt)).upper()
        if 'RICOCHET' in pen_type:
            pen_type = 'ricochet'
        elif 'NO_DAMAGE' in pen_type or 'NODAMAGE' in pen_type:
            pen_type = 'noDamage'
        else:
            pen_type = 'penetration'
    if not _wg['ok_logged']:
        _wg['ok_logged'] = True
        _log.info('Battle Hits hover: Wargaming armor pipeline in use (layers=%d pen=%s)',
                  len(layers), pen_type)
    return dict(wg=True, layers=layers, nominal=nominal, effective=effective,
                angle=float(mats[-1].viewAngle), penType=pen_type, penChance=chance,
                complete=True)


def _inspect_v155(collision, x, y, ray_from_screen):
    try:
        result = _wg_inspect(collision, x, y, ray_from_screen)
        if result is not None:
            return result
    except Exception:
        if not _wg['err_logged']:
            _wg['err_logged'] = True
            _log.exception('Battle Hits hover: Wargaming armor pipeline failed, using old path')
    result = _o.inspect_orig_l4mp(collision, x, y, ray_from_screen)
    if result is None or getattr(collision, 'used_native', False):
        return result
    try:
        return _tank_view_extras(collision, x, y, ray_from_screen, result)
    except Exception:
        if not _wg.get('tv_err_logged'):
            _wg['tv_err_logged'] = True
            _log.exception('Battle Hits hover: Tank view Wargaming extras failed')
        return result


_hook_shell_params()
if not hasattr(_o, 'inspect_orig_l4mp'):
    _o.inspect_orig_l4mp = _o.inspect
_o.inspect = _inspect_v155


# report() (original module) looks PreviewCollision up in its own globals: swap it there only.
_o.PreviewCollision = CursorCollision


# ---------------------------------------------------------------------------
# Pre-warm: build the cursor collision as soon as the visible tank changes
# (new shot / Armor view swap) instead of waiting for the next mouse move.
# The collision is still rebuilt for every new tank, so turret and gun
# directions stay correct.
# ---------------------------------------------------------------------------
_watch = {'ctl': None, 'cb': None, 'failed': False}


def _scene_ready(ctl):
    try:
        scene = ctl.session.scene
        if (not scene.closed and scene.model is not None and scene.vehicle is not None
                and scene.owns_camera()):
            return scene
    except Exception:
        pass
    return None


def _prewarm_tick():
    _watch['cb'] = None
    ctl = _watch['ctl']
    try:
        if ctl is None or not ctl.alive or not ctl.started:
            _watch['ctl'] = None
            return
        scene = _scene_ready(ctl)
        if scene is not None:
            collision = getattr(ctl, '_cursor_collision', None)
            if collision is None or collision.model is not scene.model:
                release(ctl)
                collision = CursorCollision(scene)
                ctl._cursor_collision = collision
            collision.ready()
    except Exception:
        if not _watch['failed']:
            _watch['failed'] = True
            _log.exception('Battle Hits hover pre-warm failed')
    import BigWorld
    _watch['cb'] = BigWorld.callback(0.1, _prewarm_tick)


def _prewarm_start(ctl):
    if _watch['ctl'] is ctl and _watch['cb'] is not None:
        return
    import BigWorld
    if _watch['cb'] is not None:
        try:
            BigWorld.cancelCallback(_watch['cb'])
        except Exception:
            pass
    _watch['ctl'] = ctl
    _watch['cb'] = BigWorld.callback(0.1, _prewarm_tick)


def report(controller, args):
    _hook_shell_params()
    try:
        _prewarm_start(controller)
    except Exception:
        pass
    return _orig_report(controller, args)
