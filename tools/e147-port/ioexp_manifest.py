#!/usr/bin/env python3
"""The definitive transplant manifest: what moves where, for the expander driver port.

    python -I ioexp_manifest.py          (writes e147port-out/ioexp-manifest.json)

Reads the E146-based module map (ioexp-map.txt) and the E147 destination plan:
  - the 48+4 module functions (cluster + late additions) and their E147 destinations
  - the 40 external callees and their E147 counterparts (38 shape-matched, 2 manual)
  - the module's RAM span and its E147 relocation target
  - the module's flash data (strings, tables) and their destinations
  - the task-table rows to add

The manifest is the input to the relocation builder (build_ioexp.py).
"""
import json
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OMS = HERE.parent
BASE = 0x60021020

# ---- from the E146 map run (ioexp-map.txt + ioexp-map.txt analysis) ---------------------------
CLUSTER_FILE = OMS / 'e147port-out/ioexp-map.txt'
# late additions: module members found by the NO-MATCH analysis
LATE_ADDITIONS = [0x60078a15, 0x60078a2e, 0x60172812]
# MANUAL resolutions for the two flash-view primitives (to be refined during relocation)
MANUAL = {0x5000290A: 0x500028EE, 0x50002A16: 0x50002A05}
# E147 destination: the cave at the tail of section 1 (already loaded), extended
DEST_CODE = 0x60320000       # code + inline data (after the section-1 end-word raise)
DEST_RAM = 0xa32c6000        # relocated module RAM (in a verified-unused E147 RAM hole)
# the module's RAM span in E146
RAM_SPAN = (0xa32c4914, 0xa32c5a00)     # ~4.2 KB

# ---- the external callees table (from the E146 map, shape-matched) -----------------------------
EXTERNALS = {
    0x5000290A: 'MANUAL',
    0x50002A16: 'MANUAL',
    0x600239CE: 0x600239BC,
    0x60023C13: 0x60021D81,
    0x60023DF9: 0x60023DEB,
    0x60023F07: 0x60023EF9,
    0x60023F67: 0x60023F59,
    0x60023F8E: 0x60023F59,
    0x60023FFD: 0x60023FE6,
    0x6002402F: 0x60024018,
    0x60031521: 0x60031521,
    0x60031609: 0x60031609,
    0x60031E26: 0x60031E26,
    0x600364B7: 0x600364B7,
    0x600370B6: 0x600370B6,
    0x60037413: 0x60037413,
    0x60038B8A: 0x60038B8A,
    0x6004CD9B: 0x6004CD21,
    0x6004CE11: 0x6004CD97,
    0x6004CE72: 0x6004CDF8,
    0x6004D77F: 0x6004D705,
    0x6004DE51: 0x6004DDD7,
    0x6004DE5F: 0x6004DDE5,
    0x60056F4E: 0x60056EDE,
    0x6005CF45: 0x6005CEC3,
    0x6005D090: 0x6005D00E,
    0x6005E883: 0x6005E802,
    0x60068F3A: 0x60068A54,
    0x6006FF96: 0x6006FD32,
    0x600728D0: 0x600726AD,
    0x60072977: 0x60072754,
    0x600729F4: 0x600727D1,
    0x60072E76: 0x60072C53,
    0x60081BCB: 0x6007CD23,
    0x60086E22: 0x60081F9B,
    0x60086E4D: 0x60081FC6,
    0x60086E71: 0x60081FC6,
    # module members (not external; these get ported too)
    0x6004F6AF: 'PORT',
    0x6004F6D0: 'PORT',
    0x601718F5: 'PORT',
    0x60171F3D: 'PORT',
    0x60172812: 'PORT',
    0x60078A15: 'PORT',
    0x60078A2E: 'PORT',
}


def read_cluster(path):
    """parse the cluster file -> [(entry, size, callers), ...]"""
    out = []
    in_cluster = False
    for ln in path.read_text(encoding='utf-8').splitlines():
        if ln.startswith('cluster '):
            in_cluster = True
            continue
        if ln.startswith('externals'):
            break
        if in_cluster and ln.strip():
            parts = ln.split('\t')
            if len(parts) >= 2:
                out.append((int(parts[0], 16), int(parts[1]), int(parts[2]) if len(parts) > 2 else 0))
    return out


def main():
    cluster = read_cluster(CLUSTER_FILE)
    all_funcs = cluster + [(a, 0, 0) for a in LATE_ADDITIONS if a not in {e for e, _, _ in cluster}]
    manifest = {
        'source': 'E146 (OM-1 II v1.3, via the reference port OM1-2-PORT-VERSION.BIN)',
        'destination_model': 'E147 (OM-3 v1.1) on the E143 (OM-1) body',
        'code_base': hex(DEST_CODE),
        'ram_base': hex(DEST_RAM),
        'ram_span': [hex(RAM_SPAN[0]), hex(RAM_SPAN[1])],
        'functions': {hex(e): {'size': s, 'callers': c} for e, s, c in all_funcs},
        'externals': {hex(k): (hex(v) if isinstance(v, int) else v) for k, v in EXTERNALS.items()},
        'task_rows': {
            'table': '0x60039738',
            'rows_to_add': [
                {'id': 200, 'task': 'DEST_CODE + offset_of(0x600787ee)', 'pri': 36, 'stk': 0x800},
                {'id': 201, 'task': 'DEST_CODE + offset_of(0x60076aca)', 'pri': 36, 'stk': 0x800},
            ],
        },
        'notes': [
            'Two flash-view kernel primitives (0x5000290A, 0x50002A16) need precise entry-point',
            'verification during relocation; estimates are in MANUAL.',
            'Section-1 end word must be raised to at least DEST_CODE + total_code_size.',
            'RAM hole at DEST_RAM verified unreferenced in the E147 image; runtime check pending.',
        ],
    }
    out = OMS / 'e147port-out/ioexp-manifest.json'
    out.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    n_port = sum(1 for v in EXTERNALS.values() if v == 'PORT')
    n_api = sum(1 for v in EXTERNALS.values() if isinstance(v, int))
    n_manual = sum(1 for v in EXTERNALS.values() if v == 'MANUAL')
    total_code = sum(s for _, s, _ in all_funcs)
    print(f'manifest: {len(all_funcs)} functions ({total_code} B code) -> {out}')
    print(f'  externals: {n_api} shape-matched, {n_manual} manual, {n_port} ported-along')
    print(f'  code dest: {DEST_CODE:#x}, ram dest: {DEST_RAM:#x} (span {RAM_SPAN[1]-RAM_SPAN[0]:#x} B)')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
