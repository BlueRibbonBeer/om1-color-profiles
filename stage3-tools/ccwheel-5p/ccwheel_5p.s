/* CCWheel-5P (OM-1 II ported base lineage):
   5 independent 12-zone color profiles (21 Color Creator, 54..56 Color Profile 1..3, 57 Myset4)
   with per-profile Sharpness (7) and Contrast (8), 1.5x C3D OpenVG wheel, and NVRAM persistence.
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

        .section .hookRefresh,"ax"
        .globl  hookRefresh
hookRefresh:
        call    cave_refresh,[d2,a2],12

        .section .hookPostWrite,"ax"
        .globl  hookPostWrite
hookPostWrite:
        jmp     cave_post_write
        nop

        .section .hookCtor5028,"ax"
        .globl  hookCtor5028
hookCtor5028:
        jmp     cave_ctor5028
        nop
        nop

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
        .globl  get_plain
        .globl  cave_wdec
        .globl  cave_winc
        .globl  cave_lvzones
        .globl  cave_reset
        .globl  cave_refresh
        .globl  cave_post_write
        .globl  cb_profile
        .globl  cave_ctor5028
        .globl  stub_color5p
        .globl  get_active_slot
        .globl  mode_to_slot
        .globl  slot_zone_sid
        .globl  hydrate_active_slot
        .globl  w_sync_615_616
        .globl  cc2_sync
        .globl  cc2_fill
        .globl  cc2_push
        .globl  cc2_push_cur
        .globl  slot_sids
        .globl  slot_sharp
        .globl  slot_contrast
        .globl  list_color5p
        .globl  pw_ids
        .globl  slot2_id_tab
        .globl  cm_guard
        .globl  cm_armed
        .globl  cm_node11
        .globl  cm_zones

/* ---- Active profile slot helpers ---- */
/* get_active_slot() -> d0 = 0..4 (via reader(902) & reader(967), recursion-free):
     21 -> (902=1, 967=0) -> slot 0
     54 -> (902=2, 967=0) -> slot 1
     55 -> (902=3, 967=0) -> slot 2
     56 -> (902=1, 967=1) -> slot 3
     57 -> (902=2, 967=1) -> slot 4 */
get_active_slot:
        movm    [d2,d3,a2,a3],(sp)
        add     -4,sp
        mov     902,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        mov     d0,d2                   /* d2 = reader(902) */
        mov     967,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        cmp     1,d0
        beq     gas_grp1
        cmp     2,d2
        beq     gas_s1
        cmp     3,d2
        beq     gas_s2
        clr     d0
        bra     gas_ret
gas_s1:
        mov     1,d0
        bra     gas_ret
gas_s2:
        mov     2,d0
        bra     gas_ret
gas_grp1:
        cmp     1,d2
        beq     gas_s3
        cmp     2,d2
        beq     gas_s4
        clr     d0
        bra     gas_ret
gas_s3:
        mov     3,d0
        bra     gas_ret
gas_s4:
        mov     4,d0
gas_ret:
        add     4,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* mode_to_slot(d0 = ui 111) -> d0 = 0..4, or -1 if not one of the 5 color profiles */
mode_to_slot:
        cmp     21,d0
        beq     mts_0
        add     -54,d0
        cmp     3,d0
        bhi     mts_bad
        inc     d0
        ret     [],4
mts_0:
        clr     d0
        ret     [],4
mts_bad:
        mov     -1,d0
        ret     [],4

/* slot_zone_sid(d0 = slot 0..4, d1 = zone 0..11) -> a0 = storage setting id */
slot_zone_sid:
        mov     d0,a0
        add     d0,d0
        add     a0,d0                   /* d0 = slot * 3 */
        asl     3,d0                    /* d0 = slot * 24 */
        add     d1,d1                   /* d1 = zone * 2 */
        add     d1,d0
        mov     slot_sids,a0
        add     d0,a0
        movhu   (a0),d0
        mov     d0,a0
        ret     [],4

/* ---- PM left-bar row stub & 5028 ctor guard ---- */
stub_color5p:
        mov     list_color5p,a3
        mov     4,d0
        jmp     pm_row_cont

cave_ctor5028:
        mov     (a3),d0
        cmp     21,d0
        beq     1f
        add     -54,d0
        cmp     3,d0
        bls     1f
        call    get_client,[],4
        jmp     ctor5028_cont
1:
        jmp     ctor5028_skip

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
        add     -12,sp
        mov     a0,(4,sp)
        call    get_active_slot,[],4
        mov     d0,(8,sp)
        clr     d2
vd_loop:
        cmp     12,d2
        bcc     vd_cursor
        mov     (8,sp),d0
        mov     d2,d1
        call    slot_zone_sid,[],4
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
        add     12,sp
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

/* cc2_fill: a0 = request block. Type code 9 (Color Creator 2, set 1) and active slot's 12 zones. */
cc2_fill:
        movm    [d2,d3,a2,a3],(sp)
        add     -16,sp
        mov     a0,(8,sp)
        add     252,a0
        mov     a0,(4,sp)
        call    get_active_slot,[],4
        mov     d0,(12,sp)
        clr     d2
cf_loop:
        cmp     12,d2
        bcc     cf_out
        mov     (12,sp),d0
        mov     d2,d1
        call    slot_zone_sid,[],4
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
        add     16,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* ---- the settings-being-modified handler: enters with d0 = setting, d1 = val, a0, a1 ---- */
cave_mod:
        mov     a1,(12,sp)              /* the four replaced instructions */
        mov     d1,d3
        mov     a0,a3
        mov     d0,a2
        cmp     111,d0
        bne     mod_chk
        cmp     21,d1
        bne     mod_chk
        /* Drop spurious SetSetting(111, 21) sent by 5028 wheel while in 54..57 (slot 1..4). */
        movm    [d2,d3,a2,a3],(sp)
        add     -20,sp
        mov     d0,(4,sp)
        mov     d1,(8,sp)
        mov     a0,(12,sp)
        mov     a1,(16,sp)
        call    get_active_slot,[],4
        cmp     0,d0
        bne     mod_drop_21
        mov     (4,sp),d0
        mov     (8,sp),d1
        mov     (12,sp),a0
        mov     (16,sp),a1
        add     20,sp
        movm    (sp),[d2,d3,a2,a3]
        bra     mod_chk
mod_drop_21:
        add     20,sp
        movm    (sp),[d2,d3,a2,a3]
        jmp     mod_ret
mod_chk:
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
        add     -20,sp                  /* (4): tmp, (8): sid, (12): val, (16): slot */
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
        call    mode_to_slot,[],4
        cmp     0,d0
        blt     cs_out
        mov     d0,(16,sp)
        mov     1,d0
        mov     d0,(cm_armed)
        mov     (16,sp),d0
        call    cc2_push,[],4
        call    cs_promote_n11,[],4
cs_dispatch:
        mov     (8,sp),d0
        cmp     615,d0
        beq     cs_hue
        /* vivid dial (616): write clamped value to slot_sids[slot][zone] and pset(63210, zone) */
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
        call    get_active_slot,[],4
        mov     d3,d1
        call    slot_zone_sid,[],4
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
        bls     1f
        cmp     19,d0
        bls     2f
        cmp     29,d0
        bls     3f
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
        call    get_active_slot,[],4
        call    cs_sync616,[],4
        bra     cs_out
cs_mode:
        mov     (12,sp),d0
        call    mode_to_slot,[],4
        cmp     0,d0
        blt     1f
        mov     d0,(16,sp)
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
        mov     (16,sp),d0
        call    cs_sync616,[],4
        mov     (16,sp),d0
        call    cc2_push,[],4           /* always push target slot when switching profiles */
        call    cs_promote_n11,[],4
        bra     cs_out
1:
        clr     d0
        mov     d0,(cm_armed)
cs_out:
        mov     (12,sp),d0
        add     20,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* cs_promote_n11: if cm_node11 == 0 and stored node == 9, set 38017 := 11 and cm_node11 := 1. */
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

/* cs_sync616: d0 = slot 0..4, d3 = zone 0..11 -> clamp(slot_sids[slot][zone], -4, +3) -> write 616 if changed. */
cs_sync616:
        movm    [d2,d3,a2,a3],(sp)
        add     -8,sp
        mov     d3,d1
        call    slot_zone_sid,[],4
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

/* cc2_push_cur: read active slot via 902/967 and call cc2_push(slot). */
cc2_push_cur:
        add     -4,sp
        call    get_active_slot,[],4
        call    cc2_push,[],4
        add     4,sp
        ret     [],4

/* cc2_push(d0 = slot 0..4): push 12 zones (63210[0..11], cm_zones[0..11]). Never overwrite 63153 (902)! */
cc2_push:
        movm    [d2,d3,a2,a3],(sp)
        add     -12,sp                  /* (4): saved d2, (8): slot */
        mov     d0,(8,sp)
        clr     d2
push_loop:
        cmp     12,d2
        bcc     push_out
        mov     d2,(4,sp)
        mov     (8,sp),d0
        mov     d2,d1
        call    slot_zone_sid,[],4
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
        mov     (4,sp),d2
        mov     cm_zones,a1
        movbu   d0,(d2,a1)
        mov     d0,a1
        mov     d2,d1
        mov     63210,d0
        mov     0,a0
        call    pset,[d2,d3,a2,a3],40
        mov     (4,sp),d2
        inc     d2
        bra     push_loop
push_out:
        add     12,sp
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
        /* Only color profiles (raw 111=9) write node 9 to 38017 -> auto-promote even at cold boot. */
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
        call    cc2_push_cur,[],4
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

/* ---- property getter: spoof 11 -> 9 only for UI wrapper 0x6040c4c0 and auto-hydrate active slot ---- */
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
        mov     (cm_guard),d2
        cmp     0,d2
        bne     cgs_ret9
        mov     1,d2
        mov     d2,(cm_guard)
        call    hydrate_active_slot,[],4
        mov     1,d2
        mov     d2,(cm_armed)
        mov     d2,(cm_node11)
        clr     d2
        mov     d2,(cm_guard)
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
        call    hydrate_active_slot,[],4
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

/* hydrate_active_slot: push active slot 12 zones + Sharpness (7) + Contrast (8). Preserves a2,a3. */
hydrate_active_slot:
        movm    [d2,d3,a2,a3],(sp)
        add     -8,sp
        call    get_active_slot,[],4
        mov     d0,d2
        call    cc2_push,[],4
        mov     d2,d3
        add     d3,d3                   /* slot * 2 */
        mov     slot_sharp,a0
        add     d3,a0
        movhu   (a0),d0
        mov     d0,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        exth    d0
        mov     d0,a1
        mov     7,a0
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        mov     slot_contrast,a0
        add     d3,a0
        movhu   (a0),d0
        mov     d0,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        exth    d0
        mov     d0,a1
        mov     8,a0
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        add     8,sp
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

/* ---- Color Creator long-press OK reset (0x611a91b2): zero active slot's 12 zones ---- */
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
        add     -28,sp
        mov     d0,(4,sp)
        mov     d1,(8,sp)
        mov     a0,(12,sp)
        mov     a1,(16,sp)
        call    get_active_slot,[],4
        mov     d0,(24,sp)
        clr     d2
rst_zloop:
        cmp     12,d2
        bcc     rst_push
        mov     d2,(20,sp)
        mov     (24,sp),d0
        mov     d2,d1
        call    slot_zone_sid,[],4
        mov     0,a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        mov     (20,sp),d2
        inc     d2
        bra     rst_zloop
rst_push:
        mov     (24,sp),d0
        call    cc2_push,[],4
        mov     (4,sp),d0
        mov     (8,sp),d1
        mov     (12,sp),a0
        mov     (16,sp),a1
        add     28,sp
rst_back:
        jmp     reset_next

/* ---- Refresh caller tail (0x603f6932): per-profile Sharpness (7), Contrast (8), 12 zones ---- */
cave_refresh:
        movm    [d3,a3],(sp)
        add     -16,sp                  /* (0): free call slot, (4): slot, (8): s*2 */
        call    writer,[d2,a2],12       /* replaced stock call: 866 := a1 */
        mov     111,d0
        call    getter,[],4
        call    mode_to_slot,[],4
        cmp     0,d0
        blt     rf_out
        mov     d0,(4,sp)
        add     d0,d0
        mov     d0,(8,sp)               /* slot * 2 */
        mov     slot_sharp,a0
        add     d0,a0
        movhu   (a0),d0
        mov     d0,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        exth    d0
        mov     d0,a1
        mov     7,a0
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        mov     (8,sp),d0
        mov     slot_contrast,a0
        add     d0,a0
        movhu   (a0),d0
        mov     d0,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        exth    d0
        mov     d0,a1
        mov     8,a0
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        mov     (cm_guard),d0
        cmp     0,d0
        bne     rf_out
        mov     1,d0
        mov     d0,(cm_guard)
        mov     d0,(cm_armed)
        mov     (4,sp),d0
        call    cc2_push,[],4
        mov     38017,d0
        clr     d1
        mov     0,a0
        call    pget,[d2,d3],12
        and     255,d0
        cmp     9,d0
        bne     rf_clr_guard
        mov     38017,d0
        clr     d1
        mov     0,a0
        mov     11,a1
        call    pset,[d2,d3,a2,a3],40
        mov     1,d0
        mov     d0,(cm_node11)
rf_clr_guard:
        clr     d0
        mov     d0,(cm_guard)
rf_out:
        clr     d0
        add     16,sp
        movm    (sp),[d3,a3]
        ret     [d2,a2],12

/* ---- Post-write dispatch (0x603e7f33) & profile callback (replaces stock H2 dispatch) ---- */
cave_post_write:
        cmp     0,a3
        beq     pw_check
        add     24,a3
        mov     (a3),d0
        cmp     0,d0
        bne     pw_call
pw_check:
        mov     pw_ids,a0
pw_loop:
        movhu   (a0),d0
        cmp     0,d0
        beq     pw_done
        cmp     d0,d3
        beq     pw_ours
        add     2,a0
        bra     pw_loop
pw_ours:
        mov     cb_profile,d0
pw_call:
        mov     d0,a0
        calls   (a0)
pw_done:
        mov     d3,d0
        jmp     pw_cont

cb_profile:
        add     -4,sp
        mov     111,d0
        call    inner_get,[d2,d3,a2,a3],20
        cmp     21,d0
        beq     1f
        add     -54,d0
        cmp     3,d0
        bhi     cbp_out
1:
        clr     d0
        call    refresh_call,[d2],88
cbp_out:
        clr     d0
        ret     [],4

/* ---- Tables ---- */
        .balign 4
list_color5p:
.ifdef TARGET_E143
        .long   111, 7, 8, 5027
.else
        .long   111, 7, 8, 5028
.endif

        .balign 2
slot_sids:
        .hword  992, 993, 994, 995, 996, 997, 998, 999, 1000, 323, 324, 325 /* Slot 0: 21 Color Creator (private) */
        .hword  921, 922, 923, 924, 925, 926, 927, 928, 929, 930, 931, 932  /* Slot 1: 54 Color Profile 1 */
        .hword  933, 934, 935, 936, 937, 938, 939, 940, 941, 942, 943, 944  /* Slot 2: 55 Color Profile 2 */
        .hword  945, 946, 947, 948, 949, 950, 951, 952, 953, 954, 955, 956  /* Slot 3: 56 Color Profile 3 */
        .hword  957, 958, 959, 960, 961, 962, 963, 964, 965, 326, 327, 328  /* Slot 4: 57 Myset4 */

slot_sharp:
        .hword  969, 903, 904, 905, 968
slot_contrast:
        .hword  972, 906, 907, 908, 971
pw_ids:
        .hword  903, 904, 905, 906, 907, 908, 968, 969, 971, 972, 0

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
