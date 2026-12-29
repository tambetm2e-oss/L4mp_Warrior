# -*- coding: utf-8 -*-
"""Public EU statistical threshold cache. Own adapter; no account data sent.

Primary source documentation:
https://unicum.gg/docs/tanks/get-region-tanks-marks-of-excellence
https://unicum.gg/docs/tanks/get-region-tanks-marks-of-mastery
"""
import json
import logging
import os
import time
from l4mp_moe_data import number
from l4mp_moe_store import write_json

SOURCE = 'unicum.gg'
URLS = {
    'marks': 'https://unicum.gg/api/eu/tanks/marks-of-excellence',
    'mastery': 'https://unicum.gg/api/eu/tanks/marks-of-mastery'}
REFRESH = 86400
RETRY = 3600
MAX_BODY = 4000000
_log = logging.getLogger('L4mp.MoE.Thresholds')
_service = None


def parse_response(kind, body):
    if kind not in URLS or not isinstance(body, (str, type(u''))) or len(body) > MAX_BODY:
        raise ValueError('Unsupported or oversized threshold response')
    data = json.loads(body)
    rows = data.get('results') if isinstance(data, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= 20000:
        raise ValueError('Invalid threshold catalogue')
    result = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        identity = row.get('identity')
        if not isinstance(identity, dict) or identity.get('isCommonTest'):
            continue
        tank_id = number(identity.get('tankId'), 4294967295)
        if tank_id is None or tank_id <= 0 or tank_id != int(tank_id):
            continue
        fields = row.get('moe' if kind == 'marks' else 'mastery')
        if not isinstance(fields, dict):
            continue
        keys = ('mark1', 'mark2', 'mark3') if kind == 'marks' else ('ace','class1','class2')
        values = [number(fields.get(key), 1000000) for key in keys]
        if any(value is None or value <= 0 or value != int(value) for value in values):
            continue
        if values != sorted(values, reverse=kind == 'mastery'):
            continue
        key = str(int(tank_id))
        if key in result:
            raise ValueError('Duplicate vehicle in threshold catalogue')
        result[key] = [int(v) for v in values]
    if not result:
        raise ValueError('No valid vehicle thresholds in response')
    return result


class ThresholdService(object):
    def __init__(self, path, fetch, clock=time.time):
        self.path, self.fetch, self.clock = path, fetch, clock
        self.listeners = set()
        self.inflight = set()
        self.attempts = {}
        self.cache = {'region':'EU','source':SOURCE,'updated_at':0,'tanks':{}}
        for candidate in (path, path + '.bak'):
            try:
                with open(candidate,'rb') as stream:
                    raw = json.loads(stream.read(MAX_BODY + 1))
                if (isinstance(raw,dict) and raw.get('region')=='EU' and
                        raw.get('source')==SOURCE and isinstance(raw.get('tanks'),dict)):
                    self.cache = raw
                    break
            except (IOError,ValueError,TypeError):
                pass

    def subscribe(self, callback):
        self.listeners.add(callback)
        self.ensure()

    def unsubscribe(self, callback):
        self.listeners.discard(callback)

    def ensure(self):
        now = self.clock()
        for kind in ('marks','mastery'):
            legacy = self.cache.get('updated_at') if not any(
                key in self.cache for key in ('marks_updated_at','mastery_updated_at')) else 0
            stamp = number(self.cache.get(kind + '_updated_at', legacy))
            if stamp is not None and stamp > 0 and 0 <= now - stamp < REFRESH:
                continue
            if kind in self.inflight or now - self.attempts.get(kind, -RETRY) < RETRY:
                continue
            self.inflight.add(kind)
            self.attempts[kind] = now
            try:
                self.fetch(URLS[kind],lambda response, key=kind:self.completed(key,response),
                           {'Accept':'application/json','User-Agent':'L4mp/0.1'},12.0,'GET','')
            except Exception:
                self.inflight.discard(kind)
                _log.warning('Threshold request could not start (%s); cache kept',kind)

    def completed(self, kind, response):
        self.inflight.discard(kind)
        try:
            if response.responseCode != 200:
                raise ValueError('HTTP response was not successful')
            incoming = parse_response(kind,response.body)
            # Keep the other dataset and its own retrieval timestamp intact.
            new = dict(self.cache)
            for key in ('marks','mastery'):
                new.setdefault(key + '_updated_at',self.cache.get('updated_at',0))
            new['tanks'] = dict((key,dict(value)) for key,value in self.cache['tanks'].items()
                                if isinstance(value,dict))
            for row in new['tanks'].values():
                row.pop(kind,None)
            for tank_id, values in incoming.items():
                new['tanks'].setdefault(tank_id,{})[kind] = values
            new[kind + '_updated_at'] = self.clock()
            new['updated_at'] = self.clock()
            write_json(self.path,new)
            self.cache = new
            for callback in list(self.listeners):
                try:
                    callback()
                except Exception:
                    _log.exception('Threshold view notification failed')
            _log.info('EU %s thresholds refreshed (%d vehicles)',kind,len(incoming))
        except Exception:
            _log.warning('EU %s threshold refresh failed; previous cache kept',kind)


def get_service(folder):
    global _service
    if _service is None:
        import BigWorld
        _service = ThresholdService(os.path.join(folder,'moe_thresholds.json'),BigWorld.fetchURL)
    return _service
