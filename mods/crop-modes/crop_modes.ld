/* Crop Modes (5:4, XPan 65:24, 21:9 + live-view frame lines) — OM-1 II ported base (E14P). */
SECTIONS {
  .hook_crs   0x60061204 : { *(.hook_crs) }   /* 8 B: Store M save without callback -> cr_sin */
  .hook_crb   0x6006128f : { *(.hook_crb) }   /* 6 B: Store M save buffer -> cr_sbuf */
  .hook_ic    0x610e9069 : { *(.hook_ic) }    /* 6 B: OSD icon getter -> cr_ic */
  .hook_str   0x610e90fe : { *(.hook_str) }   /* 6 B: OSD string getter -> cr_str */
  .hook_gx    0x610e9a6e : { *(.hook_gx) }    /* 6 B: GUI state change -> cr_gx_hook (start-up restore) */
  .hook_si    0x6121bbde : { *(.hook_si) }    /* 6 B: shooting screen updater -> cr_si (cr_chk safety net) */
  .hook_crg   0x611bb3eb : { *(.hook_crg) }   /* 6 B: GUI screen spec ratio byte -> cr_spec (AF target) */
  .hook_crh   0x60db93d1 : { *(.hook_crh) }   /* 6 B: Set_Histogram_CalcMode -> cr_dhm (histogram trim) */
  .hook_crk   0x61106fbf : { *(.hook_crk) }   /* 6 B: SimplePlayCommon aspect classify -> cr_pbk1 */
  .hook_crq   0x60c6fc40 : { *(.hook_crq) }   /* 5 B: Cmp_PlayComponentBase record-mode lookup -> cr_pqo */
  .hook_crr   0x61106f6f : { *(.hook_crr) }   /* 8 B: SimplePlayCommon quality lookup -> cr_pqg */
  .hook_cz1   0x60c0439e : { *(.hook_cz1) }   /* 5 B: getZoomArea getAspectRatio -> cr_za1 */
  .hook_cz2   0x60c02eac : { *(.hook_cz2) }   /* 5 B: adjustZoomFrameLimitPos getAspectRatio -> cr_za2 */
  .hook_cz3   0x611e7aab : { *(.hook_cz3) }   /* 6 B: Image Aspect screen size-record lookup -> cr_szr */
  .hook_blk   0x611b7fe6 : { *(.hook_blk) }   /* 5 B: grid line lookup loop end -> cr_btail */
  .text       0x60312000 : { *(.text) }       /* relocatable cave in Section 1 */
}

/* Live-view / preview switch join targets */
cr_os_j      = 0x60c03c0f;
cr_fz_j      = 0x60c03e1f;
cr_ta_j      = 0x60c04042;
cr_sa_j      = 0x60c0d479;
cr_sb_j      = 0x60c1a4b2;
cr_sc_j      = 0x60c1c39f;
cr_pb_j      = 0x60c5a363;
cr_lr_j      = 0x60be6e10;
cr_oa_j      = 0x60c03aaa;

/* Store M save guard */
cr_ef        = 0x60060f80;
cr_sin_back  = 0x6006120c;
cr_sb_back   = 0x60061295;

/* OS / settings / GUI primitives */
cr_gv0       = 0x610f1346;   /* GUI setting getter */
ar_setv      = 0x61080527;   /* facade SetValue(d0=sid, d1=val) */
ar_getv      = 0x610805dd;   /* facade GetValue(d0=sid) -> d0 */
LOCK         = 0x60076960;
UNLOCK       = 0x600769a9;
get_tid      = 0x6003193e;
sx_set_orig  = 0x60ba9c4f;   /* facade SetValue inner target (ccwheel hookM) */

/* Hook continuations */
ic_get_nz    = 0x610e9073;   /* mov (0x6036fa40),a0; ... retf */
str_lang     = 0x610e9115;
str_back     = 0x610e9104;
gx_back      = 0x610e9a74;
si_back      = 0x6121bbe4;
cr_spec_back = 0x611bb3f1;
cr_dhm_back  = 0x60db93d7;
cr_pbk1_back = 0x61106fc5;
cr_pq_back   = 0x60c6fc45;
cr_pqg_back  = 0x61106f77;
cr_gar       = 0x60c03559;
cr_za1_back  = 0x60c043a3;
cr_za2_back  = 0x60c02eb1;
cr_szb       = 0x611e7ab1;
cr_szt       = 0x6153e8f0;
gl_loop      = 0x611b7f90;
gl_ret       = 0x611b7feb;

/* RAM & table addresses */
CR_GUI       = 0x603679cc;
SEC_READY    = 0xa32df2cc;
SECBITS      = 0xa32df2d0;
SI_BUF       = 0x62cf0c30;
CR_PQ_43     = 0x60ea01f0;
CR_PQ_169    = 0x60ea03a0;
