# -*- coding: utf-8 -*-
"""Own event adapter over the native personal-efficiency controller.

Native aggregated assist is spotting+tracking, unsuitable as a MoE best channel.
Recover the split from native logged assist events, then follow new events.
If the log is incomplete, report unknown instead of inventing the split.
"""
from l4mp_moe_battle_model import BattleTotals
from l4mp_moe_data import number


class EfficiencyBridge(object):
    def __init__(self, controller, event_types, efficiency_types, publish):
        self.controller=controller
        self.event_types=event_types
        self.types=efficiency_types
        self.publish=publish
        self.totals=BattleTotals()
        self.active=False
        self.last=None

    def _assist(self, info):
        kind=self.event_types.get(info.getBattleEventType())
        if kind in ('spotting','tracking'):
            self.totals.add(kind,info.getDamage())

    def start(self):
        if self.active:return
        for info in self.controller.getLoogedEfficiency(self.types.ASSIST_DAMAGE):
            self._assist(info)
        self.controller.onPersonalEfficiencyReceived += self.batch
        self.controller.onTotalEfficiencyUpdated += self.changed
        self.active=True
        try:self.changed()
        except Exception:
            self.stop()
            raise

    def batch(self, infos):
        if not self.active:return
        for info in infos:self._assist(info)
        self.changed()

    def changed(self, *args):
        if not self.active:return
        damage=number(self.controller.getTotalEfficiency(self.types.DAMAGE))
        assist=number(self.controller.getTotalEfficiency(self.types.ASSIST_DAMAGE))
        stun=number(self.controller.getTotalEfficiency(self.types.STUN))
        valid=all(value is not None for value in (damage,assist,stun))
        if valid:
            self.totals.values['damage']=int(damage)
            self.totals.values['stun']=int(stun)
        complete=valid and assist==self.totals.values['spotting']+self.totals.values['tracking']
        packet={'combined':self.totals.combined() if complete else None,
                'complete':bool(complete),'channels':dict(self.totals.values)}
        if packet!=self.last:
            self.last=packet
            self.publish(packet)

    def stop(self):
        if not self.active:return
        self.active=False
        self.controller.onPersonalEfficiencyReceived -= self.batch
        self.controller.onTotalEfficiencyUpdated -= self.changed
