# -*- coding: utf-8 -*-
"""Restore saved equipment through synchronized, free-only native operations."""
import hashlib
import json
import logging
import os
import shutil
from time import time
from adisp import adisp_process
from l4mp_equipment_plan import layout_key, valid_layout
_log = logging.getLogger('L4mp.Equipment')
_manager = None
_hooks = []
_MISSING = object()
_PROFILE_DIR = os.path.join('mods', 'configs', 'l4mp')
_INVENTORY_SYNC_TIMEOUT = 5.0


def _profile_dir():
    appdata = os.environ.get('APPDATA')
    if appdata:
        return os.path.join(appdata, 'Wargaming.net', 'WorldOfTanks', 'mods', 'l4mp')
    return _PROFILE_DIR


def _ids(vehicle):
    return [item.intCD if item is not None else 0 for item in vehicle.optDevices.installed]


def _equipment(vehicle):
    return set(_ids(vehicle)).union(vehicle.optDevices.setupLayouts.getIntCDs(default=0))


def _key(vehicle):
    return layout_key(vehicle.intCD, vehicle.optDevices.setupLayouts.layoutIndex)


def _ready_vehicle(vehicle):
    return bool(vehicle is not None and vehicle.isInInventory and not
                (vehicle.isInBattle or vehicle.isLocked or vehicle.isInPrebattle or vehicle.isBroken))


def _allowed(answer):
    return bool(answer[0]) if isinstance(answer, tuple) else bool(answer)


def _operation(vehicle, item, step, guard):
    from gui.shared.gui_items.processors import Processor, makeSuccess
    from gui.shared.gui_items.processors.plugins import (VehicleValidator,
                                                        CompatibilityInstallValidator,
                                                        FreeToDemountValidator)
    kind = step['kind']
    slot = step.get('slot')
    class EquipmentOperation(Processor):
        def __init__(self):
            checks = [guard, VehicleValidator(vehicle)]
            if kind == 'install':
                checks.append(CompatibilityInstallValidator(vehicle,item,slot))
            elif kind == 'demount':
                checks.append(FreeToDemountValidator([item]))
            Processor.__init__(self, checks)
            self.result_code = None

        def _request(self, callback):
            import BigWorld
            inventory = BigWorld.player().inventory
            if kind == 'setup':
                inventory.changeVehicleSetupGroup(
                    vehicle.invID, vehicle.optDevices.setupLayouts.groupID, step['layout'],
                    lambda code: self._response(code, callback))
                return
            removing = kind == 'demount'
            inventory.equipOptionalDevice(
                vehicle.invID, 0 if removing else item.intCD, slot,
                removing, removing and not item.isRemovable,
                lambda code, *response: self._response(
                    code, callback, ctx=response[-1] if response else None), False)

        def _response(self, code, callback, errStr='', ctx=None):
            self.result_code = code
            return Processor._response(self, code, callback, errStr=errStr, ctx=ctx)

        def _successHandler(self, code, ctx=None):
            return makeSuccess(auxData=ctx)
    return EquipmentOperation()


class EquipmentReturn(object):
    def __init__(self):
        self.active = False
        self.state = dict(layouts={}, disabled=[], active_layouts=[])
        self.path = None
        self.account = None
        self.selected = None
        self.job = None
        self.timer = None
        self.timeout = None
        self.serial = 0
        self.watch = None
        self.last_reason = None
        self.inventory_revision = 0
        self.blocked = False

    def start(self):
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        from skeletons.gui.game_control import IWotPlusController
        from skeletons.gui.app_loader import IAppLoader
        from CurrentVehicle import g_currentVehicle
        self.cache = dependency.instance(IItemsCache)
        self.plus = dependency.instance(IWotPlusController)
        self.loader = dependency.instance(IAppLoader)
        self.current = g_currentVehicle
        self.active = True
        self.current.onChanged += self.changed
        self.cache.onSyncCompleted += self.inventory_synced
        self.plus.onEnabledStatusChanged += self.changed
        self.loader.onGUISpaceEntered += self.changed
        self.loader.onGUISpaceLeft += self.leave
        self.monitor()
        self.changed()

    def garage(self, allow_blocked=False):
        if not self.active or (self.blocked and not allow_blocked):
            return False
        import BigWorld
        from Account import PlayerAccount
        from skeletons.gui.app_loader import GuiGlobalSpaceID
        return (self.loader.getSpaceID() == GuiGlobalSpaceID.LOBBY and
                isinstance(BigWorld.player(), PlayerAccount) and self.cache.isSynced())

    def account_ready(self):
        import BigWorld
        account = BigWorld.player().databaseID
        if account == self.account:
            return
        self.account = account
        digest = hashlib.sha256(str(account)).hexdigest()[:20]
        filename = 'equipment_' + digest + '.json'
        legacy_path = os.path.join(_PROFILE_DIR, filename)
        self.path = os.path.join(_profile_dir(), filename)
        self.state = dict(layouts={}, disabled=[], active_layouts=[])
        candidates = (self.path, self.path + '.bak')
        if self.path != legacy_path:
            candidates += (legacy_path, legacy_path + '.bak')
        for candidate in candidates:
            try:
                with open(candidate, 'rb') as stream:
                    raw = json.load(stream)
                if isinstance(raw, dict) and isinstance(raw.get('layouts'), dict) and isinstance(raw.get('disabled'), list):
                    if 'active_layouts' not in raw:
                        raw['active_layouts'] = sorted(
                            key for key, values in raw['layouts'].items()
                            if key.split(':', 1)[0] not in raw['disabled'] and isinstance(values, list) and any(values))
                    if not isinstance(raw['active_layouts'], list):
                        continue
                    self.state = raw
                    break
            except (IOError, ValueError):
                pass
        else:
            candidate = None
        if candidate in (legacy_path, legacy_path + '.bak') and self.path != legacy_path:
            try:
                self.persist()
                _log.info('Migrated %d saved equipment setups to the player profile', len(self.state['layouts']))
            except (IOError, OSError):
                self.path = legacy_path
                _log.warning('Player profile unavailable; using equipment settings in the mod folder')
        self.selected = None

    def persist(self, state=None):
        folder = os.path.dirname(self.path)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        temporary = self.path + '.tmp'
        with open(temporary, 'wb') as stream:
            stream.write(json.dumps(self.state if state is None else state, sort_keys=True, indent=2).encode('utf8'))
            stream.flush()
            os.fsync(stream.fileno())
        if os.path.isfile(self.path):
            shutil.copyfile(self.path, self.path + '.bak')
        existed = os.path.isfile(self.path)
        if existed:
            os.remove(self.path)
        try:
            os.rename(temporary, self.path)
        except Exception:
            if existed and not os.path.isfile(self.path):
                shutil.copyfile(self.path + '.bak', self.path)
            raise

    def notify(self, text):
        from gui import SystemMessages
        SystemMessages.pushMessage('L4mp: ' + text, type=SystemMessages.SM_TYPE.Information)

    def saved_setup(self, key):
        if key in self.state['active_layouts']:
            return self.state['layouts'].get(key)
        return None

    def save_setup(self, vehicle):
        if self.job is not None or not self.garage(allow_blocked=True) or not _ready_vehicle(vehicle):
            return False
        self.account_ready()
        key, values = _key(vehicle), _ids(vehicle)
        if self.saved_setup(key) is not None or not any(values):
            return False
        layouts = self.state['layouts'].copy()
        layouts[key] = values
        active_layouts = self.state['active_layouts'] + [key]
        disabled = [vehicle_id for vehicle_id in self.state['disabled'] if vehicle_id != str(vehicle.intCD)]
        state = dict(self.state, layouts=layouts, active_layouts=active_layouts, disabled=disabled)
        self.persist(state)
        self.state = state
        self.notify(u'Varustus salvestatud. Automaatne taastamine on aktiivne.')
        return True

    def cancel_setup(self, vehicle):
        if not self.garage(allow_blocked=True) or vehicle is None or not vehicle.isInInventory:
            return False
        self.account_ready()
        key = _key(vehicle)
        if self.saved_setup(key) is None:
            return False
        layouts = self.state['layouts'].copy()
        del layouts[key]
        active_layouts = [active for active in self.state['active_layouts'] if active != key]
        state = dict(self.state, layouts=layouts, active_layouts=active_layouts)
        self.persist(state)
        self.state = state
        self.notify(u'Varustuse salvestus tühistatud.')
        return True

    def cancel_timer(self, name):
        import BigWorld
        token = getattr(self, name)
        if token is not None:
            BigWorld.cancelCallback(token)
            setattr(self, name, None)

    def schedule(self, delay, function):
        import BigWorld
        self.cancel_timer('timer')
        def run():
            self.timer = None
            try:
                function()
            except Exception:
                _log.exception('Equipment return stopped')
                self.finish(False)
        self.timer = BigWorld.callback(delay, run)

    def changed(self, *args):
        if self.active and self.job is None and self.timer is None:
            self.schedule(0.15, self.selection_ready)

    def inventory_synced(self, reason=None, *args):
        if reason is not None:
            from gui.shared.items_cache import CACHE_SYNC_REASON
            if reason != CACHE_SYNC_REASON.INVENTORY_RESYNC:
                self.changed()
                return
        self.inventory_revision += 1
        if self.job is not None and self.job['waiting'] is not None:
            self.schedule(0.0, self.await_inventory)
        else:
            self.changed()

    def subscribed(self):
        try:
            return bool(self.plus.hasSubscription())
        except Exception:
            _log.exception('Equipment subscription status unavailable')
            return False

    def monitor(self):
        import BigWorld
        self.watch = None
        if not self.active:
            return
        try:
            from skeletons.gui.app_loader import GuiGlobalSpaceID
            if (self.loader.getSpaceID() == GuiGlobalSpaceID.LOBBY and
                    self.job is None and self.timer is None):
                self.selection_ready()
        except Exception:
            if self.last_reason != 'monitor_error':
                _log.exception('Equipment selection monitor failed')
                self.last_reason = 'monitor_error'
        finally:
            if self.active:
                self.watch = BigWorld.callback(1.0, self.monitor)

    def skip(self, reason):
        if reason != self.last_reason:
            _log.info('Equipment selection skipped: %s', reason)
            self.last_reason = reason

    def selection_ready(self):
        if self.job is not None:
            return
        if not self.garage():
            return self.skip('blocked' if self.blocked else 'waiting for lobby or inventory sync')
        if not self.current.isPresent() or self.current.item is None:
            return self.skip('no current vehicle')
        self.account_ready()
        vehicle = self.current.item
        selected = (vehicle.invID, _key(vehicle))
        key = selected[1]
        if self.selected != selected:
            self.selected = None
        if not _ready_vehicle(vehicle):
            return self.skip('%s vehicle unavailable' % key)
        if self.selected == selected:
            return
        if not self.subscribed():
            return self.skip('%s no WoT Plus subscription reported' % key)
        saved = self.saved_setup(key)
        if saved is None:
            reason = 'inactive' if key in self.state['layouts'] else 'missing layout'
            return self.skip('%s %s other setups=%s' % (key, reason,
                [k for k in self.state['active_layouts'] if k.split(':')[0] == str(vehicle.intCD)]))
        if not valid_layout(saved, len(_ids(vehicle))):
            return self.skip('%s invalid layout %s' % (key, saved))
        self.last_reason = None
        _log.info('Equipment selection %s saved=%s installed=%s', key, saved, _ids(vehicle))
        self.selected = selected
        _log.info('Checking automatic equipment return for setup %s', selected[1])
        self.restore(vehicle, automatic=True)

    def vehicles(self):
        from gui.shared.utils.requesters import REQ_CRITERIA
        return list(self.cache.items.getVehicles(criteria=REQ_CRITERIA.INVENTORY).values())

    def item(self, item_cd):
        return self.cache.items.getItemByCD(item_cd)

    def compatible(self, vehicle, item_cd, slot):
        item = self.item(item_cd)
        return bool(item is not None and _allowed(item.mayInstall(vehicle, slot)) and
                    not item.hasSimilarDevicesInstalled(vehicle))

    def donors(self, item_cd):
        item = self.item(item_cd)
        if item is None or not self.plus.isFreeToDemount(item):
            return []
        return [vehicle for vehicle in self.vehicles() if _ready_vehicle(vehicle) and
                self.current.item is not None and vehicle.invID != self.current.item.invID and
                item_cd in _equipment(vehicle)]

    def restore(self, vehicle, automatic=False, desired=None, source=None, mode='restore', take_item=None):
        if self.job is not None or not self.garage() or not self.subscribed():
            return
        self.account_ready()
        if not _ready_vehicle(vehicle) or not self.current.isPresent() or self.current.item.invID != vehicle.invID:
            if not automatic:
                self.notify('Select this tank first.')
            return
        saved = desired if desired is not None else self.saved_setup(_key(vehicle))
        if mode == 'demount':
            saved = _ids(vehicle)
        if not valid_layout(saved, len(_ids(vehicle))):
            if not automatic:
                self.notify('Save an equipment setup first.')
            return
        self.selected = (vehicle.invID, _key(vehicle))
        self.serial += 1
        self.job = dict(token=self.serial, target=vehicle.invID, key=_key(vehicle),
                        desired=list(saved), automatic=automatic, source=source,
                        mode=mode, take_item=take_item, moved=0, waiting=None,
                        pending=None, serial_only=False, sync_retries=set(), failed_slots=set(), displaced=None,
                        donor_layout=None, locked_donors=set(), started=time())
        self.advance()

    def valid(self):
        import BigWorld
        return (self.job is not None and self.garage() and self.subscribed() and
                BigWorld.player().databaseID == self.account and
                (not self.job['automatic'] or self.saved_setup(self.job['key']) is not None) and
                self.current.isPresent() and _ready_vehicle(self.current.item) and
                self.current.item.invID == self.job['target'] and _key(self.current.item) == self.job['key'])

    def snapshot(self, vehicle):
        return dict(id=vehicle.invID, ready=_ready_vehicle(vehicle), installed=_ids(vehicle),
                    equipment=_equipment(vehicle),
                    protected=str(vehicle.intCD) in self.state['disabled'])

    def target_vehicle(self):
        vehicle = self.cache.items.getVehicle(self.job['target'])
        if _ready_vehicle(vehicle) and _key(vehicle) == self.job['key']:
            return vehicle

    def can_displace(self, vehicle, slot, item):
        layouts = vehicle.optDevices.setupLayouts
        return (item is not None and _ids(vehicle)[slot] == item.intCD and
                self.plus.isFreeToDemount(item) and
                not any(item.intCD in layouts.getIntCDs(setupIdx=index)
                        for index in layouts.setups if index != layouts.layoutIndex))

    def has_conflict(self, vehicle, item, slot):
        if not item.hasSimilarDevicesInstalled(vehicle):
            return False
        if not _ids(vehicle)[slot]:
            return True
        return any(not item.descriptor.checkCompatibilityWithOther(other.descriptor)
                   for index, other in enumerate(vehicle.optDevices.installed)
                   if other is not None and index != slot)

    def restore_steps(self, vehicle, current, job):
        started = time()
        donors = None
        steps = []
        used_sources = set()
        planned_items = []
        for slot, wanted in enumerate(job['desired']):
            if not wanted or current[slot] == wanted or slot in job['failed_slots']:
                continue
            item = self.item(wanted)
            occupant = self.item(current[slot]) if current[slot] else None
            compatible = item is not None and _allowed(item.mayInstall(vehicle, slot))
            similar = item is not None and self.has_conflict(vehicle, item, slot)
            replaceable = not current[slot] or self.can_displace(vehicle, slot, occupant)
            free = item is not None and self.plus.isFreeToDemount(item)
            in_depot = item is not None and item.inventoryCount > 0 and job['source'] is None
            if not in_depot or not (compatible and not similar and replaceable):
                if donors is None:
                    donors = sorted((self.snapshot(v) for v in self.vehicles()
                                     if v.invID != job['target'] and
                                     (job['source'] is None or v.invID == job['source'])),
                                    key=lambda donor: donor['id'])
                present = [v for v in donors if wanted in v['equipment']]
                ready = [v for v in present if v['ready'] and v['id'] not in job['locked_donors']]
                unprotected = [v for v in ready if not v['protected'] or v['id'] == job['source']]
                fitting = unprotected if compatible else []
                dissimilar = fitting if not similar else []
                eligible = dissimilar if free else []
                _log.info('Equipment donor scan: setup=%s slot=%d item=%d occupied=%d '
                          'candidates=%d with_item=%d _ready_vehicle=%d after_protected=%d '
                          'compatible=%d after_hasSimilarDevicesInstalled=%d isFreeToDemount=%d '
                          'target_replaceable=%s elapsed_ms=%.0f',
                          job['key'], slot, wanted, current[slot], len(donors), len(present),
                          len(ready), len(unprotected), len(fitting), len(dissimilar), len(eligible),
                          replaceable, (time() - started) * 1000)
            else:
                eligible = []
            if not compatible or similar or not replaceable:
                continue
            if any(other.intCD == wanted or (hasattr(item, 'descriptor') and
                   not item.descriptor.checkCompatibilityWithOther(other.descriptor))
                   for other in planned_items):
                continue
            if in_depot:
                if occupant is not None:
                    if not steps:
                        return [dict(kind='demount', source=vehicle.invID, target=vehicle.invID,
                                     item=occupant.intCD, slot=slot, replacement=wanted)]
                    continue
                step = dict(kind='install', item=wanted, slot=slot, target=vehicle.invID)
            else:
                available = [v for v in eligible if v['id'] not in used_sources]
                donor = next((v for v in available if wanted in v['installed']),
                             available[0] if available else None)
                if donor is None:
                    continue
                step = dict(kind='demount', item=wanted, source=donor['id'],
                            target=vehicle.invID, targetSlot=slot, occupant=current[slot])
                if wanted not in donor['installed']:
                    if not steps:
                        return [step]
                    continue
                used_sources.add(donor['id'])
            steps.append(step)
            planned_items.append(item)
            if job['serial_only'] or job['source'] is not None:
                break
        return steps

    def advance(self):
        if self.job is None or self.job['pending'] is not None:
            return
        if self.job['waiting'] is not None:
            self.await_inventory()
            return
        if not self.valid():
            self.finish(False)
            return
        vehicle, job = self.target_vehicle(), self.job
        if vehicle is None:
            self.finish(False)
            return
        current = _ids(vehicle)
        if job['mode'] == 'take':
            source = self.cache.items.getVehicle(job['source'])
            if _ready_vehicle(source) and job['take_item'] in _equipment(source):
                self.perform(dict(kind='demount', source=source.invID, target=vehicle.invID,
                                  item=job['take_item']), job['token'])
            else:
                self.finish(False)
            return
        if job['mode'] == 'demount':
            for item_cd in current:
                if item_cd and self.plus.isFreeToDemount(self.item(item_cd)):
                    self.perform(dict(kind='demount', source=vehicle.invID, target=vehicle.invID,
                                      item=item_cd), job['token'])
                    return
            self.finish(True)
            return
        if job['displaced'] is not None:
            slot, _ = job['displaced']
            step = dict(kind='install', target=vehicle.invID, item=job['desired'][slot], slot=slot)
            if self.preflight(step, job['token']):
                self.perform(step, job['token'])
            else:
                self.restore_displaced()
            return
        steps = self.restore_steps(vehicle, current, job)
        if not steps:
            complete = all(not wanted or current[i] == wanted for i,wanted in enumerate(job['desired']))
            if job['automatic'] and not complete:
                _log.info('Automatic equipment return incomplete for setup %s: wanted=%s, installed=%s',
                          job['key'], job['desired'], current)
            self.finish(complete)
            return
        if len(steps) == 1:
            self.perform(steps[0], job['token'])
        else:
            self.send_batch(steps, job['token'])

    def step_confirmed(self, step):
        vehicle = self.cache.items.getVehicle(step.get('source', step.get('target')))
        if vehicle is None:
            return False
        if step['kind'] == 'setup':
            return vehicle.optDevices.setupLayouts.layoutIndex == step['layout']
        if step['kind'] == 'install':
            return _key(vehicle) == self.job['key'] and _ids(vehicle)[step['slot']] == step['item']
        item = self.item(step['item'])
        return (item is not None and item.intCD not in _equipment(vehicle) and
                item.inventoryCount > step['depot_before'])

    def await_inventory(self, expired=False):
        job = self.job
        if job is None or job['waiting'] is None:
            return
        waiting, rejected = job['waiting']
        missing = [step for step in waiting if not self.step_confirmed(step)]
        if missing and not expired:
            self.schedule(0.1, self.await_inventory)
            return
        self.cancel_timer('timeout')
        job['waiting'] = None
        for step in waiting:
            if step not in missing:
                _log.info('Equipment %s inventory confirmed: setup=%s item=%s slot=%s elapsed_ms=%.0f',
                          step['kind'], job['key'], step.get('item'), step.get('slot'),
                          (time() - step['accepted_at']) * 1000)
                if step['kind'] == 'install' and not step.get('rollback'):
                    job['moved'] += 1
        if missing:
            for step in missing:
                _log.warning('Equipment %s inventory update missing: setup=%s item=%s slot=%s elapsed_ms=%.0f',
                             step['kind'], job['key'], step.get('item'), step.get('slot'),
                             (time() - step['accepted_at']) * 1000)
            # Retry only an empty, still eligible slot after an authoritative sync.
            if all(self.retryable_install(step, job) for step in missing):
                job['sync_retries'].update((step['slot'], step['item']) for step in missing)
                job['serial_only'] = True
                self.advance()
            else:
                self.finish(False)
            return
        self.complete_batch(waiting, rejected)

    def retryable_install(self, step, job):
        return (step['kind'] == 'install' and not step.get('rollback') and
                self.inventory_revision > step['revision'] and
                (step['slot'], step['item']) not in job['sync_retries'] and
                self.preflight(step, job['token']))

    def complete_batch(self, accepted, rejected):
        from AccountCommands import RES_COOLDOWN, RES_LOCKED_VEHICLE, RES_RATE_LIMIT_COOLDOWN
        job = self.job
        if rejected:
            if job['serial_only'] or len(accepted) + len(rejected) == 1:
                step, code = rejected[0]
                retries = step.get('cooldown_retries', 0)
                if code in (RES_COOLDOWN, RES_RATE_LIMIT_COOLDOWN) and retries < 3:
                    step['cooldown_retries'] = retries + 1
                    self.schedule(0.5, lambda: self.perform(step, job['token']))
                elif code == RES_LOCKED_VEHICLE and self.skip_locked_donor(step):
                    return
                elif job['displaced'] is not None and not step.get('rollback'):
                    self.restore_displaced()
                elif job['serial_only'] and job['mode'] == 'restore' and 'replacement' not in step and (
                        step['kind'] == 'install' or 'targetSlot' in step):
                    job['failed_slots'].add(step['slot'] if step['kind'] == 'install' else step['targetSlot'])
                    self.advance()
                else:
                    self.finish(False)
                return
            job['serial_only'] = True
            for step, code in rejected:
                if code == RES_LOCKED_VEHICLE and step.get('source') not in (None, job['target']):
                    job['locked_donors'].add(step['source'])
            _log.info('Equipment pipeline reverting to serial: setup=%s elapsed_ms=%.0f',
                      job['key'], (time() - job['started']) * 1000)
            delay = 0.5 if any(code in (RES_COOLDOWN, RES_RATE_LIMIT_COOLDOWN)
                               for _, code in rejected) else 0.0
            self.schedule(delay, self.advance)
            return
        if len(accepted) == 1:
            step = accepted[0]
            if step['kind'] == 'setup':
                if step.get('switch_for') is not None:
                    self.perform(step['switch_for'], job['token'])
                elif step.get('resume') is not None:
                    step['resume']()
                else:
                    self.finish(False)
                return
            if step['kind'] == 'demount':
                if not self.reset_donor(lambda: self.after_demount(step)):
                    self.after_demount(step)
                return
            if step.get('rollback'):
                self.finish(False)
                return
            if job['displaced'] is not None:
                job['displaced'] = None
        self.advance()

    def after_demount(self, step):
        if not self.valid():
            self.finish(False)
        elif self.job['mode'] == 'take':
            self.finish(True)
        elif self.job['mode'] == 'demount':
            self.advance()
        else:
            if step.get('replacement') is not None:
                self.job['displaced'] = (step['slot'], step['item'])
            self.job['source'] = None
            self.advance()

    def restore_displaced(self):
        job = self.job
        slot, prior = job['displaced']
        step = dict(kind='install', target=job['target'], item=prior, slot=slot, rollback=True)
        if self.preflight(step, job['token']):
            self.perform(step, job['token'])
        else:
            self.finish(False)

    def reset_donor(self, resume=None, continue_if_locked=False):
        layout = self.job['donor_layout']
        self.job['donor_layout'] = None
        if layout is None:
            return False
        source_id, original, temporary = layout
        step = dict(kind='setup', source=source_id, layout=original, current_layout=temporary,
                    resume=resume, continue_if_locked=continue_if_locked)
        if not self.preflight(step, self.job['token']):
            return False
        self.perform(step, self.job['token'])
        return True

    def preflight(self, step, token):
        if step['kind'] == 'setup':
            import BigWorld
            if not (self.job is not None and self.job['token'] == token and self.garage() and
                    self.subscribed() and BigWorld.player().databaseID == self.account):
                return False
            pending = step.get('switch_for')
            if pending is not None and not self.preflight(pending, token):
                return False
            source = self.cache.items.getVehicle(step['source'])
            return (_ready_vehicle(source) and
                    source.optDevices.setupLayouts.layoutIndex == step['current_layout'] and
                    step['layout'] in source.optDevices.setupLayouts.setups)
        if not self.valid() or self.job['token'] != token:
            return False
        item = self.item(step['item'])
        target = self.target_vehicle()
        if item is None or target is None:
            return False
        if step['kind'] == 'install':
            return (target.optDevices.installed[step['slot']] is None and
                    item.inventoryCount > 0 and self.compatible(target, item.intCD, step['slot']))
        source = self.cache.items.getVehicle(step['source'])
        if not (_ready_vehicle(source) and item.intCD in _equipment(source) and
                ('slot' not in step or _ids(source)[step['slot']] == item.intCD) and
                self.plus.isFreeToDemount(item)):
            return False
        if 'replacement' in step:
            replacement = self.item(step['replacement'])
            return (replacement is not None and replacement.inventoryCount > 0 and
                    _allowed(replacement.mayInstall(target, step['slot'])) and
                    not self.has_conflict(target, replacement, step['slot']) and
                    self.can_displace(target, step['slot'], item))
        if source.invID != target.invID and self.job['mode'] == 'restore':
            slot = step['targetSlot']
            occupant = _ids(target)[slot]
            return (occupant == step['occupant'] and
                    (not occupant or self.can_displace(target, slot, self.item(occupant))) and
                    _allowed(item.mayInstall(target, slot)) and not self.has_conflict(target, item, slot) and
                    source.invID not in self.job['locked_donors'] and
                    (source.invID == self.job['source'] or
                     str(source.intCD) not in self.state['disabled']))
        return True

    def perform(self, step, token):
        if not self.preflight(step, token):
            _log.info('Equipment %s skipped: tank, slot or inventory changed', step['kind'])
            if self.job is not None and self.job['displaced'] is not None and not step.get('rollback'):
                self.restore_displaced()
            else:
                self.finish(False)
            return
        if step['kind'] == 'demount':
            vehicle = self.cache.items.getVehicle(step['source'])
            if step['item'] not in _ids(vehicle):
                layouts = vehicle.optDevices.setupLayouts
                other = next((index for index in sorted(layouts.setups)
                              if index != layouts.layoutIndex and
                              step['item'] in layouts.getIntCDs(setupIdx=index)), None)
                if other is None or self.job['donor_layout'] is not None:
                    self.finish(False)
                    return
                original = layouts.layoutIndex
                self.job['donor_layout'] = (vehicle.invID, original, other)
                self.perform(dict(kind='setup', source=vehicle.invID, layout=other,
                                  current_layout=original, switch_for=step), token)
                return
        self.send_batch([step], token)

    def send_batch(self, steps, token):
        import BigWorld
        job = self.job
        job['pending'] = dict(remaining=len(steps), accepted=[], rejected=[], unknown=False)
        self.timeout = BigWorld.callback(30.0, lambda: self.timed_out(token))
        if len(steps) > 1:
            _log.info('Equipment pipeline: setup=%s requests=%d elapsed_ms=%.0f',
                      job['key'], len(steps), (time() - job['started']) * 1000)
        for step in steps:
            self.send_step(step, token)

    @adisp_process
    def send_step(self, step, token):
        started = time()
        code = None
        accepted = False
        unknown = False
        try:
            from gui.shared.gui_items.processors import makeSuccess, makeError
            from gui.shared.gui_items.processors.plugins import SyncValidator
            if self.preflight(step, token):
                manager = self

                class Guard(SyncValidator):
                    def _validate(self):
                        return makeSuccess() if manager.preflight(step, token) else makeError('l4mp_state_changed')

                kind = step['kind']
                vehicle = self.target_vehicle() if kind == 'install' else self.cache.items.getVehicle(step['source'])
                item = self.item(step['item']) if kind != 'setup' else None
                if kind == 'demount':
                    step['slot'] = _ids(vehicle).index(item.intCD)
                    step['depot_before'] = item.inventoryCount
                step['revision'] = self.inventory_revision
                processor = _operation(vehicle, item, step, Guard())
                unknown = True
                result = yield processor.request()
                unknown = False
                code = processor.result_code
                accepted = bool(getattr(result, 'success', False))
        except Exception:
            _log.exception('Native equipment %s failed', step['kind'])
        self.step_response(step, token, accepted, code, unknown, started)

    def step_response(self, step, token, accepted, code, unknown, started):
        import BigWorld
        job = self.job
        if job is None or job['token'] != token:
            return
        pending = job['pending']
        request_ms = (time() - started) * 1000
        if accepted:
            step['accepted_at'] = time()
            pending['accepted'].append(step)
            _log.info('Equipment %s accepted: setup=%s automatic=%s item=%s slot=%s request_ms=%.0f',
                      step['kind'], job['key'], job['automatic'], step.get('item'), step.get('slot'), request_ms)
        else:
            pending['rejected'].append((step, code))
            pending['unknown'] |= unknown
            _log.warning('Equipment %s rejected: setup=%s item=%s slot=%s code=%s request_ms=%.0f',
                         step['kind'], job['key'], step.get('item'), step.get('slot'), code, request_ms)
        pending['remaining'] -= 1
        if pending['remaining']:
            return
        job['pending'] = None
        self.cancel_timer('timeout')
        if pending['unknown']:
            self.timed_out(token)
        elif pending['accepted']:
            job['waiting'] = pending['accepted'], pending['rejected']
            self.timeout = BigWorld.callback(_INVENTORY_SYNC_TIMEOUT, lambda: self.await_inventory(expired=True))
            self.schedule(0.0, self.await_inventory)
        else:
            self.schedule(0.0, lambda: self.complete_batch([], pending['rejected']))


    def skip_locked_donor(self, step):
        job = self.job
        source = step.get('source')
        if source is None or source == job['target']:
            return False
        job['locked_donors'].add(source)
        if step.get('continue_if_locked'):
            self.schedule(0.25, step['resume'])
            return True
        if (job['source'] is not None or job['mode'] != 'restore' or
                (step['kind'] == 'setup' and not step.get('switch_for'))):
            return False
        if not self.reset_donor(self.advance, continue_if_locked=True):
            self.schedule(0.25, self.advance)
        return True

    def timed_out(self, token):
        self.timeout = None
        if self.job is not None and self.job['token'] == token:
            self.blocked = True
            _log.error('Equipment request timed out; auto return paused until next garage session')
            self.finish(False)

    def finish(self, success):
        self.cancel_timer('timer')
        self.cancel_timer('timeout')
        if not success and self.job is not None and self.reset_donor():
            return
        job, self.job = self.job, None
        if job is not None:
            _log.info('Equipment transfer finished: setup=%s success=%s moved=%d elapsed_ms=%.0f',
                      job['key'], success, job['moved'], (time() - job['started']) * 1000)
        if job is not None and (not job['automatic'] or (
                self.saved_setup(job['key']) is not None and (job['moved'] or job['locked_donors']))):
            if success:
                self.notify('Equipment moved to depot.' if job['mode'] in ('demount','take') else 'Equipment restored.')
            elif job['locked_donors']:
                self.notify('Some equipment could not be restored because its source tank is locked.')
            else:
                self.notify('Equipment return stopped. Unavailable or occupied slots were left unchanged.')
        if self.active and not self.blocked:
            self.changed()

    def leave(self, *args):
        self.cancel_timer('timer')
        self.cancel_timer('timeout')
        self.job = None
        self.selected = None
        self.account = None
        self.blocked = False

    def stop(self):
        self.active = False
        self.cancel_timer('watch')
        self.current.onChanged -= self.changed
        self.cache.onSyncCompleted -= self.inventory_synced
        self.plus.onEnabledStatusChanged -= self.changed
        self.loader.onGUISpaceEntered -= self.changed
        self.loader.onGUISpaceLeft -= self.leave
        self.leave()


def _menu_vehicle(handler):
    if _manager is None or not _manager.garage(allow_blocked=True):
        return None
    _manager.account_ready()
    if hasattr(handler, 'getVehInvID'):
        return _manager.cache.items.getVehicle(handler.getVehInvID())
    return _manager.current.item if _manager.current.isPresent() else None


def _is_selected(vehicle):
    return bool(vehicle is not None and _manager.current.isPresent() and
                _manager.current.item.invID == vehicle.invID)


def _experimental_menu(handler, vehicle):
    from helpers import getClientLanguage
    item_cd = int(getattr(handler, '_intCD', 0) or 0)
    item = _manager.item(item_cd) if item_cd else None
    if not getattr(item, 'isModernized', False):
        return None
    choices = []
    for source in sorted(_manager.vehicles(), key=lambda tank: tank.userName):
        if not _ready_vehicle(source) or item_cd not in _ids(source):
            continue
        action = 'l4mp_eq_manual:%d:%d:%d' % (vehicle.invID, source.invID, item_cd)
        choices.append(handler._makeItem(action, source.userName))
    if choices:
        labels = {'et': u'Eemalda tankilt lattu', 'de': u'Vom Fahrzeug ins Lager ausbauen',
                  'pl': u'Zdemontuj z pojazdu do magazynu', 'ru': u'Снять с машины на склад'}
        return handler._makeItem('l4mp_eq_manual_sources',
                                 labels.get(getClientLanguage(), 'Demount from tank to depot'),
                                 optSubMenu=choices)


def _menu_options(original):
    def options(self, *args, **kwargs):
        result = list(original(self, *args, **kwargs) or [])
        try:
            vehicle = _menu_vehicle(self)
            if vehicle is None or not vehicle.isInInventory:
                return result
            usable = _ready_vehicle(vehicle) and _manager.job is None
            selected = usable and not _manager.blocked and _is_selected(vehicle) and _manager.plus.hasSubscription()
            key = _key(vehicle)
            saved = _manager.saved_setup(key)
            setup = 'I' if vehicle.optDevices.setupLayouts.layoutIndex == 0 else 'II'
            result.append(self._makeSeparator())
            if saved is None:
                result.append(self._makeItem('l4mp_eq_save:' + key, u'Salvesta varustus (%s)' % setup,
                                             {'enabled': usable and any(_ids(vehicle))}))
            else:
                result.append(self._makeItem('l4mp_eq_cancel:' + key, u'Tühista salvestus (%s)' % setup))
            # Equipment-item/slot menus additionally offer explicit donor choice.
            if not hasattr(self, 'getVehInvID') and usable and _is_selected(vehicle):
                manual = _experimental_menu(self, vehicle)
                if manual is not None:
                    result.append(manual)
            if not hasattr(self, 'getVehInvID') and selected:
                item_cd = int(getattr(self,'_intCD',0) or 0)
                installed = _ids(vehicle)
                slot = None
                if item_cd:
                    slot = next((i for i,current in enumerate(installed)
                                 if not current and _manager.compatible(vehicle,item_cd,i)), None)
                else:
                    slot_index = getattr(self, '_installedSlotId', None)
                    if (isinstance(slot_index, (int, long)) and 0 <= slot_index < len(installed)
                            and not installed[slot_index] and valid_layout(saved, len(installed))):
                        wanted = saved[slot_index]
                        if wanted and _manager.compatible(vehicle, wanted, slot_index):
                            item_cd, slot = wanted, slot_index
                if item_cd:
                    donor_options = []
                    for source in sorted(_manager.donors(item_cd),key=lambda v:v.userName):
                        action = ('l4mp_eq_move:%d:%d:%d' % (source.invID,item_cd,slot) if slot is not None
                                  else 'l4mp_eq_take:%d:%d' % (source.invID,item_cd))
                        donor_options.append(self._makeItem(action, source.userName))
                    if donor_options:
                        title = 'Transfer from another tank' if slot is not None else 'Take from another tank to depot'
                        result.append(self._makeItem('l4mp_eq_sources', title, optSubMenu=donor_options))
        except Exception:
            _log.exception('Could not add equipment menu')
        return result
    return options


def _menu_select(original):
    def select(self, option_id, *args, **kwargs):
        if not isinstance(option_id,basestring) or not option_id.startswith('l4mp_eq_'):
            return original(self,option_id,*args,**kwargs)
        try:
            vehicle = _menu_vehicle(self)
            if vehicle is None:
                return
            action, _, setup_key = option_id.partition(':')
            if action in ('l4mp_eq_save', 'l4mp_eq_cancel'):
                if setup_key == _key(vehicle):
                    if action == 'l4mp_eq_save':
                        _manager.save_setup(vehicle)
                    else:
                        _manager.cancel_setup(vehicle)
                return
            if _manager.job is not None:
                return
            if action == 'l4mp_eq_manual':
                from gui.shared.gui_items.items_actions import factory
                target_id, source_id, item_cd = map(int, setup_key.split(':'))
                source = _manager.cache.items.getVehicle(source_id)
                if vehicle.invID != target_id or not _is_selected(vehicle) or not _ready_vehicle(source):
                    return
                installed = _ids(source)
                item = _manager.item(item_cd)
                if item_cd in installed and getattr(item, 'isModernized', False):
                    factory.doAction(factory.REMOVE_OPT_DEVICE, source, item,
                                     installed.index(item_cd), False, forFitting=False, everywhere=True)
                return
            if option_id.startswith('l4mp_eq_take:'):
                _,source,item = option_id.split(':')
                _manager.restore(vehicle, desired=[0]*len(_ids(vehicle)), source=int(source),
                                 mode='take', take_item=int(item))
            elif option_id.startswith('l4mp_eq_move:'):
                _,source,item,slot = option_id.split(':')
                source,item,slot = int(source),int(item),int(slot)
                desired = [0]*len(_ids(vehicle))
                if 0 <= slot < len(desired):
                    desired[slot] = item
                    _manager.restore(vehicle,desired=desired,source=source)
        except Exception:
            _log.exception('Equipment menu action stopped')
    return select


def _hook(cls,name,factory):
    descriptor = cls.__dict__.get(name,_MISSING)
    original = getattr(cls,name)
    wrapped = factory(original)
    setattr(cls,name,wrapped)
    _hooks.append((cls,name,descriptor,wrapped))


def init():
    global _manager
    if _manager is not None:
        return
    try:
        with open(os.path.join('mods','configs','l4mp','equipment.json'),'rb') as stream:
            config = json.load(stream)
            if isinstance(config,dict) and config.get('enabled',True) is False:
                return
    except (IOError,ValueError):
        pass
    from gui.Scaleform.daapi.view.lobby.hangar.hangar_cm_handlers import VehicleContextMenuHandler
    from gui.Scaleform.daapi.view.lobby.tank_setup.context_menu.opt_device import (HangarOptDeviceSlotContextMenu,
                                                                              OptDeviceItemContextMenu,
                                                                              OptDeviceSlotContextMenu)
    _manager = EquipmentReturn()
    _manager.start()
    for cls in (VehicleContextMenuHandler,HangarOptDeviceSlotContextMenu,OptDeviceItemContextMenu,OptDeviceSlotContextMenu):
        _hook(cls,'_generateOptions',_menu_options)
        _hook(cls,'onOptionSelect',_menu_select)
    _log.info('L4mp Equipment 0.3.5 loaded')


def fini():
    global _manager
    if _manager is not None:
        _manager.stop()
        _manager = None
    for cls,name,descriptor,wrapped in reversed(_hooks):
        current = getattr(cls,name)
        if getattr(current,'im_func',current) is wrapped:
            if descriptor is _MISSING:
                delattr(cls,name)
            else:
                setattr(cls,name,descriptor)
    del _hooks[:]
