# -*- coding: utf-8 -*-
"""L4mp Rewards 0.1: independent garage reward collector for WoT 2.4.1.1."""
import json
import logging
import os

_log = logging.getLogger('L4mp.Rewards')
_service = None
CONFIG = 'mods/configs/l4mp/rewards.json'


def clan_key(data):
    if not data.enabled:
        return None
    available = tuple(sorted((q.name, q.level) for q in data.quests
                             if q.status == 'REWARD_AVAILABLE'))
    previous = tuple(sorted((k, v) for k, v in
                            (data.previous_rewards or {}).items() if v))
    if not available and not previous:
        return None
    return (data.cycle_end, available, previous)


class ClaimGate(object):
    """One attempt for an observed state, including failures/unknown outcomes."""
    def __init__(self):
        self.seen = set()

    def accept(self, key):
        if key is None or key in self.seen:
            return False
        self.seen.add(key)
        return True


class Rewards(object):
    def __init__(self):
        self.loader = None
        self.timer = None
        self.generation = 0
        self.busy = False
        self.started_at = None
        self.account = None
        self.pet_seen = None
        self.clans = ClaimGate()
        self.next_clan = 0
        self.pet_state = None
        self.config = {'enabled': True, 'pet': True, 'clan': True,
                       'clanCheckSeconds': 60}
        try:
            if os.path.isfile(CONFIG):
                with open(CONFIG, 'rb') as stream:
                    values = json.load(stream)
                for name in ('enabled', 'pet', 'clan'):
                    if type(values.get(name)) is bool:
                        self.config[name] = values[name]
                self.config['clanCheckSeconds'] = max(60, int(values.get('clanCheckSeconds', 60)))
        except (ValueError, TypeError, IOError, AttributeError):
            _log.exception('Invalid rewards configuration; using defaults for invalid values')
        self.interval = self.config['clanCheckSeconds']

    def start(self):
        from helpers import dependency
        from skeletons.gui.app_loader import IAppLoader
        self.loader = dependency.instance(IAppLoader)
        self.loader.onGUISpaceEntered += self.enter
        self.loader.onGUISpaceLeft += self.leave
        self.enter(self.loader.getSpaceID())

    def lobby(self):
        from skeletons.gui.app_loader import GuiGlobalSpaceID
        return (self.loader is not None and self.config['enabled'] and
                self.loader.getSpaceID() == GuiGlobalSpaceID.LOBBY)

    def garage(self):
        import BigWorld
        from Account import PlayerAccount
        player = BigWorld.player()
        return (self.lobby() and isinstance(player, PlayerAccount) and
                hasattr(player, 'petSystem'))

    def enter(self, space):
        self.cancel()
        self.schedule(5)

    def leave(self, *args):
        self.cancel()
        self.generation += 1
        self.busy = False
        self.started_at = None

    def cancel(self):
        import BigWorld
        if self.timer is not None:
            BigWorld.cancelCallback(self.timer)
            self.timer = None

    def schedule(self, delay=5):
        import BigWorld
        # Space-entered events can precede getSpaceID() changing. Keep a cheap
        # local readiness timer alive; server calls still require garage().
        if self.timer is None and self.loader is not None:
            self.timer = BigWorld.callback(delay, self.tick)

    def tick(self):
        import BigWorld
        self.timer = None
        try:
            if not self.garage():
                return
            account = BigWorld.player().databaseID
            if account != self.account:
                # Responses issued for the old account cannot act on a new one.
                self.generation += 1
                self.busy = False
                self.started_at = None
                self.account = account
                self.clans = ClaimGate()
                self.pet_seen = None
                self.next_clan = 0
            if (self.busy and self.started_at is not None and
                    BigWorld.time() - self.started_at >= 45):
                # Cannot cancel a submitted game request. Invalidate its continuation
                # and retain the claim gates so an uncertain claim is not resubmitted.
                self.generation += 1
                self.busy = False
                self.started_at = None
                _log.warning('Reward request timed out; its late response is ignored')
            if not self.busy:
                self.collect()
        except Exception:
            _log.exception('Reward check failed; no immediate retry')
        finally:
            self.schedule()

    def collect(self):
        from adisp import adisp_process
        adisp_process(self._collect)()

    def _collect(self):
        import BigWorld
        from helpers import dependency
        from skeletons.gui.pet_system import IPetSystemController
        from skeletons.gui.web import IWebController
        from gui.pet_system.processor import PetEventOpenProcessor
        from gui.clans.clan_cache import g_clanCache
        from gui.wgcg.clan_supply.contexts import QuestsInfoCtx, ClaimRewardsCtx
        generation = self.generation
        self.busy = True
        self.started_at = BigWorld.time()
        try:
            if self.config['pet']:
                pet = dependency.instance(IPetSystemController)
                event = pet.getActiveEvent() if pet.isEnabled else 0
                event_type = pet.getPetEventConfig().getEventType(event) if event else None
                reward_id = pet.getPetEventConfig().getEventRewardID(event) if event else 0
                state = (bool(pet.isEnabled), event, event_type, reward_id)
                if state != self.pet_state:
                    self.pet_state = state
                    _log.info('Pet availability: enabled=%s event=%s type=%s reward=%s', *state)
                if not event:
                    self.pet_seen = None
                elif event != self.pet_seen and self.garage():
                    # Event type controls presentation, not claimability. Only
                    # configured reward-bearing events are collected.
                    if reward_id:
                        _log.info('Submitting pet gift claim for event=%s', event)
                        self.pet_seen = event
                        result = yield PetEventOpenProcessor().request()
                        if generation != self.generation or not self.garage():
                            return
                        if result and result.success:
                            self.notify('Pet gift collected')
                        else:
                            _log.warning('Pet claim unconfirmed; waiting for a new event state')
            if not self.config['clan'] or not g_clanCache.isInClan:
                return
            now = BigWorld.time()
            if now < self.next_clan or not self.garage():
                return
            self.next_clan = now + self.interval
            web = dependency.instance(IWebController)
            context = QuestsInfoCtx()
            response = yield web.sendRequest(ctx=context)
            if generation != self.generation or not self.garage():
                return
            if not response.isSuccess():
                _log.warning('Clan status request failed')
                return
            data = context.getDataObj(response.data)
            key = clan_key(data)
            if self.clans.accept(key):
                response = yield web.sendRequest(ctx=ClaimRewardsCtx())
                if generation != self.generation or not self.garage():
                    return
                if response.isSuccess():
                    self.notify('Clan rewards collected')
                else:
                    _log.warning('Clan claim unconfirmed; waiting for a new reward state')
        except Exception:
            _log.exception('Reward collection stopped')
        finally:
            if generation == self.generation:
                self.busy = False
                self.started_at = None

    @staticmethod
    def notify(message):
        from gui import SystemMessages
        SystemMessages.pushMessage('L4mp: ' + message,
                                   type=SystemMessages.SM_TYPE.Information)
        _log.info(message)

    def stop(self):
        self.leave()
        if self.loader is not None:
            self.loader.onGUISpaceEntered -= self.enter
            self.loader.onGUISpaceLeft -= self.leave
            self.loader = None


def init():
    global _service
    if _service is None:
        service = Rewards()
        try:
            service.start()
        except Exception:
            service.stop()
            _log.exception('Initialization failed')
            return
        _service = service
        _log.info('L4mp Rewards 0.1.2 loaded')


def fini():
    global _service
    if _service is not None:
        _service.stop()
        _service = None
