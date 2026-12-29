# coding: utf-8
import json, logging, os, sys, time, BigWorld
_log = logging.getLogger('L4mp.MoeExtra')
_SETTINGS = 'gui.mods.mod_l4mp_settings'
_state = {'drop': None, 'bridge': None, 'changed': None, 'send': None, 'panel': None, 'tries': 0, 'hooked': False}
_DEFAULT = {'scale': 100, 'tgt': True, 'ch': True, 'comb': True, 'hold': True}
_TARGETS = {'data': None}
_PATH = os.path.join('mods', 'configs', 'l4mp', 'moe_targets.json')
_PEAK_PATH = os.path.join('mods', 'configs', 'l4mp', 'moe_peak.json')
_PEAKS = {'data': None}
_WG_URL = 'https://api.worldoftanks.eu/wot/tanks/mastery/'
_WG_PATH = os.path.join('mods', 'configs', 'l4mp', 'moe_wg100.json')
_WG_KEY_FILE = os.path.join('mods', 'configs', 'l4mp', 'win_rate.json')
_WG_REFRESH = 86400
_WG_RETRY = 900
_WG = {'data': None, 'key': None, 'keyread': False, 'busy': False, 'queue': [], 'ids': None, 'tried': {}, 'model': None, 'payload': None}

def _clean(data):
    out = dict(_DEFAULT)
    try:
        scale = int(data.get('scale', 100))
        out['scale'] = max(80, min(140, int(round(scale / 10.0)) * 10))
    except Exception:
        pass

    for key in ('ch', 'comb', 'hold', 'tgt'):
        if key in data:
            out[key] = bool(data.get(key))

    return out


def _targets():
    if _TARGETS['data'] is None:
        data = {}
        try:
            if os.path.isfile(_PATH):
                with open(_PATH, 'rb') as handle:
                    loaded = json.loads(handle.read())
                if isinstance(loaded, dict):
                    data = dict((str(k), int(v)) for k, v in loaded.items() if int(v) in (1,
                                                                                          2,
                                                                                          3,
                                                                                          4))
        except Exception:
            _log.exception('L4mp MoE Extra: targets not read')

        _TARGETS['data'] = data
    return _TARGETS['data']


def _save_targets():
    try:
        folder = os.path.dirname(_PATH)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with open(_PATH, 'wb') as handle:
            handle.write(json.dumps(_targets(), sort_keys=True))
    except Exception:
        _log.exception('L4mp MoE Extra: targets not saved')

    return


def _peaks():
    if _PEAKS['data'] is None:
        data = {}
        try:
            if os.path.isfile(_PEAK_PATH):
                with open(_PEAK_PATH, 'rb') as handle:
                    loaded = json.loads(handle.read())
                if isinstance(loaded, dict):
                    data = dict((str(k), float(v)) for k, v in loaded.items())
        except Exception:
            _log.exception('L4mp MoE Extra: peaks not read')

        _PEAKS['data'] = data
    return _PEAKS['data']


def _remember_peak(tank, rating):
    try:
        rating = float(rating)
        data = _peaks()
        if tank and rating > data.get(tank, 0.0) + 1e-09:
            data[tank] = round(rating, 2)
            folder = os.path.dirname(_PEAK_PATH)
            if not os.path.isdir(folder):
                os.makedirs(folder)
            with open(_PEAK_PATH, 'wb') as handle:
                handle.write(json.dumps(data, sort_keys=True))
    except Exception:
        _log.exception('L4mp MoE Extra: peak not saved')

    if tank:
        return _peaks().get(tank, 0.0)
    return 0.0


def _wg_key():
    if not _WG['keyread']:
        _WG['keyread'] = True
        try:
            if os.path.isfile(_WG_KEY_FILE):
                with open(_WG_KEY_FILE, 'rb') as handle:
                    loaded = json.loads(handle.read())
                key = loaded.get('application_id') if isinstance(loaded, dict) else None
                if key and isinstance(key, basestring) and key.strip().isalnum():
                    _WG['key'] = str(key.strip())
        except Exception:
            _log.exception('L4mp MoE Extra: Wargaming key not read')

    return _WG['key']


def _wg_cache():
    if _WG['data'] is None:
        data = {}
        try:
            if os.path.isfile(_WG_PATH):
                with open(_WG_PATH, 'rb') as handle:
                    loaded = json.loads(handle.read())
                if isinstance(loaded, dict):
                    data = loaded
        except Exception:
            _log.exception('L4mp MoE Extra: Wargaming cache not read')

        _WG['data'] = data
    return _WG['data']


def _wg_save():
    try:
        folder = os.path.dirname(_WG_PATH)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with open(_WG_PATH, 'wb') as handle:
            handle.write(json.dumps(_wg_cache(), sort_keys=True))
    except Exception:
        _log.exception('L4mp MoE Extra: Wargaming cache not saved')

    return


def _wg_ids():
    if _WG.get('ids') is None:
        ids = []
        try:
            path = os.path.join('mods', 'configs', 'l4mp', 'moe_thresholds.json')
            if os.path.isfile(path):
                with open(path, 'rb') as handle:
                    loaded = json.loads(handle.read())
                ids = sorted(str(k) for k in loaded.get('tanks') or {} if str(k).isdigit())
        except Exception:
            _log.exception('L4mp MoE Extra: tank list not read')

        _WG['ids'] = ids
    return _WG['ids']


def _wg_stale(tank, now):
    entry = _wg_cache().get(tank)
    stamp = entry.get('t', 0) if isinstance(entry, dict) else 0
    return now - stamp > _WG_REFRESH or now < stamp


def _wg_values(tank):
    entry = _wg_cache().get(tank)
    values = None
    if isinstance(entry, dict) and isinstance(entry.get('v'), list) and len(entry['v']) == 4:
        values = [float(x) for x in entry['v']]
    now = time.time()
    if _wg_stale(tank, now) and not _WG['queue'] and not _WG['busy'] and now - _WG['tried'].get('all', 0) > _WG_RETRY:
        _WG['tried']['all'] = now
        wanted = [tank] + [t for t in _wg_ids() if t != tank and _wg_stale(t, now)]
        _WG['queue'] = [wanted[i:i + 100] for i in range(0, len(wanted), 100)]
        _wg_next()
    return values


def _wg_known(tank):
    entry = _wg_cache().get(tank)
    if isinstance(entry, dict) and isinstance(entry.get('v'), list) and len(entry['v']) == 4:
        return [float(x) for x in entry['v']]
    return None


def _wg_next():
    if _WG['busy'] or not _WG['queue']:
        return
    key = _wg_key()
    chunk = _WG['queue'].pop(0)
    if not key or not chunk:
        _WG['queue'] = []
        return
    _WG['busy'] = True
    try:
        body = 'application_id=%s&distribution=damage&percentile=65,85,95,100&tank_id=%s' % (key, (',').join(chunk))
        BigWorld.fetchURL(_WG_URL, (lambda response, c=chunk: _wg_done(c, response)), {'Accept': 'application/json', 'User-Agent': 'L4mp/0.1', 'Content-Type': 'application/x-www-form-urlencoded'}, 20.0, 'POST', body)
    except Exception:
        _WG['busy'] = False
        _WG['queue'] = []
        _log.warning('L4mp MoE Extra: Wargaming request could not start')

    return


def _wg_more():
    _WG['busy'] = False
    if _WG['queue']:
        BigWorld.callback(1.5, _wg_next)
    return


def _wg_done(chunk, response):
    try:
        try:
            if getattr(response, 'responseCode', 0) != 200:
                _log.warning('L4mp MoE Extra: Wargaming answer %s; cache kept', getattr(response, 'responseCode', None))
                _WG['queue'] = []
                return
            loaded = json.loads(response.body)
            if loaded.get('status') != 'ok':
                _log.warning('L4mp MoE Extra: Wargaming status not ok; cache kept')
                _WG['queue'] = []
                return
            rows = (loaded.get('data') or {}).get('distribution') or {}
            now = time.time()
            for tank in chunk:
                row = rows.get(tank)
                values = None
                if isinstance(row, dict):
                    try:
                        values = [float(row[k]) for k in ('65', '85', '95', '100')]
                        if not 0 < values[0] < values[1] < values[2] <= values[3]:
                            values = None
                    except Exception:
                        values = None

                _wg_cache()[tank] = {'t': now, 'v': values}

            _wg_save()
            model, payload = _WG['model'], _WG['payload']
            if model is not None and isinstance(payload, dict) and _tank_id(payload) in chunk:
                _send(model, dict(payload))
        except Exception:
            _WG['queue'] = []
            _log.exception('L4mp MoE Extra: Wargaming answer not used')

    finally:
        _wg_more()

    return


def _tank_id(payload):
    try:
        snapshot = payload.get('snapshot')
        if isinstance(snapshot, dict) and snapshot.get('tank_id') is not None:
            return str(snapshot['tank_id'])
        player = BigWorld.player()
        descriptor = getattr(player, 'vehicleTypeDescriptor', None)
        if descriptor is not None:
            return str(descriptor.type.compactDescr)
    except Exception:
        pass

    return


def _drop(self, args):
    try:
        if args.get('kind') == 'target':
            tank = str((self.snapshot or {}).get('tank_id'))
            number = int(args.get('n', 0))
            data = _targets()
            if number in (1, 2, 3, 4):
                data[tank] = number
            else:
                data.pop(tank, None)
            _save_targets()
            self.send()
            return
    except Exception:
        _log.exception('L4mp MoE Extra: target not set')
        return

    return _state['drop'](self, args)


def _manager():
    module = sys.modules.get(_SETTINGS)
    if module is not None:
        return getattr(module, '_manager', None)
    return


def _view():
    manager = _manager()
    data = None
    if manager is not None:
        data = getattr(manager, 'settings', {}).get('moe_view')
    if isinstance(data, dict):
        return _clean(data)
    return dict(_DEFAULT)


def _noop(self, *args, **kwargs):
    return None


def _remember(self, *args, **kwargs):
    _state['bridge'] = self
    return _state['changed'](self, *args, **kwargs)


def _send(self, payload):
    try:
        if isinstance(payload, dict):
            payload['view'] = _view()
            tank = _tank_id(payload)
            payload['target_set'] = _targets().get(tank, 0) if tank else 0
            if payload.get('mode') == 'garage' and isinstance(payload.get('snapshot'), dict):
                payload['peak'] = _remember_peak(tank, payload['snapshot'].get('rating'))
                if tank:
                    _WG['model'], _WG['payload'] = self, dict(payload)
                    values = _wg_values(tank)
                    if values:
                        payload['marks'] = [int(round(x)) for x in values[:3]]
                        payload['mark100'] = int(round(values[3]))
                        payload['source'] = 'Wargaming API'
            if payload.get('mode') == 'battle' and tank:
                known = _wg_known(tank)
                if known:
                    payload['marks'] = [int(round(x)) for x in known[:3]]
                    payload['mark100'] = int(round(known[3]))
            if payload.get('mode') == 'battle' and _state['bridge'] is not None:
                last = getattr(_state['bridge'], 'last', None)
                channels = last.get('channels') if isinstance(last, dict) else None
                if isinstance(channels, dict):
                    payload['channels'] = dict(channels)
    except Exception:
        _log.exception('L4mp MoE Extra: extra data not added')

    return _state['send'](self, payload)


def _save_moe_view(self, data):
    self.settings['moe_view'] = _clean(data)
    return


def _hook_settings():
    module = sys.modules.get(_SETTINGS)
    manager_cls = getattr(module, '_Manager', None) if module is not None else None
    if manager_cls is None or not hasattr(manager_cls, 'SAVERS') or not hasattr(manager_cls, 'panel_data'):
        return False
    manager_cls.SAVERS['moe_view'] = _save_moe_view
    original = manager_cls.panel_data
    _state['panel'] = (manager_cls, original)

    def panel_data(self):
        data = original(self)
        try:
            data['moeView'] = _view()
        except Exception:
            _log.exception('L4mp MoE Extra: moeView not added')

        return data

    manager_cls.panel_data = panel_data
    _state['hooked'] = True
    _log.info('L4mp MoE Extra: settings page hooked')
    return True


def _retry():
    if _state['hooked']:
        return
    _state['tries'] += 1
    if not _hook_settings() and _state['tries'] < 120:
        BigWorld.callback(1.0, _retry)
    elif not _state['hooked']:
        _log.warning('L4mp MoE Extra: L4mp Settings not found; view choice unavailable')
    return


def init():
    if _state['changed'] is not None:
        return
    from gui.mods.mod_l4mp_moe import MoeModel
    try:
        import l4mp_moe_efficiency
        cls = l4mp_moe_efficiency.EfficiencyBridge
        _state['changed'] = cls.changed
        cls.changed = _remember
    except Exception:
        _state['changed'] = _noop

    _state['send'] = MoeModel.send
    MoeModel.send = _send
    from gui.mods.mod_l4mp_moe import GarageController
    _state['drop'] = GarageController.drop
    GarageController.drop = _drop
    _retry()
    _log.info('L4mp MoE Extra 0.5.0 active')
    return


def fini():
    try:
        if _state['changed'] is not None and _state['changed'] is not _noop:
            import l4mp_moe_efficiency
            l4mp_moe_efficiency.EfficiencyBridge.changed = _state['changed']
        if _state['send'] is not None:
            from gui.mods.mod_l4mp_moe import MoeModel
            MoeModel.send = _state['send']
        if _state['drop'] is not None:
            from gui.mods.mod_l4mp_moe import GarageController
            GarageController.drop = _state['drop']
        if _state['panel']:
            _state['panel'][0].panel_data = _state['panel'][1]
    finally:
        _state.update({'drop': None, 'changed': None, 'send': None, 'panel': None, 'hooked': False, 'tries': 0})

    return


