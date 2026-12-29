# -*- coding: utf-8 -*-
"""Own local hit observer for Training and Random Battles, including replays.

Observes the existing native decoder result inside own-related shot callbacks.
Never calls collision tracing/decoding a second time and never changes results.
"""
from __future__ import print_function
import json
import logging
import os
import time
import uuid
from l4mp_hits_data import Capture,number,integer,vector,vehicle_snapshot,points_snapshot,text,fatal_hit_snapshot
from l4mp_hits_store import save

_log=logging.getLogger('L4mp.Hits')
_CONFIG=os.path.join('mods','configs','l4mp','hits_recorder.json')
_FOLDER=os.path.join('mods','configs','l4mp','hits')
_hooks=[]
_frames=[]
_capture=None
_capture_key=None
_path=None
_saved_revision=-1
_timer=None
_start_timer=None
_start_attempts=0
_events=None
_last_error=None
_active=False
_options=dict(enabled=True,recordReplays=True,maxHits=1000)

def _failure(where):
    global _last_error
    if _last_error!=where:
        _last_error=where;_log.exception('Hit capture skipped at %s; native game retained',where)

def _flush():
    global _timer,_saved_revision
    _timer=None
    if _capture is None or _capture.revision==_saved_revision:return True
    try:
        save(_path,_capture.snapshot())
        _saved_revision=_capture.revision
        return True
    except Exception:_failure('local save');return False

def _schedule():
    global _timer
    if _timer is None:
        import BigWorld
        _timer=BigWorld.callback(2.,_flush)

def _close(*args):
    global _capture,_capture_key,_path,_saved_revision,_timer,_start_timer
    if _start_timer is not None:
        import BigWorld
        BigWorld.cancelCallback(_start_timer);_start_timer=None
    if _timer is not None:
        import BigWorld
        BigWorld.cancelCallback(_timer);_timer=None
    if _capture is not None:
        _capture.close()
        if _flush():
            _log.info('Saved private hit capture: %d native events (%s)',len(_capture.events),_path)
    _capture=None;_capture_key=None;_path=None;_saved_revision=-1

def _context(vehicle,attacker):
    """Read only the current own vehicle and a callback already received by it."""
    if not _active:return None
    import BigWorld
    import BattleReplay
    from constants import ARENA_BONUS_TYPE
    avatar=BigWorld.player()
    arena=getattr(avatar,'arena',None)
    if arena is None or not getattr(vehicle,'isStarted',False):return None
    replay=bool(BattleReplay.g_replayCtrl.isPlaying)
    if replay:
        if not _options['recordReplays'] or BattleReplay.g_replayCtrl.isTimeWarpInProgress:return None
    bonus_type=getattr(arena,'bonusType',None)
    if bonus_type not in (ARENA_BONUS_TYPE.TRAINING,ARENA_BONUS_TYPE.REGULAR):return None
    own_id=integer(getattr(avatar,'playerVehicleID',None))
    target=integer(getattr(vehicle,'id',None));attacker=integer(attacker)
    if own_id is None or target is None or target==attacker:return None
    relation='incoming' if target==own_id else 'outgoing' if attacker==own_id else None
    if relation is None:return None
    return dict(key=(id(arena),own_id,replay),own_id=own_id,target=target,attacker=attacker,
                relation=relation,replay=replay,arena=arena,
                battle_mode='training' if bonus_type==ARENA_BONUS_TYPE.TRAINING else 'regular')


def _start_capture():
    """Bounded battle-entry wait, so even a zero-hit battle stays in history."""
    global _start_timer,_start_attempts
    _start_timer=None
    if not _active:return
    import BigWorld
    avatar=BigWorld.player()
    arena=getattr(avatar,'arena',None)
    own_id=integer(getattr(avatar,'playerVehicleID',None))
    try:
        vehicle=BigWorld.entity(own_id) if own_id is not None else None
        if arena is not None and vehicle is not None and getattr(vehicle,'isStarted',False):
            context=_context(vehicle,0)
            if context is not None:
                _ensure(context)
                _schedule()
            return
    except Exception:
        _failure('battle entry snapshot')
        return
    if _start_attempts<120:
        _start_attempts+=1
        _start_timer=BigWorld.callback(.25,_start_capture)


def _on_avatar(*args):
    global _start_attempts
    _close()
    _start_attempts=0
    _start_capture()

def _ensure(context):
    global _capture,_capture_key,_path,_saved_revision
    if _capture_key==context['key'] and _capture is not None:return _capture
    _close()
    arena=context['arena'];kind=getattr(arena,'arenaType',None)
    import BigWorld
    try:
        own=BigWorld.entity(context['own_id'])
    except (AttributeError,TypeError):own=None
    metadata=dict(mode=('replay_' if context['replay'] else 'live_')+context['battle_mode'],
                  arena_id=integer(getattr(arena,'arenaUniqueID',None)),
                  map=text(getattr(kind,'geometryName',None)),
                  own_entity_id=context['own_id'],
                  own_vehicle=vehicle_snapshot(own) if own is not None else {},
                  created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
                  observer_version='0.1.5',scope='only_own_related_native_callbacks')
    _capture=Capture(metadata,_options['maxHits']);_capture_key=context['key'];_saved_revision=-1
    filename=time.strftime('%Y%m%d_%H%M%S',time.gmtime())+'_'+uuid.uuid4().hex[:10]+'.json'
    _path=os.path.join(_FOLDER,filename)
    return _capture

def _begin(vehicle,attacker,effects,damage,factor,installation,kind):
    try:
        context=_context(vehicle,attacker)
        if context is None:return None
        owner=_ensure(context)
        import BigWorld
        record=dict(kind=kind,relation=context['relation'],client_time=number(BigWorld.time()),
                    attacker_entity_id=context['attacker'],target=vehicle_snapshot(vehicle),
                    effects_index=integer(effects),damage=number(damage),
                    damage_factor=number(factor),gun_installation=integer(installation))
        if context['relation'] == 'incoming' and context['attacker']:
            vehicles = getattr(context['arena'], 'vehicles', {})
            attacker_info = vehicles.get(context['attacker']) or {}
            descriptor = attacker_info.get('vehicleType')
            tank_type = text(getattr(getattr(descriptor, 'type', None), 'name', None))
            if tank_type:
                record['attacker_tank_type'] = tank_type
        return dict(owner=owner,record=record,candidates=[],decoder_calls=0)
    except Exception:_failure('event begin');return None

def _decoded(frame,result,collisions):
    try:
        from constants import VEHICLE_HIT_EFFECT
        copied=points_snapshot(result,VEHICLE_HIT_EFFECT.RICOCHETS,VEHICLE_HIT_EFFECT.PIERCED_HITS)
        try:
            from l4mp_hits_recorded_armor import add_armor
            add_armor(frame['vehicle'],collisions,result,copied)
        except Exception:_failure('contact armor')
        try:
            from l4mp_hits_shell_grade import record_grade
            record_grade(frame['record'],copied,frame['prefab_effect'])
        except Exception:_failure('shell grade')
        frame['decoder_calls']+=1
        if copied and copied not in frame['candidates'] and len(frame['candidates'])<3:
            frame['candidates'].append(copied)
    except Exception:_failure('native result copy')

def _finish(frame):
    if frame is None:return
    try:
        if frame['owner'] is not _capture:return
        record=frame['record']
        if record['kind']=='shot':
            candidates=frame['candidates']
            record['decoder_calls']=frame['decoder_calls']
            single=len(candidates)==1
            points=candidates[0] if single else []
            valid=[p for p in points if p.get('position') is not None and p.get('direction') is not None]
            record['geometry_status']=('available' if len(valid)==len(points) and valid else
                'partial' if valid else 'conflicting_results' if len(candidates)>1 else 'unavailable')
            record['points']=points
            if len(candidates)>1:record['candidates']=candidates
        _capture.add(record);_schedule()
    except Exception:_failure('event finish')

def _install_death_cam_observer():
    try:
        from KillCamDataComponent import KillCamDataComponent
        from constants import KILL_CAM_STATUS_CODE
        import BigWorld
        import BattleReplay
        name = 'set_capturedKillCamData'
        original = getattr(KillCamDataComponent, name)

        def observe(component, *args, **kwargs):
            result = original(component, *args, **kwargs)
            try:
                if not _active or _capture is None:
                    return result
                avatar = BigWorld.player()
                own_id = getattr(avatar, 'playerVehicleID', None)
                replay = BattleReplay.g_replayCtrl
                key = (id(getattr(avatar, 'arena', None)), own_id, bool(replay.isPlaying))
                if key == _capture_key and not (replay.isPlaying and replay.isTimeWarpInProgress):
                    vehicle = BigWorld.entity(own_id)
                    if component is not getattr(vehicle, 'killCamData', None):
                        return result
                    hit = fatal_hit_snapshot(component.capturedKillCamData, KILL_CAM_STATUS_CODE.SUCCESS)
                    if _capture.set_fatal_hit(hit):
                        _schedule()
                        _log.info('Saved Death Cam figures for own fatal hit in the active capture')
            except (AttributeError, KeyError, TypeError, ValueError):
                # Incomplete or unsupported Death Cam payload.
                pass
            except Exception:
                _failure('Death Cam figures')
            return result

        setattr(KillCamDataComponent, name, observe)
        _hooks.append((KillCamDataComponent, name, original, observe))
    except (ImportError, AttributeError, TypeError):
        _log.debug('Death Cam observer unavailable; ordinary hit history active')
    except Exception:
        _failure('Death Cam observer installation')


def init():
    global _events,_active
    if _hooks:return
    try:
        with open(_CONFIG,'rb') as stream:raw=json.loads(stream.read().decode('utf-8-sig'))
        if isinstance(raw,dict):
            for name in ('enabled','recordReplays'):
                if isinstance(raw.get(name),bool):_options[name]=raw[name]
            maximum=integer(raw.get('maxHits',1000))
            if maximum is not None:_options['maxHits']=max(1,min(maximum,5000))
    except (IOError,ValueError):pass
    if not _options['enabled']:return
    from Vehicle import Vehicle
    from VehicleEffects import DamageFromShotDecoder
    from PlayerEvents import g_playerEvents
    shot_original=Vehicle.showDamageFromShot
    explosion_original=Vehicle.showDamageFromExplosion
    decoder_original=DamageFromShotDecoder.__dict__.get('parseHitPoints')
    if not isinstance(decoder_original,classmethod):
        _log.warning('Native decoder descriptor differs; hit recorder not installed')
        return

    def shot(vehicle,attackerID,hitPoints,effectsIndex,prefabEffIndex,damage,damageFactor,
             lastMaterialIsShield,shellVelocity,gunInstallationIndex):
        frame=_begin(vehicle,attackerID,effectsIndex,damage,damageFactor,gunInstallationIndex,'shot')
        if frame is not None:
            frame['vehicle']=vehicle
            frame['prefab_effect']=integer(prefabEffIndex)
            frame['record']['last_material_is_shield']=bool(lastMaterialIsShield)
            frame['record']['shell_velocity']=vector(shellVelocity)
            frame['record']['native_velocity_scalar']=number(shellVelocity)
        _frames.append(frame)
        try:
            return shot_original(vehicle,attackerID,hitPoints,effectsIndex,prefabEffIndex,
                                 damage,damageFactor,lastMaterialIsShield,shellVelocity,gunInstallationIndex)
        except Exception:
            if frame is not None:frame['record']['native_callback_failed']=True
            raise
        finally:
            _frames.pop();_finish(frame)

    def decoder(cls,hitPoints,collisionComponent):
        result=decoder_original.__get__(None,cls)(hitPoints,collisionComponent)
        if _active and _frames and _frames[-1] is not None:_decoded(_frames[-1],result,collisionComponent)
        return result

    def explosion(vehicle,attackerID,center,effectsIndex,damage,damageFactor,gunInstallationIndex):
        frame=_begin(vehicle,attackerID,effectsIndex,damage,damageFactor,gunInstallationIndex,'explosion')
        if frame is not None:
            frame['record']['explosion_center']=vector(center)
            frame['record']['coordinate_frame']='native_world'
        try:return explosion_original(vehicle,attackerID,center,effectsIndex,damage,damageFactor,gunInstallationIndex)
        finally:_finish(frame)

    try:
        for owner,name,original,replacement,installed in (
                (Vehicle,'showDamageFromShot',shot_original,shot,shot),
                (Vehicle,'showDamageFromExplosion',explosion_original,explosion,explosion),
                (DamageFromShotDecoder,'parseHitPoints',decoder_original,decoder,classmethod(decoder))):
            _hooks.append((owner,name,original,replacement));setattr(owner,name,installed)
        _events=g_playerEvents
        _events.onAvatarBecomePlayer += _on_avatar
        _events.onAvatarBecomeNonPlayer += _close
        _active=True
        _install_death_cam_observer()
        _log.info('Own hit recorder 0.1.5 ready: collision armor and identified shell grades')
    except Exception:
        _failure('hook installation');fini()

def fini():
    global _events,_active
    _active=False
    _close()
    if _events is not None:
        for event,callback in ((_events.onAvatarBecomePlayer,_on_avatar),(_events.onAvatarBecomeNonPlayer,_close)):
            try:event -= callback
            except (ValueError,KeyError):pass
        _events=None
    for owner,name,original,replacement in reversed(_hooks):
        current=getattr(owner,name)
        if getattr(current,'im_func',current) is replacement:setattr(owner,name,original)
    del _hooks[:]
