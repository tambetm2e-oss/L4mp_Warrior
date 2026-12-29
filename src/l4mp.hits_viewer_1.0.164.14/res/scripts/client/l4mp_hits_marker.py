# -*- coding: utf-8 -*-
"""Stationary ammunition previews and direction mesh in the garage world."""
import logging
from l4mp_hits_view_data import SHELLS, finite

_log = logging.getLogger('L4mp.HitsViewer')
_PATH = 'objects/misc/shell_glow/shell_heavy.model'
_SHELL_PATHS = {kind: 'objects/l4mp/hits/shells/' + kind.lower() + '.model'
                for kind in ('AP', 'APCR', 'HEAT', 'HE')}
# Stock Kill Camera prefab references this mesh. Native trajectory geometry is
# 2.08 metres on local Z. Referencing assets does not redistribute game files.
_TRAIL = 'content/Interface/CheckPoint/dc_trajectory_01.model'
_RESOURCES = (_PATH, _TRAIL) + tuple(sorted(_SHELL_PATHS.values()))


class ContactShell(object):
    def __init__(self, engine, maths):
        self.engine, self.maths = engine, maths
        self.model = self.matrix = self.resources = None
        self.trail = self.trail_matrix = None
        self.models = {}
        self.unavailable = set()
        self.task = self.pose = self.key = self.space_id = None
        self.added = False
        self.trail_added = False
        self.active, self.generation = False, 0
        self.failed = False

    def open(self, space_id):
        self.active, self.space_id = True, space_id
        self.failed = False

    def update(self, position, direction, caliber, shell_type=None):
        if not self.active or self.failed:
            return
        caliber = finite(caliber) or 120.
        path = _SHELL_PATHS.get(SHELLS.get(shell_type), _PATH)
        key = (tuple(position), tuple(direction), caliber, path)
        if key == self.key:
            return
        self.key, self.pose = key, (position, direction, caliber, path)
        if self.resources is not None:
            self.place()
        elif self.task is None:
            generation = self.generation
            try:
                self.task = self.engine.loadResourceListBG(_RESOURCES,
                    lambda refs: self.loaded(generation, refs))
            except Exception:
                self.failed = True
                _log.exception('Own stationary shell and direction preload failed')

    def loaded(self, generation, refs):
        if not self.active or generation != self.generation:
            return
        self.task = None
        try:
            self.resources = refs
            self.unavailable.update(refs.failedIDs)
            self.trail, self.trail_matrix = self.get_model(_TRAIL)
            self.place()
        except Exception:
            self.failed = True
            self.hide()
            _log.exception('Own stationary hit marker setup failed')

    def get_model(self, path):
        if path in self.unavailable:
            return None, None
        if path in self.models:
            return self.models[path]
        try:
            model = self.engine.Model(path)
            matrix = self.maths.Matrix()
            model.addMotor(self.engine.Servo(matrix))
            model.visible = False
        except Exception:
            self.unavailable.add(path)
            _log.exception('Own hit marker resource unavailable: %s', path)
            return None, None
        self.models[path] = (model, matrix)
        return model, matrix

    def place(self):
        if not self.active or self.pose is None:
            return
        position, direction, caliber, path = self.pose
        model, matrix = self.get_model(path)
        if model is None and path != _PATH:
            model, matrix = self.get_model(_PATH)
        if model is not self.model:
            self.detach_shell()
            self.model, self.matrix = model, matrix
        if self.model is None and self.trail is None:
            return
        point = self.maths.Vector3(*position)
        incoming = self.maths.Vector3(*direction)
        # Native shell_heavy's local longitudinal axis is Z. Put its nose just
        # in front of the contact; the shell does not obscure the exact point.
        scale = max(.6, min(2.2, caliber/90.))
        center = point - incoming*(.205*scale+.035)
        if self.model is not None:
            self.matrix.setScale((scale, scale, scale))
            self.matrix.postMultiply(self.maths.createRTMatrix((incoming.yaw, incoming.pitch, 0.), center))
            if not self.added:
                self.engine.addModel(self.model, self.space_id)
                self.added = True
            self.model.visible = True
        if self.trail is None:
            return
        # The direction terminates before the shell's rear. It is a real mesh,
        # not a screen-space line painted through the tank or turned to camera.
        gap = .41*scale+.07
        start = point - incoming*4.
        self.trail_matrix.setScale((1., 1., (4.-gap)/2.08))
        self.trail_matrix.postMultiply(self.maths.createRTMatrix((incoming.yaw, incoming.pitch, 0.), start))
        if not self.trail_added:
            self.engine.addModel(self.trail, self.space_id)
            self.trail_added = True
        self.trail.visible = True

    def detach_shell(self):
        if self.model is not None:
            self.model.visible = False
            if self.added:
                self.engine.delModel(self.model)
                self.added = False

    def hide(self):
        self.key = self.pose = None
        self.detach_shell()
        if self.trail is not None:
            self.trail.visible = False
            if self.trail_added:
                self.engine.delModel(self.trail)
                self.trail_added = False

    def close(self):
        self.active = False
        self.generation += 1
        if self.task is not None:
            self.engine.stopLoadResourceListBGTask(self.task)
            self.task = None
        self.hide()
