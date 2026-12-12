# stage 0 toolchain smoke test: the instruction forms a firmware hook needs (AM33 / MN10300).
# Absolute addresses go through symbols, as caduceus-om3's editor.s does.
        .set    GROUP,  0x605b4d6a            # E147's setting group 111 (a real firmware address, as a stand-in)
        .set    DATA,   0x60600000
        .text
        .globl _start
_start:
        mov     111,d0                 # imm8  -> d0
        mov     902,d0                 # imm16 -> d0
        mov     DATA,a3                # imm32 -> an
        mov     d0,(GROUP)             # abs32 store
        mov     (GROUP),d1             # abs32 load
        movhu   (GROUP),d3             # abs32 halfword load
        movbu   (GROUP),a0             # abs32 byte load
        movhu   d3,(GROUP)             # abs32 halfword store
        movbu   d3,(GROUP)             # abs32 byte store
        mov     0x12345678,d2          # imm32 -> dn
        add     d1,d0
        cmp     9,d0
        bne     _start
        beq     1f
        btst    54,d0
        jmp     _start
        jmp     DATA                   # abs jmp
        call    helper,[],0
        call    0x60600004,[],0        # abs call
        call    far_away,[d2,d3,a2,a3],16
        mov     (a3),a1
        mov     d1,(8,a3)
        mov     (4,sp),d0
        movm    [d2,d3,a2,a3],(sp)
        movm    (sp),[d2,d3,a2,a3]
        setlb
        llt
        movhu   (8,a3),d3
1:
        nop
        retf    [],0
helper:
        ret     [],0
        .org    0x10000
far_away:
        ret     [],0
