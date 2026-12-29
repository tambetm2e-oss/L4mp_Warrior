# -*- coding: utf-8 -*-
"""Event-driven native dossier bridge; no timer and no inventory actions.

This is a component, deliberately not a mod entry point until its UI is ready.
The caller supplies the account-scoped ConfirmedRatings store and UI callback.
"""
import logging
from l4mp_moe_data import native_snapshot
_log = logging.getLogger('L4mp.MoE')


class NativeRatings(object):
    def __init__(self, cache, current_vehicle, ratings, publish):
        self.cache = cache
        self.current = current_vehicle
        self.ratings = ratings
        self.publish = publish
        self.active = False
        self.last = None

    def start(self):
        if self.active:
            return
        self.active = True
        self.cache.onSyncCompleted += self.changed
        self.current.onChanged += self.changed
        self.changed()

    def changed(self, *args, **kwargs):
        if not self.active:
            return
        vehicle = self.current.item
        if vehicle is None:
            if self.last is not None:
                self.last = None
                self.publish(None)
            return
        try:
            dossier = self.cache.items.getVehicleDossier(vehicle.intCD)
            snapshot = native_snapshot(dossier, vehicle.intCD)
            confirmed = self.ratings.update(snapshot)
            payload = dict(snapshot, confirmed=confirmed, live_estimate=None)
            if payload != self.last:
                self.last = payload
                self.publish(payload)
        except Exception:
            # Do not leave the previous tank's values on another tank.
            self.last = None
            self.publish(None)
            _log.exception('Native MoE dossier is not ready')

    def stop(self):
        if not self.active:
            return
        self.active = False
        self.cache.onSyncCompleted -= self.changed
        self.current.onChanged -= self.changed
        self.last = None
        self.publish(None)
