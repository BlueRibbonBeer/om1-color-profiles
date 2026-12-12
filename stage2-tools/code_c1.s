/* stage 4 CPU wheel, probe C1: what does the stock rectangle API draw?

   Site 0x610ea133 is `call 0x610eaf3f,[d2,d3,a2,a3],92` -- the first draw of every repaint of the picture-mode
   page (once per repaint, any input).  The five bytes become `jmp hook`.  The hook makes the stock call with
   nothing changed, then calls the same API once per entry of a table of {x1, y1, x2, h, colour, thickness}
   (six u16), with the layer registers and stack words of the stock call.

   At the call site: d0 = x1, d1 = y1 (s16), d2 = layer id * 4, d3 = layer table entry, a0 = layer object,
   a1 = a3 = x2, a2 = 0; the callee reads three words above its return address: h, colour, thickness
   (its (96,sp), (100,sp), (104,sp) = our (4,sp), (8,sp), (12,sp)).
   gas writes `mov source,destination`. */
        .section .text,"ax"
        .globl  hook
hook:
        /* the site's three outgoing words are at (4,sp), (8,sp), (12,sp); after the movm and the frame they
           are at (84,sp), (88,sp), (92,sp).  Frame (64 bytes): (0) entry ptr, (4,8,12) outgoing words,
           (16) layer object, (20) d2, (24) d3, (28) d0, (32) d1, (36) a1 of the site, (40) counter,
           (44..56) d0, d1, a0, a1 as the stock call leaves them; (64..80) movm [d2,d3,a2,a3]. */
        movm    [d2,d3,a2,a3],(sp)
        add     -64,sp
        mov     d0,(28,sp)
        mov     d1,(32,sp)
        mov     a0,d1
        mov     d1,(16,sp)
        mov     a1,d1
        mov     d1,(36,sp)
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
        mov     tbl,a0
        mov     a0,(0,sp)
        mov     N,d0
        mov     d0,(40,sp)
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
        mov     (44,sp),d0
        mov     (48,sp),d1
        mov     (52,sp),d1
        mov     d1,a0
        mov     (56,sp),d1
        mov     d1,a1
        add     64,sp
        movm    (sp),[d2,d3,a2,a3]
        jmp     back

tbl:
        /* x1, y1, x2, y2, style, index -- one stock replica, then single-parameter changes */
        .hword   0,   0, 900, 600, 0xff, 1      /* 0 replica */
        .hword 300, 300, 340, 340, 0xff, 1      /* 1 small frame */
        .hword 360, 300, 400, 340, 0xff, 1      /* 2 */
        .hword 420, 300, 460, 340,   0, 1       /* 3 style 0 */
        .hword 480, 300, 520, 340,   1, 1       /* 4 style 1 */
        .hword 540, 300, 580, 340,   2, 1       /* 5 style 2 */
        .hword 600, 300, 640, 340, 0xff, 0      /* 6 index 0 */
        .hword 660, 300, 700, 340, 0xff, 2      /* 7 index 2 */
        .hword 720, 300, 760, 340, 0xff, 4      /* 8 index 4 */
        .hword 780, 300, 820, 340, 0xff, 3      /* 9 index 3 */
        .hword 300, 400, 300, 400, 0xff, 1      /* 10 degenerate point */
        .hword 360, 400, 560, 400, 0xff, 1      /* 11 degenerate horizontal */
        .hword 600, 380, 600, 460, 0xff, 1      /* 12 degenerate vertical */
        .hword 300, 500, 340, 540, 0xff, 2      /* 13 index 2 */
        .hword 360, 500, 400, 540, 0xff, 3      /* 14 index 3 */
        .hword 420, 500, 460, 540, 0xff, 4      /* 15 index 4 */
        .hword 480, 500, 520, 540, 0xff, 5      /* 16 index 5 */
        .hword 540, 500, 580, 540, 0xff, 8      /* 17 index 8 */
        .hword 600, 500, 640, 540, 0xff, 9      /* 18 index 9 */
        .hword 660, 500, 700, 540, 0xff, 12     /* 19 index 12 */
        .hword 720, 500, 760, 540, 0xff, 16     /* 20 index 16 */
        .hword 780, 500, 820, 540, 0xff, 32     /* 21 index 32 */
        .hword 300, 560, 340, 600, 0xfe, 1      /* 22 style 0xfe */
        .hword 360, 560, 400, 600, 0x100, 1     /* 23 style 0x100 */
        .hword 420, 560, 460, 600, 0x8080, 1    /* 24 style 0x8080 */
        .set N, (. - tbl) / 12
