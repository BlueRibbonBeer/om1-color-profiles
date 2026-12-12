"""Walk a firmware container with om-emu's olyfw.py and write every descrambled block into an output dir.

    python -I fw_unpack.py <container.BIN> <out_dir>
Prints one line per block (type, model, load address, length, version, flags, checksum) and the sha256 of each
decoded body.  The container itself is only read.
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'om-emu', 'tools'))
import olyfw  # noqa: E402

path, outdir = sys.argv[1], sys.argv[2]
os.makedirs(outdir, exist_ok=True)
f = open(path, 'rb').read()
blocks, end = olyfw.walk(f)
print('file=%s size=%d parsed_to=%#x blocks=%d' % (os.path.basename(path), len(f), end, len(blocks)))
for off, hd, dbody in blocks:
    name = 'blk%08x.%s.%04x.bin' % (off, hd['typ'].decode(errors='replace'), hd['flags'])
    line = '@%#010x %-2s model=%s load=%#010x len=%#x ver=%#06x flags=%#06x scram=%s cksum_ok=%s' % (
        off, hd['typ'].decode(errors='replace'), hd['model'], hd['load'], hd['len'], hd['ver'], hd['flags'],
        hd['scrambled'], hd.get('cksum_ok'))
    if dbody is None:
        print(line, 'ERROR', hd.get('error'))
        continue
    open(os.path.join(outdir, name), 'wb').write(dbody)
    print(line, 'sha256=%s -> %s' % (hashlib.sha256(dbody).hexdigest(), name))
if end < len(f):
    print('trailing @%#x: %d bytes' % (end, len(f) - end))
