cd /root/dis
for b in blk_0100.bin blk_0101.bin blk_0102.bin blk_0106.bin blk_0107.bin blk_010e.bin; do
  echo "#### $b"
  python3 -I /mnt/c/Users/Administrator/Desktop/OMS/stage3-tools/strscan.py $b 5 'COLORTONE_COLOR_CREATOR_2' 'COLOR_CREATOR_2_SET' 'creator_?2' 'colortone_type' 'cc2' 'artfilter' 'art_filter' 2>&1 | tail -30
done
