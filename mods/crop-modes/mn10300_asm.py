#!/usr/bin/env python3
"""Minimal pure-Python two-pass MN10300/AM33 assembler for om1-color-mod crop-modes.

Emits (code_bytes, symbols, relocs) where relocs is a list of [offset, kind]
matching om1-color-mod's relocation format:
  - kind = 1  (R_MN10300_32): absolute 32-bit address inside .text cave
  - kind = -1 (R_MN10300_PCREL32): PC-relative 32-bit offset to external target
"""
import struct

D_REGS = {'d0': 0, 'd1': 1, 'd2': 2, 'd3': 3}
A_REGS = {'a0': 0, 'a1': 1, 'a2': 2, 'a3': 3}

REG_MASK = {
    'd2': 0x80,
    'd3': 0x40,
    'a2': 0x20,
    'a3': 0x10,
    'd0': 0x08,
    'd1': 0x04,
    'a0': 0x02,
    'a1': 0x01,
}


def encode_regmask(regs):
    m = 0
    for r in regs:
        r = r.strip().lower()
        if r:
            m |= REG_MASK[r]
    return m


class Assembler:
    def __init__(self, base_addr=0x60315000):
        self.base_addr = base_addr
        self.ops = []
        self.labels = {}
        self._local_labels = set()
        self.num_labels = {}
        self.relocs = []

    def define(self, name, value):
        """Define an external symbol or constant."""
        self.labels[name] = value

    def label(self, name):
        if isinstance(name, int) or (isinstance(name, str) and name.isdigit()):
            self.ops.append(('numlabel', int(name)))
        else:
            self.ops.append(('label', name))

    def align(self, n):
        self.ops.append(('align', n))

    def db(self, *vals):
        self.ops.append(('raw', bytes(v & 0xff for v in vals)))

    def dh(self, *vals):
        self.ops.append(('raw', b''.join(struct.pack('<H', v & 0xffff) for v in vals)))

    def dw(self, *vals):
        for v in vals:
            self.ops.append(('dw', v))

    def space(self, n, fill=0):
        self.ops.append(('raw', bytes([fill]) * n))

    def asciz(self, s):
        self.ops.append(('raw', s.encode('ascii') + b'\x00'))

    def emit(self, mnem, *args):
        self.ops.append(('insn', mnem.lower(), args))

    def _resolve(self, expr, cur_off, pass_no):
        if isinstance(expr, int):
            return expr, False, False
        if isinstance(expr, tuple) and len(expr) == 3 and expr[0] == '+':
            v, is_ext, is_int = self._resolve(expr[1], cur_off, pass_no)
            return v + expr[2], is_ext, is_int
        if isinstance(expr, str):
            if expr.endswith('f') and expr[:-1].isdigit():
                if pass_no == 1:
                    return self.base_addr + cur_off, False, True
                n = int(expr[:-1])
                for off in self.num_labels.get(n, []):
                    if off > cur_off:
                        return self.base_addr + off, False, True
                raise ValueError(f'Unresolved forward label {expr} at 0x{cur_off:x}')
            if expr.endswith('b') and expr[:-1].isdigit():
                if pass_no == 1:
                    return self.base_addr + cur_off, False, True
                n = int(expr[:-1])
                for off in reversed(self.num_labels.get(n, [])):
                    if off <= cur_off:
                        return self.base_addr + off, False, True
                raise ValueError(f'Unresolved backward label {expr} at 0x{cur_off:x}')
            if expr in self.labels:
                v = self.labels[expr]
                if expr in self._local_labels:
                    return self.base_addr + v, False, True
                return v, True, False
            if pass_no == 1:
                return self.base_addr + cur_off, False, True
            raise ValueError(f'Unknown symbol {expr!r}')
        raise ValueError(f'Bad expr {expr!r}')

    def _encode_insn(self, mnem, args, cur_off, pass_no):
        pc = self.base_addr + cur_off

        if mnem == 'nop':
            return b'\xcb'
        if mnem == 'clr':
            return bytes([D_REGS[args[0]] << 2])
        if mnem == 'inc':
            return bytes([0x40 + (D_REGS[args[0]] << 2)])
        if mnem == 'asl2':
            return bytes([0x54 + D_REGS[args[0]]])
        if mnem == 'exthu':
            return bytes([0x1c + D_REGS[args[0]]])
        if mnem == 'retf':
            regs, frame = args
            return bytes([0xde, encode_regmask(regs), frame & 0xff])
        if mnem == 'ret':
            regs, frame = args
            return bytes([0xdf, encode_regmask(regs), frame & 0xff])

        if mnem in ('bra', 'beq', 'bne', 'bcs', 'bcc', 'bls'):
            cc_map = {'bra': 0xca, 'beq': 0xc8, 'bne': 0xc9, 'bcs': 0xc2, 'bcc': 0xc3, 'bls': 0xc7}
            tgt, _, _ = self._resolve(args[0], cur_off, pass_no)
            rel = tgt - pc
            if pass_no == 1:
                return b'\x00\x00'
            assert -128 <= rel <= 127, f'{mnem} {args[0]} out of rel8 range: {rel} at 0x{cur_off:x}'
            return struct.pack('<Bb', cc_map[mnem], rel)

        if mnem == 'jmp':
            if args[0] == '(a0)':
                return b'\xf0\xf4'
            tgt, is_ext, _ = self._resolve(args[0], cur_off, pass_no)
            rel = tgt - pc
            if pass_no == 2 and is_ext:
                self.relocs.append([cur_off + 1, -1])
            return b'\xdc' + struct.pack('<i', rel)

        if mnem == 'call':
            tgt_expr, regs, frame = args
            tgt, is_ext, _ = self._resolve(tgt_expr, cur_off, pass_no)
            rel = tgt - pc
            if pass_no == 2 and is_ext:
                self.relocs.append([cur_off + 1, -1])
            return b'\xdd' + struct.pack('<iBB', rel, encode_regmask(regs), frame & 0xff)

        if mnem == 'add':
            src, dst = args
            if isinstance(src, int):
                if dst in D_REGS:
                    d = D_REGS[dst]
                    if -128 <= src <= 127:
                        return struct.pack('<Bb', 0x28 + d, src)
                    if -32768 <= src <= 32767:
                        return struct.pack('<BBh', 0xfa, 0xc0 + d, src)
                    return b'\xfc' + struct.pack('<Bi', 0xc0 + d, src)
                if dst in A_REGS:
                    a = A_REGS[dst]
                    if -128 <= src <= 127:
                        return struct.pack('<Bb', 0x20 + a, src)
                    if -32768 <= src <= 32767:
                        return struct.pack('<BBh', 0xfa, 0xd0 + a, src)
                    return b'\xfc' + struct.pack('<Bi', 0xd0 + a, src)
            if src in D_REGS and dst in A_REGS:
                return bytes([0xf1, 0x60 + (D_REGS[src] << 2) + A_REGS[dst]])
            if src in D_REGS and dst in D_REGS:
                return bytes([0xe0 + (D_REGS[src] << 2) + D_REGS[dst]])

        if mnem == 'sub':
            src, dst = args
            if src in D_REGS and dst in D_REGS:
                return bytes([0xf1, 0x00 + (D_REGS[src] << 2) + D_REGS[dst]])

        if mnem == 'cmp':
            src, dst = args
            if isinstance(src, int) and dst in D_REGS:
                if -128 <= src <= 127:
                    return struct.pack('<Bb', 0xa0 + D_REGS[dst], src)
                return b'\xfc' + struct.pack('<Bi', 0xc8 + D_REGS[dst], src)
            if src in D_REGS and dst in D_REGS:
                assert src != dst
                return bytes([0xa0 + (D_REGS[src] << 2) + D_REGS[dst]])

        if mnem == 'mul':
            s, d = D_REGS[args[0]], D_REGS[args[1]]
            return bytes([0xf2, 0x40 + (s << 2) + d])

        if mnem == 'and':
            src, dst = args
            if isinstance(src, int) and dst in D_REGS:
                assert 0 <= src <= 255
                return struct.pack('<BB', 0xf8, 0xe0 + D_REGS[dst]) + bytes([src])

        if mnem == 'mov':
            src, dst = args
            if isinstance(src, int) and dst in D_REGS:
                d = D_REGS[dst]
                if -128 <= src <= 127:
                    return struct.pack('<Bb', 0x80 + d, src)
                if -32768 <= src <= 32767:
                    return struct.pack('<Bh', 0x2c + d, src)
                return b'\xfc' + struct.pack('<BI', 0xcc + d, src & 0xffffffff)
            if isinstance(src, int) and dst in A_REGS:
                a = A_REGS[dst]
                if 0 <= src <= 255:
                    return struct.pack('<BB', 0x90 + a, src)
                if 0 <= src <= 65535:
                    return struct.pack('<BH', 0x24 + a, src)
                return b'\xfc' + struct.pack('<BI', 0xdc + a, src & 0xffffffff)
            if isinstance(src, str) and src not in D_REGS and src not in A_REGS and src != 'mdr':
                val, is_ext, is_int = self._resolve(src, cur_off, pass_no)
                if dst in D_REGS:
                    if pass_no == 2 and is_int:
                        self.relocs.append([cur_off + 2, 1])
                    return b'\xfc' + struct.pack('<BI', 0xcc + D_REGS[dst], val & 0xffffffff)
                if dst in A_REGS:
                    if pass_no == 2 and is_int:
                        self.relocs.append([cur_off + 2, 1])
                    return b'\xfc' + struct.pack('<BI', 0xdc + A_REGS[dst], val & 0xffffffff)
            if src in D_REGS and dst in D_REGS:
                assert src != dst
                return bytes([0x80 + (D_REGS[src] << 2) + D_REGS[dst]])
            if src in A_REGS and dst in D_REGS:
                return bytes([0xf1, 0xd0 + (A_REGS[src] << 2) + D_REGS[dst]])
            if src in D_REGS and dst in A_REGS:
                return bytes([0xf1, 0xe0 + (D_REGS[src] << 2) + A_REGS[dst]])
            if src in A_REGS and dst in A_REGS:
                assert src != dst
                return bytes([0x90 + (A_REGS[src] << 2) + A_REGS[dst]])
            if src in D_REGS and dst == 'mdr':
                return bytes([0xf2, 0xf2 + (D_REGS[src] << 2)])
            if isinstance(src, tuple) and len(src) == 2 and src[1] == 'sp':
                off8 = src[0]
                assert 0 <= off8 <= 255
                if dst in D_REGS:
                    return struct.pack('<BB', 0x58 + D_REGS[dst], off8)
                if dst in A_REGS:
                    return struct.pack('<BB', 0x5c + A_REGS[dst], off8)
            if isinstance(dst, tuple) and len(dst) == 2 and dst[1] == 'sp':
                off8 = dst[0]
                assert 0 <= off8 <= 255
                if src in D_REGS:
                    return struct.pack('<BB', 0x42 + (D_REGS[src] << 2), off8)
                if src in A_REGS:
                    return struct.pack('<BB', 0x43 + (A_REGS[src] << 2), off8)
            if isinstance(src, tuple) and len(src) == 1 and src[0] in A_REGS:
                a = A_REGS[src[0]]
                if dst in D_REGS:
                    return bytes([0x70 + (D_REGS[dst] << 2) + a])
                if dst in A_REGS:
                    return bytes([0xf0, 0x00 + (A_REGS[dst] << 2) + a])
            if isinstance(dst, tuple) and len(dst) == 1 and dst[0] in A_REGS:
                a = A_REGS[dst[0]]
                if src in D_REGS:
                    return bytes([0x60 + (D_REGS[src] << 2) + a])
                if src in A_REGS:
                    return bytes([0xf0, 0x10 + (A_REGS[src] << 2) + a])
            if isinstance(src, tuple) and len(src) == 2 and isinstance(src[0], int) and src[1] in A_REGS and dst in D_REGS:
                offv, a, d = src[0], A_REGS[src[1]], D_REGS[dst]
                if -128 <= offv <= 127:
                    return struct.pack('<BBb', 0xf8, 0x00 + (d << 2) + a, offv)
                return struct.pack('<BBh', 0xfa, 0x00 + (d << 2) + a, offv)
            if isinstance(dst, tuple) and len(dst) == 2 and isinstance(dst[0], int) and dst[1] in A_REGS and src in D_REGS:
                offv, a, d = dst[0], A_REGS[dst[1]], D_REGS[src]
                if -128 <= offv <= 127:
                    return struct.pack('<BBb', 0xf8, 0x10 + (d << 2) + a, offv)
                return struct.pack('<BBh', 0xfa, 0x10 + (d << 2) + a, offv)
            if isinstance(src, tuple) and len(src) == 1:
                val, _, is_int = self._resolve(src[0], cur_off, pass_no)
                if pass_no == 2 and is_int:
                    self.relocs.append([cur_off + 2, 1])
                if dst in A_REGS:
                    return b'\xfc' + struct.pack('<BI', 0xa0 + A_REGS[dst], val & 0xffffffff)
                if dst in D_REGS:
                    return b'\xfc' + struct.pack('<BI', 0xa4 + D_REGS[dst], val & 0xffffffff)
            if isinstance(dst, tuple) and len(dst) == 1:
                val, _, is_int = self._resolve(dst[0], cur_off, pass_no)
                if pass_no == 2 and is_int:
                    self.relocs.append([cur_off + 2, 1])
                if src in A_REGS:
                    return b'\xfc' + struct.pack('<BI', 0x80 + (A_REGS[src] << 2), val & 0xffffffff)
                if src in D_REGS:
                    return b'\xfc' + struct.pack('<BI', 0x81 + (D_REGS[src] << 2), val & 0xffffffff)

        if mnem == 'movhu':
            src, dst = args
            if isinstance(src, tuple) and len(src) == 1 and src[0] in A_REGS and dst in D_REGS:
                return bytes([0xf0, 0x60 + (D_REGS[dst] << 2) + A_REGS[src[0]]])
            if isinstance(dst, tuple) and len(dst) == 1 and dst[0] in A_REGS and src in D_REGS:
                return bytes([0xf0, 0x70 + (D_REGS[src] << 2) + A_REGS[dst[0]]])
            if isinstance(src, tuple) and len(src) == 2 and src[1] == 'sp' and dst in D_REGS:
                return struct.pack('<BBb', 0xf8, 0xbc + D_REGS[dst], src[0])

        if mnem == 'movbu':
            src, dst = args
            if isinstance(src, tuple) and len(src) == 1 and src[0] in A_REGS and dst in D_REGS:
                return bytes([0xf0, 0x40 + (D_REGS[dst] << 2) + A_REGS[src[0]]])
            if isinstance(dst, tuple) and len(dst) == 1 and dst[0] in A_REGS and src in D_REGS:
                return bytes([0xf0, 0x50 + (D_REGS[src] << 2) + A_REGS[dst[0]]])
            if isinstance(src, tuple) and len(src) == 1 and dst in D_REGS:
                val, _, is_int = self._resolve(src[0], cur_off, pass_no)
                if pass_no == 2 and is_int:
                    self.relocs.append([cur_off + 2, 1])
                return b'\xfc' + struct.pack('<BI', 0xa8 + D_REGS[dst], val & 0xffffffff)
            if isinstance(dst, tuple) and len(dst) == 1 and src in D_REGS:
                val, _, is_int = self._resolve(dst[0], cur_off, pass_no)
                if pass_no == 2 and is_int:
                    self.relocs.append([cur_off + 2, 1])
                return b'\xfc' + struct.pack('<BI', 0x82 + (D_REGS[src] << 2), val & 0xffffffff)

        raise NotImplementedError(f'Unsupported insn: {mnem} {args}')

    def assemble(self):
        cur_off = 0
        self.num_labels.clear()
        for op in self.ops:
            kind = op[0]
            if kind == 'label':
                self.labels[op[1]] = cur_off
                self._local_labels.add(op[1])
            elif kind == 'numlabel':
                self.num_labels.setdefault(op[1], []).append(cur_off)
            elif kind == 'align':
                a = op[1]
                cur_off = (cur_off + a - 1) & ~(a - 1)
            elif kind == 'raw':
                cur_off += len(op[1])
            elif kind == 'dw':
                cur_off += 4
            elif kind == 'insn':
                b = self._encode_insn(op[1], op[2], cur_off, 1)
                cur_off += len(b)

        out = bytearray()
        self.relocs = []
        for op in self.ops:
            kind = op[0]
            if kind in ('label', 'numlabel'):
                continue
            elif kind == 'align':
                a = op[1]
                pad = ((len(out) + a - 1) & ~(a - 1)) - len(out)
                out += b'\x00' * pad
            elif kind == 'raw':
                out += op[1]
            elif kind == 'dw':
                val, _, is_int = self._resolve(op[1], len(out), 2)
                if is_int:
                    self.relocs.append([len(out), 1])
                out += struct.pack('<I', val & 0xffffffff)
            elif kind == 'insn':
                out += self._encode_insn(op[1], op[2], len(out), 2)

        syms = {k: self.base_addr + v for k, v in self.labels.items() if k in self._local_labels}
        return bytes(out), syms, self.relocs


if __name__ == '__main__':
    a = Assembler(0x60000000)
    a.define('ext_fn', 0x61000000)
    a.label('start')
    a.emit('mov', 640, 'd0')
    a.emit('mov', 'd0', (40, 'sp'))
    a.emit('mov', 240, 'd0')
    a.emit('jmp', 'ext_fn')
    a.emit('call', 'ext_fn', ['d2', 'd3', 'a2', 'a3'], 28)
    a.emit('ret', ['d2', 'd3', 'a2', 'a3'], 28)
    a.emit('retf', [], 0)
    a.emit('exthu', 'd1')
    a.emit('asl2', 'd1')
    a.emit('clr', 'd0')
    a.emit('inc', 'd1')
    a.emit('mov', 'd0', 'mdr')
    a.emit('jmp', '(a0)')
    code, syms, relocs = a.assemble()
    assert code[:8] == bytes.fromhex('2c800242282cf000'), code[:8].hex()
    assert code[8:13] == bytes.fromhex('dc') + struct.pack('<i', 0x61000000 - 0x60000008), code[8:13].hex()
    assert code[13:20] == bytes.fromhex('dd') + struct.pack('<iBB', 0x61000000 - 0x6000000d, 0xf0, 28), code[13:20].hex()
    assert code[20:23] == bytes.fromhex('dff01c'), code[20:23].hex()
    assert code[23:26] == bytes.fromhex('de0000'), code[23:26].hex()
    assert code[26:28] == bytes.fromhex('1d55'), code[26:28].hex()
    assert code[28:30] == bytes.fromhex('0044'), code[28:30].hex()
    assert code[30:32] == bytes.fromhex('f2f2'), code[30:32].hex()
    assert code[32:34] == bytes.fromhex('f0f4'), code[32:34].hex()
    print('mn10300_asm self-test passed!')
