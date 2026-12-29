# -*- coding: utf-8 -*-
"""Own garage MoE pilot. Existing battle calculator is left untouched."""
import json
import logging
import os
import time
from frameworks.wulf import ViewModel
from l4mp_moe_data import ConfirmedRatings, thresholds, number
from l4mp_moe_layout import Layout
from l4mp_moe_native import NativeRatings
from l4mp_moe_store import Store
from l4mp_moe_thresholds import get_service

_log = logging.getLogger('L4mp.MoE')
_hooks = []
_controllers = {}
_MODEL_INDEX = None  # Resolve the nested model by type; other mods add their own models.
_FOLDER = os.path.join('mods', 'configs', 'l4mp')
_session_context = None


def _find_moe_model(view_model):
    # Other mods extend this generated ViewModel, so its numeric property order
    # is not stable. Find the exact model class this module registered.
    for index in range(1, 33):
        try:
            candidate = view_model._getViewModel(index)
        except Exception:
            continue
        if isinstance(candidate, MoeModel):
            return candidate
    raise RuntimeError('Own MoeModel was not found in VehicleStatisticsModel')

class MoeModel(ViewModel):
    __slots__ = ('onDrop',)

    def __init__(self):
        ViewModel.__init__(self, properties=1, commands=1)

    def _initialize(self):
        ViewModel._initialize(self)
        self._addStringProperty('payload', '{}')
        self.onDrop = self._addCommand('onDrop')

    def send(self, payload):
        with self.transaction():
            self._setString(0, json.dumps(payload, allow_nan=False))


class GarageController(object):
    def __init__(self, model):
        import BigWorld
        from CurrentVehicle import g_currentVehicle
        from gui.Scaleform.lobby_entry import getLobbyStateMachine
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        self.model = model
        self.account = BigWorld.player().databaseID
        self.store = Store(_FOLDER, self.account)
        self.layout = Layout(self.store.data['positions'])
        self.ratings = ConfirmedRatings(self.store.data['ratings'])
        self.snapshot = None
        self.machine = getLobbyStateMachine()
        self.bridge = NativeRatings(dependency.instance(IItemsCache), g_currentVehicle,
                                    self.ratings, self.received)
        self.threshold_service = get_service(_FOLDER)
        self.model.onDrop += self.drop
        if self.machine is not None:
            self.machine.onVisibleRouteChanged += self.route
        self.threshold_service.subscribe(self.send)
        self.bridge.start()
        self.send()

    def active(self):
        if self.machine is None or self.machine.visibleState is None:
            return False
        state = self.machine.visibleState
        key = str(state.getStateID()).lower()
        return (key.endswith('/hangar/{root}') or key == 'hangar' or
                'HangarState' in type(state).__name__)

    def received(self, payload):
        global _session_context
        self.snapshot = payload
        if payload is not None:
            _session_context = {'account':self.account,'snapshot':dict(payload)}
            if payload.get('confirmed') is not None:
                try:
                    self.store.save_rating(str(payload['tank_id']), payload['confirmed'])
                except Exception:
                    _log.exception('Could not save confirmed MoE state')
        self.send()
        if payload is not None:
            self.threshold_service.ensure()

    def route(self, *args):
        self.send()

    def send(self):
        packet = {'mode': 'garage', 'active': bool(self.snapshot and self.active()),
                  'snapshot': self.snapshot, 'positions': self.layout.dump(),
                  'marks': [None] * 3, 'mastery': [None] * 3}
        if self.snapshot:
            packet.update(thresholds(self.threshold_service.cache,
                                     self.snapshot['tank_id'], 'EU', time.time()))
        self.model.send(packet)

    def drop(self, args):
        try:
            values = [number(args.get(key), 100000) for key in
                      ('x', 'y', 'sw', 'sh', 'pw', 'ph')]
            if any(value is None for value in values) or min(values[2:]) <= 0:
                return
            x, y, sw, sh, pw, ph = values
            positions = self.layout.drop('garage', (x, y), (sw, sh), (pw, ph))
            self.store.save_position('garage', positions['garage'])
            self.send()
        except Exception:
            _log.exception('Could not save MoE panel position')

    def stop(self):
        self.threshold_service.unsubscribe(self.send)
        self.bridge.stop()
        self.model.onDrop -= self.drop
        if self.machine is not None:
            self.machine.onVisibleRouteChanged -= self.route


def init():
    if _hooks:
        return
    from openwg_gameface import gf_mod_inject
    from gui.impl.gen.view_models.views.lobby.hangar.sub_views.vehicle_statistics_model import VehicleStatisticsModel
    from gui.impl.lobby.hangar.presenters.vehicle_statistics_presenter import VehiclesStatisticsPresenter
    original_model = VehicleStatisticsModel._initialize
    original_load = VehiclesStatisticsPresenter._onLoading
    original_finalize = VehiclesStatisticsPresenter._finalize

    def initialize(model):
        original_model(model)
        model._addViewModelProperty('l4mpMoe', MoeModel())
        gf_mod_inject(model, 'l4mp_moe_garage', modules=[
            'coui://gui/gameface/mods/l4mp/moe/MoePanel.js'])

    def loading(presenter, *args, **kwargs):
        result = original_load(presenter, *args, **kwargs)
        try:
            old = _controllers.pop(presenter, None)
            if old is not None:
                old.stop()
            model = _find_moe_model(presenter.getViewModel())
            _controllers[presenter] = GarageController(model)
            _log.info('Own garage MoE pilot attached')
        except Exception:
            _log.exception('Own garage MoE pilot could not attach; native garage preserved')
        return result

    def finalize(presenter, *args, **kwargs):
        controller = _controllers.pop(presenter, None)
        if controller is not None:
            try:
                controller.stop()
            except Exception:
                _log.exception('MoE cleanup failed')
        return original_finalize(presenter, *args, **kwargs)

    for cls, name, original, replacement in (
            (VehicleStatisticsModel, '_initialize', original_model, initialize),
            (VehiclesStatisticsPresenter, '_onLoading', original_load, loading),
            (VehiclesStatisticsPresenter, '_finalize', original_finalize, finalize)):
        _hooks.append((cls, name, original, replacement))
        setattr(cls, name, replacement)


def fini():
    for controller in list(_controllers.values()):
        try:
            controller.stop()
        except Exception:
            _log.exception('MoE shutdown cleanup failed')
    _controllers.clear()
    for cls, name, original, replacement in reversed(_hooks):
        current = getattr(cls, name)
        if getattr(current, 'im_func', current) is replacement:
            setattr(cls, name, original)
    del _hooks[:]
