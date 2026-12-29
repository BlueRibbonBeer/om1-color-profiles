/* OM-1 II ported (E14P) Section 6 Extension (.dp_ext @ 0x60f42000)
 * Background PlayDB watcher -> 64-bit DMA -> Cortex-A53 full-res 5184x3456 stitch -> DCF PlayDB save
 *
 * Verified E14P ABI differences from E143:
 *   - s2_pool_free uses ret [d2,d3,a2,a3],36  (E143 is 32!)
 *   - s2_dma_copy is 64-bit: (4,sp)=src_lo, (8,sp)=src_hi(0), a0=dst_lo, a1=dst_hi(0), d0=len; [d2,a2],64
 *   - OS_FOPEN / OS_FREAD / fwrite / OS_FCLOSE are ASCII wrappers at 0x608d01c9..0x608d035e
 *   - DCF PlayDB functions are at E143 + 0x19dd1 (exact same struct layouts!)
 */

.section .dp_ext,"ax"
 .set DP_ASPECT_VAL,   8
 .set DP_POOL_SZ,      0x03000000      /* 48 MiB */
 .set DP_L_OFF,        0x00000000
 .set DP_R_OFF,        0x01000000
 .set DP_JPG_OFF,      0x02000000
 .set DP_PREV_OFF,     0x02f00000
 .set DP_CTRL_OFF,     0x02ff0000
 .set DP_IN_MIN,       65536
 .set DP_IN_MAX,       0x01000000      /* 16 MiB */
 .set DP_JPG_MAX,      0x00f00000      /* 15 MiB */
 .set DP_XFER_SZ,      131072
 .set DP_DAT_MAX,      98304

/* =========================================================================
 * Worker creation (called from dp_clock_hook in .dp_boot once post-boot)
 * ========================================================================= */
 .global dp_mkw
 .balign 4
dp_mkw:
 clr d0
 call LOCK,[d2],8
 mov d0,a2
 mov (DP_TID_UC),d0
 cmp 0,d0
 bne 8f
 mov -1,d1
 mov d1,(DP_TID_UC)
8:
 mov d0,d2
 mov a2,d0
 call UNLOCK,[d2],8
 cmp 0,d2
 bne 9f
 mov 4096,d0
 call malloc,[],4
 cmp 0,a0
 beq 88f
 mov 56,d0
 mov d0,(4,sp)
 mov 4096,d0
 mov d0,(8,sp)
 mov a0,(12,sp)
 mov dp_wkn,a0
 clr d0
 mov d0,d1
 mov dp_wk,a1
 call sdl_task_create,[d2,d3,a2,a3],56
 cmp 0,d0
 ble 89f
 exth d0
 mov d0,d2
 mov d2,(DP_TID_UC)
 call sdl_task_start,[d2,d3,a2],16
 bra 9f
88:
 mov -2,d0
 mov d0,(DP_TID_UC)
 bra 9f
89:
 cmp 0,d0
 bne 90f
 mov -3,d0
90:
 mov d0,(DP_TID_UC)
9:
 ret [d2,d3,a2,a3],32

 .global dp_wk
 .balign 4
dp_wk:
 call dp_check_dat,[d2,d3,a2,a3],24
1:
 call dp_bg_poll,[d2,d3,a2,a3],64
 mov 50,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 bra 1b

/* Check once whether C:\DIPTYCH\DIPTA53.DAT exists */
dp_check_dat:
 mov (DP_DAT_CHECKED_UC),d0
 cmp 0,d0
 bne 9f
 mov 1,d0
 mov d0,(DP_DAT_CHECKED_UC)
 mov dp_dat_path,a0
 mov dp_mr,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 beq 8f
 call OS_FCLOSE,[d2,a2,a3],16
 mov 1,d0
 mov d0,(DP_DAT_OK_UC)
 bra 9f
8:
 mov dp_diag_uc,a2
 mov 0xe0000001,d0
 mov d0,(0,a2)
 call dp_write_log,[d2,d3,a2,a3],48
9:
 ret [d2,d3,a2,a3],24

/* =========================================================================
 * Helper: format C:\DCIM\{dir3}{dnode+11[0..4]}\{fnode+12..19}.JPG into a0
 * Inputs: a0 = dst (at least 32 B), a2 = fnode*
 * Returns: d0 = 1 ok, 0 invalid
 * ========================================================================= */
dp_fmt_fnode_path:
 mov (8,a2),a1                       /* dnode* */
 cmp 0,a1
 beq 8f
 movhu (22,a1),d0                    /* dir_num */
 cmp 100,d0
 bcs 8f
 cmp 1000,d0
 bcc 8f
 /* "C:\DCIM\" */
 mov 'C',d1; movbu d1,(0,a0)
 mov ':',d1; movbu d1,(1,a0)
 mov '\\',d1; movbu d1,(2,a0)
 mov 'D',d1; movbu d1,(3,a0)
 mov 'C',d1; movbu d1,(4,a0)
 mov 'I',d1; movbu d1,(5,a0)
 mov 'M',d1; movbu d1,(6,a0)
 mov '\\',d1; movbu d1,(7,a0)
 mov 100,d1; ext d0; div d1,d0; mov mdr,d2; add 48,d0; movbu d0,(8,a0)
 mov d2,d0
 mov 10,d1;  ext d0; div d1,d0; mov mdr,d2; add 48,d0; movbu d0,(9,a0)
 add 48,d2; movbu d2,(10,a0)
 mov a0,a3
 add 11,a3
 add 11,a1
 mov 5,d1
1:
 movbu (a1),d0
 movbu d0,(a3)
 inc a1; inc a3; add -1,d1; bne 1b
 mov '\\',d0; movbu d0,(16,a0)
 mov a0,a3
 add 17,a3
 mov a2,a1
 add 12,a1
 mov 8,d1
2:
 movbu (a1),d0
 movbu d0,(a3)
 inc a1; inc a3; add -1,d1; bne 2b
 mov '.',d0; movbu d0,(25,a0)
 mov 'J',d0; movbu d0,(26,a0)
 mov 'P',d0; movbu d0,(27,a0)
 mov 'G',d0; movbu d0,(28,a0)
 clr d0;     movbu d0,(29,a0)
 mov 1,d0
 ret [d2,d3,a2,a3],16
8:
 clr d0
 ret [d2,d3,a2,a3],16

dp_copy_str32:
 mov 32,d1
1:
 movbu (0,a0),d0
 movbu d0,(0,a1)
 cmp 0,d0
 beq 2f
 inc a0; inc a1; add -1,d1; bne 1b
 clr d0; movbu d0,(0,a1)
2:
 ret [],0

/* =========================================================================
 * Background 200 ms poll state machine (exported for MN10300 unit testing)
 * ========================================================================= */
 .global dp_bg_poll
 .balign 4
dp_bg_poll:
 /* Read live Image Aspect setting 269 via aget(269) [E14P 0x603e63fb] */
 mov 269,d0
 call aget,[],4
 cmp DP_ASPECT_VAL,d0
 beq .Lmode_on

 /* Aspect != 8: disarm pair state, hide OSD overlay & power off A53 if we warmed it */
 clr d0
 mov d0,(DP_HAVE_LEFT_UC)
 mov d0,(DP_ARMED_UC)
 mov d0,(DP_SETTLE_UC)
 mov d0,(DP_PREDEC_SEQ_UC)
 mov d0,(DP_PREWARM_CNT_UC)
 mov d0,(DP_PREWARM_FAIL_UC)
 mov d0,(DP_DONE_TICKS_UC)
 mov d0,(DP_DONE_ERR_UC)
 mov d0,(DP_DONE_PREV_UC)
 mov d0,(DP_SPLIT_ON_UC)
 mov d0,(DP_PREV_READY_UC)
 mov d0,(DP_GRAY_DRAWN_UC)
 call dp_ov_release,[d2,d3,a2,a3],24
 mov (DP_PW_STATE_UC),d0
 cmp 1,d0
 bne .Lpoll_ret
 clr d0
 mov d0,(DP_PW_STATE_UC)
 mov d0,(DP_A53_LOADED_UC)
 movbu (A53_WARM_FLAG),d0
 cmp 0,d0
 beq .Lpoll_ret
 movhu (a53_pwr_qid),d0
 exth d0
 clr d1
 mov 0,a0
 call a53_pwr_sync,[d2,d3,a2,a3],72
 bra .Lpoll_ret

.Lmode_on:
 mov (DP_DAT_OK_UC),d0
 cmp 1,d0
 bne .Lpoll_ret

 /* Query live PlayDB newest fnode (and N-1 for rapid 2-shot catch-up) */
 clr d0
 call dcffnode_count,[d2,d3,a2],24
 cmp 0,d0
 bne 1f
 /* Empty card: baseline is (0,0) */
 mov (DP_ARMED_UC),d1
 cmp 0,d1
 bne .Lidle_sync
 clr d0
 mov d0,(DP_LAST_DIR_UC)
 mov d0,(DP_LAST_NUM_UC)
 mov 1,d0
 mov d0,(DP_ARMED_UC)
 bra .Lidle_sync
1:
 mov d0,(16,sp)                      /* total count N */
 mov d0,d1
 clr d0
 call dcffnode_get,[d2,d3,a2,a3],36
 cmp 0,a0
 beq .Lidle_sync
 mov a0,a2                           /* a2 = fnode* (N) */
 mov (8,a2),a1                       /* a1 = dnode* */
 cmp 0,a1
 beq .Lidle_sync
 movhu (22,a1),d2                    /* dir */
 cmp 100,d2
 bcs .Lidle_sync
 cmp 1000,d2
 bcc .Lidle_sync
 movhu (38,a2),d3                    /* num */
 cmp 1,d3
 bcs .Lidle_sync
 cmp 9999,d3
 bhi .Lidle_sync

 /* First tick entering mode 8: record baseline, do NOT stitch old photos */
 mov (DP_ARMED_UC),d0
 cmp 0,d0
 bne 2f
 mov d2,(DP_LAST_DIR_UC)
 mov d3,(DP_LAST_NUM_UC)
 mov 1,d0
 mov d0,(DP_ARMED_UC)
 clr d0
 mov d0,(DP_SETTLE_UC)
 bra .Lidle_sync
2:
 /* Same photo as last seen? */
 mov (DP_LAST_DIR_UC),d0
 cmp d2,d0
 bne 3f
 mov (DP_LAST_NUM_UC),d0
 cmp d3,d0
 bne 3f
 clr d0
 mov d0,(DP_SETTLE_UC)
 bra .Lidle_sync
3:
 /* Ignore our own saved diptych output! */
 mov (DP_OWN_DIR_UC),d0
 cmp d2,d0
 bne 4f
 mov (DP_OWN_NUM_UC),d0
 cmp d3,d0
 bne 4f
 mov d2,(DP_LAST_DIR_UC)
 mov d3,(DP_LAST_NUM_UC)
 clr d0
 mov d0,(DP_SETTLE_UC)
 bra .Lidle_sync
4:
 /* Save candidate N on stack, then check N-1 for rapid 2-shot catch-up */
 mov d2,(4,sp)
 mov d3,(8,sp)
 mov a2,(12,sp)
 mov (16,sp),d1
 cmp 2,d1
 bcs 49f
 add -1,d1
 clr d0
 call dcffnode_get,[d2,d3,a2,a3],36
 cmp 0,a0
 beq 49f
 mov a0,a2
 mov (8,a2),a1
 cmp 0,a1
 beq 49f
 movhu (22,a1),d2                    /* prev_dir */
 cmp 100,d2; bcs 49f
 cmp 1000,d2; bcc 49f
 movhu (38,a2),d3                    /* prev_num */
 cmp 1,d3; bcs 49f
 cmp 9999,d3; bhi 49f
 /* Skip N-1 if same as last seen or our own output */
 mov (DP_LAST_DIR_UC),d0
 cmp d2,d0
 bne 41f
 mov (DP_LAST_NUM_UC),d0
 cmp d3,d0
 beq 49f
41:
 mov (DP_OWN_DIR_UC),d0
 cmp d2,d0
 bne 42f
 mov (DP_OWN_NUM_UC),d0
 cmp d3,d0
 beq 49f
42:
 /* Only pick N-1 if strictly newer than (last_dir<<16 | last_num) */
 mov d2,d0; asl 16,d0; or d3,d0
 mov (DP_LAST_DIR_UC),d1; asl 16,d1
 mov (DP_LAST_NUM_UC),a0
 mov d0,a1; mov a0,d0; or d0,d1; mov a1,d0
 cmp d1,d0
 bls 49f
 /* Process N-1 first so Shot 1 is never skipped! */
 mov d2,(4,sp)
 mov d3,(8,sp)
 mov a2,(12,sp)
49:
 /* Settle 1 tick (50 ms) so camera finishes flushing JPEG */
 mov (DP_SETTLE_UC),d0
 inc d0
 mov d0,(DP_SETTLE_UC)
 cmp 1,d0
 bcs .Lpoll_ret

 /* Format candidate path */
 mov dp_cand_path,a0
 mov (12,sp),a2
 call dp_fmt_fnode_path,[d2,d3,a2,a3],16
 cmp 1,d0
 bne .Lskip_cand

 /* Verify file readable and starts with JPEG SOI (FF D8) */
 mov dp_cand_path,a0
 mov dp_mr,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 bne 5f
 /* Not readable yet; retry up to tick 40 (2.0 s) then skip */
 mov (DP_SETTLE_UC),d0
 cmp 40,d0
 bcs .Lpoll_ret
 bra .Lskip_cand
5:
 mov a0,a2
 mov dp_hdr2_uc,a0
 mov 1,d0
 mov 2,d1
 mov a2,a1
 call OS_FREAD,[d2,d3,a2,a3],24
 mov d0,d2
 mov a2,a0
 call OS_FCLOSE,[d2,a2,a3],16
 cmp 2,d2
 bne .Lskip_cand
 mov dp_hdr2_uc,a0
 movbu (0,a0),d0
 cmp 0xff,d0
 bne .Lskip_cand
 movbu (1,a0),d0
 cmp 0xd8,d0
 bne .Lskip_cand

 /* Valid new JPEG! Advance baseline */
 mov (4,sp),d2
 mov (8,sp),d3
 mov d2,(DP_LAST_DIR_UC)
 mov d3,(DP_LAST_NUM_UC)
 clr d0
 mov d0,(DP_SETTLE_UC)

 mov (DP_HAVE_LEFT_UC),d0
 cmp 0,d0
 bne .Lgot_right

 /* ---- SHOT 1 (LEFT) -> background pre-decode into /tmp/dp/left.yuv ---- */
 mov dp_cand_path,a0
 mov dp_left_path,a1
 call dp_copy_str32,[],0
 mov 1,d0
 mov d0,(DP_HAVE_LEFT_UC)
 mov (DP_PAIR_SEQ_UC),d0
 inc d0
 cmp 0,d0
 bne 61f
 inc d0
61:
 mov d0,(DP_PAIR_SEQ_UC)
 clr d0
 mov d0,(DP_PREDEC_SEQ_UC)
 mov d0,(DP_DONE_TICKS_UC)
 mov d0,(DP_DONE_PREV_UC)
 mov d0,(DP_GRAY_DRAWN_UC)
 /* Clear diag & mark D0=1 (shot 1 recorded) */
 mov dp_diag_uc,a3
 clr d1
 mov 12,d2
6:
 mov d1,(0,a3); inc4 a3; add -1,d2; bne 6b
 mov dp_diag_uc,a3
 mov 1,d0
 mov d0,(0,a3)
 call dp_predecode_left,[d2,d3,a2,a3],64
 bra .Lpoll_ret

.Lgot_right:
 /* ---- SHOT 2 (RIGHT) ---- */
 mov dp_cand_path,a0
 mov dp_right_path,a1
 call dp_copy_str32,[],0
 clr d0
 mov d0,(DP_HAVE_LEFT_UC)
 call dp_stitch_pair,[d2,d3,a2,a3],64
 bra .Lpoll_ret

.Lskip_cand:
 mov (4,sp),d2
 mov (8,sp),d3
 mov d2,(DP_LAST_DIR_UC)
 mov d3,(DP_LAST_NUM_UC)
 clr d0
 mov d0,(DP_SETTLE_UC)
 bra .Lpoll_ret

.Lidle_sync:
 /* Mode-entry A53 pre-warm after 10 idle ticks (500 ms) */
 mov (DP_A53_LOADED_UC),d0
 cmp 0,d0
 bne .Lis_osd
 mov (DP_HAVE_LEFT_UC),d0
 cmp 0,d0
 bne .Lis_osd
 mov (DP_PREWARM_FAIL_UC),d0
 cmp 0,d0
 bne .Lis_osd
 mov (DP_PREWARM_CNT_UC),d0
 inc d0
 mov d0,(DP_PREWARM_CNT_UC)
 cmp 10,d0
 bcs .Lis_osd
 call dp_prewarm_a53,[d2,d3,a2,a3],64
 bra .Lpoll_ret

.Lis_osd:
 mov (DP_DONE_TICKS_UC),d0
 cmp 0,d0
 beq 1f
 add -1,d0
 mov d0,(DP_DONE_TICKS_UC)
 cmp 0,d0
 bne 100f
 mov (DP_DONE_PREV_UC),d1
 cmp 0,d1
 beq 100f
 clr d1
 mov d1,(DP_DONE_PREV_UC)
 mov d1,(DP_GRAY_DRAWN_UC)
 bra 1f
100:
 mov (DP_DONE_ERR_UC),d1
 cmp 0,d1
 beq 10f
 mov 7,d0                            /* ERROR */
 bra 11f
10:
 mov 6,d0                            /* DONE */
11:
 mov 100,d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 bra .Lpoll_ret
1:
 mov (DP_HAVE_LEFT_UC),d0
 cmp 1,d0
 bne 2f
 mov 4,d0                            /* HALF 2/2 ready */
 mov 100,d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 bra .Lpoll_ret
2:
 mov (DP_A53_LOADED_UC),d0
 cmp 1,d0
 bne 3f
 mov 2,d0                            /* HALF 1/2 ready */
 clr d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 bra .Lpoll_ret
3:
 mov (DP_PREWARM_FAIL_UC),d0
 cmp 0,d0
 beq 31f
 mov 2,d0                            /* fallback: show HALF 1/2 even if prewarm failed */
 clr d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 bra .Lpoll_ret
31:
 mov (DP_PREWARM_CNT_UC),d1
 mov 10,d0
 mulu d0,d1
 mov 1,d0                            /* WARM A53 */
 cmp 100,d1
 bls 32f
 mov 100,d1
32:
 call dp_ov_sync,[d2,d3,a2,a3],32
.Lpoll_ret:
 ret [d2,d3,a2,a3],64

/* =========================================================================
 * Stream file into DDR at (d0 = ddr_dst) via uncached 512 KiB dp_xfer_uc
 * Uses Direct-DMA "rd" (zero FLUSH per chunk), with fallback to "r".
 * Inputs: a0 = file path, d0 = ddr_dst, d1 = max_bytes
 * Returns: d0 = total bytes read (0 on error/overflow)
 * ========================================================================= */
dp_stream_file_to_ddr:
 mov a0,(24,sp)                      /* orig_path */
 mov d0,(28,sp)                      /* orig_dst */
 mov d1,(32,sp)                      /* orig_max */
 mov 1,d2
 mov d2,(20,sp)                      /* try_rd = 1 */
.Lsf_open:
 mov (28,sp),d0
 mov d0,(4,sp)                       /* cur_ddr */
 mov (32,sp),d0
 mov d0,(8,sp)                       /* remaining */
 clr d0
 mov d0,(12,sp)                      /* total */
 mov (24,sp),a0
 mov (20,sp),d0
 cmp 1,d0
 bne .Lsf_open_r
 mov dp_mrd,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 bne .Lsf_opened
 clr d0
 mov d0,(20,sp)                      /* fall back to "r" */
.Lsf_open_r:
 mov (24,sp),a0
 mov dp_mr,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 beq .Lsf_err
.Lsf_opened:
 mov a0,a2                           /* fp */
.Lsf_loop:
 mov (8,sp),d3
 cmp 0,d3
 beq .Lsf_close_ok
 cmp DP_XFER_SZ,d3
 bls 1f
 mov DP_XFER_SZ,d3
1:
 mov dp_xfer_uc,a0
 mov 1,d0
 mov d3,d1
 mov a2,a1
 call OS_FREAD,[d2,d3,a2,a3],24
 cmp 0,d0
 ble .Lsf_close_ok
 mov d0,(16,sp)                      /* got */
 mov dp_xfer_uc,a1
 mov (4,sp),a0                       /* cur_ddr */
 mov (16,sp),d0                      /* got */
 add 63,d0
 and 0xffffffc0,d0                   /* round DMA length up to 64 B */
 call dp_dma_xfer,[d2,d3,a2,a3],32
 cmp 0,d0
 bne .Lsf_close_err
 mov (16,sp),d0
 mov (4,sp),d1;  add d0,d1; mov d1,(4,sp)
 mov (12,sp),d1; add d0,d1; mov d1,(12,sp)
 mov (8,sp),d1;  sub d0,d1; mov d1,(8,sp)
 bra .Lsf_loop
.Lsf_close_ok:
 mov a2,a0
 call OS_FCLOSE,[d2,a2,a3],16
 mov (12,sp),d0
 cmp DP_IN_MIN,d0
 bcc .Lsf_ret
 mov (20,sp),d1
 cmp 1,d1
 bne .Lsf_ret
 clr d1
 mov d1,(20,sp)                      /* "rd" short read -> retry once with "r" */
 bra .Lsf_open
.Lsf_ret:
 ret [d2,d3,a2,a3],52
.Lsf_close_err:
 mov a2,a0
 call OS_FCLOSE,[d2,a2,a3],16
.Lsf_err:
 clr d0
 ret [d2,d3,a2,a3],52

/* =========================================================================
 * dp_stitch_pair: alloc 48 MiB DDR -> DMA L+R JPEGs -> run A53 -> DCF save
 * ========================================================================= */
/* =========================================================================
 * Helper: alloc 48 MiB upper DDR pool (pid=10, fallback pid=9)
 * Returns: d0 = pool_ptr (0 on OOM)
 * ========================================================================= */
dp_alloc_pool:
 mov 10,d0
 mov d0,(DP_POOL_ID_UC)
 mov 1,d0
 mov d0,(4,sp)
 mov 100,d0
 mov d0,(8,sp)
 mov DP_POOL_SZ,d0
 clr d1
 mov dp_pool_name,a0
 mov 10,a1
 call s2_pool_alloc,[d2,d3,a2,a3],52
 cmp 0,d0
 bne 1f
 mov 9,d0
 mov d0,(DP_POOL_ID_UC)
 mov 1,d0
 mov d0,(4,sp)
 mov 101,d0
 mov d0,(8,sp)
 mov DP_POOL_SZ,d0
 clr d1
 mov dp_pool_name,a0
 mov 9,a1
 call s2_pool_alloc,[d2,d3,a2,a3],52
1:
 mov d0,(DP_POOL_CUR_UC)
 ret [d2,d3,a2,a3],52

dp_free_pool:
 mov 1,d0
 mov d0,(4,sp)
 mov 200,d0
 mov d0,(8,sp)
 mov (DP_POOL_CUR_UC),d0
 cmp 0,d0
 beq 1f
 clr d1
 mov dp_pool_name,a0
 mov (DP_POOL_ID_UC),a1
.ifdef TARGET_E143
 call s2_pool_free,[d2,d3,a2,a3],32
.else
 call s2_pool_free,[d2,d3,a2,a3],36
.endif
 clr d0
 mov d0,(DP_POOL_CUR_UC)
1:
 ret [d2,d3,a2,a3],36

/* =========================================================================
 * Helper: lineage-aware DMA transfer (a1=src, a0=dst, d0=len_aligned64)
 * Returns: d0 = u16 status (0 = ok)
 * ========================================================================= */
dp_dma_xfer:
.ifdef TARGET_E143
 call s2_dma_copy,[d2,d3,a2,a3],56
 exthu d0
 ret [d2,d3,a2,a3],32
.else
 mov a1,(4,sp)
 clr d1
 mov d1,(8,sp)
 mov 0,a1
 call s2_dma_copy,[d2,a2],64
 exthu d0
 ret [d2,d3,a2,a3],32
.endif

/* =========================================================================
 * Helper: push dp_ctrl_uc -> load DAT/pwr if cold -> RPC CPU1 -> pull ctrl
 * Returns: d0 = ctrl[8] ("PRE1"/"JPG1"/"ERR1"/0), d1 = ctrl[9]
 * ========================================================================= */
dp_exec_ctrl_rpc:
 call FLUSH,[d2,d3],16
 mov dp_ctrl_uc,a1
 mov (DP_POOL_CUR_UC),a0
 add DP_CTRL_OFF,a0
 mov 256,d0
 call dp_dma_xfer,[d2,d3,a2,a3],32
 cmp 0,d0
 bne .Lrpc_err
 mov dp_diag_uc,a3
 mov 5,d0
 mov d0,(0,a3)                       /* D0 = 5: ctrl pushed */

 mov dp_cmd_stage,d0
 mov d0,(DP_CMD_BUF_UC)
 mov dp_xfer_uc,d0
 mov d0,(DP_DAT_BUF_UC)
 movbu (A53_WARM_FLAG),d0
 cmp 0,d0
 beq 3f
 mov (DP_A53_LOADED_UC),d0
 cmp 1,d0
 beq 4f
3:
 mov dp_dat_path,a0
 mov dp_xfer_buf,a1
 mov DP_DAT_MAX,d0
 call dp_read_exact,[d2,d3,a2,a3],32
 cmp 0,d0
 ble .Lrpc_err
 mov d0,(DP_DAT_LEN_UC)
 call FLUSH,[d2,d3],16
 mov dp_diag_uc,a3
 mov 6,d0
 mov d0,(0,a3)                       /* D0 = 6: DAT loaded */
4:
 movbu (A53_WARM_FLAG),d0
 cmp 0,d0
 bne 5f
 clr d0
 mov d0,(DP_A53_LOADED_UC)
 movhu (a53_pwr_qid),d0
 exth d0
 mov 1,d1
 mov 0,a0
 call a53_pwr_sync,[d2,d3,a2,a3],72
 mov dp_diag_uc,a3
 movbu (A53_WARM_FLAG),d1
 asl 24,d1
 and 0xffffff,d0
 or d1,d0
 mov d0,(20,a3)                      /* D5 = (warm<<24)|pwr_rc */
 cmp 0,d1
 beq .Lrpc_err
 mov 1,d0
 mov d0,(DP_PW_STATE_UC)
5:
 clr d0
 mov d0,(DP_C1_DONE_UC)
 clr d0
 mov d0,(DP_REP_UC)
 call FLUSH,[d2,d3],16
 mov 1,d0
 mov dp_cpu1_worker,a0
 mov 0,a1
 call a53_cpu_rpc,[d2,d3,a2,a3],56
 mov dp_diag_uc,a3
 mov d0,(24,a3)                      /* D6 = rpc_rc */
 cmp 0,d0
 bne .Lrpc_err
 mov 7,d0
 mov d0,(0,a3)                       /* D0 = 7: rpc ok */

 /* Wait up to 45 s (4500 * 10 ms) with live USCLK progress updates every 50 ms */
 mov (USCLK),d0
 mov d0,(40,sp)                      /* rpc_t0 */
 clr d0
 mov d0,(44,sp)                      /* tick_mod5 */
 mov 4500,d2
6:
 mov (DP_C1_DONE_UC),d0
 cmp 0,d0
 bne 7f
 mov (DP_RPC_UI_ST_UC),d0
 cmp 0,d0
 beq 63f
 mov (44,sp),d1
 inc d1
 cmp 5,d1
 bcs 62f
 clr d1
 mov d1,(44,sp)
 mov (40,sp),d0
 mov (USCLK),d1
 sub d1,d0                           /* elapsed_us */
 mov (DP_RPC_TARGET_US_UC),d3
 cmp 0,d3
 beq 63f
 mov 70,d1                           /* span = 70% (18% -> 88%) */
 mulu d1,d0
 clr d1
 mov d1,mdr
 divu d3,d0
 add 18,d0
 cmp 88,d0
 bls 61f
 mov 88,d0
61:
 mov d0,d1
 mov (DP_RPC_UI_ST_UC),d0
 mov d2,(36,sp)
 call dp_ov_sync,[d2,d3,a2,a3],32
 mov (36,sp),d2
 bra 63f
62:
 mov d1,(44,sp)
63:
 mov 10,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 add -1,d2
 bne 6b
7:
 clr d0
 mov d0,(DP_RPC_UI_ST_UC)
 mov (DP_POOL_CUR_UC),a1
 add DP_CTRL_OFF,a1
 mov dp_ctrl_uc,a0
 mov 256,d0
 call dp_dma_xfer,[d2,d3,a2,a3],32
 mov dp_diag_uc,a3
 mov 8,d0
 mov d0,(0,a3)                       /* D0 = 8: c1 done + ctrl pulled */
 mov dp_ctrl_uc,a2
 mov (32,a2),d0
 mov d0,(32,a3)                      /* D8 = ctrl[8] */
 mov (36,a2),d1
 mov d1,(36,a3)                      /* D9 = ctrl[9] */
 ret [d2,d3,a2,a3],64
.Lrpc_err:
 clr d0
 clr d1
 ret [d2,d3,a2,a3],64

/* Helper: clear dp_ctrl_uc (256 B) */
dp_zero_ctrl:
 mov dp_ctrl_uc,a0
 clr d1
 mov 64,d2
1:
 mov d1,(a0); inc4 a0; add -1,d2; bne 1b
 ret [],0

/* =========================================================================
 * Mode-entry A53 pre-warm: zero DDR pool alloc, uploads DIPTA53.DAT and
 * executes `a53dipt64 --warm` to power on A53 & cache cvac probe before Shot 1.
 * ========================================================================= */
 .global dp_prewarm_a53
 .balign 4
dp_prewarm_a53:
 mov (USCLK),d0
 mov d0,(32,sp)                      /* warm_t0 */
 clr d0
 mov d0,(36,sp)                      /* tick_mod5 */
 mov 1,d0
 mov 10,d1
 call dp_ov_sync,[d2,d3,a2,a3],32

 mov dp_cmd_stage,d0
 mov d0,(DP_CMD_BUF_UC)
 mov dp_xfer_uc,d0
 mov d0,(DP_DAT_BUF_UC)
 mov dp_dat_path,a0
 mov dp_xfer_buf,a1
 mov DP_DAT_MAX,d0
 call dp_read_exact,[d2,d3,a2,a3],32
 cmp 0,d0
 ble .Lpw_fail
 mov d0,(DP_DAT_LEN_UC)
 call FLUSH,[d2,d3],16

 movbu (CR_A1),d0
 cmp DP_ASPECT_VAL,d0
 bne .Lpw_abort

 movbu (A53_WARM_FLAG),d0
 cmp 0,d0
 bne 1f
 clr d0
 mov d0,(DP_A53_LOADED_UC)
 movhu (a53_pwr_qid),d0
 exth d0
 mov 1,d1
 mov 0,a0
 call a53_pwr_sync,[d2,d3,a2,a3],72
 movbu (A53_WARM_FLAG),d1
 cmp 0,d1
 beq .Lpw_fail
 mov 1,d0
 mov d0,(DP_PW_STATE_UC)
1:
 movbu (CR_A1),d0
 cmp DP_ASPECT_VAL,d0
 bne .Lpw_abort
 mov 1,d0
 mov d0,(DP_C1_WARM_ONLY_UC)
 clr d0
 mov d0,(DP_C1_DONE_UC)
 mov d0,(DP_REP_UC)
 call FLUSH,[d2,d3],16
 mov 1,d0
 mov dp_cpu1_worker,a0
 mov 0,a1
 call a53_cpu_rpc,[d2,d3,a2,a3],56
 cmp 0,d0
 bne .Lpw_clear_fail

 /* Wait up to 30 s (3000 * 10 ms) with live amber WARM A53 progress bar */
 mov 3000,d2
2:
 mov (DP_C1_DONE_UC),d0
 cmp 0,d0
 bne 3f
 mov (36,sp),d1
 inc d1
 cmp 5,d1
 bcs 22f
 clr d1
 mov d1,(36,sp)
 mov (32,sp),d0
 mov (USCLK),d1
 sub d1,d0
 mov 80,d1                           /* 15% -> 95% over 3.5s */
 mulu d1,d0
 clr d1
 mov d1,mdr
 mov 3500000,d3
 divu d3,d0
 add 15,d0
 cmp 95,d0
 bls 21f
 mov 95,d0
21:
 mov d0,d1
 mov 1,d0
 mov d2,(40,sp)
 call dp_ov_sync,[d2,d3,a2,a3],32
 mov (40,sp),d2
 bra 23f
22:
 mov d1,(36,sp)
23:
 mov 10,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 add -1,d2
 bne 2b
3:
 clr d0
 mov d0,(DP_C1_WARM_ONLY_UC)
 mov (DP_REP_UC),d0
 cmp 0x4d524157,d0                   /* "WARM" */
 bne .Lpw_fail
 mov 1,d0
 mov d0,(DP_A53_LOADED_UC)
 mov 2,d0                            /* HALF 1/2 ready */
 clr d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 ret [d2,d3,a2,a3],64

.Lpw_abort:
 clr d0
 mov d0,(DP_SPLIT_ON_UC)
 call dp_ov_release,[d2,d3,a2,a3],24
 ret [d2,d3,a2,a3],64

.Lpw_clear_fail:
 clr d0
 mov d0,(DP_C1_WARM_ONLY_UC)
.Lpw_fail:
 mov 1,d0
 mov d0,(DP_PREWARM_FAIL_UC)
 ret [d2,d3,a2,a3],64

/* =========================================================================
 * Shot 1 background pre-decode (DIPP): stream ONLY Left -> /tmp/dp/left.yuv
 * ========================================================================= */
 .global dp_predecode_left
 .balign 4
dp_predecode_left:
 mov (USCLK),d0
 mov d0,(32,sp)                      /* pre_t0 */
 mov 3,d0                            /* 1/2 DEC 10% */
 mov 10,d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 mov dp_diag_uc,a3
 mov 10,d0
 mov d0,(0,a3)                       /* D0 = 10: predec entered */
 call dp_alloc_pool,[d2,d3,a2,a3],52
 mov dp_diag_uc,a3
 mov d0,(4,a3)                       /* D1 = pool_ptr */
 cmp 0,d0
 beq .Lpd_fail_log

 mov dp_left_path,a0
 mov (DP_POOL_CUR_UC),d0
 add DP_L_OFF,d0
 mov DP_IN_MAX,d1
 call dp_stream_file_to_ddr,[d2,d3,a2,a3],52
 mov d0,(24,sp)                      /* left_len */
 mov dp_diag_uc,a3
 mov d0,(8,a3)                       /* D2 = left_len */
 cmp DP_IN_MIN,d0
 bcs .Lpd_free_fail

 call dp_zero_ctrl,[],0
 mov dp_ctrl_uc,a0
 mov 0x44495050,d1                   /* "DIPP" */
 mov d1,(0,a0)
 mov 0xcafebabe,d1
 mov d1,(4,a0)
 mov (24,sp),d1
 mov d1,(8,a0)                       /* left_len */
 mov (DP_PAIR_SEQ_UC),d1
 mov d1,(16,a0)                      /* seq_id */
 mov 3,d0
 mov d0,(DP_RPC_UI_ST_UC)
 mov 900000,d0
 mov d0,(DP_RPC_TARGET_US_UC)
 call dp_exec_ctrl_rpc,[d2,d3,a2,a3],64
 cmp 0x50524531,d0                   /* "PRE1" */
 bne .Lpd_free_fail
 mov (DP_PAIR_SEQ_UC),d2
 cmp d2,d1
 bne .Lpd_free_fail
 mov 1,d0
 mov d0,(DP_A53_LOADED_UC)
 mov d2,(DP_PREDEC_SEQ_UC)
 /* Pull optional 320x426 YUV422 left-half preview (ctrl[10] == 272640) before freeing pool */
 clr d0
 mov d0,(DP_PREV_READY_UC)
 mov dp_ctrl_uc,a2
 mov (40,a2),d0
 cmp DP_PREV_BYTES,d0
 bne .Lpd_skip_prev
 call dp_ov_release,[d2,d3,a2,a3],24
 clr d0
 mov d0,(DP_GRAY_DRAWN_UC)
 mov (DP_POOL_CUR_UC),a1
 add DP_PREV_OFF,a1
 mov DP_PREV_BUF_UC,a0
 mov DP_PREV_BYTES,d0
 call dp_dma_xfer,[d2,d3,a2,a3],32
 cmp 0,d0
 bne .Lpd_skip_prev
 call dp_split_badge,[d2,d3,a2,a3],32
 mov 1,d0
 mov d0,(DP_PREV_READY_UC)
.Lpd_skip_prev:
 mov 4,d0                            /* HALF 2/2 (triggers split-screen if prev_ready=1!) */
 mov 100,d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 call dp_free_pool,[d2,d3,a2,a3],36
 mov (32,sp),d0
 mov (USCLK),d1
 sub d1,d0
 mov d0,(DP_PROF_UC + 12)            /* PROF[3] = T_PRE_US */
 ret [d2,d3,a2,a3],64

.Lpd_free_fail:
 call dp_free_pool,[d2,d3,a2,a3],36
.Lpd_fail_log:
 clr d0
 mov d0,(DP_PREDEC_SEQ_UC)
 mov (32,sp),d0
 mov (USCLK),d1
 sub d1,d0
 mov d0,(DP_PROF_UC + 12)
 call dp_write_log,[d2,d3,a2,a3],48
 mov 4,d0                            /* still allow Shot 2 via DIP1 fallback */
 mov 100,d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 ret [d2,d3,a2,a3],64

/* =========================================================================
 * dp_stitch_pair (Shot 2): fast DIP2 using cached left.yuv, fallback DIP1
 * ========================================================================= */
 .global dp_stitch_pair
 .balign 4
dp_stitch_pair:
 mov 1,d0
 mov d0,(DP_SPLIT_ON_UC)             /* keep left-live / right-gray during stitch */
 clr d0
 mov d0,(DP_PREV_READY_UC)
 mov d0,(DP_DONE_PREV_UC)
 mov d0,(DP_GRAY_DRAWN_UC)
 mov d0,(DP_PROF_UC + 0)             /* T_RD_US */
 mov d0,(DP_PROF_UC + 4)             /* T_RPC_US */
 mov d0,(DP_PROF_UC + 8)             /* T_WR_US */
 mov 5,d0                            /* STITCH 5% */
 mov 5,d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 mov dp_diag_uc,a3
 mov 2,d0
 mov d0,(0,a3)                       /* D0 = 2: stitch entered */

 call dp_alloc_pool,[d2,d3,a2,a3],52
 mov dp_diag_uc,a3
 mov d0,(4,a3)                       /* D1 = pool_ptr */
 cmp 0,d0
 beq .Lsp_err_log
 mov 3,d0
 mov d0,(0,a3)                       /* D0 = 3: pool ok */

 /* Always stream Right JPEG -> pool + R_OFF */
 mov (USCLK),d0
 mov d0,(32,sp)
 mov dp_right_path,a0
 mov (DP_POOL_CUR_UC),d0
 add DP_R_OFF,d0
 mov DP_IN_MAX,d1
 call dp_stream_file_to_ddr,[d2,d3,a2,a3],52
 mov d0,(28,sp)                      /* right_len */
 mov (32,sp),d1
 mov (USCLK),d2
 sub d2,d1
 mov (DP_PROF_UC + 0),d2
 add d1,d2
 mov d2,(DP_PROF_UC + 0)
 mov dp_diag_uc,a3
 mov d0,(12,a3)                      /* D3 = right_len */
 cmp DP_IN_MIN,d0
 bcs .Lsp_free_err
 mov 5,d0                            /* STITCH 15% */
 mov 15,d1
 call dp_ov_sync,[d2,d3,a2,a3],32

 /* Check if Shot 1 was already pre-decoded for this pair */
 mov (DP_PREDEC_SEQ_UC),d0
 cmp 0,d0
 beq .Lsp_full_dip1
 mov (DP_PAIR_SEQ_UC),d1
 cmp d1,d0
 bne .Lsp_full_dip1
 mov (DP_A53_LOADED_UC),d0
 cmp 1,d0
 bne .Lsp_full_dip1
 movbu (A53_WARM_FLAG),d0
 cmp 0,d0
 beq .Lsp_full_dip1

 /* ---- FAST PATH: DIP2 (skip reading Left JPEG!) ---- */
 mov dp_diag_uc,a3
 mov 2,d0
 mov d0,(16,a3)                      /* D4 = 2 (DIP2 fast path) */
 call dp_zero_ctrl,[],0
 mov dp_ctrl_uc,a0
 mov 0x44495032,d1                   /* "DIP2" */
 mov d1,(0,a0)
 mov 0xcafebabe,d1
 mov d1,(4,a0)
 mov (28,sp),d1
 mov d1,(12,a0)                      /* right_len */
 mov (DP_PAIR_SEQ_UC),d1
 mov d1,(16,a0)                      /* seq_id */
 mov 5,d0
 mov d0,(DP_RPC_UI_ST_UC)
 mov 1400000,d0
 mov d0,(DP_RPC_TARGET_US_UC)
 mov (USCLK),d0
 mov d0,(32,sp)
 call dp_exec_ctrl_rpc,[d2,d3,a2,a3],64
 mov (32,sp),d2
 mov (USCLK),d3
 sub d3,d2
 mov (DP_PROF_UC + 4),d3
 add d2,d3
 mov d3,(DP_PROF_UC + 4)
 cmp 0x4a504731,d0                   /* "JPG1" */
 bne .Lsp_full_dip1
 cmp 0,d1
 beq .Lsp_full_dip1
 cmp DP_JPG_MAX,d1
 bhi .Lsp_full_dip1
 bra .Lsp_save_ok

.Lsp_full_dip1:
 /* ---- FULL PATH / TRANSPARENT FALLBACK: DIP1 (read Left + Right) ---- */
 clr d0
 mov d0,(DP_PREDEC_SEQ_UC)
 mov dp_diag_uc,a3
 mov 1,d0
 mov d0,(16,a3)                      /* D4 = 1 (DIP1 full path) */
 mov (USCLK),d0
 mov d0,(32,sp)
 mov dp_left_path,a0
 mov (DP_POOL_CUR_UC),d0
 add DP_L_OFF,d0
 mov DP_IN_MAX,d1
 call dp_stream_file_to_ddr,[d2,d3,a2,a3],52
 mov d0,(24,sp)                      /* left_len */
 mov (32,sp),d1
 mov (USCLK),d2
 sub d2,d1
 mov (DP_PROF_UC + 0),d2
 add d1,d2
 mov d2,(DP_PROF_UC + 0)
 mov dp_diag_uc,a3
 mov d0,(8,a3)                       /* D2 = left_len */
 cmp DP_IN_MIN,d0
 bcs .Lsp_free_err

 call dp_zero_ctrl,[],0
 mov dp_ctrl_uc,a0
 mov 0x44495031,d1                   /* "DIP1" */
 mov d1,(0,a0)
 mov 0xcafebabe,d1
 mov d1,(4,a0)
 mov (24,sp),d1
 mov d1,(8,a0)                       /* left_len */
 mov (28,sp),d1
 mov d1,(12,a0)                      /* right_len */
 mov (DP_PAIR_SEQ_UC),d1
 mov d1,(16,a0)                      /* seq_id */
 mov 5,d0
 mov d0,(DP_RPC_UI_ST_UC)
 mov 2200000,d0
 mov d0,(DP_RPC_TARGET_US_UC)
 mov (USCLK),d0
 mov d0,(32,sp)
 call dp_exec_ctrl_rpc,[d2,d3,a2,a3],64
 mov (32,sp),d2
 mov (USCLK),d3
 sub d3,d2
 mov (DP_PROF_UC + 4),d3
 add d2,d3
 mov d3,(DP_PROF_UC + 4)
 cmp 0x4a504731,d0                   /* "JPG1" */
 bne .Lsp_free_err
 cmp 0,d1
 beq .Lsp_free_err
 cmp DP_JPG_MAX,d1
 bhi .Lsp_free_err

.Lsp_save_ok:
 mov 1,d0
 mov d0,(DP_A53_LOADED_UC)
 mov d1,(36,sp)                      /* save jpg_len across dp_ov_sync */
 mov 5,d0                            /* STITCH 92% */
 mov 92,d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 mov (USCLK),d0
 mov d0,(32,sp)
 mov (36,sp),d0
 call dp_save_dcf_jpg,[d2,d3,a2,a3],64
 mov (32,sp),d0
 mov (USCLK),d1
 sub d1,d0
 mov d0,(DP_PROF_UC + 8)             /* T_WR_US */
 mov dp_diag_uc,a3
 mov (0,a3),d0
 cmp 9,d0
 bne .Lsp_free_err
 clr d0
 mov d0,(DP_PREDEC_SEQ_UC)
 /* Pull optional 768x512 YUV422 stitched auto-review only when user RecView is ON */
 mov d0,(DP_DONE_PREV_UC)
 mov (DP_RECVIEW_CFG_UC),d0
 cmp 0,d0
 beq .Lsp_skip_rev
 mov dp_ctrl_uc,a2
 mov (44,a2),d0
 cmp DP_REV_BYTES,d0
 bne .Lsp_skip_rev
 call dp_ov_release,[d2,d3,a2,a3],24
 clr d0
 mov d0,(DP_GRAY_DRAWN_UC)
 mov (DP_POOL_CUR_UC),a1
 add DP_PREV_OFF,a1
 mov DP_PREV_BUF_UC,a0
 mov DP_REV_BYTES,d0
 call dp_dma_xfer,[d2,d3,a2,a3],32
 cmp 0,d0
 bne .Lsp_skip_rev
 mov 1,d0
 mov d0,(DP_DONE_PREV_UC)
.Lsp_skip_rev:
 mov 50,d0                           /* ~2.5s stitched review / DONE hold */
 mov d0,(DP_DONE_TICKS_UC)
 clr d0
 mov d0,(DP_DONE_ERR_UC)
 mov 6,d0
 mov 100,d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 call dp_free_pool,[d2,d3,a2,a3],36
 call dp_write_log,[d2,d3,a2,a3],48
 ret [d2,d3,a2,a3],64

.Lsp_free_err:
 clr d0
 mov d0,(DP_PREDEC_SEQ_UC)
 mov d0,(DP_DONE_PREV_UC)
 call dp_free_pool,[d2,d3,a2,a3],36
.Lsp_err_log:
 call dp_write_log,[d2,d3,a2,a3],48
 mov 60,d0                           /* ~3.0s ERR hold */
 mov d0,(DP_DONE_TICKS_UC)
 mov 1,d0
 mov d0,(DP_DONE_ERR_UC)
 mov 7,d0
 mov 100,d1
 call dp_ov_sync,[d2,d3,a2,a3],32
 ret [d2,d3,a2,a3],64

/* =========================================================================
 * Native E14P incremental DCF save & PlayDB registration
 * ========================================================================= */
dp_save_dcf_jpg:
 mov d0,(24,sp)                      /* jpg_len */
 call FLUSH,[d2,d3],16

 /* 1. Query newest PlayDB folder & fnode */
 mov (DP_DCF_SEQ_UC),d3
 mov 100,d0
 mov d0,(28,sp)
 clr d0
 mov d0,(32,sp)                      /* inc_mode = 0 */
 call dcffnode_count,[d2,d3,a2],24
 cmp 0,d0
 beq .Ldcf_fb
 mov d0,d1
 clr d0
 call dcffnode_get,[d2,d3,a2,a3],36
 cmp 0,a0
 beq .Ldcf_fb
 mov a0,a2
 mov (8,a2),a1
 cmp 0,a1
 beq .Ldcf_fb
 movhu (22,a1),d0
 cmp 100,d0; bcs 1f; cmp 1000,d0; bcc 1f
 mov d0,(28,sp)
1:
 movhu (38,a2),d0
 cmp 1,d0; bcs 2f; cmp 9999,d0; bcc 2f
 mov d0,d3
2:
 /* 1B. Allocate next DCF number via dcfnum_exec(cmd=1) */
 mov dp_dcf_req,a0
 clr d0
 mov 16,d1
3:
 mov d0,(0,a0); inc4 a0; add -1,d1; bne 3b
 mov dp_dcf_req,a0
 mov 1,d0
 movhu d0,(0,a0)                     /* req.cmd = 1 */
 mov (52,a2),d0; mov d0,(16,a0)
 mov (56,a2),d0; mov d0,(20,a0)
 add 7,a0
 add 11,a1
 mov 8,d1
4:
 movbu (a1),d0; movbu d0,(a0)
 inc a1; inc a0; add -1,d1; bne 4b
 mov dp_dcf_req,a0
 call dcfnum_exec,[d2,d3,a2,a3],36
 exthu d0
 cmp 0,d0
 bne .Ldcf_fb
 mov dp_dcf_req,a0
 mov (24,a0),a2                      /* allocated fnode* */
 cmp 0,a2
 beq .Ldcf_fb
 mov dp_out_path,a0
 call dp_fmt_fnode_path,[d2,d3,a2,a3],16
 cmp 1,d0
 bne .Ldcf_fb
 mov (8,a2),a1
 movhu (22,a1),d0
 mov d0,(DP_OWN_DIR_UC)
 mov d0,(DP_LAST_DIR_UC)
 movhu (38,a2),d3
 mov d3,(DP_OWN_NUM_UC)
 mov d3,(DP_LAST_NUM_UC)
 mov d3,(DP_DCF_SEQ_UC)
 mov 1,d0
 mov d0,(32,sp)                      /* inc_mode = 1 */
 bra .Ldcf_open

.Ldcf_fb:
 mov dp_diag_uc,a3
 mov -1,d0
 mov d0,(40,a3)                      /* D10 = -1: inc alloc failed */
 bra .Ldcf_ret

.Ldcf_open:
 mov dp_diag_uc,a3
 mov 1,d0
 mov d0,(40,a3)                      /* D10 = 1: path allocated */
 mov dp_out_path,a0
 mov dp_mwd,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 bne 5f
 mov dp_out_path,a0
 mov dp_mw,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 bne 5f
 mov dp_diag_uc,a3
 mov -2,d0
 mov d0,(40,a3)                      /* D10 = -2: fopen failed */
 bra .Ldcf_ret
5:
 mov a0,a2                           /* FILE* */
 mov (DP_POOL_CUR_UC),d0
 add DP_JPG_OFF,d0
 mov d0,(16,sp)                      /* cur_src in DDR */
.Ldcf_wr:
 mov (24,sp),d3                      /* rem */
 cmp 0,d3
 beq .Ldcf_wr_done
 cmp DP_XFER_SZ,d3
 bls 6f
 mov DP_XFER_SZ,d3
6:
 mov d3,(20,sp)                      /* exact chunk bytes */
 mov d3,d0
 add 63,d0
 and 0xffffffc0,d0                   /* round DMA len up to 64 B */
 mov (16,sp),a1                      /* cur_src */
 mov dp_xfer_uc,a0
 call dp_dma_xfer,[d2,d3,a2,a3],32
 mov dp_xfer_uc,a0
 mov 1,d0
 mov (20,sp),d1
 mov a2,a1
 call fwrite,[d2,d3,a2,a3],24
 mov (20,sp),d1
 cmp d1,d0
 bne .Ldcf_wr_err
 mov (20,sp),d0
 mov (16,sp),d1; add d0,d1; mov d1,(16,sp)
 mov (24,sp),d1; sub d0,d1; mov d1,(24,sp)
 bra .Ldcf_wr

.Ldcf_wr_err:
 mov a2,a0
 call OS_FCLOSE,[d2,a2,a3],16
 mov dp_diag_uc,a3
 mov -3,d0
 mov d0,(40,a3)                      /* D10 = -3: short write / disk full */
 bra .Ldcf_ret

.Ldcf_wr_done:
 mov dp_dcf_req,a0
 mov (24,a0),a1
 mov 1,d0
 movbu d0,(88,a1)                    /* fnode+88 = 1 (JPEG) */
 mov 2,d0
 movhu d0,(0,a0)                     /* req.cmd = 2 (DCFNUM_RECNODE) */
 call dcfnum_exec,[d2,d3,a2,a3],36
 mov a2,a0
 call dcf_regist_file,[d2,a2,a3],16
 mov a2,a0
 call OS_FCLOSE,[d2,a2,a3],16
 mov dp_diag_uc,a3
 mov 3,d0
 mov d0,(40,a3)                      /* D10 = 3: DCF saved & registered */
 mov 9,d0
 mov d0,(0,a3)                       /* D0 = 9: SUCCESS */
.Ldcf_ret:
 ret [d2,d3,a2,a3],64

/* =========================================================================
 * Helper: read exact file into RAM buffer (up to d0 bytes)
 * ========================================================================= */
dp_read_exact:
 mov a1,(4,sp)
 mov d0,(8,sp)
 mov dp_mr,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 beq 8f
 mov a0,a3
 mov (4,sp),a0
 mov 1,d0
 mov (8,sp),d1
 mov a3,a1
 call OS_FREAD,[d2,d3,a2,a3],24
 mov d0,d2
 mov a3,a0
 call OS_FCLOSE,[d2,a2,a3],16
 mov d2,d0
 ret [d2,d3,a2,a3],32
8:
 mov -1,d0
 ret [d2,d3,a2,a3],32

/* =========================================================================
 * CPU 1 RPC Worker: Heartbeat -> upload DIPTA53.DAT -> run /tmp/dp/a53dipt64
 * ========================================================================= */
 .global dp_cpu1_worker
 .balign 4
dp_cpu1_worker:
 movm [d2,d3,a2,a3],(sp)
 add -48,sp

 /* Skip 10x Port 32 Heartbeat on warm runs (already verified on cold load) */
 mov (DP_A53_LOADED_UC),d0
 cmp 1,d0
 beq 3f
 mov 10,d3
10:
 clr d0
 mov d0,(4,sp)
 mov 4,d0
 mov 32,d1
 mov 0,a0
 mov 0,a1
 call a53_isc_send,[d2],12
 cmp 0,d0
 blt 91f
 mov 32,d0
 mov 0,a0
 clr d1
 call a53_isc_recv,[],4
 cmp 0,d0
 blt 92f
 add -1,d3
 bne 10b

 mov (DP_DAT_LEN_UC),d0
 cmp 0,d0
 beq 93f
 mov d0,(16,sp)
 clr d0
 mov d0,(12,sp)
1:
 mov (16,sp),d3
 cmp 3072,d3
 bls 2f
 mov 3072,d3
2:
 mov (DP_CMD_BUF_UC),a1
 mov dp_hdr_echo,a0
 call dp_put_str,[],0
 mov (DP_DAT_BUF_UC),a0
 mov (12,sp),d0
 add d0,a0
 mov d3,d2
22:
 movbu (0,a0),d0; movbu d0,(0,a1)
 inc a0; inc a1; add -1,d2; bne 22b
 mov (12,sp),d0
 cmp 0,d0
 bne 23f
 mov dp_ftr_first,a0
 bra 24f
23:
 mov dp_ftr_app,a0
24:
 call dp_put_str,[],0
 clr d0; movbu d0,(0,a1)
 mov a1,d0
 mov (DP_CMD_BUF_UC),a0
 sub a0,d0
 call dp_c1_run_cmd,[d2,d3,a2,a3],64
 cmp 0,d0
 blt 93f
 mov (12,sp),d0; add d3,d0; mov d0,(12,sp)
 mov (16,sp),d0; sub d3,d0; mov d0,(16,sp)
 cmp 0,d0
 bne 1b
3:
 mov (DP_CMD_BUF_UC),a1
 mov (DP_C1_WARM_ONLY_UC),d0
 cmp 1,d0
 bne 30f
 mov dp_exec_warmonly,a0
 call dp_put_str,[],0
 bra 330f
30:
 mov (DP_A53_LOADED_UC),d0
 cmp 1,d0
 beq 31f
 mov dp_exec_pre,a0
 bra 32f
31:
 mov dp_exec_warm,a0
32:
 call dp_put_str,[],0
 mov (DP_POOL_CUR_UC),d0
 call dp_put_hex8,[d2,d3],16
 mov dp_exec_post,a0
 call dp_put_str,[],0
330:
 clr d0; movbu d0,(0,a1)
 mov a1,d0
 mov (DP_CMD_BUF_UC),a0
 sub a0,d0
 call dp_c1_run_cmd,[d2,d3,a2,a3],64
 cmp 0,d0
 blt 94f
 mov dp_diag_uc,a3
 mov 1,d0
 mov d0,(28,a3)                      /* D7 = 1: exec ok */

 /* Drain Port 47 for "A53R" report handle from /tmp/dp/a53send */
 mov 25,d3
33:
 mov 47,d0
 mov sp,a0
 add 20,a0
 mov 24,d1
 call a53_isc_poll,[d2],24
 cmp 0,d0
 bge 34f
 mov 10,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 add -1,d3
 bne 33b
 bra 9f
34:
 mov sp,a0
 add 20,a0
 call a53_isc_attach,[],4
 cmp 0,a0
 bge 345f
 cmp -7,a0
 bge 36f
345:
 mov a0,d0
 cmp 0x80000000,d0
 bcc 346f
 add 0x40000000,d0
346:
 mov d0,a2
 mov (0,a2),d0
 cmp 0x52333541,d0                   /* "A53R" */
 bne 35f
 mov (4,a2),d2
 cmp 460,d2
 bls 347f
 mov 460,d2
347:
 cmp 0,d2
 beq 35f
 mov a2,a0
 add 16,a0
 mov DP_REP_UC,a1
 mov d2,d3
348:
 movbu (0,a0),d0; movbu d0,(0,a1)
 inc a0; inc a1; add -1,d3; bne 348b
 clr d0; movbu d0,(0,a1)
35:
 mov sp,a0
 add 20,a0
 call a53_isc_detach,[],4
36:
 mov sp,a0
 add 20,a0
 call a53_isc_free,[],4
 bra 9f
91:
 mov -21,d1; mov dp_diag_uc,a3; mov d1,(28,a3); bra 9f
92:
 mov -22,d1; mov dp_diag_uc,a3; mov d1,(28,a3); bra 9f
93:
 mov -30,d1; mov dp_diag_uc,a3; mov d1,(28,a3); bra 9f
94:
 mov -40,d1; mov dp_diag_uc,a3; mov d1,(28,a3)
9:
 mov 1,d0
 mov d0,(DP_C1_DONE_UC)
 ret [d2,d3,a2,a3],64

dp_c1_run_cmd:
 mov a0,(8,sp)
 mov d0,(12,sp)
 mov sp,a0
 add 16,a0
 mov 4096,d0
 call a53_isc_alloc,[],4
 cmp 0,d0
 bne 88f
 mov sp,a0
 add 16,a0
 call a53_isc_attach,[],4
 cmp 0,a0
 bge 10f
 cmp -7,a0
 blt 10f
 mov -11,d2
 bra 80f
10:
 mov a0,a1
 mov (8,sp),a2
 mov (12,sp),d3
 cmp 0,d3
 beq 12f
11:
 movbu (0,a2),d0; movbu d0,(0,a1)
 inc a2; inc a1; add -1,d3; bne 11b
12:
 clr d0; movbu d0,(0,a1)
 call FLUSH,[d2,d3],16
 mov sp,a0
 add 16,a0
 call a53_isc_detach,[],4
 cmp 0,d0
 bge 13f
 mov -12,d2
 bra 80f
13:
 clr d0
 mov d0,(4,sp)
 mov 4,d0
 mov 14,d1
 mov sp,a0
 add 16,a0
 mov 24,a1
 call a53_isc_send,[d2],12
 cmp 0,d0
 bge 14f
 mov -13,d2
 bra 80f
14:
 mov 14,d0
 mov 0,a0
 clr d1
 call a53_isc_recv,[],4
 mov d0,d2
80:
 mov sp,a0
 add 16,a0
 call a53_isc_free,[],4
 mov d2,d0
 ret [d2,d3,a2,a3],64
88:
 mov -10,d0
 ret [d2,d3,a2,a3],64

dp_put_str:
1:
 movbu (0,a0),d0
 cmp 0,d0
 beq 2f
 movbu d0,(0,a1)
 inc a0; inc a1; bra 1b
2:
 ret [],0

dp_put_hex8:
 mov 8,d2
 mov d0,d3
 mov dp_hex_tbl,a0
1:
 mov d3,d0
 lsr 28,d0
 and 15,d0
 movbu (d0,a0),d0
 movbu d0,(0,a1)
 inc a1
 asl 4,d3
 add -1,d2
 bne 1b
 ret [d2,d3],16

dp_write_log:
 mov dp_txt_buf,a1
 mov dp_l_hdr,a0; call dp_put_str,[],0
 mov (DP_POOL_ID_UC),d0; call dp_put_hex8,[d2,d3],16
 mov dp_l_d,a0; call dp_put_str,[],0
 mov dp_diag_uc,a2
 mov (0,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (4,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (8,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (12,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (16,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (20,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (24,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (28,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (32,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (36,a2),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (40,a2),d0; call dp_put_hex8,[d2,d3],16
 mov dp_l_left,a0; call dp_put_str,[],0
 mov dp_left_path,a0; call dp_put_str,[],0
 mov dp_l_right,a0; call dp_put_str,[],0
 mov dp_right_path,a0; call dp_put_str,[],0
 mov dp_l_out,a0; call dp_put_str,[],0
 mov dp_out_path,a0; call dp_put_str,[],0
 mov dp_l_rep,a0; call dp_put_str,[],0
 mov DP_REP_UC,a0; call dp_put_str,[],0
 mov dp_l_prof,a0; call dp_put_str,[],0
 mov (DP_PROF_UC + 0),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (DP_PROF_UC + 4),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (DP_PROF_UC + 8),d0; call dp_put_hex8,[d2,d3],16
 mov ' ',d0; movbu d0,(a1); inc a1
 mov (DP_PROF_UC + 12),d0; call dp_put_hex8,[d2,d3],16
 mov dp_l_end,a0; call dp_put_str,[],0
 mov a1,d0
 mov dp_txt_buf,a0
 sub a0,d0
 mov d0,(20,sp)
 mov dp_log_path,a0
 mov dp_mw,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 beq 9f
 mov a0,a2
 mov dp_txt_buf,a0
 mov 1,d0
 mov (20,sp),d1
 mov a2,a1
 call fwrite,[d2,d3,a2,a3],24
 mov a2,a0
 call OS_FCLOSE,[d2,a2,a3],16
9:
 ret [d2,d3,a2,a3],48

/* =========================================================================
 * State & Buffers in Section 6 (uncached +0x40000000 aliases for cross-core)
 * ========================================================================= */
 .balign 4
dp_vars:
dp_dat_checked: .long 0
dp_dat_ok:      .long 0
dp_armed:       .long 0
dp_last_dir:    .long 0
dp_last_num:    .long 0
dp_own_dir:     .long 0
dp_own_num:     .long 0
dp_settle:      .long 0
dp_have_left:   .long 0
dp_pw_state:    .long 0
dp_a53_loaded:  .long 0
dp_pool_id:     .long 10
dp_pool_cur:    .long 0
dp_cmd_buf:     .long 0
dp_dat_buf:     .long 0
dp_dat_len:     .long 0
dp_c1_done:     .long 0
dp_dcf_seq:     .long 9000
dp_pair_seq:    .long 0
dp_predec_seq:  .long 0
dp_prewarm_cnt: .long 0
dp_prewarm_fail:.long 0
dp_c1_warm_only:.long 0
dp_rpc_ui_st:   .long 0
dp_rpc_target_us:.long 0
dp_done_ticks:  .long 0
dp_done_err:    .long 0
dp_prev_ready:  .long 0
dp_done_prev:   .long 0

 .set DP_DAT_CHECKED_UC, dp_dat_checked+0x40000000
 .set DP_DAT_OK_UC,      dp_dat_ok+0x40000000
 .set DP_ARMED_UC,       dp_armed+0x40000000
 .set DP_LAST_DIR_UC,    dp_last_dir+0x40000000
 .set DP_LAST_NUM_UC,    dp_last_num+0x40000000
 .set DP_OWN_DIR_UC,     dp_own_dir+0x40000000
 .set DP_OWN_NUM_UC,     dp_own_num+0x40000000
 .set DP_SETTLE_UC,      dp_settle+0x40000000
 .set DP_HAVE_LEFT_UC,   dp_have_left+0x40000000
 .set DP_PW_STATE_UC,    dp_pw_state+0x40000000
 .set DP_A53_LOADED_UC,  dp_a53_loaded+0x40000000
 .set DP_POOL_ID_UC,     dp_pool_id+0x40000000
 .set DP_POOL_CUR_UC,    dp_pool_cur+0x40000000
 .set DP_CMD_BUF_UC,     dp_cmd_buf+0x40000000
 .set DP_DAT_BUF_UC,     dp_dat_buf+0x40000000
 .set DP_DAT_LEN_UC,     dp_dat_len+0x40000000
 .set DP_C1_DONE_UC,     dp_c1_done+0x40000000
 .set DP_DCF_SEQ_UC,     dp_dcf_seq+0x40000000
 .set DP_PAIR_SEQ_UC,    dp_pair_seq+0x40000000
 .set DP_PREDEC_SEQ_UC,  dp_predec_seq+0x40000000
 .set DP_PREWARM_CNT_UC, dp_prewarm_cnt+0x40000000
 .set DP_PREWARM_FAIL_UC,dp_prewarm_fail+0x40000000
 .set DP_C1_WARM_ONLY_UC,dp_c1_warm_only+0x40000000
 .set DP_RPC_UI_ST_UC,   dp_rpc_ui_st+0x40000000
 .set DP_RPC_TARGET_US_UC,dp_rpc_target_us+0x40000000
 .set DP_DONE_TICKS_UC,  dp_done_ticks+0x40000000
 .set DP_DONE_ERR_UC,    dp_done_err+0x40000000
 .set DP_PREV_READY_UC,  dp_prev_ready+0x40000000
 .global dp_prev_ready
 .set DP_DONE_PREV_UC,   dp_done_prev+0x40000000
 .global dp_done_prev

 .balign 4
dp_dcf_req:     .space 64
dp_left_path:   .space 40
dp_right_path:  .space 40
dp_out_path:    .space 40
dp_cand_path:   .space 40
dp_hdr2:        .space 4
 .set dp_hdr2_uc, dp_hdr2+0x40000000
 .balign 64
dp_diag:        .space 64
dp_prof:        .space 16
dp_rep_buf:     .space 512
dp_txt_buf:     .space 1024
 .set dp_diag_uc, dp_diag+0x40000000
 .set DP_PROF_UC, dp_prof+0x40000000
 .set DP_REP_UC,  dp_rep_buf+0x40000000

dp_wkn:         .asciz "dpwk"
dp_pool_name:   .asciz "dpraw"
dp_mrd:         .asciz "rd"
dp_mr:          .asciz "r"
dp_mwd:         .asciz "wd"
dp_mw:          .asciz "w"
dp_hex_tbl:     .ascii "0123456789abcdef"
dp_dat_path:    .asciz "C:\\DIPTYCH\\DIPTA53.DAT"
dp_log_path:    .asciz "C:\\DIPTYCH\\DIPTLOG.TXT"
dp_l_hdr:       .asciz "DIPTA53 v5.4 pid="
dp_l_d:         .asciz "\nD0..10="
dp_l_left:      .asciz "\nL="
dp_l_right:     .asciz "\nR="
dp_l_out:       .asciz "\nOUT="
dp_l_rep:       .asciz "\nREP="
dp_l_prof:      .asciz "\nPROF_US="
dp_l_end:       .asciz "\n---END---\n"
dp_hdr_echo:    .asciz ":cc echo -n '"
dp_ftr_first:   .asciz "' >/tmp/dp.s"
dp_ftr_app:     .asciz "' >>/tmp/dp.s"
dp_exec_pre:    .asciz ":cc rm -rf /tmp/dp && mkdir /tmp/dp && tr jkvw '\\045\\047\\012\\134' </tmp/dp.s >/tmp/dp.uu && uudecode /tmp/dp.uu && zcat /tmp/dp.gz | tar -xf - -C /tmp/dp && /tmp/dp/a53dipt64 "
dp_exec_warmonly:.asciz ":cc rm -rf /tmp/dp && mkdir /tmp/dp && tr jkvw '\\045\\047\\012\\134' </tmp/dp.s >/tmp/dp.uu && uudecode /tmp/dp.uu && zcat /tmp/dp.gz | tar -xf - -C /tmp/dp && /tmp/dp/a53dipt64 --warm >/tmp/dp_rep.txt 2>&1; /tmp/dp/a53send /tmp/dp_rep.txt"
dp_exec_warm:   .asciz ":cc /tmp/dp/a53dipt64 "
dp_exec_post:   .asciz " 03000000 >/tmp/dp_rep.txt 2>&1; /tmp/dp/a53send /tmp/dp_rep.txt"

 .balign 64
dp_ctrl_stage:  .space 256
dp_cmd_stage:   .space 4096
 .balign 512
dp_xfer_buf:    .space 131072
 .set dp_ctrl_uc, dp_ctrl_stage+0x40000000
 .set dp_xfer_uc, dp_xfer_buf+0x40000000
 .balign 4

 .include "dp_osd.inc"
