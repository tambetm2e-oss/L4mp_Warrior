# -*- coding: utf-8 -*-
# L4mp High Caliber 0.1.5 - own implementation.
# Shows how much damage the player has dealt against the threshold "percent % of the enemy team's total HP"
# (default 20 %). When the threshold is passed a gold star appears and stays until the battle ends.
# Data: the game's own personal efficiency feed (damage dealt) and the arena vehicle list (enemy max HP).
# No swf changes. Every hook is wrapped: a failure here must never break the game.
from __future__ import division
import os, json, math, logging

log = logging.getLogger('L4mp.HighCaliber')
DIR = os.path.join('mods', 'configs', 'l4mp')
CFG = os.path.join(DIR, 'high_caliber.json')
STAR = 'gui/maps/icons/l4mp/high_caliber_star.png'

_cfg = {
    'enabled': True,
    'percent': 20.0,          # threshold = percent % of the enemy team's total HP at the start of the battle
    'x': 290.0, 'y': 9.0,     # pixels at 1080p height; x is measured from the screen centre (anchor 'center') = right of the enemy HP bar
    'anchor': 'center',       # 'center' or 'left'
    'outline_px': 1.0,        # dark outline thickness in real pixels (0 = off)
    'star_size': 22.0,        # star edge in pixels at 1080p height
    'all_modes': False,       # False: random + training battles only
    'colour': [238, 244, 250, 255],
    'gold': [255, 205, 60, 255],
    'bold': True, 'bold_px': 1.0,
    'letter_spacing': 1.5,    # extra gap between letters in pixels at 1080p height (0 = font default)
    'font': 'verdana_medium.font', 'font_boost': 1.7,   # same clean sans font as the Ratings text; '' = pick by size
    'fonts': ['system_large.font', 'system_medium.font', 'system_small.font',
              'verdana_medium.font', 'default_medium.font', 'default_small.font', 'default_smaller.font'],
}
_battles = {}
_originals = {}
_state = {'font': None, 'font_h': None}


def _loadCfg():
    try:
        with open(CFG, 'rb') as f:
            d = json.loads(f.read().decode('utf-8'))
        for k in ('enabled', 'all_modes', 'bold'):
            if k in d:
                _cfg[k] = bool(d[k])
        if 'percent' in d:
            _cfg['percent'] = max(1.0, min(100.0, float(d['percent'])))
        for k in ('x', 'y', 'star_size', 'bold_px', 'font_boost', 'outline_px', 'letter_spacing'):
            if k in d:
                _cfg[k] = float(d[k])
        for k in ('colour', 'gold'):
            c = d.get(k)
            if isinstance(c, list) and len(c) == 4:
                _cfg[k] = [int(v) for v in c]
        if str(d.get('anchor', '')).lower() in ('center', 'left'):
            _cfg['anchor'] = str(d['anchor']).lower()
        if d.get('font'):
            _cfg['font'] = str(d['font'])
    except Exception:
        pass


def _scale_and_size():
    import GUI
    width, height = GUI.screenResolution()[:2]
    if width <= 0 or height <= 0:
        return None
    return width, height, max(0.75, height / 1080.0)


def _ax():
    sz = _scale_and_size()
    if sz and _cfg['anchor'] == 'center':
        return sz[0] / sz[2] / 1.0 + _cfg['x']
    return _cfg['x']


def _layers():
    # Later layers are drawn on top: the dark outline copies come first, the colour layers last.
    o = max(0.0, _cfg['outline_px'])
    lay = []
    if o > 0:
        lay += [(-o, 0.0, 1), (o, 0.0, 1), (0.0, -o, 1), (0.0, o, 1), (-o, -o, 1), (o, o, 1), (-o, o, 1), (o, -o, 1)]
    if _cfg['bold']:
        lay.append((2.0 * _cfg['bold_px'], 0.0, 0))
    lay.append((0.0, 0.0, 0))
    return lay


def _place(item, x_px, y_px):
    sz = _scale_and_size()
    if sz is None:
        return
    width, height, scale = sz
    item.position = (-1.0 + 2.0 * x_px * scale / width, 1.0 - 2.0 * y_px * scale / height, 0.1)


def _pick_font():
    if _cfg['font']:
        return _cfg['font']
    import GUI
    size = _scale_and_size()
    height = size[1] if size else 1440.0
    if _state['font'] and _state['font_h'] == height:
        return _state['font']
    probe = 'High Caliber 1234 / 5678'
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
    else:
        ref = widths.get('system_small.font') or min(widths.values())
        target = _cfg['font_boost'] * ref * (height / 1440.0)
        chosen = min(widths, key=lambda n: abs(math.log(widths[n] / target)))
    log.info('Font %s (height=%d)', chosen, height)
    _state['font'], _state['font_h'] = chosen, height
    return chosen


def _drop(item):
    try:
        import GUI
        if item is not None:
            GUI.delRoot(item)
    except Exception:
        pass


def enemy_hp(arena, my_team):
    """Sum of the maximum HP of all enemy vehicles; returns (hp, count)."""
    total, count = 0.0, 0
    for vid, info in dict(getattr(arena, 'vehicles', None) or {}).items():
        try:
            if info.get('team') == my_team or my_team is None:
                continue
            hp = getattr(info.get('vehicleType'), 'maxHealth', None)
            if hp:
                total += float(hp)
                count += 1
        except Exception:
            continue
    return total, count


def threshold_for(hp_total, percent):
    return int(math.ceil(hp_total * percent / 100.0))


class Tracker(object):
    def __init__(self, events, totals, modes):
        self.events, self.totals, self.modes = events, totals, modes
        self.hp_total = 0.0
        self.enemies = 0
        self.threshold = 0
        self.damage = 0
        self.reached = False
        self.text = [None] * 11
        self.star = None
        self.last_text = None
        self.locked = False

    def _arena(self):
        import BigWorld
        avatar = BigWorld.player()
        arena = getattr(avatar, 'arena', None)
        if arena is None:
            return None, None
        if not _cfg['all_modes'] and getattr(arena, 'bonusType', None) not in self.modes:
            return None, None
        return avatar, arena

    def update(self, controller):
        avatar, arena = self._arena()
        if arena is None:
            return
        self.damage = int(controller.getTotalEfficiency(self.totals.DAMAGE) or 0)
        if not self.locked:
            hp, count = enemy_hp(arena, getattr(avatar, 'team', None))
            if count and (count != self.enemies or hp != self.hp_total):
                self.hp_total, self.enemies = hp, count
                self.threshold = threshold_for(hp, _cfg['percent'])
                log.info('Enemy team: %d vehicles, %d HP -> threshold %d (%.0f%%)',
                         count, hp, self.threshold, _cfg['percent'])
            if self.damage > 0 and self.threshold:
                self.locked = True   # the threshold is fixed from the first damage on
        if self.threshold and not self.reached and self.damage >= self.threshold:
            self.reached = True
            log.info('High caliber reached: damage=%d threshold=%d', self.damage, self.threshold)
        self.display()

    def _make_text(self):
        import GUI
        t = GUI.Text('')
        t.font = _pick_font()
        t.horizontalAnchor = GUI.Simple.eHAnchor.LEFT
        t.verticalAnchor = GUI.Simple.eVAnchor.TOP
        GUI.addRoot(t)
        return t

    def _make_star(self):
        import GUI
        s = GUI.Simple(STAR)
        s.materialFX = GUI.Simple.eMaterialFX.BLEND
        s.widthMode = GUI.Simple.eSizeMode.PIXEL
        s.heightMode = GUI.Simple.eSizeMode.PIXEL
        s.horizontalAnchor = GUI.Simple.eHAnchor.LEFT
        s.verticalAnchor = GUI.Simple.eVAnchor.TOP
        GUI.addRoot(s)
        return s

    def display(self):
        if not _cfg['enabled'] or not self.threshold:
            return
        sz = _scale_and_size()
        if sz is None:
            return
        width, height, scale = sz
        label = 'High Caliber %d / %d' % (min(self.damage, 10 ** 7), self.threshold)
        colour = tuple(_cfg['gold'] if self.reached else _cfg['colour'])
        font = _pick_font()
        lay = _layers()
        main = None
        # letter by letter, so that the gap between the letters can be set (GUI.Text has no letter spacing)
        gap = float(_cfg['letter_spacing'])
        xs = []
        total_w = 0.0
        probe = None
        for j in range(len(lay)):
            if self.text[j] is None:
                self.text[j] = []
            chars = self.text[j]
            while len(chars) < len(label):
                chars.append(self._make_text())
            while len(chars) > len(label):
                _drop(chars.pop())
        # character widths measured with the first layer
        first = self.text[len(lay) - 1]
        if first:
            first[0].font = font
        x_cur = 0.0
        for i, ch in enumerate(label):
            try:
                first[i].font = font
                w = float(first[i].stringDimensions(ch if ch != ' ' else '0')[0]) / scale
                if ch == ' ':
                    w *= 0.55
            except Exception:
                w = 12.0
            xs.append(x_cur)
            x_cur += w + gap
        total_w = max(0.0, x_cur - gap)
        for j, (dx, dy, shadow) in enumerate(lay):
            c = (0, 0, 0, 230) if shadow else colour
            for i, ch in enumerate(label):
                t = self.text[j][i]
                if t.font != font:
                    t.font = font
                _place(t, _ax() + xs[i], _cfg['y'])
                p = t.position
                t.position = (p[0] + 2.0 * dx / width, p[1] - 2.0 * dy / height, p[2])
                if t.text != ch:
                    t.text = ch
                if tuple(t.colour) != c:
                    t.colour = c
        for j in range(len(lay), len(self.text)):
            if self.text[j] is not None:
                for t in self.text[j]:
                    _drop(t)
                self.text[j] = None
        if self.reached:
            if self.star is None:
                self.star = self._make_star()
            side = _cfg['star_size'] * scale
            self.star.size = (side, side)
            _place(self.star, _ax() + total_w + 8.0, _cfg['y'] - 4.0)

    def close(self):
        for i, chars in enumerate(self.text):
            for t in (chars or []):
                _drop(t)
            self.text[i] = None
        _drop(self.star)
        self.star = None


def _wrap(cls, name, make):
    key = (cls, name)
    original = getattr(cls, name)
    _originals[key] = original
    setattr(cls, name, make(original))


def init():
    _loadCfg()
    if not _cfg['enabled']:
        log.info('L4mp High Caliber disabled in %s', CFG)
        return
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
                    _battles[self] = Tracker(BATTLE_EVENT_TYPE, PERSONAL_EFFICIENCY_TYPE, modes)
                    log.info('High caliber tracker attached')
                except Exception:
                    log.exception('Could not attach high caliber tracker')
                return result
            return start

        def mk_recv(orig):
            def recv(self, events, *a, **kw):
                result = orig(self, events, *a, **kw)
                try:
                    b = _battles.get(self)
                    if b is not None:
                        b.update(self)
                except Exception:
                    log.exception('Could not update high caliber')
                return result
            return recv

        def mk_stop(orig):
            def stop(self, *a, **kw):
                try:
                    b = _battles.pop(self, None)
                    if b is not None:
                        b.close()
                except Exception:
                    log.exception('Could not remove high caliber')
                return orig(self, *a, **kw)
            return stop

        _wrap(PEC, 'startControl', mk_start)
        _wrap(PEC, '_onPlayerFeedbackReceived', mk_recv)
        _wrap(PEC, 'stopControl', mk_stop)
    except Exception:
        log.exception('High caliber hooks failed')
    log.info('L4mp High Caliber 0.1.5 loaded (percent=%.0f)', _cfg['percent'])


def fini():
    for t in list(_battles.values()):
        try:
            t.close()
        except Exception:
            pass
    _battles.clear()
    for (cls, name), original in list(_originals.items()):
        try:
            setattr(cls, name, original)
        except Exception:
            pass
    _originals.clear()


# --- High Caliber layout and scaling ---
_is_high_caliber = True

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
_right_notice_clearance = 240.0
_team_bar_half_width = 354.0
_second_row_offset = 30.0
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
        left_edges = []
        for row in self.text:
            if not row:
                continue
            left_edges.append(row[0].position[0])
            last = row[-1]
            try:
                glyph_width = float(last.stringDimensions(last.text)[0])
            except (AttributeError, TypeError, ValueError):
                glyph_width = 16.0
            right_edges.append(last.position[0] + max(glyph_width, 0.0) * pixels_to_clip)
        if self.star is not None:
            left_edges.append(self.star.position[0])
            right_edges.append(self.star.position[0] + self.star.size[0] * pixels_to_clip)
        if not right_edges:
            return
        ui_to_clip = _hud_ui_scale * pixels_to_clip
        supported = viewport[0] >= 1360 and viewport[1] >= 768
        clearance = _right_notice_clearance if supported else _clock_clearance
        right = max(right_edges)
        x_shift = max(0.0, right - (1.0 - clearance * ui_to_clip))
        y_shift = 0.0
        # A long status line on a narrow HUD can leave too little room beside
        # the team bars. Keep the whole indicator together on the next row.
        if supported and min(left_edges) - x_shift < _team_bar_half_width * ui_to_clip:
            x_shift = max(0.0, right - (1.0 - _clock_clearance * ui_to_clip))
            y_shift = _second_row_offset * _hud_ui_scale * 2.0 / viewport[1]
        if not (x_shift or y_shift):
            return
        for row in self.text:
            for component in row or ():
                x, y, z = component.position
                component.position = (x - x_shift, y - y_shift, z)
        if self.star is not None:
            x, y, z = self.star.position
            self.star.position = (x - x_shift, y - y_shift, z)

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
                return 'verdana_medium.font'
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
        _cfg['font'] = 'verdana_medium.font'
    if 'fonts' in _cfg:
        candidates = []
        for font in _cfg['fonts']:
            if font.lower() == 'default_large.font':
                font = 'verdana_medium.font'
            if font not in candidates:
                candidates.append(font)
        _cfg['fonts'] = candidates


# --- High Caliber text and achievement star ---
def _display_white_line(self):
    if not _cfg['enabled'] or not self.threshold:
        return
    dimensions = _scale_and_size()
    if dimensions is None:
        return
    scale = dimensions[2]

    if not self.text[0]:
        self.text[0] = [self._make_text()]
    line = self.text[0][0]
    font = _pick_font()
    if line.font != font:
        line.font = font
    label = 'High Caliber %d / %d' % (min(self.damage, 10000000), self.threshold)
    if line.text != label:
        line.text = label
    line.colour = (255, 221, 55, 255) if self.reached else (255, 255, 255, 255)
    left, top = _ax(), _cfg['y']
    _place(line, left, top)

    if self.reached:
        if self.star is None:
            self.star = self._make_star()
        side = _cfg['star_size'] * scale
        self.star.size = (side, side)
        # Preserve Python 2 division in the original star layout.
        from operator import div
        text_width = div(line.stringDimensions(label)[0], scale)
        _place(self.star, left + text_width + 8.0, top - 4.0)


# The existing outer display function still fits the line and star around the HUD.
_base_display = _display_white_line
