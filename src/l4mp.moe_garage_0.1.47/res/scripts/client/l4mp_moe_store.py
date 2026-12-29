"""Account-scoped own MoE state, with last-good recovery. Python 2.7."""
import hashlib
import json
import os
import shutil


def write_json(path, data):
    folder = os.path.dirname(path)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    temporary = path + '.tmp'
    with open(temporary, 'wb') as stream:
        stream.write(json.dumps(data, allow_nan=False, sort_keys=True).encode('utf-8'))
        stream.flush()
        os.fsync(stream.fileno())
    existed = os.path.isfile(path)
    if existed:
        # A corrupt primary must not replace its usable recovery copy.
        try:
            with open(path, 'rb') as stream:
                old = json.load(stream)
            if isinstance(old, dict):
                shutil.copyfile(path, path + '.bak')
        except (ValueError, TypeError):
            pass
        os.remove(path)
    try:
        os.rename(temporary, path)
    except Exception:
        if existed and not os.path.isfile(path) and os.path.isfile(path + '.bak'):
            shutil.copyfile(path + '.bak', path)
        raise


class Store(object):
    def __init__(self, folder, account):
        digest = hashlib.sha256(str(int(account)).encode('ascii')).hexdigest()[:20]
        self.path = os.path.join(folder, 'moe_' + digest + '.json')
        self.data = self.read()

    def read(self):
        for path in (self.path, self.path + '.bak'):
            try:
                with open(path, 'rb') as stream:
                    candidate = json.load(stream)
                if (isinstance(candidate, dict) and
                        isinstance(candidate.get('positions'), dict) and
                        isinstance(candidate.get('ratings'), dict)):
                    return candidate
            except (IOError, ValueError, TypeError):
                pass
        return {'positions': {}, 'ratings': {}}

    def save_position(self, view, position):
        latest = self.read()
        latest['positions'][view] = position
        write_json(self.path, latest)
        self.data['positions'] = latest['positions']

    def save_rating(self, tank_id, rating):
        latest = self.read()
        latest['ratings'][tank_id] = rating
        write_json(self.path, latest)
        self.data['ratings'].update(latest['ratings'])
