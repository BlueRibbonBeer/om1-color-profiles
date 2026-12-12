/* CC2 on the base lineage (official OM-1 II v1.3 + 160 B): the stock Color Creator tile as the door to
   Color Creator 2, the twelve-zone saturation model that the application still carries but never uses.

   What the base does (see plan 12.49):
   - the engine's art mode is a "node" kept in property 38017; the application walks the engine there through
     a chain of property writes; the Color Creator tile (setting 111 = 21) is node 9;
   - the creative object's family byte is that node copied back by the property station, and the family drives
     everything the application does with a mode (records, editors, the request block);
   - Color Creator 2 is node 11: on the OM-3 the application writes property 63153 (the set) and property
     63210 parts 0..11 (the zones) and the engine applies them; the request block then carries the type code
     9 (family 11, set 1) at +247 and the zones at +252..+263;
   - the base has the properties and the request code but no editor and no path that writes them, and no
     record for family 11, so an application left in family 11 has nothing valid to load.
   So the application is kept in its stock Color Creator state and only the engine is moved:
     NODE = 0  (cc2a)  the request block alone: +247 = 9 and the zones while 111 = 21;
     NODE = 1  (cc2b)  and the engine: whenever the application parks the engine on node 9 the write is turned
                        into node 11 (after the zones and the set were written), and the application is shown
                        the 9 it expects whenever it reads the node back.  The stock editor then edits zones:
                        the cursor picks the zone (hue * 12 / 30), the vivid dial sets it.
   Activation is deliberate: after power-up the camera behaves stock until the Color Creator was left once
   and entered again (cm_seen / cm_armed live in the cave and are 0 in the image).

   Sites:  hookP 0x60540c39  the request packer's family test (6 bytes)
           hookM 0x60ba9c4f  the settings-being-modified handler's first four instructions (6 bytes);
                              d0 = setting, d1 = the value about to be written, a1 = a flag (0 on the
                              dials).  Every control change reaches it: 0x60b7c5fa(setting, flag, object,
                              value) -> here(setting, value, entry, flag) -> the write (traced on the
                              picture mode dial and the Super Panel: 111 <- 28, 21, 6 ... with a1 = 0)
           hookS 0x6006356f  the property setter's core, five one-byte instructions (5 bytes)
           hookG 0x60063401  the property getter's `mov d1,d3 ; mov d0,d2 ; cmp 0,a0 ; bne` (6 bytes)
           hookA 0x60463765  the node's handle accessor `mov (0xa32e8d30),a0` (6 bytes): the one reader that does
                              not go through the getter (a cached pair {node, 17601} packed into records)
   Calling convention notes: a CALL stores its return address AT the current SP and the saved registers below
   it; RET adds imm8 to SP, takes the return address from there and restores the registers from below.  So SP
   must always point at a free word when calling.  movm can only save d2,d3,a2,a3: d0, d1, a0, a1 are parked in
   the frame by hand.  Property writes go through the wrapper 0x600634b2 called with [d2,d3,a2,a3],40. */

        .ifndef NODE
        .equ    NODE, 1
        .endif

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

.if NODE
        .section .hookS,"ax"
        .globl  hookS
hookS:
        jmp     cave_set

        .section .hookG,"ax"
        .globl  hookG
hookG:
        jmp     cave_get
        nop

        .section .hookA,"ax"
        .globl  hookA
hookA:
        jmp     cave_acc                /* the rest of the stock accessor (movbu (a0),d0 ; retf) stays, unreached */
        nop
.endif

        .section .text,"ax"
        .globl  cave_pack
        .globl  cave_mod
        .globl  cave_set
        .globl  cave_get
        .globl  cc2_sync
        .globl  cc2_fill
        .globl  cc2_push
        .globl  cm_guard
        .globl  cm_flags

/* ---- the request packer: enters with a2 = object + 37689, (12,sp) = request, (20,sp) = object ---- */
cave_pack:
        movbu   (a2),d0                 /* the object's family */
        cmp     11,d0
        bne     1f
        jmp     pack_copy               /* a native family 11: the stock zone copy */
1:
        cmp     9,d0
        bne     2f
        jmp     3f
2:
        jmp     pack_next               /* not the Color Creator's object: the stock path untouched */
3:
        movm    [d2,d3,a2,a3],(sp)
        add     -20,sp
        /* (0) free word, (4) d0, (8) d1, (12) a0, (16) a1;
           saved: (20) a3 (24) a2 (28) d3 (32) d2; the packer's (12,sp) is now (48,sp) */
        mov     d0,(4,sp)
        mov     d1,(8,sp)
        mov     a0,(12,sp)
        mov     a1,(16,sp)
.if NODE
        mov     (cm_node11),d0          /* only while the engine runs Color Creator 2 */
        cmp     0,d0
        beq     cp_out
.else
        mov     111,d0
        call    getter,[],4             /* the UI value (21), not the raw node */
        cmp     21,d0
        bne     cp_out
.endif
        mov     (48,sp),a0              /* the request block */
        call    cc2_fill,[],4
cp_out:
        mov     (4,sp),d0
        mov     (8,sp),d1
        mov     (12,sp),a0
        mov     (16,sp),a1
        add     20,sp
        movm    (sp),[d2,d3,a2,a3]
        jmp     pack_next               /* the family-12 test, as the stock "not 11" path */

/* cc2_fill: a0 = request block.  Type code 9 (Color Creator 2, set 1) and the twelve zone settings. */
cc2_fill:
        movm    [d2,d3,a2,a3],(sp)
        add     -12,sp
        /* (0) free word, (4) request + 252, (8) request; saved: (12) a3 (16) a2 (20) d3 (24) d2 */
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
        movbu   d0,(247,a0)             /* the art mode as the OM-3 codes it: Color Creator 2, set 1 */
        add     12,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* ---- the settings-being-modified handler: enters with d0 = setting, d1, a0, a1 ---- */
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
        /* (0) free word, (4) d0, (8) d1, (12) a0, (16) a1;
           saved: (20) a3 (24) a2 (28) d3 (32) d2.  d0 was spent on the guard: a2 holds the setting */
        mov     a2,(4,sp)
        mov     d1,(8,sp)
        mov     a0,(12,sp)
        mov     a1,(16,sp)
        mov     a2,d0
        call    cc2_sync,[],4           /* d0 = the setting, d1 = the value being written */
        clr     d0
        mov     d0,(cm_guard)
        mov     (4,sp),d0
        mov     (8,sp),d1
        mov     (12,sp),a0
        mov     (16,sp),a1
        add     20,sp
        movm    (sp),[d2,d3,a2,a3]
mod_back:
        jmp     mod_next

/* cc2_sync: d0 = the setting being written, d1 = its new value. */
cc2_sync:
        movm    [d2,d3,a2,a3],(sp)
        add     -16,sp
        /* (0) free word, (4) spare, (8) setting, (12) value; saved: (16) a3 (20) a2 (24) d3 (28) d2 */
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
.if NODE
        mov     (cm_armed),d0
        cmp     0,d0
        beq     cs_out
.else
        mov     111,d0
        call    getter,[],4
        cmp     21,d0
        bne     cs_out
.endif
        mov     (8,sp),d0
        cmp     615,d0
        beq     cs_hue
        /* the vivid dial was turned: the cursor's zone := the dial's value */
        call    cs_zone,[],4            /* -> d3 = the cursor's zone */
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
        mov     d0,(12,sp)
        mov     d3,a0
        add     909,a0
        mov     (12,sp),a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12       /* the writer uses d3 */
.if NODE
        call    cs_zone,[],4
        mov     d3,d1                   /* the property's part */
        mov     63210,d0
        mov     (12,sp),a1
        mov     0,a0
        call    pset,[d2,d3,a2,a3],40   /* what the OM-3 writes when a zone is edited */
.endif
        bra     cs_out
cs_hue:                                 /* the cursor moved: the vivid dial shows the cursor's zone */
        mov     (12,sp),d0              /* the new hue */
        cmp     29,d0
        bls     1f
        clr     d0
1:
        asl2    d0                      /* hue * 4 */
        mov     10,d1
        ext     d0
        div     d1,d0                   /* / 10: the zone */
        mov     d0,d3
        mov     d3,a0
        add     909,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        exth    d0
        cmp     -4,d0                   /* as far as the dial can show */
        bge     1f
        mov     -4,d0
        bra     2f
1:
        cmp     4,d0
        ble     2f
        mov     4,d0
2:
        mov     d0,(12,sp)
        mov     616,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        exth    d0
        mov     (12,sp),d1
        cmp     d1,d0                   /* the dial already shows it: nothing to write */
        beq     cs_out
        mov     616,a0
        mov     (12,sp),a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        bra     cs_out
cs_mode:
.if NODE
        mov     (12,sp),d0
        cmp     21,d0
        bne     1f
        /* the Color Creator is being entered (or chosen again) */
        mov     (cm_seen),d0
        cmp     0,d0
        beq     cs_out                  /* the first entry after power-up stays stock */
        mov     1,d0
        mov     d0,(cm_armed)
        mov     (cm_node11),d0
        cmp     0,d0
        bne     cs_out
        mov     38017,d0                /* the engine's node */
        clr     d1
        mov     0,a0
        call    pget,[d2,d3],12
        and     255,d0
        cmp     9,d0
        bne     cs_out                  /* the engine is still elsewhere: its node chain ends with 9 and the setter hook takes that */
        call    cc2_push,[],4
        mov     38017,d0
        clr     d1
        mov     0,a0
        mov     11,a1
        call    pset,[d2,d3,a2,a3],40
        mov     1,d0
        mov     d0,(cm_node11)
        bra     cs_out
1:                                      /* another picture mode: release the engine; ... */
        clr     d0
        mov     d0,(cm_armed)
        mov     111,d0                  /* the handler runs before its own write: the mode still is the old one */
        call    getter,[],4
        cmp     21,d0
        bne     cs_out                  /* the dial walked through other modes to reach the Color Creator: still the first entry */
        mov     1,d0
        mov     d0,(cm_seen)
.endif
cs_out:
        add     16,sp
        movm    (sp),[d2,d3,a2,a3]
        ret     [],4

/* cs_zone: -> d3 = the cursor's zone (0..11) = hue * 12 / 30.  Uses d0, d1, d3. */
cs_zone:
        mov     615,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        cmp     29,d0
        bls     1f
        clr     d0
1:
        asl2    d0
        mov     10,d1
        ext     d0
        div     d1,d0
        mov     d0,d3
        ret     [],4

/* cc2_push: the engine's Color Creator 2 inputs as the OM-3 writes them: the set, then the twelve zones. */
cc2_push:
        movm    [d2,d3,a2,a3],(sp)
        add     -8,sp
        /* (0) free word, (4) zone; saved: (8) a3 (12) a2 (16) d3 (20) d2 */
        mov     63153,d0
        clr     d1
        mov     0,a0
        mov     1,a1                    /* set 1 */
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
        mov     d0,a1                   /* the zone's value */
        mov     d2,d1                   /* the part */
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

.if NODE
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
        cmp     0,d2                    /* part 0 */
        bne     set_back
        mov     a3,d0
        extbu   d0
        cmp     9,d0
        beq     1f
        cmp     11,d0
        beq     set_back                /* 11 written by something else: stored as it is, the hold is not ours to judge */
        clr     d0                      /* any other node: the engine is no longer held */
        mov     d0,(cm_node11)
        bra     set_back
1:                                      /* node 9: what the application writes for the Color Creator */
        mov     (cm_node11),d0
        cmp     0,d0
        bne     3f                      /* held */
        mov     (cm_armed),d0
        cmp     0,d0
        beq     set_back                /* not armed: the stock node 9 */
        mov     (cm_guard),d0
        cmp     0,d0
        bne     set_back
        bra     4f
3:                                      /* held: the engine may have been reset since (sleep, playback) and the
                                           base never sends the set or the zones itself: send them with every node 9 */
        mov     (cm_guard),d0
        cmp     0,d0
        bne     5f                      /* from inside our own editor code: only keep the hold */
4:
        movm    [d2,d3,a2,a3],(sp)
        add     -20,sp
        /* (0) free word, (4) d0, (8) d1, (12) a0, (16) a1;
           saved: (20) a3 (24) a2 (28) d3 (32) d2 */
        mov     d0,(4,sp)
        mov     d1,(8,sp)
        mov     a0,(12,sp)
        mov     a1,(16,sp)
        call    cc2_push,[],4
        mov     (4,sp),d0
        mov     (8,sp),d1
        mov     (12,sp),a0
        mov     (16,sp),a1
        mov     1,d0
        mov     d0,(cm_node11)
        mov     (4,sp),d0
        add     20,sp
        movm    (sp),[d2,d3,a2,a3]
5:
        mov     11,a3                   /* node 11 instead of 9: the stock code stores a3, and the restore brought the 9 back */
        mov     a3,a1
set_back:
        jmp     set_next                /* the stock `mov a2,d0` onward */

/* ---- the node's handle accessor: the stock code, and 11 is shown as 9 ---- */
cave_acc:
        mov     (0xa32e8d30),a0
        movbu   (a0),d0
        cmp     11,d0
        bne     1f
        mov     9,d0
1:
        retf    [],0

/* ---- the property getter: enters with d0 = property, d1 = part, a0 = object or 0 ---- */
cave_get:
        mov     38017,d2
        cmp     d2,d0
        bne     get_plain
        cmp     0,d1
        bne     get_plain
        mov     (cm_node11),d3
        cmp     0,d3
        beq     get_plain
        /* held at 11: read the node, and show the application the 9 it wrote.  The getter's own body: its
           callers save d2 and d3 (they call it with [d2,d3],12 and it returns the same way), so only a free
           word is needed here. */
        add     -8,sp
        /* (0) free word, (4) spare */
        mov     d1,d3
        mov     d0,d2
        cmp     0,a0
        bne     1f
        exthu   d0
        call    pfind,[d2],20
        cmp     0,a0
        bne     2f
        clr     d0
        bra     3f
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
        bne     4f
        mov     9,d0
4:
        add     8,sp
        ret     [d2,d3],12
get_plain:
        mov     d1,d3                   /* the four replaced instructions: mov d1,d3 ; mov d0,d2 ; cmp 0,a0 ; bne */
        mov     d0,d2
        cmp     0,a0
        bne     1f
        jmp     get_a                   /* 0x60063407: no object given: find it */
1:
        jmp     get_b                   /* 0x60063417: read from the object */
.endif

        .balign 4
cm_guard:
        .long   0                       /* 1 while the handler hook runs its sync: the camera loads it from the image, so it is 0 at power-up */
cm_flags:
cm_seen:
        .long   0                       /* 1 once another picture mode was chosen since power-up */
cm_armed:
        .long   0                       /* 1 while the Color Creator was entered deliberately (the engine may be moved) */
cm_node11:
        .long   0                       /* 1 while the engine is held on node 11 by this code */
