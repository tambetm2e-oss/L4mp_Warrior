"""Collect earned crew books through the native post-progression processor."""
import logging

import BigWorld
from Account import PlayerAccount
from adisp import adisp_process
from gui import SystemMessages
from gui.impl.auxiliary.crew_books_helper import crewBooksViewedCache
from gui.shared.gui_items.processors.common import ClaimRewardForPostProgression
from helpers import dependency
from skeletons.gui.app_loader import GuiGlobalSpaceID, IAppLoader
from skeletons.gui.shared import IItemsCache


_log = logging.getLogger('L4mp.CrewBooks')
_collector = None


class CrewBookCollector(object):
    def __init__(self, loader, cache):
        self.loader = loader
        self.cache = cache
        self.timer = None
        self.generation = 0
        self.pending = None
        self.account = None
        self.attempted = set()

    def start(self):
        self.loader.onGUISpaceEntered += self.enter
        self.loader.onGUISpaceLeft += self.leave
        self.enter(self.loader.getSpaceID())

    def enter(self, space):
        if space == GuiGlobalSpaceID.LOBBY and self.timer is None:
            self.timer = BigWorld.callback(5.0, self.check)

    def leave(self, *args):
        self.generation += 1
        self.pending = None
        if self.timer is not None:
            BigWorld.cancelCallback(self.timer)
            self.timer = None

    def stop(self):
        self.leave()
        self.loader.onGUISpaceEntered -= self.enter
        self.loader.onGUISpaceLeft -= self.leave

    def check(self):
        self.timer = None
        if self.loader.getSpaceID() != GuiGlobalSpaceID.LOBBY:
            return
        self.timer = BigWorld.callback(5.0, self.check)
        try:
            player = BigWorld.player()
            if not isinstance(player, PlayerAccount) or not self.cache.isSynced():
                return
            if self.account != player.databaseID:
                self.generation += 1
                self.account = player.databaseID
                self.attempted.clear()
                self.pending = None
            if self.pending is not None:
                if BigWorld.time() - self.pending < 45:
                    return
                self.generation += 1
                self.pending = None
                _log.warning('Crew book claim timed out; unchanged progress will not be retried')
            threshold = crewBooksViewedCache().xppToConvert()
            xp = self.cache.items.stats.postProgressionXP
            if threshold <= 0:
                return
            if xp < threshold:
                self.attempted.clear()
                return
            state = (xp, threshold)
            if state in self.attempted:
                return
            self.attempted.add(state)
            self.pending = BigWorld.time()
            self.claim(self.generation, player, threshold)
        except Exception:
            _log.exception('Could not check crew book rewards')

    @adisp_process
    def claim(self, generation, player, threshold):
        try:
            result = yield ClaimRewardForPostProgression(threshold).request()
            if generation != self.generation or BigWorld.player() is not player:
                return
            if result.success:
                _log.info('Crew book reward collected')
                if result.userMsg:
                    SystemMessages.pushI18nMessage(result.userMsg,
                        type=result.sysMsgType, messageData=result.auxData)
            else:
                _log.warning('Crew book claim declined by the game')
        except Exception:
            _log.exception('Crew book claim failed')
        finally:
            if generation == self.generation:
                self.pending = None


def init():
    global _collector
    if _collector is None:
        _collector = CrewBookCollector(dependency.instance(IAppLoader),
                                       dependency.instance(IItemsCache))
        _collector.start()


def fini():
    global _collector
    if _collector is not None:
        _collector.stop()
        _collector = None
