# -*- coding: utf-8 -*-
"""Bounded, JSON-safe copies of native client hit results. No game imports."""
import base64
import math

def number(value, limit=10000000):
    if isinstance(value,bool):return None
    try:value=float(value)
    except (TypeError,ValueError,OverflowError):return None
    if math.isnan(value) or math.isinf(value) or abs(value)>limit:return None
    return value

def integer(value):
    if isinstance(value,(int,long)) and not isinstance(value,bool):
        return int(value) if abs(value)<=10**20 else None
    result=number(value,10**20)
    return int(result) if result is not None and result==int(result) else None

def vector(value):
    if value is None:return None
    try:values=[number(value[i]) for i in range(3)]
    except (TypeError,IndexError,AttributeError):return None
    return [round(v,8) for v in values] if all(v is not None for v in values) else None

def text(value):
    if isinstance(value,basestring):return value[:128]
    return None

def scalar(value):
    return text(value) if isinstance(value,basestring) else integer(value)

def vehicle_snapshot(vehicle):
    """Only tank/model fields: no names, accounts, outfits, chat or inventory."""
    result={'entity_id':integer(getattr(vehicle,'id',None))}
    descriptor=getattr(vehicle,'typeDescriptor',None)
    if descriptor is not None:
        kind=getattr(descriptor,'type',None)
        result['tank_id']=integer(getattr(kind,'compactDescr',None))
        result['tank_type']=text(getattr(kind,'name',None))
        try:
            compact=descriptor.makeCompactDescr()
            if isinstance(compact,str) and len(compact)<=4096:
                result['vehicle_descriptor_b64']=base64.b64encode(compact)
        except Exception:pass
    for key in ('gunAnglesPacked','health'):
        result[key]=integer(getattr(vehicle,key,None))
    return result

def point_snapshot(point,ricochets,pierced):
    matrix=point.matrix
    dynamic=bool(point.isDynCollision)
    effect=scalar(point.hitEffectCode)
    return dict(component=text(point.componentName),component_index=integer(point.componentIdx),
                position=vector(matrix.translation),direction=vector(matrix.applyToAxis(2)),
                coordinate_frame='native_named_component',
                normal=vector(point.normal),normal_frame='native_collision_component',
                dynamic_collision=dynamic,hit_effect=effect,hit_group=scalar(point.hitEffectGroup),
                hit_type=scalar(point.hitType),shell_type=scalar(point.shellType),
                caliber=number(point.caliber,10000),
                outcome='ricochet' if point.hitEffectCode in ricochets else
                        'penetrated' if point.hitEffectCode in pierced else 'hit')

def points_snapshot(points,ricochets,pierced):
    # A single shell can have multiple intersections. They remain separate
    # points within ONE shot event, never counted as multiple fired shells.
    output=[]
    for i,point in enumerate(points):
        if i>=64:break
        try:output.append(point_snapshot(point,ricochets,pierced))
        except Exception:output.append({'geometry_error':'native_point_unavailable'})
    return output

def fatal_hit_snapshot(payload, success_code):
    """Copy only the figures already delivered to the game's own Death Cam."""
    if payload['statusCode'] != success_code:
        return None
    projectile = payload['projectile']['unspottedData']
    if projectile['isExplosion']:
        return None
    victim = payload['victim']
    armor = number(victim['relativeArmor'], 10000)
    nominal_armor = number(projectile['nominalArmor'], 10000)
    base_penetration = number(projectile['nominalPiercingPower'], 10000)
    penetration = number(projectile['piercingPower'], 10000)
    pierced = bool(projectile['hasProjectilePierced'])
    result = dict(
        armor=armor if armor is not None and armor > 0 else None,
        nominal_armor=nominal_armor if nominal_armor is not None and nominal_armor > 0 else None,
        base_penetration=base_penetration if base_penetration is not None and base_penetration > 0 else None,
        penetration=penetration if pierced and penetration is not None and penetration > 0 else None,
    )
    return result if any(value is not None for value in result.values()) else None


class Capture(object):
    def __init__(self,metadata,maximum=1000):
        self.metadata=dict(metadata)
        self.maximum=max(1,min(int(maximum),5000))
        self.events=[]
        self.dropped=0
        self.closed=False
        self.revision=0

    def add(self,event):
        if self.closed:return False
        if len(self.events)>=self.maximum:
            self.dropped+=1;self.revision+=1;return False
        record=dict(event);record['sequence']=len(self.events)+1
        self.events.append(record);self.revision+=1;return True

    def close(self):
        if not self.closed:self.closed=True;self.revision+=1

    def set_fatal_hit(self, hit):
        if self.closed or hit is None or self.metadata.get('fatal_hit') == hit:
            return False
        self.metadata['fatal_hit'] = hit
        self.revision += 1
        return True

    def snapshot(self):
        counts=dict(outgoing=0,incoming=0,shot=0,explosion=0,unknown_geometry=0)
        for event in self.events:
            for key in (event.get('relation'),event.get('kind')):
                if key in counts:counts[key]+=1
            if event.get('kind')=='shot' and event.get('geometry_status')!='available':counts['unknown_geometry']+=1
        return dict(schema=1,source='L4mp native hit observer',
                    geometry_source='client_native_collision_not_server_ground_truth',
                    metadata=dict(self.metadata),closed=self.closed,counts=counts,
                    dropped=self.dropped,events=self.events)
