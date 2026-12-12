#!/bin/bash
# E143's settings-store functions (om-emu docs/om1-settings-spec.md, disassembly notation) located in E146 and E147
cd /root/s0
F="0x503ee3bf:prop_get 0x503ee412:prop_set 0x50041e7a:elem_access 0x5004092d:registry_find 0x50040990:registry_create 0x500417da:camstate_read 0x500417b0:registry_ptr \
0x503c49ab:getter 0x503c5c26:getter_inner 0x503c5c09:getter_inner2 0x503c5ca7:set_value_map 0x503c6511:setter 0x503c49b4:set_b 0x503c49f7:set_raw_inner 0x503c681f:custom_lookup \
0x503da999:desc_lookup 0x503dadda:desc_hash 0x503da9a2:desc_lookup2 0x503dae04:desc_keyed 0x503da5dc:desc_map_raw 0x503da603:desc_inverse 0x503da8e6:desc_keyed_inv 0x503da8b8:desc_keyed_fwd \
0x50ac4afe:usr_raw_set 0x50ab51d5:usr_raw_set_inner 0x50ab51a1:usr_value_set 0x50b7df71:lock 0x50b7dfd91:unlock 0x50b7b618:usr_get 0x50b7b01c:usr_changeMode 0x50b7b5c3:usr_singleton \
0x503d9e3f:recall_list 0x503da39f:mode_defaults 0x503d9cdd:db_reset 0x503d9bf3:id_default 0x503c5473:db_init 0x503da453:default_table \
0x50b4f28b:api_vt4 0x50b4f3f4:api_vt4_dispatch 0x50b7be74:api_vt4_default 0x50b7bf0d:api_vt4_write 0x50b7d3c6:after_write1 0x50b693b0:after_write2 0x50b698ad:after_write3 0x503eecf7:commit 0x503eeba1:stage_b"
echo "===== E143 -> E146 ====="
python3 -I /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/xmatch.py e143.bin 0x50000000 e146.bin 0x60021020 $F
echo "===== E143 -> E147 ====="
python3 -I /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/xmatch.py e143.bin 0x50000000 e147.bin 0x60021020 $F
