#!/bin/bash
# CCWheel-5P: assemble + link + split hook sections, export symbols, and refresh prebuilt.json.
set -u
W=/tmp/ccwheel_5p
SRC="$(cd "$(dirname "$0")" && pwd)"

if [ -n "${MN10300_BINUTILS:-}" ] && [ -x "$MN10300_BINUTILS/gas/as-new" ]; then
  AS="$MN10300_BINUTILS/gas/as-new"
  LD="$MN10300_BINUTILS/ld/ld-new"
  OBJCOPY="$MN10300_BINUTILS/binutils/objcopy"
  OBJDUMP="$MN10300_BINUTILS/binutils/objdump"
  NM="$MN10300_BINUTILS/binutils/nm-new"
elif [ -x /root/binutils-2.43/gas/as-new ]; then
  AS=/root/binutils-2.43/gas/as-new
  LD=/root/binutils-2.43/ld/ld-new
  OBJCOPY=/root/binutils-2.43/binutils/objcopy
  OBJDUMP=/root/binutils-2.43/binutils/objdump
  NM=/root/binutils-2.43/binutils/nm-new
elif command -v am33_2.0-linux-gnu-as >/dev/null 2>&1; then
  AS=am33_2.0-linux-gnu-as
  LD=am33_2.0-linux-gnu-ld
  OBJCOPY=am33_2.0-linux-gnu-objcopy
  OBJDUMP=am33_2.0-linux-gnu-objdump
  NM=am33_2.0-linux-gnu-nm
elif command -v mn10300-elf-as >/dev/null 2>&1; then
  AS=mn10300-elf-as
  LD=mn10300-elf-ld
  OBJCOPY=mn10300-elf-objcopy
  OBJDUMP=mn10300-elf-objdump
  NM=mn10300-elf-nm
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
"$LD" -T ccwheel_5p.ld -o x.elf x.o || { echo "LD FAILED"; exit 1; }
for s in hookC3DAllow hookVDPack hookVDPack2 hookStrokePaint hookP hookM hookS hookG hookWDec hookWInc hookLVZones hookReset hookRefresh hookPostWrite hookCtor5028 text; do
  "$OBJCOPY" -O binary -j ".$s" x.elf "build/$s.bin" || { echo "OBJCOPY $s FAILED"; exit 1; }
done
"$OBJDUMP" -d x.elf > build/ccwheel_5p.dis.txt 2>&1
"$NM" -n x.elf > build/symbols.txt 2>&1
rm -rf "$SRC/build" && mkdir -p "$SRC/build" && cp build/*.bin build/ccwheel_5p.dis.txt build/symbols.txt "$SRC/build/"

if command -v python3 >/dev/null 2>&1; then
  python3 - "$SRC" <<'PYEOF'
import hashlib, json, os, sys
src = sys.argv[1]
bdir = os.path.join(src, 'build')
sections = {fn[:-4]: open(os.path.join(bdir, fn), 'rb').read().hex()
            for fn in sorted(os.listdir(bdir)) if fn.endswith('.bin')}
syms = {}
with open(os.path.join(bdir, 'symbols.txt'), encoding='utf-8') as f:
    for line in f:
        p = line.strip().split()
        if len(p) >= 3:
            syms[p[2]] = f'0x{int(p[0], 16):08x}'
doc = {
    'schema': 1,
    'target': 'ccwheel-5p',
    'base_sha256_prefix': '9c43cf0ff5ef7a97',
    'sources_sha256': {
        fn: hashlib.sha256(open(os.path.join(src, fn), 'rb').read()).hexdigest()
        for fn in ('ccwheel_5p.s', 'ccwheel_5p.ld')
    },
    'symbols': syms,
    'sections': sections,
}
with open(os.path.join(src, 'prebuilt.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(doc, f, indent=2)
    f.write('\n')
print(f'updated {os.path.join(src, "prebuilt.json")}')
PYEOF
fi

ls -la build/*.bin | awk '{print $5, $9}'
