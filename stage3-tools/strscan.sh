cd /root/dis
for b in blk_0100.bin blk_0101.bin blk_0102.bin blk_0106.bin blk_0107.bin blk_010e.bin; do
  python3 -I /mnt/c/Users/Administrator/Desktop/OMS/stage3-tools/strscan.py $b 6 'colortone' 'colorcreator' 'color_creator' 'creator2' 'cc2' 'vivid' 'monochromecreator' 'colorprofile' 'profile'
done
