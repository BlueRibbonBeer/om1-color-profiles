#!/bin/bash
# CCWheel-5P: assemble + link (--emit-relocs) + split hook sections, export symbols/relocs, and refresh prebuilt.json.
set -u
W=/tmp/ccwheel_5p
SRC="$(cd "$(dirname "$0")" && pwd)"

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
  echo "Note: end users do NOT need this script; run 'python patch_firmware.py <OM1-2-PORT-VERSION.BIN>' directly." >&2
  exit 1
fi

rm -rf "$W" && mkdir -p "$W/build"
cp "$SRC/ccwheel_5p.s" "$SRC/ccwheel_5p.ld" "$W/" || exit 1
cd "$W" || exit 1
"$AS" -o x.o ccwheel_5p.s || { echo "AS FAILED"; exit 1; }
"$LD" --emit-relocs -T ccwheel_5p.ld -o x.elf x.o || { echo "LD FAILED"; exit 1; }
for s in hookC3DAllow hookVDPack hookVDPack2 hookStrokePaint hookP hookM hookS hookG hookWDec hookWInc hookLVZones hookReset hookRefresh hookPostWrite hookCtor5028 text; do
  "$OBJCOPY" -O binary -j ".$s" x.elf "build/$s.bin" || { echo "OBJCOPY $s FAILED"; exit 1; }
done
"$OBJDUMP" -d x.elf > build/ccwheel_5p.dis.txt 2>&1
"$NM" -n x.elf > build/symbols.txt 2>&1
"$READELF" -r x.elf > build/relocs.txt 2>&1 || { echo "READELF FAILED"; exit 1; }

if command -v python3 >/dev/null 2>&1; then
  python3 - "$SRC" "$W/build" <<'PYEOF'
import hashlib, json, os, re, sys

src, bdir = sys.argv[1], sys.argv[2]
ld_txt = open(os.path.join(src, 'ccwheel_5p.ld'), encoding='utf-8').read()
m_cave = re.search(r'\.text\s+(0x[0-9a-fA-F]+)', ld_txt)
assert m_cave, 'cannot find .text address in ccwheel_5p.ld'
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
    'target': 'ccwheel-5p',
    'base_sha256_prefix': '9c43cf0ff5ef7a97',
    'base_cave': f'0x{base_cave:08x}',
    'cave_align': 16,
    'sources_sha256': {
        fn: hashlib.sha256(open(os.path.join(src, fn), 'rb').read()).hexdigest()
        for fn in ('ccwheel_5p.s', 'ccwheel_5p.ld')
    },
    'symbols': syms,
    'relocs': relocs,
    'sections': sections,
}
with open(os.path.join(src, 'prebuilt.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(doc, f, indent=2)
    f.write('\n')
print(f'updated {os.path.join(src, "prebuilt.json")} ({len(relocs)} relocs)')
PYEOF
fi

rm -rf "$SRC/build" && mkdir -p "$SRC/build" && cp build/*.bin build/ccwheel_5p.dis.txt build/symbols.txt build/relocs.txt build/relocs.json "$SRC/build/"
ls -la build/*.bin | awk '{print $5, $9}'
