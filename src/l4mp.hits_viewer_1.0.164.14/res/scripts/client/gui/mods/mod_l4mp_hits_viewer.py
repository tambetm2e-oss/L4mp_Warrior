# coding: utf-8
"""Connect the footer to the existing viewer with its launcher as fallback."""
import l4mp_hits_viewer_base as viewer
_viewer_closed = viewer.HitsManager.viewer_closed
_footer_binding = None

def sync_with_footer(self, *args):
    global _footer_binding
    self.cancel_timer()
    if not self.alive:
        return
    try:
        footer_ready = _footer_binding is not None and _footer_binding.refresh(self)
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
            if footer_ready:
                self.close_launcher()
            elif self.launcher is None:
                self.launcher = self.window_type(self.launcher_id, (170.0, 40.0), launcher=True, on_action=self.launch_action, on_closed=self.launcher_closed)
                self.launcher.load()
                self.screen_reset()
        else:
            self.close_viewer()
            self.close_launcher()
    except Exception:
        self.close_viewer()
        self.close_launcher()
        viewer._log.exception('Battle Hits launcher unavailable')

    return


def viewer_closed_with_footer(self, window):
    _viewer_closed(self, window)
    if _footer_binding is not None:
        _footer_binding.refresh(self)



def init():
    global _footer_binding
    if _footer_binding is None:
        try:
            from l4mp_hits_footer import FooterBinding
            _footer_binding = FooterBinding((lambda : viewer._manager))
        except Exception:
            viewer._log.exception('Battle Hits footer unavailable, using garage launcher')

    viewer.init()



def fini():
    global _footer_binding
    try:
        viewer.fini()
    finally:
        if _footer_binding is not None:
            _footer_binding.uninstall()
            _footer_binding = None

    return


viewer.HitsManager.sync = sync_with_footer
viewer.HitsManager.viewer_closed = viewer_closed_with_footer

