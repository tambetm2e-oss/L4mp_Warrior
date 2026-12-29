# -*- coding: utf-8 -*-
"""Read-only battle catalogue and relation selection. No game-side mutations."""
import re
from l4mp_hits_view_data import Selection, capture_names, load, SHELLS, outcome, finite


def display_name(value):
    if not isinstance(value, basestring):
        return 'Unknown'
    return value.replace('\x00', '')[:120]


def type_name(tank_type):
    value = display_name(tank_type)
    # Fallback for files without the native localized vehicle name resolver.
    value = value.split(':')[-1]
    return re.sub(r'^[A-Za-z]+\d+_', '', value).replace('_', ' ') or 'Unknown tank'


def tank_name(snapshot):
    return type_name(snapshot.get('tank_type', ''))


def own_snapshot(data):
    metadata = data.get('metadata', {})
    own_id = metadata.get('own_entity_id')
    for event in data['events']:
        target = event['target']
        if event.get('relation') == 'incoming' and target.get('entity_id') == own_id:
            return target
    snapshot = metadata.get('own_vehicle')
    return snapshot if isinstance(snapshot, dict) else {}


def summary(data, name):
    events = [e for e in data['events'] if e.get('kind') == 'shot']
    metadata = data['metadata']
    return dict(id=name, date=display_name(metadata.get('created_utc', name[:15])),
        mapKey=display_name(metadata.get('map', 'unknown')),
        ownTank=tank_name(own_snapshot(data)),
        received=sum(e.get('relation') == 'incoming' for e in events),
        dealt=sum(e.get('relation') == 'outgoing' for e in events))


def fatal_hit_details(data):
    hit = data.get('metadata', {}).get('fatal_hit')
    if not isinstance(hit, dict):
        return None
    values = {}
    for name in ('armor', 'nominal_armor', 'base_penetration', 'penetration'):
        value = hit.get(name)
        values[name] = finite(value, 10000) if isinstance(value, (int, long, float)) and 0 < value <= 10000 else None
    return values if any(value is not None for value in values.values()) else None


class ReviewSelection(Selection):
    def __init__(self, data, relation='incoming'):
        self.data = data
        self.relation = relation
        self.events = [e for e in data['events'] if e.get('kind') == 'shot' and
                       e.get('relation') == relation]
        self.known_tanks = {}
        if relation == 'incoming':
            for event in data['events']:
                target = event['target']
                entity_id, tank_type = target.get('entity_id'), target.get('tank_type')
                if entity_id and tank_type:
                    self.known_tanks[entity_id] = tank_type
        self.event_index = self.point_index = 0

    def attacker_name(self, event):
        tank_type = event.get('attacker_tank_type') or self.known_tanks.get(event.get('attacker_entity_id'))
        return type_name(tank_type) if tank_type else ''

    def rows(self):
        from l4mp_hits_shell_grade import shell_label
        import logging
        cache={}
        def classify(event,point):
            own=self.data.get('metadata',{}).get('own_vehicle') or {}
            name=own.get('tank_type') if self.relation=='outgoing' else event.get('attacker_tank_type')
            effect=event.get('effects_index')
            caliber=point.get('caliber')
            kind={0:'HOLLOW_CHARGE',1:'HIGH_EXPLOSIVE',2:'ARMOR_PIERCING',4:'ARMOR_PIERCING_CR',3:'ARMOR_PIERCING_HE',5:'SMOKE'}.get(point.get('shell_type'))
            if not name or not kind or effect is None or not caliber:
                return ('?','')
            key=(name,effect,caliber,kind)
            if key in cache:return cache[key]
            from items import vehicles
            desc=vehicles.VehicleDescr(typeName=name)
            grades=set()
            variants=set()
            arty='SPG' in getattr(desc.type,'tags',())
            kinds={'HIGH_EXPLOSIVE_SPG_STUN':'SPG STUN','HIGH_EXPLOSIVE_SPG':'SPG','HIGH_EXPLOSIVE_MODERN':'MODERN','HIGH_EXPLOSIVE_ROCKET':'ROCKET','HIGH_EXPLOSIVE_ZERO_SPLASH':'ZERO SPLASH','ARMOR_PIERCING_NPD':'NPD','ARMOR_PIERCING_CR_NPD':'NPD'}
            for level in desc.type.turrets:
                for turret in level:
                    for gun in turret.guns:
                        for shot in gun.shots:
                            sh=shot.shell
                            if sh.kind!=kind or abs(sh.caliber-caliber)>.5:continue
                            if effect!=getattr(sh,'effectsIndex',None) and not any(getattr(e,'effectsIndex',None)==effect for e in (getattr(sh,'dynamicEffectsIndexes',()) or ())):continue
                            grades.add(getattr(sh,'isGold',None))
                            icon=str(getattr(sh,'iconName','')).upper().replace('_PREMIUM','').replace('_GOLD','')
                            tag=kinds.get(icon,'')
                            if kind=='HIGH_EXPLOSIVE' and getattr(sh,'stun',None):tag='SPG STUN' if arty else 'STUN'
                            elif not tag and arty:tag='SPG'
                            elif not tag and getattr(getattr(sh,'type',None),'mechanics',None)=='NON_PIERCING_DAMAGE':tag='NPD'
                            variants.add(tag)
            answer='GOLD' if grades==set([True]) else 'STD' if grades==set([False]) else '?'
            cache[key]=(answer,next(iter(variants)) if len(variants)==1 else '')
            return cache[key]
        result=[]
        failed=False
        for index,event in enumerate(self.events):
            point=(event.get('points') or [{}])[0]
            shell=shell_label(SHELLS.get(point.get('shell_type'),'?'),event)
            try:
                grade,source=classify(event,point)
            except Exception:
                grade,source='?',''
                if not failed:logging.getLogger('L4mp.HitsViewer').exception('V162 grade lookup')
                failed=True
            if event.get('shell_is_gold') is True:grade='GOLD'
            elif event.get('shell_is_gold') is False:grade='STD'
            if grade=='GOLD' and shell in ('AP','APCR','HEAT','HE'):shell+=' GOLD'
            result.append(dict(index=index,sequence=event.get('sequence',index+1),tank=tank_name(event['target']),attacker=self.attacker_name(event) if self.relation=='incoming' else '',shell=shell,grade162=grade,source162=source,damage=finite(event.get('damage',0)) or 0,result=outcome(point)[0]))
        return result


    def select_event(self, index):
        # Gameface numeric command arguments arrive as floats, even integer JS
        # row indexes. Reject fractional/non-finite values, not valid2.0.
        value = finite(index,5000)
        if value is not None and value.is_integer() and 0 <= value < len(self.events):
            self.event_index, self.point_index = int(value), 0
            return True
        return False


class BattleCatalogue(object):
    def __init__(self, folder):
        self.folder, self.rows = folder, []
        self.invalid = 0

    def scan(self):
        self.rows, self.invalid = [], 0
        # Bounded reads; retain summaries only. A selected capture is read again.
        for name in capture_names(self.folder):
            try:
                self.rows.append(summary(load(self.folder, name), name))
            except (IOError, OSError, TypeError, ValueError, KeyError):
                self.invalid += 1
        return self.rows

    def read(self, name):
        if name not in [row['id'] for row in self.rows]:
            raise ValueError('Capture is not in the catalogue')
        return load(self.folder, name)

    def maps(self):
        return sorted(set(row['mapKey'] for row in self.rows))


def trajectory(point, length=4.0):
    from l4mp_hits_view_data import marker
    geometry = marker(point)
    if geometry is None:
        return None
    component, position, direction = geometry
    # The native callback records the local direction AT contact. This is a
    # short local segment, never a reconstructed path from the enemy muzzle.
    start = tuple(p-length*d for p,d in zip(position,direction))
    return component, start, position
