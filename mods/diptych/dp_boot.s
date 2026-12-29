/* OM-1 II ported (E14P) Half-Frame Diptych Mod — Cold-Boot Trampolines (.dp_boot)
 * Pure MN10300/AM33 (ZERO exreg1/r4..r7). Lives inside Section 1 cave 0x60310b40..0x60311590.
 * Main A53 + PlayDB/DCF engine lives in Section 6 (.dp_ext @ 0x60f42000). */

 .set DP_ST0,        0x7f80
 .set DP_NSTR,       7
 .set DP_IC0,        0x7fd0
 .set DP_NIC,        3
 .set DP_ASPECT_VAL, 8

.section .hook_ic,"ax"
 jmp dp_ic_hook
 .byte 0xcb

.section .hook_str,"ax"
 jmp dp_str_hook
 .byte 0xcb

.section .hook_crg,"ax"
 jmp dp_spec_hook
 .byte 0xcb

.section .hook_crs,"ax"
 jmp dp_sin_hook
 .byte 0xcb, 0xcb, 0xcb

.section .hook_crb,"ax"
 jmp dp_sbuf_hook
 .byte 0xcb

.section .hook_clock,"ax"
 jmp dp_clock_hook

.section .hook_dp_img2,"ax"
 jmp dp_img2_tramp
 .byte 0xcb, 0xcb, 0xcb

.section .hook_dp_lvl,"ax"
 jmp dp_lvl_tramp

.section .hook_dp_th,"ax"
 jmp dp_th_tramp
 .byte 0xcb, 0xcb, 0xcb

.section .hook_dp_rv,"ax"
 jmp dp_recview_hook
 .byte 0xcb, 0xcb

.section .hook_cz1,"ax"
 jmp dp_za1

.section .hook_cz2,"ax"
 jmp dp_za2

.section .dp_boot,"ax"
 .balign 4
 .global dp_state_hdr
dp_state_hdr:
 .long 0x54504944                  /* "DIPT" */
 .long 0x0067000e                  /* A53 v5.8 */
 .global dp_str_next
dp_str_next:    .long 0
 .global dp_ic_next
dp_ic_next:     .long 0
 .global dp_crg_next
dp_crg_next:    .long 0
 .global dp_crs_next
dp_crs_next:    .long 0
 .global dp_crb_next
dp_crb_next:    .long 0
 .global dp_gc269_next
dp_gc269_next:  .long 0
 .global dp_gvf_next
dp_gvf_next:    .long 0
 .global dp_gvl_next
dp_gvl_next:    .long 0
 .global dp_gv_next
dp_gv_next:     .long 0
 .global dp_cz1_next
dp_cz1_next:    .long 0
 .global dp_cz2_next
dp_cz2_next:    .long 0
 .global dp_recview_cfg
dp_recview_cfg: .long 0            /* captured stock RecView setting when entering Diptych */
 .global dp_tid
dp_tid:         .long 0            /* worker task ID (0=not created, -1=failed, >0=running) */
 .global dp_is_diptych
dp_is_diptych:  .long 0
 .global dp_clock_hits
dp_clock_hits:  .long 0
 .global dp_ov_on
dp_ov_on:       .long 0            /* 1 while our IMG2 status pill is published */
 .global dp_ov_ch
dp_ov_ch:       .long 0            /* 1=EVF, 2=TFT */
 .global dp_ov_sadr0
dp_ov_sadr0:    .long 0            /* DP_OV_BUF0_UC >> 4 */
 .global dp_ov_sadr1
dp_ov_sadr1:    .long 0            /* DP_OV_BUF1_UC >> 4 */
 .global dp_ov_sadr2
dp_ov_sadr2:    .long 0            /* DP_PREV_BUF_UC >> 4 */
 .global dp_split_on
dp_split_on:    .long 0            /* 0=off, 1=left-live/right-gray, 2=left-shot1/right-live */

 .set DP_TID_UC,       dp_tid+0x40000000
 .set DP_IS_DIPT_UC,   dp_is_diptych+0x40000000
 .set DP_CLOCK_HITS_UC,dp_clock_hits+0x40000000
 .set DP_OV_ON_UC,     dp_ov_on+0x40000000
 .set DP_OV_CH_UC,     dp_ov_ch+0x40000000
 .set DP_OV_SADR0_UC,  dp_ov_sadr0+0x40000000
 .set DP_OV_SADR1_UC,  dp_ov_sadr1+0x40000000
 .set DP_OV_SADR2_UC,  dp_ov_sadr2+0x40000000
 .set DP_SPLIT_ON_UC,  dp_split_on+0x40000000
 .set DP_RECVIEW_CFG_UC, dp_recview_cfg+0x40000000

/* Hook 0: OSD icon lookup (0x7fd0..0x7fd2 + live SCP cell / top-bar swap for Diptych 8) */
 .global dp_ic_hook
 .balign 2
dp_ic_hook:
 mov d0,d1
 exthu d1
 cmp DP_IC0,d1
 bcs 1f
 cmp DP_IC0 + DP_NIC,d1
 bcc 1f
 add -DP_IC0,d1
 asl2 d1
 mov dp_ic_ent,a0
 add d1,a0
 retf [],0
1:
 movbu (CR_A1),d1
 cmp DP_ASPECT_VAL,d1
 bne 3f
 mov (CR_M44),d1
 cmp 1,d1
 beq 3f
 mov d0,d1
 exthu d1
 cmp 5869,d1                       /* IC_SC_43: SCP cell unselected */
 beq 10f
 cmp 5919,d1                       /* IC_SC2_43: SCP cell selected */
 bne 2f
10:
 mov dp_ic_ent + 8,a0              /* 0x7fd2 (160x48 pure double-frame symbol) */
 retf [],0
2:
 cmp 10939,d1                      /* IC_TB_43: top-bar icon (shooting only, never Playback!) */
 bne 3f
 mov (CR_GUI),a0
 cmp 0,a0
 beq 3f
 movbu (a0),d1
 cmp 5,d1
 bcc 3f
 cmp 3,d1
 beq 3f
 mov dp_ic_ent + 4,a0              /* 0x7fd1 (46x34 double-frame symbol) */
 retf [],0
3:
 mov d0,d1
 exthu d1
 mov (dp_ic_next),a0
 cmp 0,a0
 beq 4f
 jmp (a0)
4:
 cmp 0,d1
 beq 5f
 jmp ic_get_nz
5:
 mov 0,a0
 retf [],0

/* Hook 1: OSD string lookup (0x7f80..0x7f86) */
 .global dp_str_hook
 .balign 2
dp_str_hook:
 cmp DP_ST0,d0
 bcs 1f
 cmp DP_ST0 + DP_NSTR,d0
 bcc 1f
 mov d0,d1
 add -DP_ST0,d1
 asl2 d1
 mov dp_str_tab,a0
 add d1,a0
 mov (a0),a0
 ret [d2],8
1:
 mov (dp_str_next),a0
 cmp 0,a0
 beq 2f
 jmp (a0)
2:
 mov d0,d2
 call str_lang,[],0
 jmp str_back

/* Hook 2: AF spec guard (8 -> 1) */
 .global dp_spec_hook
 .balign 2
dp_spec_hook:
 mov (8,sp),a0
 mov (a0),d0
 cmp DP_ASPECT_VAL,d0
 bne 1f
 mov 1,d0
 movbu d0,(9,a3)
 jmp cr_spec_back
1:
 mov (dp_crg_next),a0
 cmp 0,a0
 beq 2f
 jmp (a0)
2:
 movbu d0,(9,a3)
 jmp cr_spec_back

/* Wrapper for AF_Target_Actuator/viewer gc269_sites (tail-jumps to cr_gc269 to preserve 12B frame!) */
 .global dp_gc269
 .balign 2
dp_gc269:
 movbu (CR_A1),d1
 cmp DP_ASPECT_VAL,d1
 beq 1f
 mov (dp_gc269_next),a2
 cmp 0,a2
 beq 1f
 jmp (a2)
1:
 mov a1,(8,sp)
 mov (a0),a2
 mov (12,a2),a2
 mov 269,d0
 calls (a2)
 mov (8,sp),a1
 mov (a1),d1
 cmp DP_ASPECT_VAL,d1
 bne 8f
 mov 1,d1
 mov d1,(DP_IS_DIPT_UC)
 mov d1,(a1)
 bra 9f
8:
 clr d1
 mov d1,(DP_IS_DIPT_UC)
9:
 ret [],12

/* Wrapper for frame_site (0x61223b05): maps 8 (Diptych 3:4) -> 9 (native 3:4 center guide).
 * Tail-jumps straight into cr_gvf for 5/6/7/stock with untouched sp/regs! */
 .global dp_gvf
 .balign 2
dp_gvf:
 movbu (CR_A1),d1
 cmp DP_ASPECT_VAL,d1
 beq 1f
 mov (dp_gvf_next),a2
 cmp 0,a2
 beq 1f
 jmp (a2)
1:
 mov a0,(8,sp)
 call gv_fn,[d2,d3,a2,a3],28
 mov (8,sp),a0
 mov (a0),d1
 cmp DP_ASPECT_VAL,d1
 bne 2f
 mov (DP_SPLIT_ON_UC),d1
 cmp 0,d1
 beq 15f
 mov 1,d1                          /* hide center 3:4 frame lines during split-screen! */
 bra 16f
15:
 mov 9,d1                          /* native 3:4 center guide when split off */
16:
 mov d1,(a0)
2:
 ret [d2,d3,a2,a3],28

/* Wrapper for 3 label_sites (SCP cell / top-bar label reads): maps 8 -> 1 (4:3)
 * so dp_ic_hook can swap 5869/5919/10939 -> custom Diptych symbols. */
 .global dp_gvl
 .balign 2
dp_gvl:
 movbu (CR_A1),d1
 cmp DP_ASPECT_VAL,d1
 beq 1f
 mov (dp_gvl_next),a2
 cmp 0,a2
 beq 1f
 jmp (a2)
1:
 mov a0,(8,sp)
 call gv_fn,[d2,d3,a2,a3],28
 mov (8,sp),a0
 mov (a0),d1
 cmp DP_ASPECT_VAL,d1
 bne 2f
 mov 1,d1
 mov d1,(a0)
2:
 ret [d2,d3,a2,a3],28

/* Wrapper for 12 shooting-GUI gv_sites (incl. Touch-AF / AF-target reads):
 * maps 8 -> 1 (4:3) when CR_A1 == 8; tail-jumps straight to cr_gv otherwise. */
 .global dp_gv
 .balign 2
dp_gv:
 movbu (CR_A1),d1
 cmp DP_ASPECT_VAL,d1
 beq 1f
 mov (dp_gv_next),a2
 cmp 0,a2
 beq 1f
 jmp (a2)
1:
 mov a0,(8,sp)
 call gv_fn,[d2,d3,a2,a3],28
 mov (8,sp),a0
 mov (a0),d1
 cmp DP_ASPECT_VAL,d1
 bne 2f
 mov 1,d1
 mov d1,(a0)
2:
 ret [d2,d3,a2,a3],28

/* Hook 10: CapThr_ThroughImage getMovableArea / startTouchAF aspect lookup (0x60c0439e, 5 B)
 * Chained ahead of om1-color-mod cr_za1 (0x6034cde4).
 * Remaps Diptych 8 -> 1 (4:3) so 0x60c04392 returns valid 4:3 bounds instead of NULL.
 * Preserves d2, d3 (0x43870000 live!), a2, a3, and sp. */
 .global dp_za1
 .balign 2
dp_za1:
 movbu (CR_A1),d1
 cmp DP_ASPECT_VAL,d1
 beq 1f
 mov (dp_cz1_next),a0
 cmp 0,a0
 beq 1f
 jmp (a0)
1:
 call cr_gar,[d2],16
 cmp DP_ASPECT_VAL,d0
 bne 2f
 mov 1,d0
2:
 jmp cz1_back

/* Hook 11: CapThr_ThroughImage LV Zoom / Magnify aspect lookup (0x60c02eac, 5 B)
 * Chained ahead of om1-color-mod cr_za2 (0x6034cdf5).
 * Remaps Diptych 8 -> 1 (4:3); preserves d2, d3, a2, a3, and sp. */
 .global dp_za2
 .balign 2
dp_za2:
 movbu (CR_A1),d1
 cmp DP_ASPECT_VAL,d1
 beq 1f
 mov (dp_cz2_next),a0
 cmp 0,a0
 beq 1f
 jmp (a0)
1:
 call cr_gar,[d2],16
 cmp DP_ASPECT_VAL,d0
 bne 2f
 mov 1,d0
2:
 jmp cz2_back

/* Hook 9: RecView setting getter (0x60c0b624, 7 B: mov (416,a0),d0; retf [],0)
 * In Diptych photo mode, record user's stock RecView setting into dp_recview_cfg
 * and return 0 (OFF) so single-shot RecView does not interrupt Shot 1/Shot 2. */
 .global dp_recview_hook
 .balign 2
dp_recview_hook:
 mov (416,a0),d0
 movbu (CR_A1),d1
 cmp DP_ASPECT_VAL,d1
 bne 1f
 mov (CR_M44),d1
 cmp 1,d1
 beq 1f
 mov (SEC_READY),d1
 and 32,d1
 beq 1f
 mov d0,(DP_RECVIEW_CFG_UC)
 clr d0
1:
 retf [],0

/* Hook 3: Store M save guard (pass through to om1-color-mod chain) */
 .global dp_sin_hook
 .balign 2
dp_sin_hook:
 mov (dp_crs_next),a3
 cmp 0,a3
 beq 2f
 jmp (a3)
2:
 mov a1,(12,sp)
 mov a0,a3
 call cr_ef,[],0
 jmp cr_sin_back

/* Hook 4: Store M buf guard (rewrite 8 -> 1, checksum +14, hardware verified v0.5) */
 .global dp_sbuf_hook
 .balign 2
dp_sbuf_hook:
 mov (0xa32bb920),a1
 cmp a1,a3
 bne 1f
 mov DP_CR_BUF,a1
 movbu (0x286,a1),d0
 cmp DP_ASPECT_VAL,d0
 bne 1f
 mov 1,d0
 movbu d0,(0x286,a1)
 movbu d0,(0x26a24,a1)
 movhu (2,a1),d0
 add 14,d0
 movhu d0,(2,a1)
1:
 mov (dp_crb_next),a1
 cmp 0,a1
 beq 2f
 jmp (a1)
2:
 mov DP_CR_BUF,d3
 jmp cr_sbuf_back

/* Hook 5: GUI clock hook (0x610f0ab8, 5 B: mov (396,sp),d0; cmp d3,d0)
 * Lazily spawns background worker dp_wk in Section 6 once Segment 6 + SD card are ready. */
 .global dp_clock_hook
 .balign 2
dp_clock_hook:
 mov (DP_CLOCK_HITS_UC),d0
 inc d0
 mov d0,(DP_CLOCK_HITS_UC)
 mov (DP_TID_UC),d0
 cmp 0,d0
 bne 1f
 mov (SEC_READY),d0
 and 32,d0
 beq 1f
 mov (SECBITS),d0
 and 0x3ff,d0
 cmp 0x3ff,d0
 bne 1f
 mov (MS_A),d0; cmp 61440,d0; beq 2f
 mov (MS_B),d0; cmp 61440,d0; beq 2f
 mov (MS_C),d0; cmp 61440,d0; bne 1f
2:
 add -32,sp
 mov d1,(12,sp)
 mov d3,(16,sp)
 mov a0,(20,sp)
 mov a1,(24,sp)
 call dp_mkw,[d2,d3,a2,a3],32
 mov (12,sp),d1
 mov (16,sp),d3
 mov (20,sp),a0
 mov (24,sp),a1
 add 32,sp
1:
 mov (DP_OV_ON_UC),d0
 cmp 1,d0
 bne 3f
 mov (SEC_READY),d0
 and 32,d0
 beq 3f
 movbu (CR_A1),d0
 cmp DP_ASPECT_VAL,d0
 bne 4f
 mov (GUI_STATE),d0
 cmp 0x0108,d0
 bne 4f
 mov (CR_M44),d0
 cmp 1,d0
 bne 3f
4:
 clr d0
 mov d0,(DP_SPLIT_ON_UC)
 mov d0,(DP_DONE_PREV_UC)
 mov d0,(DP_DONE_TICKS_UC)
 add -32,sp
 mov d1,(12,sp)
 mov d3,(16,sp)
 mov a0,(20,sp)
 mov a1,(24,sp)
 call dp_ov_release,[d2,d3,a2,a3],24
 mov (12,sp),d1
 mov (16,sp),d3
 mov (20,sp),a0
 mov (24,sp),a1
 add 32,sp
3:
 mov (396,sp),d0
 cmp d3,d0
 jmp clock_back

/* Cold-boot-safe VSC IMG2 commit trampoline (0x60209455, 8 B) */
 .global dp_img2_tramp
 .balign 2
dp_img2_tramp:
 mov (4,sp),a0
 inc4 a0
 mov (a0),d2
 cmp 0,d2
 bne 1f
 mov (SEC_READY),d2
 and 32,d2
 beq 2f
 mov (DP_OV_ON_UC),d2
 cmp 1,d2
 bne 2f
 jmp dp_commit_image
1:
 mov (SEC_READY),d2
 and 32,d2
 beq 3f
 mov (DP_OV_ON_UC),d2
 cmp 1,d2
 bne 3f
 mov (8,sp),d2
 mov (DP_OV_CH_UC),a0
 cmp a0,d2
 bne 3f
 jmp dp_yield_img2
3:
 mov (4,sp),a0
 inc4 a0
 jmp dp_native_img2
2:
 jmp dp_native_skip

/* Cold-boot-safe VSC IMG2 PLANC level trampoline (0x602094e9, 5 B)
 * Preserves d0, d1, d2, a1, a2, a3; only a0 and d3 are scratch. */
 .global dp_lvl_tramp
 .balign 2
dp_lvl_tramp:
 mov (4,a3),a0
 and d0,d2
 mov (SEC_READY),d3
 and 32,d3
 beq 1f
 mov (DP_OV_ON_UC),d3
 cmp 1,d3
 bne 1f
 cmp 0,a0
 bne 1f
 mov (-8,a3),d3
 cmp 0,d3
 bne 1f
 mov d1,d3
 and 16,d3
 beq 1f
 mov 128,a0
1:
 jmp dp_native_lvl

/* Cold-boot-safe TH Live View hook trampoline (0x601e9d88, 8 B) */
 .global dp_th_tramp
 .balign 2
dp_th_tramp:
 mov (SEC_READY),d0
 and 32,d0
 beq dp_th_orig
 movbu (CR_A1),d0
 cmp DP_ASPECT_VAL,d0
 bne dp_th_orig
 jmp dp_th_split
 .global dp_th_orig
dp_th_orig:
 mov a0,a3
 mov 2,d0
.ifdef TARGET_E143
 call dp_th_dump,[a2,a3],12
.else
 call dp_th_dump,[d2,a2,a3],16
.endif
 jmp dp_th_resume

/* Custom icon descriptors (0x7fd0..0x7fd2) */
 .global dp_ic_ent
 .balign 4
dp_ic_ent:
 .long dp_d0, dp_d1, dp_d2
 .global dp_d0
dp_d0:
 .short 14, 100, 76, 8, 0, 0
 .long 0, 0, 0
 .global dp_d1
dp_d1:
 .short 14, 46, 34, 8, 0, 0
 .long 0, 0, 0
 .global dp_d2
dp_d2:
 .short 14, 160, 48, 8, 0, 0
 .long 0, 0, 0

/* UTF-16LE UI strings (0x7f80..0x7f86) */
 .balign 4
dp_str_tab:
 .long dp_s0, dp_s1, dp_s2, dp_s3, dp_s4, dp_s5, dp_s6
dp_s0: .short '3',':','4',0x00d7,'2',0
dp_s1: .short 'H','a','l','f','-','F','r','a','m','e',' ','1','/','2',0
dp_s2: .short 'H','a','l','f','-','F','r','a','m','e',' ','2','/','2',0
dp_s3: .short 'W','h','i','t','e',' ','G','a','p',0
dp_s4: .short 'S','t','i','t','c','h',' ','R','e','a','d','y',0
dp_s5: .short 'R','o','t','a','t','e',' ','9','0',0x00b0,0
dp_s6: .short 'C','a','n','c','e','l',' ','H','a','l','f',0

 .include "dp_a53.inc"
