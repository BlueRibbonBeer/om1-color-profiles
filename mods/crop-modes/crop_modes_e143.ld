/* Crop Modes (5:4, XPan 65:24, 21:9 + live-view frame lines) — Stock OM-1 v1.9 (E143). */
SECTIONS {
  .hook_crs   0x600605fd : { *(.hook_crs) }   /* 8 B: Store M save without callback -> cr_sin */
  .hook_crb   0x60060688 : { *(.hook_crb) }   /* 6 B: Store M save buffer -> cr_sbuf */
  .hook_ic    0x610dc004 : { *(.hook_ic) }    /* 6 B: OSD icon getter -> cr_ic */
  .hook_str   0x610dc099 : { *(.hook_str) }   /* 6 B: OSD string getter -> cr_str */
  .hook_gx    0x610dca09 : { *(.hook_gx) }    /* 6 B: GUI state change -> cr_gx_hook (start-up restore) */
  .hook_si    0x6120bc18 : { *(.hook_si) }    /* 6 B: shooting screen updater -> cr_si (cr_chk safety net) */
  .hook_crg   0x611ac7c5 : { *(.hook_crg) }   /* 6 B: GUI screen spec ratio byte -> cr_spec (AF target) */
  .hook_crh   0x60da8289 : { *(.hook_crh) }   /* 6 B: Set_Histogram_CalcMode -> cr_dhm (histogram trim) */
  .hook_crk   0x610f9c4f : { *(.hook_crk) }   /* 6 B: SimplePlayCommon aspect classify -> cr_pbk1 */
  .hook_crq   0x60c6235c : { *(.hook_crq) }   /* 5 B: Cmp_PlayComponentBase record-mode lookup -> cr_pqo */
  .hook_crr   0x610f9bff : { *(.hook_crr) }   /* 8 B: SimplePlayCommon quality lookup -> cr_pqg */
  .hook_cz1   0x60bf4dab : { *(.hook_cz1) }   /* 5 B: getZoomArea getAspectRatio -> cr_za1 */
  .hook_cz2   0x60bf38d4 : { *(.hook_cz2) }   /* 5 B: adjustZoomFrameLimitPos getAspectRatio -> cr_za2 */
  .hook_cz3   0x611d9009 : { *(.hook_cz3) }   /* 6 B: Image Aspect screen size-record lookup -> cr_szr */
  .hook_blk   0x611a93c0 : { *(.hook_blk) }   /* 5 B: grid line lookup loop end -> cr_btail */
  .text       0x602fa000 : { *(.text) }       /* relocatable cave in Section 1 */
}

/* Live-view / preview switch join targets */
cr_os_j      = 0x60bf462b;
cr_fz_j      = 0x60bf483b;
cr_ta_j      = 0x60bf4a5e;
cr_sa_j      = 0x60bfdd4f;
cr_sb_j      = 0x60c0cacf;
cr_sc_j      = 0x60c0e9bc;
cr_pb_j      = 0x60c4cb2e;
cr_lr_j      = 0x60bd7ac7;
cr_oa_j      = 0x60bf44cd;

/* Store M save guard */
cr_ef        = 0x60060379;
cr_sin_back  = 0x60060605;
cr_sb_back   = 0x6006068e;

/* OS / settings / GUI primitives */
cr_gv0       = 0x610e42e1;   /* GUI setting getter */
ar_setv      = 0x6106f097;   /* facade SetValue(d0=sid, d1=val) */
ar_getv      = 0x6106f14d;   /* facade GetValue(d0=sid) -> d0 */
LOCK         = 0x60074ede;
UNLOCK       = 0x60074f27;
get_tid      = 0x6003193e;
sx_set_orig  = 0x60b9ce94;   /* facade SetValue inner target (ccwheel hookM) */

/* Hook continuations */
ic_get_nz    = 0x610dc00e;   /* mov (0x60370af8),a0; ... retf */
str_lang     = 0x610dc0b0;
str_back     = 0x610dc09f;
gx_back      = 0x610dca0f;
si_back      = 0x6120bc1e;
cr_spec_back = 0x611ac7cb;
cr_dhm_back  = 0x60da828f;
cr_pbk1_back = 0x610f9c55;
cr_pq_back   = 0x60c62361;
cr_pqg_back  = 0x610f9c07;
cr_gar       = 0x60bf3f7e;
cr_za1_back  = 0x60bf4db0;
cr_za2_back  = 0x60bf38d9;
cr_szb       = 0x611d900f;
cr_szt       = 0x6151ee40;
gl_loop      = 0x611a936a;
gl_ret       = 0x611a93c5;

/* RAM & table addresses */
CR_GUI       = 0x60368b88;
SEC_READY    = 0xa32df1f4;
SECBITS      = 0xa32df1f8;
SI_BUF       = 0x62c98690;
CR_PQ_43     = 0x60e8d424;
CR_PQ_169    = 0x60e8d5d4;
