#!/usr/bin/env python3
"""Line up the registration entries (regparse.py output) of several builds.

    python -I regcmp.py --ref E146.txt --alt PORT.txt E147.txt E143.txt [--changed] [--key d1,a1,args]

--changed: only entries where the first --alt file (the patched build of the same
base as --ref) differs from --ref; for each, look the entry up in every other build
by key (d1, a1, the five stack words) and print the d0 / first stack word there.
"""
import argparse
import re
import sys


def load(path):
    out = []
    for ln in open(path, encoding='utf-8'):
        ln = ln.strip().replace('   ?', '?')
        m = re.match(r'(0x[0-9a-f]+) fn=(\S+) a0=(\S+) d0=(\S+) d1=(\S+) a1=(\S+) d2=(\S+) d3=(\S+) a2=(\S+) a3=(\S+) \| (.*)', ln)
        if not m:
            continue
        out.append(dict(addr=m.group(1), fn=m.group(2), a0=m.group(3), d0=m.group(4), d1=m.group(5), a1=m.group(6),
                        args=tuple(m.group(11).split())))
    return out


def key(e, n=5):
    return (e['d1'], e['a1'], e['args'][:n])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ref', required=True)
    ap.add_argument('--alt', nargs='+', required=True)
    ap.add_argument('--changed', action='store_true')
    ap.add_argument('--nargs', type=int, default=5, help='stack words that belong to the key')
    a = ap.parse_args()
    ref = load(a.ref)
    alts = [load(p) for p in a.alt]
    names = [p.split('/')[-1].replace('reg-', '').replace('.txt', '') for p in a.alt]
    if not a.changed:
        return
    pat, others = alts[0], alts[1:]
    assert len(pat) == len(ref), (len(pat), len(ref))
    for p, r in zip(pat, ref):
        if (p['d0'], p['args'], p['d1'], p['a1'], p['a0']) == (r['d0'], r['args'], r['d1'], r['a1'], r['a0']):
            continue
        k = key(r, a.nargs)
        print(f"REF {r['addr']} d0={r['d0']} s0={r['args'][0] if r['args'] else '?'} -> PATCHED {p['d0']} s0={p['args'][0] if p['args'] else '?'}   key d1={r['d1']} a1={r['a1']} args={' '.join(r['args'][:a.nargs])}")
        for name, o in zip(names[1:], others):
            hits = [e for e in o if key(e, a.nargs) == k]
            print(f"      {name:<5}: " + (' | '.join(f"{e['addr']} d0={e['d0']} s0={e['args'][0] if e['args'] else '?'}" for e in hits) or 'no hit'))


if __name__ == '__main__':
    main()
