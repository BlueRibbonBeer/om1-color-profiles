/* CCWheel-B (OM-1 II ported base lineage):
   12-zone multi-color saturation editing + native C3D 12-zone OpenVG polygon wheel
   on the stock Color Creator screen (111 = 21).
   0x60463765 (LV ISP node handle accessor) is intentionally left stock so Live View
   receives real node 11 rather than stock 1-color node 9.
*/

        .section .hookC3DAllow,"ax"
        .globl  hookC3DAllow
hookC3DAllow:
.ifdef TARGET_E143
        jmp     cave_c3d_allow
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
.else
        clr     d1
        extbu   d0
        cmp     2,d0
        bls     1f
        cmp     9,d0
        bne     2f
1:
        mov     1,d1
2:
        mov     d1,d0
        exthu   d0
        retf    [],0
        nop
        nop
        nop
.endif

        .section .hookVDPack,"ax"
        .globl  hookVDPack
hookVDPack:
        jmp     cave_vdpack
        nop
        nop
        nop
        nop
        nop

        .section .hookVDPack2,"ax"
        .globl  hookVDPack2
hookVDPack2:
        jmp     cave_vdpack2
        nop
        nop
        nop
        nop
        nop

        .section .hookStrokePaint,"ax"
        .globl  hookStrokePaint
hookStrokePaint:
        jmp     cave_stroke_paint
        nop
        nop
        nop
        nop
        nop
        nop
        nop

        .section .hookP,"ax"
        .globl  hookP
hookP:
        jmp     cave_pack
        nop

        .section .hookM,"ax"
        .globl  hookM
hookM:
        jmp     cave_mod
        nop

        .section .hookS,"ax"
        .globl  hookS
hookS:
        jmp     cave_set

        .section .hookG,"ax"
        .globl  hookG
hookG:
        jmp     cave_get
        nop

        .section .hookWDec,"ax"
        .globl  hookWDec
hookWDec:
        jmp     cave_wdec

        .section .hookWInc,"ax"
        .globl  hookWInc
hookWInc:
        jmp     cave_winc

        .section .hookLVZones,"ax"
        .globl  hookLVZones
hookLVZones:
        jmp     cave_lvzones
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop

        .section .hookReset,"ax"
        .globl  hookReset
hookReset:
        jmp     cave_reset

        .section .text,"ax"
        .globl  cave_vdpack
        .globl  cave_vdpack2
        .globl  vd_fill_13
        .globl  cave_stroke_paint
        .globl  cave_pack
        .globl  cave_mod
        .globl  cave_set
        .globl  cave_get
        .globl  cave_get_spoof
        .globl  hydrate_from_63210
        .globl  get_plain
        .globl  cave_wdec
        .globl  cave_winc
        .globl  cave_lvzones
        .globl  cave_reset
        .globl  w_sync_615_616
        .globl  cc2_sync
        .globl  cc2_fill
        .globl  cc2_push
        .globl  slot2_id_tab
        .globl  cm_guard
        .globl  cm_armed
        .globl  cm_node11
        .globl  cm_zones

.ifdef TARGET_E143
cave_c3d_allow:
        clr     d1
        extbu   d0
        cmp     2,d0
        bls     1f
        cmp     9,d0
        bne     2f
1:
        mov     1,d1
2:
        mov     d1,d0
        exthu   d0
        retf    [],0
.endif

/* ---- VARIOUS_DRAW case 0 packers: 12 clamped zones + cursor (1..12) ---- */
cave_vdpack:
        movm    [d2,d3,a2,a3],(sp)
        add     -4,sp                   /* reserve (0,sp) word for call MDR */
        mov     sp,a0
.ifdef TARGET_E143
        add     208,a0                  /* (sp_orig - 20) + 208 = sp_orig + 188 */
.else
        add     116,a0                  /* (sp_orig - 20) + 116 = sp_orig + 96 */
.endif
        call    vd_fill_13,[],4
        add     4,sp
        movm    (sp),[d2,d3,a2,a3]
        mov     sp,a0
.ifdef TARGET_E143
        add     188,a0
.else
        add     96,a0
.endif
        jmp     vd_cont

cave_vdpack2:
        movm    [d2,d3,a2,a3],(sp)
        add     -4,sp                   /* reserve (0,sp) word for call MDR */
        mov     sp,a0
.ifdef TARGET_E143
        add     56,a0                   /* (sp_orig - 20) + 56 = sp_orig + 36 */
.else
        add     64,a0                   /* (sp_orig - 20) + 64 = sp_orig + 44 */
.endif
        call    vd_fill_13,[],4
        add     4,sp
        movm    (sp),[d2,d3,a2,a3]
        mov     sp,a3
.ifdef TARGET_E143
        add     36,a3
.else
        add     44,a3
.endif
        jmp     vd2_cont

/* vd_fill_13: a0 = 13-byte destination buffer ({zones[0..11], cursor(1..12)}). */
vd_fill_13:
        movm    [d2,d3,a2,a3],(sp)
        add     -8,sp
        mov     a0,(4,sp)
        clr     d2
vd_loop:
        cmp     12,d2
        bcc     vd_cursor
        mov     d2,a0
        add     909,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        exth    d0
        cmp     -5,d0
        bge     1f
        mov     -5,d0
        bra     2f
1:
        cmp     5,d0
        ble     2f
        mov     5,d0
2:
        mov     (4,sp),a0
        movbu   d0,(d2,a0)
        inc     d2
        bra     vd_loop
vd_cursor:
        mov     615,d0
        call    getter,[],4
        cmp     11,d0
        bls     2f
        cmp     29,d0
        bls     1f
        clr     d0
        bra     2f
1:
        asl2    d0
        mov     10,d1
        ext     d0
        div     d1,d0
2:
        inc     d0                      /* 1..12 */
        mov     (4,sp),a0
        movbu   d0,(12,a0)
        add     8,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* ---- active polygon stroke paint (replaces black RGBA at 0x61046648 with gray) ---- */
cave_stroke_paint:
        mov     0x3f59999a,d1           /* A = 0.85f */
        mov     d1,(4,sp)
        mov     0x3f19999a,d1           /* R = 0.60f (gray) */
        mov     d1,a0                   /* G = 0.60f */
        mov     a0,a1                   /* B = 0.60f */
        jmp     stroke_paint_cont

/* ---- the request packer: enters with a2 = object + 37689, (12,sp) = request, (20,sp) = object ---- */
cave_pack:
        movbu   (a2),d0
        cmp     11,d0
        bne     1f
        jmp     pack_copy
1:
        cmp     9,d0
        bne     2f
        jmp     3f
2:
        jmp     pack_next
3:
        movm    [d2,d3,a2,a3],(sp)
        add     -20,sp
        mov     d0,(4,sp)
        mov     d1,(8,sp)
        mov     a0,(12,sp)
        mov     a1,(16,sp)
        mov     (cm_node11),d0
        cmp     0,d0
        beq     cp_out
        mov     (48,sp),a0              /* request block */
        call    cc2_fill,[],4
cp_out:
        mov     (4,sp),d0
        mov     (8,sp),d1
        mov     (12,sp),a0
        mov     (16,sp),a1
        add     20,sp
        movm    (sp),[d2,d3,a2,a3]
        jmp     pack_next

/* cc2_fill: a0 = request block. Type code 9 (Color Creator 2, set 1) and the 12 zone settings. */
cc2_fill:
        movm    [d2,d3,a2,a3],(sp)
        add     -12,sp
        mov     a0,(8,sp)
        add     252,a0
        mov     a0,(4,sp)
        clr     d2
cf_loop:
        cmp     12,d2
        bcc     cf_out
        mov     d2,a0
        add     909,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        exth    d0
        cmp     -5,d0
        bge     1f
        mov     -5,d0
        bra     2f
1:
        cmp     5,d0
        ble     2f
        mov     5,d0
2:
        mov     (4,sp),a1
        movbu   d0,(d2,a1)
        inc     d2
        bra     cf_loop
cf_out:
        mov     (8,sp),a0
        mov     9,d0
        movbu   d0,(247,a0)
        add     12,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* ---- the settings-being-modified handler: enters with d0 = setting, d1 = val, a0, a1 ---- */
cave_mod:
        mov     a1,(12,sp)              /* the four replaced instructions */
        mov     d1,d3
        mov     a0,a3
        mov     d0,a2
        cmp     615,d0
        beq     1f
        cmp     616,d0
        beq     1f
        cmp     111,d0
        bne     mod_back
1:
        mov     (cm_guard),d0
        cmp     0,d0
        bne     mod_back
        mov     1,d0
        mov     d0,(cm_guard)
        movm    [d2,d3,a2,a3],(sp)
        add     -20,sp
        mov     a2,(4,sp)
        mov     d1,(8,sp)
        mov     a0,(12,sp)
        mov     a1,(16,sp)
        mov     a2,d0
        call    cc2_sync,[],4
        mov     d0,(8,sp)               /* d1 := snapped value (unchanged for 111/616) */
        clr     d0
        mov     d0,(cm_guard)
        mov     (4,sp),d0
        mov     (8,sp),d1
        mov     (12,sp),a0
        mov     (16,sp),a1
        add     20,sp
        movm    (sp),[d2,d3,a2,a3]
        mov     d1,d3                   /* mod_next commits d3 to 0x60ae188e */
mod_back:
        jmp     mod_next

/* cc2_sync: d0 = setting being written, d1 = its new value. */
cc2_sync:
        movm    [d2,d3,a2,a3],(sp)
        add     -16,sp
        mov     d0,(8,sp)
        mov     d1,(12,sp)
        cmp     111,d0
        beq     cs_mode
        cmp     615,d0
        beq     cs_gate
        cmp     616,d0
        beq     cs_gate
        bra     cs_out
cs_gate:
        mov     (cm_armed),d0
        cmp     0,d0
        bne     cs_dispatch
        mov     111,d0
        call    getter,[],4
        cmp     21,d0
        bne     cs_out
        mov     1,d0
        mov     d0,(cm_armed)
        call    cs_promote_n11,[],4
cs_dispatch:
        mov     (8,sp),d0
        cmp     615,d0
        beq     cs_hue
        /* vivid dial (616): write clamped value to 909+zone and pset(63210, zone) */
        call    cs_zone,[],4            /* -> d3 = zone 0..11 */
        mov     (12,sp),d0
        exth    d0
        cmp     -5,d0
        bge     1f
        mov     -5,d0
        bra     2f
1:
        cmp     5,d0
        ble     2f
        mov     5,d0
2:
        mov     d0,(4,sp)
        mov     d3,a0
        add     909,a0
        mov     (4,sp),a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        call    cs_zone,[],4
        mov     (4,sp),d0
        mov     cm_zones,a0
        movbu   d0,(d3,a0)
        mov     d3,d1
        mov     63210,d0
        mov     (4,sp),a1
        mov     0,a0
        call    pset,[d2,d3,a2,a3],40
        bra     cs_out
cs_hue:                                 /* hue dial (615): snap-wrap to 0..11 -> sync 616 */
        mov     (12,sp),d0
        cmp     11,d0
        bls     1f                      /* already 0..11 */
        cmp     19,d0
        bls     2f                      /* wrapped past 11 (12..19) */
        cmp     29,d0
        bls     3f                      /* wrapped below 0 (20..29) */
        clr     d0
        bra     1f
2:
        add     -12,d0
        bra     1f
3:
        add     -18,d0
1:
        mov     d0,(12,sp)
        mov     d0,d3
        call    cs_sync616,[],4
        bra     cs_out
cs_mode:
        mov     (12,sp),d0
        cmp     21,d0
        bne     1f
        mov     1,d0
        mov     d0,(cm_armed)
        mov     615,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        cmp     11,d0
        bls     2f
        cmp     29,d0
        bls     3f
        clr     d0
        bra     4f
3:
        asl2    d0
        mov     10,d1
        ext     d0
        div     d1,d0
4:
        mov     d0,(4,sp)
        mov     615,a0
        mov     d0,a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        mov     (4,sp),d0
2:
        mov     d0,d3
        call    cs_sync616,[],4         /* ensure 616 matches current zone on entry */
        call    cs_promote_n11,[],4
        bra     cs_out
1:
        clr     d0
        mov     d0,(cm_armed)
cs_out:
        mov     (12,sp),d0
        add     16,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* cs_promote_n11: if cm_node11 == 0 and stored node == 9, push 63153/63210 and set node 11. */
cs_promote_n11:
        movm    [d2,d3,a2,a3],(sp)
        add     -4,sp
        mov     (cm_node11),d0
        cmp     0,d0
        bne     1f
        mov     38017,d0
        clr     d1
        mov     0,a0
        call    pget,[d2,d3],12
        and     255,d0
        cmp     9,d0
        bne     1f
        call    cc2_push,[],4
        mov     38017,d0
        clr     d1
        mov     0,a0
        mov     11,a1
        call    pset,[d2,d3,a2,a3],40
        mov     1,d0
        mov     d0,(cm_node11)
1:
        add     4,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* cs_sync616: d3 = zone 0..11 -> clamp(909+d3, -4, +4) -> write 616 if changed. */
cs_sync616:
        movm    [d2,d3,a2,a3],(sp)
        add     -8,sp
        mov     d3,a0
        add     909,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        exth    d0
        cmp     -4,d0
        bge     1f
        mov     -4,d0
        bra     2f
1:
        cmp     3,d0
        ble     2f
        mov     3,d0
2:
        mov     d0,(4,sp)
        mov     616,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        exth    d0
        mov     (4,sp),d1
        cmp     d1,d0
        beq     3f
        mov     616,a0
        mov     (4,sp),a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
3:
        add     8,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* cs_zone: -> d3 = zone (0..11). Keeps 0..11 directly; falls back to hue*4/10 for 12..29. */
cs_zone:
        mov     615,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        cmp     11,d0
        bls     2f
        cmp     29,d0
        bls     1f
        clr     d0
        bra     2f
1:
        asl2    d0
        mov     10,d1
        ext     d0
        div     d1,d0
2:
        mov     d0,d3
        ret     [],4

/* cc2_push: push set=1 (63153) and 12 zones (63210[0..11]). */
cc2_push:
        movm    [d2,d3,a2,a3],(sp)
        add     -8,sp
        mov     63153,d0
        clr     d1
        mov     0,a0
        mov     1,a1
        call    pset,[d2,d3,a2,a3],40
        clr     d2
push_loop:
        cmp     12,d2
        bcc     push_out
        mov     d2,a0
        add     909,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        exth    d0
        cmp     -5,d0
        bge     1f
        mov     -5,d0
        bra     2f
1:
        cmp     5,d0
        ble     2f
        mov     5,d0
2:
        mov     cm_zones,a1
        movbu   d0,(d2,a1)
        mov     d0,a1
        mov     d2,d1
        mov     63210,d0
        mov     d2,(4,sp)
        mov     0,a0
        call    pset,[d2,d3,a2,a3],40
        mov     (4,sp),d2
        inc     d2
        bra     push_loop
push_out:
        add     8,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* ---- the property setter's core: enters with d0 = property, d1 = part, a0 = object, a1 = value ---- */
cave_set:
        mov     a1,a3                   /* the five replaced instructions */
        mov     d1,d2
        mov     d0,d3
        exthu   d2
        mov     a0,a2
        mov     38017,d0
        cmp     d0,d3
        bne     set_back
        cmp     0,d2
        bne     set_back
        mov     a3,d0
        extbu   d0
        cmp     9,d0
        beq     1f
        cmp     11,d0
        beq     set_back
        clr     d0
        mov     d0,(cm_node11)
        mov     d0,(cm_armed)
        bra     set_back
1:
        /* Only 111 == 21 (Color Creator) writes node 9 to 38017 -> auto-promote even at cold boot. */
        mov     (cm_guard),d0
        cmp     0,d0
        beq     4f
        mov     (cm_node11),d0
        cmp     0,d0
        bne     5f
        bra     set_back
4:
        movm    [d2,d3,a2,a3],(sp)
        add     -20,sp
        mov     d0,(4,sp)
        mov     d1,(8,sp)
        mov     a0,(12,sp)
        mov     a1,(16,sp)
        mov     1,d0
        mov     d0,(cm_guard)
        mov     d0,(cm_armed)
        call    cc2_push,[],4
        mov     1,d0
        mov     d0,(cm_node11)
        clr     d0
        mov     d0,(cm_guard)
        mov     (4,sp),d0
        mov     (8,sp),d1
        mov     (12,sp),a0
        mov     (16,sp),a1
        add     20,sp
        movm    (sp),[d2,d3,a2,a3]
5:
        mov     11,a3
        mov     a3,a1
set_back:
        jmp     set_next

/* =========================================================================
 *  cave_wdec / cave_winc / w_sync_615_616
 *  Runs before spinbox dec (0x611a4a6f) / inc (0x611a4ae6) body so the
 *  cached cursor in *(u16*)(widget+94) never drifts away from live DB
 *  state on sub-dial (615) or main-dial (616) edits.
 * ========================================================================= */
cave_wdec:
        movm    [d2,d3,a2,a3],(sp)
        add     -4,sp
        call    w_sync_615_616,[],4
        jmp     wdec_next

cave_winc:
        movm    [d2,d3,a2,a3],(sp)
        add     -8,sp
        call    w_sync_615_616,[],4
        jmp     winc_next

w_sync_615_616:
        mov     a0,a2
        mov     80,a1
        add     a2,a1
        movhu   (a1),d0
        cmp     615,d0
        beq     .Lws_615
        cmp     616,d0
        bne     .Lws_done
.Lws_616:
        call    getter,[],4
        exth    d0
        cmp     -4,d0
        bge     1f
        mov     -4,d0
        bra     2f
1:
        cmp     3,d0
        ble     2f
        mov     3,d0
2:
        mov     (108,a2),a1
        cmp     0,a1
        beq     .Lws_done
        mov     92,a0
        add     a2,a0
        movhu   (a0),d1
        clr     d2
3:
        cmp     d1,d2
        bge     .Lws_done
        mov     (a1),d3
        cmp     d0,d3
        beq     4f
        add     4,a1
        inc     d2
        bra     3b
4:
        mov     94,a0
        add     a2,a0
        movhu   d2,(a0)
        bra     .Lws_done
.Lws_615:
        call    getter,[],4
        exth    d0
        cmp     0,d0
        bge     1f
        clr     d0
        bra     2f
1:
        cmp     11,d0
        ble     2f
        mov     11,d0
2:
        mov     92,a0
        add     a2,a0
        mov     12,d1
        movhu   d1,(a0)
        mov     94,a0
        add     a2,a0
        movhu   d0,(a0)
.Lws_done:
        mov     a2,a0
        ret     [],4

/* ---- property getter: spoof 11 -> 9 only for UI wrapper 0x6040c4c0 and auto-hydrate on cold boot ---- */
cave_get:
        mov     38017,d2
        cmp     d2,d0
        bne     get_plain
        cmp     0,d1
        bne     get_plain
        mov     (12,sp),d3
.ifdef TARGET_E143
        mov     0x6041029c,d2
.else
        mov     0x6040c4c9,d2
.endif
        cmp     d2,d3
        bne     get_plain
cave_get_spoof:
        add     -8,sp
        mov     d1,d3
        mov     d0,d2
        cmp     0,a0
        bne     1f
        exthu   d0
        call    pfind,[d2],20
        cmp     0,a0
        bne     2f
        clr     d0
        bra     cgs_ret
1:
        exthu   d2
        exthu   d3
        mov     d3,d1
        mov     d2,d0
        call    pread,[d2,d3],12
        bra     3f
2:
        mov     (4,a0),a0
        exthu   d2
        exthu   d3
        mov     d3,d1
        mov     d2,d0
        call    pread,[d2,d3],12
3:
        cmp     11,d0
        beq     cgs_is11
        cmp     9,d0
        beq     cgs_is9
cgs_ret:
        add     8,sp
        ret     [d2,d3],12
cgs_is11:
        mov     (cm_node11),d2
        cmp     0,d2
        bne     cgs_ret9
        call    hydrate_from_63210,[],4
        mov     1,d2
        mov     d2,(cm_armed)
        mov     d2,(cm_node11)
cgs_ret9:
        mov     9,d0
        bra     cgs_ret
cgs_is9:
        mov     (cm_node11),d2
        cmp     0,d2
        bne     cgs_ret9
        mov     (cm_guard),d2
        cmp     0,d2
        bne     cgs_ret9
        mov     1,d2
        mov     d2,(cm_guard)
        call    hydrate_from_63210,[],4
        mov     63153,d0
        clr     d1
        mov     0,a0
        mov     1,a1
        call    pset,[d2,d3,a2,a3],40
        mov     38017,d0
        clr     d1
        mov     0,a0
        mov     11,a1
        call    pset,[d2,d3,a2,a3],40
        mov     1,d2
        mov     d2,(cm_armed)
        mov     d2,(cm_node11)
        clr     d2
        mov     d2,(cm_guard)
        bra     cgs_ret9

/* hydrate_from_63210: read 63210[0..11] from DB -> clamp -5..+5 -> cm_zones[0..11]. Preserves a2,a3. */
hydrate_from_63210:
        movm    [d2,d3,a2,a3],(sp)
        add     -4,sp
        mov     63210,d0
        call    pfind,[d2],20
        cmp     0,a0
        beq     hy_zero
        mov     (4,a0),a2
        mov     cm_zones,a3
        clr     d2
hy_loop:
        cmp     12,d2
        bcc     hy_out
        mov     63210,d0
        mov     d2,d1
        mov     a2,a0
        call    pread,[d2,d3],12
        exth    d0
        cmp     -5,d0
        bge     1f
        mov     -5,d0
        bra     2f
1:
        cmp     5,d0
        ble     2f
        mov     5,d0
2:
        movbu   d0,(d2,a3)
        inc     d2
        bra     hy_loop
hy_zero:
        mov     cm_zones,a3
        clr     d0
        clr     d2
hy_zloop:
        cmp     12,d2
        bcc     hy_out
        movbu   d0,(d2,a3)
        inc     d2
        bra     hy_zloop
hy_out:
        add     4,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

get_plain:
        mov     d1,d3                   /* four replaced instructions */
        mov     d0,d2
        cmp     0,a0
        bne     1f
        jmp     get_a
1:
        jmp     get_b

/* ---- LV 2948B packet 12-zone filler: a0 = pkt+152+2495; preserves a2, sp ---- */
cave_lvzones:
        mov     (cm_node11),d0
        cmp     0,d0
        beq     lvz_zero
        mov     cm_zones,a1
        clr     d2
lvz_copy:
        movbu   (d2,a1),d0
        movbu   d0,(d2,a0)
        inc     d2
        cmp     12,d2
        bcs     lvz_copy
        jmp     lvz_cont
lvz_zero:
        clr     d1
        clr     d2
lvz_zloop:
        movbu   d1,(d2,a0)
        inc     d2
        cmp     12,d2
        bcs     lvz_zloop
        jmp     lvz_cont

/* ---- Color Creator long-press OK reset (0x611a91b2): zero all 12 zones (909..920, cm_zones, 63210) ---- */
cave_reset:
        movm    [d2,d3,a2,a3],(sp)      /* replaced 5 bytes (0x611a91b2..0x611a91b6) */
        add     -16,sp
        mov     36926,d2                /* 0x903e = long-press OK */
        cmp     d2,d0
        bne     rst_back
        mov     80,a2
        add     a0,a2
        movhu   (a2),d2
        cmp     615,d2                  /* run once per long-press (on widget 615 before 615/616 commit) */
        bne     rst_back
        add     -24,sp
        mov     d0,(4,sp)
        mov     d1,(8,sp)
        mov     a0,(12,sp)
        mov     a1,(16,sp)
        clr     d2
rst_zloop:
        cmp     12,d2
        bcc     rst_push
        mov     d2,(20,sp)
        mov     d2,a0
        add     909,a0
        mov     0,a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        mov     (20,sp),d2
        inc     d2
        bra     rst_zloop
rst_push:
        call    cc2_push,[],4
        mov     (4,sp),d0
        mov     (8,sp),d1
        mov     (12,sp),a0
        mov     (16,sp),a1
        add     24,sp
rst_back:
        jmp     reset_next

        .balign 4
/* C3D slot 2 image ID mapping table (26 x {u32 id, u32 (atlas<<16)|rect}) -> atlas 0 */
slot2_id_tab:
        .long   350, 4                  /* CC1 wheel ring 232x232 */
        .long   351, 3                  /* 16x16 vertex dot 0 */
        .long   352, 3                  /* vertex dot 1 */
        .long   353, 3                  /* vertex dot 2 */
        .long   354, 3                  /* vertex dot 3 */
        .long   355, 3                  /* vertex dot 4 */
        .long   356, 3                  /* vertex dot 5 */
        .long   357, 3                  /* vertex dot 6 */
        .long   358, 3                  /* vertex dot 7 */
        .long   359, 3                  /* vertex dot 8 */
        .long   360, 3                  /* vertex dot 9 */
        .long   361, 3                  /* vertex dot 10 */
        .long   362, 3                  /* vertex dot 11 */
        .long   363, 5                  /* 32x32 colored cursor dot 0 */
        .long   364, 6                  /* colored cursor dot 1 */
        .long   365, 8                  /* colored cursor dot 2 */
        .long   366, 9                  /* colored cursor dot 3 */
        .long   367, 11                 /* colored cursor dot 4 */
        .long   368, 12                 /* colored cursor dot 5 */
        .long   369, 14                 /* colored cursor dot 6 */
        .long   370, 15                 /* colored cursor dot 7 */
        .long   371, 17                 /* colored cursor dot 8 */
        .long   372, 18                 /* colored cursor dot 9 */
        .long   373, 20                 /* colored cursor dot 10 */
        .long   374, 21                 /* colored cursor dot 11 */
        .long   375, 3                  /* 16x16 axis tick dot */

cm_guard:
        .long   0
cm_armed:
        .long   0
cm_node11:
        .long   0
cm_zones:
        .byte   0,0,0,0,0,0,0,0,0,0,0,0
