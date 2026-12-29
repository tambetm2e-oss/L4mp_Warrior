# -*- coding: utf-8 -*-
"""L4mp Missions 0.3.2 (test). Shows the personal missions the game itself says are active, in a block in the garage.
READ ONLY: it never starts, switches, resets or changes a mission and sends nothing to the server.
All numbers, names and states come from the game. If the game gives no value, nothing is shown.
Every call is in try/except: an error ends that step only, never the game."""
import json
import logging
import os
import re

_log = logging.getLogger('L4mp.Missions')
_URL = 'coui://gui/gameface/mods/l4mp/missions/MissionsPanel.js'
_BRANCHES = (0, 2, 4, 8)
_UI_PATH = os.path.join('mods', 'configs', 'l4mp', 'missions_panel_ui.json')
_LOG_PATH = os.path.join('mods', 'configs', 'l4mp', 'missions_panel_log.txt')
_state = {'ui': None, 'vm': None, 'last': None, 'hooked': False, 'cache': None, 'logged': set()}
_hooks = []

_CLASS_KEYS = {'lightTank': 'lightTank', 'mediumTank': 'mediumTank', 'heavyTank': 'heavyTank',
               'AT-SPG': 'AT-SPG', 'SPG': 'SPG'}


def _file_log(text):
    # Small own log (max ~60 KB) so the exact game calls that worked are known. No personal data.
    try:
        d = os.path.dirname(_LOG_PATH)
        if not os.path.isdir(d):
            os.makedirs(d)
        mode = 'a'
        if os.path.exists(_LOG_PATH) and os.path.getsize(_LOG_PATH) > 60000:
            mode = 'w'
        f = open(_LOG_PATH, mode)
        try:
            f.write(text + '\n')
        finally:
            f.close()
    except Exception:
        pass


def _once(key, text):
    if key in _state['logged']:
        return
    _state['logged'].add(key)
    _file_log(text)


def _lang():
    # The game's own language first (the missions text comes in that language); the modpack language file only as a fallback.
    try:
        import helpers
        v = str(helpers.getClientLanguage()).lower()[:2]
        if v:
            return v
    except Exception:
        pass
    try:
        f = open(os.path.join('mods', 'configs', 'l4mp', 'language.json'))
        try:
            v = json.load(f).get('lang')
        finally:
            f.close()
        if v:
            return v
    except Exception:
        pass
    return 'en'


def _tr(text):
    # Game text only. A '#key' is translated by the game's own i18n; anything else is returned as is.
    try:
        if text is None:
            return ''
        if isinstance(text, str) and not isinstance(text, unicode):
            text = text.decode('utf-8', 'replace')
    except Exception:
        pass
    try:
        if text.startswith(u'#'):
            from helpers import i18n
            res = i18n.makeString(text.encode('utf-8'))
            if isinstance(res, str):
                res = res.decode('utf-8', 'replace')
            if res and res != text:
                return res
            return u''
    except Exception:
        return u''
    return text


def _call(obj, names, *args):
    # First getter that exists and works. Which one worked is logged once.
    for n in names:
        fn = getattr(obj, n, None)
        if fn is None:
            continue
        try:
            v = fn(*args)
        except Exception:
            continue
        _once('call:' + n, 'worked: %s%s' % (n, ' with args' if args else ''))
        return v
    return None


def _level_text(lo, hi):
    rom = ['', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI']
    try:
        lo = int(lo)
        hi = int(hi)
        if 1 <= lo <= 11 and 1 <= hi <= 11:
            return rom[lo] if lo == hi else u'%s\u2013%s' % (rom[lo], rom[hi])
    except Exception:
        pass
    return u''


def _chain_name(op, cid, quests):
    v = _call(op, ('getChainName',), cid)
    t = _tr(v) if v is not None else u''
    if t and not t.startswith(u'#'):
        return t
    try:
        it = op.getIterationChain()
        raw = it[cid - 1]
    except Exception:
        raw = None
    if raw in _CLASS_KEYS:
        try:
            from helpers import i18n
            s = i18n.makeString('#menu:classes/%s' % _CLASS_KEYS[raw])
            if isinstance(s, str):
                s = s.decode('utf-8', 'replace')
            if s and not s.startswith(u'#') and 'classes/' not in s:
                return s
        except Exception:
            pass
    return u'%s' % (raw if raw is not None else cid)


def _veh_name(cd):
    # Name of a vehicle the game itself counted for the mission. Empty if the game cannot resolve it.
    try:
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        v = dependency.instance(IItemsCache).items.getItemByCD(int(cd))
        return _tr(v.userName)
    except Exception:
        return u''


def _find_unique(obj, depth=0):
    # Looks through the quest's own condition data (dicts / lists) for the "different vehicles" count.
    if depth > 7:
        return 0
    try:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if 'nique' in str(k):
                    if isinstance(v, (int, long)) and not isinstance(v, bool) and v > 0:
                        return int(v)
                    if isinstance(v, dict):
                        for kk in ('value', 'count', 'total', 'max', 'goal', 'need'):
                            x = v.get(kk)
                            if isinstance(x, (int, long)) and not isinstance(x, bool) and x > 0:
                                return int(x)
                r = _find_unique(v, depth + 1)
                if r:
                    return r
        elif isinstance(obj, (list, tuple)):
            for v in obj:
                r = _find_unique(v, depth + 1)
                if r:
                    return r
    except Exception:
        pass
    return 0


def _unique_total(q):
    # The game's "different vehicles" condition: how many different vehicles the mission needs. Read only.
    for n in ('getConditionsConfig', 'getData'):
        try:
            v = _call(q, (n,))
        except Exception:
            v = None
        if v is None:
            continue
        r = _find_unique(v)
        _once('cfg_' + n, '%s: %s' % (n, repr(v)[:1500]))
        if r:
            return r
    return 0


def _slots(q):
    # Vehicle slots of the mission: the vehicles it was already done with (game progress) and how many are needed.
    used = None
    try:
        prog = _call(q, ('getConditionsProgress',))
        if isinstance(prog, dict) and 'battlesUniqueVehicles' in prog:
            used = sorted(list(prog['battlesUniqueVehicles']))
    except Exception:
        used = None
    total = 0
    try:
        total = _unique_total(q)
    except Exception:
        total = 0
    if used is None and not total:
        return None
    names = [_veh_name(c) for c in (used or [])]
    _once('slots_%s' % getattr(q, 'getID', lambda: 0)(), 'slots quest %s: used=%s names=%s total=%s' % (getattr(q, 'getID', lambda: 0)(), used, names, total))
    return {'u': names, 't': total}


def _quest_info(q):
    info = {}
    try:
        info['name'] = _tr(q.getUserName())
    except Exception:
        info['name'] = u''
    info['text'] = _game_text(q)
    try:
        vs = _slots(q)
        if vs:
            info['vs'] = vs
    except Exception:
        pass
    try:
        info['lvl'] = _level_text(q.getVehMinLevel(), q.getVehMaxLevel())
    except Exception:
        info['lvl'] = u''
    return info


def _plain(t):
    # The game's sentences carry its own <font ...> markup; keep only the words.
    try:
        return re.sub(u'<[^>]*>', u'', t).strip()
    except Exception:
        return t


def _game_text(q):
    # The game's own mission sentence (same text the game shows in its mission tooltip). Read only.
    try:
        from gui.server_events.personal_progress.formatters import PMTooltipConditionsFormatters
        res = PMTooltipConditionsFormatters().format(q)
        parts = []
        for it in res:
            t = getattr(it, 'title', None)
            if t:
                parts.append(_plain(_tr(t)))
        if len(parts) > 1:
            try:
                _once('fmt_items', 'condition items %d: %s' % (len(parts), ' | '.join('%s=%s' % (n, repr(getattr(res[0], n, None))[:40]) for n in dir(res[0]) if not n.startswith('_') and not callable(getattr(res[0], n, None)))[:700]))
            except Exception:
                pass
        if parts:
            return u'\n'.join(parts)
    except Exception as e:
        _once('fmt1', 'tooltip formatter failed %s' % type(e).__name__)
    try:
        from gui.impl.lobby.personal_missions_30.views_helpers import getMissionConfigData
        cfg = getMissionConfigData(q)
        parts = []
        for d in cfg.questsDetails.values():
            t = d.get('description')
            if t:
                parts.append(_plain(_tr(t)))
        if parts:
            return u'\n'.join(parts)
    except Exception as e:
        _once('fmt2', 'config formatter failed %s' % type(e).__name__)
    return u''


def _chains(op):
    out = []
    try:
        quests = op.getQuests()
    except Exception:
        return out
    try:
        total = int(op.getChainSize())
    except Exception:
        total = 0
    for cid in sorted(quests.keys()):
        chain = quests[cid]
        done = 0
        cur = None
        for iid in sorted(chain.keys()):
            q = chain[iid]
            try:
                if q.isCompleted():
                    done += 1
                    continue
            except Exception:
                pass
            if cur is None:
                cur = q
            try:
                if q.isInProgress():
                    cur = q
            except Exception:
                pass
        row = {'id': cid, 'name': _chain_name(op, cid, chain), 'done': done,
               'total': total or len(chain)}
        if cur is not None:
            row['q'] = _quest_info(cur)
            _once('quest_methods', 'quest methods: ' + ' '.join(sorted(n for n in dir(cur) if n.startswith(('get', 'is')))[:200]))
        out.append(row)
    return out


def _active_ops():
    from helpers import dependency
    from skeletons.gui.server_events import IEventsCache
    pm = dependency.instance(IEventsCache).getPersonalMissions()
    res = []
    for b in _BRANCHES:
        try:
            ops = pm.getOperationsForBranch(b)
        except Exception:
            continue
        for oid in sorted(ops.keys()):
            op = ops[oid]
            try:
                # active = in progress and NOT paused (a paused line is only stopped by the game's own exclusion)
                if op.isActive() and op.isInProgress() and not op.isPaused() and not op.isCompleted():
                    res.append(op)
            except Exception:
                continue
    return res


def _ui_load():
    # Panel position and folded blocks, kept in our own small file (the game's browser storage does not survive a restart).
    if _state['ui'] is not None:
        return _state['ui']
    ui = {}
    try:
        if os.path.isfile(_UI_PATH):
            with open(_UI_PATH, 'rb') as f:
                raw = json.loads(f.read().decode('utf-8'))
            if isinstance(raw, dict):
                ui = _ui_clean(raw)
    except Exception:
        _log.exception('Missions: could not read panel settings')
    _state['ui'] = ui
    return ui


def _ui_clean(raw):
    out = {}
    pos = raw.get('pos')
    if isinstance(pos, dict):
        try:
            x = float(pos.get('x')); y = float(pos.get('y'))
            if -0.2 <= x <= 1.2 and -0.2 <= y <= 1.2:
                out['pos'] = {'x': x, 'y': y}
        except Exception:
            pass
    bf = raw.get('bf')
    if isinstance(bf, dict):
        out['bf'] = dict((str(k), bool(v)) for k, v in bf.items() if len(str(k)) < 12)
    return out


def _ui_save(ui):
    try:
        folder = os.path.dirname(_UI_PATH)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with open(_UI_PATH, 'wb') as f:
            f.write(json.dumps(ui, sort_keys=True).encode('utf-8'))
    except Exception:
        _log.exception('Missions: could not save panel settings')


def build_payload():
    lines = []
    for op in _active_ops():
        try:
            name = _tr(op.getShortUserName()) or _tr(op.getUserName())
        except Exception:
            name = u''
        lines.append({'id': op.getID(), 'branch': op.getBranch(), 'name': name, 'chains': _chains(op)})
    return {'v': 1, 'lang': _lang(), 'ui': _ui_load(), 'lines': lines, 'vis': _state.get('vis', True)}


def _make_model():
    from frameworks.wulf import ViewModel

    class L4mpMissionsModel(ViewModel):
        __slots__ = ('onAction',)

        def __init__(self):
            super(L4mpMissionsModel, self).__init__(properties=1, commands=1)

        def _initialize(self):
            super(L4mpMissionsModel, self)._initialize()
            self._addStringProperty('payload', '{}')
            self.onAction = self._addCommand('onAction')

        def send(self, value):
            with self.transaction():
                self._setString(0, value)

    return L4mpMissionsModel


def _route_text():
    # Text of the lobby state machine's visible route, e.g. "GeneratedDefaultHangarState(subScope/subLayer/hangar/{root})".
    import sys
    getter = _state.get('lsm')
    if getter is None:
        for mod in list(sys.modules.values()):
            fn = getattr(mod, 'getLobbyStateMachine', None)
            if callable(fn):
                getter = _state['lsm'] = fn
                break
    if getter is None:
        return None
    machine = getter()
    parts = []
    info = getattr(machine, 'visibleRouteInfo', None)
    for obj, name in ((info, 'state'), (machine, 'visibleState'), (machine, 'currentVisibleState')):
        try:
            value = getattr(obj, name, None) if obj is not None else None
            if value is not None:
                parts.append(str(value))
        except Exception:
            pass
    return ' | '.join(parts)


def _garage_visible():
    # The panel belongs to the plain garage only. Equipment, shells, modules, research and the like hide it.
    try:
        text = _route_text()
    except Exception:
        return True
    if not text:
        return True
    if text != _state.get('route'):
        _state['route'] = text
        _log.info('Missions route: %s', text)
    return 'hangar/{root}' in text and not _popover_open()


def _popover_open():
    # Pop-up windows over the garage (tank filter, contacts, session statistics ...) are separate game windows named
    # "...PopOver..." / "...Popover". While one is open, the panel gets out of the way.
    try:
        from helpers import dependency
        from skeletons.gui.impl import IGuiLoader
        manager = dependency.instance(IGuiLoader).windowsManager
        for window in manager.findWindows(lambda w: True):
            names = type(window).__name__
            content = getattr(window, 'content', None)
            if content is not None:
                names += '/' + type(content).__name__
            if 'popover' in names.lower():
                if names != _state.get('popover'):
                    _state['popover'] = names
                    _log.info('Missions: hidden while pop-up is open (%s)', names)
                return True
    except Exception:
        return False
    if _state.get('popover'):
        _state['popover'] = None
    return False


def _visibility_tick():
    _state['vis_timer'] = None
    try:
        vis = _garage_visible()
        if vis != _state.get('vis', True):
            _state['vis'] = vis
            refresh()
    except Exception:
        _log.exception('Missions: visibility check failed')
    if _state.get('vis_run'):
        try:
            import BigWorld
            _state['vis_timer'] = BigWorld.callback(0.4, _visibility_tick)
        except Exception:
            pass


def refresh(*args):
    # Reads the game state and pushes it only if it changed.
    vm = _state['vm']
    if vm is None:
        return
    try:
        text = json.dumps(build_payload(), sort_keys=True)
    except Exception:
        _log.exception('Missions: could not read game data')
        return
    if text == _state['last']:
        return
    _state['last'] = text
    try:
        vm.send(text)
    except Exception:
        _log.exception('Missions: could not send data to the panel')


def _action(args):
    try:
        data = dict(args) if hasattr(args, 'keys') else {}
        act = str(data.get('action', ''))
        if act == 'refresh':
            refresh()
        elif act == 'ui':
            ui = _ui_clean(json.loads(data.get('ui') or '{}'))
            if ui != _state['ui']:
                _state['ui'] = ui
                _ui_save(ui)
                refresh()
    except Exception:
        _log.exception('Missions: action failed')


def _subscribe():
    if _state['hooked']:
        return
    try:
        from helpers import dependency
        from skeletons.gui.server_events import IEventsCache
        cache = dependency.instance(IEventsCache)
        cache.onSyncCompleted += refresh
        _state['cache'] = cache
        _state['hooked'] = True
    except Exception:
        _log.exception('Missions: could not subscribe to game events')


def init():
    if _hooks:
        return
    try:
        from openwg_gameface import gf_mod_inject
        from gui.impl.gen.view_models.views.lobby.hangar.user_missions_widget_model import UserMissionsWidgetModel as HostModel
    except Exception:
        _log.exception('Missions: required game or openwg modules not found; panel disabled')
        return
    # Own injection point: no other L4mp module injects into this model, so nothing is shared or merged.
    original = HostModel._initialize

    def initialize(model):
        original(model)
        try:
            gf_mod_inject(model, 'l4mp_missions_panel', modules=[_URL])
            try:
                vm = _make_model()()
                vm.onAction += _action
                _state['vm'] = vm
                _state['last'] = None
                model._addViewModelProperty('L4mpMissionsModel', vm)
                _subscribe()
                refresh()
            except Exception:
                _log.exception('Missions: own model could not be attached')
        except Exception:
            _log.exception('Missions: injection failed; native garage preserved')

    _hooks.append((HostModel, '_initialize', original, initialize))
    setattr(HostModel, '_initialize', initialize)
    if not _state.get('vis_run'):
        _state['vis_run'] = True
        try:
            import BigWorld
            _state['vis_timer'] = BigWorld.callback(0.4, _visibility_tick)
        except Exception:
            _log.exception('Missions: could not start the visibility check')
    _log.info('L4mp Missions 0.2.6 loaded (read only, own injection point, hidden outside the plain garage)')


def fini():
    _state['vis_run'] = False
    try:
        if _state.get('vis_timer') is not None:
            import BigWorld
            BigWorld.cancelCallback(_state['vis_timer'])
    except Exception:
        pass
    _state['vis_timer'] = None
    try:
        if _state['cache'] is not None:
            _state['cache'].onSyncCompleted -= refresh
    except Exception:
        pass
    _state['cache'] = None
    _state['hooked'] = False
    for cls, name, original, replacement in reversed(_hooks):
        try:
            current = getattr(cls, name)
            if getattr(current, 'im_func', current) is replacement:
                setattr(cls, name, original)
        except Exception:
            _log.exception('Missions: cleanup failed')
    del _hooks[:]
    _state['vm'] = None
