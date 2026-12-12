/* stage 1, build D (the E146 color-wheel port): one build that tests the three monochrome ideas at once.

   Picture modes on disk (cp2's data, edited by build_c.py):
     54 Color Profile 1   raw 54          -> as build A
     55 Color Profile 2   raw 55
     56 Color Profile 3   raw 56
     57 Monochrome Profile 1  raw 5           -> idea 1: the engine's own Monotone mode (raw 5, what E146's
                                                  Monochrome uses).  The stock Monochrome mode has the same record, and
                                                  the set 1 values are the neutral ones, so it is not changed
     58 Monochrome Profile 2  raw 12        -> idea 2: OM-3's Monochrome Creator raw mode; unknown to E146's engine?
     59 Monochrome Profile 3  raw 59        -> control: as build A (colour)

   The hook (at the end of the refresh caller, 0x603f6932 instead of `call writer,[d2,a2],12` writing 866):
     1. the replaced stock write of 866;
     2. which set: raw 111 == 5 -> set 1 (idea 1); otherwise the UI value 54..59 -> set 1..6 (54,55,56 colour;
        57,58,59 monochrome 1..3);
     3. the set's values go into the effective settings (same table as build A, without the tone control);
     4. any other picture mode: if a profile left its values in the effective settings the stock refresh never writes
        (colour sectors, grain, level, shading), put them back to their stock defaults.
   Enters with d0 = 0, d1 = 2, a0 = 866, a1 = the value; at entry (0,sp) is 4 bytes of frame, (4,sp) the saved a2,
   (8,sp) the saved d2, (12,sp) the return address.  A CALL stores its return address AT the current SP and the
   registers below it, so SP must always point at a free word. */

        .section .hook,"ax"
        .globl  hook_site
hook_site:
        call    new_hook,[d2,a2],12         /* same instruction size, mask and frame as the one it replaces */

        .section .text,"ax"
        .globl  new_hook
new_hook:
        movm    [d3,a3],(sp)                /* (0) a3, (4) d3; the writer's handler uses d3 */
        add     -28,sp
        /* (0) free word for nested calls, (4) the UI value of 111, (8) the raw value of 111, (12) table pointer,
           (16) effective setting, (20) spare, (24) value, (28) a3, (32) d3 */
        call    writer,[d2,a2],12           /* the replaced stock write: setting 866 := a1 */
        mov     111,d0
        call    getter,[],4
        mov     d0,(4,sp)                   /* the UI value (the descriptor's value table) */
        mov     111,d0
        call    rawget,[],4
        mov     d0,(8,sp)                   /* the raw picture mode the engine sees */
        cmp     5,d0
        bne     nh_by_ui
        mov     5,d0                        /* raw 5 = E146's Monotone -> the table of Monochrome Profile 3 (filter 3,
                                               grain 1): visible in the mono path, so the test shows both the path and
                                               the values.  (Stock Monochrome also has raw 5; it gets these values too.) */
        bra     nh_index
nh_by_ui:
        mov     (4,sp),d0
        add     -54,d0
        cmp     5,d0
        bhi     nh_stock
nh_index:
        mov     d0,d1
        asl2    d0
        asl2    d0
        asl2    d0                          /* 64 k */
        asl2    d1
        asl     3,d1                        /* 32 k */
        add     d1,d0                       /* 96 k: the table's stride */
        mov     tbl,a3
        add     d0,a3
        mov     a3,(12,sp)
        bra     nh_loop

nh_stock:
        mov     chk_tbl,a3                  /* {u16 setting, u16 its stock default}, 0 ends */
nh_chk:
        movhu   (a3),d0
        cmp     0,d0
        beq     nh_out                      /* all at their stock defaults: nothing to write */
        mov     d0,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8
        and     65535,d0
        movhu   (2,a3),d1
        cmp     d1,d0
        bne     nh_reset
        add     4,a3
        bra     nh_chk

nh_reset:
        mov     984,a0                      /* level: its stock default is 2, not 0 */
        mov     2,a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        mov     tbl_reset,a3
        mov     a3,(12,sp)

nh_loop:
        mov     (12,sp),a3
        movhu   (2,a3),d0
        mov     d0,(16,sp)                  /* the effective setting; 0 ends the table */
        cmp     0,d0
        beq     nh_out
        movhu   (a3),d0                     /* the set's setting; 0 = write 0 */
        cmp     0,d0
        beq     nh_zero
        mov     d0,a0
        mov     1,d1
        clr     d0
        call    reader,[d2],8               /* d0 = the set's value */
        mov     d0,(24,sp)
        bra     nh_write
nh_zero:
        clr     d0
        mov     d0,(24,sp)
nh_write:
        mov     (16,sp),a0
        mov     (24,sp),a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
        mov     (12,sp),a3
        add     4,a3
        mov     a3,(12,sp)
        jmp     nh_loop
nh_out:
        clr     d0                          /* the stock writer returns 0 */
        add     28,sp
        movm    (sp),[d3,a3]
        ret     [d2,a2],12

        .balign 4
/* TABLES */
