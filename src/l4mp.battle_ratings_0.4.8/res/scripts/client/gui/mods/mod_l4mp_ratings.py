# -*- coding: utf-8 -*-
# L4mp Ratings 0.4.0 - own implementation.
#  * Battle: live WN8 Est. and WNX of the own player, shown under the FPS/ping line.
#  * Battle end: official result notification "Final battle ratings".
#  * Garage: account WN8 / WNX shown under the player name.
# Only the player's own numbers are shown. Data: the game's own personal efficiency feed in battle,
# the official Wargaming public API in the garage, community expected-value tables (XVM / Tomato.gg).
# No swf changes. Every hook is wrapped: a failure here must never break the game.
from __future__ import division
import os, json, time, math, logging

log = logging.getLogger('L4mp.BattleRatings')
DIR = os.path.join('mods', 'configs', 'l4mp')
CFG = os.path.join(DIR, 'ratings.json')
WR_CFG = os.path.join(DIR, 'win_rate.json')
CACHE = os.path.join(DIR, 'ratings_cache.json')

WN8_URL = 'https://static.modxvm.com/wn8-data-exp/json/wg/wn8exp.json'
WNX_URL = 'https://api.tomato.gg/api/wnx/wnx-expected-values.json'
API_TANKS = 'https://api.worldoftanks.eu/wot/tanks/stats/'
API_INFO = 'https://api.worldoftanks.eu/wot/account/info/'
TABLE_MAX_AGE = 24 * 3600.0
GARAGE_MAX_AGE = 15 * 60.0

_cfg = {
    'battle': True, 'garage': True,
    # offsets from the top-left corner, in pixels at 1080p height (scaled up above 1080p)
    'battle_x': 262.0, 'battle_y': 4.0, 'battle_gap': 18.0,
    'garage_x': 72.0, 'garage_y': 122.0,
    # Gameface text: top-left corner as a fraction of the screen height (same place at every resolution)
    'gf_x': 0.0324, 'gf_y': 0.0536,
    'line_gap': 34.0, 'outline_px': 0.0, 'colours': True, 'bold': True, 'bold_px': 1.0,
    'font': '', 'font_boost': 1.7,
    'fonts': ['system_large.font', 'system_medium.font', 'system_small.font',
              'system_large.font', 'default_medium.font', 'default_small.font', 'default_smaller.font'],
    'colour': [238, 244, 250, 255],
    'garage_style': 'garage',  # legacy fallback until config selects gameface or bitmap
    'application_id': '', 'hud_text':True,'hud_size':1.2,'hud_gap':12.0,
}
_wn8 = {}   # tank_id -> dict(damage, kills, spots, defense, win_rate)
_wnx = {}   # tank_id -> dict(damage, kills, spots, assist)
_state = {'hangar': False, 'route': None, 'tables_loading': 0, 'tables_ts': 0.0, 'garage': None, 'garage_ts': 0.0,
          'garage_busy': False, 'garage_text': None, 'tick': False, 'final': {}}
_battles = {}
_originals = {}


# ----------------------------------------------------------------- maths
def _contribution(actual, expected, floor, ceiling):
    return max(0.0, min(ceiling, (actual / expected - floor) / (1.0 - floor)))


def battle_wn8(stats, expected, won=None):
    """Standard WN8. won=None -> provisional outcome equal to the expected win rate."""
    damage = max(0.0, (stats['damage'] / expected['damage'] - 0.22) / 0.78)
    kills = _contribution(stats['kills'], expected['kills'], 0.12, damage + 0.2)
    spots = _contribution(stats['spots'], expected['spots'], 0.38, damage + 0.1)
    defense = _contribution(stats['defense'], expected['defense'], 0.1, damage + 0.1)
    if won is None:
        win_ratio = 1.0
    else:
        win_ratio = float(won) / expected['win_rate']
    win = max(0.0, min(1.8, (win_ratio - 0.71) / 0.29))
    return int(round(980 * damage + 210 * damage * kills + 155 * kills * spots
                     + 75 * defense * kills + 145 * win))


def battle_wnx(stats, expected):
    """L4mp WNX estimate: damage counts together with 0.67 x assisted damage; no win, no defense."""
    damage = stats['damage'] + 0.67 * stats['assist']
    target = expected['damage'] + 0.67 * expected['assist']
    damage_ratio = max(0.0, damage / target - 0.22)
    kills = _contribution(stats['kills'], expected['kills'], 0.12, damage_ratio + 0.4)
    spots = _contribution(stats['spots'], expected['spots'], 0.38, damage_ratio + 0.2)
    raw = 750 * damage_ratio + 200 * kills + 50 * spots
    return int(round(raw * (raw / 1000.0) ** 0.45 * 1.65))


def _scores(tank_id, stats, won=None):
    wn8 = wnx = None
    try:
        row = _wn8.get(tank_id)
        if row:
            wn8 = battle_wn8(stats, row, won)
    except Exception:
        wn8 = None
    try:
        row = _wnx.get(tank_id)
        if row:
            wnx = battle_wnx(stats, row)
    except Exception:
        wnx = None
    return wn8, wnx


def _fmt(wn8, wnx, prefix):
    return '%s%s  |  WNX %s' % (prefix, '--' if wn8 is None else wn8, '--' if wnx is None else wnx)


# ----------------------------------------------------------------- config / cache
def _loadCfg():
    try:
        with open(CFG, 'rb') as f:
            d = json.loads(f.read().decode('utf-8'))
        for k in ('battle', 'garage','hud_text'):
            if k in d:
                _cfg[k] = bool(d[k])
        if 'bold' in d:
            _cfg['bold'] = bool(d['bold'])
        if 'bold_px' in d:
            _cfg['bold_px'] = max(0.0, min(3.0, float(d['bold_px'])))
        if 'colours' in d:
            _cfg['colours'] = bool(d['colours'])
        if d.get('garage_style') in ('gameface', 'bitmap'):
            _cfg['garage_style'] = d['garage_style']
        for k in ('outline_px', 'battle_x', 'battle_y', 'battle_gap', 'garage_x', 'garage_y', 'line_gap', 'gf_x', 'gf_y','hud_size','hud_gap'):
            if k in d:
                _cfg[k] = float(d[k])
        if d.get('font'):
            _cfg['font'] = str(d['font'])
        if 'font_boost' in d:
            _cfg['font_boost'] = max(0.5, min(6.0, float(d['font_boost'])))
        if isinstance(d.get('fonts'), list) and d['fonts']:
            _cfg['fonts'] = [str(f) for f in d['fonts']]
        c = d.get('colour')
        if isinstance(c, list) and len(c) == 4:
            _cfg['colour'] = [int(v) for v in c]
        if d.get('application_id'):
            _cfg['application_id'] = str(d['application_id']).strip()
    except Exception:
        pass
    if not _cfg['application_id']:
        try:
            with open(WR_CFG, 'rb') as f:
                d = json.loads(f.read().decode('utf-8'))
            _cfg['application_id'] = (d.get('application_id') or '').strip()
        except Exception:
            pass


def _loadCache():
    try:
        with open(CACHE, 'rb') as f:
            d = json.loads(f.read().decode('utf-8'))
        for k, v in (d.get('wn8') or {}).items():
            _wn8[int(k)] = v
        for k, v in (d.get('wnx') or {}).items():
            _wnx[int(k)] = v
        _state['tables_ts'] = float(d.get('ts') or 0.0)
        log.info('cache loaded: wn8=%d wnx=%d tanks, age %.1f h', len(_wn8), len(_wnx),
                 (time.time() - _state['tables_ts']) / 3600.0)
    except Exception:
        pass


def _saveCache():
    try:
        if not os.path.isdir(DIR):
            os.makedirs(DIR)
        d = {'ts': _state['tables_ts'],
             'wn8': dict((str(k), v) for k, v in _wn8.items()),
             'wnx': dict((str(k), v) for k, v in _wnx.items())}
        with open(CACHE, 'wb') as f:
            f.write(json.dumps(d).encode('utf-8'))
    except Exception:
        log.exception('cache save failed')


# ----------------------------------------------------------------- expected-value tables
def _rows(payload, id_key, columns, pct=None):
    if isinstance(payload, dict):
        payload = payload.get('data', payload)
    out = {}
    if isinstance(payload, dict):
        payload = list(payload.values())
    for row in payload or []:
        try:
            tank = int(row[id_key])
            vals = dict((k, float(row[f])) for k, f in columns.items())
            if pct and pct in vals:
                vals[pct] /= 100.0
            if not all((not math.isnan(v)) and (not math.isinf(v)) and v >= 0 for v in vals.values()):
                continue
            if any(vals[k] <= 0 for k in vals if k != 'assist'):
                continue
            out[tank] = vals
        except Exception:
            continue
    return out


_WN8_COLS = {'damage': 'expDamage', 'kills': 'expFrag', 'spots': 'expSpot',
             'defense': 'expDef', 'win_rate': 'expWinRate'}
_WNX_COLS = {'damage': 'expected_damage', 'kills': 'expected_frags', 'spots': 'expected_spots',
             'assist': 'expected_assistance'}


def _fetch_table(name, url, id_key, cols, pct, target):
    import BigWorld
    _state['tables_loading'] += 1

    def done():
        _state['tables_loading'] = max(0, _state['tables_loading'] - 1)
        if _state['tables_loading'] == 0:
            _state['tables_ts'] = time.time()
            _saveCache()
            _refresh_all()

    def cb(resp):
        try:
            if getattr(resp, 'responseCode', None) != 200 or not getattr(resp, 'body', None):
                log.warning('%s reference download failed: HTTP %s', name, getattr(resp, 'responseCode', None))
            else:
                rows = _rows(json.loads(resp.body), id_key, cols, pct)
                if rows:
                    target.clear()
                    target.update(rows)
                    log.info('%s reference loaded: %d tank rows', name, len(rows))
                else:
                    log.warning('%s reference returned no usable tank rows', name)
        except Exception:
            log.exception('%s reference could not be parsed', name)
        done()

    try:
        BigWorld.fetchURL(url, cb, None, 20.0, 'GET')
    except Exception:
        log.exception('%s reference request did not start', name)
        done()


def _load_tables():
    _fetch_table('WN8', WN8_URL, 'IDNum', _WN8_COLS, 'win_rate', _wn8)
    _fetch_table('WNX', WNX_URL, 'tank_id', _WNX_COLS, None, _wnx)


def _tables_stale():
    return not _wn8 or not _wnx or (time.time() - _state['tables_ts']) > TABLE_MAX_AGE


def _refresh_all():
    for b in list(_battles.values()):
        try:
            b.display()
        except Exception:
            pass
    _flush_final()
    try:
        _garage_update(force=True)
    except Exception:
        pass


# ----------------------------------------------------------------- GUI text helper
def _scale_and_size():
    import GUI
    width, height = GUI.screenResolution()[:2]
    if width <= 0 or height <= 0:
        return None
    return width, height, max(0.75, height / 1080.0)


# rating colours (upper bound exclusive, RGBA): red, yellow, light green, green, light blue, blue, purple
SCALE = [(701, (255, 64, 64, 255)), (1001, (245, 224, 80, 255)), (1301, (150, 235, 110, 255)),
         (1601, (50, 185, 70, 255)), (2001, (110, 200, 255, 255)), (2501, (50, 110, 255, 255)),
         (999999, (192, 112, 240, 255))]


def _colour(value):
    if value is None or not _cfg['colours']:
        return tuple(_cfg['colour'])
    for bound, rgba in SCALE:
        if value < bound:
            return rgba
    return SCALE[-1][1]


def _place(t, x_px, y_px):
    # same placement rule that was tuned for the FPS/ping line: offset/width and offset/height in clip space
    sz = _scale_and_size()
    if sz is None:
        return
    width, height, scale = sz
    t.position = (-1.0 + x_px * scale / width, 1.0 - y_px * scale / height, 0.1)


def _pick_font():
    """Pick the bitmap font whose measured width best matches the target for this screen height.
    Target = font_boost x width of system_small at 1440p, scaled linearly with the screen height.
    A configured "font" overrides everything."""
    if _cfg['font']:
        return _cfg['font']
    import GUI
    size = _scale_and_size()
    height = size[1] if size else 1440.0
    if _state.get('font') and _state.get('font_h') == height:
        return _state['font']
    probe = 'WN8 1234'
    widths = {}
    unsupported = False
    for name in _cfg['fonts']:
        try:
            t = GUI.Text(probe)
            t.font = name
            w = float(t.stringDimensions(probe)[0])
            if w > 0:
                widths[name] = w
        except AttributeError:
            unsupported = True
            break
        except Exception:
            pass
    if unsupported or not widths:
        chosen = 'default_smaller.font' if unsupported else 'system_small.font'
        log.info('Font probe unavailable (%s); using %s', 'unsupported' if unsupported else 'no widths', chosen)
    else:
        ref = widths.get('system_small.font') or min(widths.values())
        target = _cfg['font_boost'] * ref * (height / 1440.0)
        chosen = min(widths, key=lambda n: abs(math.log(widths[n] / target)))
        log.info('Fonts %s | height=%d ref=%.1f target=%.1f -> %s', 
                 ', '.join('%s=%.1f' % (n, widths[n]) for n in sorted(widths)), height, ref, target, chosen)
    _state['font'] = chosen
    _state['font_h'] = height
    return chosen


def _new_text():
    import GUI
    t = GUI.Text('')
    t.font = _pick_font()
    t.horizontalAnchor = GUI.Simple.eHAnchor.LEFT
    t.verticalAnchor = GUI.Simple.eVAnchor.TOP
    t.colour = tuple(_cfg['colour'])
    GUI.addRoot(t)
    return t


def _rgb(c):
    return int(c[0]) << 16 | int(c[1]) << 8 | int(c[2])


def _hud_push(texts):
    # The released HUD used bitmap text instead of the legacy Flash panel.
    return None


class Lines(object):
    """Two stacked lines (WN8 on top, WNX below), each with its own colour.
    "Bold": every line is drawn twice, the copy shifted by bold_px real pixels (thicker strokes)."""

    def __init__(self):
        self.texts = [
         [
          None] * 11, [None] * 11]
        return

    def show(self, x_px, y_px, wn8_label, wn8, wnx_label, wnx, horizontal=False):
        rows = ((wn8_label, wn8), (wnx_label, wnx))
        sz = _scale_and_size()
        shift = 0.0
        for i, (label, value) in enumerate(rows):
            text = label % ('--' if value is None else value)
            colour = _colour(value)
            font = _pick_font()
            o = max(0.0, _cfg['outline_px'])
            lay = []
            if o > 0:
                lay += [(-o, 0.0, 1), (o, 0.0, 1), (0.0, -o, 1), (0.0, o, 1), (-o, -o, 1), (o, o, 1), (-o, o, 1), (o, -o, 1)]
            if _cfg['bold']:
                lay.append((2.0 * _cfg['bold_px'], 0.0, 0))
            lay.append((0.0, 0.0, 0))
            for j, (ox, oy, shadow) in enumerate(lay):
                if self.texts[i][j] is None:
                    self.texts[i][j] = _new_text()
                t = self.texts[i][j]
                if t.font != font:
                    t.font = font
                if horizontal:
                    _place(t, x_px, y_px)
                else:
                    _place(t, x_px, y_px + i * _cfg['line_gap'])
                p = t.position
                if sz:
                    t.position = (
                     p[0] + shift + ox / sz[0], p[1] - oy / sz[1], p[2])
                if t.text != text:
                    t.text = text
                c = (0, 0, 0, 230) if shadow else tuple(colour)
                if tuple(t.colour) != c:
                    t.colour = c

            for j in range(len(lay), 11):
                if self.texts[i][j] is not None:
                    _drop(self.texts[i][j])
                    self.texts[i][j] = None

            if horizontal and i == 0 and sz:
                try:
                    w = float(self.texts[0][0].stringDimensions(text)[0])
                except Exception:
                    w = 120.0

                shift = 2.0 * (w + _cfg['battle_gap']) / sz[0]

        return

    def close(self):
        for row in self.texts:
            for j, t in enumerate(row):
                _drop(t)
                row[j] = None

        return


def _drop(t):
    try:
        import GUI
        if t is not None:
            GUI.delRoot(t)
    except Exception:
        pass


# ----------------------------------------------------------------- battle
class BattleInputs(object):
    def __init__(self, events, totals, modes):
        self.events, self.totals, self.modes = events, totals, modes
        self.spots, self.kills, self.defense = set(), set(), 0
        self.last = None
        self.last_display = None
        self.hud = None

    def update(self, controller, events):
        for event in events:
            kind = event.getBattleEventType()
            if kind == self.events.SPOTTED:
                target = event.getTargetID()
                if target:
                    self.spots.add(target)
            elif kind == self.events.KILL:
                target = event.getTargetID()
                if target:
                    self.kills.add(target)
            elif kind == self.events.BASE_CAPTURE_DROPPED:
                self.defense = max(self.defense, int(event.getCount() or 0))
        damage = controller.getTotalEfficiency(self.totals.DAMAGE)
        assist = controller.getTotalEfficiency(self.totals.ASSIST_DAMAGE)
        values = (int(damage), len(self.spots), int(assist), len(self.kills), self.defense)
        if values != self.last:
            self.last = values
            log.info('Own battle: damage=%d spots=%d assist=%d kills=%d defense=%d' % values)
        self.display()

    def display(self):
        import BigWorld
        if not _cfg['battle']:
            return
        avatar = BigWorld.player()
        arena = getattr(avatar, 'arena', None)
        if getattr(arena, 'bonusType', None) not in self.modes:
            return
        vtype = getattr(getattr(avatar, 'vehicleTypeDescriptor', None), 'type', None)
        tank_id = getattr(vtype, 'compactDescr', None)
        if not tank_id or self.last is None:
            return
        stats = dict(zip(('damage', 'spots', 'assist', 'kills', 'defense'), self.last))
        wn8, wnx = _scores(tank_id, stats)
        scores = (tank_id, wn8, wnx)
        if scores != self.last_display:
            log.info('Battle rating: tank=%s wn8_est=%s wnx=%s' % scores)
            self.last_display = scores
        texts = (
         'WN8 Est. %s' % ('--' if wn8 is None else wn8), _colour(wn8),
         'WNX %s' % ('--' if wnx is None else wnx), _colour(wnx))
        _state['hud_last'] = texts
        if _hud_push(texts):
            if self.hud is not None:
                self.hud.close()
                self.hud = None
            return
        if self.hud is None:
            self.hud = Lines()
        self.hud.show(_cfg['battle_x'], _cfg['battle_y'], 'WN8 Est. %s', wn8, 'WNX %s', wnx, horizontal=True)

    def close(self):
        if self.hud is not None:
            self.hud.close()
        self.hud = None
        _state['hud_last'] = None
        _hud_push(None)
        return


def _battle_result_data(result, random_mode):
    common = result.get('common') or {}
    if common.get('bonusType') != random_mode:
        return None
    winner = common.get('winnerTeam')
    if winner not in (0, 1, 2):
        return None
    personal = result.get('personal') or {}
    vehicles = [(k, v) for k, v in personal.items()
                if k != 'avatar' and isinstance(v, dict) and 'damageDealt' in v]
    if len(vehicles) != 1:
        return None
    tank_id, vehicle = vehicles[0]
    team = vehicle.get('team')
    if team not in (1, 2):
        return None
    stats = dict(damage=vehicle['damageDealt'], spots=vehicle['spotted'], kills=vehicle['kills'],
                 defense=vehicle['droppedCapturePoints'],
                 assist=vehicle.get('damageAssistedRadio', 0) + vehicle.get('damageAssistedTrack', 0))
    return int(tank_id), stats, winner == team


def _publish_final(arena_id, data):
    from gui import SystemMessages
    tank_id, stats, won = data
    wn8, wnx = _scores(tank_id, stats, won)
    _state['final'].pop(arena_id, None)
    log.info('Final battle rating: arena=%s tank=%s won=%s official=%s wn8=%s wnx=%s',
             arena_id, tank_id, won, stats, wn8, wnx)
    if wn8 is not None or wnx is not None:
        SystemMessages.pushMessage(_fmt(wn8, wnx, 'Final battle ratings: WN8 '))


def _record_final(result, random_mode):
    arena_id = result.get('arenaUniqueID')
    if not arena_id or arena_id in _state['final']:
        return
    data = _battle_result_data(result, random_mode)
    if data is None:
        return
    _state['final'][arena_id] = data
    if len(_state['final']) > 128:
        _state['final'].pop(next(iter(_state['final'])))
    if not _state['tables_loading']:
        _publish_final(arena_id, data)


def _flush_final():
    for arena_id, data in list(_state['final'].items()):
        try:
            _publish_final(arena_id, data)
        except Exception:
            log.exception('Could not publish final battle rating')


# ----------------------------------------------------------------- garage (account WN8 / WNX)
def _account_scores(rows, assist_avg=None):
    """rows: list of (tank_id, battles, damage, assist, frags, spotted, defense, wins) -> (wn8, wnx)."""
    tot = dict(battles=0.0, damage=0.0, assist=0.0, frags=0.0, spotted=0.0, defense=0.0, wins=0.0)
    e8 = dict(damage=0.0, kills=0.0, spots=0.0, defense=0.0, win_rate=0.0, n=0.0)
    ex = dict(damage=0.0, kills=0.0, spots=0.0, assist=0.0, n=0.0)
    for tank_id, b, dmg, ast, frg, spt, dfn, win in rows:
        if b <= 0:
            continue
        tot['battles'] += b
        tot['damage'] += dmg
        tot['assist'] += ast
        tot['frags'] += frg
        tot['spotted'] += spt
        tot['defense'] += dfn
        tot['wins'] += win
        r8 = _wn8.get(tank_id)
        if r8:
            e8['n'] += b
            for k in ('damage', 'kills', 'spots', 'defense', 'win_rate'):
                e8[k] += r8[k] * b
        rx = _wnx.get(tank_id)
        if rx:
            ex['n'] += b
            for k in ('damage', 'kills', 'spots', 'assist'):
                ex[k] += rx[k] * b
    wn8 = wnx = None
    if e8['n'] > 0:
        n = e8['n']
        expected = dict((k, e8[k] / n) for k in ('damage', 'kills', 'spots', 'defense', 'win_rate'))
        # actual averages over the same battles (tanks without a table row are left out of both sides)
        stats = dict(damage=tot['damage'] / tot['battles'], kills=tot['frags'] / tot['battles'],
                     spots=tot['spotted'] / tot['battles'], defense=tot['defense'] / tot['battles'])
        wn8 = battle_wn8(stats, expected, tot['wins'] / tot['battles'])
    if assist_avg is not None and assist_avg > 0 and tot['battles'] > 0:
        # tank rows carry no assist numbers: use the account-wide average per battle instead
        tot['assist'] = assist_avg * tot['battles']
    if ex['n'] > 0 and tot['assist'] > 0:
        n = ex['n']
        expected = dict((k, ex[k] / n) for k in ('damage', 'kills', 'spots', 'assist'))
        stats = dict(damage=tot['damage'] / tot['battles'], kills=tot['frags'] / tot['battles'],
                     spots=tot['spotted'] / tot['battles'], assist=tot['assist'] / tot['battles'])
        wnx = battle_wnx(stats, expected)
    return wn8, wnx, int(tot['battles'])


def _garage_fetch(account_id):
    import BigWorld
    app = _cfg['application_id']
    if not app or _state['garage_busy']:
        return
    _state['garage_busy'] = True
    base = '%s?application_id=%s&account_id=%s&fields=' % (API_TANKS, app, account_id)
    with_assist = base + 'tank_id,all.battles,all.damage_dealt,all.frags,all.spotted,' \
        'all.dropped_capture_points,all.wins,all.damage_assisted_radio,all.damage_assisted_track'
    without = base + 'tank_id,all.battles,all.damage_dealt,all.frags,all.spotted,' \
        'all.dropped_capture_points,all.wins'

    def finish(rows, has_assist, assist_avg=None):
        _state['garage_busy'] = False
        wn8, wnx, battles = _account_scores(rows, assist_avg)
        if not has_assist and not assist_avg:
            wnx = None
        _state['garage'] = (wn8, wnx, battles)
        _state['garage_ts'] = time.time()
        log.info('Garage ratings: wn8=%s wnx=%s battles=%s (tanks=%d)', wn8, wnx, battles, len(rows))
        _garage_update(force=True)

    def parse(resp, has_assist):
        if getattr(resp, 'responseCode', None) != 200 or not getattr(resp, 'body', None):
            return None
        data = json.loads(resp.body)
        if data.get('status') != 'ok':
            log.info('Garage ratings: API error %s', data.get('error'))
            return None
        rows = []
        for rec in ((data.get('data') or {}).get(str(account_id)) or []):
            a = rec.get('all') or {}
            rows.append((int(rec['tank_id']), a.get('battles') or 0, a.get('damage_dealt') or 0,
                         (a.get('damage_assisted_radio') or 0) + (a.get('damage_assisted_track') or 0),
                         a.get('frags') or 0, a.get('spotted') or 0,
                         a.get('dropped_capture_points') or 0, a.get('wins') or 0))
        return rows

    def second(resp):
        try:
            rows = parse(resp, False)
            if rows is None:
                _state['garage_busy'] = False
                log.warning('Garage ratings: API failed (code=%s)', getattr(resp, 'responseCode', None))
                return
            info_fetch(rows)
        except Exception:
            _state['garage_busy'] = False
            log.exception('Garage ratings callback failed')

    def info_fetch(rows):
        # account-wide average assisted damage per battle (the per-tank list has no assist fields)
        url_f = '%s?application_id=%s&account_id=%s&fields=statistics.all.battles,' \
            'statistics.all.avg_damage_assisted' % (API_INFO, app, account_id)
        url_all = '%s?application_id=%s&account_id=%s' % (API_INFO, app, account_id)

        def got(resp, filtered):
            try:
                avg = None
                if getattr(resp, 'responseCode', None) == 200 and getattr(resp, 'body', None):
                    data = json.loads(resp.body)
                    if data.get('status') == 'ok':
                        a = (((data.get('data') or {}).get(str(account_id)) or {}).get('statistics') or {}).get('all') or {}
                        avg = a.get('avg_damage_assisted')
                        if avg is None and a.get('avg_damage_assisted_radio') is not None:
                            avg = (a.get('avg_damage_assisted_radio') or 0) + (a.get('avg_damage_assisted_track') or 0)
                        if avg is None and a.get('battles') and a.get('damage_assisted_radio') is not None:
                            avg = ((a.get('damage_assisted_radio') or 0) + (a.get('damage_assisted_track') or 0)) / float(a['battles'])
                    else:
                        log.info('Garage ratings: account info error %s', data.get('error'))
                if avg is None and filtered:
                    BigWorld.fetchURL(url_all, lambda r: got(r, False), None, 30.0, 'GET')
                    return
                log.info('Garage ratings: account average assist=%s', avg)
                finish(rows, False, float(avg) if avg else None)
            except Exception:
                log.exception('Garage assist callback failed')
                finish(rows, False, None)
        try:
            BigWorld.fetchURL(url_f, lambda r: got(r, True), None, 30.0, 'GET')
        except Exception:
            log.exception('Garage assist request did not start')
            finish(rows, False, None)

    def first(resp):
        try:
            rows = parse(resp, True)
            if rows is None:
                log.info('Garage ratings: assist fields refused, retrying without them')
                BigWorld.fetchURL(without, second, None, 30.0, 'GET')
                return
            finish(rows, True)
        except Exception:
            _state['garage_busy'] = False
            log.exception('Garage ratings callback failed')

    try:
        BigWorld.fetchURL(with_assist, first, None, 30.0, 'GET')
    except Exception:
        _state['garage_busy'] = False
        log.exception('Garage ratings request did not start')


def _visible_route(machine):
    states = machine.getNonEmptyEnteredStates()
    if not states:
        return None
    return str(states[-1].getStateID())


def _is_hangar_route(route):
    # Only the plain garage. Every sub-screen (equipment, crew, customisation, ...) has a longer route
    # such as hangar/loadout/equipment, and the text must vanish the moment any of them opens.
    return bool(route) and str(route).endswith('/hangar/{root}')


def _in_garage():
    import BigWorld
    pl = BigWorld.player()
    return pl is not None and pl.__class__.__name__ == 'PlayerAccount' and getattr(pl, 'databaseID', None)


# ----------------------------------------------------------------- garage lettering (own Gameface text)
# The text is drawn by a small HTML panel (DejaVu Sans Bold, thin dark outline, size follows the screen height).
# It is injected into the hangar's vehicle-statistics view through the OpenWG Gameface library. If that fails for any
# reason, the old bitmap-font text is used instead, so the garage never ends up without numbers.
GF_MODULE = 'coui://gui/gameface/mods/l4mp/ratings/RatingsPanel.js'
GF_NAME = 'l4mp_ratings_garage'
GF_PROP = 'l4mpRatings'
_gf = {'models': {}, 'last': None, 'failed': False, 'own': {}}


def _gf_active():
    return _cfg['garage_style'] == 'gameface' and not _gf['failed'] and bool(_gf['models'])


def _gf_payload():
    g = _state['garage']
    show = bool(_cfg['garage'] and _state['hangar'] and g is not None)
    lines = []
    if show:
        lines.append({'l': 'WN8', 'v': '--' if g[0] is None else str(g[0]),
                      'c': '#%02x%02x%02x' % tuple(_colour(g[0])[:3])})
        lines.append({'l': 'WNX', 'v': '--' if g[1] is None else str(g[1]), 'c': '#eef4fa'})
    return {'show': show, 'lines': lines, 'x': _cfg['gf_x'], 'y': _cfg['gf_y']}


def _gf_push(force=False):
    if not _gf['models']:
        return
    data = json.dumps(_gf_payload(), sort_keys=True)
    if data == _gf['last'] and not force:
        return
    _gf['last'] = data
    for model in list(_gf['models'].values()):
        try:
            model.send(data)
        except Exception:
            log.exception('Garage panel update failed')


GF_DEFAULT = (0.0324, 0.0536)


def _save_position(x, y):
    """Remember the dragged position in ratings.json (only gf_x / gf_y are touched)."""
    try:
        d = {}
        try:
            with open(CFG, 'rb') as f:
                d = json.loads(f.read().decode('utf-8'))
        except Exception:
            d = {}
        d['gf_x'] = round(x, 5)
        d['gf_y'] = round(y, 5)
        if not os.path.isdir(DIR):
            os.makedirs(DIR)
        tmp = CFG + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(json.dumps(d, indent=2, sort_keys=True).encode('utf-8'))
        if os.path.exists(CFG):
            os.remove(CFG)
        os.rename(tmp, CFG)
    except Exception:
        log.exception('Could not save garage text position')


def _gf_moved(args):
    try:
        if args.get('reset'):
            x, y = GF_DEFAULT
        else:
            x = float(args.get('x', _cfg['gf_x']))
            y = float(args.get('y', _cfg['gf_y']))
        if not (-0.5 <= x <= 3.0 and -0.5 <= y <= 1.5):
            return
        _cfg['gf_x'], _cfg['gf_y'] = x, y
        _save_position(x, y)
        log.info('Garage text moved to x=%.4f y=%.4f', x, y)
        _gf_push(True)
    except Exception:
        log.exception('Garage text move failed')


def _make_model_class():
    from frameworks.wulf import ViewModel

    class RatingsModel(ViewModel):
        __slots__ = ('onMove',)

        def __init__(self, properties=1, commands=1):
            super(RatingsModel, self).__init__(properties=properties, commands=commands)

        def _initialize(self):
            super(RatingsModel, self)._initialize()
            self._addStringProperty('payload', '{}')
            self.onMove = self._addCommand('onMove')

        def send(self, payload):
            with self.transaction():
                self._setString(0, payload)
    return RatingsModel


def _install_gameface():
    import openwg_gameface
    from gui.impl.gen.view_models.views.lobby.hangar.sub_views.vehicle_statistics_model import VehicleStatisticsModel
    from gui.impl.lobby.hangar.presenters.vehicle_statistics_presenter import VehiclesStatisticsPresenter
    Model = _make_model_class()

    def mk_model_init(orig):
        def _initialize(model, *a, **kw):
            seen = [False]
            real = openwg_gameface.ModInjectModel

            def _inject(name, styles, scripts, modules, *args, **kwargs):
                # Another mod (the MoE panel) may already inject into this view; only one ModInjectModel
                # can exist per view, so our script is appended to that list instead of a second injection.
                # The real class must be back in place before it is built (it refers to itself by name).
                openwg_gameface.ModInjectModel = real
                mods = list(modules or [])
                if GF_MODULE not in mods:
                    mods.append(GF_MODULE)
                seen[0] = True
                try:
                    return real(name, styles, scripts, mods, *args, **kwargs)
                except Exception:
                    log.exception('Garage panel: extended injection failed, plain one used')
                    return real(name, styles, scripts, modules, *args, **kwargs)
            openwg_gameface.ModInjectModel = _inject
            try:
                result = orig(model, *a, **kw)
            finally:
                openwg_gameface.ModInjectModel = real
            try:
                if not seen[0]:
                    openwg_gameface.gf_mod_inject(model, GF_NAME, modules=[GF_MODULE])
                own = Model()
                model._addViewModelProperty(GF_PROP, own)
                # Our own object is kept and used directly. Child indexes are never guessed or scanned:
                # reading an index that does not exist can crash the game.
                _gf['own'][id(model)] = own
            except Exception:
                _gf['failed'] = True
                log.exception('Garage panel could not be added; bitmap text stays in use')
            return result
        return _initialize

    def mk_loading(orig):
        def _onLoading(presenter, *a, **kw):
            result = orig(presenter, *a, **kw)
            try:
                root = presenter.getViewModel()
                child = _gf['own'].get(id(root))
                if child is None:
                    raise RuntimeError('own model unknown')
                _gf['models'][presenter] = child
                child.onMove += _gf_moved
                log.info('Garage panel attached')
                _gf_push(True)
                _garage_update(force=True)
            except Exception:
                _gf['failed'] = True
                log.exception('Garage panel could not attach; bitmap text stays in use')
            return result
        return _onLoading

    def mk_finalize(orig):
        def _finalize(presenter, *a, **kw):
            child = _gf['models'].pop(presenter, None)
            try:
                _gf['own'].pop(id(presenter.getViewModel()), None)
            except Exception:
                pass
            try:
                if child is not None:
                    child.onMove -= _gf_moved
            except Exception:
                pass
            return orig(presenter, *a, **kw)
        return _finalize

    _wrap(VehicleStatisticsModel, '_initialize', mk_model_init)
    _wrap(VehiclesStatisticsPresenter, '_onLoading', mk_loading)
    _wrap(VehiclesStatisticsPresenter, '_finalize', mk_finalize)



def _garage_update(force=False):

    if not _cfg['garage']:
        return
    acc = _in_garage() if _state['hangar'] else None
    use_gf = _gf_active()
    if not acc or use_gf:
        if _state['garage_text'] is not None:
            _state['garage_text'].close()
            _state['garage_text'] = None
    if not acc:
        _gf_push()
        return
    if _tables_stale() and not _state['tables_loading'] and not _wn8:
        _load_tables()
    if (_state['garage'] is None or time.time() - _state['garage_ts'] > GARAGE_MAX_AGE) \
            and _wn8 and not _state['garage_busy']:
        _garage_fetch(acc)
    g = _state['garage']
    if g is None:
        _gf_push()
        return
    if use_gf:
        _gf_push()
        return
    if _state['garage_text'] is None:
        _state['garage_text'] = Lines()
    _state['garage_text'].show(_cfg['garage_x'], _cfg['garage_y'], 'WN8 %s', g[0], 'WNX %s', g[1])


def _tick():
    import BigWorld
    try:
        _garage_update()
    except Exception:
        log.exception('garage tick failed')
    _state['tick'] = BigWorld.callback(3.0, _tick)


# ----------------------------------------------------------------- hooks
def _wrap(cls, name, make):
    original = getattr(cls, name)
    key = (cls, name)
    if key in _originals:
        return
    _originals[key] = original
    setattr(cls, name, make(original))


def init():
    import BigWorld
    _loadCfg()
    _loadCache()
    try:
        from constants import ARENA_BONUS_TYPE
        from BattleFeedbackCommon import BATTLE_EVENT_TYPE
        from gui.battle_control.battle_constants import PERSONAL_EFFICIENCY_TYPE
        from gui.battle_control.controllers.personal_efficiency_ctrl import PersonalEfficiencyController as PEC
        modes = (ARENA_BONUS_TYPE.REGULAR, ARENA_BONUS_TYPE.TRAINING)

        def mk_start(orig):
            def start(self, *a, **kw):
                result = orig(self, *a, **kw)
                try:
                    _battles[self] = BattleInputs(BATTLE_EVENT_TYPE, PERSONAL_EFFICIENCY_TYPE, modes)
                    log.info('Own battle rating collector attached')
                    if _tables_stale() and not _state['tables_loading']:
                        _load_tables()
                except Exception:
                    log.exception('Could not attach battle rating')
                return result
            return start

        def mk_recv(orig):
            def recv(self, events, *a, **kw):
                result = orig(self, events, *a, **kw)
                try:
                    b = _battles.get(self)
                    if b is not None:
                        b.update(self, events)
                except Exception:
                    log.exception('Could not update own battle rating')
                return result
            return recv

        def mk_stop(orig):
            def stop(self, *a, **kw):
                try:
                    b = _battles.pop(self, None)
                    if b is not None:
                        b.close()
                except Exception:
                    log.exception('Could not remove own battle rating')
                return orig(self, *a, **kw)
            return stop

        _wrap(PEC, 'startControl', mk_start)
        _wrap(PEC, '_onPlayerFeedbackReceived', mk_recv)
        _wrap(PEC, 'stopControl', mk_stop)
    except Exception:
        log.exception('Battle hooks failed')
    try:
        from gui.Scaleform.daapi.view.battle.shared.debug_panel import DebugPanel

        def mk_pop(orig):

            def pop(self, *a, **kw):
                result = orig(self, *a, **kw)
                try:
                    _state['panel'] = self
                    _state['hud_failed'] = False
                    if _state.get('hud_last'):
                        _hud_push(_state['hud_last'])
                except Exception:
                    log.exception('HUD panel attach failed')

                return result

            return pop

        def mk_dis(orig):

            def dis(self, *a, **kw):
                if _state.get('panel') is self:
                    _state['panel'] = None
                return orig(self, *a, **kw)

            return dis

        _wrap(DebugPanel, '_populate', mk_pop)
        _wrap(DebugPanel, '_dispose', mk_dis)
    except Exception:
        log.exception('HUD panel hooks failed; bitmap text stays in use')

    try:
        from gui.lobby_state_machine.lobby_state_machine import LobbyStateMachine as LSM

        def mk_route(orig):
            def route(self, *a, **kw):
                result = orig(self, *a, **kw)
                try:
                    old = _state['route']
                    _state['route'] = _visible_route(self)
                    if old != _state['route']:
                        log.info('Garage route: %s hangar=%s', _state['route'], _is_hangar_route(_state['route']))
                    _state['hangar'] = _is_hangar_route(_state['route'])
                    _garage_update()
                except Exception:
                    log.exception('route update failed')
                return result
            return route

        _wrap(LSM, '_LobbyStateMachine__updateVisibleRoute', mk_route)
    except Exception:
        log.exception('Lobby route hook failed')
    try:
        from constants import ARENA_BONUS_TYPE
        from gui.battle_results.service import BattleResultsService as BRS

        def mk_post(orig):
            def post(self, result, *a, **kw):
                try:
                    _record_final(result, ARENA_BONUS_TYPE.REGULAR)
                except Exception:
                    log.exception('Could not publish final battle rating')
                return orig(self, result, *a, **kw)
            return post

        _wrap(BRS, 'postResult', mk_post)
    except Exception:
        log.exception('Result hook failed')
    if _cfg['garage_style'] == 'gameface':
        try:
            _install_gameface()
        except Exception:
            _gf['failed'] = True
            log.exception('Garage panel hooks failed; bitmap text stays in use')
    if _tables_stale():
        BigWorld.callback(3.0, _load_tables)
    _state['tick'] = BigWorld.callback(3.0, _tick)
    log.info('L4mp Ratings 0.4.0 loaded (battle=%s garage=%s app_id=%s)',
             _cfg['battle'], _cfg['garage'], 'yes' if _cfg['application_id'] else 'NO')


def fini():
    try:
        for (cls, name), original in list(_originals.items()):
            setattr(cls, name, original)
        _originals.clear()
        for b in list(_battles.values()):
            b.close()
        _battles.clear()
        if _state['garage_text'] is not None:
            _state['garage_text'].close()
        _state['garage_text'] = None
        _gf['models'].clear()
    except Exception:
        pass


# --- Ratings layout and scaling ---
_is_high_caliber = False

# Keep the tuning used at 2560 x 1440. Original offsets were expressed in
# 1080-reference units, except the Ratings clip-space conversion uses half pixels.
_reference_width = 2560.0
_reference_height = 1440.0
_reference_scale = _reference_height / 1080.0


def _viewport():
    import GUI
    width, height = GUI.screenResolution()[:2]
    return (width, height) if width > 0 and height > 0 else None


def _scale_and_size():
    size = _viewport()
    if size is None:
        return None
    width, height = size
    return width, height, _reference_scale * (height / _reference_height)


def _place(item, x_px, y_px):
    size = _scale_and_size()
    if size is None:
        return
    width, height, y_scale = size
    x_scale = min(y_scale, _reference_scale * (width / _reference_width))
    if _is_high_caliber:
        if _cfg.get('anchor') == 'center':
            # The legacy "center" setting passes a right-edge offset via _ax().
            # Preserve that anchor and scale only the configured offset.
            x_clip = 1.0 + (x_px - width / y_scale) * (2.0 * x_scale / width)
        else:
            x_clip = -1.0 + (2.0 * x_px * x_scale / width)
        y_clip = 1.0 - (2.0 * y_px * y_scale / height)
    else:
        x_position = x_px * x_scale / 2.0
        if _drawing_battle_ratings:
            x_position = max(x_position, _fps_clearance * _hud_ui_scale)
        x_clip = -1.0 + 2.0 * x_position / width
        y_clip = 1.0 - y_px * y_scale / height
    item.position = (x_clip, y_clip, 0.1)


# Keep clear of the vanilla FPS/ping and clock at the game's interface scale.
_fps_clearance = 262 * _reference_scale / 2.0
_clock_clearance = 66.0
_hud_ui_scale = 1.0
_drawing_battle_ratings = False


def _read_ui_scale():
    try:
        from account_helpers.settings_core import settings_constants
        from helpers import dependency
        from skeletons.account_helpers.settings_core import ISettingsCore
        scale = float(dependency.instance(ISettingsCore).getSetting(
            settings_constants.GRAPHICS.INTERFACE_SCALE))
        return scale if 0.5 <= scale <= 8.0 else 1.0
    except (ImportError, AttributeError, KeyError, TypeError, ValueError, RuntimeError):
        return 1.0


if _is_high_caliber:
    _base_display = Tracker.display

    def _display_with_clock_clearance(self):
        _base_display(self)
        viewport = _viewport()
        if viewport is None or not _cfg.get('enabled') or self.threshold <= 0:
            return
        # Measure the glyphs and star that the original layout actually drew.
        pixels_to_clip = 2.0 / viewport[0]
        right_edges = []
        for row in self.text:
            if not row:
                continue
            last = row[-1]
            try:
                glyph_width = float(last.stringDimensions(last.text)[0])
            except (AttributeError, TypeError, ValueError):
                glyph_width = 16.0
            right_edges.append(last.position[0] + max(glyph_width, 0.0) * pixels_to_clip)
        if self.star is not None:
            right_edges.append(self.star.position[0] + self.star.size[0] * pixels_to_clip)
        if not right_edges:
            return
        clock_left = 1.0 - _clock_clearance * _hud_ui_scale * pixels_to_clip
        overlap = max(right_edges) - clock_left
        if overlap <= 0:
            return
        for row in self.text:
            for component in row or ():
                x, y, z = component.position
                component.position = (x - overlap, y, z)
        if self.star is not None:
            x, y, z = self.star.position
            self.star.position = (x - overlap, y, z)

    Tracker.display = _display_with_clock_clearance
else:
    _base_show = Lines.show
    _base_font = _pick_font
    _base_hud_push = _hud_push

    def _is_1080p_battle_layout():
        return _viewport() == (1920, 1080)

    def _pick_font():
        if _drawing_battle_ratings and not _cfg.get('font'):
            viewport = _viewport()
            if viewport == (1920, 1080):
                return 'system_large.font'
            if viewport == (1366, 768):
                return 'default_small.font'
        return _base_font()

    def _hud_push(texts):
        if texts is None or not _is_1080p_battle_layout():
            return _base_hud_push(texts)
        size = _cfg['hud_size']
        _cfg['hud_size'] = size * 1.25
        try:
            return _base_hud_push(texts)
        finally:
            _cfg['hud_size'] = size

    def _show_with_fps_clearance(self, x_px, y_px, wn8_label, wn8, wnx_label, wnx, horizontal=False):
        global _drawing_battle_ratings
        _drawing_battle_ratings = horizontal
        try:
            if horizontal and _is_1080p_battle_layout():
                y_px += 10.0
            return _base_show(self, x_px, y_px, wn8_label, wn8, wnx_label, wnx, horizontal)
        finally:
            _drawing_battle_ratings = False

    Lines.show = _show_with_fps_clearance


_resize_callback = None
_last_viewport = None
_resize_active = False
_base_init = init
_base_fini = fini


def _check_viewport():
    import BigWorld
    global _last_viewport, _resize_callback, _hud_ui_scale
    _resize_callback = None
    if not _resize_active:
        return
    try:
        size = _viewport()
        ui_scale = _read_ui_scale()
        if size is not None and (size != _last_viewport or ui_scale != _hud_ui_scale):
            _last_viewport = size
            _hud_ui_scale = ui_scale
            for tracker in list(_battles.values()):
                visible = tracker.threshold > 0 if _is_high_caliber else (
                    tracker.hud is not None or _state.get('hud_last') is not None)
                if visible:
                    tracker.display()
            if not _is_high_caliber and _state.get('garage_text') is not None:
                _garage_update()
    except Exception:
        log.exception('Could not reposition HUD at the new viewport size')
    finally:
        if _resize_active:
            _resize_callback = BigWorld.callback(0.5, _check_viewport)


def init():
    import BigWorld
    global _resize_active, _last_viewport, _resize_callback, _hud_ui_scale
    _base_init()
    _hud_ui_scale = _read_ui_scale()
    if not _resize_active:
        _resize_active = True
        _last_viewport = None
        _resize_callback = BigWorld.callback(0.5, _check_viewport)


def fini():
    import BigWorld
    global _resize_active, _resize_callback
    _resize_active = False
    try:
        if _resize_callback is not None:
            BigWorld.cancelCallback(_resize_callback)
    finally:
        _resize_callback = None
        _base_fini()


# --- Battle summary feedback and viewport updates ---
# The client can report totals separately from its per-event feedback.
def _l4mp_update_hud(controller, tracker):
    if _is_high_caliber:
        tracker.update(controller)
    elif _cfg.get('battle'):
        tracker.update(controller, ())


def _l4mp_summary_feedback(original):
    def feedback(controller, *args, **kwargs):
        result = original(controller, *args, **kwargs)
        tracker = _battles.get(controller)
        if tracker is not None:
            try:
                _l4mp_update_hud(controller, tracker)
            except Exception:
                log.exception('Could not update HUD from battle summary feedback')
        return result
    return feedback


_l4mp_previous_viewport_check = _check_viewport


def _check_viewport():
    try:
        if _resize_active and _battles and _viewport() is not None:
            for controller, tracker in list(_battles.items()):
                if _is_high_caliber:
                    pending = _cfg.get('enabled') and tracker.threshold <= 0
                else:
                    pending = _cfg.get('battle') and tracker.last_display is None
                if pending:
                    _l4mp_update_hud(controller, tracker)
    except Exception:
        log.exception('Could not initialize battle HUD')
    finally:
        _l4mp_previous_viewport_check()


_l4mp_previous_init = init


def init():
    _l4mp_previous_init()
    try:
        from gui.battle_control.controllers.personal_efficiency_ctrl import PersonalEfficiencyController
        _wrap(PersonalEfficiencyController, '_onPlayerSummaryFeedbackReceived', _l4mp_summary_feedback)
    except (ImportError, AttributeError):
        log.exception('Could not attach battle summary feedback for HUD')


# --- Font selection ---
_original_load_config = _loadCfg


def _loadCfg():
    _original_load_config()
    if _cfg.get('font', '').lower() == 'default_large.font':
        _cfg['font'] = 'system_large.font'
    if 'fonts' in _cfg:
        candidates = []
        for font in _cfg['fonts']:
            if font.lower() == 'default_large.font':
                font = 'system_large.font'
            if font not in candidates:
                candidates.append(font)
        _cfg['fonts'] = candidates
