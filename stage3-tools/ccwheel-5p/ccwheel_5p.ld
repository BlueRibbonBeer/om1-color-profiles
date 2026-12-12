/* CCWheel-5P (OM-1 II ported base lineage): hook sites, cave, and firmware symbols. */
SECTIONS {
  .hookC3DAllow    0x61048dc5 : { *(.hookC3DAllow) }    /* 20 bytes: allow C3D kind 0, 1, 2, 9 */
  .hookVDPack      0x60b129df : { *(.hookVDPack) }      /* 10 bytes: VARIOUS_DRAW case 0 -> 12-zone + cursor */
  .hookVDPack2     0x60cc23fe : { *(.hookVDPack2) }     /* 10 bytes: second VARIOUS_DRAW case 0 packer */
  .hookStrokePaint 0x61046648 : { *(.hookStrokePaint) } /* 12 bytes: C3D active polygon stroke paint color */
  .hookP           0x60540c39 : { *(.hookP) }           /*  6 bytes: request packer */
  .hookM           0x60ba9c4f : { *(.hookM) }           /*  6 bytes: settings-being-modified handler */
  .hookS           0x6006356f : { *(.hookS) }           /*  5 bytes: property setter core */
  .hookG           0x60063401 : { *(.hookG) }           /*  6 bytes: property getter (caller-aware) */
  .hookWDec        0x611a4a6f : { *(.hookWDec) }        /*  5 bytes: spinbox widget dec entry */
  .hookWInc        0x611a4ae6 : { *(.hookWInc) }        /*  5 bytes: spinbox widget inc entry */
  .hookLVZones     0x6045f8ab : { *(.hookLVZones) }     /* 13 bytes: LV 2948B pkt 12-zone copy */
  .hookReset       0x611a91b2 : { *(.hookReset) }       /*  5 bytes: Color Creator long-press OK reset */
  .hookRefresh     0x603f6932 : { *(.hookRefresh) }     /*  7 bytes: refresh caller tail (per-profile Sharp/Contrast + 12-zone) */
  .hookPostWrite   0x603e7f33 : { *(.hookPostWrite) }   /*  6 bytes: settings post-write dispatch */
  .hookCtor5028    0x611aed43 : { *(.hookCtor5028) }    /*  7 bytes: guard 5028 wheel ctor SetSetting(111, 21) */
  .text            0x6030f05b : { *(.text) }            /* cave in section 1 (must end before 0x603106e0) */
}

vd_cont           = 0x60b12a3c;                 /* mov a0,(20,sp) ; jmp 0x60b12b13 */
vd2_cont          = 0x60cc2851;                 /* call 0x60bb92ca in second VD packer */
stroke_paint_cont = 0x61046654;                 /* call 0x61048136 to set active stroke RGBA */
pack_next         = 0x60540c5a;                 /* packer family-12 test */
pack_copy         = 0x60540c3f;                 /* packer stock zone copy for native family 11 */
mod_next          = 0x60ba9c55;                 /* modified handler after replaced instructions */
mod_ret           = 0x60ba9d48;                 /* modified handler clean return (mov 1,d0; ret) */
set_next          = 0x60063574;                 /* setter core after replaced instructions */
get_a             = 0x60063407;                 /* getter: no object given, find it */
get_b             = 0x60063417;                 /* getter: read from object */
wdec_next         = 0x611a4a74;                 /* widget dec after prologue */
winc_next         = 0x611a4aeb;                 /* widget inc after prologue */
lvz_cont          = 0x6045f8b8;                 /* LV pkt builder right after 12-zone loop */
reset_next        = 0x611a91b7;                 /* Color Creator long-press OK handler after prologue */
pm_row_cont       = 0x611ae281;                 /* PM left-bar item list common continuation */
pw_cont           = 0x603e7f42;                 /* writer post-write continuation */
inner_get         = 0x603e75f1;                 /* settings getter inner */
refresh_call      = 0x603f6818;                 /* picture-mode refresh caller */
get_client        = 0x60b7b75f;                 /* settings client accessor */
ctor5028_cont     = 0x611aed4a;                 /* 5028 wheel ctor: proceed to write 111=21 */
ctor5028_skip     = 0x611aed7a;                 /* 5028 wheel ctor: keep 111 (21 or 54..57) */

getter            = 0x603e63fb;                 /* (d0 = sid) -> d0 = UI value */
reader            = 0x603e94a4;                 /* (d0 = 0, d1 = 1, a0 = sid) -> d0 = raw value */
writer            = 0x603e94bd;                 /* (d0 = 0, d1 = 2, a0 = sid, a1 = val) */
pget              = 0x60063401;                 /* (d0 = prop, d1 = part, a0 = 0) -> d0, call [d2,d3],12 */
pset              = 0x600634b2;                 /* (d0 = prop, d1 = part, a0 = 0, a1 = val), call [d2,d3,a2,a3],40 */
pfind             = 0x60062554;                 /* (d0 = prop) -> a0 = object, call [d2],20 */
pread             = 0x60063aa1;                 /* (d0 = prop, d1 = part, a0 = object) -> d0, call [d2,d3],12 */
