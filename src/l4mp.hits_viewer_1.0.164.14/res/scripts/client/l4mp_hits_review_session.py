# -*- coding: utf-8 -*-
import logging
from l4mp_hits_review_data import BattleCatalogue, ReviewSelection, own_snapshot, tank_name, fatal_hit_details
from l4mp_hits_view_data import SHELLS, finite, outcome
from l4mp_hits_scene import acquire_scene

_log = logging.getLogger('L4mp.HitsViewer')


class ReviewSession(object):
    def __init__(self, engine, gui, maths, hangar, garage, folder, publish, scene_factory=acquire_scene):
        self.engine, self.garage, self.publish = engine, garage, publish
        self.catalogue = BattleCatalogue(folder)
        self.scene = scene_factory(engine, maths, self.scene_changed)
        self.scene.allow_camera = garage
        self.scene.hangar = hangar
        self.scene.original_space_id = getattr(hangar,'spaceID',None)
        self.active = False
        self.file_index = 0
        self.selection = self.data = None
        self.fatal_hit = None
        self.hit_rows = []
        self.relation = 'incoming'
        self.status = ''
        self.last_packet = None
        self.projection = None
        self.projection_tasks = set()
        self.catalogue.scan()
        self.select_file()

    def prepare(self):
        return True

    def open(self):
        if self.active:
            return True
        if not self.garage():
            return False
        self.active = True
        self.scene.open()
        self.update_target()
        self.send()
        return True

    def scene_changed(self):
        if hasattr(self.scene,'owns_camera') and not self.scene.owns_camera():
            self.projection = None
        if self.active:
            self.queue_projection()
        self.send()

    def packet(self):
        from l4mp_hits_impact import impact
        from l4mp_hits_shell_grade import shell_label
        event = self.selection.event() if self.selection else None
        point = self.selection.point() if self.selection else None
        target = event['target'] if event else own_snapshot(self.data) if self.data else {}
        row = self.catalogue.rows[self.file_index] if self.catalogue.rows else {}
        return dict(open=self.active, file=row.get('id',''), fileIndex=self.file_index+1 if row else 0,
            impact=impact(self, event, point), fileCount=len(self.catalogue.rows), battles=self.catalogue.rows, maps=self.catalogue.maps(),
            mapKey=row.get('mapKey',''), ownTank=row.get('ownTank','Unknown tank'), fatalHit=self.fatal_hit,
            relation=self.relation, eventIndex=self.selection.event_index+1 if event else 0,
            eventCount=len(self.selection.events) if self.selection else 0,
            pointIndex=self.selection.point_index+1 if point else 0,
            pointCount=len(self.selection.points()) if self.selection else 0,
            hits=self.hit_rows, tank=tank_name(target),
            attacker=self.selection.attacker_name(event) if event and self.relation=='incoming' else '',
            shell=shell_label(SHELLS.get(point.get('shell_type'), '?'),event) if point else '',
            caliber=finite(point.get('caliber')) if point else None,
            velocity=finite(event.get('native_velocity_scalar')) if event else None,
            component=point.get('component','') if point else '', damage=finite(event.get('damage',0)) if event else 0,
            result=outcome(point)[0] if point else '', colour=list(outcome(point)[1][:3]) if point else [200,210,220],
            status=self.status or (self.scene.status if self.active else ''), sceneReady=self.scene.model is not None,
            projection=self.projection, invalidCaptures=self.catalogue.invalid,
            geometryNote='Local contact direction; illustrative flight, not a complete ballistic replay.')

    def send(self):
        packet = self.packet()
        if packet != self.last_packet:
            self.last_packet = packet
            self.publish(packet)

    def set_status(self, status):
        self.status = status
        self.send()

    def select_file(self):
        self.cancel_projection()
        self.projection = self.selection = self.data = None
        self.fatal_hit = None
        self.status = ''
        if self.catalogue.rows:
            try:
                self.data = self.catalogue.read(self.catalogue.rows[self.file_index]['id'])
                self.selection = ReviewSelection(self.data, self.relation)
                self.fatal_hit = fatal_hit_details(self.data)
            except (IOError, OSError, ValueError, TypeError, KeyError):
                self.status = 'This capture could not be read. Choose another battle.'
        else:
            self.status = 'No completed recordings. Finish a battle with the L4mp recorder enabled.'
        self.hit_rows = self.selection.rows() if self.selection else []
        if self.active:
            self.update_target()
        self.send()

    def update_target(self):
        self.cancel_projection()
        self.projection = None
        event = self.selection.event() if self.selection else None
        target = event['target'] if event else own_snapshot(self.data) if self.data else None
        if target:
            self.scene.select(target)
            self.queue_projection()
        else:
            self.scene.cancel_load()
            self.scene.drop_model()
        self.send()

    def cancel_projection(self):
        for task in self.projection_tasks:
            self.engine.cancelCallback(task)
        self.projection_tasks.clear()

    def queue_projection(self):
        if not self.active or self.projection_tasks:
            return
        # CGF model/node commands settle on a later engine frame. No idle loop.
        for delay in (0.,):
            holder = []
            def render(holder=holder):
                self.projection_tasks.discard(holder[0])
                if not self.active:
                    return
                try:
                    self.projection = self.scene.projection(self.selection.point() if self.selection else None)
                    self.send()
                except Exception:
                    self.projection = None
                    self.set_status('Contact geometry is unavailable for this hit.')
                    _log.exception('Own contact projection unavailable')
            task = self.engine.callback(delay, render)
            holder.append(task)
            self.projection_tasks.add(task)

    def select(self, action, args=None):
        if not self.active:
            return
        args = args or {}
        if action == 'selectBattle':
            ids = [row['id'] for row in self.catalogue.rows]
            if args.get('id') in ids:
                self.file_index = ids.index(args['id'])
                self.select_file()
            return
        if action == 'refresh':
            old = self.catalogue.rows[self.file_index]['id'] if self.catalogue.rows else None
            self.catalogue.scan()
            ids = [row['id'] for row in self.catalogue.rows]
            self.file_index = ids.index(old) if old in ids else 0
            self.select_file()
            return
        if action == 'relation' and args.get('value') in ('incoming','outgoing'):
            self.relation = args['value']
            self.selection = ReviewSelection(self.data,self.relation) if self.data else None
            self.hit_rows = self.selection.rows() if self.selection else []
        elif action == 'selectHit' and self.selection:
            self.selection.select_event(args.get('index'))
        elif action in ('hitPrevious','hitNext') and self.selection:
            self.selection.move_event(1 if action == 'hitNext' else -1)
        elif action in ('pointPrevious','pointNext') and self.selection:
            self.selection.move_point(1 if action == 'pointNext' else -1)
        elif action == 'orbit':
            dx,dy = finite(args.get('dx')),finite(args.get('dy'))
            if dx is not None and dy is not None:
                # The scene requests projection after applying camera motion.
                self.scene.orbit(dx,dy)
            return
        elif action == 'zoom':
            delta = finite(args.get('delta'))
            if delta is not None:
                self.scene.zoom(delta)
            return
        elif action == 'showHit':
            self.queue_projection()
            return
        elif action == 'resetCamera':
            self.scene.reset_camera()
            return
        else:
            return
        self.status = ''
        self.update_target()

    def close(self, *args, **kwargs):
        self.active = False
        self.cancel_projection()
        self.projection = None
        self.scene.close()
        if kwargs.get('notify',True):
            self.send()
