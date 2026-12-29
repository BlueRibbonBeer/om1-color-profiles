/* Non-destructive hardware IMG2 YUV422 status pill & progress bar for E14P
 * Placed inside .dp_ext (Section 6 @ 0x60f42000).
 *
 * Surface: double-buffered 256 x 36 YUV422 (Y0 Cb Y1 Cr, 512 B stride, 18,432 B/buf).
 * 1:1 unscaled (RSZ1=0) so zero A6 second-tap edge violations on either TFT or EVF.
 *
 * States:
 *   0 = HIDDEN
 *   1 = WARMING   ("WARM A53  XX%", amber progress bar)
 *   2 = READY_1   ("HALF 1/2" + [ ] [ ] mini frame icons)
 *   3 = PREDEC_1  ("1/2 DEC   XX%", cyan progress bar)
 *   4 = READY_2   ("HALF 2/2" + [#] [ ] mini frame icons)
 *   5 = STITCHING ("STITCH    XX%", gold-green progress bar)
 *   6 = DONE      ("DONE     100%", emerald green bar)
 *   7 = ERROR     ("ERR FAIL", red bar)
 */

.section .dp_ext,"ax"
 .set DP_OV_W,        256
 .set DP_OV_H,        36
 .set DP_OV_STRIDE,   512
 .set DP_OV_DMALD,    32              /* (512 / 128) << 3 */
 .set DP_OV_DMABN,    32              /* ceil(256 / 64) << 3 */
 .set DP_OV_WORDS,    4608            /* (256 * 36 * 2) / 4 */

 .set DP_PREV_W,      448
 .set DP_PREV_H,      600
 .set DP_PREV_STRIDE, 896             /* 448 * 2 B = 7 * 128 B */
 .set DP_PREV_BYTES,  537600          /* 448 * 600 * 2 B */
 .set DP_PREV_WORDS,  134400          /* 448 * 600 * 2 / 4 */
 .set DP_PREV_DMALD,  56              /* (896 / 128) << 3 */
 .set DP_PREV_DMABN,  56              /* ceil(448 / 64) << 3 */

 .set DP_REV_BYTES,   786432          /* 768 * 512 * 2 B */
 .set DP_REV_DMALD,   96              /* (1536 / 128) << 3 */
 .set DP_REV_DMABN,   96              /* ceil(768 / 64) << 3 */

 /* Packed YUV422 macropixels: (Cr<<24)|(Y1<<16)|(Cb<<8)|Y0 */
 .set YUV_BG,         0x80188018      /* deep charcoal (Y=24) */
 .set YUV_GRAY,       0x80408040      /* neutral matte gray (Y=64) */
 .set YUV_BORDER,     0x80908090      /* crisp neutral grey (Y=144) */
 .set YUV_WHITE,      0x80eb80eb      /* pure bright text (Y=235) */
 .set YUV_TRACK,      0x802c802c      /* bar track (Y=44) */
 .set YUV_AMBER,      0xacb038b0      /* warm amber */
 .set YUV_CYAN,       0x4ca8b0a8      /* sky cyan */
 .set YUV_EMERALD,    0x48a854a8      /* emerald green */
 .set YUV_LIME,       0x74c448c4      /* bright gold-green */
 .set YUV_RED,        0xd8606060      /* alert red */

/* =========================================================================
 * dp_active_ch: leaf, returns d0 = 1 (EVF), 2 (TFT), or 0 (none/transition)
 * Clobbers d0, d1.
 * ========================================================================= */
 .global dp_active_ch
 .balign 4
dp_active_ch:
 mov (0x9bb90060),d0                 /* TFT DMAEN */
 and 0x20,d0
 mov (0x9bb88060),d1                 /* EVF DMAEN */
 and 0x20,d1
 cmp 0,d0
 beq 1f
 cmp 0,d1
 bne 2f
 mov 2,d0                            /* TFT only */
 ret [],0
1:
 cmp 0,d1
 beq 3f
 mov 1,d0                            /* EVF only */
 ret [],0
2:
 movbu (EYE_WORD),d0                 /* byte: 1=TFT, 2=EVF */
 cmp 2,d0
 beq 4f
 mov 2,d0
 ret [],0
4:
 mov 1,d0
 ret [],0
3:
 clr d0
 ret [],0

/* =========================================================================
 * dp_commit_image: jumped from dp_img2_tramp when stock IMG2 slot is empty.
 * MUST preserve d0, d3, a1, a2, a3! Only d2 and a0 are scratch.
 * d1 holds the accumulated DMAEN bitmask (we may OR 16 into d1).
 * ========================================================================= */
 .global dp_commit_image
 .balign 4
dp_commit_image:
 mov (8,sp),d2
 mov (DP_OV_CH_UC),a0
 cmp a0,d2
 bne .Lci_skip
 mov d1,d2
 and 0x20,d2                         /* IMG1 Live View must be enabled */
 beq .Lci_skip
 mov (GUI_STATE),d2
 cmp 0x0108,d2                       /* strictly Live View (E14P byte-swapped 0x0108) */
 bne .Lci_skip
 mov (CR_M44),d2
 cmp 1,d2                            /* never in Movie mode */
 beq .Lci_skip
 movbu (CR_A1),d2
 cmp DP_ASPECT_VAL,d2
 bne .Lci_skip
 mov (8,sp),d2
 cmp 1,d2
 beq 10f
 mov (TH_PERMIT),d2                  /* TFT (ch=2) requires bit 0 */
 and 1,d2
 beq .Lci_skip
 bra 11f
10:
 mov (TH_PERMIT),d2                  /* EVF (ch=1) requires bit 1 */
 and 2,d2
 beq .Lci_skip
11:
 mov (4,sp),a0
 inc4 a0
 mov (12,a0),d2
 cmp 0,d2
 beq 1f
 cmp 128,d2
 bne .Lci_skip
1:
 mov (8,sp),d2
 asl 15,d2
 add 0x9bb80000,d2
 mov d2,a0
 mov (0x060,a0),d2
 and 0x10,d2
 beq .Lci_skip
 mov (0x394,a0),d2
 mov (DP_OV_SADR0_UC),a0
 cmp a0,d2
 beq .Lci_keep
 mov (DP_OV_SADR1_UC),a0
 cmp a0,d2
 beq .Lci_keep
 mov (DP_OV_SADR2_UC),a0
 cmp a0,d2
 bne .Lci_skip
.Lci_keep:
 or 16,d1                            /* keep IMG2 DMAEN bit 4 asserted */
.Lci_skip:
 jmp dp_native_skip

/* =========================================================================
 * dp_yield_img2: synchronously restore the 12 non-SADR stock IMG2 regs,
 * SPOS, and AREA3 right before stock MENU/shutter/RecView takes over IMG2.
 * Preserves d0, d1, d3, a1, a2, a3 and reloads a0 = (4,sp) + 4!
 * ========================================================================= */
 .global dp_yield_img2
 .balign 4
dp_yield_img2:
 add -28,sp
 mov d0,(4,sp)
 mov d1,(8,sp)
 mov d3,(12,sp)
 mov a1,(16,sp)
 mov a2,(20,sp)
 mov a3,(24,sp)

 mov (36,sp),d0                      /* original (8,sp) = ch */
 cmp 1,d0
 beq 1f
 cmp 2,d0
 bne 3f
1:
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a3                           /* VSC channel base */
 mov dp_ov_reg_offs,a2
 inc4 a2                             /* skip 0x394 (DMASADR) — stock writes it */
 mov DP_OV_SAVED_UC,a1
 inc4 a1
 mov 12,d3
2:
 mov (a2),d2
 mov a3,a0
 add d2,a0
 mov (a1),d0
 mov d0,(a0)
 inc4 a2
 inc4 a1
 add -1,d3
 bne 2b
 /* Restore SPOS bits 14:8 and AREA3 */
 mov (0x3d8,a3),d2
 and 0xffff80ff,d2
 mov (DP_OV_SAV_SPOS_UC),d0
 or d0,d2
 mov d2,(0x3d8,a3)
 mov (DP_OV_SAV_A3_UC),d0
 mov d0,(0x440,a3)
3:
 clr d0
 mov d0,(DP_OV_ON_UC)
 mov d0,(DP_OV_CH_UC)
 mov d0,(DP_OV_LAST_ST_UC)
 mov d0,(DP_GRAY_DRAWN_UC)
 mov -1,d0
 mov d0,(DP_OV_LAST_PCT_UC)

 mov (4,sp),d0
 mov (8,sp),d1
 mov (12,sp),d3
 mov (16,sp),a1
 mov (20,sp),a2
 mov (24,sp),a3
 add 28,sp
 mov (4,sp),a0
 inc4 a0
 jmp dp_native_img2

/* =========================================================================
 * dp_ov_is_ours: checks if channel d0 currently displays our IMG2 buffer.
 * Returns d0 = 1 if active & ours, 0 otherwise. Clobbers d0, d1, a0.
 * ========================================================================= */
dp_ov_is_ours:
 cmp 1,d0
 beq 1f
 cmp 2,d0
 bne 0f
1:
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a0
 mov (0x060,a0),d0
 and 0x10,d0
 beq 0f
 mov (0x394,a0),d0
 mov (DP_OV_SADR0_UC),d1
 cmp d1,d0
 beq 2f
 mov (DP_OV_SADR1_UC),d1
 cmp d1,d0
 beq 2f
 mov (DP_OV_SADR2_UC),d1
 cmp d1,d0
 bne 0f
2:
 mov 1,d0
 ret [],0
0:
 clr d0
 ret [],0

/* =========================================================================
 * dp_ov_restore_locked: restore saved 13 IMG2 regs + SPOS + AREA3 on ch d0.
 * Caller MUST hold LOCK. Clobbers d0..d3, a0..a3.
 * ========================================================================= */
dp_ov_restore_locked:
 mov d0,(4,sp)
 cmp 1,d0
 beq 1f
 cmp 2,d0
 bne 9f
1:
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a3                           /* VSC channel base */
 mov (0x060,a3),d1
 cmp 0,d1
 beq 9f                              /* stopped panel: never touch */
 mov (0x394,a3),d1
 mov (DP_OV_SADR0_UC),d2
 cmp d2,d1
 beq 2f
 mov (DP_OV_SADR1_UC),d2
 cmp d2,d1
 beq 2f
 mov (DP_OV_SADR2_UC),d2
 cmp d2,d1
 bne 9f                              /* stock already took over IMG2 */
2:
 mov (4,sp),d0
 clr d1
 call ov_hold,[d2,d3],8
 mov (0x060,a3),d1
 and -17,d1
 mov d1,(0x060,a3)                   /* clear IMG2 DMAEN bit 4 */
 mov dp_ov_reg_offs,a2
 mov DP_OV_SAVED_UC,a1
 mov 13,d3
3:
 mov (a2),d1
 mov a3,a0
 add d1,a0
 mov (a1),d2
 mov d2,(a0)
 inc4 a2
 inc4 a1
 add -1,d3
 bne 3b
 /* Restore SPOS bits 14:8 and AREA3 */
 mov (0x3d8,a3),d1
 and 0xffff80ff,d1
 mov (DP_OV_SAV_SPOS_UC),d2
 or d2,d1
 mov d1,(0x3d8,a3)
 mov (DP_OV_SAV_A3_UC),d2
 mov d2,(0x440,a3)
 mov (4,sp),d0
 mov 1,d1
 call ov_hold,[d2,d3],8
9:
 ret [d2,d3,a2,a3],24

/* =========================================================================
 * dp_ov_release: safely release our IMG2 overlay and restore stock regs.
 * ========================================================================= */
 .global dp_ov_release
 .balign 4
dp_ov_release:
 clr d0
 call LOCK,[d2],8
 mov d0,(4,sp)
 mov (DP_OV_ON_UC),d0
 cmp 0,d0
 beq 1f
 mov (DP_OV_CH_UC),d0
 call dp_ov_restore_locked,[d2,d3,a2,a3],24
 clr d0
 mov d0,(DP_OV_ON_UC)
 mov d0,(DP_OV_CH_UC)
 mov d0,(DP_OV_LAST_ST_UC)
 mov d0,(DP_GRAY_DRAWN_UC)
 mov -1,d0
 mov d0,(DP_OV_LAST_PCT_UC)
1:
 mov (4,sp),d0
 call UNLOCK,[d2],8
 ret [d2,d3,a2,a3],24

/* =========================================================================
 * dp_ov_publish(d0 = ch, a0 = buf_uc): program IMG2 on active channel.
 * Returns d0 = 1 ok, 0 skipped/busy.
 * ========================================================================= */
 .global dp_ov_publish
 .balign 4
dp_ov_publish:
 mov d0,(4,sp)                       /* ch */
 mov a0,(8,sp)                       /* buf_uc */
 clr d0
 call LOCK,[d2],8
 mov d0,(12,sp)                      /* saved irq mask */

 mov (4,sp),d0
 cmp 1,d0
 beq 1f
 cmp 2,d0
 bne .Lop_fail
1:
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a3                           /* VSC channel base */
 mov (0x060,a3),d1
 cmp 0,d1
 beq .Lop_fail                       /* stopped panel */
 and 0x10,d1
 beq 2f
 /* IMG2 currently enabled: verify we own it, else yield to stock */
 mov (0x394,a3),d1
 mov (DP_OV_SADR0_UC),d2
 cmp d2,d1
 beq 2f
 mov (DP_OV_SADR1_UC),d2
 cmp d2,d1
 beq 2f
 mov (DP_OV_SADR2_UC),d2
 cmp d2,d1
 bne .Lop_fail
2:
 /* Publish SADR tags */
 mov DP_OV_BUF0_UC,d0
 lsr 4,d0
 mov d0,(DP_OV_SADR0_UC)
 mov DP_OV_BUF1_UC,d0
 lsr 4,d0
 mov d0,(DP_OV_SADR1_UC)
 mov DP_PREV_BUF_UC,d0
 lsr 4,d0
 mov d0,(DP_OV_SADR2_UC)

 /* Switching channel while active? Restore old channel first */
 mov (DP_OV_ON_UC),d0
 cmp 0,d0
 beq 3f
 mov (DP_OV_CH_UC),d0
 mov (4,sp),d1
 cmp d1,d0
 beq 4f
 call dp_ov_restore_locked,[d2,d3,a2,a3],24
 /* Reload a3 after restore */
 mov (4,sp),d0
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a3
3:
 /* Fresh claim: snapshot 13 stock IMG2 regs + SPOS + AREA3 */
 mov dp_ov_reg_offs,a2
 mov DP_OV_SAVED_UC,a1
 mov 13,d3
31:
 mov (a2),d1
 mov a3,a0
 add d1,a0
 mov (a0),d2
 mov d2,(a1)
 inc4 a2
 inc4 a1
 add -1,d3
 bne 31b
 mov (0x3d8,a3),d1
 and 0x7f00,d1
 mov d1,(DP_OV_SAV_SPOS_UC)
 mov (0x440,a3),d1
 mov d1,(DP_OV_SAV_A3_UC)

4:
 /* Read VIDEOAREA1 (0x420) & VIDEOAREA2 (0x424) */
 mov (0x420,a3),d2
 mov d2,d3
 exthu d3                            /* pw */
 cmp 320,d3
 bcs .Lop_fail
 lsr 16,d2                           /* hstart */
 mov d2,(16,sp)
 mov d3,d0
 add -DP_OV_W,d0
 lsr 1,d0
 and -2,d0                           /* x = ((pw - 256) >> 1) & ~1 */
 mov (16,sp),d1
 add d0,d1
 asl 16,d1
 or DP_OV_W,d1
 mov d1,(20,sp)                      /* IMG2AREA1 */

 mov (0x424,a3),d2
 mov d2,d3
 exthu d3                            /* ph */
 cmp 240,d3
 bcs .Lop_fail
 lsr 16,d2                           /* vstart */
 mov (4,sp),d0
 cmp 1,d0
 beq 41f
 mov 56,d1                           /* TFT: top y = 56 */
 bra 42f
41:
 mov 96,d1                           /* EVF: top y = 96 */
42:
 mov DP_OV_H,d3                      /* h = 36 */
 mov (0x720,a3),d0
 btst 0x01000000,d0
 bne 43f
 /* Two-field EVF: halve y and height, program AREA3 inside hold */
 lsr 1,d1
 lsr 1,d3
43:
 add d1,d2                           /* vstart + y */
 mov d2,(16,sp)                      /* save for AREA3 */
 asl 16,d2
 or d3,d2
 mov d2,(24,sp)                      /* IMG2AREA2 */

 /* Program IMG2 inside ov_hold bracket */
 mov (4,sp),d0
 clr d1
 call ov_hold,[d2,d3],8

 mov (0x720,a3),d0
 btst 0x01000000,d0
 bne 44f
 mov (16,sp),d0
 mov d0,(0x440,a3)                   /* field-mode IMG2AREA3 */
44:
 mov (8,sp),d0
 lsr 4,d0
 mov d0,(0x394,a3)                   /* IMG2DMASADR */
 mov DP_OV_DMALD,d0
 mov d0,(0x3ac,a3)                   /* IMG2DMALD */
 mov DP_OV_DMABN,d0
 mov d0,(0x3c4,a3)                   /* IMG2DMABN */
 clr d0
 mov d0,(0x404,a3)                   /* IMG2FMT = 0 (YC422) */
 mov (20,sp),d0
 mov d0,(0x438,a3)                   /* IMG2AREA1 */
 mov (24,sp),d0
 mov d0,(0x43c,a3)                   /* IMG2AREA2 */
 clr d0
 mov d0,(0x504,a3)                   /* IMG2RSZ1 = 0 (1:1) */
 mov 4096,d0
 mov d0,(0x508,a3)                   /* IMG2RSZ2 = 4096 */
 clr d0
 mov d0,(0x50c,a3)                   /* IMG2RSZ3 = 0 */
 mov 4096,d0
 mov d0,(0x510,a3)                   /* IMG2RSZ4 = 4096 */
 clr d0
 mov d0,(0x514,a3)                   /* IMG2RSZ5 = 0 */
 mov d0,(0x518,a3)                   /* IMG2RSZ6 = 0 */
 mov 0x100,d0
 mov d0,(0x624,a3)                   /* IMG2PLANC = 0x100 */
 mov (0x3d8,a3),d0
 and 0xffff80ff,d0
 mov d0,(0x3d8,a3)                   /* IMG2 SPOS = 0 */
 mov (0x060,a3),d0
 or 0x10,d0
 mov d0,(0x060,a3)                   /* enable IMG2 bit 4 */

 mov (4,sp),d0
 mov 1,d1
 call ov_hold,[d2,d3],8

 mov (4,sp),d0
 mov d0,(DP_OV_CH_UC)
 mov 1,d0
 mov d0,(DP_OV_ON_UC)
 mov (12,sp),d0
 call UNLOCK,[d2],8
 mov 1,d0
 ret [d2,d3,a2,a3],48

.Lop_fail:
 mov (12,sp),d0
 call UNLOCK,[d2],8
 clr d0
 ret [d2,d3,a2,a3],48

/* =========================================================================
 * Helper: fill rect in 256x36 YUV422 macropixel buffer
 *   a0 = buf_uc, d0 = (y << 16) | x_even, d1 = (h << 16) | w_even, a1 = color_u32
 * Clobbers d0..d3, a0..a3.
 * ========================================================================= */
dp_ov_fill:
 mov d0,d2
 lsr 16,d2                           /* y */
 exthu d0                            /* x */
 mov d1,d3
 lsr 16,d3                           /* h */
 exthu d1                            /* w */
 lsr 1,d1                            /* words_per_row */
 asl 9,d2                            /* y * 512 */
 add d2,a0
 asl 1,d0                            /* x * 2 bytes */
 add d0,a0
 mov a1,d0                           /* color word */
 cmp 0,d3
 beq 9f
 cmp 0,d1
 beq 9f
1:
 mov a0,a2
 mov d1,d2
2:
 mov d0,(a2)
 inc4 a2
 add -1,d2
 bne 2b
 add DP_OV_STRIDE,a0
 add -1,d3
 bne 1b
9:
 ret [d2,d3,a2,a3],16

/* =========================================================================
 * Helper: draw 1 scaled 5x7 glyph (2x2 px per dot = 10x14 px) at (a0=dst, d0=glyph_idx, a1=color)
 * ========================================================================= */
dp_ov_glyph:
 cmp 41,d0
 bcc 9f
 mov 7,d1
 mulu d1,d0
 mov dp_font5x7,a2
 add d0,a2
 mov a1,d2                           /* color word */
 mov 7,d3                            /* 7 rows */
1:
 movbu (a2),d0                       /* 5-bit row mask (bit4=left .. bit0=right) */
 inc a2
 mov a0,a3
 add DP_OV_STRIDE,a3                 /* second scanline (2x height) */
 btst 16,d0; beq 20f; mov d2,(0,a0);  mov d2,(0,a3)
20:
 btst 8,d0;  beq 21f; mov d2,(4,a0);  mov d2,(4,a3)
21:
 btst 4,d0;  beq 22f; mov d2,(8,a0);  mov d2,(8,a3)
22:
 btst 2,d0;  beq 23f; mov d2,(12,a0); mov d2,(12,a3)
23:
 btst 1,d0;  beq 24f; mov d2,(16,a0); mov d2,(16,a3)
24:
 add DP_OV_STRIDE * 2,a0
 add -1,d3
 bne 1b
9:
 ret [d2,d3,a2,a3],16

/* =========================================================================
 * Helper: draw ASCII string (a0 = buf_uc, d0 = x_even, d1 = y, a1 = asciz)
 * ========================================================================= */
dp_ov_text:
 mov a0,(4,sp)                       /* buf_uc */
 mov d0,(8,sp)                       /* cur_x */
 mov d1,(12,sp)                      /* y */
 mov a1,(16,sp)                      /* str ptr */
.Lot_loop:
 mov (16,sp),a2
 movbu (a2),d0
 cmp 0,d0
 beq .Lot_done
 inc a2
 mov a2,(16,sp)
 call dp_char_to_idx,[],0            /* d0 = 0..40 */
 mov (4,sp),a0
 mov (12,sp),d1
 asl 9,d1                            /* y * 512 */
 add d1,a0
 mov (8,sp),d1
 asl 1,d1                            /* x * 2 B */
 add d1,a0
 mov YUV_WHITE,a1
 call dp_ov_glyph,[d2,d3,a2,a3],16
 mov (8,sp),d0
 add 12,d0                           /* 10 px glyph + 2 px gap */
 cmp 240,d0
 bcc .Lot_done
 mov d0,(8,sp)
 bra .Lot_loop
.Lot_done:
 ret [d2,d3,a2,a3],40

/* Map ASCII byte in d0 -> font index 0..40 (0=space) */
dp_char_to_idx:
 cmp 'A',d0; bcs 1f
 cmp 'Z'+1,d0; bcc 1f
 add -'A'+1,d0                       /* 1..26 */
 ret [],0
1:
 cmp '0',d0; bcs 2f
 cmp '9'+1,d0; bcc 2f
 add -'0'+27,d0                      /* 27..36 */
 ret [],0
2:
 cmp '/',d0; bne 3f; mov 37,d0; ret [],0
3:
 cmp '.',d0; bne 4f; mov 38,d0; ret [],0
4:
 cmp '%',d0; bne 5f; mov 39,d0; ret [],0
5:
 cmp '-',d0; bne 6f; mov 40,d0; ret [],0
6:
 clr d0                              /* space */
 ret [],0

/* Format "XX%" (or "100%") into dp_ov_pct_str; d0 = pct (0..100) */
dp_fmt_pct:
 cmp 100,d0
 bcs 1f
 mov dp_ov_pct100,a1
 ret [],0
1:
 mov dp_ov_pct_str,a1
 mov 10,d1
 ext d0
 div d1,d0
 mov mdr,d2
 cmp 0,d0
 bne 2f
 mov ' ',d0
 bra 3f
2:
 add '0',d0
3:
 movbu d0,(0,a1)
 add '0',d2
 movbu d2,(1,a1)
 mov '%',d0
 movbu d0,(2,a1)
 clr d0
 movbu d0,(3,a1)
 ret [],0

/* =========================================================================
 * dp_ov_render(a0 = buf_uc, d0 = state, d1 = pct): draw pill UI into buf_uc
 * ========================================================================= */
 .global dp_ov_render
 .balign 4
dp_ov_render:
 mov a0,(4,sp)                       /* buf_uc */
 mov d0,(8,sp)                       /* state */
 cmp 100,d1
 bls 1f
 mov 100,d1
1:
 mov d1,(12,sp)                      /* pct 0..100 */

 /* 1. Clear full 256x36 pill to YUV_BG */
 mov (4,sp),a0
 mov YUV_BG,d0
 mov DP_OV_WORDS,d2
2:
 mov d0,(a0)
 inc4 a0
 add -1,d2
 bne 2b

 /* 2. Crisp 1px top/bottom + 2px left/right border */
 mov (4,sp),a0; mov 0x00000000,d0; mov 0x00010100,d1; mov YUV_BORDER,a1; call dp_ov_fill,[d2,d3,a2,a3],16
 mov (4,sp),a0; mov 0x00230000,d0; mov 0x00010100,d1; mov YUV_BORDER,a1; call dp_ov_fill,[d2,d3,a2,a3],16
 mov (4,sp),a0; mov 0x00000000,d0; mov 0x00240002,d1; mov YUV_BORDER,a1; call dp_ov_fill,[d2,d3,a2,a3],16
 mov (4,sp),a0; mov 0x000000fe,d0; mov 0x00240002,d1; mov YUV_BORDER,a1; call dp_ov_fill,[d2,d3,a2,a3],16

 /* 3. Draw dark progress bar track (x=14, y=23, w=228, h=8) */
 mov (4,sp),a0; mov 0x0017000e,d0; mov 0x000800e4,d1; mov YUV_TRACK,a1;  call dp_ov_fill,[d2,d3,a2,a3],16

 /* 4. Dispatch by state */
 mov (8,sp),d0
 cmp 1,d0; beq .Lor_warm
 cmp 2,d0; beq .Lor_rdy1
 cmp 3,d0; beq .Lor_dec1
 cmp 4,d0; beq .Lor_rdy2
 cmp 5,d0; beq .Lor_stitch
 cmp 6,d0; beq .Lor_done
 cmp 7,d0; beq .Lor_err
 bra .Lor_ret

.Lor_warm:
 mov (4,sp),a0; mov 14,d0; mov 5,d1; mov dp_str_warm,a1; call dp_ov_text,[d2,d3,a2,a3],40
 mov (12,sp),d0; call dp_fmt_pct,[],0
 mov (4,sp),a0; mov 134,d0; mov 5,d1; call dp_ov_text,[d2,d3,a2,a3],40
 mov YUV_AMBER,a1
 bra .Lor_bar

.Lor_rdy1:
 mov (4,sp),a0; mov 14,d0; mov 5,d1; mov dp_str_h1,a1; call dp_ov_text,[d2,d3,a2,a3],40
 /* Mini frame icons: [ ] [ ] at x=196..214 and x=222..240, y=5..18 */
 mov (4,sp),a0; mov 0x000500c4,d0; mov 0x000e0012,d1; mov YUV_BORDER,a1; call dp_ov_fill,[d2,d3,a2,a3],16
 mov (4,sp),a0; mov 0x000700c6,d0; mov 0x000a000e,d1; mov YUV_BG,a1;     call dp_ov_fill,[d2,d3,a2,a3],16
 mov (4,sp),a0; mov 0x000500de,d0; mov 0x000e0012,d1; mov YUV_BORDER,a1; call dp_ov_fill,[d2,d3,a2,a3],16
 mov (4,sp),a0; mov 0x000700e0,d0; mov 0x000a000e,d1; mov YUV_BG,a1;     call dp_ov_fill,[d2,d3,a2,a3],16
 /* Subtle half-neutral bar accent (left empty slot indicator) */
 mov (4,sp),a0; mov 0x0017000e,d0; mov 0x00080070,d1; mov YUV_BORDER,a1; call dp_ov_fill,[d2,d3,a2,a3],16
 bra .Lor_ret

.Lor_dec1:
 mov (4,sp),a0; mov 14,d0; mov 5,d1; mov dp_str_dec1,a1; call dp_ov_text,[d2,d3,a2,a3],40
 mov (12,sp),d0; call dp_fmt_pct,[],0
 mov (4,sp),a0; mov 134,d0; mov 5,d1; call dp_ov_text,[d2,d3,a2,a3],40
 mov YUV_CYAN,a1
 bra .Lor_bar

.Lor_rdy2:
 mov (4,sp),a0; mov 14,d0; mov 5,d1; mov dp_str_h2,a1; call dp_ov_text,[d2,d3,a2,a3],40
 /* Mini frame icons: [#] (filled emerald) [ ] (bright outline) */
 mov (4,sp),a0; mov 0x000500c4,d0; mov 0x000e0012,d1; mov YUV_EMERALD,a1; call dp_ov_fill,[d2,d3,a2,a3],16
 mov (4,sp),a0; mov 0x000500de,d0; mov 0x000e0012,d1; mov YUV_WHITE,a1;   call dp_ov_fill,[d2,d3,a2,a3],16
 mov (4,sp),a0; mov 0x000700e0,d0; mov 0x000a000e,d1; mov YUV_BG,a1;      call dp_ov_fill,[d2,d3,a2,a3],16
 /* Left half of bar filled emerald */
 mov (4,sp),a0; mov 0x0017000e,d0; mov 0x00080070,d1; mov YUV_EMERALD,a1; call dp_ov_fill,[d2,d3,a2,a3],16
 bra .Lor_ret

.Lor_stitch:
 mov (4,sp),a0; mov 14,d0; mov 5,d1; mov dp_str_st,a1; call dp_ov_text,[d2,d3,a2,a3],40
 mov (12,sp),d0; call dp_fmt_pct,[],0
 mov (4,sp),a0; mov 134,d0; mov 5,d1; call dp_ov_text,[d2,d3,a2,a3],40
 mov YUV_LIME,a1
 bra .Lor_bar

.Lor_done:
 mov (4,sp),a0; mov 14,d0; mov 5,d1; mov dp_str_done,a1; call dp_ov_text,[d2,d3,a2,a3],40
 mov 100,d0; mov d0,(12,sp)
 mov YUV_EMERALD,a1
 bra .Lor_bar

.Lor_err:
 mov (4,sp),a0; mov 14,d0; mov 5,d1; mov dp_str_err,a1; call dp_ov_text,[d2,d3,a2,a3],40
 mov 100,d0; mov d0,(12,sp)
 mov YUV_RED,a1

.Lor_bar:
 /* Fill width = (228 * pct / 100) & ~1 */
 mov (12,sp),d0
 mov 228,d1
 mulu d1,d0
 clr d1
 mov d1,mdr
 mov 100,d1
 divu d1,d0
 and -2,d0
 cmp 2,d0
 bcs .Lor_ret
 mov 0x00080000,d1
 or d0,d1                            /* (8 << 16) | fill_w */
 mov 0x0017000e,d0                   /* (23 << 16) | 14 */
 mov (4,sp),a0
 call dp_ov_fill,[d2,d3,a2,a3],16

.Lor_ret:
 ret [d2,d3,a2,a3],32

/* =========================================================================
 * dp_gray_render(d0 = state, d1 = pct): render matte-gray right-half panel
 * (320x426) with 2px white left-edge divider and centered 256x36 status card
 * inside DP_PREV_BUF_UC.
 * ========================================================================= */
 .global dp_gray_render
 .balign 4
dp_gray_render:
 mov d0,(4,sp)                       /* state */
 mov d1,(8,sp)                       /* pct */

 /* Paint full matte-gray canvas + 2px white left divider once per Shot 1 */
 mov (DP_GRAY_DRAWN_UC),d0
 cmp 0,d0
 bne .Lgr_card
 mov DP_PREV_BUF_UC,a0
 mov YUV_GRAY,d0
 mov DP_PREV_WORDS,d2
1:
 mov d0,(a0)
 inc4 a0
 add -1,d2
 bne 1b
 mov DP_PREV_BUF_UC,a0
 mov YUV_WHITE,d0
 mov DP_PREV_H,d2
2:
 mov d0,(a0)
 add DP_PREV_STRIDE,a0
 add -1,d2
 bne 2b
 mov 1,d0
 mov d0,(DP_GRAY_DRAWN_UC)

.Lgr_card:
 /* Render 256x36 status card into scratch pill buffer */
 mov (DP_OV_FLIP_UC),d0
 xor 1,d0
 mov d0,(DP_OV_FLIP_UC)
 cmp 0,d0
 beq 3f
 mov DP_OV_BUF1_UC,a0
 bra 4f
3:
 mov DP_OV_BUF0_UC,a0
4:
 mov a0,(12,sp)                      /* pill_buf_uc */
 mov (4,sp),d0
 mov (8,sp),d1
 call dp_ov_render,[d2,d3,a2,a3],32

 /* Blit 36 rows x 128 u32 words (512 B/row) centered at x=96, y=282 inside 448x600 */
 mov (12,sp),a1                      /* src */
 mov DP_PREV_BUF_UC,a2
 add 252864,a2                       /* 282 * 896 + 96 * 2 */
 mov 36,d3
5:
 mov 128,d2
6:
 mov (a1),d0
 mov d0,(a2)
 inc4 a1
 inc4 a2
 add -1,d2
 bne 6b
 add 384,a2                          /* 896 - 512 */
 add -1,d3
 bne 5b
 ret [d2,d3,a2,a3],32

/* =========================================================================
 * dp_ov_sync(d0 = state, d1 = pct): lazy update & publish to active VSC ch.
 *   state == 4 && DP_PREV_READY_UC == 1 -> DP_SPLIT_ON_UC = 2
 *       (Left = frozen Shot 1 IMG2, Right = live IMG1)
 *   all other active states (1,2,3,4fb,5,6,7) -> DP_SPLIT_ON_UC = 1
 *       (Left = live IMG1, Right = matte gray + centered card IMG2)
 * Releases overlay automatically if hidden, non-LV GUI, movie mode, or ch=0.
 * ========================================================================= */
 .global dp_ov_sync
 .balign 4
dp_ov_sync:
 mov d0,(4,sp)                       /* state */
 mov d1,(8,sp)                       /* pct */
 cmp 0,d0
 beq .Los_rel
 movbu (CR_A1),d0
 cmp DP_ASPECT_VAL,d0
 bne .Los_rel
 mov (GUI_STATE),d0
 cmp 0x0108,d0
 bne .Los_rel
 mov (CR_M44),d0
 cmp 1,d0
 beq .Los_rel
 call dp_active_ch,[],0
 cmp 0,d0
 beq .Los_rel
 mov d0,(12,sp)                      /* ch */
 cmp 1,d0
 beq 10f
 mov (TH_PERMIT),d0                  /* TFT (ch=2) requires bit 0 */
 and 1,d0
 beq .Los_rel
 bra 11f
10:
 mov (TH_PERMIT),d0                  /* EVF (ch=1) requires bit 1 */
 and 2,d0
 beq .Los_rel
11:

 /* Check full-screen stitched auto-review mode (DONE + prev + user RecView != 0) */
 mov (4,sp),d0
 cmp 6,d0
 bne .Los_chk_shot2
 mov (DP_DONE_PREV_UC),d0
 cmp 1,d0
 bne .Los_chk_shot2
 mov (DP_RECVIEW_CFG_UC),d0
 cmp 0,d0
 beq .Los_chk_shot2

 mov 1,d0
 mov d0,(DP_SPLIT_ON_UC)
 mov (12,sp),d0
 call dp_ov_is_ours,[],0
 cmp 1,d0
 bne .Los_draw_rev
 mov (12,sp),d0
 mov (DP_OV_CH_UC),d1
 cmp d1,d0
 bne .Los_draw_rev
 mov (DP_OV_LAST_ST_UC),d0
 cmp 6,d0
 bne .Los_draw_rev
 mov (DP_OV_LAST_PCT_UC),d0
 cmp 201,d0
 bne .Los_draw_rev
 mov (12,sp),d0
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a0
 mov (0x394,a0),d0
 mov (DP_OV_SADR2_UC),d1
 cmp d1,d0
 beq .Los_ret

.Los_draw_rev:
 mov (12,sp),d0
 call dp_review_publish,[d2,d3,a2,a3],48
 cmp 1,d0
 bne .Los_ret
 mov 6,d0
 mov d0,(DP_OV_LAST_ST_UC)
 mov 201,d0                          /* sentinel for full-screen stitched review */
 mov d0,(DP_OV_LAST_PCT_UC)
 bra .Los_ret

.Los_chk_shot2:
 /* Check Shot 2 split-screen mode (state == 4 && preview ready) */
 mov (4,sp),d0
 cmp 4,d0
 bne .Los_gray_mode
 mov (DP_PREV_READY_UC),d0
 cmp 1,d0
 bne .Los_gray_mode

 mov 2,d0
 mov d0,(DP_SPLIT_ON_UC)
 mov (12,sp),d0
 call dp_ov_is_ours,[],0
 cmp 1,d0
 bne .Los_draw_split
 mov (12,sp),d0
 mov (DP_OV_CH_UC),d1
 cmp d1,d0
 bne .Los_draw_split
 mov (DP_OV_LAST_ST_UC),d0
 cmp 4,d0
 bne .Los_draw_split
 mov (DP_OV_LAST_PCT_UC),d0
 cmp 200,d0
 bne .Los_draw_split
 /* Confirm hardware DMASADR actually points at DP_OV_SADR2_UC */
 mov (12,sp),d0
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a0
 mov (0x394,a0),d0
 mov (DP_OV_SADR2_UC),d1
 cmp d1,d0
 beq .Los_ret

.Los_draw_split:
 mov (12,sp),d0
 clr d1                              /* right_side = 0 (Shot 1 preview on LEFT) */
 call dp_split_publish,[d2,d3,a2,a3],56
 cmp 1,d0
 bne .Los_ret
 mov 4,d0
 mov d0,(DP_OV_LAST_ST_UC)
 mov 200,d0                          /* sentinel for Shot 2 left-half preview */
 mov d0,(DP_OV_LAST_PCT_UC)
 bra .Los_ret

.Los_gray_mode:
 mov 1,d0
 mov d0,(DP_SPLIT_ON_UC)
 mov (DP_GRAY_DRAWN_UC),d0
 cmp 1,d0
 bne .Los_draw_gray
 mov (12,sp),d0
 call dp_ov_is_ours,[],0
 cmp 1,d0
 bne .Los_draw_gray
 mov (12,sp),d0
 mov (DP_OV_CH_UC),d1
 cmp d1,d0
 bne .Los_draw_gray
 mov (4,sp),d0
 mov (DP_OV_LAST_ST_UC),d1
 cmp d1,d0
 bne .Los_draw_gray
 mov (8,sp),d0
 mov (DP_OV_LAST_PCT_UC),d1
 cmp d1,d0
 bne .Los_draw_gray
 /* Confirm hardware DMASADR actually points at DP_OV_SADR2_UC */
 mov (12,sp),d0
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a0
 mov (0x394,a0),d0
 mov (DP_OV_SADR2_UC),d1
 cmp d1,d0
 beq .Los_ret

.Los_draw_gray:
 mov (DP_OV_LAST_PCT_UC),d0
 cmp 200,d0
 beq .Ldg_rel
 cmp 201,d0
 bne .Ldg_render
.Ldg_rel:
 call dp_ov_release,[d2,d3,a2,a3],24
.Ldg_render:
 mov (4,sp),d0
 mov (8,sp),d1
 call dp_gray_render,[d2,d3,a2,a3],32
 mov (12,sp),d0
 mov 1,d1                            /* right_side = 1 (matte gray on RIGHT) */
 call dp_split_publish,[d2,d3,a2,a3],56
 cmp 1,d0
 bne .Los_ret
 mov (4,sp),d0
 mov d0,(DP_OV_LAST_ST_UC)
 mov (8,sp),d0
 mov d0,(DP_OV_LAST_PCT_UC)
 bra .Los_ret

.Los_rel:
 mov (DP_DONE_PREV_UC),d0
 cmp 0,d0
 beq 1f
 clr d0
 mov d0,(DP_DONE_PREV_UC)
 mov d0,(DP_DONE_TICKS_UC)
 mov d0,(DP_GRAY_DRAWN_UC)
1:
 clr d0
 mov d0,(DP_SPLIT_ON_UC)
 call dp_ov_release,[d2,d3,a2,a3],24
.Los_ret:
 ret [d2,d3,a2,a3],32

/* =========================================================================
 * dp_split_badge: stamp compact "2/2" dark badge at bottom-left of 448x600
 * DP_PREV_BUF_UC (x=12..59, y=568..587, stride=896 B).
 * ========================================================================= */
 .global dp_split_badge
 .balign 4
dp_split_badge:
 /* Fill outer border (12,568,48x20) with YUV_BORDER, inner (14,569,44x18) with YUV_BG */
 mov DP_PREV_BUF_UC,a0
 mov 568,d0
 mov DP_PREV_STRIDE,d1
 mulu d1,d0
 add d0,a0
 add 24,a0                           /* x=12 -> 24 B */
 mov YUV_BORDER,d0
 mov 20,d3
1:
 mov a0,a2
 mov 24,d2                           /* 48 px = 24 words */
2:
 mov d0,(a2); inc4 a2; add -1,d2; bne 2b
 add DP_PREV_STRIDE,a0
 add -1,d3
 bne 1b

 mov DP_PREV_BUF_UC,a0
 mov 569,d0
 mov DP_PREV_STRIDE,d1
 mulu d1,d0
 add d0,a0
 add 28,a0                           /* x=14 -> 28 B */
 mov YUV_BG,d0
 mov 18,d3
3:
 mov a0,a2
 mov 22,d2                           /* 44 px = 22 words */
4:
 mov d0,(a2); inc4 a2; add -1,d2; bne 4b
 add DP_PREV_STRIDE,a0
 add -1,d3
 bne 3b

 /* Stamp 3 glyphs: '2' (29), '/' (37), '2' (29) at x=18/30/42, y=571 (2x2 scaled) */
 mov dp_badge_chars,a1
 clr d3
5:
 mov d3,(4,sp)
 movbu (d3,a1),d0
 mov 7,d1
 mulu d1,d0
 mov dp_font5x7,a2
 add d0,a2
 mov DP_PREV_BUF_UC,a0
 mov 571,d0
 mov DP_PREV_STRIDE,d1
 mulu d1,d0
 add d0,a0
 mov 12,d0
 mulu d3,d0
 add 18,d0
 asl 1,d0                            /* (18 + 12*i) * 2 B */
 add d0,a0
 mov YUV_WHITE,d2
 mov 7,d1
 mov d1,(8,sp)
6:
 movbu (a2),d0
 inc a2
 mov a0,a3
 add DP_PREV_STRIDE,a3
 btst 16,d0; beq 60f; mov d2,(0,a0);  mov d2,(0,a3)
60:
 btst 8,d0;  beq 61f; mov d2,(4,a0);  mov d2,(4,a3)
61:
 btst 4,d0;  beq 62f; mov d2,(8,a0);  mov d2,(8,a3)
62:
 btst 2,d0;  beq 63f; mov d2,(12,a0); mov d2,(12,a3)
63:
 btst 1,d0;  beq 64f; mov d2,(16,a0); mov d2,(16,a3)
64:
 add DP_PREV_STRIDE * 2,a0
 mov (8,sp),d0
 add -1,d0
 mov d0,(8,sp)
 bne 6b
 mov (4,sp),d3
 inc d3
 cmp 3,d3
 bcs 5b
 ret [d2,d3,a2,a3],32

dp_badge_chars: .byte 29, 37, 29
 .balign 4

/* =========================================================================
 * dp_split_publish(d0 = ch, d1 = right_side): display 320x426 panel on IMG2.
 *   right_side == 0: left half (Shot 1 frozen preview in Shot 2 mode)
 *   right_side == 1: right half (matte gray + card in Shot 1 / stitch mode)
 * Atomically updates IMG1AREA1 inside ov_hold if IMG1 is already half-width.
 * Returns d0 = 1 ok, 0 skipped/busy.
 * ========================================================================= */
 .global dp_split_publish
 .balign 4
dp_split_publish:
 mov d0,(4,sp)                       /* ch */
 mov d1,(32,sp)                      /* right_side (0=left, 1=right) */
 clr d0
 call LOCK,[d2],8
 mov d0,(12,sp)                      /* saved irq mask */

 mov (4,sp),d0
 cmp 1,d0
 beq 1f
 cmp 2,d0
 bne .Lspub_fail
1:
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a3                           /* VSC channel base */
 mov (0x060,a3),d1
 cmp 0,d1
 beq .Lspub_fail                     /* stopped panel */
 and 0x10,d1
 beq 2f
 mov (0x394,a3),d1
 mov (DP_OV_SADR0_UC),d2
 cmp d2,d1
 beq 2f
 mov (DP_OV_SADR1_UC),d2
 cmp d2,d1
 beq 2f
 mov (DP_OV_SADR2_UC),d2
 cmp d2,d1
 bne .Lspub_fail                    /* stock owns IMG2 */
2:
 mov DP_OV_BUF0_UC,d0
 lsr 4,d0
 mov d0,(DP_OV_SADR0_UC)
 mov DP_OV_BUF1_UC,d0
 lsr 4,d0
 mov d0,(DP_OV_SADR1_UC)
 mov DP_PREV_BUF_UC,d0
 lsr 4,d0
 mov d0,(DP_OV_SADR2_UC)

 mov (DP_OV_ON_UC),d0
 cmp 0,d0
 beq 3f
 mov (DP_OV_CH_UC),d0
 mov (4,sp),d1
 cmp d1,d0
 beq 4f
 call dp_ov_restore_locked,[d2,d3,a2,a3],24
 mov (4,sp),d0
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a3
3:
 mov dp_ov_reg_offs,a2
 mov DP_OV_SAVED_UC,a1
 mov 13,d3
31:
 mov (a2),d1
 mov a3,a0
 add d1,a0
 mov (a0),d2
 mov d2,(a1)
 inc4 a2
 inc4 a1
 add -1,d3
 bne 31b
 mov (0x3d8,a3),d1
 and 0x7f00,d1
 mov d1,(DP_OV_SAV_SPOS_UC)
 mov (0x440,a3),d1
 mov d1,(DP_OV_SAV_A3_UC)

4:
 mov (0x420,a3),d2
 lsr 16,d2                           /* raw hstart */
 mov d2,(36,sp)
 mov (0x424,a3),d3
 lsr 16,d3                           /* vstart */

 mov (4,sp),d0
 cmp 1,d0
 beq 41f
 /* TFT (ch=2, 900x600): exact 1:1 unscaled 448x600 @ (0,0) or (452,0) */
 mov (32,sp),d0
 cmp 0,d0
 beq 40f
 add 452,d2
40:
 asl 16,d2
 or 448,d2
 mov d2,(16,sp)                      /* AREA1 */
 asl 16,d3
 or 600,d3
 mov d3,(20,sp)                      /* AREA2 */
 mov 4096,d0
 mov d0,(24,sp)                      /* RSZ2 = 1:1 bypass */
 mov 4096,d0
 mov d0,(28,sp)                      /* RSZ4 = 1:1 bypass */
 bra 44f
41:
 /* EVF (ch=1, 1600x1200): 448x600 -> 798x1066 @ (0,66) or (802,66) */
 mov (32,sp),d0
 cmp 0,d0
 beq 410f
 add 802,d2
410:
 asl 16,d2
 or 798,d2
 mov d2,(16,sp)                      /* AREA1 */
 mov 2297,d0
 mov d0,(24,sp)                      /* RSZ2 */
 mov (0x720,a3),d0
 btst 0x01000000,d0
 bne 42f
 /* Two-field EVF */
 add 33,d3
 mov d3,(8,sp)                       /* AREA3 */
 asl 16,d3
 or 533,d3
 mov d3,(20,sp)                      /* AREA2 */
 mov 2296,d0
 mov d0,(28,sp)                      /* RSZ4 */
 bra 44f
42:
 add 66,d3
 asl 16,d3
 or 1066,d3
 mov d3,(20,sp)                      /* AREA2 */
 mov 2300,d0
 mov d0,(28,sp)                      /* RSZ4 */

44:
 mov (4,sp),d0
 clr d1
 call ov_hold,[d2,d3],8

 mov (4,sp),d0
 cmp 1,d0
 bne 45f
 mov (0x720,a3),d0
 btst 0x01000000,d0
 bne 45f
 mov (8,sp),d0
 mov d0,(0x440,a3)                   /* two-field EVF IMG2AREA3 */
45:
 mov DP_PREV_BUF_UC,d0
 lsr 4,d0
 mov d0,(0x394,a3)                   /* IMG2DMASADR */
 mov DP_PREV_DMALD,d0
 mov d0,(0x3ac,a3)                   /* IMG2DMALD = 56 */
 mov DP_PREV_DMABN,d0
 mov d0,(0x3c4,a3)                   /* IMG2DMABN = 56 */
 clr d0
 mov d0,(0x404,a3)                   /* IMG2FMT = 0 (YC422) */
 mov (16,sp),d0
 mov d0,(0x438,a3)                   /* IMG2AREA1 */
 mov (20,sp),d0
 mov d0,(0x43c,a3)                   /* IMG2AREA2 */
 mov (4,sp),d0
 cmp 1,d0
 bne 451f
 mov 0x11,d0                         /* EVF: H+V scale */
 bra 452f
451:
 clr d0                              /* TFT: 1:1 unscaled bypass */
452:
 mov d0,(0x504,a3)                   /* IMG2RSZ1 */
 mov (24,sp),d0
 mov d0,(0x508,a3)                   /* IMG2RSZ2 */
 clr d0
 mov d0,(0x50c,a3)                   /* IMG2RSZ3 = 0 */
 mov (28,sp),d0
 mov d0,(0x510,a3)                   /* IMG2RSZ4 */
 clr d0
 mov d0,(0x514,a3)                   /* IMG2RSZ5 = 0 */
 mov d0,(0x518,a3)                   /* IMG2RSZ6 = 0 */
 mov 0x100,d0
 mov d0,(0x624,a3)                   /* IMG2PLANC = 0x100 */
 mov (0x3d8,a3),d0
 and 0xffff80ff,d0
 mov d0,(0x3d8,a3)                   /* IMG2 SPOS = 0 */
 mov (0x060,a3),d0
 or 0x10,d0
 mov d0,(0x060,a3)                   /* enable IMG2 bit 4 */

 /* Atomically swap IMG1AREA1 (0x42c) if IMG1 is already half-width */
 mov (0x42c,a3),d0
 mov d0,d1
 exthu d1
 mov (4,sp),d0
 cmp 1,d0
 beq 46f
 cmp 450,d1
 bne 48f
 mov (36,sp),d2
 mov (32,sp),d0
 cmp 0,d0
 bne 47f
 add 450,d2
 bra 47f
46:
 cmp 800,d1
 bne 48f
 mov (36,sp),d2
 mov (32,sp),d0
 cmp 0,d0
 bne 47f
 add 800,d2
47:
 asl 16,d2
 or d1,d2
 mov d2,(0x42c,a3)
48:
 mov (4,sp),d0
 mov 1,d1
 call ov_hold,[d2,d3],8

 mov (4,sp),d0
 mov d0,(DP_OV_CH_UC)
 mov 1,d0
 mov d0,(DP_OV_ON_UC)
 mov (12,sp),d0
 call UNLOCK,[d2],8
 mov 1,d0
 ret [d2,d3,a2,a3],56

.Lspub_fail:
 mov (12,sp),d0
 call UNLOCK,[d2],8
 clr d0
 ret [d2,d3,a2,a3],56

/* =========================================================================
 * dp_review_publish(d0 = ch): display 448x300 stitched diptych full-screen
 * on IMG2 (TFT 900x600 @ 0,0; EVF 1600x1066 @ 0,66).
 * Returns d0 = 1 ok, 0 skipped/busy.
 * ========================================================================= */
 .global dp_review_publish
 .balign 4
dp_review_publish:
 mov d0,(4,sp)                       /* ch */
 clr d0
 call LOCK,[d2],8
 mov d0,(12,sp)                      /* saved irq mask */

 mov (4,sp),d0
 cmp 1,d0
 beq 1f
 cmp 2,d0
 bne .Lrp_fail
1:
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a3                           /* VSC channel base */
 mov (0x060,a3),d1
 cmp 0,d1
 beq .Lrp_fail                       /* stopped panel */
 and 0x10,d1
 beq 2f
 mov (0x394,a3),d1
 mov (DP_OV_SADR0_UC),d2
 cmp d2,d1
 beq 2f
 mov (DP_OV_SADR1_UC),d2
 cmp d2,d1
 beq 2f
 mov (DP_OV_SADR2_UC),d2
 cmp d2,d1
 bne .Lrp_fail                       /* stock owns IMG2 */
2:
 mov DP_OV_BUF0_UC,d0
 lsr 4,d0
 mov d0,(DP_OV_SADR0_UC)
 mov DP_OV_BUF1_UC,d0
 lsr 4,d0
 mov d0,(DP_OV_SADR1_UC)
 mov DP_PREV_BUF_UC,d0
 lsr 4,d0
 mov d0,(DP_OV_SADR2_UC)

 mov (DP_OV_ON_UC),d0
 cmp 0,d0
 beq 3f
 mov (DP_OV_CH_UC),d0
 mov (4,sp),d1
 cmp d1,d0
 beq 4f
 call dp_ov_restore_locked,[d2,d3,a2,a3],24
 mov (4,sp),d0
 asl 15,d0
 add 0x9bb80000,d0
 mov d0,a3
3:
 mov dp_ov_reg_offs,a2
 mov DP_OV_SAVED_UC,a1
 mov 13,d3
31:
 mov (a2),d1
 mov a3,a0
 add d1,a0
 mov (a0),d2
 mov d2,(a1)
 inc4 a2
 inc4 a1
 add -1,d3
 bne 31b
 mov (0x3d8,a3),d1
 and 0x7f00,d1
 mov d1,(DP_OV_SAV_SPOS_UC)
 mov (0x440,a3),d1
 mov d1,(DP_OV_SAV_A3_UC)

4:
 mov (0x420,a3),d2
 lsr 16,d2                           /* hstart */
 mov (0x424,a3),d3
 lsr 16,d3                           /* vstart */

 mov (4,sp),d0
 cmp 1,d0
 beq 41f
 /* TFT (ch=2, 900x600): 768x512 -> full-screen 900x600 @ (0,0) */
 asl 16,d2
 or 900,d2
 mov d2,(16,sp)                      /* AREA1 */
 asl 16,d3
 or 600,d3
 mov d3,(20,sp)                      /* AREA2 */
 mov 3494,d0
 mov d0,(24,sp)                      /* RSZ2 */
 mov 3488,d0
 mov d0,(28,sp)                      /* RSZ4 */
 bra 44f
41:
 /* EVF (ch=1, 1600x1200): 768x512 -> 3:2 letterboxed 1600x1066 @ (0,66) */
 asl 16,d2
 or 1600,d2
 mov d2,(16,sp)                      /* AREA1 */
 mov 1964,d0
 mov d0,(24,sp)                      /* RSZ2 */
 mov (0x720,a3),d0
 btst 0x01000000,d0
 bne 42f
 /* Two-field EVF */
 add 33,d3
 mov d3,(8,sp)                       /* AREA3 */
 asl 16,d3
 or 533,d3
 mov d3,(20,sp)                      /* AREA2 */
 mov 1956,d0
 mov d0,(28,sp)                      /* RSZ4 */
 bra 44f
42:
 add 66,d3
 asl 16,d3
 or 1066,d3
 mov d3,(20,sp)                      /* AREA2 */
 mov 1960,d0
 mov d0,(28,sp)                      /* RSZ4 */

44:
 mov (4,sp),d0
 clr d1
 call ov_hold,[d2,d3],8

 mov (4,sp),d0
 cmp 1,d0
 bne 45f
 mov (0x720,a3),d0
 btst 0x01000000,d0
 bne 45f
 mov (8,sp),d0
 mov d0,(0x440,a3)                   /* two-field EVF IMG2AREA3 */
45:
 mov DP_PREV_BUF_UC,d0
 lsr 4,d0
 mov d0,(0x394,a3)                   /* IMG2DMASADR */
 mov DP_REV_DMALD,d0
 mov d0,(0x3ac,a3)                   /* IMG2DMALD = 96 */
 mov DP_REV_DMABN,d0
 mov d0,(0x3c4,a3)                   /* IMG2DMABN = 96 */
 clr d0
 mov d0,(0x404,a3)                   /* IMG2FMT = 0 (YC422) */
 mov (16,sp),d0
 mov d0,(0x438,a3)                   /* IMG2AREA1 */
 mov (20,sp),d0
 mov d0,(0x43c,a3)                   /* IMG2AREA2 */
 mov 0x11,d0
 mov d0,(0x504,a3)                   /* IMG2RSZ1 = H+V scale */
 mov (24,sp),d0
 mov d0,(0x508,a3)                   /* IMG2RSZ2 */
 clr d0
 mov d0,(0x50c,a3)                   /* IMG2RSZ3 = 0 */
 mov (28,sp),d0
 mov d0,(0x510,a3)                   /* IMG2RSZ4 */
 clr d0
 mov d0,(0x514,a3)                   /* IMG2RSZ5 = 0 */
 mov d0,(0x518,a3)                   /* IMG2RSZ6 = 0 */
 mov 0x100,d0
 mov d0,(0x624,a3)                   /* IMG2PLANC = 0x100 */
 mov (0x3d8,a3),d0
 and 0xffff80ff,d0
 mov d0,(0x3d8,a3)                   /* IMG2 SPOS = 0 */
 mov (0x060,a3),d0
 or 0x10,d0
 mov d0,(0x060,a3)                   /* enable IMG2 bit 4 */

 mov (4,sp),d0
 mov 1,d1
 call ov_hold,[d2,d3],8

 mov (4,sp),d0
 mov d0,(DP_OV_CH_UC)
 mov 1,d0
 mov d0,(DP_OV_ON_UC)
 mov (12,sp),d0
 call UNLOCK,[d2],8
 mov 1,d0
 ret [d2,d3,a2,a3],48

.Lrp_fail:
 mov (12,sp),d0
 call UNLOCK,[d2],8
 clr d0
 ret [d2,d3,a2,a3],48

/* =========================================================================
 * dp_th_split: entered from dp_th_tramp inside 0x601e9d88's frame [d2,d3,a2,a3],76.
 * Copies 224 B TH request onto stack, crops optical-center 3:4, and places
 * Live View on:
 *   mode 1 (Shot 1 / stitch): LEFT half  (TFT 450x600 @ 0,0;   EVF 800x1066 @ 0,66)
 *   mode 2 (Shot 2):          RIGHT half (TFT 450x600 @ 450,0; EVF 800x1066 @ 800,66)
 * ========================================================================= */
 .global dp_th_split
 .balign 4
dp_th_split:
 mov (GUI_STATE),d0
 cmp 0x0108,d0
 bne .Lts_orig
 mov (CR_M44),d0
 cmp 1,d0
 beq .Lts_orig
 /* Race-free LV entry: when DP_SPLIT_ON_UC == 0, require DP_DAT_OK_UC == 1 */
 mov (DP_SPLIT_ON_UC),d0
 cmp 0,d0
 bne 10f
 mov (DP_DAT_OK_UC),d0
 cmp 1,d0
 bne .Lts_orig
10:
 mov (16,a0),d0                      /* resize == 0 */
 cmp 0,d0
 bne .Lts_orig
 mov (12,a0),d0                      /* layer_format == 1 (YC422 LV) */
 cmp 1,d0
 bne .Lts_orig
 mov (0,a0),d0                       /* device_type: 1=TFT, 2=EVF */
 cmp 1,d0
 beq 1f
 cmp 2,d0
 bne .Lts_orig
1:
 mov (0,a0),d1
 mov (TH_PERMIT),d0
 and d1,d0
 beq .Lts_orig
 movhu (48,a0),d0                    /* from_target.hw */
 cmp 160,d0
 bcs .Lts_orig
 movhu (50,a0),d0                    /* from_target.vw */
 cmp 120,d0
 bcs .Lts_orig
 movhu (52,a0),d0                    /* to_target.hw */
 cmp 320,d0
 bcs .Lts_orig
 movhu (54,a0),d0                    /* to_target.vw */
 cmp 240,d0
 bcs .Lts_orig

 /* Clone 224 B request to stack-local buffer (sp+4..sp+227) */
 add -228,sp
 mov sp,a1
 inc4 a1
 mov 56,d1
2:
 mov (a0),d0
 mov d0,(a1)
 inc4 a0
 inc4 a1
 add -1,d1
 bne 2b

 /* Exact optical-center 3:4 crop: crop_w = ((sh * 3) >> 2) & ~1 */
 movhu (44,sp),d2                    /* fx = from_coordinate.x */
 movhu (52,sp),d3                    /* sw = from_target.hw */
 movhu (54,sp),d0                    /* sh = from_target.vw */
 mov d0,d1
 add d1,d0
 add d1,d0                           /* sh * 3 */
 lsr 2,d0
 and -2,d0                           /* crop_w */
 cmp 64,d0
 bcs 3f
 cmp d3,d0
 bcc 3f
 mov d3,d1
 sub d0,d1
 lsr 1,d1
 add d2,d1
 and -2,d1                           /* crop_x = (fx + (sw - crop_w)/2) & ~1 */
 movhu d1,(44,sp)                    /* from_coordinate.x */
 movhu d0,(52,sp)                    /* from_target.hw */
3:
 /* Compute effective split mode: d1 = 1 (left live) or 2 (right live) */
 mov (DP_SPLIT_ON_UC),d1
 cmp 0,d1
 bne 32f
 mov (DP_HAVE_LEFT_UC),d0
 cmp 1,d0
 bne 31f
 mov (DP_PREV_READY_UC),d0
 cmp 1,d0
 bne 31f
 mov 2,d1
 bra 32f
31:
 mov 1,d1
32:
 mov (4,sp),d0                       /* device_type */
 cmp 2,d0
 beq 4f
 /* TFT 900x600: to_target={450,600}, to_coordinate={x,0} */
 mov 450,d0; movhu d0,(56,sp)
 mov 600,d0; movhu d0,(58,sp)
 clr d0
 cmp 2,d1
 bne 33f
 mov 450,d0
33:
 movhu d0,(60,sp)
 clr d0;     movhu d0,(62,sp)
 bra 5f
4:
 /* EVF 1600x1200: to_target={800,1066}, to_coordinate={x,66} */
 mov 800,d0;  movhu d0,(56,sp)
 mov 1066,d0; movhu d0,(58,sp)
 clr d0
 cmp 2,d1
 bne 43f
 mov 800,d0
43:
 movhu d0,(60,sp)
 mov 66,d0;   movhu d0,(62,sp)
5:
 mov sp,a0
 inc4 a0
 call dp_th_orig,[d2,d3,a2,a3],76
 add 228,sp
 ret [d2,d3,a2,a3],76

.Lts_orig:
 jmp dp_th_orig

/* =========================================================================
 * Tables, Font (5x7 row-major, 7 bytes/glyph), Strings & Double Buffers
 * ========================================================================= */
 .balign 4
dp_ov_reg_offs:
 .long 0x394,0x3ac,0x3c4,0x404,0x438,0x43c
 .long 0x504,0x508,0x50c,0x510,0x514,0x518,0x624

dp_ov_vars:
dp_ov_flip:     .long 0
dp_ov_last_st:  .long 0
dp_ov_last_pct: .long -1
dp_ov_sav_spos: .long 0
dp_ov_sav_a3:   .long 0
 .global dp_gray_drawn
dp_gray_drawn:  .long 0
dp_ov_saved:    .space 52

 .set DP_OV_FLIP_UC,     dp_ov_flip+0x40000000
 .set DP_OV_LAST_ST_UC,  dp_ov_last_st+0x40000000
 .set DP_OV_LAST_PCT_UC, dp_ov_last_pct+0x40000000
 .set DP_OV_SAV_SPOS_UC, dp_ov_sav_spos+0x40000000
 .set DP_OV_SAV_A3_UC,   dp_ov_sav_a3+0x40000000
 .set DP_GRAY_DRAWN_UC,  dp_gray_drawn+0x40000000
 .set DP_OV_SAVED_UC,    dp_ov_saved+0x40000000

dp_ov_pct_str:  .space 8
dp_ov_pct100:   .asciz "100%"
dp_str_warm:    .asciz "WARM A53 "
dp_str_h1:      .asciz "HALF 1/2"
dp_str_dec1:    .asciz "1/2 DEC  "
dp_str_h2:      .asciz "HALF 2/2"
dp_str_st:      .asciz "STITCH   "
dp_str_done:    .asciz "DONE     100%"
dp_str_err:     .asciz "ERR FAIL"

/* Compact 5x7 font: 0=space, 1..26=A..Z, 27..36=0..9, 37='/', 38='.', 39='%', 40='-' */
dp_font5x7:
 .byte 0x00,0x00,0x00,0x00,0x00,0x00,0x00 /* 0  ' ' */
 .byte 0x0e,0x11,0x11,0x1f,0x11,0x11,0x11 /* 1  'A' */
 .byte 0x1e,0x11,0x11,0x1e,0x11,0x11,0x1e /* 2  'B' */
 .byte 0x0e,0x11,0x10,0x10,0x10,0x11,0x0e /* 3  'C' */
 .byte 0x1c,0x12,0x11,0x11,0x11,0x12,0x1c /* 4  'D' */
 .byte 0x1f,0x10,0x10,0x1e,0x10,0x10,0x1f /* 5  'E' */
 .byte 0x1f,0x10,0x10,0x1e,0x10,0x10,0x10 /* 6  'F' */
 .byte 0x0e,0x11,0x10,0x17,0x11,0x11,0x0f /* 7  'G' */
 .byte 0x11,0x11,0x11,0x1f,0x11,0x11,0x11 /* 8  'H' */
 .byte 0x0e,0x04,0x04,0x04,0x04,0x04,0x0e /* 9  'I' */
 .byte 0x07,0x02,0x02,0x02,0x12,0x12,0x0c /* 10 'J' */
 .byte 0x11,0x12,0x14,0x18,0x14,0x12,0x11 /* 11 'K' */
 .byte 0x10,0x10,0x10,0x10,0x10,0x10,0x1f /* 12 'L' */
 .byte 0x11,0x1b,0x15,0x15,0x11,0x11,0x11 /* 13 'M' */
 .byte 0x11,0x11,0x19,0x15,0x13,0x11,0x11 /* 14 'N' */
 .byte 0x0e,0x11,0x11,0x11,0x11,0x11,0x0e /* 15 'O' */
 .byte 0x1e,0x11,0x11,0x1e,0x10,0x10,0x10 /* 16 'P' */
 .byte 0x0e,0x11,0x11,0x11,0x15,0x12,0x0d /* 17 'Q' */
 .byte 0x1e,0x11,0x11,0x1e,0x14,0x12,0x11 /* 18 'R' */
 .byte 0x0f,0x10,0x10,0x0e,0x01,0x01,0x1e /* 19 'S' */
 .byte 0x1f,0x04,0x04,0x04,0x04,0x04,0x04 /* 20 'T' */
 .byte 0x11,0x11,0x11,0x11,0x11,0x11,0x0e /* 21 'U' */
 .byte 0x11,0x11,0x11,0x11,0x11,0x0a,0x04 /* 22 'V' */
 .byte 0x11,0x11,0x11,0x15,0x15,0x1b,0x11 /* 23 'W' */
 .byte 0x11,0x11,0x0a,0x04,0x0a,0x11,0x11 /* 24 'X' */
 .byte 0x11,0x11,0x0a,0x04,0x04,0x04,0x04 /* 25 'Y' */
 .byte 0x1f,0x01,0x02,0x04,0x08,0x10,0x1f /* 26 'Z' */
 .byte 0x0e,0x11,0x13,0x15,0x19,0x11,0x0e /* 27 '0' */
 .byte 0x04,0x0c,0x04,0x04,0x04,0x04,0x0e /* 28 '1' */
 .byte 0x0e,0x11,0x01,0x06,0x08,0x10,0x1f /* 29 '2' */
 .byte 0x1e,0x01,0x01,0x0e,0x01,0x01,0x1e /* 30 '3' */
 .byte 0x02,0x06,0x0a,0x12,0x1f,0x02,0x02 /* 31 '4' */
 .byte 0x1f,0x10,0x10,0x1e,0x01,0x01,0x1e /* 32 '5' */
 .byte 0x06,0x08,0x10,0x1e,0x11,0x11,0x0e /* 33 '6' */
 .byte 0x1f,0x01,0x02,0x04,0x08,0x08,0x08 /* 34 '7' */
 .byte 0x0e,0x11,0x11,0x0e,0x11,0x11,0x0e /* 35 '8' */
 .byte 0x0e,0x11,0x11,0x0f,0x01,0x02,0x0c /* 36 '9' */
 .byte 0x01,0x02,0x02,0x04,0x08,0x08,0x10 /* 37 '/' */
 .byte 0x00,0x00,0x00,0x00,0x00,0x0c,0x0c /* 38 '.' */
 .byte 0x19,0x19,0x02,0x04,0x08,0x13,0x13 /* 39 '%' */
 .byte 0x00,0x00,0x00,0x1f,0x00,0x00,0x00 /* 40 '-' */

 .balign 128
 .global dp_ov_buf0
dp_ov_buf0:     .space 18432
 .balign 128
 .global dp_ov_buf1
dp_ov_buf1:     .space 18432
 .balign 128
 .global dp_prev_buf
dp_prev_buf:    .space 786432
 .set DP_OV_BUF0_UC,  dp_ov_buf0+0x40000000
 .set DP_OV_BUF1_UC,  dp_ov_buf1+0x40000000
 .set DP_PREV_BUF_UC, dp_prev_buf+0x40000000
 .balign 4
