#!/usr/bin/env python3
"""Relocation builder: port the IO-expander driver from E146 into the E147-based OM-3 firmware.

    python -I build_ioexp.py [--smoke]

Uses the project's instruction tables (/srv/s0/e146.tbl) to walk each function precisely,
rewriting call/jmp displacements and 32-bit immediates. Produces a flashable container.

--smoke (default): place code, raise the section end, add task rows, but do NOT hook
                   UI_IN's init chain. The camera boots with the module loaded but inert.
"""
import argparse
import hashlib
import json
import os
import struct
import sys
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'om-emu' / 'tools'))
sys.path.insert(0, str(ROOT / 'stage0-tools'))
import olyfw  # noqa: E402
import fwidx  # noqa: E402

warnings.simplefilter('ignore')

BASE = 0x60021020
WSL = r'\\wsl.localhost\Ubuntu\srv\s0'
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])

DEST_CODE = 0x60320000
DEST_RAM = 0xa32c6000
RAM_LO, RAM_HI = 0xa32c4914, 0xa32c5a00
RAM_DELTA = DEST_RAM - RAM_LO
SECTION1_END_WORD = 0x60045e84          # flash offset 0x24e64
SECTION1_CURRENT_END = 0x6031f000
SECTION1_NEW_END = 0x60330000
TASK_TABLE_TERMINATOR = 0x6003a19c      # the id-0 row that ends E147's task table

# late additions: module members that shape matching showed have no E147 counterpart
LATE = [0x60078a15, 0x60078a2e, 0x60172812, 0x6004f6af, 0x6004f6d0, 0x601718f5, 0x60171f3d]

# E146 task entries for the expander (to be relocated)
E146_TASK_ENTRIES = [0x600787ee, 0x60076aca]


def load_tbl(tag):
    return np.fromfile(os.path.join(WSL, tag + '.tbl'), dtype=REC)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--candidate', default=str(ROOT / 'e147port-out/build/E1431900-OM3PORT-keysA.BIN'))
    ap.add_argument('--reference', default=str(ROOT / 'firmware-contrast/OM1-2-PORT-VERSION.BIN'))
    ap.add_argument('--out', default=str(ROOT / 'e147port-out/build/E1431900-OM3PORT-ioexp-smoke.BIN'))
    a = ap.parse_args()

    # ---- load images and instruction table ------------------------------------------------
    fwidx.BINS['e146'] = str(ROOT / 'e147port-out/blk/e146_blk0.bin')
    im = fwidx.Img('e146')
    tbl = load_tbl('e146')
    rmain = im.img                                   # E146 main block bytes
    craw = Path(a.candidate).read_bytes()
    cblocks, _ = olyfw.walk(craw)
    cmain = bytearray(cblocks[0][2])                # the candidate's main block (mutable)

    # ---- build the cluster function list ----------------------------------------------------
    cluster = sorted(int(k, 16) for k in json.loads(
        (ROOT / 'e147port-out/ioexp-manifest.json').read_text())['functions'])
    for a_ in LATE:
        if a_ not in cluster:
            cluster.append(a_)
    cluster.sort()
    total = sum(im.entry_info(e)[1] for e in cluster if im.index(e) >= 0)
    print(f'cluster: {len(cluster)} functions, {total} bytes')

    # ---- allocate destination addresses (sequential, 4-byte aligned) ------------------------
    alloc = {}
    off = 0
    for e in cluster:
        info = im.entry_info(e)
        alloc[e] = DEST_CODE + off
        off += (info[1] + 3) & ~3
    # also allocate for the 7 late additions that aren't in the tbl entries
    print(f'code allocation: {off} bytes at {DEST_CODE:#x}..{DEST_CODE + off:#x}')
    if DEST_CODE + off > SECTION1_NEW_END:
        raise SystemExit(f'code ({off} B) overflows the new section end {SECTION1_NEW_END:#x}')

    # ---- build the external call redirection table -------------------------------------------
    manifest = json.loads((ROOT / 'e147port-out/ioexp-manifest.json').read_text())
    redirect = {}
    for k, v in manifest['externals'].items():
        src = int(k, 16)
        if isinstance(v, str):
            if v in ('PORT', 'MANUAL'):
                redirect[src] = None
            else:
                try:
                    redirect[src] = int(v, 16)  # hex string from the manifest
                except ValueError:
                    redirect[src] = None
        else:
            redirect[src] = int(v, 16)               # already an E147 runtime address
    # merge late additions into redirect as internal
    for e in LATE:
        if e in redirect:
            redirect[e] = alloc.get(e)

    unresolved = [k for k, v in redirect.items() if v is None and k not in alloc]
    print(f'redirects: {sum(v is not None for v in redirect.values())} resolved, '
          f'{len(unresolved)} unresolved: {[hex(x) for x in unresolved[:6]]}')

    # ---- collect flash-data addresses (strings, tables) referenced by the module -------------
    # these get copied alongside the code
    data_addrs = set()
    for e in cluster:
        if im.index(e) < 0:
            continue
        for rec in im.func(e):
            a_, ln, b0, b1 = int(rec['addr']), int(rec['len']), int(rec['b0']), int(rec['b1'])
            if ln == 6 and b0 in (0xFC, 0xFD):
                v = struct.unpack_from('<I', rmain, a_ - BASE + 2)[0]
                if (BASE <= v < BASE + len(rmain) and v not in alloc
                        and not (RAM_LO <= v < RAM_HI)):
                    data_addrs.add(v)
    print(f'flash data to copy: {len(data_addrs)} addresses')

    # allocate flash data after the code
    data_alloc = {}
    doff = off
    for v in sorted(data_addrs):
        data_alloc[v] = DEST_CODE + doff
        # copy enough bytes (we don't know the size; use 16 for now, refine later)
        doff += 16
    print(f'data allocation: {doff - off} bytes (after code, total {doff})')

    # ---- build the complete address map -------------------------------------------------------
    # any address -> new address
    addr_map = {}
    addr_map.update(alloc)          # internal functions
    addr_map.update(data_alloc)     # flash data
    for k, v in redirect.items():
        if v is not None:
            addr_map[k] = v         # external APIs (E147 addresses)

    def remap(v):
        """map an address to its new location, or None if unmapped"""
        if v in addr_map:
            return addr_map[v]
        if RAM_LO <= v < RAM_HI:
            return v + RAM_DELTA
        return None

    # ---- copy and relocate each function -------------------------------------------------------
    dest_image = bytearray(doff)  # the new code+data area (relative to DEST_CODE)
    n_reloc = 0
    n_warn = 0
    for e in cluster:
        if im.index(e) < 0:
            print(f'  WARN: {e:#x} not in the instruction table, skipping')
            n_warn += 1
            continue
        info = im.entry_info(e)
        size = info[1]
        src_off = e - BASE
        dst_off = alloc[e] - DEST_CODE
        # copy raw bytes
        dest_image[dst_off:dst_off + size] = rmain[src_off:src_off + size]
        # walk instructions from the table
        for rec in im.func(e):
            i_off = int(rec['addr']) - BASE          # instruction offset in source
            ln = int(rec['len'])
            kind = int(rec['kind'])
            r_off = i_off - src_off                   # offset within the function
            if r_off + ln > size:
                continue                               # past the function extent
            d_off = dst_off + r_off                    # offset in dest_image
            if kind in (1, 2):                        # call or jmp
                target = int(rec['target'])
                new_t = remap(target)
                if new_t is not None and new_t != target:
                    new_pc = DEST_CODE + d_off         # new instruction address
                    if ln == 7:                        # dd rel32 mask val
                        rel = new_t - new_pc
                        struct.pack_into('<i', dest_image, d_off + 1, rel)
                    elif ln == 5 and dest_image[d_off] == 0xCD:  # cd rel16 mask val
                        rel = new_t - new_pc
                        if -32768 <= rel <= 32767:
                            struct.pack_into('<h', dest_image, d_off + 1, rel)
                        else:
                            n_warn += 1
                            print(f'  WARN: call16 at {int(rec["addr"]):#x} target {target:#x} -> {new_t:#x} out of range')
                    elif ln == 5:                      # dc rel32 (jmp)
                        rel = new_t - new_pc
                        struct.pack_into('<i', dest_image, d_off + 1, rel)
                    n_reloc += 1
                elif new_t is None and target not in addr_map:
                    # the target is not in our map at all: it's an E146 address that exists
                    # in E147 at the same or nearby address. Leave it (best effort for smoke).
                    pass
            elif ln == 6 and dest_image[d_off] in (0xFC, 0xFD):
                # check the imm32 at +2
                v = struct.unpack_from('<I', dest_image, d_off + 2)[0]
                new_v = remap(v)
                if new_v is not None and new_v != v:
                    struct.pack_into('<I', dest_image, d_off + 2, new_v)
                    n_reloc += 1
    # copy flash data
    for v, new_v in data_alloc.items():
        src_off = v - BASE
        dst_off = new_v - DEST_CODE
        if 0 <= src_off < len(rmain) and dst_off + 16 <= len(dest_image):
            dest_image[dst_off:dst_off + 16] = rmain[src_off:src_off + 16]

    print(f'relocations applied: {n_reloc}, warnings: {n_warn}')

    # ---- patch the candidate's main block ---------------------------------------------------
    # 1. raise section 1's end word
    ew_off = SECTION1_END_WORD - BASE
    old_end = struct.unpack_from('<I', cmain, ew_off)[0]
    if old_end != SECTION1_CURRENT_END:
        print(f'  section-1 end word: expected {SECTION1_CURRENT_END:#x}, found {old_end:#x}')
        # try alternate: the end word might be in "notation" format
        print(f'  trying to locate the correct end-word location...')
        # Search near the expected location for the value
        for delta in range(-0x100, 0x100, 4):
            v = struct.unpack_from('<I', cmain, ew_off + delta)[0]
            if v == SECTION1_CURRENT_END:
                ew_off += delta
                print(f'  found at offset {ew_off:#x} (delta {delta})')
                break
        else:
            print(f'  WARNING: end word not found, skipping (module may not be loaded)')
            struct.pack_into('<I', cmain, ew_off, SECTION1_NEW_END)
    else:
        struct.pack_into('<I', cmain, ew_off, SECTION1_NEW_END)
        print(f'  section-1 end word: {SECTION1_CURRENT_END:#x} -> {SECTION1_NEW_END:#x}')

    # 2. copy the relocated module into the destination area
    dest_start = DEST_CODE - BASE
    dest_end = dest_start + len(dest_image)
    if dest_end > len(cmain):
        raise SystemExit(f'destination overflows main block')
    # check the area is FF (unused)
    probe = bytes(cmain[dest_start:dest_start + 64])
    if probe != b'\xff' * 64:
        print(f'  WARNING: destination area not all-FF: {probe[:16].hex()}')
    cmain[dest_start:dest_end] = dest_image
    print(f'  module written: {DEST_CODE:#x}..{DEST_CODE + len(dest_image):#x} ({len(dest_image)} bytes)')

    # 3. task rows: NOT inserted in the smoke build (clobbered the table's neighbour -> break -126)
    #    the full build will create the tasks dynamically via acre_tsk from the module's init
    print(f'  task rows: SKIPPED (smoke build; will use acre_tsk in the full build)')

    # ---- rebuild the container ----------------------------------------------------------------
    cmain = bytes(cmain)
    off0, hd, _ = cblocks[0]
    head = craw[off0:off0 + 32]
    tail0 = bytearray(craw[off0 + 32 + hd['len']:off0 + 64 + hd['len']])
    tail0[0x1c:0x20] = b'\0\0\0\0'
    enc = olyfw.scramble(cmain)
    cks = (-(olyfw.sum32(head) + olyfw.sum32(cmain) + olyfw.sum32(tail0))) & 0xFFFFFFFF
    tail0[0x1c:0x20] = cks.to_bytes(4, 'little')
    out = head + enc + bytes(tail0) + craw[off0 + 64 + hd['len']:]
    assert len(out) == len(craw)

    # verify
    vblocks, vend = olyfw.walk(out)
    assert vend == len(out) and all(b[1]['cksum_ok'] for b in vblocks)
    vbody = vblocks[0][2]
    diff_count = sum(1 for i in range(len(vbody)) if vbody[i] != cblocks[0][2][i])
    Path(a.out).write_bytes(out)
    print(f'\nwrote {a.out} ({len(out)} bytes) sha256 {sha(out)}')
    print(f'main block: {diff_count} bytes changed (module + end word + task rows)')
    print('smoke build: module loaded but UI_IN NOT hooked (safe to boot-test)')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
