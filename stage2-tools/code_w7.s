/* stage 4, build W7: the Color Profiles' page gets two rows for the twelve colour zones.

   The page holds five rows per page and two pages, so twelve rows of their own do not fit (plan section 12.30).  What
   fits is a cursor and a value: the fourth row is the cursor (setting 615, the classic Color Creator's hue, 0..29,
   used only as storage), the fifth row edits the saturation of the zone the cursor is in.

   Both rows are item 7 (the stock Sharpness row: a dial-changes-value row that shows a signed number).  The resolver
   chooser reaches an item's resolver through a hash table keyed item - 6 (0x61505DF8); the build points the entry
   for key 1 at the code below.  The stock stub for key 1 is
        mov d2,a0 ; call 0x611b37d0,[d2,d3,a2],24 ; bra 0x611b3755
   entered (through the chooser's jump table, on the chooser's stack) with d0 = the key, d2 = the page object, a1 =
   the hash table's address.  *(page + 72) is the list object; its +0x5c holds {row count, cursor position}.  On any
   other list, or outside the Color Profiles, or on rows 0..2, the stock stub runs unchanged.

   The settings library's getter (inner, the call the stock callback 0x603f33bf makes) leaves d0..d3, a0 and a1 as
   scratch; so the page, list and key are kept in a frame of our own, and d2 is put back before the stock resolver
   runs.  gas writes `mov source,destination`. */

        .section .text,"ax"
        .globl  zstub
zstub:
        mov     d2,a0                   /* a0 = the page object (d2 holds it on entry), as the stock stub does */
        mov     d2,a1                   /* a1 = the page */
        add     72,a1
        mov     (a1),a1                 /* the list object = *(page + 72) */
        add     -20,sp                  /* four bytes as the stock callback keeps for the getter's call, then three slots */
        mov     d2,(12,sp)              /* the page */
        mov     a1,d1
        mov     d1,(8,sp)               /* the list object */
        mov     d0,(4,sp)               /* the key */
        mov     111,d0
        call    inner,[d2,d3,a2,a3],20 /* the picture mode value */
        mov     d0,d1
        add     -54,d1
        cmp     2,d1
        bhi     zs_stock                /* not Color Profile 1..3 */
        mov     (8,sp),a1
        movhu   (0x5c,a1),d0
        cmp     5,d0
        bne     zs_stock                /* not our five-row list */
        movhu   (0x5e,a1),d0            /* the cursor's position in the list */
        cmp     3,d0
        bcs     zs_stock                /* rows 0..2 (Picture Mode, Sharpness, Contrast) are stock */
        beq     zs_cursor

        /* the value row: 921 + 12 * set + zone, zone = the zone the cursor is in */
        mov     615,d0
        call    inner,[d2,d3,a2,a3],20
        cmp     29,d0
        bhi     zs_zero
        bra     zs_zone
zs_zero:
        clr     d0
zs_zone:
        mov     ztab,a1
        movbu   (d0,a1),d0             /* zone 0..11 */
        mov     d0,(16,sp)
        mov     111,d0
        call    inner,[d2,d3,a2,a3],20
        mov     (16,sp),d1             /* the zone */
        add     -54,d0                 /* the set, 0..2 */
        asl     2,d0                   /* 4 * set */
        mov     d0,a1
        asl     d0                     /* 8 * set */
        add     a1,d0                  /* 12 * set */
        add     d1,d0
        mov     921,d1
        add     d1,d0
        jmp     zs_go

zs_cursor:
        mov     615,d0

zs_go:                                  /* d0 = the setting id; back to the stub's continuation */
        mov     (4,sp),d1              /* the key */
        cmp     1,d1
        bne     zs_go_other
        mov     (12,sp),d2             /* the stock sharpness resolver leaves the page in d2: the same here */
        add     20,sp
        jmp     cont1
zs_go_other:
        add     20,sp
        jmp     cont_other

zs_stock:
        mov     (12,sp),d2             /* the page again: the stock resolver expects it in d2 */
        mov     (4,sp),d1              /* the key */
        add     20,sp
        cmp     1,d1
        bne     zs_stock_other
        mov     d2,a0
        call    sharpres,[d2,d3,a2],24
        jmp     cont1
zs_stock_other:
        mov     d2,a0
        call    colourres,[d2,d3,a2],24
        jmp     cont_other
