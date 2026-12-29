#!/bin/bash
# Half-Frame Diptych Mod (A53 + PlayDB/DCF):
# Assemble + link (--emit-relocs) for [e14p|e143|all], run static frame/exreg1 audits,
# and refresh prebuilt.json / prebuilt_e143.json for pure-Python patching.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
MOD_ROOT="$(cd "$SRC/.." && pwd)"
TARGET_ARG="${1:-all}"

if [ -n "${MN10300_BINUTILS:-}" ] && [ -x "$MN10300_BINUTILS/gas/as-new" ]; then
  AS="$MN10300_BINUTILS/gas/as-new"
  LD="$MN10300_BINUTILS/ld/ld-new"
  OBJCOPY="$MN10300_BINUTILS/binutils/objcopy"
  OBJDUMP="$MN10300_BINUTILS/binutils/objdump"
  NM="$MN10300_BINUTILS/binutils/nm-new"
  READELF="$MN10300_BINUTILS/binutils/readelf"
elif [ -x /root/binutils-2.43/gas/as-new ]; then
  AS=/root/binutils-2.43/gas/as-new
  LD=/root/binutils-2.43/ld/ld-new
  OBJCOPY=/root/binutils-2.43/binutils/objcopy
  OBJDUMP=/root/binutils-2.43/binutils/objdump
  NM=/root/binutils-2.43/binutils/nm-new
  READELF=/root/binutils-2.43/binutils/readelf
elif command -v am33_2.0-linux-gnu-as >/dev/null 2>&1; then
  AS=am33_2.0-linux-gnu-as
  LD=am33_2.0-linux-gnu-ld
  OBJCOPY=am33_2.0-linux-gnu-objcopy
  OBJDUMP=am33_2.0-linux-gnu-objdump
  NM=am33_2.0-linux-gnu-nm
  READELF=am33_2.0-linux-gnu-readelf
else
  echo "ERROR: MN10300/AM33 GNU binutils not found." >&2
  exit 1
fi

HOOKS=(hook_ic hook_str hook_crg hook_crs hook_crb hook_clock hook_dp_img2 hook_dp_lvl hook_dp_th hook_dp_rv hook_cz1 hook_cz2)

build_one() {
  local T="$1"
  local LD_FILE="dp_e14p.ld"
  local AS_FLAGS=""
  local PRE_NAME="prebuilt.json"
  local OUT_SUB="$MOD_ROOT/build/a53-v58"
  local BOOT_MAX="0x60311590"
  local EXT_MAX="0x61035000"
  if [ "$T" = "e143" ]; then
    LD_FILE="dp_e143.ld"
    AS_FLAGS="--defsym TARGET_E143=1"
    PRE_NAME="prebuilt_e143.json"
    OUT_SUB="$MOD_ROOT/build/a53-v58/e143"
    BOOT_MAX="0x6034d000"
    EXT_MAX="0x6102b000"
  fi

  local W="/tmp/diptych_$T"
  rm -rf "$W" && mkdir -p "$W" "$OUT_SUB"
  cd "$W"
  "$AS" $AS_FLAGS -I"$SRC" -o dp.o "$SRC/dp_boot.s"
  "$LD" --no-relax --emit-relocs -T "$SRC/$LD_FILE" -o dp.elf dp.o
  for s in dp_boot dp_ext "${HOOKS[@]}"; do
    "$OBJCOPY" -O binary -j ".$s" dp.elf "$s.bin"
  done
  "$OBJDUMP" -h dp.elf > sections.txt
  "$OBJDUMP" -d dp.elf > dp.dis.txt
  "$NM" -n dp.elf > symbols.txt
  "$READELF" -Wr dp.elf > relocs.txt

  # Keep raw artifacts for test_dp_a53_cpu.mjs if MOD_ROOT/build exists
  if [ -d "$MOD_ROOT/build" ]; then
    cp dp.o dp.elf dp_boot.bin dp_ext.bin hook_*.bin sections.txt dp.dis.txt symbols.txt relocs.txt "$OUT_SUB/"
  fi

  python3 - "$SRC" "$W" "$LD_FILE" "$PRE_NAME" "$T" "$BOOT_MAX" "$EXT_MAX" <<'PYEOF'
import json, os, re, sys
from pathlib import Path

src, wdir, ld_file, pre_name, tname, boot_max_s, ext_max_s = sys.argv[1:]
src_p, w_p = Path(src), Path(wdir)
boot_max, ext_max = int(boot_max_s, 16), int(ext_max_s, 16)

# 1. Parse sections & symbols
valid_secs = {'dp_boot', 'dp_ext', 'hook_ic', 'hook_str', 'hook_crg', 'hook_crs', 'hook_crb',
              'hook_clock', 'hook_dp_img2', 'hook_dp_lvl', 'hook_dp_th', 'hook_dp_rv', 'hook_cz1', 'hook_cz2'}
sec_vmas = {}
sec_sizes = {}
for line in (w_p / 'sections.txt').read_text().splitlines():
    p = line.split()
    if p and p[0].isdigit():
        name = p[1].lstrip('.')
        if name in valid_secs:
            sec_sizes[name] = int(p[2], 16)
            sec_vmas[name] = int(p[3], 16)

syms = {}
for line in (w_p / 'symbols.txt').read_text().splitlines():
    p = line.strip().split()
    if len(p) >= 3:
        syms[p[2]] = int(p[0], 16)

base_boot = sec_vmas['dp_boot']
boot_sz = sec_sizes['dp_boot']
base_ext = sec_vmas['dp_ext']
ext_sz = sec_sizes['dp_ext']
assert base_boot + boot_sz <= boot_max, f'.dp_boot overflow: {base_boot:#x}+{boot_sz:#x} > {boot_max:#x}'
assert base_ext + ext_sz <= ext_max, f'.dp_ext overflow: {base_ext:#x}+{ext_sz:#x} > {ext_max:#x}'

# 2. Check zero exreg1 (cf f2) in code sections
ic_ent_va = syms['dp_ic_ent']
for line in (w_p / 'dp.dis.txt').read_text().splitlines():
    if 'cf f2' in line or 'exreg1' in line:
        head = line.strip().split(':', 1)[0]
        try:
            va = int(head, 16)
        except ValueError:
            continue
        if ic_ent_va <= va < boot_max:
            continue
        raise SystemExit(f'ERROR ({tname}): Forbidden exreg1 at {line.strip()}')

# 3. Static MN10300 stack-frame overlap & call/ret-mismatch audit
funcs = {}
calls = []
for fn in ('dp_boot.s', 'dp_a53.inc', 'dp_osd.inc'):
    lines = (src_p / fn).read_text().splitlines()
    cur = None
    sp_delta = 0
    active = True
    stack = []
    for idx, line in enumerate(lines, 1):
        raw = line.split('/*')[0].strip()
        if raw.startswith('.ifdef '):
            sym = raw.split()[1]
            stack.append(active)
            active = active and (sym == 'TARGET_E143' if tname == 'e143' else sym != 'TARGET_E143')
            continue
        if raw == '.else':
            parent = stack[-1] if stack else True
            active = parent and not active
            continue
        if raw == '.endif':
            active = stack.pop() if stack else True
            continue
        if not active:
            continue
        m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*):', raw)
        if m:
            cur = {'file': fn, 'name': m.group(1), 'line': idx, 'max_orig_sp': -1, 'has_call': False, 'rets': []}
            funcs[cur['name']] = cur
            sp_delta = 0
            continue
        if not cur:
            continue
        for mc in re.finditer(r'\bcall\s+([A-Za-z_][A-Za-z0-9_]*)\s*,\s*\[([^\]]*)\]\s*,\s*(\d+)', raw):
            cur['has_call'] = True
            calls.append((fn, idx, cur['name'], mc.group(1), mc.group(2).replace(' ', ''), int(mc.group(3))))
        if re.search(r'\bcalls\b', raw):
            cur['has_call'] = True
        ma = re.search(r'add\s+(-?\d+)\s*,\s*sp', raw)
        if ma:
            sp_delta += int(ma.group(1))
        for ms in re.finditer(r'mov\w*\s+[^,]+,\s*\((\d+)\s*,\s*sp\)', raw):
            orig = int(ms.group(1)) + sp_delta
            if orig > cur['max_orig_sp']:
                cur['max_orig_sp'] = orig
        mr = re.search(r'\bretf?\s+\[([^\]]*)\]\s*,\s*(\d+)', raw)
        if mr:
            cur['rets'].append((idx, mr.group(1).replace(' ', ''), int(mr.group(2))))

overlaps = 0
for name, func in funcs.items():
    for rline, regs, f in func['rets']:
        nreg = 0 if not regs else len(regs.split(','))
        saved_lo = f - 4 * nreg
        need_lo = (func['max_orig_sp'] + 4) if func['max_orig_sp'] >= 0 else 0
        if func['has_call'] and need_lo < 4:
            need_lo = 4
        if saved_lo < need_lo and (nreg > 0 or func['has_call']):
            overlaps += 1
            print(f'OVERLAP ({tname}): {func["file"]}:{func["line"]} {name} ret@{rline} [{regs}],{f} saved=[{saved_lo}..{f-1}] need=[0..{need_lo-1}]')

mismatches = 0
for fn, line, caller, callee, cregs, cf in calls:
    if callee in funcs and funcs[callee]['rets']:
        for rline, rregs, rf in funcs[callee]['rets']:
            if cregs != rregs or cf != rf:
                mismatches += 1
                print(f'MISMATCH ({tname}): {fn}:{line} ({caller}) calls {callee} [{cregs}],{cf} != ret [{rregs}],{rf}')

assert overlaps == 0 and mismatches == 0, f'{tname}: overlaps={overlaps}, mismatches={mismatches}'

# 4. Classify relocations for independent (delta_boot, delta_ext) relocation
def classify(addr):
    phys = (addr - 0x40000000) if (0xa0000000 <= addr < 0xa4000000) else addr
    if base_boot <= phys < base_boot + boot_sz:
        return 'boot'
    if base_ext <= phys < base_ext + ext_sz:
        return 'ext'
    return 'fixed'

relocs = []
cur_sec = None
for line in (w_p / 'relocs.txt').read_text().splitlines():
    ms = re.match(r"Relocation section '\.rela\.([^']+)'", line)
    if ms:
        cur_sec = ms.group(1)
        continue
    if cur_sec not in sec_vmas:
        continue
    p = line.split()
    if len(p) >= 5 and p[2].startswith('R_MN10300_'):
        rtype = p[2]
        if rtype == 'R_MN10300_ALIGN':
            continue
        off_vma = int(p[0], 16)
        sym_val = int(p[3], 16)
        roff = off_vma - sec_vmas[cur_sec]
        kind = classify(sym_val)
        if rtype in ('R_MN10300_32', 'R_MN10300_PCREL32'):
            relocs.append([cur_sec, roff, rtype, kind])
        elif rtype in ('R_MN10300_PCREL8', 'R_MN10300_PCREL16'):
            assert classify(off_vma) == kind, f'cross-section {rtype} in {cur_sec}: {line.strip()}'
        else:
            raise SystemExit(f'Unsupported reloc type {rtype}: {line.strip()}')

# 5. Strip trailing zero BSS from .dp_ext to keep prebuilt JSON compact
sections = {}
for name in sorted(sec_vmas):
    raw = (w_p / f'{name}.bin').read_bytes()
    if name == 'dp_ext':
        raw = raw.rstrip(b'\x00')
    sections[name] = raw.hex()

keep_syms = [
    'dp_state_hdr', 'dp_str_next', 'dp_ic_next', 'dp_crg_next', 'dp_crs_next', 'dp_crb_next',
    'dp_gc269_next', 'dp_gvf_next', 'dp_gvl_next', 'dp_gv_next', 'dp_cz1_next', 'dp_cz2_next',
    'dp_gc269', 'dp_gvf', 'dp_gvl', 'dp_gv', 'dp_d0', 'dp_d1', 'dp_d2',
    'dp_ic_ent', 'dp_ic_hook', 'dp_str_hook', 'dp_spec_hook', 'dp_sin_hook', 'dp_sbuf_hook',
    'dp_za1', 'dp_za2', 'dp_clock_hook', 'dp_ov_release', 'dp_ov_sync', 'dp_recview_hook',
]
sym_out = {k: f'0x{syms[k]:08x}' for k in keep_syms if k in syms}

doc = {
    'schema': 1,
    'target': tname,
    'version': 'v5.8',
    'base_boot': f'0x{base_boot:08x}',
    'boot_size': boot_sz,
    'base_ext': f'0x{base_ext:08x}',
    'ext_total_size': ext_sz,
    'ext_init_size': len(bytes.fromhex(sections['dp_ext'])),
    'sec_vmas': {k: f'0x{v:08x}' for k, v in sorted(sec_vmas.items())},
    'sections': sections,
    'symbols': sym_out,
    'relocs': relocs,
}
out_json = src_p / pre_name
out_json.write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8')
print(f'[ok] {tname}: .dp_boot={base_boot:#x}+{boot_sz} B, .dp_ext={base_ext:#x}+{ext_sz} B (init {doc["ext_init_size"]} B), '
      f'audit=0/0 ({len(funcs)} funcs, {len(calls)} calls), relocs={len(relocs)}, {pre_name}={out_json.stat().st_size} B')
PYEOF
}

case "$TARGET_ARG" in
  e14p) build_one e14p ;;
  e143) build_one e143 ;;
  all)  build_one e14p; build_one e143 ;;
  *) echo "Usage: $0 [e14p|e143|all]" >&2; exit 1 ;;
esac
