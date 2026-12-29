# -*- coding: utf-8 -*-
# L4mp Equipment Trophy 0.1.1 - own code. Adds "Demount from tank to depot" to the context menu of
# deluxe equipment (tab "Taiustatud", isDeluxe) and upgraded trophy equipment (tab "Pearaha", isTrophy and isUpgraded). L4mp Equipment 0.4.8 offers it only
# for experimental equipment. This module calls exactly the same game action as 0.4.8 uses:
# items_actions.factory.doAction(REMOVE_OPT_DEVICE, tank, device, slot, False, forFitting=False, everywhere=True).
# The entry is shown to everyone (with or without WoT Plus). Without WoT Plus the game charges its normal demount fee and
# shows that price in its own dialog, where the player confirms or cancels. This module never sells, destroys or deconstructs anything.
# Every step is wrapped in try/except: on any doubt the menu entry is simply not offered.
import sys
import logging
import BigWorld

_log = logging.getLogger('L4mp.EquipmentTrophy')
_MOD = 'gui.mods.mod_l4mp_equipment'
_CLASSES = (('gui.Scaleform.daapi.view.lobby.hangar.hangar_cm_handlers', 'VehicleContextMenuHandler'),
            ('gui.Scaleform.daapi.view.lobby.tank_setup.context_menu.opt_device', 'HangarOptDeviceSlotContextMenu'),
            ('gui.Scaleform.daapi.view.lobby.tank_setup.context_menu.opt_device', 'OptDeviceItemContextMenu'),
            ('gui.Scaleform.daapi.view.lobby.tank_setup.context_menu.opt_device', 'OptDeviceSlotContextMenu'))
_LABELS = {'et': u'Eemalda tankilt lattu', 'de': u'Vom Fahrzeug ins Lager ausbauen',
           'pl': u'Zdemontuj z pojazdu do magazynu', 'ru': u'\u0421\u043d\u044f\u0442\u044c \u0441 \u043c\u0430\u0448\u0438\u043d\u044b \u043d\u0430 \u0441\u043a\u043b\u0430\u0434'}
_state = {'tries': 0, 'done': False, 'menu': None, 'wrapped': []}
try:
    _STR = basestring
except NameError:
    _STR = str


def _m():
    return sys.modules.get(_MOD)


def _is_purple(item):
    # Improved equipment that L4mp Equipment 0.4.8 does not handle: deluxe devices (tab "Taiustatud") and
    # upgraded trophy devices (tab "Pearaha"). Experimental (modernized) equipment stays with the L4mp Equipment module.
    try:
        if bool(item.isModernized):
            return False
        return bool(item.isDeluxe) or (bool(item.isTrophy) and bool(item.isUpgraded))
    except Exception:
        return False


def _menu(handler, vehicle):
    m = _m()
    result = _state['menu'](handler, vehicle)
    if result is not None:
        return result
    try:
        item_cd = int(getattr(handler, '_intCD', 0) or 0)
        item = m._manager.item(item_cd) if item_cd else None
        if item is None or not _is_purple(item):
            return None
        choices = []
        for source in sorted(m._manager.vehicles(), key=lambda t: t.userName):
            if not m._ready_vehicle(source):
                continue
            if item_cd not in m._ids(source):
                continue
            action = 'l4mp_eq_manual:%d:%d:%d' % (vehicle.invID, source.invID, item_cd)
            choices.append(handler._makeItem(action, source.userName))
        if not choices:
            return None
        from helpers import getClientLanguage
        label = _LABELS.get(getClientLanguage(), 'Demount from tank to depot')
        return handler._makeItem('l4mp_eq_manual_sources', label, optSubMenu=choices)
    except Exception:
        _log.exception('Trophy menu stopped')
        return None


def _manual(handler, option_id):
    # True when this module handled the action (purple equipment), False to let L4mp Equipment 0.4.8 handle it.
    m = _m()
    action, _sep, key = option_id.partition(':')
    target_id, source_id, item_cd = [int(x) for x in key.split(':')]
    item = m._manager.item(item_cd)
    if item is None or not _is_purple(item):
        return False
    vehicle = m._menu_vehicle(handler)
    if vehicle is None or m._manager.job is not None:
        return True
    source = m._manager.cache.items.getVehicle(source_id)
    if vehicle.invID != target_id or not m._is_selected(vehicle) or source is None or not m._ready_vehicle(source):
        return True
    installed = m._ids(source)
    if item_cd in installed:
        from gui.shared.gui_items.items_actions import factory
        factory.doAction(factory.REMOVE_OPT_DEVICE, source, item, installed.index(item_cd), False,
                         forFitting=False, everywhere=True)
        _log.info('Trophy demount requested: item=%s from vehicle=%s', item_cd, source_id)
    return True


def _wrap_select(current):
    def onOptionSelect(self, option_id, *args, **kwargs):
        try:
            if isinstance(option_id, _STR) and option_id.startswith('l4mp_eq_manual:') and _manual(self, option_id):
                return None
        except Exception:
            _log.exception('Trophy menu action stopped')
            return None
        return current(self, option_id, *args, **kwargs)
    onOptionSelect._l4mp_trophy = True
    return onOptionSelect


def _install():
    if _state['done']:
        return True
    m = _m()
    if m is None or getattr(m, '_manager', None) is None or not hasattr(m, '_experimental_menu'):
        return False
    import importlib
    classes = []
    for modname, cname in _CLASSES:
        classes.append(getattr(importlib.import_module(modname), cname))
    _state['menu'] = m._experimental_menu
    m._experimental_menu = _menu
    for cls in classes:
        cur = cls.__dict__.get('onOptionSelect')
        if cur is None:
            continue
        current = getattr(cls, 'onOptionSelect')
        if getattr(current, '_l4mp_trophy', False) or getattr(getattr(current, '__func__', None), '_l4mp_trophy', False):
            continue
        setattr(cls, 'onOptionSelect', _wrap_select(current))
        _state['wrapped'].append((cls, cur))
    _state['done'] = True
    _log.info('L4mp Equipment Trophy 0.1.1 active')
    return True


def _try():
    _state['tries'] += 1
    try:
        if _install():
            return
    except Exception:
        _log.exception('Trophy hook failed')
        return
    if _state['tries'] < 40:
        BigWorld.callback(2.0, _try)
    else:
        _log.warning('L4mp Equipment module not found; trophy demount menu not added')


def init():
    BigWorld.callback(2.0, _try)


def fini():
    try:
        m = _m()
        if m is not None and _state['menu'] is not None:
            m._experimental_menu = _state['menu']
        for cls, cur in reversed(_state['wrapped']):
            setattr(cls, 'onOptionSelect', cur)
    except Exception:
        pass
    _state.update({'done': False, 'menu': None, 'wrapped': []})
