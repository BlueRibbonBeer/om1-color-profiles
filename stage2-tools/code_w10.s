/* stage 4 probe W9: trampoline at 0x611a2642 plus the 12-zone wheel start.

   The replaced instructions (mov d0,d2 ; mov d1,d3 ; call 0x6118b805) are re-run here; the object the call returns
   in a0 is kept and put back, because the code at the return point expects it there.  Then: if the picture mode is a
   Color Profile (111 = 54..56) and the latch is clear, the various-draw module's start is called with type 2 (the draw
   kind after the classic Color Creator's 0) once per visit; leaving the profiles clears the latch.  Back to
   0x611a264b.  The latch lives at 0x60310bf4.  gas writes `mov source,destination`.

   Frame: 24 bytes, slots 8..23 used, 0..7 left for the calls' return addresses. */
        .section .text,"ax"
        .globl  hook
hook:
        mov     d0,d2
        mov     d1,d3
        add     -24,sp
        mov     d2,(20,sp)
        mov     d3,(16,sp)
        mov     a2,(12,sp)
        mov     a3,(8,sp)
        call    alloc,[],0
        mov     a0,(4,sp)
        mov     111,d0
        call    inner,[d2,d3,a2,a3],20
        mov     d0,d1
        add     -54,d1
        cmp     2,d1
        bhi     hk_off
        mov     latch,a1
        movbu   (a1),d0
        cmp     0,d0
        bne     hk_rest
        mov     1,d0
        movbu   d0,(a1)
        call    modget,[],4
        mov     0,d0
        mov     1,d1
        call    start,[d2,d3,a2,a3],252
        bra     hk_rest
hk_off:
        mov     latch,a1
        clr     d0
        movbu   d0,(a1)
hk_rest:
        mov     (4,sp),a0
        mov     (8,sp),a3
        mov     (12,sp),a2
        mov     (16,sp),d3
        mov     (20,sp),d2
        add     24,sp
        jmp     back
