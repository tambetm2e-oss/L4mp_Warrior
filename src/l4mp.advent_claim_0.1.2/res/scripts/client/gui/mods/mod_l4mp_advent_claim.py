"""Claim free Advent Calendar doors using the game client's calendar controller."""
import logging

import BigWorld
from Account import PlayerAccount
from helpers import dependency
from skeletons.gui.app_loader import GuiGlobalSpaceID, IAppLoader
from skeletons.gui.server_events import IEventsCache
from wg_async import wg_async, wg_await

LOG = logging.getLogger('L4mp.AdventClaim')
CHECK_INTERVAL = 5.0
REQUEST_TIMEOUT = 45.0
RETRY_DELAY = 30.0
_service = None


class AdventClaims(object):
    def __init__(self):
        self.timer = None
        self.running = False
        self.pending = None
        self.retry_after = {}
        self.status = None

    def start(self):
        self.running = True
        self.timer = BigWorld.callback(2.0, self.tick)

    def stop(self):
        self.running = False
        if self.timer is not None:
            BigWorld.cancelCallback(self.timer)
            self.timer = None

    def report(self, status):
        if self.status != status:
            self.status = status
            LOG.info('Advent Calendar: %s', status)

    def tick(self):
        self.timer = None
        if not self.running:
            return
        try:
            self.check()
        except ImportError:
            self.report('native Advent Calendar component unavailable')
        except Exception:
            if self.status != 'check failed':
                LOG.exception('Advent Calendar check failed')
            self.status = 'check failed'
        finally:
            if self.running:
                self.timer = BigWorld.callback(CHECK_INTERVAL, self.tick)

    def check(self):
        player = BigWorld.player()
        if not isinstance(player, PlayerAccount) or not player.databaseID or getattr(player, 'isOffline', False):
            self.report('waiting for an online account')
            return
        if dependency.instance(IAppLoader).getSpaceID() != GuiGlobalSpaceID.LOBBY:
            self.report('waiting for the garage')
            return

        from advent_calendar.gui.impl.gen.view_models.views.lobby.door_view_model import DoorState
        from advent_calendar.gui.impl.lobby.feature.advent_helper import getDoorState
        from advent_calendar.skeletons.game_controller import IAdventCalendarController

        controller = dependency.instance(IAdventCalendarController)
        events = dependency.instance(IEventsCache)
        if controller is None or not controller.isAvailableAndActivePhase():
            self.report('free opening phase inactive')
            return
        if events is None or not events.isStarted or events.waitForSync:
            self.report('waiting for event synchronization')
            return
        if getattr(player, 'AdventCalendarAccountComponent', None) is None:
            self.report('waiting for the calendar account component')
            return

        now = BigWorld.time()
        if self.pending is not None:
            request = self.pending
            owner, key, deadline = request
            if owner is not player or key[1] != controller.startDate:
                self.pending = None
            elif controller.isDoorOpened(key[2]):
                self.pending = None
                self.retry_after.pop(key, None)
                LOG.info('Door %s: confirmed opened', key[2])
            elif now >= deadline:
                self.retry(request, 'opening was not confirmed in time')
            else:
                return

        current = controller.getCurrentDayNumber()
        waiting = []
        for day in (current - 1, current):
            if not 1 <= day <= controller.config.doorsCount:
                continue
            key = (player.databaseID, controller.startDate, day)
            if controller.isDoorOpened(day):
                self.retry_after.pop(key, None)
                continue
            if getDoorState(day, adventController=controller) != DoorState.READY_TO_OPEN:
                continue
            if controller.getQuestByDayId(day) is None:
                waiting.append(day)
                continue
            if now < self.retry_after.get(key, 0):
                waiting.append(day)
                continue
            request = (player, key, now + REQUEST_TIMEOUT)
            self.pending = request
            self.report('requesting free door %s' % day)
            try:
                self.claim(request, controller)
            except Exception:
                LOG.exception('Could not send calendar request')
                self.retry(request, 'request could not be sent')
            return
        if waiting:
            self.report('waiting to retry door(s) %s' % ', '.join(map(str, waiting)))
        else:
            self.report('no unclaimed free door ready')

    def retry(self, request, reason):
        if not self.running or self.pending is not request:
            return
        key = request[1]
        self.pending = None
        self.retry_after[key] = BigWorld.time() + RETRY_DELAY
        LOG.warning('Door %s: %s; retrying in %.0f seconds if still eligible',
                    key[2], reason, RETRY_DELAY)

    @wg_async
    def claim(self, request, controller):
        player, key, _ = request
        day = key[2]
        try:
            # The free door button passes an empty string to the native controller.
            opened = yield wg_await(controller.awaitDoorOpenQuestCompletion(dayID=day, currency=''))
            if self.pending is request and self.running and BigWorld.player() is player:
                LOG.info('Door %s: native calendar result=%s', day, bool(opened))
                if not opened:
                    self.retry(request, 'the native calendar did not confirm the request')
        except Exception:
            LOG.exception('Free Advent Calendar claim failed for door %s', day)
            self.retry(request, 'request failed')


def init():
    global _service
    if _service is None:
        _service = AdventClaims()
        _service.start()
        LOG.info('L4mp Advent Claim 0.1.2 loaded')


def fini():
    global _service
    if _service is not None:
        _service.stop()
        _service = None
