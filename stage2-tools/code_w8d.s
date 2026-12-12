/* stage 4 probe W8d: trampoline at 0x611a2642 (the row-record refresh entry).  The replaced instructions are re-run
   here: mov d0,d2 ; mov d1,d3 ; call 0x6118b805 (the object allocation the entry starts with), then back to
   0x611a264b.  A pure re-run, to prove the site is safe before anything else is added. */
        .section .text,"ax"
        .globl  hook
hook:
        mov     d0,d2
        mov     d1,d3
        call    alloc,[],0
        jmp     back
