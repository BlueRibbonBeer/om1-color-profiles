/* stage 4 CPU wheel, probe C3: re-call the stock rectangle wrapper from inside the stock call.

   The picture-mode page's first draw of every repaint is the API 0x610eaf3f, which builds a descriptor O in its
   own frame ((48..75,sp)) and calls the wrapper 0x60b14253 at 0x610eb01e:
   `call 0x60b14253,[d2,d3,a2],60` (7 bytes) -> `jmp hook ; nop ; nop`.  Entered there: sp = the API's, a0 = a2 = O,
   a3 = O + 10, d2 = y2, d3 = y1 (s16).  O = {+0 layer object, +4 type = table_0x61344230[index], +8 x1, +10 y1 (u16 each), +12 x2,
   +14 y2, +16 style, +20 index (u8), +22 spare, +24 1}.

   The hook makes the stock call first, byte for byte, then -- at the same sp, so the wrapper sees the same stack as
   in the stock call -- once per entry of a RAM table {x1, y1, x2, y2, style, index} (six u16) it rewrites O's
   coordinates, style and index in place and calls the wrapper again.  Loop state lives in d2 (entry pointer) and
   d3 (count); the stock result is parked in O+22; the API's d2 and d3 are reloaded from its frame at the end.
   Table pointer 0x62c80000 (u32), count 0x62c80004 (u32); anything outside 0x62c80010..0x62c81000 or a count
   over 64 draws nothing.  gas writes `mov source,destination`. */
        .section .text,"ax"
        .globl  hook
hook:
        call    wrap,[d2,d3,a2],60            /* the stock call, exactly as it was */
        movhu   d0,(14,a2)                    /* O+22: the stock result (the API looks at the low half) */
        mov     (-8,a2),d2                    /* d2 = the layer object (O+0) while the loop runs */
        mov     tblp,a3
        mov     (a3),a3                       /* a3 = table pointer (the loop's entry pointer) */
        cmp     tbllo,a3
        bcs     out                           /* below the window (borrow set) */
        cmp     tblhi,a3
        bcc     out                           /* at or above the high bound */
        mov     tblp,a0
        add     4,a0
        mov     (a0),d3                       /* count */
        cmp     64,d3
        bhi     out
        cmp     0,d3
        beq     out
loop:
        movhu   (0,a3),d0
        exth    d0
        movhu   d0,(0,a2)                     /* x1 */
        movhu   (2,a3),d0
        exth    d0
        movhu   d0,(2,a2)                     /* y1 */
        movhu   (4,a3),d0
        exth    d0
        movhu   d0,(4,a2)                     /* width */
        movhu   (6,a3),d0
        exth    d0
        movhu   d0,(6,a2)                     /* height */
        movhu   (8,a3),d0
        movhu   d0,(8,a2)                     /* style */
        movhu   (10,a3),d0
        movbu   d0,(12,a2)                    /* O+20 (low byte): the fill's colour */
        mov     2,d0
        mov     d0,(-4,a2)                    /* O+4: type 2, a solid rectangle */
        mov     (16,a3),d0                    /* O+24 as a word (low byte first): 0 means the stock 1 */
        cmp     0,d0
        bne     val
        mov     1,d0
val:
        mov     d0,(16,a2)
        movhu   (10,a3),d0                    /* colour: 0xffff keeps the layer's own */
        exth    d0
        cmp     -1,d0
        beq     keep
        mov     sp,a1
        add     24,a1                         /* a1 = sp + 24: sixteen dead bytes of the API's frame */
        mov     d2,a0                         /* a0 = the layer object */
        mov     0,d1
copy:   mov     (d1,a0),d0
        mov     d0,(d1,a1)
        add     4,d1
        cmp     16,d1
        bcs     copy
        movhu   (10,a3),d0
        movbu   d0,(4,a1)                     /* the copy's colour byte */
        mov     a1,d0
        mov     d0,(-8,a2)                    /* O+0 = the copy */
        bra     o16
keep:
        mov     d2,d0
        mov     d0,(-8,a2)
o16:
        movhu   (20,a3),d0                    /* O+16 (0xffff keeps) */
        exth    d0
        cmp     -1,d0
        beq     o22
        movhu   d0,(8,a2)
o22:
        movhu   (22,a3),d0                    /* O+22 (0xffff keeps) */
        exth    d0
        cmp     -1,d0
        beq     callw
        movhu   d0,(14,a2)
callw:
        mov     sp,a0
        add     48,a0                         /* a0 = O */
        call    wrap,[d2,d3,a2],60            /* the same sp: the wrapper's stack as in the stock call */
        add     24,a3
        add     -1,d3
        bne     loop
out:
        mov     d2,d0
        mov     d0,(-8,a2)                    /* O+0 = the layer object again */
        movhu   (14,a2),d0
        exthu   d0                            /* the stock result */
        movhu   (96,sp),d2                    /* the API's d2: y2 */
        exth    d2
        mov     (12,sp),d3                    /* the API's d3: y1 */
        exth    d3
        mov     2,a3                          /* the API's a3: O + 10 */
        add     a2,a3
        jmp     back
