cd /root/dis
ls -la /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-base-main.bin blk_0100.bin
sha256sum blk_0100.bin /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-base-main.bin | cut -c1-20
for s in chColorCreator2Saturation mode_color_creator_2_vivid 'ArtFilterMode           ' BackGroundCtrl::setColorCreatorScpEvent COLORTONE_COLOR_CREATOR_2_SET1; do
  python3 -I - /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-base-main.bin "$s" <<'PY'
import sys
d = open(sys.argv[1], 'rb').read(); s = sys.argv[2].encode()
i = d.find(s); n = 0
while i >= 0: n += 1; i = d.find(s, i + 1)
print('main block: %-40s x%d first @%08x (runtime %08x)' % (sys.argv[2], n, d.find(s), d.find(s) + 0x60021020))
PY
done
