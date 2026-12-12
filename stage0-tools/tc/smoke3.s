# stage 0 toolchain test: the same routine with the call targets named by symbols the LINKER SCRIPT defines
# (the way caduceus-om3's editor.s / editor.ld name firmware functions), to see what displacement the linker emits.
        .text
        .globl _start
_start:
        clr     d2
        call    query1,[],4
        extbu   d0
        cmp     d2,d0
        bne     1f
        call    query2,[],4
        extbu   d0
        cmp     1,d0
        bne     1f
        mov     1,d2
1:
        mov     (diagsw),d1
        btst    512,d1
        beq     2f
        mov     name_str,a0
        mov     d2,d0
        extbu   d0
        call    printf_like,[d2,a2],24
2:
        mov     d2,d0
        extbu   d0
        ret     [d2],8
