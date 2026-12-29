# -*- coding: utf-8 -*-
import logging

_log = logging.getLogger('L4mp.WinRate')
_snapshot = None
_keys_down = set()
_shown = []
_handlers = None
_team_shown = []
_team_rates = {}
_requested = set()
_pending = False
_generation = 0
_reported_config = False
_panels = set()
_hooks = []


def _side(dp, info):
    # Same rule as the HP module, kept here so Win Rate works on its own.
    if info.isObserver():
        return None
    if dp.isPlayerObserver():
        from gui.battle_control import avatar_getter
        return avatar_getter.getPlayerTeam() == info.team
    return dp.isAllyTeam(info.team)


def _populate(original):
    def wrapped(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        _panels.add(self)
        return result
    return wrapped


def _dispose(original):
    def wrapped(self, *args, **kwargs):
        _panels.discard(self)
        return original(self, *args, **kwargs)
    return wrapped


def _format_rate(wins, battles):
    if not 0 <= wins <= battles or battles == 0:
        return None
    tenths = (2000 * wins + battles) // (2 * battles)
    for upper, color in ((480, 0xcf332e), (510, 0xceaf00), (550, 0x4e7326),
                         (590, 0x3370bb), (1001, 0x763dab)):
        if tenths < upper:
            return '%d,%d%%' % divmod(tenths, 10), color


def _capture(*args):
    global _snapshot
    import BigWorld
    account = BigWorld.player()
    account_id = getattr(account, 'databaseID', None)
    if not _handlers or not account_id or not hasattr(account, 'dossierCache'):
        return
    if _snapshot and _snapshot[0] != account_id:
        _snapshot = None
    cache = _handlers[0]
    try:
        if cache.isSynced():
            stats = cache.items.getAccountDossier().getRandomStats()
            display = _format_rate(stats.getWinsCount(), stats.getBattlesCount())
            snapshot = (account_id, getattr(account, 'name', ''), display) if display else None
            if snapshot != _snapshot:
                _log.info('Own win-rate statistics: %s', 'ready' if snapshot else 'unavailable')
            _snapshot = snapshot
    except Exception:
        _log.exception('Could not read own Random Battles win rate')


def _hp_module_active():
    import sys
    for key in list(sys.modules):
        if key.endswith('mod_l4mp_hp'):
            return True
    return False


def _write(panel, ally, vehicle_id, name, text, color):
    try:
        if panel._isDAAPIInited():
            if text and not _hp_module_active():
                # Without the HP module the row has no anchor for the win rate box; ask the panel for an invisible one.
                panel.flashObject.l4mpSetHP(bool(ally), str(vehicle_id), name, '', 0.0, 0)
            panel.flashObject.l4mpSetWinRate(ally, vehicle_id, name, text, color)
            return True
    except Exception:
        _log.exception('Win rate overlay is unavailable on this battle panel')
    return False


def _show():
    import BigWorld
    vehicle_id = getattr(BigWorld.player(), 'playerVehicleID', None)
    if not vehicle_id or not _snapshot:
        _log.info('Own win rate skipped: vehicle=%s statistics=%s', bool(vehicle_id), bool(_snapshot))
        return
    account_id, account_name, display = _snapshot
    for panel in list(_panels):
        dp = panel.sessionProvider.getArenaDP()
        info = dp.getVehicleInfo(vehicle_id)
        if info is None:
            continue
        player = getattr(info, 'player', None)
        row_id = getattr(player, 'accountDBID', None)
        name = getattr(player, 'name', '') or ''
        own_row = row_id == account_id if row_id else bool(account_name) and name == account_name
        ally = _side(dp, info)
        if own_row and ally is not None:
            row = (panel, bool(ally), str(vehicle_id), name)
            if _write(*(row + display)):
                _shown.append(row)
    _log.info('Own win rate: display sent to %s panel(s)', len(_shown))


def _rows():
    import BigWorld
    own_vehicle = getattr(BigWorld.player(), 'playerVehicleID', None)
    for panel in list(_panels):
        dp = panel.sessionProvider.getArenaDP()
        for info in dp.getVehiclesInfoIterator():
            if info.isObserver():
                continue
            ally = _side(dp, info)
            if ally is None:
                continue
            player = getattr(info, 'player', None)
            name = getattr(player, 'name', '') or ''
            account_id = getattr(player, 'accountDBID', None)
            own = info.vehicleID == own_vehicle
            fake_name = getattr(player, 'fakeName', '') or ''
            is_public_row = bool(name) and (not fake_name or fake_name == name)
            if not own and (not is_public_row or getattr(player, 'isBot', False)):
                account_id = None
            yield (panel, bool(ally), str(info.vehicleID), name), account_id, own


def _paint(rows):
    _hide_team()
    for row, account_id, own in rows:
        display = _team_rates.get(account_id)
        if display and (not own or not _shown) and _write(*(row + display)):
            _team_shown.append(row)


def _fetch(rows):
    global _pending, _reported_config
    import json
    import os
    import re
    import urllib
    if _pending:
        return
    ids = set(account_id for _, account_id, own in rows if account_id and (not own or not _snapshot)) - _requested
    if not ids:
        _log.info('Team win rate: no new eligible accounts; cached=%s', len(_team_rates))
        return
    try:
        with open(os.path.join('mods', 'configs', 'l4mp', 'win_rate.json'), 'rb') as handle:
            app_id = json.load(handle).get('application_id', '')
        if not isinstance(app_id, basestring) or not re.match(r'^[a-fA-F0-9]{32}$', app_id):
            raise ValueError('invalid application ID')
    except (IOError, ValueError, AttributeError):
        if not _reported_config:
            _log.info('Team win rate: Wargaming application_id missing or invalid in win_rate.json')
            _reported_config = True
        return
    import BigWorld
    ids = sorted(ids)[:100]
    query = urllib.urlencode({
        'application_id': app_id, 'account_id': ','.join(map(str, ids)),
        'extra': 'statistics.random', 'fields': 'statistics.random.wins,statistics.random.battles',
    })
    generation = _generation
    _pending = True

    def received(response):
        global _pending
        if generation != _generation:
            return
        _pending = False
        try:
            code = response.responseCode
            if code != 200:
                _log.warning('Team win rate: HTTP %s; requested=%s', code, len(ids))
                return
            payload = json.loads(response.body)
            if payload.get('status') != 'ok':
                _log.warning('Team win rate: API error %s; requested=%s',
                             payload.get('error', {}).get('code', '?'), len(ids))
                return
            data = payload.get('data') or {}
            available = 0
            for account_id in ids:
                result = data.get(str(account_id)) or {}
                stats = (result.get('statistics') or {}).get('random') or {}
                wins, battles = stats.get('wins'), stats.get('battles')
                if isinstance(wins, (int, long)) and isinstance(battles, (int, long)):
                    display = _format_rate(wins, battles)
                    if display:
                        _team_rates[account_id] = display
                        available += 1
            _requested.update(ids)
            _log.info('Team win rate: requested=%s loaded=%s unavailable=%s',
                      len(ids), available, len(ids) - available)
            if _keys_down:
                _paint(list(_rows()))
        except (AttributeError, TypeError, ValueError):
            _log.warning('Team win rate: invalid API response')

    _log.info('Team win rate: eligible=%s unidentified=%s', len(ids),
              sum(1 for _, account_id, own in rows if not own and not account_id))
    try:
        BigWorld.fetchURL('https://api.worldoftanks.eu/wot/account/info/?' + query,
                          received, None, 8.0, 'GET')
    except Exception:
        _pending = False
        _log.warning('Team win rate: could not start API request')


def _show_team():
    rows = list(_rows())
    _paint(rows)
    _fetch(rows)


def _hide_team():
    for row in _team_shown:
        _write(*(row + ('', 0)))
    del _team_shown[:]


def _hide():
    for row in _shown:
        _write(*(row + ('', 0)))
    del _shown[:]
    _hide_team()


def _down(event):
    import Keys
    if event.key not in (Keys.KEY_LALT, Keys.KEY_RALT) or event.key in _keys_down:
        return
    before = bool(_keys_down)
    _keys_down.add(event.key)
    if not before:
        import BigWorld
        if getattr(BigWorld.player(), 'playerVehicleID', None):
            _log.info('Alt down: own statistics=%s', bool(_snapshot))
        try:
            _show()
        except Exception:
            _log.exception('Could not show own win rate')
        try:
            _show_team()
        except Exception:
            _log.exception('Could not show team win rates')


def _up(event):
    if event.key in _keys_down:
        _keys_down.discard(event.key)
        if not _keys_down:
            if _shown or _team_shown:
                _log.info('Alt up: hiding own and team win rates')
            _hide()


def _reset(*args):
    global _generation, _pending, _reported_config
    _generation += 1
    _pending = False
    _reported_config = False
    _team_rates.clear()
    _requested.clear()
    _keys_down.clear()
    _hide()
    _hide()


def init():
    global _handlers
    if _handlers:
        return
    from gui.Scaleform.daapi.view.battle.classic.players_panel import PlayersPanel
    for name, factory in (('_populate', _populate), ('_dispose', _dispose)):
        original = getattr(PlayersPanel, name)
        wrapped = factory(original)
        setattr(PlayersPanel, name, wrapped)
        _hooks.append((PlayersPanel, name, original, wrapped))
    from gui.InputHandler import g_instance
    from helpers import dependency
    from PlayerEvents import g_playerEvents
    from skeletons.gui.shared import IItemsCache
    cache = dependency.instance(IItemsCache)
    if cache is None:
        return
    _handlers = cache, g_instance, g_playerEvents
    cache.onSyncCompleted += _capture
    g_instance.onKeyDown += _down
    g_instance.onKeyUp += _up
    g_playerEvents.onAvatarBecomeNonPlayer += _reset
    _capture()
    _log.info('Win Rate 0.2.6: Alt-only display initialized (standalone)')


def fini():
    global _handlers, _snapshot
    if _handlers:
        cache, inputs, events = _handlers
        cache.onSyncCompleted -= _capture
        inputs.onKeyDown -= _down
        inputs.onKeyUp -= _up
        events.onAvatarBecomeNonPlayer -= _reset
        _handlers = None
    for cls, name, original, wrapped in reversed(_hooks):
        current = getattr(cls, name)
        if getattr(current, 'im_func', current) is wrapped:
            setattr(cls, name, original)
    del _hooks[:]
    _panels.clear()
    _reset()
    _snapshot = None
