# -*- coding: utf-8 -*-
"""L4mp Settings 0.9.5 (test): an L4mp button in the garage footer (like Battle
Hits) that opens an (empty) L4mp settings panel. Own code only."""
import json
import logging
import os
import re
import sys
from weakref import WeakSet

import BigWorld
import GUI

_log = logging.getLogger('L4mp.Settings')

PANEL_SIZE = (640.0, 760.0)
MARKER_DEFAULT = '#C0C0C0'
MARKER_SIZE_DEFAULT = 14
MARKER_SIZE_RANGE = (10, 30)
MOE_DEFAULTS = {'garage': ('#0C131B', 92), 'battle': ('#0C131B', 55)}
MOE_TEXT_DEFAULT = '#EDF2F7'
_HEX = re.compile(r'^#[0-9A-Fa-f]{6}$')

_manager = None

LOGO_ORIGINAL = 'gui/maps/icons/l4mp/garage_logo.png'
LOGO_COLORS = ('original', 'hall', 'sinine', 'turkiis', 'kollane', 'oranz', 'punane', 'roosa', 'lilla')


def _logo_texture(color):
    if color == 'original' or color not in LOGO_COLORS:
        return LOGO_ORIGINAL
    return 'gui/maps/icons/l4mp/l4mp_logo_%s.png' % color


def _config_file():
    base = os.getcwd()
    for root in (base, os.path.dirname(base)):
        folder = os.path.join(root, 'mods', 'configs', 'l4mp')
        if os.path.isdir(folder):
            return os.path.join(folder, 'settings.json')
    return os.path.join(os.path.dirname(base), 'mods', 'configs', 'l4mp', 'settings.json')


def _load_settings():
    try:
        with open(_config_file(), 'rb') as handle:
            data = json.loads(handle.read().decode('utf-8'))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def _save_settings(data):
    path = _config_file()
    folder = os.path.dirname(path)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    tmp = path + '.tmp'
    with open(tmp, 'wb') as handle:
        handle.write(json.dumps(data, indent=2, sort_keys=True).encode('utf-8'))
    if os.path.exists(path):
        os.remove(path)
    os.rename(tmp, path)


def _language_file():
    return os.path.join(os.path.dirname(_config_file()), 'language.json')


def _load_language():
    try:
        with open(_language_file(), 'rb') as handle:
            data = json.loads(handle.read().decode('utf-8'))
        return data.get('lang') if isinstance(data, dict) else None
    except Exception:
        return None


def _save_language(value):
    path = _language_file()
    folder = os.path.dirname(path)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    with open(path, 'wb') as handle:
        handle.write(json.dumps({'lang': value}).encode('utf-8'))


def _make_window_type():
    from frameworks.wulf import ViewModel, ViewSettings, WindowFlags, WindowLayer, PositionAnchor
    from gui.impl.gen import R
    from gui.impl.pub.view_impl import ViewImpl
    from gui.impl.pub.window_impl import WindowImpl

    class Model(ViewModel):
        __slots__ = ('onAction',)

        def __init__(self):
            ViewModel.__init__(self, properties=2, commands=1)

        def _initialize(self):
            ViewModel._initialize(self)
            self._addStringProperty('payload', '{}')
            self._addStringProperty('frame', '{}')
            self.onAction = self._addCommand('onAction')

        def send(self, value):
            with self.transaction():
                self._setString(0, value)
                self._setString(1, '{}')

    class Content(ViewImpl):
        def __init__(self, owner, layout_id, payload):
            self.owner = owner
            self.payload = payload
            self.model = None
            ViewImpl.__init__(self, ViewSettings(layout_id, model=Model()))

        def _onLoading(self, *args, **kwargs):
            ViewImpl._onLoading(self, *args, **kwargs)
            self.model = self.getViewModel()
            self.model.onAction += self.owner.action
            if self.payload:
                self.model.send(self.payload)
            _log.info('Own %s command binding loaded', self.owner.name_tag)

        def _finalize(self):
            self.owner.release()
            if self.model is not None:
                self.model.onAction -= self.owner.action
                self.model = None
            ViewImpl._finalize(self)

    class L4mpWindow(WindowImpl):
        def __init__(self, layout_id, size, name_tag, is_button, payload='', on_action=None, on_closed=None):
            self.content_size = size
            self.name_tag = name_tag
            self.is_button = is_button
            self.on_action = on_action
            self.on_closed = on_closed
            self.client = None
            self.ready = False
            self.ui_ready = False
            self.placed = False
            self.stopping = False
            self.last_res = None
            self.page = Content(self, layout_id, payload)
            options = dict(areaID=R.areas.flattening_window())
            WindowImpl.__init__(self, WindowFlags.WINDOW, layer=WindowLayer.WINDOW,
                                content=self.page, name=name_tag, **options)
            self.onSizeChanged += self.size_changed
            self.onShowingStatusChanged += self.showing_changed

        def show(self, focus=False):
            WindowImpl.show(self, focus=focus)

        def size_changed(self):
            if self.ready and self.ui_ready and not self.stopping:
                self.restore()

        def showing_changed(self, status):
            if getattr(status, 'value', status) == 1:
                self.size_changed()

        def _onReady(self):
            self.ready = True
            _log.info('Own %s native window ready', self.name_tag)
            try:
                self.restore()
            except Exception:
                _log.exception('Own window placement failed; keeping the window visible')
            if self.ui_ready:
                self.show(focus=not self.is_button)

        def move_to(self, x, y):
            return WindowImpl.move(self, int(round(x)), int(round(y)),
                                   xAnchor=int(PositionAnchor.LEFT), yAnchor=int(PositionAnchor.TOP))

        def restore(self):
            if not self.ready or not self.ui_ready or self.stopping:
                return
            width, height = GUI.screenResolution()[:2]
            window_width, window_height = self.size
            if width < 320 or height < 240 or window_width <= 1 or window_height <= 1:
                return
            scale = window_width / float(self.content_size[0])
            target_x = max(8, (width - window_width) / 2.0)
            target_y = max(8, (height - window_height) / 2.0)
            local_x, local_y = self.position
            global_x, global_y = self.globalPosition
            moved = self.move_to(target_x - (global_x - local_x), target_y - (global_y - local_y))
            actual = self.globalPosition
            report = (int(width), int(height), int(round(target_x)), int(round(target_y)),
                      int(round(actual[0])), int(round(actual[1])), bool(moved))
            if report != getattr(self, '_last_report', None):
                self._last_report = report
                _log.info('Own %s placement: client=%sx%s target=%s,%s actual=%s,%s moved=%s',
                          *((self.name_tag,) + report))
            self.last_res = (width, height)
            self.placed = True

        def action(self, args):
            if self.stopping:
                return
            try:
                kind = args.get('action')
                if kind == 'bridgeStatus':
                    _log.info('Own %s frontend %s; client=%sx%s view=%sx%s; %s', self.name_tag,
                              args.get('phase', '?'), args.get('width', '?'), args.get('height', '?'),
                              args.get('viewWidth', '?'), args.get('viewHeight', '?'),
                              args.get('capabilities', ''))
                    return
                if kind == 'uiReady':
                    view_width = float(args.get('viewWidth'))
                    view_height = float(args.get('viewHeight'))
                    if not self.is_button and view_width > 1 and view_height > 1:
                        # adaptive panel: the page reports the size it fitted to the screen
                        self.content_size = (view_width, view_height)
                    if abs(view_width - self.content_size[0]) > 2 or abs(view_height - self.content_size[1]) > 2:
                        _log.warning('Own %s dimensions rejected', self.name_tag)
                        return
                    first = not self.ui_ready
                    self.client = (float(args.get('width')), float(args.get('height')))
                    self.ui_ready = True
                    self.restore()
                    if self.ready and first:
                        self.show(focus=not self.is_button)
                    _log.info('Own %s Gameface surface ready: %sx%s', self.name_tag, view_width, view_height)
                    return
                if kind == 'surfaceUnavailable':
                    _log.warning('Own %s size unavailable; closing it to keep garage usable', self.name_tag)
                    self.destroy()
                    return
                if self.on_action is not None:
                    self.on_action(self, args)
            except Exception:
                _log.exception('Own window command skipped')

        def release(self):
            if self.stopping:
                return
            self.stopping = True
            try:
                self.onSizeChanged -= self.size_changed
                self.onShowingStatusChanged -= self.showing_changed
            except Exception:
                pass
            if self.on_closed is not None:
                self.on_closed(self)

        def destroy(self):
            if self.stopping:
                return
            try:
                self.release()
            finally:
                WindowImpl.destroy(self)

    return L4mpWindow, R


class _MarkerColorHook(object):
    """Adds the chosen colour as 2nd argument of the L4mp marker distance call
    (battleVehicleMarkersApp.swf l4mpSetDistance(text, colour))."""

    def __init__(self, get_color, get_size):
        from gui.Scaleform.daapi.view.battle.shared.markers2d import plugins
        self.cls = plugins.MarkerPlugin
        self.original = self.cls._invokeMarker
        original = self.original

        def invoke(plugin, marker_id, function, *args):
            if function == 'l4mpSetDistance' and len(args) == 1 and args[0]:
                try:
                    args = (args[0], (int(get_size()) << 24) | int(get_color()[1:], 16))
                except Exception:
                    pass
            return original(plugin, marker_id, function, *args)

        self.wrapper = invoke
        self.cls._invokeMarker = invoke
        _log.info('L4mp marker distance colour hook installed')

    def uninstall(self):
        if getattr(self.cls._invokeMarker, 'im_func', None) is self.wrapper:
            self.cls._invokeMarker = self.original.im_func


class _MoeStyleHook(object):
    """Adds the chosen MoE board background (colour + opacity) to the payload that the
    L4mp MoE modules (garage + battle) send to their panel. Stars and the +/- change
    keep their own colours."""

    def __init__(self, get_style):
        import sys as _sys
        module = None
        for name, mod in list(_sys.modules.items()):
            if mod is not None and name.endswith('mod_l4mp_moe') and hasattr(mod, 'MoeModel'):
                module = mod
                break
        if module is None:
            raise ImportError('mod_l4mp_moe not loaded')
        self.module = module
        self.cls = module.MoeModel
        self.original = self.cls.send
        original = self.original

        self.last = {}
        self.logged = {}
        self.rev = 0

        def send(model, payload):
            try:
                if isinstance(payload, dict):
                    self.last[payload.get('mode')] = (model, payload)
                    style = get_style(payload.get('mode'))
                    if style is not None and self.logged.get(payload.get('mode')) != style:
                        self.logged[payload.get('mode')] = style
                        _log.info('L4mp MoE style sent to %s panel: %s', payload.get('mode'), style)
                    if style is not None:
                        payload = dict(payload)
                        payload['style'] = style
                        payload['rev'] = self.rev
            except Exception:
                pass
            return original(model, payload)

        self.wrapper = send
        self.cls.send = send
        _log.info('L4mp MoE style hook installed')

    def refresh(self):
        # Make the garage controller build and send a fresh packet (goes through our wrapper).
        self.rev += 1
        done = False
        try:
            registry = getattr(self.module, '_controllers', None) or []
            items = list(registry.values()) if hasattr(registry, 'values') else list(registry)
            for controller in items:
                if hasattr(controller, 'send'):
                    controller.send()
                    done = True
        except Exception:
            _log.exception('L4mp MoE style refresh via controller failed')
        if done:
            return
        for mode, (model, payload) in list(self.last.items()):
            try:
                self.cls.send(model, dict(payload))
            except Exception:
                _log.exception('L4mp MoE style refresh failed (%s)', mode)

    def uninstall(self):
        if getattr(self.cls.send, 'im_func', None) is self.wrapper:
            self.cls.send = self.original.im_func


class _FooterBinding(object):
    """Adds the L4mp settings button command to the stock garage footer model,
    stacked on whatever model is installed now (e.g. Battle Hits)."""

    def __init__(self, on_open):
        from gui.impl.lobby.page import lobby_footer
        self.on_open = on_open
        self.module = lobby_footer
        self.footer = lobby_footer.LobbyFooter
        self.original_model = lobby_footer.DefaultModel
        self.original_events = self.footer._getEvents
        self.original_finalize = self.footer._finalize
        self.ready = WeakSet()
        base = self.original_model
        stock = base
        for cls in base.__mro__:
            if cls.__module__.endswith('footer.default_model'):
                stock = cls
                break
        extra = 2 if hasattr(base, 'onL4mpHitsReady') else 0
        base_props = 1 + extra
        base_cmds = 1 + extra
        binding = self

        class SettingsFooterModel(base):
            __slots__ = ('onL4mpSettingsReady', 'onL4mpSettingsOpen')

            def __init__(self):
                stock.__init__(self, properties=base_props + 1, commands=base_cmds + 1)

            def _initialize(self):
                base._initialize(self)
                self._addBoolProperty('l4mpSettingsVisible', False)
                self.onL4mpSettingsReady = self._addCommand('onL4mpSettingsReady')
                self.onL4mpSettingsOpen = self._addCommand('onL4mpSettingsOpen')

            def set_settings_visible(self, visible):
                self._setBool(base_props, visible)

        def get_events(view):
            events = binding.original_events(view)
            model = view.viewModel
            if not isinstance(model, SettingsFooterModel):
                return events
            return events + (
                (model.onL4mpSettingsReady, lambda: binding.mounted(view)),
                (model.onL4mpSettingsOpen, lambda: binding.on_open()),
            )

        def finalize(view):
            binding.ready.discard(view)
            return binding.original_finalize(view)

        self.model = SettingsFooterModel
        self.events = get_events
        self.finalize = finalize
        lobby_footer.DefaultModel = SettingsFooterModel
        self.footer._getEvents = get_events
        self.footer._finalize = finalize
        _log.info('L4mp Settings footer model installed (base props=%s, cmds=%s)', base_props, base_cmds)

    def mounted(self, view):
        self.ready.add(view)
        _log.info('L4mp Settings button mounted in the garage footer')

    def set_visible(self, visible):
        for view in list(self.ready):
            try:
                view.viewModel.set_settings_visible(visible)
            except Exception:
                _log.exception('L4mp Settings footer update failed')

    def uninstall(self):
        self.set_visible(False)
        self.ready.clear()
        if self.module.DefaultModel is self.model:
            self.module.DefaultModel = self.original_model
        if getattr(self.footer._getEvents, 'im_func', None) is self.events:
            self.footer._getEvents = self.original_events.im_func
        if getattr(self.footer._finalize, 'im_func', None) is self.finalize:
            self.footer._finalize = self.original_finalize.im_func


class _Manager(object):
    def __init__(self):
        self.alive = True
        self.timer = None
        self.window_type = None
        self.R = None
        self.panel = None
        self.footer = None
        self.machine_getter = None
        self.loader = None
        self.logged_garage = None
        self.settings = _load_settings()
        self.logo_mod = None
        self.marker_hook = None
        self.moe_hook = None
        self.logo_missing_logged = False

    # --- game state -------------------------------------------------------
    def in_garage(self):
        if self.loader is None:
            from helpers import dependency
            from skeletons.gui.app_loader import IAppLoader
            self.loader = dependency.instance(IAppLoader)
        from skeletons.gui.app_loader import GuiGlobalSpaceID
        if self.loader.getSpaceID() != GuiGlobalSpaceID.LOBBY:
            return False
        if self.machine_getter is None:
            from gui.Scaleform.lobby_entry import getLobbyStateMachine
            self.machine_getter = getLobbyStateMachine
        machine = self.machine_getter()
        state = machine.visibleState if machine is not None else None
        if state is None:
            return False
        key = str(state.getStateID()).lower()
        return key == 'hangar' or key.endswith('/hangar/{root}')

    # --- loop -------------------------------------------------------------
    def start(self):
        # Wait until every other mod has finished init(), so the footer model
        # is stacked on top of theirs (Battle Hits) in a known order.
        BigWorld.callback(2.0, self.install)

    def install(self):
        if not self.alive:
            return
        try:
            self.footer = _FooterBinding(self.open_or_close_panel)
        except Exception:
            _log.exception('L4mp Settings footer unavailable; game unaffected')
            return
        try:
            self.marker_hook = _MarkerColorHook(self.marker_color, self.marker_size)
        except Exception:
            _log.exception('L4mp marker colour hook unavailable; default colour stays')
        try:
            self.moe_hook = _MoeStyleHook(self.moe_style)
        except Exception:
            _log.exception('L4mp MoE style hook unavailable; MoE panels keep default look')
        self.schedule(0.5)

    def schedule(self, delay):
        if self.alive:
            self.timer = BigWorld.callback(delay, self.tick)

    def tick(self):
        self.timer = None
        if not self.alive:
            return
        try:
            self.sync()
        except Exception:
            _log.exception('L4mp Settings sync failed')
        self.schedule(0.5)

    def sync(self):
        garage = self.in_garage()
        if garage != self.logged_garage:
            self.logged_garage = garage
            _log.info('Garage visible: %s', garage)
        if self.footer is not None:
            self.footer.set_visible(garage)
        if not garage:
            self.close_panel()
        else:
            self.apply_logo()

    # --- logo colour ------------------------------------------------------
    def logo_color(self):
        color = self.settings.get('logo_color', 'original')
        return color if color in LOGO_COLORS else 'original'

    def apply_logo(self):
        if self.logo_mod is None:
            for name, module in list(sys.modules.items()):
                if module is not None and name.endswith('mod_l4mp_logo'):
                    self.logo_mod = module
                    break
        if self.logo_mod is None:
            if not self.logo_missing_logged:
                self.logo_missing_logged = True
                _log.info('Garage logo module not found; logo colour not applied')
            return
        # The logo module asks for the chosen texture whenever it creates/shows the image,
        # so the saved colour is there from the first frame (no flash of the original colour).
        try:
            self.logo_mod.texture_provider = lambda: _logo_texture(self.logo_color())
        except Exception:
            pass
        image = getattr(self.logo_mod, '_window', None)
        if image is None:
            return
        texture = _logo_texture(self.logo_color())
        if getattr(image, 'textureName', None) != texture:
            image.textureName = texture
            _log.info('Garage logo colour: %s', self.logo_color())

    def marker_color(self):
        value = self.settings.get('marker_color', MARKER_DEFAULT)
        return value.upper() if isinstance(value, basestring) and _HEX.match(value) else MARKER_DEFAULT

    # One Save for every section: handlers only validate and set values,
    # the settings file is written once. New modules add a line to SAVERS.
    def save_all(self, window, raw):
        ok = False
        try:
            changes = json.loads(raw)
            for key, data in changes.items():
                handler = self.SAVERS.get(key)
                if handler is not None and isinstance(data, dict):
                    handler(self, data)
            _save_settings(self.settings)
            check = _load_settings()
            ok = all(check.get(k) == v for k, v in self.settings.items())
            if not ok:
                raise IOError('settings.json read-back does not match')
            _log.info('Settings saved (%s) file=%s', ', '.join(sorted(changes)), _config_file())
        except Exception:
            _log.exception('L4mp Settings could not save settings.json')
        if ok:
            self.apply_logo()
            if self.moe_hook is not None:
                self.moe_hook.refresh()
                # The garage view may not take updates while the settings window is open:
                # send again once it has closed.
                BigWorld.callback(1.3, self.moe_hook.refresh)
                BigWorld.callback(2.6, self.moe_hook.refresh)
        try:
            model = window.page.model if window is not None else None
            if model is not None:
                model.send(json.dumps(dict(self.panel_data(), saved=ok)))
        except Exception:
            _log.exception('L4mp Settings could not confirm save')

    def _save_logo(self, data):
        color = str(data.get('id'))
        if color in LOGO_COLORS:
            self.settings['logo_color'] = color

    def _save_marker(self, data):
        value = str(data.get('hex'))
        if _HEX.match(value):
            self.settings['marker_color'] = value.upper()
        self.settings['marker_size'] = max(MARKER_SIZE_RANGE[0],
                                           min(MARKER_SIZE_RANGE[1], int(data.get('size'))))


    def panel_data(self):
        g = self.moe_values('garage')
        b = self.moe_values('battle')
        return {'reticle': (self.settings.get('reticle_color') if self.reticle_tint() and _HEX.match(str(self.settings.get('reticle_color'))) else 'original'), 'reticleThick': self.reticle_thick(), 'reticleStyle': self.reticle_style(), 'logo': self.logo_color(), 'marker': self.marker_color(), 'markerSize': self.marker_size(),
                'moeGarage': {'bg': g[0], 'alpha': g[1], 'text': self.moe_text('garage')},
                'moeBattle': {'bg': b[0], 'alpha': b[1], 'text': self.moe_text('battle')},
                'lang': self.language(), 'have': self.installed()}

    # --- panel language and installed modules ------------------------------
    LANGS = ('et', 'en', 'de', 'pl', 'ru')

    def language(self):
        # language.json (written by the installer or by the language buttons in the panel) wins; otherwise the game's language
        value = _load_language()
        if value in self.LANGS:
            return value
        try:
            from helpers import getClientLanguage
            code = str(getClientLanguage() or '').lower()[:2]
        except Exception:
            code = ''
        return code if code in self.LANGS else 'en'

    def set_language(self, value):
        if value not in self.LANGS:
            return
        try:
            _save_language(value)
        except Exception:
            _log.exception('L4mp Settings could not save language')
            return
        _log.info('Settings language: %s', value)

    @staticmethod
    def _loaded(suffix):
        for name, module in list(sys.modules.items()):
            if module is not None and name.endswith(suffix):
                return True
        return False

    def installed(self):
        # which L4mp modules this window can change; sections of missing modules are hidden
        return {'logo': self._loaded('mod_l4mp_logo'),
                'marker': self._loaded('mod_l4mp_overhead_distance'),
                'moeGarage': self._loaded('mod_l4mp_moe'),
                'moeBattle': self._loaded('mod_l4mp_moe_battle'),
                'reticle': self._loaded('mod_l4mp_ring')}

    RETICLE_THICK_DEFAULT = 0

    def reticle_thick(self):
        # not chosen yet -> 0 = the game's own ring, completely untouched (reticle tint is OFF by default)
        value = self.settings.get('reticle_thick')
        if isinstance(value, int) and not isinstance(value, bool):
            return max(0, min(59, value))
        return self.RETICLE_THICK_DEFAULT

    def reticle_style(self):
        # 1..4 = own ring style (I-IV); not chosen yet -> 4
        value = self.settings.get('reticle_style')
        if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 4:
            return value
        return 4

    def reticle_tint(self):
        # '#RRGGBB' (colour only) or '#RRGGBBNN' (colour + thickness NN = 1..59 percent); None = untouched
        value = self.settings.get('reticle_color')
        colour = value.upper() if isinstance(value, basestring) and _HEX.match(value) else None
        thick = self.reticle_thick()
        if colour is None and thick > 0:
            colour = '#6EF53C'
        if colour is not None and thick > 0:
            colour += '%02d' % thick
        return colour

    def _save_reticle(self, data):
        # only the separate L4mp Ring module may change the ring; without it the game's own reticle is never touched
        if not self._loaded('mod_l4mp_ring'):
            return
        value = str(data.get('hex'))
        if _HEX.match(value):
            self.settings['reticle_color'] = value.upper()
        else:
            self.settings.pop('reticle_color', None)
        try:
            thick = max(0, min(59, int(data.get('thick', 0))))
        except (TypeError, ValueError):
            thick = 0
        self.settings['reticle_thick'] = thick
        try:
            style = int(data.get('style', 4))
        except (TypeError, ValueError):
            style = 4
        self.settings['reticle_style'] = max(1, min(4, style))

    def moe_values(self, mode):
        bg, alpha = MOE_DEFAULTS[mode]
        data = self.settings.get('moe_' + mode)
        if isinstance(data, dict):
            value = data.get('bg')
            if isinstance(value, basestring) and _HEX.match(value):
                bg = value.upper()
            try:
                alpha = max(0, min(100, int(data.get('alpha'))))
            except Exception:
                pass
        return bg, alpha

    def moe_style(self, mode):
        if mode not in MOE_DEFAULTS:
            return None
        if ('moe_' + mode) not in self.settings:
            return None  # untouched: panel keeps its original look
        bg, alpha = self.moe_values(mode)
        return {'bg': bg, 'alpha': alpha, 'text': self.moe_text(mode)}

    def moe_text(self, mode):
        data = self.settings.get('moe_' + mode)
        value = data.get('text') if isinstance(data, dict) else None
        return value.upper() if isinstance(value, basestring) and _HEX.match(value) else MOE_TEXT_DEFAULT

    def _save_moe_garage(self, data):
        self._save_moe('garage', data)

    def _save_moe_battle(self, data):
        self._save_moe('battle', data)

    def _save_moe(self, mode, data):
        bg = MOE_DEFAULTS[mode][0]  # background colour is fixed, only opacity is changeable
        text = str(data.get('text'))
        if not _HEX.match(text):
            text = MOE_TEXT_DEFAULT
        self.settings['moe_' + mode] = {'bg': bg.upper(), 'alpha': max(0, min(100, int(data.get('alpha')))),
                                        'text': text.upper()}

    def _save_lang(self, data):
        value = data.get('lang')
        if value in self.LANGS:
            _save_language(value)
            _log.info('Settings language: %s', value)

    SAVERS = {'lang': _save_lang, 'logo': _save_logo, 'marker': _save_marker,
              'moe_garage': _save_moe_garage, 'moe_battle': _save_moe_battle,
              'reticle': _save_reticle}

    def marker_size(self):
        try:
            value = int(self.settings.get('marker_size', MARKER_SIZE_DEFAULT))
        except Exception:
            value = MARKER_SIZE_DEFAULT
        return max(MARKER_SIZE_RANGE[0], min(MARKER_SIZE_RANGE[1], value))

    def set_marker_size(self, value):
        try:
            value = int(value)
        except Exception:
            return
        self.settings['marker_size'] = max(MARKER_SIZE_RANGE[0], min(MARKER_SIZE_RANGE[1], value))
        try:
            _save_settings(self.settings)
        except Exception:
            _log.exception('L4mp Settings could not save settings.json')
        _log.info('Marker distance size: %s', self.marker_size())

    def set_marker_color(self, value):
        if not _HEX.match(value):
            return
        self.settings['marker_color'] = value.upper()
        try:
            _save_settings(self.settings)
        except Exception:
            _log.exception('L4mp Settings could not save settings.json')
        _log.info('Marker distance colour: %s', self.marker_color())

    def set_logo_color(self, color):
        if color not in LOGO_COLORS:
            return
        self.settings['logo_color'] = color
        try:
            _save_settings(self.settings)
        except Exception:
            _log.exception('L4mp Settings could not save settings.json')
        self.apply_logo()

    # --- panel ------------------------------------------------------------
    def types(self):
        if self.window_type is None:
            self.window_type, self.R = _make_window_type()
        return self.window_type, self.R

    def open_or_close_panel(self):
        _log.info('L4mp Settings button clicked')
        if self.panel is None:
            self.open_panel()
        else:
            self.close_panel()

    def open_panel(self):
        window_type, R = self.types()
        layout_id = R.mods.l4mp.settings.views.SettingsPanel()
        if layout_id <= 0:
            raise ValueError('Own native layout unavailable (panel)')
        payload = json.dumps(self.panel_data())
        self.panel = window_type(layout_id, PANEL_SIZE, 'L4mpSettingsPanel', False, payload=payload,
                                 on_action=self.panel_action, on_closed=self.panel_closed)
        self.panel.load()
        self.hide_logo(True)
        _log.info('L4mp Settings panel opened')

    def hide_logo(self, hidden):
        # the garage L4mp logo is drawn above windows: hide it while this window is open
        try:
            for name, module in list(sys.modules.items()):
                if module is not None and name.endswith('mod_l4mp_logo'):
                    hook = getattr(module, 'set_hits_visible', None)
                    if hook is not None:
                        hook(hidden)
        except Exception:
            _log.exception('L4mp Settings could not toggle the garage logo')

    def panel_action(self, window, args):
        kind = args.get('action')
        if kind == 'close':
            self.close_panel()
        elif kind == 'save':
            self.save_all(window, args.get('changes'))

    def panel_closed(self, window):
        if self.panel is window:
            self.panel = None
            self.hide_logo(False)

    def close_panel(self):
        window, self.panel = self.panel, None
        if window is not None:
            self.hide_logo(False)
            try:
                window.destroy()
            except Exception:
                _log.exception('L4mp Settings panel close failed')

    def stop(self):
        self.alive = False
        if self.timer is not None:
            try:
                BigWorld.cancelCallback(self.timer)
            except Exception:
                pass
            self.timer = None
        self.close_panel()
        if self.moe_hook is not None:
            self.moe_hook.uninstall()
            self.moe_hook = None
        if self.marker_hook is not None:
            self.marker_hook.uninstall()
            self.marker_hook = None
        if self.footer is not None:
            try:
                self.footer.uninstall()
            except Exception:
                _log.exception('L4mp Settings footer uninstall failed')
            self.footer = None


def init():
    global _manager
    if _manager is not None:
        return
    try:
        _manager = _Manager()
        _manager.start()
        _log.info('L4mp Settings 0.9.5 started')
    except Exception:
        _manager = None
        _log.exception('L4mp Settings startup disabled; game unaffected')


def fini():
    global _manager
    manager, _manager = _manager, None
    if manager is not None:
        manager.stop()
