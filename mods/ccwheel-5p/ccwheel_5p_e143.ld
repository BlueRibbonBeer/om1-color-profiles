/* CCWheel-5P (stock OM-1 v1.9 E143 lineage): hook sites, cave, and firmware symbols. */
SECTIONS {
  .hookC3DAllow    0x6103eab1 : { *(.hookC3DAllow) }    /* 16 bytes: jmp cave_c3d_allow + nops */
  .hookVDPack      0x60b075c5 : { *(.hookVDPack) }      /* 10 bytes: VARIOUS_DRAW case 0 -> 12-zone + cursor */
  .hookVDPack2     0x60cb3a74 : { *(.hookVDPack2) }     /* 10 bytes: second VARIOUS_DRAW case 0 packer */
  .hookStrokePaint 0x6103c54e : { *(.hookStrokePaint) } /* 12 bytes: C3D active polygon stroke paint color */
  .hookP           0x6056398e : { *(.hookP) }           /*  6 bytes: request packer */
  .hookM           0x60b9ce94 : { *(.hookM) }           /*  6 bytes: settings-being-modified handler */
  .hookS           0x60062968 : { *(.hookS) }           /*  5 bytes: property setter core */
  .hookG           0x600627fa : { *(.hookG) }           /*  6 bytes: property getter (caller-aware) */
  .hookWDec        0x61195a51 : { *(.hookWDec) }        /*  5 bytes: spinbox widget dec entry */
  .hookWInc        0x61195ac8 : { *(.hookWInc) }        /*  5 bytes: spinbox widget inc entry */
  .hookLVZones     0x604681b8 : { *(.hookLVZones) }     /* 13 bytes: LV 2948B pkt 12-zone copy */
  .hookReset       0x6119a120 : { *(.hookReset) }       /*  5 bytes: Color Creator long-press OK reset */
  .hookRefresh     0x603fa861 : { *(.hookRefresh) }     /*  7 bytes: refresh caller tail */
  .hookPostWrite   0x603e7588 : { *(.hookPostWrite) }   /*  6 bytes: settings post-write dispatch */
  .hookCtor5028    0x611a0348 : { *(.hookCtor5028) }    /*  7 bytes: guard 5028 wheel ctor SetSetting(111, 21) */
  .text            0x602f505b : { *(.text) }            /* cave in section 1 (relocatable) */
}

vd_cont           = 0x60b07626;
vd2_cont          = 0x60cb3ec7;
stroke_paint_cont = 0x6103c55a;
pack_next         = 0x605639af;
pack_copy         = 0x60563994;
mod_next          = 0x60b9ce9a;
mod_ret           = 0x60b9cf8d;
set_next          = 0x6006296d;
get_a             = 0x60062800;
get_b             = 0x60062810;
wdec_next         = 0x61195a56;
winc_next         = 0x61195acd;
lvz_cont          = 0x604681c5;
reset_next        = 0x6119a125;
pm_row_cont       = 0x6119f94a;
pw_cont           = 0x603e7597;
inner_get         = 0x603e6c46;
refresh_call      = 0x603fa747;
get_client        = 0x60b6f410;
ctor5028_cont     = 0x611a034f;
ctor5028_skip     = 0x611a037f;

getter            = 0x603e5bc8;
reader            = 0x603e8b33;
writer            = 0x603e8b4c;
pget              = 0x600627fa;
pset              = 0x600628ab;
pfind             = 0x6006194d;
pread             = 0x60062e9a;
