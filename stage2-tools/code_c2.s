/* stage 4 CPU wheel, probe C2: the stock rectangle API driven by a table in RAM (written through the debug API).

   Site 0x610ea133 is `call 0x610eaf3f,[d2,d3,a2,a3],92` -- the first draw of every repaint of the picture-mode
   page (once per repaint, any input).  The five bytes become `jmp hook`.  The hook makes the stock call with the
   same registers and the same three stack words, then calls the same API once per entry of a table
   {x1, y1, x2, y2, style, index} (six u16) with the layer registers of the stock call.

   At the call site: d0 = x1, d1 = y1 (s16), d2 = layer id * 4, d3 = layer table entry, a0 = layer object,
   a1 = a3 = x2, a2 = 0; the callee reads three words above its return address: y2, style, index
   (its (96,sp), (100,sp), (104,sp) = ours (4,sp), (8,sp), (12,sp)).
   Table pointer: 0x62c80000 (u32), entry count: 0x62c80004 (u32); an address outside 0x62c80010..0x62c81000 or a
   count over 64 draws nothing.  gas writes `mov source,destination`. */
        .section .text,"ax"
        .globl  hook
hook:
        /* the site's three outgoing words are at (4,sp), (8,sp), (12,sp); after the movm and the frame they
           are at (84,sp), (88,sp), (92,sp).  Frame (64 bytes): (0) entry ptr, (4,8,12) outgoing words,
           (16) layer object, (28) d0, (32) d1, (36) a1 of the site, (40) counter, (44..56) d0, d1, a0, a1 as
           the stock call leaves them; (64..80) movm [d2,d3,a2,a3]: a3, a2, d3, d2. */
        movm    [d2,d3,a2,a3],(sp)
        add     -64,sp
        mov     a0,d1
        mov     d1,(16,sp)
        mov     (84,sp),d0
        mov     d0,(4,sp)
        mov     (88,sp),d0
        mov     d0,(8,sp)
        mov     (92,sp),d0
        mov     d0,(12,sp)
        call    rect,[d2,d3,a2,a3],92        /* the stock call: same registers, same three words */
        mov     d0,(44,sp)
        mov     d1,(48,sp)
        mov     a0,d1
        mov     d1,(52,sp)
        mov     a1,d1
        mov     d1,(56,sp)
        mov     tblp,a0
        mov     (a0),a0                      /* table pointer */
        cmp     tbllo,a0
        bcc     out                          /* below the window: nothing */
        cmp     tblhi,a0
        bcs     out                          /* at or above the high bound: nothing */
go:
        mov     tblp,a1
        add     4,a1
        mov     (a1),d0                      /* count */
        cmp     64,d0
        bhi     out
        mov     a0,(0,sp)
        mov     d0,(40,sp)
        cmp     0,d0
        beq     out
loop:
        mov     (0,sp),a0
        movhu   (0,a0),d0
        exth    d0                          /* x1 */
        movhu   (2,a0),d1
        exth    d1                          /* y1 */
        movhu   (4,a0),d2
        exth    d2
        mov     d2,a1                       /* x2 */
        movhu   (6,a0),d2
        movhu   d2,(4,sp)                   /* the callee's (96,sp) */
        movhu   (8,a0),d2
        movhu   d2,(8,sp)                   /* (100,sp) */
        movhu   (10,a0),d2
        movhu   d2,(12,sp)                  /* (104,sp) */
        mov     (76,sp),d2                  /* the site's d2 */
        mov     (72,sp),d3                  /* the site's d3 */
        mov     (16,sp),d1
        mov     d1,a0                       /* the site's a0 */
        mov     a1,a3
        mov     0,a2
        call    rect,[d2,d3,a2,a3],92
        mov     (0,sp),d0
        add     12,d0
        mov     d0,(0,sp)
        mov     (40,sp),d0
        add     -1,d0
        mov     d0,(40,sp)
        bne     loop
out:
        mov     (44,sp),d0
        mov     (48,sp),d1
        mov     (52,sp),d1
        mov     d1,a0
        mov     (56,sp),d1
        mov     d1,a1
        add     64,sp
        movm    (sp),[d2,d3,a2,a3]
        jmp     back
