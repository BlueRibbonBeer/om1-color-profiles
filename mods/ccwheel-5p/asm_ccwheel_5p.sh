#!/bin/bash
# CCWheel-5P: assemble + link (--emit-relocs) for target [e14p|e143|all] and refresh prebuilt JSONs.
set -u
SRC="$(cd "$(dirname "$0")" && pwd)"
TARGET_ARG="${1:-e14p}"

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
elif command -v mn10300-elf-as >/dev/null 2>&1; then
  AS=mn10300-elf-as
  LD=mn10300-elf-ld
  OBJCOPY=mn10300-elf-objcopy
  OBJDUMP=mn10300-elf-objdump
  NM=mn10300-elf-nm
  READELF=mn10300-elf-readelf
else
  echo "ERROR: MN10300/AM33 GNU binutils not found." >&2
  echo "Install am33_2.0-linux-gnu / mn10300-elf binutils or set MN10300_BINUTILS=<build-dir>." >&2
  echo "Note: end users do NOT need this script; run 'python patch_firmware.py <firmware.BIN>' directly." >&2
  exit 1
fi

build_one() {
  local T="$1"
  local W="/tmp/ccwheel_5p_$T"
  local LD_FILE="ccwheel_5p.ld"
  local AS_FLAGS=""
  local PRE_NAME="prebuilt.json"
  local OUT_SUB="$SRC/build"
  if [ "$T" = "e143" ]; then
    LD_FILE="ccwheel_5p_e143.ld"
    AS_FLAGS="--defsym TARGET_E143=1"
    PRE_NAME="prebuilt_e143.json"
    OUT_SUB="$SRC/build/e143"
  fi
  rm -rf "$W" && mkdir -p "$W/build"
  cp "$SRC/ccwheel_5p.s" "$SRC/$LD_FILE" "$W/" || exit 1
  cd "$W" || exit 1
  "$AS" $AS_FLAGS -o x.o ccwheel_5p.s || { echo "AS ($T) FAILED"; exit 1; }
  "$LD" --emit-relocs -T "$LD_FILE" -o x.elf x.o || { echo "LD ($T) FAILED"; exit 1; }
  for s in hookC3DAllow hookVDPack hookVDPack2 hookStrokePaint hookP hookM hookS hookG hookWDec hookWInc hookLVZones hookReset hookRefresh hookPostWrite hookCtor5028 text; do
    "$OBJCOPY" -O binary -j ".$s" x.elf "build/$s.bin" || { echo "OBJCOPY $s ($T) FAILED"; exit 1; }
  done
  "$OBJDUMP" -d x.elf > build/ccwheel_5p.dis.txt 2>&1
  "$NM" -n x.elf > build/symbols.txt 2>&1
  "$READELF" -r x.elf > build/relocs.txt 2>&1 || { echo "READELF ($T) FAILED"; exit 1; }

  if command -v python3 >/dev/null 2>&1; then
    python3 - "$SRC" "$W/build" "$LD_FILE" "$PRE_NAME" "$T" <<'PYEOF'
import hashlib, json, os, re, sys

src, bdir, ld_file, pre_name, tname = sys.argv[1:]
ld_txt = open(os.path.join(src, ld_file), encoding='utf-8').read()
m_cave = re.search(r'\.text\s+(0x[0-9a-fA-F]+)', ld_txt)
assert m_cave, f'cannot find .text address in {ld_file}'
base_cave = int(m_cave.group(1), 16)

sec_vmas = {'text': base_cave}
for m in re.finditer(r'\.([A-Za-z0-9_]+)\s+(0x[0-9a-fA-F]+)\s*:', ld_txt):
    name, addr = m.group(1), int(m.group(2), 16)
    if name != 'text':
        sec_vmas[name] = addr

sections = {fn[:-4]: open(os.path.join(bdir, fn), 'rb').read().hex()
            for fn in sorted(os.listdir(bdir)) if fn.endswith('.bin')}
text_end = base_cave + len(bytes.fromhex(sections['text']))

syms = {}
with open(os.path.join(bdir, 'symbols.txt'), encoding='utf-8') as f:
    for line in f:
        p = line.strip().split()
        if len(p) >= 3:
            syms[p[2]] = f'0x{int(p[0], 16):08x}'

relocs = []
cur_sec = None
with open(os.path.join(bdir, 'relocs.txt'), encoding='utf-8') as f:
    for line in f:
        ms = re.match(r"Relocation section '\.rela\.([^']+)'", line)
        if ms:
            cur_sec = ms.group(1)
            continue
        if cur_sec not in sec_vmas:
            continue
        parts = line.split()
        if len(parts) >= 5 and parts[2].startswith('R_MN10300_'):
            off_vma = int(parts[0], 16)
            rtype = parts[2]
            sym_val = int(parts[3], 16)
            in_text = (base_cave <= sym_val < text_end)
            off = off_vma - sec_vmas[cur_sec]
            if rtype == 'R_MN10300_32':
                if in_text:
                    relocs.append([cur_sec, off, 1])
            elif rtype == 'R_MN10300_PCREL32':
                if cur_sec == 'text' and not in_text:
                    relocs.append([cur_sec, off, -1])
                elif cur_sec != 'text' and in_text:
                    relocs.append([cur_sec, off, 1])
            elif rtype in ('R_MN10300_PCREL8', 'R_MN10300_PCREL16'):
                assert (cur_sec == 'text') == in_text, f'cross-section {rtype} in {cur_sec}: {line.strip()}'

rel_meta = {'base_cave': f'0x{base_cave:08x}', 'cave_align': 16, 'relocs': relocs}
with open(os.path.join(bdir, 'relocs.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(rel_meta, f, indent=2)
    f.write('\n')

doc = {
    'schema': 1,
    'target': f'ccwheel-5p-{tname}',
    'base_sha256_prefix': '9c43cf0ff5ef7a97' if tname == 'e14p' else '7f791611580925f3',
    'base_cave': f'0x{base_cave:08x}',
    'cave_align': 16,
    'sources_sha256': {
        fn: hashlib.sha256(open(os.path.join(src, fn), 'rb').read()).hexdigest()
        for fn in ('ccwheel_5p.s', ld_file)
    },
    'symbols': syms,
    'relocs': relocs,
    'sections': sections,
}
with open(os.path.join(src, pre_name), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(doc, f, indent=2)
    f.write('\n')
print(f'updated {os.path.join(src, pre_name)} ({len(relocs)} relocs)')
PYEOF
  fi

  mkdir -p "$OUT_SUB" && cp build/*.bin build/ccwheel_5p.dis.txt build/symbols.txt build/relocs.txt build/relocs.json "$OUT_SUB/"
  ls -la build/*.bin | awk '{print $5, $9}'
}

if [ "$TARGET_ARG" = "all" ]; then
  build_one e14p || exit 1
  build_one e143 || exit 1
else
  build_one "$TARGET_ARG" || exit 1
fi
