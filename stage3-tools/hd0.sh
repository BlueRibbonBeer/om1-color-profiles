cd /root/dis
H="python3 -I /mnt/c/Users/Administrator/Desktop/OMS/stage3-tools/hdfile.py"
echo "#### head of blk_0100"; $H blk_0100.bin 0 0x80
echo "#### around chColorCreator2Saturation (0x1a56500)"; $H blk_0100.bin 1a56480 0x200
echo "#### around 0x1a647a0"; $H blk_0100.bin 1a64780 0x120
