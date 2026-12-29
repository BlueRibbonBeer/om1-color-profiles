/* Linker script for Stock OM-1 v1.9 (E143) Half-Frame Diptych Mod — A53 + PlayDB/DCF */
SECTIONS {
  /* Section 1 cold-boot safe trampoline cave (relocatable within 0x602f5000..0x6034d000) */
  .dp_boot      0x602f5000 : { *(.dp_boot) }

  /* Section 6 post-boot extension cave (relocatable within 0x60f29000..0x6102b000, END6 @ 0x60045e52) */
  .dp_ext       0x60f29000 : { *(.dp_ext) }

  /* Chained Aspect Menu / AF / Store M hooks */
  .hook_ic      0x610dc004 : { *(.hook_ic) }
  .hook_str     0x610dc099 : { *(.hook_str) }
  .hook_crg     0x611ac7c5 : { *(.hook_crg) }
  .hook_crs     0x600605fd : { *(.hook_crs) }
  .hook_crb     0x60060688 : { *(.hook_crb) }

  /* Post-boot GUI clock hook to spawn background watcher task once */
  .hook_clock   0x610e3a53 : { *(.hook_clock) }

  /* Non-destructive VSC IMG2 commit & level trampolines for status/progress bar */
  .hook_dp_img2 0x602032da : { *(.hook_dp_img2) }
  .hook_dp_lvl  0x6020336e : { *(.hook_dp_lvl) }

  /* TH Live View entry hook for true Tier-2 split-screen right-half viewport */
  .hook_dp_th   0x601e4f6d : { *(.hook_dp_th) }

  /* RecView setting getter hook: suppress single-shot RecView in Diptych mode */
  .hook_dp_rv   0x60bfbf25 : { *(.hook_dp_rv) }

  /* Chained CapThr_ThroughImage aspect hooks (Touch-AF getMovableArea / startTouchAF / LV Zoom) */
  .hook_cz1     0x60bf4dab : { *(.hook_cz1) }
  .hook_cz2     0x60bf38d4 : { *(.hook_cz2) }
}

/* Verified E143 v1.9 Resume Targets */
ic_get_nz       = 0x610dc00e;
str_lang        = 0x610dc0b0;
str_back        = 0x610dc09f;
cr_spec_back    = 0x611ac7cb;
cr_ef           = 0x60060379;
cr_sin_back     = 0x60060605;
cr_sbuf_back    = 0x6006068e;
clock_back      = 0x610e3a58;
dp_native_img2  = 0x602032e2;
dp_native_skip  = 0x60203307;
dp_native_lvl   = 0x60203373;
ov_hold         = 0x602014d7;
dp_th_dump      = 0x601e9124;
dp_th_resume    = 0x601e4f75;
cr_gar          = 0x60bf3f7e;
cz1_back        = 0x60bf4db0;
cz2_back        = 0x60bf38d9;

/* Verified E143 v1.9 Globals */
SEC_READY       = 0xa32df1f4;
SECBITS         = 0xa32df1f8;
A53_WARM_FLAG   = 0xa32a8749;
a53_pwr_qid     = 0x600435a6;
MS_A            = 0x60360bdc;
MS_B            = 0x60360be4;
MS_C            = 0x60360bec;
DP_CR_BUF       = 0xa373d280;
CR_A1           = 0x62920986;
CR_M44          = 0x62946da0;
GUI_STATE       = 0x60368ba0;
CR_GUI          = 0x60368b88;   /* pointer to GUI state class byte (<5 & !=3 shooting, 5..7 playback) */
TH_PERMIT       = 0xa32db3a8;   /* Live View TH permit mask: bit0=TFT(ch=2), bit1=EVF(ch=1) */
EYE_WORD        = 0xa32c1f44;
USCLK           = 0x98900284;

/* Verified E143 v1.9 OS / Heap / Sync / File I/O */
gv_fn           = 0x610e42e1;
getter          = 0x600627fa;
aget            = 0x603e5bc8;
malloc          = 0x6002407e;
free            = 0x600240b0;
LOCK            = 0x60074ede;
UNLOCK          = 0x60074f27;
FLUSH           = 0x6006f6aa;
WINMAP          = 0x6006f859;
sdl_task_create = 0x6004da3f;
sdl_task_start  = 0x60030899;
sdl_dly_tsk     = 0x60031581;
sdl_ext_tsk     = 0x60031808;
OS_FOPEN        = 0x608b63e9;
OS_FCLOSE       = 0x608b63f2;
fwrite          = 0x608b6470;
OS_FREAD        = 0x608b657e;
OS_FTELL        = 0x608b660e;
OS_FSEEK        = 0x608b6678;

/* Verified E143 v1.9 PlayDB / DCF */
dcffnode_get    = 0x60895be9;
dcffnode_count  = 0x6089633e;
dcf_regist_file = 0x60897aa5;
dcfnum_exec     = 0x60898ec8;

/* Verified E143 v1.9 Pool / 32-bit DMA / Cortex-A53 IPC */
s2_pool_alloc   = 0x6056c069;
s2_pool_free    = 0x6056c108;
s2_dma_copy     = 0x604afe59;
a53_pwr_sync    = 0x6004f3bd;
a53_cpu_rpc     = 0x60057140;
a53_isc_send    = 0x6004cf61;
a53_isc_recv    = 0x6004cf6f;
a53_isc_poll    = 0x60ac4031;
a53_isc_alloc   = 0x6004cf83;
a53_isc_free    = 0x6004cf8d;
a53_isc_attach  = 0x6004cf97;
a53_isc_detach  = 0x6004cfa1;
