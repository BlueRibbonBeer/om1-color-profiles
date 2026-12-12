#!/usr/bin/env python3
"""Compare how two om-emu instances' firmwares identify the physical controls.

    python -I keymap.py PORT TOKEN PORT TOKEN [...] [--out FILE]

Each control of /api/controls carries `uiin` = how the firmware reports that key to its GUI
(group / byte / bit / code). Controls are lined up by id; a table shows for each control what
every given firmware uses, marking the ones where they disagree.
"""
import json
import sys
import urllib.request
from pathlib import Path

args = sys.argv[1:]
out = None
if '--out' in args:
    i = args.index('--out')
    out = args[i + 1]
    args = args[:i] + args[i + 2:]
pairs = [(int(args[i]), args[i + 1]) for i in range(0, len(args), 2)]
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def controls(port, token):
    q = urllib.request.Request(f'http://127.0.0.1:{port}/api/controls', headers={'x-token': token})
    with op.open(q, timeout=60) as r:
        return json.loads(r.read())


def key_of(c):
    u = c.get('uiin') or {}
    return (u.get('code'), u.get('group'), u.get('byte'), u.get('bit'))


names = [f'{p}' for p, _ in pairs]
tables = []
for p, t in pairs:
    cs = controls(p, t)
    tables.append({c['id']: c for c in cs})
ids = []
for tb in tables:
    for k in tb:
        if k not in ids:
            ids.append(k)
lines = []
same = diff = missing = 0
for k in ids:
    row = [tb.get(k) for tb in tables]
    keys = [key_of(c) if c else None for c in row]
    if any(c is None for c in row):
        missing += 1
        tag = 'only'
    elif all(x == keys[0] for x in keys):
        same += 1
        tag = ''
    else:
        diff += 1
        tag = 'DIFF'
    cells = []
    for c in row:
        if c is None:
            cells.append('-'.ljust(34))
        else:
            u = c.get('uiin') or {}
            ev = (c.get('ev') or [None])[0]
            cells.append(f"{str(u.get('code'))}/{u.get('group')}/{u.get('byte')}/{u.get('bit')} {str(ev)[:22]}".ljust(34))
    name = next((c.get('name') for c in row if c), '')
    lines.append(f"{tag:<5}{k:<14}" + ' | '.join(cells) + f" | {str(name)[:40]}")
text = 'controls: ' + ', '.join(names) + '\n'
text += f'shared controls: {same} with the same uiin code, {diff} with different ones, {missing} known to one build only\n'
text += 'columns: code/group/byte/bit  event ;\n' + '\n'.join(lines) + '\n'
print(text)
if out:
    Path(out).write_text(text, encoding='utf-8')
