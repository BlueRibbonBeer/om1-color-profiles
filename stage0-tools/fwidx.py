"""Function index and cross-build shape matcher over the instruction tables (stage 0; read-only).

An image's table comes from stage0-tools/tokenize.py over its whole-image objdump dump (WSL /root/s0/<img>.tbl, read
here through \\\\wsl.localhost).  Addresses are run-time (base 0x60021020 for all three bodies; E143's is its
disassembly notation + 0x10021020).  "Function entry" = an address some call names; a function runs from its entry to
the next entry (compiler output: a call target is a function's first instruction; a jump table or padding after the
last ret is counted in).

    python fwidx.py <img> entry  <addr> [...]          the entry holding each address, its size, its callers' count
    python fwidx.py <img> callers <fn> [...]           the call sites of each function, with the entry holding each site
    python fwidx.py <img> func <entry> [-n N]          a function: extent, the calls it makes (with their callers' counts),
                                                      the branches out of it, its first N instructions (shape) and the ids it names
    python fwidx.py <img> shape <ref-img> <entry> [...]   the ref function's counterpart(s) in <img>, by instruction shape
img: e146 | e146cp2 (same code as e146: the table is e146's) | e147 | e143
"""
import bisect
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WSL = r'\\wsl.localhost\Ubuntu\srv\s0'
OMS = os.path.dirname(HERE)
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])
BASE = 0x60021020
BINS = {'e146': os.path.join(OMS, 'out-fs1', 'e143port-patched.bin'), 'e146cp2': os.path.join(OMS, 'out-fs1', 'e14p-cp2-main.bin'),
        'e147': os.path.join(OMS, 'e147', 'blk00000000.OE.0100.bin'), 'e143': os.path.join(WSL, 'e143.bin')}
CALL, JMP, BRA = 0x1C0D, 0x2C00, 0x2D00


class Img:
    def __init__(self, name):
        self.name = name
        self.t = np.fromfile(os.path.join(WSL, ('e146' if name == 'e146cp2' else name) + '.tbl'), dtype=REC)
        self.a = self.t['addr']
        self.img = open(BINS[name], 'rb').read()
        c = np.flatnonzero(self.t['kind'] == 1)
        self.call_at, self.call_to = self.a[c], self.t['target'][c]
        self.entries = np.unique(self.call_to)
        self.ncallers = {int(f): int(n) for f, n in zip(*np.unique(self.call_to, return_counts=True))}
        j = np.flatnonzero(self.t['kind'] == 2)
        self.jmp_at, self.jmp_to = self.a[j], self.t['target'][j]
        self._tok = None

    # -- addresses ---------------------------------------------------------------------------------------------
    def off(self, addr):
        return addr - BASE

    def index(self, addr):
        """the instruction at addr, or -1"""
        i = int(np.searchsorted(self.a, addr))
        return i if i < len(self.a) and int(self.a[i]) == addr else -1

    def entry(self, addr):
        """the function entry at or below addr (None below the first)"""
        k = bisect.bisect_right(self.entries, addr) - 1
        return int(self.entries[k]) if k >= 0 else None

    def entry_info(self, addr):
        e = self.entry(addr)
        if e is None:
            return None
        k = bisect.bisect_right(self.entries, e)
        nxt = int(self.entries[k]) if k < len(self.entries) else BASE + len(self.img)
        return e, nxt - e, self.ncallers.get(e, 0)

    def callers(self, fn):
        s = np.flatnonzero(self.call_to == fn)
        return [int(x) for x in self.call_at[s]]

    def jumps_in(self, fn):
        """other functions this one jumps to (tail calls / switch tables' dispatches): {target: [sites]}"""
        i0, i1 = self.index(fn), self.next_entry(fn)
        out = {}
        if i0 < 0 or i1 is None:
            return out
        m = (self.jmp_at >= fn) & (self.jmp_at < i1)
        for at, to in zip(self.jmp_at[m], self.jmp_to[m]):
            if not (fn <= to < i1):
                out.setdefault(int(to), []).append(int(at))
        return out

    def next_entry(self, e):
        k = bisect.bisect_right(self.entries, e)
        return int(self.entries[k]) if k < len(self.entries) else BASE + len(self.img)

    def func(self, e):
        """the instructions of the function at entry e"""
        i0 = self.index(e)
        if i0 < 0:
            return None
        i1 = int(np.searchsorted(self.a, self.next_entry(e)))
        return self.t[i0:i1]

    def calls_in(self, e):
        i1 = self.next_entry(e)
        m = (self.call_at >= e) & (self.call_at < i1)
        return [(int(at), int(to)) for at, to in zip(self.call_at[m], self.call_to[m])]

    # -- shape -------------------------------------------------------------------------------------------------
    def tokens(self):
        """per instruction: opcode shape without immediates (calls -> CALL, jumps -> JMP, conditional branches keep their condition)"""
        if self._tok is not None:
            return self._tok
        t = self.t
        b0, b1 = t['b0'].astype(np.int64), t['b1'].astype(np.int64)
        pre = b0 >= 0xF0
        tok = np.where(pre, b0 | (b1 << 8), b0)
        kind = t['kind']
        tok = np.where(kind == 1, CALL, tok)
        j = kind == 2
        cond = np.where((b0 >= 0xC0) & (b0 <= 0xCA), 0x2000 | (b0 - 0xC0), 0x2000 | (b1 & 0x0F))
        tok = np.where(j, np.where(pre | (b0 >= 0xC0) & (b0 <= 0xCA), cond, JMP), tok)
        self._tok = tok.astype(np.int64)
        return self._tok

    def func_tokens(self, e):
        f = self.func(e)
        if f is None:
            return None
        i0 = self.index(e)
        return self.tokens()[i0:i0 + len(f)]


class Ref:
    """a function of a reference body and its shape"""
    def __init__(self, img, e):
        self.img, self.e = img, e
        self.tok = img.func_tokens(e)
        self.size = img.next_entry(e) - e


def find(img, tok, K=None):
    """indices in img.tokens() where the token sequence `tok` (its first K tokens) occurs"""
    T = img.tokens()
    K = min(K or 16, len(tok))
    if K == 0:
        return []
    base = np.uint64(0x100000001B3)
    h = np.zeros(len(T) - K + 1, dtype=np.uint64)
    for j in range(K):
        h = h * base + T[j:len(T) - K + 1 + j].astype(np.uint64)
    hp = np.uint64(0)
    for x in tok[:K]:
        hp = hp * base + np.uint64(int(x))
    cand = np.flatnonzero(h == hp)
    return [int(i) for i in cand if np.array_equal(T[i:i + K], tok[:K])]


def score(a, b):
    """share of equal tokens over the shorter of the two, and the length ratio"""
    n = min(len(a), len(b))
    if n == 0:
        return 0.0, 0.0
    return float(np.mean(a[:n] == b[:n])), len(b) / len(a)


def shape(ref, img, e, K=16, maxc=40):
    """counterparts in img of the function at ref's entry e: [(entry, share, ratio)] best first"""
    tok = ref.func_tokens(e)
    if tok is None or len(tok) == 0:
        return []
    out = []
    for i in find(img, tok, K):
        f = img.entry(int(img.a[i]))
        if f is None:
            continue
        t2 = img.func_tokens(f)
        s, r = score(tok, t2)
        out.append((f, s, r))
    out.sort(key=lambda x: (-x[1], -min(x[2], 1 / x[2])))
    return out[:maxc]


# -- ids named by a function's bytes (the forms of fwscan.py) ---------------------------------------------------------
def ids_in_bytes(img, lo, hi, ids=None):
    """{id: [(addr, form)]} for mov/cmp imm8/imm16 of an id in [0, 2200] inside img[lo:hi] (runtime addresses)"""
    b = img[lo - BASE:hi - BASE]
    out = {}
    for o in range(len(b) - 3):
        op = b[o]
        v = form = None
        if op in (0x2c, 0x2d, 0x2e, 0x2f, 0x24, 0x25, 0x26, 0x27):
            v, form = struct.unpack_from('<H', b, o + 1)[0], 'mov imm16,%s' % ('d%d' % (op - 0x2c) if op < 0x28 else 'a%d' % (op - 0x24))
        elif op == 0xFA and b[o + 1] in (0xC0, 0xC8, 0xC9, 0xCA, 0xCB):
            v, form = struct.unpack_from('<H', b, o + 2)[0], ('add' if b[o + 1] == 0xC0 else 'cmp') + ' imm16,d%d' % (b[o + 1] - 0xC8)
        elif op in (0x80, 0x85, 0x8A, 0x8F):
            v, form = b[o + 1], 'mov imm8,d%d' % ((op - 0x80) // 5)
        elif op in (0xA0, 0xA5, 0xAA, 0xAF):
            v, form = b[o + 1], 'cmp imm8,d%d' % ((op - 0xA0) // 5)
        if v is not None and (ids is None or v in ids) and v >= 100:
            out.setdefault(v, []).append((lo + o, form))
    return out


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return
    img, cmd, args = Img(argv[0]), argv[1], argv[2:]
    if cmd == 'entry':
        for x in args:
            e = img.entry_info(int(x, 16))
            print('%s: entry %s size %s callers %s' % (x, '0x%08x' % e[0] if e else None, e[1] if e else None, e[2] if e else None))
    elif cmd == 'callers':
        for x in args:
            fn = int(x, 16)
            sites = img.callers(fn)
            print('%08x: %d call sites' % (fn, len(sites)))
            by = {}
            for s in sites:
                by.setdefault(img.entry(s), []).append(s)
            for f, ss in sorted(by.items(), key=lambda kv: -len(kv[1])):
                fi = img.entry_info(f) if f is not None else None
                print('   from %s (%s, %d callers of its own): %s' % ('0x%08x' % f if f is not None else 'no entry', 'size %d' % fi[1] if fi else '', fi[2] if fi else 0,
                                                                 ', '.join('0x%x' % s for s in sorted(ss)[:12]) + (' ...' if len(ss) > 12 else '')))
    elif cmd == 'func':
        n = 40
        if '-n' in args:
            n = int(args[args.index('-n') + 1])
            args = args[:args.index('-n')]
        for x in args:
            e = int(x, 16)
            f = img.func(e)
            if f is None:
                print('%08x: no instruction at this address' % e)
                continue
            end = int(f['addr'][-1]) + int(f['len'][-1])
            print('== %s entry 0x%08x: %d instructions, code 0x%x..0x%x (%d B), extent to 0x%x, %d callers' % (
                img.name, e, len(f), e, end, end - e, img.next_entry(e), img.ncallers.get(e, 0)))
            ci = img.calls_in(e)
            tg = {}
            for at, to in ci:
                tg.setdefault(to, []).append(at)
            print('   calls: ' + '; '.join('0x%x x%d (%d callers)' % (to, len(a), img.ncallers.get(to, 0)) for to, a in sorted(tg.items())))
            jo = img.jumps_in(e)
            if jo:
                print('   jumps out: ' + '; '.join('0x%x <- %s' % (to, ','.join('0x%x' % s for s in a[:4])) for to, a in sorted(jo.items())))
            ids = ids_in_bytes(img.img, e, end)
            if ids:
                print('   ids named: ' + ', '.join('%d%s' % (i, '' if len(a) == 1 else 'x%d' % len(a)) for i, a in sorted(ids.items())))
            import subprocess
            if n:
                subprocess.run([sys.executable, '-I', os.path.join(HERE, 'fwdis.py'), img.name, hex(e), hex(min(end - e, 4096)), '--ids'])
    elif cmd == 'shape':
        ref = Img(args[0])
        for x in args[1:]:
            e = int(x, 16)
            tok = ref.func_tokens(e)
            if tok is None:
                print('%08x: no instruction at this address in %s' % (e, ref.name))
                continue
            m = shape(ref, img, e)
            print('== %s 0x%08x (%d tokens, %d callers) -> %s: %d candidate(s)' % (ref.name, e, len(tok), ref.ncallers.get(e, 0), img.name, len(m)))
            for f, s, r in m[:6]:
                print('   0x%08x  share %.3f  len ratio %.2f  (%d instructions, %d callers)' % (f, s, r, len(img.func(f)), img.ncallers.get(f, 0)))


if __name__ == '__main__':
    main(sys.argv[1:])
