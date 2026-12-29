# coding: utf-8
"""L4mp's own launcher and single-renderer window. No third-party mod imports."""
import json, logging, os
from l4mp_hits_review_session import ReviewSession
from l4mp_hits_view_data import finite
_log = logging.getLogger('L4mp.HitsViewer')
_FOLDER = os.path.join('mods', 'configs', 'l4mp', 'hits')
_LAYOUT = os.path.join('mods', 'configs', 'l4mp', 'hits_viewer_layout.json')
_manager = None

class HitController(object):

    def __init__(self, model, engine, gui, math, hangar, garage, suspend=None, resume=None):
        self.model = model
        self.alive = True
        self.started = False
        self.last = None
        self.revision = self.state_revision = 0
        self.suspend, self.resume = suspend, resume
        self.session = ReviewSession(engine, gui, math, hangar, garage, _FOLDER, self.changed)
        if not self.session.prepare():
            self.changed(self.session.packet())
        return

    def start(self):
        if self.alive and not self.started:
            self.started = True
            if self.suspend is not None:
                self.suspend()
            if not self.session.open():
                self.session.set_status('Select a loaded tank in the garage, then reopen L4mp Hits.')
        return

    def changed(self, packet, force=False):
        if self.alive:
            if force or packet != self.last:
                previous, self.last = self.last, packet
                self.revision += 1
                camera_only = not force and previous is not None and all(packet.get(key) == previous.get(key) for key in set(packet) | set(previous) if key not in ('projection',
                                                                                                                                                                    'status'))
                if camera_only:
                    outgoing = dict(projectionOnly=True, projection=packet.get('projection'), status=packet.get('status', ''), revision=self.revision, stateRevision=self.state_revision)
                    self.model.sendProjection(json.dumps(outgoing, allow_nan=False))
                else:
                    self.state_revision = self.revision
                    outgoing = dict(packet, revision=self.revision, stateRevision=self.state_revision)
                    self.model.send(json.dumps(outgoing, allow_nan=False))
                counts = (
                 packet.get('fileCount', 0), packet.get('eventCount', 0), packet.get('pointCount', 0))
                if counts != getattr(self, 'logged_counts', None):
                    self.logged_counts = counts
                    _log.info('Own hit data sent: revision=%s captures=%s hits=%s points=%s', self.revision, *counts)
        return

    def action(self, args):
        if args.get('action') == 'inspectArmor':
            from l4mp_hits_hover import report
            report(self, args)
            return
        if self.alive and args.get('action') == 'requestState':
            self.changed(self.session.packet(), force=True)
        elif self.alive and args.get('action') == 'reviewReady':
            _log.info('Own review frontend version=%s', args.get('version', 'unknown'))
        elif self.alive and args.get('action') == 'dataRendered':
            _log.info('Own hit data rendered: revision=%s captures=%s hits=%s points=%s selected=%s tank=%s', args.get('revision'), args.get('fileCount'), args.get('eventCount'), args.get('pointCount'), args.get('eventIndex'), args.get('tank'))
        elif self.alive and self.started and args.get('action') == 'viewportChanged':
            self.session.queue_projection()
        elif self.alive and args.get('action') == 'interactionStatus':
            _log.info('Own review input: phase=%s viewport=%sx%s', args.get('phase'), args.get('width', '-'), args.get('height', '-'))
        elif self.alive and self.started and args.get('action') in ('selectBattle',
                                                                    'selectHit',
                                                                    'relation', 'refresh',
                                                                    'orbit', 'zoom',
                                                                    'resetCamera',
                                                                    'hitPrevious',
                                                                    'hitNext', 'pointPrevious',
                                                                    'pointNext',
                                                                    'showHit', 'openPreview',
                                                                    'closePreview'):
            started = self.session.engine.time()
            self.session.select(args['action'], args)
            if args['action'] in ('selectHit', 'relation'):
                current = self.session.packet()
                _log.info('Own shot selected: index=%s/%s relation=%s tank=%s modelReady=%s durationMs=%.2f', current['eventIndex'], current['eventCount'], current['relation'], current['tank'], current['sceneReady'], (self.session.engine.time() - started) * 1000.0)
        return

    def stop(self):
        from l4mp_hits_hover import release
        release(self)
        if self.alive:
            self.alive = False
            try:
                self.session.close(notify=False)
            finally:
                if self.resume is not None:
                    self.resume()

        return


class HitsManager(object):
    """Garage lifecycle through native events, with bounded startup retries only."""

    def __init__(self, engine, loader, hangar, player_events, machine_getter, window_type, viewer_id, launcher_id, controller_factory, resetters=None):
        self.engine, self.loader, self.hangar = engine, loader, hangar
        self.machine_getter, self.window_type = machine_getter, window_type
        self.viewer_id, self.launcher_id = viewer_id, launcher_id
        self.controller_factory = controller_factory
        self.machine = None
        self.launcher = self.viewer = None
        self.timer = None
        self.layout_timers = set()
        self.reset_recover = None
        self.resetters = resetters
        self.attempts = 0
        self.alive = True
        self.hidden_windows = []
        self.subscriptions = []
        try:
            if self.resetters is not None:
                self.resetters.add(self.screen_reset)
            for event, callback in ((loader.onGUISpaceEntered, self.enter),
             (
              loader.onGUISpaceLeft, self.leave),
             (
              player_events.onAccountShowGUI, self.enter),
             (
              player_events.onAvatarBecomePlayer, self.leave),
             (
              hangar.onSpaceDestroy, self.leave),
             (
              hangar.onVehicleChangeStarted, self.close_viewer),
             (
              hangar.onVehicleChanged, self.enter)):
                event += callback
                self.subscriptions.append((event, callback))

            self.enter()
        except Exception:
            self.stop()
            raise

        return

    def in_lobby(self):
        from skeletons.gui.app_loader import GuiGlobalSpaceID
        return self.loader.getSpaceID() == GuiGlobalSpaceID.LOBBY

    def garage(self):
        if not self.alive or not self.in_lobby():
            return False
        machine = self.machine_getter()
        state = machine.visibleState if machine is not None else None
        if state is None:
            return False
        key = str(state.getStateID()).lower()
        return key == 'hangar' or key.endswith('/hangar/{root}') or 'HangarState' in type(state).__name__

    def enter(self, *args):
        if not self.alive:
            return
        self.attempts = 0
        self.cancel_timer()
        self.timer = self.engine.callback(0.1, self.on_timer)
        return

    def cancel_timer(self):
        if self.timer is not None:
            self.engine.cancelCallback(self.timer)
            self.timer = None
        return

    def on_timer(self):
        self.timer = None
        self.sync()
        return

    def cancel_layout(self):
        for token in self.layout_timers:
            self.engine.cancelCallback(token)

        self.layout_timers.clear()
        return

    def screen_reset(self, *args):
        recover = self.reset_recover
        if self.viewer is not None and self.viewer.controller is not None:
            recover = self.viewer.controller.session.scene.device_reset_restorer()
            self.reset_recover = recover
        self.close_viewer()
        self.cancel_layout()
        if not self.alive:
            return
        for delay in (0.1, 0.4, 0.9):
            self.schedule_layout(delay, recover)

        return

    def schedule_layout(self, delay, recover=None):
        holder = []

        def apply():
            self.layout_timers.discard(holder[0])
            self.sync()
            if recover is not None and self.alive and self.garage():
                try:
                    recover()
                except Exception:
                    _log.exception('Own review post-reset garage refresh failed')

            if self.launcher is not None and self.viewer is None:
                self.launcher.relayout()
            if not self.layout_timers:
                self.reset_recover = None
            return

        token = self.engine.callback(delay, apply)
        holder.append(token)
        self.layout_timers.add(token)
        return

    def sync(self, *args):
        self.cancel_timer()
        if not self.alive:
            return
        try:
            if not self.in_lobby():
                self.leave()
                return
            machine = self.machine_getter()
            if machine is not self.machine:
                if self.machine is not None:
                    self.machine.onVisibleRouteChanged -= self.sync
                self.machine = machine
                if machine is not None:
                    machine.onVisibleRouteChanged += self.sync
            if machine is None:
                if self.attempts < 20:
                    self.attempts += 1
                    self.timer = self.engine.callback(0.25, self.on_timer)
                return
            if self.garage():
                if self.launcher is None:
                    self.launcher = self.window_type(self.launcher_id, (170.0,
                                                                        40.0), launcher=True, on_action=self.launch_action, on_closed=self.launcher_closed)
                    self.launcher.load()
                    self.screen_reset()
            else:
                self.close_viewer()
                self.close_launcher()
        except Exception:
            self.close_viewer()
            self.close_launcher()
            _log.exception('Own launcher unavailable; native garage retained')

        return

    def launch_action(self, args):
        if args.get('action') == 'open':
            self.open_viewer()
        return

    def suspend_native(self):
        if not self.garage():
            return
        try:
            from gui.mods import mod_l4mp_logo
            if hasattr(mod_l4mp_logo, 'set_hits_visible'):
                mod_l4mp_logo.set_hits_visible(True)
        except Exception:
            _log.exception('L4mp garage logo could not be hidden')

        if self.hidden_windows:
            return
        try:
            from helpers import dependency
            from skeletons.gui.impl import IGuiLoader
            from frameworks.wulf import WindowLayer
            manager = dependency.instance(IGuiLoader).windowsManager
            excluded = set(w.uniqueID for w in (self.launcher, self.viewer) if w is not None)
            main = manager.getMainWindow()
            if main is not None:
                excluded.add(main.uniqueID)
            windows = manager.findWindows((lambda w: w.layer <= WindowLayer.WINDOW and w.uniqueID not in excluded and not w.isHidden()))
            if self.launcher is not None and not self.launcher.isHidden():
                windows = list(windows) + [self.launcher]
            for window in windows:
                self.hidden_windows.append((window, window.uniqueID))
                window.hide()

        except Exception:
            _log.exception('Native lobby window visibility could not be changed')

        return

    def resume_native(self):
        try:
            from gui.mods import mod_l4mp_logo
            if hasattr(mod_l4mp_logo, 'set_hits_visible'):
                mod_l4mp_logo.set_hits_visible(False)
        except Exception:
            _log.exception('L4mp garage logo could not be restored')

        windows, self.hidden_windows = self.hidden_windows, []
        if not self.garage():
            return
        for window, identity in reversed(windows):
            try:
                if window.uniqueID == identity and window.isHidden():
                    window.show(focus=False)
            except Exception:
                _log.exception('Native lobby window could not be restored')

        return

    def open_viewer(self):
        if not self.garage() or not self.hangar.isModelLoaded:
            return
        try:
            if self.viewer is not None:
                self.viewer.show()
                self.viewer.tryFocus()
            else:
                self.viewer = self.window_type(self.viewer_id, (720.0, 434.0), controller_factory=self.controller_factory, on_closed=self.viewer_closed, layout_path=_LAYOUT, fullscreen=True)
                self.viewer.load()
        except Exception:
            self.close_viewer()
            _log.exception('Own hit window could not be opened')

        return

    def viewer_closed(self, window):
        if self.viewer is window:
            self.viewer = None
            if self.launcher is not None and self.garage():
                self.launcher.relayout()
        return

    def launcher_closed(self, window):
        if self.launcher is window:
            self.launcher = None
        return

    def close_viewer(self, *args):
        if self.viewer is not None:
            self.viewer.destroy()
        return

    def close_launcher(self):
        if self.launcher is not None:
            self.launcher.destroy()
        return

    def leave(self, *args):
        self.cancel_timer()
        self.cancel_layout()
        self.close_viewer()
        self.close_launcher()
        if self.machine is not None:
            self.machine.onVisibleRouteChanged -= self.sync
            self.machine = None
        return

    def stop(self):
        if not self.alive:
            return
        self.resume_native()
        self.alive = False
        self.leave()
        if self.resetters is not None:
            self.resetters.discard(self.screen_reset)
        for event, callback in reversed(self.subscriptions):
            event -= callback

        self.subscriptions = []
        return


def init():
    global _manager
    if _manager is not None:
        return
    try:
        import BigWorld, GUI, Math
        from gui.impl.gen import R
        from helpers import dependency
        from skeletons.gui.app_loader import IAppLoader
        from skeletons.gui.shared.utils import IHangarSpace
        from PlayerEvents import g_playerEvents
        from gui.Scaleform.lobby_entry import getLobbyStateMachine
        from gui import g_guiResetters
        from l4mp_window import make_window_type
        viewer_id = R.mods.l4mp.hits.views.HitsWindow()
        launcher_id = R.mods.l4mp.hits.views.HitsLauncher()
        if viewer_id <= 0 or launcher_id <= 0:
            raise ValueError('Own native layouts are unavailable')
        loader = dependency.instance(IAppLoader)
        hangar = dependency.instance(IHangarSpace)

        def controller(model):
            return HitController(model, BigWorld, GUI, Math, hangar, _manager.garage, _manager.suspend_native, _manager.resume_native)

        _manager = HitsManager(BigWorld, loader, hangar, g_playerEvents, getLobbyStateMachine, make_window_type(BigWorld), viewer_id, launcher_id, controller, g_guiResetters)
        _log.info('L4mp Hits 0.6.0: attacker names and garage camera restore')
    except Exception:
        fini()
        _log.exception('Own hit viewer startup disabled; native game retained')

    return


def fini():
    global _manager
    if _manager is not None:
        _manager.stop()
        _manager = None
