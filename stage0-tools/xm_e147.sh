#!/bin/bash
# E147 (OM-3) runtime addresses caduceus-om3's editor.ld names, located in E146
cd /root/s0
F="0x603f0111:sget 0x603f039d:aget 0x60bb528f:manager 0x60b86de7:stock_get 0x60b86e09:stock_cnt 0x60b8696a:facade 0x610cd5c4:prop_set 0x610cd5ac:ds_get \
0x610fd8ef:gui_get 0x60063380:nf_get 0x61085dbb:ar_getv 0x61085d05:ar_setv 0x60518381:color_builder 0x6122393a:wheel_init 0x61223acd:wheel_child_get 0x61223ef7:wheel_up 0x612241b6:wheel_down \
0x61225d52:wheel_event 0x6122661b:wheel_info 0x611b20ea:refresh 0x6125becc:pm_event 0x611bd814:row_build 0x6129b9f0:mono_cycle 0x6129ba07:pmod_site 0x610f6834:img_load2 0x610eafe0:img_load1 0x60b1d08d:poly_producer 0x60b1ced8:draw_fn \
0x611c20ad:pm_screen_build 0x611c2243:pm_open 0x611c22ae:pm_up 0x611c232d:pm_down 0x611c2481:pm_left 0x611c25dc:pm_right 0x611c274b:pm_rear 0x611c28ac:pm_front 0x611c29ef:pm_info 0x611c3b20:pm_touch 0x610f5f88:dispatch 0x61287fb4:curve_ctor 0x612981c8:chg_background 0x605197d7:hook_tone_site 0x60518fa4:tone_next 0x605196fb:mx_ret 0x6051485a:hook_mx_site"
echo "===== E147 -> E146 ====="
python3 -I /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/xmatch.py e147.bin 0x60021020 e146.bin 0x60021020 $F
echo "===== E147 -> E143 (notation 0x50000000) ====="
python3 -I /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/xmatch.py e147.bin 0x60021020 e143.bin 0x50000000 $F
