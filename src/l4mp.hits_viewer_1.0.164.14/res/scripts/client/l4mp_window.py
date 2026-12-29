# -*- coding: utf-8 -*-
"""Small reusable L4mp Gameface window host, using only the game's WULF API."""
import json
import logging
from l4mp_hits_view_data import finite, read_layout, write_layout

_log = logging.getLogger('L4mp.Window')


def make_window_type(engine):
    import GUI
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
        def sendProjection(self, value):
            with self.transaction():
                self._setString(1, value)

    class Content(ViewImpl):
        def __init__(self, owner, layout_id):
            self.owner = owner
            self.model = None
            ViewImpl.__init__(self, ViewSettings(layout_id, model=Model()))
        def _onLoading(self, *args, **kwargs):
            ViewImpl._onLoading(self, *args, **kwargs)
            self.model = self.getViewModel()
            self.model.onAction += self.owner.action
            _log.info('Own %s command binding loaded', 'launcher' if self.owner.launcher else 'hit')
            try:
                if self.owner.controller_factory is not None:
                    self.owner.controller = self.owner.controller_factory(self.model)
            except Exception:
                self.model.send(json.dumps(dict(status='Hit data unavailable. Close this window and retry.')))
                _log.exception('Window data controller unavailable')
        def _finalize(self):
            self.owner.release()
            if self.model is not None:
                self.model.onAction -= self.owner.action
                self.model = None
            ViewImpl._finalize(self)

    class L4mpWindow(WindowImpl):
        def __init__(self, layout_id, size, launcher=False, controller_factory=None,
                     on_action=None, on_closed=None, layout_path=None, fullscreen=False):
            self.content_size, self.launcher = size, launcher
            self.fullscreen = fullscreen
            self.controller_factory, self.on_action = controller_factory, on_action
            self.on_closed, self.layout_path = on_closed, layout_path
            self.controller = None
            self.saved = read_layout(layout_path) if layout_path else None
            self.client = None
            self.ready = self.ui_ready = self.placed = False
            self.stopping = self.dragging = self.dirty = False
            # No Unbound decorator. Header, controls and background ALL live in
            # this single Gameface content surface; mixed implementations crash.
            # TOP_SUB_VIEW is a lobby page layer: in the actual0.4.3 run it
            # forced the launcher to full garage size, intercepting all clicks.
            # Avoid taking over page state (including native header styling).
            # A small utility window uses WINDOW, just like our working viewer.
            # specific() is used for pointer-anchored tooltips. The actual0.4.4
            # button followed that area near the account name, then off-screen.
            # Use the regular native floating-window area (also used by the
            # game's Pet Event window), with measured absolute coordinates.
            options = dict(areaID=R.areas.flattening_window()) if launcher or fullscreen else {}
            WindowImpl.__init__(self, WindowFlags.WINDOW,
                layer=WindowLayer.WINDOW,
                content=Content(self, layout_id),
                name='L4mpHitsLauncher' if launcher else 'L4mpHitsWindow', **options)
            self.onPositionChanged += self.position_changed
            self.onSizeChanged += self.size_changed
            self.onShowingStatusChanged += self.showing_changed

        def show(self, focus=True):
            WindowImpl.show(self, focus=focus)
            # Native window placement may run during show(). Position AFTER
            # show as the native EventViewWindow does, not just before it.
            if (self.launcher or self.fullscreen) and self.ready and self.ui_ready and not self.stopping:
                self.restore()

        def relayout(self):
            if (self.launcher or self.fullscreen) and self.ready and self.ui_ready and not self.stopping:
                self.restore()
                self.show(focus=False)

        def size_changed(self, *args):
            if (self.launcher or self.fullscreen) and self.ready and self.ui_ready and not self.stopping:
                self.restore()

        def showing_changed(self, status):
            if getattr(status, 'value', status) == 1:
                self.size_changed()

        def _onReady(self):
            self.ready = True
            _log.info('Own %s native window ready', 'launcher' if self.launcher else 'hit')
            try:
                self.restore()
            except Exception:
                # Optional placement must never prevent show() after readiness.
                _log.exception('Own window placement failed; keeping the window visible')
            # Never expose an oversized input surface while waiting for JS.
            # Native resize failure must leave the normal garage usable.
            if self.ui_ready:
                self.show(focus=not self.launcher)
            self.activate()

        def move(self, x, y, xAnchor=PositionAnchor.LEFT, yAnchor=PositionAnchor.TOP):
            # The actual _wulf.movePyWindow binding accepts integers only.
            # Float coordinates failed before show() in0.4.2.
            return WindowImpl.move(self, int(round(x)), int(round(y)),
                xAnchor=int(xAnchor), yAnchor=int(yAnchor))

        def activate(self):
            if self.ready and self.ui_ready and self.controller is not None and not self.stopping:
                self.controller.start()

        def bounded(self, x, y):
            width, height = self.client
            return (max(8., min(x, max(8., width-self.content_size[0]-8.))),
                    max(8., min(y, max(8., height-self.content_size[1]-8.))))

        def restore(self):
            if self.fullscreen:
                if self.ready and self.ui_ready and not self.stopping:
                    local_x,local_y = self.position
                    global_x,global_y = self.globalPosition
                    self.move(-(global_x-local_x),-(global_y-local_y))
                    self.placed = True
                return
            if self.ready and self.launcher and not self.stopping:
                # WULF Window positions/sizes and GUI.screenResolution are
                # pixels; JS rem values can be stale after a display switch.
                width, height = GUI.screenResolution()[:2]
                window_width, window_height = self.size
                if width < 320 or height < 240 or window_width <= 1 or window_height <= 1:
                    return
                scale = window_width / float(self.content_size[0])
                target_x = max(8, width-window_width-280*scale)
                target_y = max(8, height-window_height-8*scale)
                local_x, local_y = self.position
                global_x, global_y = self.globalPosition
                # Convert desired client position into this area's coordinates.
                x, y = target_x-(global_x-local_x), target_y-(global_y-local_y)
                moved = self.move(x, y)
                actual = self.globalPosition
                report = (int(width), int(height), int(round(target_x)), int(round(target_y)),
                          int(round(actual[0])), int(round(actual[1])), bool(moved))
                if report != getattr(self, '_last_placement', None):
                    self._last_placement = report
                    _log.info('Own launcher placement: client=%sx%s target=%s,%s actual=%s,%s moved=%s', *report)
                self.placed = True
                return
            if self.ready and not self.client and not self.placed and not self.stopping:
                self.center()
                return
            if self.ready and self.client and not self.stopping:
                width, height = self.client
                if self.launcher:
                    x, y = width-450., height-self.content_size[1]-8.
                elif not self.placed:
                    x, y = self.saved.position[0]*width, self.saved.position[1]*height
                else:
                    x, y = self.saved.position[0]*width, self.saved.position[1]*height
                self.move(*self.bounded(x, y))
                self.placed = True

        def action(self, args):
            if self.stopping:
                return
            try:
                action = args.get('action')
                if action == 'bridgeStatus':
                    _log.info('Own %s frontend %s; client=%sx%s view=%sx%s; %s',
                        'launcher' if self.launcher else 'hit', args.get('phase', '?'),
                        args.get('width', '?'), args.get('height', '?'),
                        args.get('viewWidth', '?'), args.get('viewHeight', '?'),
                        args.get('capabilities', ''))
                elif action == 'uiReady':
                    width, height = finite(float(args.get('width'))), finite(float(args.get('height')))
                    view_width = finite(float(args.get('viewWidth')))
                    view_height = finite(float(args.get('viewHeight')))
                    if (width is None or height is None or width < 800 or height < 600 or
                            view_width is None or view_height is None or
                            abs(view_width-(width if self.fullscreen else self.content_size[0])) > 2 or
                            abs(view_height-(height if self.fullscreen else self.content_size[1])) > 2):
                        _log.warning('Own window dimensions rejected; hit markers not started')
                        return
                    first_ready = not self.ui_ready
                    self.client = (width, height)
                    self.ui_ready = True
                    self.restore()
                    if self.ready and first_ready:
                        self.show(focus=not self.launcher)
                    self.activate()
                    if self.fullscreen and self.controller is not None:
                        self.controller.action(dict(action='viewportChanged'))
                    _log.info('Own %s Gameface surface ready: %sx%s',
                        'launcher' if self.launcher else 'hit window', view_width, view_height)
                elif action == 'surfaceUnavailable':
                    _log.warning('Own %s size unavailable; closing input surface to keep garage usable',
                        'launcher' if self.launcher else 'hit window')
                    self.destroy()
                elif action == 'close' and not self.launcher:
                    self.destroy()
                elif action == 'dragBegin' and not self.launcher and not self.fullscreen and self.placed:
                    self.dragging = True
                elif action == 'move' and self.dragging and self.client:
                    x, y = finite(float(args.get('x'))), finite(float(args.get('y')))
                    if x is not None and y is not None:
                        x, y = self.bounded(x, y)
                        self.move(x, y)
                        # Native position events may follow the mouse-up command.
                        self.position_changed(0, x, y)
                elif action == 'dragEnd' and self.dragging:
                    self.dragging = False
                    self.save()
                elif self.on_action is not None:
                    if self.launcher and action == 'open':
                        _log.info('Own launcher click received')
                    self.on_action(args)
                elif self.controller is not None:
                    self.controller.action(args)
            except Exception:
                _log.exception('Own window command skipped')

        def position_changed(self, window_id, x, y):
            if not self.fullscreen and self.saved is not None and self.client and self.placed and not self.stopping:
                width, height = self.client
                self.saved.position = (max(0., min(1., x/width)), max(0., min(1., y/height)))
                self.dirty = True

        def save(self):
            if self.dirty and self.saved is not None:
                try:
                    write_layout(self.layout_path, self.saved)
                    self.dirty = False
                except Exception:
                    _log.exception('Own window position could not be saved')

        def release(self):
            if self.stopping:
                return
            self.stopping = True
            self.dragging = False
            self.onPositionChanged -= self.position_changed
            self.onSizeChanged -= self.size_changed
            self.onShowingStatusChanged -= self.showing_changed
            self.save()
            if self.controller is not None:
                self.controller.stop()
                self.controller = None
            if self.on_closed is not None:
                self.on_closed(self)

        def destroy(self):
            if self.stopping:
                return
            try:
                self.release()
            finally:
                WindowImpl.destroy(self)

    return L4mpWindow
