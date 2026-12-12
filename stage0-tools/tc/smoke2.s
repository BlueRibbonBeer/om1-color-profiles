# stage 0 toolchain round-trip test: a transcription of the E146 focus-stacking check routine (0x608fd3dc, 58 bytes),
# assembled at its real address and compared with the firmware's bytes.
        .set    DIAGSW, 0xa340c7fc            # the diagnostic switch word
        .set    NAME,   0x60a34fe4            # the routine's name string
        .text
        .globl _start
_start:
        clr     d2
        call    0x602e1db1,[],4
        extbu   d0
        cmp     d2,d0
        bne     1f
        call    0x602ec3a8,[],4
        extbu   d0
        cmp     1,d0
        bne     1f
        mov     1,d2
1:
        mov     (DIAGSW),d1
        btst    512,d1
        beq     2f
        mov     NAME,a0
        mov     d2,d0
        extbu   d0
        call    0x609d840e,[d2,a2],24
2:
        mov     d2,d0
        extbu   d0
        ret     [d2],8
