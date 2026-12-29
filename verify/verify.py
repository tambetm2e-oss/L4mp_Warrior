# -*- coding: utf-8 -*-
# L4mp source verification. Run with Python 2.7 (the game's own interpreter version).
#
# For every .pyc inside every L4mp wotmod in ..\mods this script finds the matching .py in
# ..\src\<wotmod name>\<same path>.py, compiles it with Python 2.7 and compares the result with
# the compiled file. The comparison ignores only the file name and line numbers; everything
# else must be identical: bytecode, names, constants, flags, nested functions.
# It only READS files. Nothing is installed, changed or downloaded.
from __future__ import print_function
import sys, os, zipfile, marshal, imp, hashlib, io

if sys.version_info[:2] != (2, 7):
    sys.exit('Python 2.7 is required (found %s)' % sys.version.split()[0])

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MODS = os.path.join(ROOT, 'mods')
SRC = os.path.join(ROOT, 'src')
THIRD_PARTY = ('net.openwg.gameface',)     # not ours, unmodified, no source here


def sig(code):
    consts = []
    for c in code.co_consts:
        if hasattr(c, 'co_code'):
            consts.append(('code', sig(c)))
        else:
            consts.append((type(c).__name__, repr(c)))
    return (code.co_name, code.co_argcount, code.co_flags, code.co_code, tuple(code.co_names),
            tuple(code.co_varnames), tuple(code.co_freevars), tuple(code.co_cellvars), tuple(consts))


def main():
    lines = []
    total = ok = 0
    alt_total = alt_ok = 0     # optional colour variant of the HP bars (.std), counted separately
    seen = set()
    for name in sorted(os.listdir(MODS)):
        if not name.endswith('.wotmod'):
            continue
        stem = name[:-len('.wotmod')]
        if stem.startswith(THIRD_PARTY):
            lines.append('SKIP (third-party, unmodified): ' + name)
            continue
        path = os.path.join(MODS, name)
        z = zipfile.ZipFile(path)
        if z.testzip() is not None:
            lines.append('BAD ZIP ' + name)
            continue
        lines.append(name)
        for entry in sorted(z.namelist()):
            if not entry.endswith('.pyc'):
                continue
            raw = z.read(entry)
            alt = stem.endswith('.std')
            if alt:
                alt_total += 1
            else:
                total += 1
            fn = os.path.join(SRC, stem, entry[:-1].replace('/', os.sep))
            if raw[:4] != imp.get_magic():
                lines.append('  FAIL (not a Python 2.7 pyc) ' + entry)
                continue
            if not os.path.isfile(fn):
                lines.append('  FAIL (no source) ' + entry)
                continue
            with io.open(fn, 'rb') as f:
                data = f.read().replace(b'\r\n', b'\n').replace(b'\r', b'\n')
            if not data.endswith(b'\n'):
                data += b'\n'
            try:
                same = sig(compile(data, entry[:-1], 'exec')) == sig(marshal.loads(raw[8:]))
            except Exception as e:
                same = False
                lines.append('  ERROR %s: %s' % (entry, e))
            if alt:
                alt_ok += int(same)
            else:
                ok += int(same)
            lines.append(('  OK   ' if same else '  FAIL ') + entry)
    lines.append('')
    lines.append('RESULT: %d of %d compiled L4mp files match their source' % (ok, total))
    lines.append('Optional HP colour variant (l4mp.hp_*.std): %d of %d match' % (alt_ok, alt_total))
    out = '\n'.join(lines) + '\n'
    with io.open(os.path.join(HERE, 'verify-report.txt'), 'w', encoding='utf-8') as f:
        f.write(out.decode('utf-8') if isinstance(out, bytes) else out)
    print(out)
    return 0 if ok == total and alt_ok == alt_total and total > 0 else 1


if __name__ == '__main__':
    sys.exit(main())
