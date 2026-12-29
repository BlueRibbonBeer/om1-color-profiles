/* Linker script for OM-1 II ported (E14P) Half-Frame Diptych Mod — A53 + PlayDB/DCF */
SECTIONS {
  /* Section 1 cold-boot safe trampoline cave (2,640 B pure 0xFF, already inside END1 = 0x6034d000) */
  .dp_boot      0x60310b40 : { *(.dp_boot) }

  /* Section 6 post-boot extension cave (952 KiB pure 0xFF, END6 @ 0x60045f1d advanced) */
  .dp_ext       0x60f42000 : { *(.dp_ext) }

  /* Chained Aspect Menu / AF / Store M hooks */
  .hook_ic      0x610e9069 : { *(.hook_ic) }
  .hook_str     0x610e90fe : { *(.hook_str) }
  .hook_crg     0x611bb3eb : { *(.hook_crg) }
  .hook_crs     0x60061204 : { *(.hook_crs) }
  .hook_crb     0x6006128f : { *(.hook_crb) }

  /* Post-boot GUI clock hook to spawn background watcher task once */
  .hook_clock   0x610f0ab8 : { *(.hook_clock) }

  /* Non-destructive VSC IMG2 commit & level trampolines for status/progress bar */
  .hook_dp_img2 0x60209455 : { *(.hook_dp_img2) }
  .hook_dp_lvl  0x602094e9 : { *(.hook_dp_lvl) }

  /* TH Live View entry hook for true Tier-2 split-screen right-half viewport */
  .hook_dp_th   0x601e9d88 : { *(.hook_dp_th) }

  /* RecView setting getter hook: suppress single-shot RecView in Diptych mode */
  .hook_dp_rv   0x60c0b624 : { *(.hook_dp_rv) }

  /* Chained CapThr_ThroughImage aspect hooks (Touch-AF getMovableArea / startTouchAF / LV Zoom) */
  .hook_cz1     0x60c0439e : { *(.hook_cz1) }
  .hook_cz2     0x60c02eac : { *(.hook_cz2) }
}

/* Verified E14P Resume Targets */
ic_get_nz       = 0x610e9073;
str_lang        = 0x610e9115;
str_back        = 0x610e9104;
cr_spec_back    = 0x611bb3f1;
cr_ef           = 0x60060f80;
cr_sin_back     = 0x6006120c;
cr_sbuf_back    = 0x60061295;
clock_back      = 0x610f0abd;
dp_native_img2  = 0x6020945d;
dp_native_skip  = 0x60209482;
dp_native_lvl   = 0x602094ee;
ov_hold         = 0x60207652;
dp_th_dump      = 0x601ee02f;
dp_th_resume    = 0x601e9d90;
cr_gar          = 0x60c03559;
cz1_back        = 0x60c043a3;
cz2_back        = 0x60c02eb1;

/* Verified E14P Globals */
SEC_READY       = 0xa32df2cc;
SECBITS         = 0xa32df2d0;
A53_WARM_FLAG   = 0xa32a8749;
a53_pwr_qid     = 0x600435e0;
MS_A            = 0x6035f980;
MS_B            = 0x6035f988;
MS_C            = 0x6035f990;
DP_CR_BUF       = 0xa373d280;
CR_A1           = 0x62920986;
CR_M44          = 0x62946da0;
GUI_STATE       = 0x603679e4;
CR_GUI          = 0x603679cc;   /* pointer to GUI state class byte (<5 & !=3 shooting, 5..7 playback) */
TH_PERMIT       = 0xa32db38c;   /* Live View TH permit mask: bit0=TFT(ch=2), bit1=EVF(ch=1) */
EYE_WORD        = 0xa32c1f44;
USCLK           = 0x98900284;

/* Verified E14P OS / Heap / Sync / File I/O */
gv_fn           = 0x610f1346;
getter          = 0x60063401;
aget            = 0x603e63fb;
malloc          = 0x6002407f;
free            = 0x600240b1;
LOCK            = 0x60076960;
UNLOCK          = 0x600769a9;
FLUSH           = 0x6007112c;
WINMAP          = 0x600712db;
sdl_task_create = 0x6004dab9;
sdl_task_start  = 0x60030899;
sdl_dly_tsk     = 0x60031581;
sdl_ext_tsk     = 0x60031808;
OS_FOPEN        = 0x608d01c9;
OS_FCLOSE       = 0x608d01d2;
fwrite          = 0x608d0250;
OS_FREAD        = 0x608d035e;
OS_FTELL        = 0x608d03ee;
OS_FSEEK        = 0x608d0458;

/* Verified E14P PlayDB / DCF */
dcffnode_get    = 0x608af9ba;
dcffnode_count  = 0x608b010f;
dcf_regist_file = 0x608b1876;
dcfnum_exec     = 0x608b2c99;

/* Verified E14P Pool / 64-bit DMA / Cortex-A53 IPC */
s2_pool_alloc   = 0x6054a125;
s2_pool_free    = 0x6054a21c;
s2_dma_copy     = 0x604a2415;
a53_pwr_sync    = 0x6004f437;
a53_cpu_rpc     = 0x60057571;
a53_isc_send    = 0x6004cfdb;
a53_isc_recv    = 0x6004cfe9;
a53_isc_poll    = 0x60ace031;
a53_isc_alloc   = 0x6004cffd;
a53_isc_free    = 0x6004d007;
a53_isc_attach  = 0x6004d011;
a53_isc_detach  = 0x6004d01b;
