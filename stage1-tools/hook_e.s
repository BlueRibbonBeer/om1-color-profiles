/* stage 1, build E = build A + build B's bookkeeping made idempotent: when a Color / Monochrome Profile is picked, the
   set number (902 / 967) and the family's last mode (900 / 966) are recorded as OM-3's creative dial does -- each only
   written when it differs, so the refresh that such a write notifies again finds nothing to write and stops (build B
   wrote them unconditionally and the two fought).
   stage 1, build A (E146 with the cp2 data tables): make the image engine see the selected Color / Monochrome
   Profile's own values.

   The picture-mode refresh's caller (0x603f6818) ends with `call writer,[d2,a2],12` writing setting 866.  That call
   now comes here instead.  For picture modes 54..59 (Color Profile 1..3, Monochrome Profile 1..3) the stock code
   only writes the defaults (contrast 0, sharpness 0, ...): nothing copies the selected set's values into the
   effective settings, as OM-3's refresh does.  This does that copying, after the stock write, from a table per
   mode: each entry {u16 setting of the set (0 = write 0), u16 effective setting}.

   Not written here: the tone control (383, 690, 382).  In E146 those are the user's own settings (the Picture
   Mode pages edit them directly) and nothing restores them, unlike OM-3 where the refresh copies them from the
   "_GENERAL" settings.  They are left alone until that save / restore exists.

   When the camera leaves the profiles the effective settings the stock refresh never writes (the twelve colour
   sectors, grain, level, shading) are put back to their stock defaults, so a profile's values do not stay behind
   in the other picture modes.  The check is four reads and no write while they already are.

   Enters with d0 = 0, d1 = 2, a0 = 866, a1 = the value (the stock write's arguments), as `call new_hook,[d2,a2],12`:
   at entry (0,sp) is 4 bytes of frame, (4,sp) the saved a2, (8,sp) the saved d2, (12,sp) the return address.
   A CALL stores its return address AT the current SP and the registers below it; RET adds imm8 to SP, takes the
   return address from there and restores the registers from below.  So SP must always point at a free word. */

        .section .hook,"ax"
        .globl  hook_site
hook_site:
        call    new_hook,[d2,a2],12         /* same instruction size, mask and frame as the one it replaces */

        .section .text,"ax"
        .globl  new_hook
new_hook:
        movm    [d3,a3],(sp)                /* (0) a3, (4) d3; the writer's handler uses d3 */
        add     -28,sp
        /* from here: (0) free word for nested calls, (4) spare, (8) spare, (12) table pointer,
           (16) effective setting, (20) spare, (24) value, (28) a3, (32) d3 */
        call    writer,[d2,a2],12           /* the replaced stock write: setting 866 := a1 */
        mov     111,d0
        call    getter,[],4
        mov     d0,(4,sp)                   /* the UI value */
        add     -54,d0                      /* 0..5 for Color Profile 1..3 (0..2) and Monochrome Profile 1..3 (3..5) */
        cmp     5,d0
        bhi     nh_stock                    /* any other picture mode: see whether a profile left values behind */
        mov     d0,d1
        asl2    d0
        asl2    d0
        asl2    d0                          /* 64 k */
        asl2    d1
        asl     3,d1                        /* 32 k */
        add     d1,d0                       /* 96 k: the table's stride */
        mov     (4,sp),d1                   /* the UI value, kept across the bookkeeping */
        cmp     56,d1
        bhi     nh_book_mono
        mov     902,a0
        mov     d1,a1
        add     -53,a1                      /* 1..3: the set number */
        call    set_if,[d2,a2],12
        mov     900,a0
        mov     (4,sp),a1
        call    set_if,[d2,a2],12           /* the family's last mode */
        bra     nh_pick
nh_book_mono:
        mov     967,a0
        mov     d1,a1
        add     -56,a1
        call    set_if,[d2,a2],12
        mov     966,a0
        mov     (4,sp),a1
        call    set_if,[d2,a2],12
nh_pick:
        mov     (4,sp),d0
        add     -54,d0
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

/* set_if: a0 = setting, a1 = value; writes it only when it differs (a write notifies the picture-mode refresh again,
   so an unconditional write here would run this hook again).  Preserves d3, a3; like the hook it takes a 12-byte
   frame and returns `ret [d2,a2],12`. */
set_if:
        movm    [d3,a3],(sp)                /* (0) a3, (4) d3 inside the call's frame */
        add     -16,sp                      /* (0) free for nested calls, (4) setting, (8) value */
        mov     a0,(4,sp)
        mov     a1,(8,sp)
        mov     1,d1
        clr     d0
        call    reader,[d2],8               /* d0 = the setting's current value */
        and     65535,d0
        mov     (8,sp),d1
        cmp     d1,d0
        beq     set_if_out
        mov     (4,sp),a0
        mov     (8,sp),a1
        clr     d0
        mov     2,d1
        call    writer,[d2,a2],12
set_if_out:
        add     16,sp
        movm    (sp),[d3,a3]
        ret     [d2,a2],12

        .balign 4
/* TABLES */
