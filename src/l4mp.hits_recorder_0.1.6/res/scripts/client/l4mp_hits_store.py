"""Private local capture snapshots. No network access or other mod data."""
import json
import os

def save(path,data):
    folder=os.path.dirname(path)
    if not os.path.isdir(folder):os.makedirs(folder)
    temporary=path+'.tmp'
    with open(temporary,'wb') as stream:
        stream.write(json.dumps(data,allow_nan=False,ensure_ascii=True).encode('utf-8'))
        stream.flush()
    # Rename only a completed JSON. Capture filenames are generated locally;
    # no file operation uses strings from replay payloads or other players.
    if os.path.isfile(path):os.remove(path)
    os.rename(temporary,path)
