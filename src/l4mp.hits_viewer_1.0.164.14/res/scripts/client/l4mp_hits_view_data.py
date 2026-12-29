# -*- coding: utf-8 -*-
"""Read-only hit browser state. No engine imports or dependence on other mods."""
import base64
import binascii
import json
import math
import os
import re

_NAME = re.compile(r'^\d{8}_\d{6}_[0-9a-f]{10}\.json$')
_MAX_BYTES = 8 * 1024 * 1024
_PARTS = ('chassis', 'hull', 'turret', 'gun')
SHELLS = {0:'HEAT', 1:'HE', 2:'AP', 3:'APHE', 4:'APCR', 5:'SMOKE'}
EFFECTS = {
    0:('Pierced part - no HP damage', (235, 205, 90, 255)),
    1:('Intermediate ricochet', (203, 125, 255, 255)),
    2:('Final ricochet', (203, 125, 255, 255)),
    3:('Not pierced', (255, 90, 75, 255)),
    4:('Pierced', (125, 245, 70, 255)),
    5:('Critical hit', (255, 190, 80, 255)),
    6:('Pierced - device damaged', (125, 245, 70, 255))}


def finite(value, limit=100000):
    if isinstance(value, bool) or not isinstance(value, (int, long, float)):
        return None
    value = float(value)
    return value if not math.isnan(value) and not math.isinf(value) and abs(value) <= limit else None


def vector(value):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return None
    values = tuple(finite(v) for v in value)
    return values if all(v is not None for v in values) else None


def contact_facing(contact, eye, incoming, normal=None):
    """Conservative back-face guard for the optional 2D ammunition label only.

    The shell/direction use native depth rendering. This guard is not a mesh
    raycast, so the text must not be described as exact occlusion detection.
    """
    normal = vector(normal)
    if normal is None or sum(v*v for v in normal) < .01:
        normal = tuple(-v for v in incoming)
    toward_eye = tuple(e-p for e,p in zip(eye,contact))
    length = math.sqrt(sum(v*v for v in toward_eye)*sum(v*v for v in normal))
    return length > .001 and sum(a*b for a,b in zip(toward_eye,normal))/length > .05


def outcome(point):
    # Do not use the recorder's legacy generic 'penetrated' label for code0.
    return EFFECTS.get(point.get('hit_effect'), ('Unknown result', (215, 220, 230, 255)))


def marker(point):
    """Only known static component-local points are drawable in this first probe."""
    if point.get('dynamic_collision'):
        return None
    if point.get('coordinate_frame') != 'native_named_component':
        return None
    part = point.get('component')
    position, direction = vector(point.get('position')), vector(point.get('direction'))
    if part not in _PARTS or position is None or direction is None:
        return None
    length = math.sqrt(sum(v * v for v in direction))
    if length < 0.99 or length > 1.01:
        return None
    return part, position, tuple(v / length for v in direction)


def descriptor(snapshot):
    value = snapshot.get('vehicle_descriptor_b64')
    if not isinstance(value, basestring) or not 1 <= len(value) <= 6000:
        return None
    try:
        raw = base64.b64decode(value)
        # Strict round-trip: reject ignored garbage, padding tricks and whitespace.
        return raw if 1 <= len(raw) <= 4096 and base64.b64encode(raw) == value else None
    except (ValueError, TypeError, binascii.Error):
        return None


def model_parts(vehicle):
    """Geometry identifiers only; optional equipment/enhancements aren't meshes.

    Native hull selection is determined by type, chassis and installed turrets.
    Leave unknown descriptors unsupported instead of accepting partial matches.
    """
    try:
        kind = int(vehicle.type.compactDescr)
        chassis = int(vehicle.chassis.compactDescr)
        turrets = tuple((int(t.compactDescr), int(g.compactDescr)) for t,g in vehicle.turrets)
        return (kind, chassis, turrets) if turrets else None
    except (AttributeError, TypeError, ValueError):
        return None


def captured_model_parts(raw):
    if raw is None:
        return None
    from items import vehicles
    return model_parts(vehicles.VehicleDescr(compactDescr=raw))


class PanelLayout(object):
    def __init__(self, position=None):
        self.position = (.35, .15)
        if isinstance(position, (tuple,list)) and len(position)==2:
            values = [finite(v,1) for v in position]
            if all(v is not None and 0 <= v <= 1 for v in values):
                self.position = tuple(values)

    def rect(self, width, height):
        pw,ph=min(720.,width-24.),min(340.,height-24.)
        x=min(max(self.position[0]*width,12.),max(12.,width-pw-12.))
        y=min(max(self.position[1]*height,12.),max(12.,height-ph-12.))
        return x,y,pw,ph

    def move(self, x, y, width, height):
        pw,ph=min(720.,width-24.),min(340.,height-24.)
        x=min(max(x,12.),max(12.,width-pw-12.))
        y=min(max(y,12.),max(12.,height-ph-12.))
        self.position=(x/width,y/height)


def read_layout(path):
    try:
        with open(path,'rb') as stream:
            raw=stream.read(2049)
        if len(raw)>2048:
            return PanelLayout()
        value=json.loads(raw)
        if isinstance(value,dict) and value.get('schema')==1:
            return PanelLayout(value.get('position'))
    except (IOError,OSError,ValueError,TypeError):
        pass
    return PanelLayout()


def write_layout(path, layout):
    folder=os.path.dirname(path)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    temporary=path+'.tmp'
    with open(temporary,'wb') as stream:
        stream.write(json.dumps({'schema':1,'position':layout.position},allow_nan=False))
        stream.flush()
    if os.path.isfile(path):
        os.remove(path)
    os.rename(temporary,path)


def capture_names(folder):
    try:
        names = [n for n in os.listdir(folder) if _NAME.match(n)]
    except OSError:
        return []
    return sorted(names, reverse=True)[:65]


def load(folder, name):
    if not isinstance(name, basestring) or not _NAME.match(name):
        raise ValueError('Invalid capture name')
    path = os.path.join(folder, name)
    if os.path.islink(path):
        raise ValueError('Linked captures are not supported')
    with open(path, 'rb') as stream:
        raw = stream.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError('Capture too large')
    data = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(data, dict) or data.get('schema') != 1 or data.get('source') != 'L4mp native hit observer':
        raise ValueError('Not a L4mp capture')
    if data.get('geometry_source') != 'client_native_collision_not_server_ground_truth':
        raise ValueError('Unknown coordinate source')
    metadata = data.get('metadata')
    if not isinstance(metadata, dict) or metadata.get('mode') not in ('live_training', 'replay_training','live_regular','replay_regular'):
        raise ValueError('Training and Random Battle captures only')
    # A recording in progress is readable. Validate the events below.
    events = data.get('events')
    if not isinstance(events, list) or len(events) > 5000:
        raise ValueError('Invalid event count')
    for event in events:
        if not isinstance(event, dict) or not isinstance(event.get('target'), dict):
            raise ValueError('Invalid hit event')
        points = event.get('points', [])
        if not isinstance(points, list) or len(points) > 64 or not all(isinstance(p, dict) for p in points):
            raise ValueError('Invalid intersection list')
    return data


class Selection(object):
    def __init__(self, data, tank_id):
        # Original records kept intact. Point count never becomes event count.
        self.events = [e for e in data['events'] if e.get('kind') == 'shot' and
                       e.get('relation') in ('incoming', 'outgoing') and
                       e['target'].get('tank_id') == tank_id]
        self.event_index = self.point_index = 0

    def event(self):
        return self.events[self.event_index] if self.events else None

    def points(self):
        event = self.event()
        return event.get('points', []) if event else []

    def point(self):
        points = self.points()
        return points[self.point_index] if points else None

    def move_event(self, delta):
        if self.events:
            self.event_index = (self.event_index + delta) % len(self.events)
        self.point_index = 0

    def move_point(self, delta):
        if self.points():
            self.point_index = (self.point_index + delta) % len(self.points())


def project_clip(clip):
    """Engine view-projection result -> native GUI NDC, with behind-camera guard."""
    if not isinstance(clip, (list, tuple)) or len(clip) != 4:
        return None
    values = tuple(finite(v, 10**12) for v in clip)
    if any(v is None for v in values):
        return None
    x, y, z, w = values
    if w <= 1e-6:
        return None
    x, y, z = x / w, y / w, z / w
    return (x, y) if -1 <= x <= 1 and -1 <= y <= 1 and 0 <= z <= 1 else None
