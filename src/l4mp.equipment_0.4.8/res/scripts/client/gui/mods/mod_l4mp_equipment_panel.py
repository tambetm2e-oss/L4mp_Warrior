# -*- coding: utf-8 -*-
"""L4mp Equipment Panel 0.3.2: own button and panel in the garage vehicle menu row. SAVE calls the l4mp.equipment module's own save (no items are installed, removed or bought)."""
import json
import logging

_log = logging.getLogger('L4mp.EquipmentPanel')
_hooks = []
_models = []
_URL = 'coui://gui/gameface/mods/l4mp/equipment/EquipmentPanel.js'


def _make_model():
    from frameworks.wulf import ViewModel

    class L4mpEqModel(ViewModel):
        __slots__ = ('onAction',)

        def __init__(self):
            super(L4mpEqModel, self).__init__(properties=2, commands=1)

        def _initialize(self):
            super(L4mpEqModel, self)._initialize()
            self._addStringProperty('payload', '{}')
            self._addStringProperty('reply', '{}')
            self.onAction = self._addCommand('onAction')

        def send(self, value):
            with self.transaction():
                self._setString(1, value)

    return L4mpEqModel


_seq = [0]


def _equipment_module():
    import sys
    for key in list(sys.modules):
        if key.endswith('mod_l4mp_equipment') and sys.modules[key] is not None:
            mod = sys.modules[key]
            manager = getattr(mod, '_manager', None)
            if manager is not None:
                return manager, mod
    return None, None


_logged_icons = set()
_logged_kinds = set()


def _item_kind(item, keys, cd):
    """Class of an equipment item as the game marks it: trp (Trophy, pink bars by level), dlx (Deluxe, purple chevrons), exp (Experimental), '' (regular). Returns (kind, level). Read-only; also logged once per item so the rule can be checked."""
    probes = {}
    flat = []
    try:
        for attr in ('isDeluxe', 'isTrophy', 'isTrophyBasic', 'isTrophyUpgraded', 'isUpgradable', 'isUpgraded', 'isModernized', 'level'):
            value = getattr(item, attr, None)
            if callable(value):
                try:
                    value = value()
                except Exception:
                    value = None
            if isinstance(value, (bool, int, str, unicode)):
                probes[attr] = value
        for source in (item, getattr(item, 'descriptor', None)):
            tags = getattr(source, 'tags', None)
            try:
                flat.extend(str(t) for t in tags)
            except Exception:
                pass
        text = (' '.join(sorted(flat)) + ' ' + ' '.join(str(k) for k in keys)).lower()
        kind = ''
        if probes.get('isModernized') is True or 'modernized' in text:
            kind = 'exp'
        elif probes.get('isTrophy') is True or probes.get('isTrophyBasic') is True or probes.get('isTrophyUpgraded') is True or 'trophy' in text:
            kind = 'trp'
        elif probes.get('isDeluxe') is True or 'deluxe' in text or 'delux' in text:
            kind = 'dlx'
        if cd not in _logged_kinds:
            _logged_kinds.add(cd)
            _log.info('Equipment Panel kind: cd=%s kind=%s probes=%s tags=%s', cd, kind or 'regular', probes, sorted(set(flat)))
        level = probes.get('level') if isinstance(probes.get('level'), int) else 0
        if kind == 'exp' and not 1 <= level <= 3:
            import re
            found = re.search(r'modernized_(\d)', text)
            level = int(found.group(1)) if found else 1
        return kind, level
    except Exception:
        _log.exception('Equipment Panel: item kind failed for %s', cd)
        return '', 0


def _item_info(cd):
    """Name and icon candidates of an equipment item (read-only game data)."""
    info = {'name': '', 'urls': []}
    if not cd:
        return info
    try:
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        item = dependency.instance(IItemsCache).items.getItemByCD(int(cd))
        info['name'] = unicode(getattr(item, 'userName', '') or '')
        keys = []
        for attr in ('getGUIEmblemID', 'getIconName'):
            fn = getattr(item, attr, None)
            if fn is not None:
                try:
                    keys.append(fn())
                except Exception:
                    pass
        descriptor = getattr(item, 'descriptor', None)
        for attr in ('iconName', 'name'):
            keys.append(getattr(descriptor, attr, None))
        keys.append(getattr(item, 'name', None))
        seen = []
        for key in keys:
            if key and key not in seen:
                seen.append(key)
        urls = []
        try:
            from gui.impl import backport
            from gui.impl.gen import R
            for key in seen:
                try:
                    res = R.images.gui.maps.icons.artefact.dyn(key)
                    if res is not None and res.exists():
                        urls.append(backport.image(res()))
                except Exception:
                    pass
        except Exception:
            pass
        for key in seen:
            urls.append('img://gui/maps/icons/artefact/%s.png' % key)
        info['urls'] = urls
        info['kind'], info['lvl'] = _item_kind(item, seen, cd)
        if cd not in _logged_icons:
            _logged_icons.add(cd)
            _log.info('Equipment Panel icons: cd=%s keys=%s urls=%s', cd, seen, urls[:3])
    except Exception:
        _log.exception('Equipment Panel: item info failed for %s', cd)
    return info


def _items_for(saved, installed):
    ids = set(int(x) for x in installed if x)
    for value in saved.values():
        for x in (value or []):
            if x:
                ids.add(int(x))
    return dict((str(cd), _item_info(cd)) for cd in ids)


_logged_sets = set()


def _set_count(vehicle):
    """How many equipment setups the vehicle has unlocked (None when the game does not tell)."""
    layouts = vehicle.optDevices.setupLayouts
    value = None
    for attr in ('capacity', 'setupsCount', 'setupCount'):
        raw = getattr(layouts, attr, None)
        if isinstance(raw, int) and not isinstance(raw, bool):
            value = raw
            break
    if value is None:
        setups = getattr(layouts, 'setups', None)
        try:
            value = len(setups)
        except Exception:
            value = None
    if vehicle.intCD not in _logged_sets:
        _logged_sets.add(vehicle.intCD)
        _log.info('Equipment Panel: setups of vehicle %s = %s (capacity=%s)', vehicle.intCD, value, getattr(layouts, 'capacity', 'n/a'))
    return value


def _status():
    manager, mod = _equipment_module()
    if manager is None:
        return {'ok': False, 'code': 'no_module'}
    from CurrentVehicle import g_currentVehicle
    vehicle = g_currentVehicle.item
    if vehicle is None:
        return {'ok': False, 'code': 'no_vehicle'}
    from l4mp_equipment_plan import layout_key
    saved = {}
    for number in (1, 2):
        value = manager.saved_setup(layout_key(vehicle.intCD, number - 1))
        saved[str(number)] = list(value) if value is not None else None
    return {'ok': True, 'code': 'status', 'active': int(vehicle.optDevices.setupLayouts.layoutIndex) + 1, 'saved': saved,
            'installed': [int(x) for x in mod._ids(vehicle)],
            'items': _items_for(saved, mod._ids(vehicle)), 'sets': _set_count(vehicle)}


def _save(set_no, overwrite):
    """Saves the current vehicle's active setup through l4mp.equipment. Never installs, removes or buys anything."""
    manager, mod = _equipment_module()
    if manager is None:
        return {'ok': False, 'code': 'no_module'}
    from CurrentVehicle import g_currentVehicle
    vehicle = g_currentVehicle.item
    if vehicle is None:
        return {'ok': False, 'code': 'no_vehicle'}
    count = _set_count(vehicle)
    if set_no == 2 and count is not None and count < 2:
        return {'ok': False, 'code': 'locked'}
    active = int(vehicle.optDevices.setupLayouts.layoutIndex)
    if active != set_no - 1:
        return {'ok': False, 'code': 'inactive', 'active': active + 1}
    ids = list(mod._ids(vehicle))
    if not mod._ready_vehicle(vehicle) or not manager.garage(True) or manager.job is not None:
        return {'ok': False, 'code': 'not_ready'}
    if not any(ids):
        return {'ok': False, 'code': 'empty'}
    key = mod._key(vehicle)
    if manager.saved_setup(key) is not None:
        if not overwrite:
            return {'ok': False, 'code': 'exists'}
        manager.cancel_setup(vehicle)
    if manager.save_setup(vehicle):
        return {'ok': True, 'code': 'saved', 'set': set_no, 'ids': ids}
    return {'ok': False, 'code': 'failed'}


def _bind(model_cls):
    vm = model_cls()

    def action(args):
        reply = {'ok': False, 'code': 'error'}
        name = ''
        try:
            data = dict(args) if hasattr(args, 'keys') else {}
            name = str(data.get('action', ''))
            overwrite = bool(data.get('overwrite', False))
            if name != 'status':
                _log.info('Equipment Panel: action %s overwrite=%s', name, overwrite)
            if name == 'status':
                reply = _status()
            elif name in ('save_1', 'save_2'):
                reply = _save(int(name[-1]), overwrite)
            elif name == 'save_both':
                from CurrentVehicle import g_currentVehicle
                item = g_currentVehicle.item
                active = int(item.optDevices.setupLayouts.layoutIndex) + 1 if item is not None else 1
                reply = _save(active, overwrite)
                reply['both'] = True
            else:
                reply = {'ok': False, 'code': 'unknown'}
            if name != 'status':
                _log.info('Equipment Panel: result %s', reply)
        except Exception:
            _log.exception('Equipment Panel: action handler failed')
        _seq[0] += 1
        reply['seq'] = _seq[0]
        reply['action'] = name
        vm.send(json.dumps(reply))

    vm.onAction += action
    _models.append((vm, action))
    return vm



_MISSING = object()
_menu_hooks = []
_HIDDEN = ('l4mp_eq_save:', 'l4mp_eq_cancel:')


def _hide_old_save_items():
    """The panel is the only place to save: hides l4mp.equipment's own 'save'/'cancel save' context-menu rows.
    Runs after all mods are loaded, so it wraps the equipment module's menu hooks (only filters the shown list)."""
    try:
        from gui.Scaleform.daapi.view.lobby.hangar.hangar_cm_handlers import VehicleContextMenuHandler
        from gui.Scaleform.daapi.view.lobby.tank_setup.context_menu.opt_device import (
            HangarOptDeviceSlotContextMenu, OptDeviceItemContextMenu, OptDeviceSlotContextMenu)
    except Exception:
        _log.exception('Equipment Panel: could not hide the old save menu rows')
        return
    for cls in (VehicleContextMenuHandler, HangarOptDeviceSlotContextMenu, OptDeviceItemContextMenu, OptDeviceSlotContextMenu):
        name = '_generateOptions'
        original = cls.__dict__.get(name, _MISSING)
        inner = getattr(cls, name)

        def make(inner):
            def wrapper(self, *args, **kwargs):
                result = inner(self, *args, **kwargs)
                try:
                    if isinstance(result, list):
                        return [o for o in result
                                if not (isinstance(o, dict) and str(o.get('id', '')).startswith(_HIDDEN))]
                except Exception:
                    _log.exception('Equipment Panel: menu filter failed')
                return result
            return wrapper

        wrapper = make(inner)
        _menu_hooks.append((cls, name, original, wrapper))
        setattr(cls, name, wrapper)
    _log.info('Equipment Panel: old save/cancel menu rows hidden')


def init():
    if _hooks:
        return
    try:
        from openwg_gameface import gf_mod_inject
        from gui.impl.gen.view_models.views.lobby.hangar.vehicle_menu_model import VehicleMenuModel
    except Exception:
        _log.exception('Equipment Panel: required game or openwg modules not found; panel disabled')
        return
    original = VehicleMenuModel._initialize

    def initialize(model):
        original(model)
        try:
            gf_mod_inject(model, 'l4mp_equipment_panel', modules=[_URL])
            try:
                model._addViewModelProperty('L4mpEqModel', _bind(_make_model()))
            except Exception:
                _log.exception('Equipment Panel bridge: own model could not be attached')
        except Exception:
            _log.exception('Equipment Panel: injection failed; native garage preserved')

    try:
        import BigWorld
        BigWorld.callback(2.0, _hide_old_save_items)
    except Exception:
        _log.exception('Equipment Panel: menu cleanup not scheduled')
    _hooks.append((VehicleMenuModel, '_initialize', original, initialize))
    setattr(VehicleMenuModel, '_initialize', initialize)
    _log.info('L4mp Equipment Panel 0.4.8 (bundled with equipment 0.3.5 logic) loaded')


def fini():
    for cls, name, original, wrapper in reversed(_menu_hooks):
        try:
            if cls.__dict__.get(name) is wrapper or getattr(cls, name, None) is wrapper:
                if original is _MISSING:
                    delattr(cls, name)
                else:
                    setattr(cls, name, original)
        except Exception:
            _log.exception('Equipment Panel: menu cleanup failed')
    del _menu_hooks[:]
    for cls, name, original, replacement in reversed(_hooks):
        try:
            current = getattr(cls, name)
            if getattr(current, 'im_func', current) is replacement:
                setattr(cls, name, original)
        except Exception:
            _log.exception('Equipment Panel: cleanup failed')
    for vm, action in _models:
        try:
            vm.onAction -= action
        except Exception:
            pass
    del _models[:]
    del _hooks[:]
