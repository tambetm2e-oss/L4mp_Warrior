# -*- coding: utf-8 -*-
"""Own battle MoE pilot: native events, two lines, saved Ctrl-drag position."""
import logging
import time
from l4mp_moe_data import thresholds,number
from l4mp_moe_layout import Layout
from l4mp_moe_store import Store
from l4mp_moe_battle_model import project
from l4mp_moe_efficiency import EfficiencyBridge

_log=logging.getLogger('L4mp.MoE.Battle')
_hooks=[]
_controllers={}
_pending={}
_INDEX=6  # Native GunStateModel has six fields, all left at their original indices.
_DEFAULT_POSITION = [.58, .70]


class BattleController(object):
    def __init__(self,model,context,session,folder,cache,counts_for_marks):
        self.model=model
        self.snapshot=dict(context['snapshot'])
        self.store=Store(folder,context['account'])
        self.layout=Layout(self.store.data['positions'])
        self.battle_anchor = Layout({
            'battle': self.store.data['positions'].get('battle_screen'),
        }).dump().get('battle')
        self.panel_geometry = None
        self.counts_for_marks=counts_for_marks
        self.limits=thresholds(cache,self.snapshot['tank_id'],'EU',time.time())
        self.current=None
        self.visible=True
        self.active=True
        self.last=None
        self.drag_allowed=False
        self.input_bridge=None
        self.native_drag=None
        self.drag_preview=None
        self.dom_drag=False
        self.cursor_keys=None
        from BattleFeedbackCommon import BATTLE_EVENT_TYPE
        from gui.battle_control.battle_constants import PERSONAL_EFFICIENCY_TYPE
        ctrl=session.shared.personalEfficiencyCtrl
        if ctrl is None:raise ValueError('Native efficiency controller not ready')
        self.bridge=EfficiencyBridge(ctrl,
            {BATTLE_EVENT_TYPE.RADIO_ASSIST:'spotting',BATTLE_EVENT_TYPE.TRACK_ASSIST:'tracking'},
            PERSONAL_EFFICIENCY_TYPE,self.received)
        self.model.onDrop += self.drop
        try:self.bridge.start()
        except Exception:
            self.model.onDrop -= self.drop
            raise

    def received(self,data):
        self.current=data
        self.send()

    def visibility(self,event):
        self.visible=bool(event.ctx['visible'])
        if not self.visible:
            self.dom_drag=False
            if self.native_drag is not None:
                self.native_drag.stop()
        self.sync_drag()
        self.send()

    def allow_drag(self,enabled):
        self.drag_allowed=bool(enabled)
        if not self.drag_allowed:
            self.dom_drag=False
        self.sync_drag()
        self.send()

    def sync_drag(self):
        if self.native_drag is not None:
            self.native_drag.enable(self.active and self.visible and self.drag_allowed and not self.dom_drag)

    def cursor_shown(self, event):
        if self.input_bridge is not None:
            self.input_bridge.refresh()

    def drag_key(self, event):
        if not self.active or not self.visible or not event.isKeyDown() or self.cursor_keys is None:
            return
        is_down, controls, shifts, arrows = self.cursor_keys
        if event.key not in arrows or not any(map(is_down, controls)) or not any(map(is_down, shifts)):
            return
        position = self.battle_anchor
        if position is None:
            position = self.layout.dump().get('battle', _DEFAULT_POSITION)
            if self.panel_geometry is not None:
                width, height = self.panel_geometry
                position = [position[0] * (1. - width), position[1] * (1. - height)]
        delta = arrows[event.key]
        moved = [max(0., min(1., value + step)) for value, step in zip(position, delta)]
        if moved != position:
            self.save_position(moved)
            self.send()

    def preview(self, position):
        self.drag_preview = position
        self.send()

    def save_position(self, position):
        try:
            if position == self.battle_anchor:
                return
            self.store.save_position('battle_screen', position)
            self.battle_anchor = position
            _log.info('Battle Gunmark position saved')
        except Exception:
            _log.exception('Battle panel position could not be saved')

    def cursor_unavailable(self):
        _log.exception('Native Gunmark drag failed; UI drag enabled')
        self.native_drag = None
        self.preview(None)

    def send(self):
        data=self.current or {}
        total=data.get('combined')
        average=number(self.snapshot.get('average'))
        projection=project(average,self.snapshot.get('rating'),total,self.limits['marks']) if self.counts_for_marks else None
        packet={'mode':'battle','active':self.active and self.visible,
                'snapshot':self.snapshot,'positions':self.layout.dump(),
                'combined':total,'hold':average if average and average>0 else None,
                'counts_for_marks':self.counts_for_marks,
                'drag_allowed':self.drag_allowed,
                'native_drag':self.native_drag is not None,
                'battle_anchor':self.battle_anchor,
                'drag_preview':self.drag_preview,
                'projected_rating':projection['rating'] if projection else None,
                'projected_delta':projection['delta'] if projection else None}
        if packet!=self.last:
            self.last=packet
            self.model.send(packet)

    def drop(self,args):
        if not self.active or not self.visible:
            return
        kind = args.get('kind')
        if kind == 'drag-start':
            self.dom_drag = True
            if self.native_drag is not None:
                self.native_drag.stop()
            return
        if kind == 'drag-cancel':
            self.dom_drag = False
            self.sync_drag()
            return
        if kind == 'drag-end':
            self.dom_drag = False
            if self.native_drag is not None:
                self.native_drag.stop()
        values=[number(args.get(key),100000) for key in ('x','y','sw','sh','pw','ph')]
        if any(v is None for v in values) or min(values[2:])<=0:
            self.sync_drag()
            return
        x,y,sw,sh,pw,ph=values
        if kind == 'bounds':
            if pw <= sw and ph <= sh:
                self.panel_geometry = (pw / sw, ph / sh)
                if self.native_drag is not None:
                    self.native_drag.set_bounds((x / sw, y / sh, pw / sw, ph / sh))
                if self.battle_anchor is None and 'battle' in self.layout.dump():
                    self.save_position([max(0., min(1., x / sw)), max(0., min(1., y / sh))])
                    self.send()
            return
        if kind == 'drag-end' or self.native_drag is None:
            self.save_position([max(0., min(1., x / sw)), max(0., min(1., y / sh))])
            self.sync_drag()
            self.send()

    def stop(self):
        if not self.active:return
        self.active=False
        if self.native_drag is not None:self.native_drag.stop()
        if self.input_bridge is not None:self.input_bridge.stop()
        if self.cursor_keys is not None:
            self.input_bridge.handler.onKeyDown -= self.drag_key
            self.cursor_keys = None
        self.bridge.stop()
        self.model.onDrop -= self.drop
        self.send()


def _attach(presenter):
    import BigWorld
    import BattleReplay
    from constants import ARENA_BONUS_TYPE
    from helpers import dependency
    from skeletons.gui.battle_session import IBattleSessionProvider
    from gui.mods import mod_l4mp_moe as garage
    from l4mp_moe_thresholds import get_service
    avatar=BigWorld.player()
    session=dependency.instance(IBattleSessionProvider)
    if BattleReplay.g_replayCtrl.isPlaying or session.getArenaDP().isPlayerObserver():return True
    bonus=avatar.arena.bonusType
    if bonus not in (ARENA_BONUS_TYPE.REGULAR,ARENA_BONUS_TYPE.TRAINING):return True
    context=garage._session_context
    descriptor=avatar.vehicleTypeDescriptor
    if not context or descriptor is None or context['snapshot']['tank_id']!=descriptor.type.compactDescr:
        return False
    if session.shared.personalEfficiencyCtrl is None:return False
    vehicle=avatar.arena.vehicles.get(avatar.playerVehicleID,{})
    owner=vehicle.get('accountDBID')
    if owner is not None and owner!=context['account']:
        _log.warning('Own MoE snapshot owner mismatch; battle panel skipped')
        return True
    model=presenter.getViewModel()._getViewModel(_INDEX)
    # Read the existing cache only. This does not start an HTTP request in battle.
    controller=BattleController(model,context,session,garage._FOLDER,
        get_service(garage._FOLDER).cache,bonus==ARENA_BONUS_TYPE.REGULAR)
    # Battle Gameface can draw the panel without delivering DOM mouse input.
    try:
        import GUI
        import Keys
        from gui import InputHandler
        from l4mp_moe_input import BattleDrag, ControlKeyBridge

        def cursor():
            cursor_state = GUI.mcursor()
            pressed = BigWorld.isKeyDown(Keys.KEY_LEFTMOUSE)
            if not cursor_state.visible or not cursor_state.inFocus or not cursor_state.inWindow:
                return None, pressed
            x, y = cursor_state.position
            return ((1. + x) * .5, (1. - y) * .5), pressed

        controller.native_drag = BattleDrag(BigWorld.callback, BigWorld.cancelCallback,
            cursor, controller.preview, controller.save_position, controller.cursor_unavailable)
        controller.input_bridge=ControlKeyBridge(InputHandler.g_instance,
            (Keys.KEY_LCONTROL,Keys.KEY_RCONTROL),BigWorld.isKeyDown,controller.allow_drag)
        controller.input_bridge.start()
        controls = (Keys.KEY_LCONTROL, Keys.KEY_RCONTROL)
        shifts = (Keys.KEY_LSHIFT, Keys.KEY_RSHIFT)
        arrows = {Keys.KEY_LEFTARROW: (-.03, 0.), Keys.KEY_RIGHTARROW: (.03, 0.),
                  Keys.KEY_UPARROW: (0., -.03), Keys.KEY_DOWNARROW: (0., .03)}
        controller.cursor_keys = (BigWorld.isKeyDown, controls, shifts, arrows)
        InputHandler.g_instance.onKeyDown += controller.drag_key
    except Exception:
        if controller.native_drag is not None:
            controller.native_drag.stop()
        controller.native_drag = None
        controller.send()
        _log.warning('Native Ctrl observer unavailable; DOM Ctrl-drag retained',exc_info=True)
    from gui.shared import g_eventBus,events,EVENT_BUS_SCOPE
    g_eventBus.addListener(events.GameEvent.GUI_VISIBILITY,controller.visibility,scope=EVENT_BUS_SCOPE.BATTLE)
    g_eventBus.addListener(events.GameEvent.SHOW_CURSOR,controller.cursor_shown,scope=EVENT_BUS_SCOPE.GLOBAL)
    _controllers[presenter]=controller
    _log.info('Own battle MoE 0.1.6 attached (native drag=%s, keyboard move=%s)',
              controller.native_drag is not None, controller.cursor_keys is not None)
    return True


def _attempt(presenter,index=0):
    _pending.pop(presenter,None)
    try:
        if _attach(presenter):return
    except Exception:
        if index>=3:
            _log.exception('Own battle MoE pilot could not attach; native battle retained')
            return
    if index<3:
        import BigWorld
        _pending[presenter]=BigWorld.callback((.1,.5,1.5)[index],
                                             lambda:_attempt(presenter,index+1))
    else:
        _log.warning('Own battle MoE data unavailable after bounded startup; panel skipped')


def _detach(presenter):
    token=_pending.pop(presenter,None)
    if token is not None:
        import BigWorld
        BigWorld.cancelCallback(token)
    controller=_controllers.pop(presenter,None)
    if controller is None:return
    from gui.shared import g_eventBus,events,EVENT_BUS_SCOPE
    g_eventBus.removeListener(events.GameEvent.GUI_VISIBILITY,controller.visibility,scope=EVENT_BUS_SCOPE.BATTLE)
    g_eventBus.removeListener(events.GameEvent.SHOW_CURSOR,controller.cursor_shown,scope=EVENT_BUS_SCOPE.GLOBAL)
    controller.stop()


def init():
    if _hooks:return
    from openwg_gameface import gf_mod_inject
    from gui.mods.mod_l4mp_moe import MoeModel
    from gui.impl.gen.view_models.views.battle.shared.gun_state_model import GunStateModel
    from gui.impl.battle.shared.vehicle.gun_state_presenter import GunStatePresenter
    model_init=GunStateModel._initialize
    original_load=GunStatePresenter._onLoading
    original_finalize=GunStatePresenter._finalize
    def initialize(model):
        model_init(model)
        model._addViewModelProperty('l4mpMoe',MoeModel())
        gf_mod_inject(model,'l4mp_moe_battle',modules=['coui://gui/gameface/mods/l4mp/moe/MoeBattlePanel.js'])
    def loading(presenter,*args,**kwargs):
        result=original_load(presenter,*args,**kwargs)
        try:
            _detach(presenter);_attempt(presenter)
        except Exception:
            _log.exception('Own battle MoE pilot could not attach; native battle retained')
        return result
    def finalize(presenter,*args,**kwargs):
        try:_detach(presenter)
        except Exception:_log.exception('Own battle MoE cleanup failed')
        return original_finalize(presenter,*args,**kwargs)
    for cls,name,original,replacement in (
            (GunStateModel,'_initialize',model_init,initialize),
            (GunStatePresenter,'_onLoading',original_load,loading),
            (GunStatePresenter,'_finalize',original_finalize,finalize)):
        _hooks.append((cls,name,original,replacement));setattr(cls,name,replacement)


def fini():
    for presenter in set(_controllers)|set(_pending):
        try:_detach(presenter)
        except Exception:_log.exception('Own battle MoE shutdown failed')
    for cls,name,original,replacement in reversed(_hooks):
        current=getattr(cls,name)
        if getattr(current,'im_func',current) is replacement:setattr(cls,name,original)
    del _hooks[:]


# --- Restore missing MoE context and retry attachment ---
_base_attach = _attach
_attach_delays = (0.1, 0.5, 1.5, 2.0, 4.0)


def _number_in_range(value, lower, upper):
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return value if lower <= value <= upper else None


def _cached_context(garage, owner, tank_id):
    # Select the account from our own battle vehicle. Never scan other accounts.
    from helpers import dependency
    from skeletons.gui.shared import IItemsCache
    from l4mp_moe_data import native_snapshot

    saved = Store(garage._FOLDER, owner).data['ratings'].get(str(tank_id))
    saved = saved if isinstance(saved, dict) else {}
    rating = _number_in_range(saved.get('rating'), 0, 100)
    delta = _number_in_range(saved.get('delta'), -100, 100)
    average = _number_in_range(saved.get('average'), 0, float('inf'))
    if average is None or rating is None:
        try:
            items = dependency.instance(IItemsCache).items
            native = native_snapshot(items.getVehicleDossier(tank_id), tank_id)
            if average is None:
                average = native.get('average')
            if rating is None:
                rating = _number_in_range(native.get('rating'), 0, 100)
        except (AttributeError, KeyError, TypeError, ValueError, RuntimeError):
            pass
    if rating is None:
        return None
    return {'account': owner, 'snapshot': {
        'tank_id': tank_id, 'rating': rating, 'confirmed': {'rating': rating, 'delta': delta},
        'delta': delta, 'average': average, 'live_estimate': None}}


def _attach(presenter):
    import BigWorld
    import BattleReplay
    from constants import ARENA_BONUS_TYPE
    from gui.mods import mod_l4mp_moe as garage

    if BattleReplay.g_replayCtrl.isPlaying:
        return _base_attach(presenter)
    avatar = BigWorld.player()
    arena = getattr(avatar, 'arena', None)
    if getattr(arena, 'bonusType', None) not in (ARENA_BONUS_TYPE.REGULAR, ARENA_BONUS_TYPE.TRAINING):
        return _base_attach(presenter)
    vehicle = arena.vehicles.get(avatar.playerVehicleID) or {}
    owner = vehicle.get('accountDBID')
    descriptor = getattr(avatar, 'vehicleTypeDescriptor', None)
    tank_id = getattr(getattr(descriptor, 'type', None), 'compactDescr', None)
    context = garage._session_context
    if context and context['account'] == owner and context['snapshot']['tank_id'] == tank_id:
        return _base_attach(presenter)
    if not owner or not tank_id:
        return False
    from helpers import dependency
    from skeletons.gui.battle_session import IBattleSessionProvider
    session = dependency.instance(IBattleSessionProvider)
    if session.getArenaDP().isPlayerObserver():
        return _base_attach(presenter)
    if session.shared.personalEfficiencyCtrl is None:
        return False
    restored = _cached_context(garage, owner, tank_id)
    if restored is None:
        return False
    # The battle controller copies its snapshot, so the garage can keep its own context.
    garage._session_context = restored
    try:
        attached = _base_attach(presenter)
        if attached:
            _log.info('Own battle MoE restored from confirmed data for tank %s', tank_id)
        return attached
    finally:
        garage._session_context = context


def _attempt(presenter, index=0):
    import BigWorld
    _pending.pop(presenter, None)
    try:
        if _attach(presenter):
            return
    except Exception:
        if index >= len(_attach_delays):
            _log.exception('Own battle MoE could not attach; native battle retained')
            return
    if index < len(_attach_delays):
        _pending[presenter] = BigWorld.callback(
            _attach_delays[index], lambda: _attempt(presenter, index + 1))
    else:
        _log.warning('Own battle MoE panel unavailable: vehicle, confirmed rating or efficiency controller not ready')
