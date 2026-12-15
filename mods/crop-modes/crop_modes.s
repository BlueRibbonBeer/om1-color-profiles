/* Crop Modes (5:4, XPan 65:24, 21:9) with live-view frame lines & strip-fitted grids
 * for OM-1 (E14P / OM-1 II ported base and E143 / Stock OM-1 v1.9).
 *
 * Ported from caduceus-om3 (firmware/src/crop.s + editor.s grid hooks) with exact
 * OM-1 verified Store M offsets, icon IDs, frame-style offsets, and section-1 placement.
 *
 * Setting 269 (Image Aspect):
 *   Stock: 1 (4:3), 3 (16:9), 2 (3:2), 4 (1:1), 9 (3:4)
 *   Added: 5 (5:4, native hidden ratio), 6 (XPan 65:24, repurposed 7:6), 7 (21:9, repurposed 6:5)
 *
 * Safety & persistence:
 *   Store M never saves 5/6/7 to NVRAM (cr_sin / cr_sinr / cr_sbuf write base 1 or 3 +
 *   tag 'CR\0<id>' at Store M + 0x39ff0 and put the crop back in RAM after the write returns).
 *   On boot, cr_el restores the crop once all 10 sections are loaded in a photo mode, and
 *   cr_chk keeps it across start-up until the user opens another screen or picks a ratio.
 */

 .set CR_IC0,   0x7fc4
 .set CR_NIC,   9
 .set CR_ST0,   0x7f68

/* Store M RAM image (0x62920700, 256 KiB) — identical offsets on E14P & E143 */
 .set CR_MH,    0xa32bb920
 .set CR_A1,    0x62920986        /* M + 0x286   (prop 0x3081, 1B) */
 .set CR_A2,    0x62947124        /* M + 0x26a24 (prop 0x8b54 + 269*4, 4B) */
 .set CR_M44,   0x62946da0        /* M + 0x266a0 (prop 0x8b54 + 44*4: 1=Movie, 0=Photo) */
 .set CR_TG,    0x6295a6f0        /* M + 0x39ff0 (unused tail past 0x2d26c) */
 .set CR_UNC,   0x40000000        /* uncached alias delta */
 .set CR_BUF,   0xa373d280        /* Store M buffered-save copy */
 .set CR_TAGV,  0x43520000        /* 'CR\0\0' */
 .set CR_EYE,   0xa32c1f44        /* eye-sensor state byte (firmware's own EVF criterion): 2 near / 1 away
                                   * (set by 0x6007399f on E14P; read by the output selector) */
 .set CR_NRE,   3                 /* max start-up safety-net re-applies */
 .set BL_C,     0x200             /* grid-value tag: remap lines into crop strip */

/* OM-1 (E14P & E143) stock aspect icon IDs (+8 vs OM-3 E147) */
 .set IC_TB_43,   10939           /* top bar / playback 4:3  */
 .set IC_TB_32,   10940           /* top bar / playback 3:2  (borrowed by 21:9) */
 .set IC_TB_169,  10938           /* top bar / playback 16:9 (borrowed by XPan) */
 .set IC_TB_11,   10942           /* top bar / playback 1:1  (borrowed by 5:4)  */
 .set IC_SC_32,   5870            /* SCP cell 3:2  (borrowed by 21:9) */
 .set IC_SC_11,   5868            /* SCP cell 1:1  (borrowed by 5:4)  */
 .set IC_SC_169,  5867            /* SCP cell 16:9 (borrowed by XPan) */
 .set IC_SC2_32,  5920            /* SCP cell alt/selected 3:2  */
 .set IC_SC2_11,  5918            /* SCP cell alt/selected 1:1  */
 .set IC_SC2_169, 5917            /* SCP cell alt/selected 16:9 */

.ifdef TARGET_E143
 .set FRAME_EVF_DELTA, 3518       /* 6320 - 2802 (a3 -> EVF device field) */
 .set PBK_SP_OFF,      2840       /* SimplePlayCommon (2840,sp) on E143 */
 .set PQ_MISS,         53         /* Cmp_PlayComponentBase miss code on E143 */
.else
 .set FRAME_EVF_DELTA, 3522       /* 6356 - 2834 (a3 -> EVF device field) */
 .set PBK_SP_OFF,      2844       /* SimplePlayCommon (2844,sp) on E14P */
 .set PQ_MISS,         57         /* Cmp_PlayComponentBase miss code on E14P */
.endif

/* =========================================================================
 * Hook stubs at exact stock firmware addresses
 * ========================================================================= */
.section .hook_crs,"ax"
 jmp cr_sin
 .byte 0xcb, 0xcb, 0xcb

.section .hook_crb,"ax"
 jmp cr_sbuf
 .byte 0xcb

.section .hook_ic,"ax"
 jmp cr_ic
 .byte 0xcb

.section .hook_str,"ax"
 jmp cr_str
 .byte 0xcb

.section .hook_gx,"ax"
 jmp cr_gx_hook
 .byte 0xcb

.section .hook_si,"ax"
 jmp cr_si
 .byte 0xcb

.section .hook_crg,"ax"
 jmp cr_spec
 .byte 0xcb

.section .hook_crh,"ax"
 jmp cr_dhm
 .byte 0xcb

.section .hook_crk,"ax"
 jmp cr_pbk1
 .byte 0xcb

.section .hook_crq,"ax"
 jmp cr_pqo

.section .hook_crr,"ax"
 jmp cr_pqg
 .byte 0xcb, 0xcb, 0xcb

.section .hook_cz1,"ax"
 jmp cr_za1

.section .hook_cz2,"ax"
 jmp cr_za2

.section .hook_cz3,"ax"
 jmp cr_szr
 .byte 0xcb

.section .hook_blk,"ax"
 jmp cr_btail

/* =========================================================================
 * Relocatable Section 1 cave (.text)
 * ========================================================================= */
.section .text,"ax"
 .globl cr_vlist, cr_rmap, cr_szr_ptr, cr_str_next, cr_ent
 .globl cr_d0, cr_d1, cr_d2, cr_d3, cr_d4, cr_d5, cr_d6, cr_d7, cr_d8
 .globl cr_os6, cr_os7, cr_fz6, cr_fz7, cr_ta6, cr_ta7
 .globl cr_sa6, cr_sa7, cr_sb6, cr_sb7, cr_sc6, cr_sc7, cr_pb6, cr_pb7
 .globl cr_lr6, cr_lr7, cr_oa6, cr_oa7
 .globl cr_gv, cr_gvl, cr_gvf, cr_bgv, cr_sxset
 .globl cr_on, cr_rch, cr_crp, cr_usr, cr_nfr, cr_spn, cr_hn, cr_zn, cr_pbk

/* Early-loaded tables referenced by Section 2 records (VR & RR) */
cr_vlist:
 .byte 1, 3, 2, 4, 9, 5, 6, 7
 .balign 4
cr_rmap:
 .space 9 * 4

/* Pointer to 3 x 266 B Image Aspect size records in gui_data (filled by builder) */
cr_szr_ptr:
 .long 0
/* Optional chain target if a derived firmware already hooked hook_str (0 = stock) */
cr_str_next:
 .long 0

/* Runtime state (all zero-initialized in Section 1 RAM) */
cr_on:
 .byte 0                          /* 1 once cr_rst has run this power-on */
cr_rch:
 .byte 0                          /* 1 while cr_chk keeps start-up crop */
cr_crp:
 .byte 0                          /* restored crop id (5/6/7) */
cr_usr:
 .byte 0                          /* 1 once GUI user explicitly set 269 */
cr_self:
 .byte 0                          /* 1 around our own ar_setv(269) */
cr_sic:
 .byte 0                          /* crop id saved by cr_sin for cr_sinr */
cr_sib:
 .byte 0                          /* base id written by cr_sin */
cr_pbk:
 .byte 0                          /* playback crop class: 6=5:4, 7=XPan, 8=21:9 */
 .balign 2
cr_gtid:
 .hword 0xffff                    /* GUI task id */
cr_owt:
 .hword 0xffff                    /* scratch task id for cr_sv */
cr_pqw:
 .hword 0
cr_pqh:
 .hword 0
 .balign 4
cr_sra:
 .long 0                          /* cr_sinr return address */
cr_sir:
 .long 0                          /* cr_sinr saved d0 */
cr_nre:
 .long 0                          /* cr_chk re-apply count */
cr_fra:
 .long 0                          /* cr_fst return address */
cr_fsp:
 .long 0                          /* cr_fst style pointer (a3) */
cr_fsv:
 .space 16                        /* cr_fst saved d0,d1,a0,a1 */
cr_nfr:
 .long 0                          /* frame-line swap counter */
cr_spn:
 .long 0                          /* AF spec remap counter */
cr_hn:
 .long 0                          /* histogram trim counter */
cr_zn:
 .long 0                          /* zoom remap counter */
cr_pbsv:
 .space 12
cr_pqm:
 .long 0
cr_pqsv:
 .space 12
cr_sv_tmp:
 .space 16
cr_px:
 .long 0
cr_py:
 .long 0
cr_pw:
 .long 0
cr_ph:
 .long 0
cr_sx:
 .long 0
cr_sy:
 .long 0
cr_sw:
 .long 0
cr_sh:
 .long 0
bl_r:
 .space 64
bl_q:
 .space 16
bl_v:
 .long 0

/* -------------------------------------------------------------------------
 * 1. Live-view / preview / playback 640-class box & ratio switches
 * ------------------------------------------------------------------------- */
cr_os6:
 mov 640,d0
 mov d0,(40,sp)
 mov 240,d0
 jmp cr_os_j
cr_os7:
 mov 640,d0
 mov d0,(40,sp)
 mov 272,d0
 jmp cr_os_j

cr_fz6:
 mov 640,d0
 mov d0,(40,sp)
 mov 240,d0
 jmp cr_fz_j
cr_fz7:
 mov 640,d0
 mov d0,(40,sp)
 mov 272,d0
 jmp cr_fz_j

cr_ta6:
 mov 640,d0
 mov d0,(36,sp)
 mov 240,d0
 jmp cr_ta_j
cr_ta7:
 mov 640,d0
 mov d0,(36,sp)
 mov 272,d0
 jmp cr_ta_j

cr_sa6:
 mov 640,d3
 mov 240,d2
 jmp cr_sa_j
cr_sa7:
 mov 640,d3
 mov 272,d2
 jmp cr_sa_j

cr_sb6:
 mov 640,d1
 mov 240,d0
 jmp cr_sb_j
cr_sb7:
 mov 640,d1
 mov 272,d0
 jmp cr_sb_j

cr_sc6:
 mov 640,d0
 mov 240,d1
 jmp cr_sc_j
cr_sc7:
 mov 640,d0
 mov 272,d1
 jmp cr_sc_j

cr_pb6:
 mov 640,a0
 mov 240,d2
 jmp cr_pb_j
cr_pb7:
 mov 640,a0
 mov 272,d2
 jmp cr_pb_j

cr_lr6:
 mov 65,d0
 mov d0,(24,sp)
 mov 24,d0
 jmp cr_lr_j
cr_lr7:
 mov 21,d0
 mov d0,(24,sp)
 mov 9,d0
 jmp cr_lr_j

cr_oa6:
 mov 65,d0
 mov d0,(12,sp)
 mov 24,d0
 jmp cr_oa_j
cr_oa7:
 mov 21,d0
 mov d0,(12,sp)
 mov 9,d0
 jmp cr_oa_j

/* -------------------------------------------------------------------------
 * 2. Photo-mode helper: Setting 44 == 1 is Movie mode, != 1 is Photo mode
 * ------------------------------------------------------------------------- */
cr_pho:
 mov (CR_M44),d1
 clr d0
 cmp 1,d1
 beq 1f
 mov 1,d0
1:
 ret [],0

/* -------------------------------------------------------------------------
 * 3. Shooting screen reads of 269: cr_gv, cr_gvl, cr_gvf + cr_fst
 * ------------------------------------------------------------------------- */
cr_gv:
 mov a0,(8,sp)
 call cr_gv0,[d2,d3,a2,a3],28
 movbu (cr_on),d1
 cmp 0,d1
 beq 9f
 mov (8,sp),a0
 mov (a0),d1
 cmp 5,d1
 bne 1f
 mov 1,d1
 mov d1,(a0)
 bra 9f
1:
 cmp 6,d1
 beq 2f
 cmp 7,d1
 bne 9f
2:
 mov 3,d1
 mov d1,(a0)
9:
 ret [d2,d3,a2,a3],28

/* cr_gvl: SCP cell & top-bar label reads (5->4, 6->3, 7->2 so cr_ic swaps) */
cr_gvl:
 mov a0,(8,sp)
 call cr_gv0,[d2,d3,a2,a3],28
 movbu (cr_on),d1
 cmp 0,d1
 beq 9f
 mov (8,sp),a0
 mov (a0),d1
 cmp 5,d1
 bne 1f
 mov 4,d1
 bra 8f
1:
 cmp 6,d1
 bne 2f
 mov 3,d1
 bra 8f
2:
 cmp 7,d1
 bne 9f
 mov 2,d1
8:
 mov d1,(a0)
9:
 ret [d2,d3,a2,a3],28

/* cr_gvf: aspect frame-style read (maps 5->1, 6/7->3 and hooks return at (76,sp) -> cr_fst) */
cr_gvf:
 mov a0,(8,sp)
 call cr_gv0,[d2,d3,a2,a3],28
 mov d0,d2
 movbu (cr_on),d1
 cmp 0,d1
 beq 9f
 mov (8,sp),a0
 mov (a0),d1
 cmp 5,d1
 bcs 9f
 cmp 8,d1
 bcc 9f
 mov 1,d3
 cmp 5,d1
 beq 1f
 mov 3,d3
1:
 mov d3,(a0)
 mov (cr_fra),d1
 cmp 0,d1
 bne 9f
 call cr_pho,[],0
 cmp 0,d0
 beq 9f
 mov a3,(cr_fsp)
 mov (76,sp),d1                   /* caller frame 48 + this frame 28 = 76 */
 mov d1,(cr_fra)
 mov cr_fst,d1
 mov d1,(76,sp)
9:
 mov d2,d0
 ret [d2,d3,a2,a3],28

/* cr_fst: rewrite frame style written at (cr_fsp) to our crop style (22, 26, 27, 29, 30, 31) */
cr_fst:
 mov d0,(cr_fsv)
 mov d1,(cr_fsv + 4)
 mov a0,(cr_fsv + 8)
 mov a1,(cr_fsv + 12)
 mov (cr_fsp),a0
 movhu (a0),d0
 movbu (CR_A1),d1
 cmp 5,d1
 beq 5f
 cmp 6,d1
 beq 6f
 cmp 7,d1
 bne 8f
 cmp 10,d0                        /* 21:9 rear LCD */
 bne 1f
 mov 27,d0
 bra 7f
1:
 cmp 16,d0                        /* 21:9 EVF Style 3 (800x600) */
 bne 2f
 mov 31,d0
 bra 7f
2:
 cmp 4,d0                         /* 21:9 EVF Style 1/2 (1600x1200) */
 bne 8f
 mov 35,d0
 bra 7f
6:
 cmp 10,d0                        /* XPan rear LCD */
 bne 1f
 mov 26,d0
 bra 7f
1:
 cmp 16,d0                        /* XPan EVF Style 3 (800x600) */
 bne 2f
 mov 30,d0
 bra 7f
2:
 cmp 4,d0                         /* XPan EVF Style 1/2 (1600x1200) */
 bne 8f
 mov 34,d0
 bra 7f
5:
 cmp 8,d0                         /* 5:4 rear LCD */
 bne 1f
 mov 29,d0
 bra 7f
1:
 cmp 2,d0                         /* 5:4 EVF Style 1/2 (1600x1200) */
 bne 2f
 mov 33,d0
 bra 7f
2:
 cmp 32,d0                        /* 5:4 EVF Style 3 (stock 4:3 writes style 32 when EVF flag == 5) */
 bne 8f
 mov (FRAME_EVF_DELTA,a0),d1
 cmp 5,d1
 bne 8f
 mov 22,d0
7:
 movhu d0,(a0)
 mov (cr_nfr),d1
 inc d1
 mov d1,(cr_nfr)
8:
 mov (cr_fra),d0
 mov d0,mdr
 clr d0
 mov d0,(cr_fra)
 mov (cr_fsv),d0
 mov (cr_fsv + 4),d1
 mov (cr_fsv + 8),a0
 mov (cr_fsv + 12),a1
 retf [],0

/* -------------------------------------------------------------------------
 * 4. Save Guard (cr_sin / cr_sinr / cr_sbuf) — Store M NEVER saves 5/6/7
 * ------------------------------------------------------------------------- */
cr_sin:
 mov a1,(12,sp)                   /* stock instructions */
 mov a0,a3
 movbu (cr_on),d0                 /* do not touch Store M or pending CR_TG before cr_rst */
 cmp 0,d0
 beq 9f
 cmp 0,a1
 bne 9f                           /* callback present -> handled in cr_sbuf */
 mov (CR_MH),a1
 cmp a1,a0
 bne 9f
 movbu (CR_A1),d0
 cmp 5,d0
 bcs 8f
 cmp 8,d0
 bcc 8f
 mov d0,d2                        /* crop id */
 mov 1,d1
 cmp 5,d0
 beq 1f
 mov 3,d1
1:
 movbu d1,(CR_A1)
 movbu d1,(CR_A1 + CR_UNC)
 movbu d1,(CR_A2)
 movbu d1,(CR_A2 + CR_UNC)
 mov (cr_sra),d0
 cmp 0,d0
 bne 2f
 movbu d1,(cr_sib)
 movbu d2,(cr_sic)
 mov (32,sp),d0                   /* caller frame 32 return address */
 mov d0,(cr_sra)
 mov cr_sinr,d0
 mov d0,(32,sp)
2:
 mov CR_TAGV,d0
 or d2,d0
 bra 7f
8:
 clr d0
7:
 mov d0,(CR_TG)
 mov d0,(CR_TG + CR_UNC)
9:
 call cr_ef,[],0
 jmp cr_sin_back

/* cr_sinr: restore crop into Store M RAM once in-place save finishes */
cr_sinr:
 mov d0,(cr_sir)
 movbu (CR_A1),d0
 movbu (cr_sib),d1
 cmp d1,d0
 bne 1f
 movbu (cr_sic),d0
 movbu d0,(CR_A1)
 movbu d0,(CR_A1 + CR_UNC)
 movbu d0,(CR_A2)
 movbu d0,(CR_A2 + CR_UNC)
1:
 mov (cr_sra),a0
 clr d0
 mov d0,(cr_sra)
 mov (cr_sir),d0
 jmp (a0)

/* cr_sbuf: patch buffered Store M copy (0xa373d280) and adjust 16-bit checksum at +2 */
cr_sbuf:
 movbu (cr_on),d0                 /* do not touch buffered Store M or CR_TG before cr_rst */
 cmp 0,d0
 beq 9f
 mov (CR_MH),a1
 cmp a1,a3
 bne 9f
 movbu (CR_BUF + 0x286),d0
 cmp 5,d0
 bcs 8f
 cmp 8,d0
 bcc 8f
 mov d0,d2                        /* crop id */
 mov 1,d3
 cmp 5,d0
 beq 1f
 mov 3,d3
1:
 movbu d3,(CR_BUF + 0x286)
 movbu d3,(CR_BUF + 0x26a24)
 mov d3,d1                        /* both offsets even -> sum delta = 2 * (base - crop) */
 sub d2,d1
 add d1,d1
 mov CR_TAGV,d0
 or d2,d0
 bra 7f
8:
 clr d1
 clr d0
7:
 mov (CR_BUF + 0x39ff0),d2        /* old tag -> new tag, update 16-bit sum */
 mov d0,(CR_BUF + 0x39ff0)
 mov d0,d3
 exthu d3
 add d3,d1
 mov d0,d3
 lsr 16,d3
 add d3,d1
 mov d2,d3
 exthu d3
 sub d3,d1
 mov d2,d3
 lsr 16,d3
 sub d3,d1
 movhu (CR_BUF + 2),d0
 sub d1,d0
 movhu d0,(CR_BUF + 2)
9:
 mov CR_BUF,d3                    /* stock instruction */
 jmp cr_sb_back

/* -------------------------------------------------------------------------
 * 5. Start-up Restore (cr_gx_hook -> cr_el -> cr_rst, cr_si -> cr_chk, cr_sxset -> cr_sv)
 * ------------------------------------------------------------------------- */
cr_gx_hook:
 movbu (cr_rch),d1                /* next non-zero GUI state change ends cr_chk */
 cmp 0,d1
 beq 1f
 mov d0,d1
 exthu d1
 cmp 0,d1
 beq 1f
 clr d1
 movbu d1,(cr_rch)
1:
 movbu (cr_on),d1
 cmp 0,d1
 bne 2f
 mov d0,d1
 exthu d1
 cmp 0,d1
 beq 2f
 mov mdr,d3
 add -16,sp
 mov d3,(4,sp)
 mov d0,(8,sp)
 mov a1,(12,sp)
 call cr_el,[d2,d3,a2,a3],20
 mov (12,sp),a1
 mov (8,sp),d0
 mov (4,sp),d3
 mov d3,mdr
 add 16,sp
2:
 mov d0,d3                        /* stock 6 bytes */
 exthu d3
 mov d3,d2
 asr 8,d2
 jmp gx_back

cr_el:
 movbu (cr_on),d0
 cmp 0,d0
 bne 9f
 mov (SECBITS),d0
 and 0x3ff,d0
 cmp 0x3ff,d0
 bne 9f
 mov cr_gtid,a0
 call get_tid,[a2],4
 call cr_pho,[],0
 cmp 0,d0
 beq 9f
 call cr_rst,[d2,d3,a2,a3],24
9:
 ret [d2,d3,a2,a3],20

cr_rst:
 clr d0
 call LOCK,[d2],8
 mov d0,d3
 movbu (cr_on),d0
 cmp 0,d0
 bne 6f
 mov 1,d0
 movbu d0,(cr_on)
 mov d3,d0
 call UNLOCK,[d2],8
 mov (CR_TG),d0
 mov d0,d1
 lsr 16,d1
 cmp CR_TAGV >> 16,d1
 bne 9f
 and 0xff,d0
 cmp 5,d0
 bcs 8f
 cmp 8,d0
 bcc 8f
 mov d0,(4,sp)                    /* saved crop id */
 mov 269,d0
 mov (SEC_READY),d3
 and 0x40,d3
 beq 7f
 call ar_getv,[d2,a2],24
 mov (4,sp),d1
 mov 1,d2
 cmp 5,d1
 beq 1f
 mov 3,d2
1:
 cmp d2,d0
 beq 2f
 bra 8f                           /* setting already changed: leave it */
7:
 clr d0
 movbu d0,(cr_on)
 movbu d0,(cr_self)
 ret [d2,d3,a2,a3],24
2:
 mov (cr_sra),d0                  /* do not race an in-progress RAM save */
 cmp 0,d0
 bne 7b
 movbu d1,(cr_crp)
 mov 1,d0
 movbu d0,(cr_self)
 mov 269,d0
 mov (SEC_READY),d3
 and 0x40,d3
 beq 7b
 call ar_setv,[d2,a2],20
 clr d0
 movbu d0,(cr_self)
 mov 1,d0
 movbu d0,(cr_rch)
8:
 clr d0
 mov d0,(CR_TG)
 mov d0,(CR_TG + CR_UNC)
9:
 ret [d2,d3,a2,a3],24
6:
 mov d3,d0
 call UNLOCK,[d2],8
 ret [d2,d3,a2,a3],24

cr_si:
 movbu (cr_rch),d0
 cmp 0,d0
 beq 1f
 movm [d2,d3,a2,a3],(sp)
 add -8,sp
 mov mdr,d0
 mov d0,(4,sp)
 call cr_chk,[d2,d3,a2,a3],24
 mov (4,sp),d0
 mov d0,mdr
 add 8,sp
 movm (sp),[d2,d3,a2,a3]
1:
 mov SI_BUF,a0                    /* stock 6-byte instruction */
 jmp si_back

cr_chk:
 movbu (cr_rch),d0
 cmp 0,d0
 beq 9f
 movbu (cr_usr),d0
 cmp 0,d0
 bne 8f
 movbu (cr_crp),d2
 movbu (CR_A1),d0
 cmp d2,d0
 beq 9f
 mov 1,d1
 cmp 5,d2
 beq 1f
 mov 3,d1
1:
 cmp d1,d0
 bne 8f
 mov (cr_nre),d1
 cmp CR_NRE,d1
 bcc 8f
 call cr_pho,[],0
 cmp 0,d0
 beq 9f
 mov (cr_sra),d0
 cmp 0,d0
 bne 9f
 mov (cr_nre),d1
 inc d1
 mov d1,(cr_nre)
 mov 1,d0
 movbu d0,(cr_self)
 mov 269,d0
 movbu (cr_crp),d1
 mov (SEC_READY),d3
 and 0x40,d3
 beq 7f
 call ar_setv,[d2,a2],20
7:
 clr d0
 movbu d0,(cr_self)
 bra 9f
8:
 clr d0
 movbu d0,(cr_rch)
9:
 ret [d2,d3,a2,a3],24

/* cr_sxset <- redirected from facade SetValue call to hookM (frame [d2,d3,a2,a3],68) */
cr_sxset:
 cmp 269,d0
 bne 9f
 mov d0,(cr_sv_tmp)
 mov d1,(cr_sv_tmp + 4)
 mov a0,(cr_sv_tmp + 8)
 mov a1,(cr_sv_tmp + 12)
 movbu (cr_self),d0
 cmp 0,d0
 bne 8f
 add -8,sp
 call cr_sv,[d2,d3,a2,a3],20
 add 8,sp
8:
 mov (cr_sv_tmp),d0
 mov (cr_sv_tmp + 4),d1
 mov (cr_sv_tmp + 8),a0
 mov (cr_sv_tmp + 12),a1
9:
 jmp sx_set_orig

cr_sv:
 mov cr_owt,a0
 call get_tid,[a2],4
 movhu (cr_owt),d0
 movhu (cr_gtid),d1
 cmp d1,d0
 bne 1f
 mov 1,d0
 movbu d0,(cr_usr)
1:
 ret [d2,d3,a2,a3],20

/* -------------------------------------------------------------------------
 * 6. Icons (cr_ic) and Strings (cr_str)
 * ------------------------------------------------------------------------- */
cr_ic:
 mov d0,d1
 exthu d1
 cmp 0,d1
 bne 0f
 mov 0,a0
 retf [],0
0:
 cmp CR_IC0,d1
 bcs 1f
 cmp CR_IC0 + CR_NIC,d1
 bcc 1f
 add -CR_IC0,d1
8:
 asl2 d1
 mov cr_ent,a0
 add d1,a0
 retf [],0
1:                                /* playback branch (GUI state class 5..7) */
 mov (CR_GUI),a0
 cmp 0,a0
 beq 9f
 movbu (a0),d1
 cmp 5,d1
 bcs 2f
 cmp 8,d1
 bcc 9f
 movbu (cr_pbk),d1
 cmp 0,d1
 beq 9f
 mov d1,a0                        /* 6=5:4, 7=XPan, 8=21:9 */
 mov d0,d1
 exthu d1
 cmp IC_TB_43,d1
 beq 3f
 cmp IC_TB_169,d1
 bne 9f
 cmp 6,a0
 beq 9f
 mov a0,d1                        /* 7->+4 (XPan), 8->+5 (21:9) */
 add -3,d1
 bra 8b
3:
 cmp 6,a0
 bne 9f
 mov 3,d1                         /* 6->+3 (5:4) */
 bra 8b
2:                                /* shooting screen branch (GUI class < 5, != 3) */
 movbu (cr_on),d1
 cmp 0,d1
 beq 9f
 movbu (a0),d1
 cmp 3,d1
 beq 9f
 movbu (CR_A1),d1
 cmp 5,d1
 bcs 9f
 cmp 8,d1
 bcc 9f
 mov d1,a0                        /* current crop id (5/6/7) */
 mov d0,d1
 exthu d1
 cmp IC_TB_11,d1
 beq 5f
 cmp IC_TB_169,d1
 beq 6f
 cmp IC_TB_32,d1
 beq 7f
 cmp IC_SC_11,d1
 beq 51f
 cmp IC_SC2_11,d1
 beq 51f
 cmp IC_SC_169,d1
 beq 61f
 cmp IC_SC2_169,d1
 beq 61f
 cmp IC_SC_32,d1
 beq 71f
 cmp IC_SC2_32,d1
 beq 71f
 bra 9f
5:
 cmp 5,a0
 bne 9f
 mov 3,d1
 bra 8b
6:
 cmp 6,a0
 bne 9f
 mov 4,d1
 bra 8b
7:
 cmp 7,a0
 bne 9f
 mov 5,d1
 bra 8b
51:
 cmp 5,a0
 bne 9f
 mov 6,d1
 bra 8b
61:
 cmp 6,a0
 bne 9f
 mov 7,d1
 bra 8b
71:
 cmp 7,a0
 bne 9f
 mov 8,d1
 bra 8b
9:
 mov d0,d1                        /* restore the facade's d1 = zero-extended id */
 exthu d1                         /* (a derived firmware's stock tail / its own
                                     string/icon hooks may read d1 here) */
 jmp ic_get_nz                    /* non-zero stock icon lookup */

cr_str:
 cmp CR_ST0,d0
 bcs 1f
 cmp CR_ST0 + 3,d0
 bcc 1f
 mov d0,d1
 add -CR_ST0,d1
 asl2 d1
 mov cr_strs,a0
 add d1,a0
 mov (a0),a0
 ret [d2],8
1:
 mov (cr_str_next),a0
 cmp 0,a0
 beq 2f
 jmp (a0)                         /* chain cleanly to pre-existing string hook */
2:
 mov d0,d2                        /* replay stock 6 bytes */
 call str_lang,[],0
 jmp str_back

 .balign 4
cr_strs:
 .long cr_s54, cr_sxp, cr_s219
cr_s54:
 .short 53, 58, 52, 0             /* "5:4" */
cr_sxp:
 .short 88, 80, 97, 110, 0        /* "XPan" */
cr_s219:
 .short 50, 49, 58, 57, 0         /* "21:9" */

 .balign 4
cr_ent:
 .long cr_d0, cr_d1, cr_d2, cr_d3, cr_d4, cr_d5, cr_d6, cr_d7, cr_d8
cr_d0:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d1:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d2:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d3:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d4:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d5:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d6:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d7:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d8:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0

/* -------------------------------------------------------------------------
 * 7. Grid lines fitted inside the crop strip (cr_bgv + cr_btail)
 * ------------------------------------------------------------------------- */
cr_bgv:
 mov d0,(4,sp)
 mov a0,(8,sp)
 call cr_gv0,[d2,d3,a2,a3],28
 mov d0,d2                        /* preserve getter return */
 mov (4,sp),d0
 cmp 155,d0                       /* stills grid only (not 446 movie grid) */
 bne 9f
 movbu (cr_on),d0
 cmp 0,d0
 beq 9f
 movbu (CR_A1),d0
 cmp 5,d0
 bcs 9f
 cmp 8,d0
 bcc 9f
 call cr_pho,[],0
 cmp 0,d0
 beq 9f
 mov (8,sp),a0
 mov (a0),d0
 cmp 1,d0                         /* thirds */
 beq 2f
 cmp 5,d0                         /* 6x4 */
 beq 2f
 cmp 6,d0                         /* golden */
 bne 9f
2:
 or BL_C,d0
 mov d0,(a0)
9:
 mov d2,d0
 ret [d2,d3,a2,a3],28

/* cr_map1: remap u16 coordinate d0 using axis block a1 = &cr_px (X) or &cr_py (Y).
 * Uses frame size 4 (saves MDR on stack because divu clobbers MDR). */
cr_map1:
 mov (0,a1),d1
 sub d1,d0
 bcc 1f
 clr d0
1:
 mov (24,a1),d1                   /* sn (cr_sw / cr_sh) */
 mul d1,d0
 clr d1
 mov d1,mdr
 mov (8,a1),d1                    /* pn (cr_pw / cr_ph) */
 divu d1,d0
 mov (16,a1),d1                   /* s0 (cr_sx / cr_sy) */
 add d1,d0
 ret [],4

cr_btail:
 inc d3
 add 68,a1
 cmp d1,d3
 bcc 1f
 jmp gl_loop
1:
 mov d0,d2
 and 0xfffffdf0,d2                /* only BL_C (0x200) + low nibble allowed */
 bne 0f
 mov d0,d2
 and BL_C,d2
 bne 2f
0:
 jmp gl_ret
2:
 mov d0,(bl_v)
 mov d1,d3                        /* rewind a1 back to record 0 */
3:
 add -68,a1
 add -1,d3
 bne 3b
 mov bl_r,a2                      /* zero bl_r (64 B) */
 clr d2
 clr d3
4:
 mov d2,(d3,a2)
 add 4,d3
 cmp 64,d3
 bcs 4b
 mov (bl_v),d2                    /* copy stock grid record (1, 5, or 6) -> bl_r */
 and 15,d2
 mov a1,a0
 mov d1,d3
51:
 mov (a0),d0
 cmp d2,d0
 beq 52f
 add 68,a0
 add -1,d3
 bne 51b
 bra 8f
52:
 add 4,a0
 clr d3
53:
 mov (d3,a0),d0
 mov d0,(d3,a2)
 add 4,d3
 cmp 64,d3
 bcs 53b
 mov a1,a0                        /* find thirds record (1) for picture bounds */
 mov d1,d3
61:
 mov (a0),d0
 cmp 1,d0
 beq 62f
 add 68,a0
 add -1,d3
 bne 61b
 bra 8f
62:
 movhu (44,a0),d0                 /* x0 */
 movhu (48,a0),d1                 /* x1 */
 movhu (6,a0),d2                  /* y0 */
 movhu (10,a0),d3                 /* y1 */
 mov bl_q,a3
 movhu d0,(0,a3)
 movhu d1,(2,a3)
 movhu d2,(4,a3)
 movhu d3,(6,a3)
 mov d0,(cr_px)
 sub d0,d1
 mov d1,(cr_pw)
 mov d2,(cr_py)
 sub d2,d3
 mov d3,(cr_ph)
 movbu (CR_A1),d0
 cmp 5,d0
 bne 63f
 mov d3,(cr_sh)                   /* 5:4: full height, width = h * 5 / 4 */
 mov d3,d0
 mov 5,d2
 mul d2,d0
 lsr 2,d0
 mov d0,(cr_sw)
 bra 65f
63:
 mov d1,(cr_sw)                   /* XPan / 21:9: full width */
 mov d1,d2
 cmp 6,d0
 bne 64f
 mov 24,d0
 mov 65,d3
 bra 641f
64:
 mov 9,d0
 mov 21,d3
641:
 mul d2,d0
 clr d1
 mov d1,mdr
 divu d3,d0
 mov d0,(cr_sh)
65:
 mov (cr_sh),d0                   /* clamp to picture bounds */
 mov (cr_ph),d1
 cmp d1,d0
 bls 651f
 mov d1,(cr_sh)
651:
 mov (cr_sw),d0
 mov (cr_pw),d1
 cmp d1,d0
 bls 652f
 mov d1,(cr_sw)
652:
 mov (cr_pw),d0                   /* center strip inside picture */
 mov (cr_sw),d1
 sub d1,d0
 lsr 1,d0
 mov (cr_px),d1
 add d1,d0
 mov d0,(cr_sx)
 mov (cr_ph),d0
 mov (cr_sh),d1
 sub d1,d0
 lsr 1,d0
 mov (cr_py),d1
 add d1,d0
 mov d0,(cr_sy)
 mov (cr_pw),d0
 cmp 0,d0
 beq 8f
 mov (cr_ph),d0
 cmp 0,d0
 beq 8f
 clr d3                           /* remap all 8 non-empty line rects */
66:
 mov a2,a0
 add d3,a0
 mov (a0),d0
 mov (4,a0),d1
 or d1,d0
 beq 67f
 mov cr_px,a1
 movhu (0,a0),d0
 call cr_map1,[],4
 movhu d0,(0,a0)
 movhu (4,a0),d0
 call cr_map1,[],4
 movhu d0,(4,a0)
 add 4,a1                         /* cr_py */
 movhu (2,a0),d0
 call cr_map1,[],4
 movhu d0,(2,a0)
 movhu (6,a0),d0
 call cr_map1,[],4
 movhu d0,(6,a0)
67:
 add 8,d3
 cmp 64,d3
 bcs 66b
8:                                /* write bl_r -> (20,sp) [5 V] and (24,sp) [3 H] */
 mov (20,sp),a1
 clr d0
81:
 movhu (d0,a2),d1
 movhu d1,(d0,a1)
 add 2,d0
 cmp 40,d0
 bcs 81b
 mov (24,sp),a1
 add 40,a2
 clr d0
82:
 movhu (d0,a2),d1
 movhu d1,(d0,a1)
 add 2,d0
 cmp 24,d0
 bcs 82b
 ret [d2,d3,a2,a3],16

/* -------------------------------------------------------------------------
 * 8. AF Target Spec (cr_spec), Live Histogram Trim (cr_dhm/cr_trim),
 *    Zoom/Magnify (cr_za1/cr_za2/cr_zm), Image Aspect Sizes (cr_szr)
 * ------------------------------------------------------------------------- */
cr_spec:
 mov (8,sp),a0                    /* stock 6 bytes */
 mov (a0),d0
 movbu d0,(9,a3)
 movbu (cr_on),d0
 cmp 0,d0
 beq 9f
 movbu (9,a3),d0
 cmp 5,d0
 bne 1f
 mov 1,d0
 bra 3f
1:
 cmp 6,d0
 beq 2f
 cmp 7,d0
 bne 9f
2:
 mov 3,d0
3:
 movbu (CR_EYE),d1                 /* remap only while the eye is at the finder.  cr_spec runs
                                    * when a joystick input builds the stock AF target
                                    * screen, so the gate must be live at that moment:
                                    * the aspect object's +608 (and the frame-style
                                    * object's EVF flag) only hold the boot-time device
                                    * and never change on a runtime LCD <-> EVF switch,
                                    * while this byte does (it is what the stock output
                                    * selector 0x6020f65b tests: eye 2 -> EVF).  On the
                                    * EVF the base-aspect AF target layout draws and
                                    * moves; the rear OSD hard-faults drawing it over the
                                    * crop picture, so with the eye away the spec keeps the
                                    * raw hidden-aspect id (no AF target overlay). */
 cmp 2,d1
 bne 9f
 movbu d0,(9,a3)
 mov (cr_spn),d0
 inc d0
 mov d0,(cr_spn)
9:
 jmp cr_spec_back

cr_dhm:
 movm [d2,d3,a2,a3],(sp)          /* stock 6-byte prologue */
 add -256,sp
 cmp 0,a1
 beq 9f
 call cr_trim,[],0
9:
 jmp cr_dhm_back

cr_trim:
 movbu (cr_on),d2
 cmp 0,d2
 beq 9f
 movbu (CR_A1),d3
 cmp 5,d3
 beq 5f
 cmp 6,d3
 beq 6f
 cmp 7,d3
 bne 9f
 mov 9,d2                         /* 21:9 */
 mov 21,a2
 bra 7f
6:
 mov 24,d2                        /* XPan */
 mov 65,a2
7:
 movhu (4,a1),d3
 mul d2,d3
 clr d2
 mov d2,mdr
 mov a2,d2
 divu d2,d3
 movhu (6,a1),d2
 cmp d2,d3
 bcc 9f
 movhu d3,(6,a1)
 sub d3,d2
 lsr 1,d2
 movhu (2,a1),d3
 add d2,d3
 movhu d3,(2,a1)
 bra 8f
5:
 movhu (6,a1),d3                  /* 5:4 */
 mov 5,d2
 mul d2,d3
 lsr 2,d3
 movhu (4,a1),d2
 cmp d2,d3
 bcc 9f
 movhu d3,(4,a1)
 sub d3,d2
 lsr 1,d2
 movhu (0,a1),d3
 add d2,d3
 movhu d3,(0,a1)
8:
 mov (cr_hn),d2
 inc d2
 mov d2,(cr_hn)
9:
 ret [],0

cr_za1:
 call cr_gar,[d2],16
 call cr_zm,[],0
 jmp cr_za1_back
cr_za2:
 call cr_gar,[d2],16
 call cr_zm,[],0
 jmp cr_za2_back
cr_zm:
 cmp 5,d0
 bne 1f
 mov 1,d0
 bra 2f
1:
 cmp 6,d0
 bcs 9f
 cmp 8,d0
 bcc 9f
 mov 3,d0
2:
 mov (cr_zn),d1
 inc d1
 mov d1,(cr_zn)
9:
 ret [],0

cr_szr:
 cmp 0,d2
 bne 8f
 mov (56,sp),d0
 add -5,d0
 cmp 3,d0
 bcc 8f
 mov (cr_szr_ptr),a1
 cmp 0,a1
 beq 8f
 mov 266,d1
 mul d0,d1
 add d1,a1
 jmp cr_szb
8:
 add cr_szt,a1                    /* stock 6-byte instruction */
 jmp cr_szb

/* -------------------------------------------------------------------------
 * 9. Playback Ratio Label (cr_pbk1) & Playback Quality Label (cr_pqo / cr_pqg)
 * ------------------------------------------------------------------------- */
cr_pbk1:
 mov d0,(cr_pbsv)
 mov d1,(cr_pbsv + 4)
 clr d2
 movhu (a3),d1                    /* h */
 cmp 0,d1
 beq 8f
 mov d1,a0
 lsr 4,d1
 add a0,d1
 add a0,d1                        /* 2.0625 * h */
 movhu (a2),d0                    /* w */
 cmp d1,d0
 bls 4f
 mov a0,d1                        /* wide: XPan > 2.5156*h, else 21:9 */
 lsr 6,d1
 add a0,d1
 add a0,d1
 mov a0,d2
 lsr 1,d2
 add d2,d1
 mov 7,d2
 cmp d1,d0
 bhi 8f
 mov 8,d2
 bra 8f
4:
 mov a0,d1                        /* 5:4: 1.1719*h < w <= 1.2891*h */
 lsr 3,d1
 add a0,d1
 mov a0,d2
 lsr 5,d2
 add d2,d1
 mov a0,d2
 lsr 6,d2
 add d2,d1
 clr d2
 cmp d1,d0
 bls 8f
 mov a0,d1
 lsr 2,d1
 add a0,d1
 mov a0,d2
 lsr 5,d2
 add d2,d1
 mov a0,d2
 lsr 7,d2
 add d2,d1
 clr d2
 cmp d1,d0
 bhi 8f
 mov 6,d2
8:
 movbu d2,(cr_pbk)
 mov (cr_pbsv),d0
 mov (cr_pbsv + 4),d1
 mov (PBK_SP_OFF,sp),d2           /* stock 6 bytes */
 mov 78,a0
 jmp cr_pbk1_back

cr_pqo:                           /* no mul/div/call (mdr is return addr!) */
 mov d0,(cr_pqsv)
 mov d1,(cr_pqsv + 4)
 cmp 1,d0
 beq 1f
 cmp 5,d0
 bne 9f
1:
 movhu (28,sp),d3                 /* h */
 cmp 0,d3
 beq 8f
 movhu (24,sp),d2                 /* w */
 mov a1,d0
 exthu d0
 mov 0,a3
 cmp 3,d0
 ble 2f
 mov 1,a3
 cmp 6,d0
 ble 2f
 mov 2,a3
 cmp 8,d0
 ble 2f
 mov 3,a3
2:
 cmp 1,d1
 bne 4f
 mov d3,d0                        /* 16:9 class: wide crop if w > 2.0625*h */
 lsr 4,d0
 add d3,d0
 add d3,d0
 cmp d0,d2
 bls 8f
 mov CR_PQ_169,a0
 mov 28,d1
3:
 movhu (a0),d0
 cmp a3,d0
 bne 31f
 movhu (2,a0),d0
 cmp d2,d0
 beq 7f
31:
 add 12,a0
 add -1,d1
 bne 3b
 bra 8f
4:
 cmp 0,d1
 bne 8f
 mov d3,d0                        /* 4:3 class: 5:4 crop if w <= 1.28125*h */
 lsr 5,d0
 add d3,d0
 mov d3,d1
 lsr 2,d1
 add d1,d0
 cmp d0,d2
 bhi 8f
 mov CR_PQ_43,a0
 mov 36,d1
5:
 movhu (a0),d0
 cmp a3,d0
 bne 51f
 movhu (4,a0),d0
 cmp d3,d0
 beq 7f
51:
 add 12,a0
 add -1,d1
 bne 5b
 bra 8f
7:
 mov (8,a0),d0
 mov d0,(cr_pqm)
 movhu d2,(cr_pqw)
 movhu d3,(cr_pqh)
 bra 9f
8:
 clr d0
 mov d0,(cr_pqm)
9:
 mov (cr_pqsv),d0
 mov (cr_pqsv + 4),d1
 mov d0,d3                        /* stock 5 bytes */
 mov PQ_MISS,a3
 mov a3,(sp)
 jmp cr_pq_back

cr_pqg:
 mov (1012,sp),d0                 /* stock 8 bytes */
 mov (1016,sp),d1
 cmp PQ_MISS,d1
 bne 9f
 mov d0,(cr_pqsv + 8)
 mov (cr_pqm),d0
 cmp 0,d0
 beq 8f
 movhu (872,sp),d0
 movhu (cr_pqw),d1
 cmp d1,d0
 bne 7f
 movhu (874,sp),d0
 movhu (cr_pqh),d1
 cmp d1,d0
 bne 7f
 mov (cr_pqm),d1
 bra 8f
7:
 mov PQ_MISS,d1
8:
 mov (cr_pqsv + 8),d0
9:
 jmp cr_pqg_back
