"""Arm memory probes on a halted session, send inputs, run, and summarise which code accessed the ranges.

    python trace_step.py <port> <token> <addr:len:kind,...> "<input;input;...>" [min_hits]
      kind: r | w | rw.   inputs: key:<id> | sub:<n> | main:<n> | wait:<s>
The probes are logging only (nothing of the run changes). Prints, per pc and range, the number of hits,
the span of addresses and the first hit's registers.
"""
import collections
import json
import sys
import time

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import om

port, token = int(sys.argv[1]), sys.argv[2]
ranges = [tuple(x for x in item.split(':')) for item in sys.argv[3].split(',')]
inputs = sys.argv[4].split(';')
min_hits = int(sys.argv[5]) if len(sys.argv) > 5 else 1
c = om.Client(port, token)
names = ['%s/%s' % (hex(int(a, 16)), k) for a, n, k in ranges]


def rname(a):
    for i, (lo, n, k) in enumerate(ranges):
        if int(lo, 16) <= a < int(lo, 16) + int(n):
            return i
    return -1


c.settle()
st = c.dbg({'op': 'state'})
assert st.get('ok') and st.get('state') == 'running', st
c.dbg({'op': 'probe', 'mem': [{'addr': '0x%x' % int(a, 16), 'len': int(n), 'kind': k} for a, n, k in ranges]})
hits = []
try:
    for act in inputs:
        if act.startswith('wait:'):
            r = c.dbg({'op': 'cont', 'maxMs': int(float(act[5:]) * 1000)})
        else:
            if act.startswith('key:'):
                c.inp({'type': 'key', 'id': act[4:], 'action': 'down'})
                r = c.dbg({'op': 'cont', 'maxMs': 250})
                c.inp({'type': 'key', 'id': act[4:], 'action': 'up'})
                r = c.dbg({'op': 'cont', 'maxMs': 2500})
            else:
                c.dial('sub' if act.startswith('sub:') else 'main', int(act.split(':')[1]))
                r = c.dbg({'op': 'cont', 'maxMs': 3000})
            if not r.get('ok'):
                print('cont refused:', json.dumps(r)[:300])
                break
            if r.get('stop') != 'halt':
                print('stop:', json.dumps(r)[:300])
                break
        h = c.dbg({'op': 'hits', 'limit': 10000})
        hits += h['hits']
        if h.get('dropped'):
            print('  (%s: %d hits kept, %d dropped)' % (act, len(h['hits']), h['dropped']))
finally:
    try:
        c.dbg({'op': 'probe'})
        c.dbg({'op': 'resume'})
    except Exception as e:
        print('cleanup:', e)
s = c.status()
print('phase=%s state=%s error=%s  hits=%d' % (s.get('phase'), (((s.get('last') or {}).get('record') or {}).get('state_after') or '?')[6:], json.dumps(s.get('error'))[:120], len(hits)))
by = collections.OrderedDict()
for h in hits:
    k = (h['pc'], h['range'])
    d = by.setdefault(k, {'n': 0, 'min': int(h['addr'], 16), 'max': int(h['addr'], 16), 'first': h, 'dirs': set(), 'sizes': set()})
    a = int(h['addr'], 16)
    d['n'] += 1; d['min'] = min(d['min'], a); d['max'] = max(d['max'], a); d['dirs'].add(h['dir']); d['sizes'].add(h['size'])
import os
dump = set(os.environ.get('TRACE_DUMP', '').split(','))      # pcs whose every hit is printed
for h in hits:
    if h['pc'] in dump:
        print('   %s %s addr=%s value=%s size=%s d0=%s d1=%s d2=%s d3=%s a0=%s a1=%s a2=%s a3=%s' % (
            h['pc'], h['dir'], h['addr'], h['value'], h['size'], h['regs'].get('d0'), h['regs'].get('d1'), h['regs'].get('d2'), h['regs'].get('d3'),
            h['regs'].get('a0'), h['regs'].get('a1'), h['regs'].get('a2'), h['regs'].get('a3')))
for (pc, rg), d in by.items():
    if d['n'] < min_hits:
        continue
    f = d['first']
    print('pc=%s %-26s n=%-5d %s%s  d0=%s d1=%s d2=%s d3=%s a0=%s a1=%s a2=%s a3=%s' % (
        pc, names[rg] + ' ' + ''.join(sorted(d['dirs'])), d['n'], hex(d['min']), d['max'] != d['min'] and '..' + hex(d['max']) or '',
        f['regs'].get('d0'), f['regs'].get('d1'), f['regs'].get('d2'), f['regs'].get('d3'),
        f['regs'].get('a0'), f['regs'].get('a1'), f['regs'].get('a2'), f['regs'].get('a3')))
