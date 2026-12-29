# -*- coding: utf-8 -*-
"""Observe the game's cursor and Ctrl state without consuming input."""

class ControlKeyBridge(object):
    def __init__(self, handler, keys, is_down, publish):
        self.handler=handler
        self.keys=tuple(keys)
        self.is_down=is_down
        self.publish=publish
        self.held=set()
        self.active=False
        self.last=None

    def start(self):
        if self.active:return
        self.held=set(key for key in self.keys if self.is_down(key))
        self.handler.onKeyDown += self.event
        self.handler.onKeyUp += self.event
        self.active=True
        try:self.send()
        except Exception:
            self.stop()
            raise

    def event(self, event):
        if not self.active or event.key not in self.keys:return
        # Use event direction: the engine key snapshot can lag key-up callbacks.
        if event.isKeyDown():self.held.add(event.key)
        else:self.held.discard(event.key)
        self.send()

    def send(self):
        value=bool(self.held)
        if value!=self.last:
            self.last=value
            self.publish(value)

    def refresh(self):
        if self.active:
            self.held = set(key for key in self.keys if self.is_down(key))
            self.send()

    def stop(self):
        if not self.active:return
        self.active=False
        self.handler.onKeyDown -= self.event
        self.handler.onKeyUp -= self.event
        self.held.clear()
        self.publish(False)


class BattleDrag(object):
    """Follow the visible game cursor while Ctrl is held, using screen fractions."""
    def __init__(self, schedule, cancel, cursor, preview, save, failed):
        self.schedule = schedule
        self.cancel = cancel
        self.cursor = cursor
        self.preview = preview
        self.save = save
        self.failed = failed
        self.bounds = None
        self.task = None
        self.enabled = False
        self.pressed = False
        self.offset = None
        self.position = None

    def set_bounds(self, bounds):
        if self.bounds and self.bounds[2:] != bounds[2:]:
            self.finish(False)
        self.bounds = bounds

    def enable(self, enabled):
        if enabled == self.enabled:
            return
        self.enabled = enabled
        if enabled:
            try:
                _, self.pressed = self.cursor()
                self.task = self.schedule(0., self.tick)
            except Exception:
                self.enabled = False
                self.failed()
        else:
            self.stop(commit=True)

    def tick(self):
        self.task = None
        if not self.enabled:
            return
        try:
            point, pressed = self.cursor()
            if point is None:
                self.finish(not pressed)
            elif self.offset is not None:
                self.move(point)
                if not pressed:
                    self.finish(True)
            elif pressed and not self.pressed and self.bounds is not None:
                left, top, width, height = self.bounds
                x, y = point
                if left <= x <= left + width and top <= y <= top + height:
                    self.offset = (x - left, y - top)
            self.pressed = pressed
            if self.enabled:
                self.task = self.schedule(.025, self.tick)
        except Exception:
            self.stop()
            self.failed()

    def move(self, point):
        travel = [1. - size for size in self.bounds[2:]]
        position = [max(0., min(limit, value - offset))
                    for value, offset, limit in zip(point, self.offset, travel)]
        if self.position is None:
            left, top = self.bounds[:2]
            if abs(position[0] - left) < .001 and abs(position[1] - top) < .001:
                return
        if position != self.position:
            self.position = position
            self.preview(position)

    def finish(self, commit):
        position = self.position
        self.position = self.offset = None
        if position is not None:
            if commit:
                self.save(position)
            self.preview(None)

    def stop(self, commit=False):
        self.enabled = False
        if self.task is not None:
            self.cancel(self.task)
            self.task = None
        self.finish(commit)
