/* stage 4, build W2: the classic Color Creator's editor switches the camera to the Color Creator mode when its wheel
   row is entered (0x612124ad, in the editor's enter handler: manager->write(111, 0, 21)).  In a Color Profile the
   wheel row is ours, so the picture mode stays.  The nine bytes `call manager ; mov (a0),a2` become
   `jmp wheel_enter ; nop x4`; the hook reads the picture mode with the settings library's own getter (the call the
   stock callback 0x603f33bf makes), and for 54..56 returns from the handler the way its own skip does (0x612124c0).
   The stock path runs unchanged for every other mode. */

        .section .text,"ax"
        .globl  wheel_enter
wheel_enter:
        add     -4,sp
        mov     111,d0
        call    inner,[d2,d3,a2,a3],20
        mov     d0,d1
        add     -54,d1
        cmp     2,d1
        bhi     we_stock                 /* not a colour profile: the stock write */
        add     4,sp
        jmp     we_out
we_stock:
        add     4,sp
        call    mgr,[],4
        mov     (a0),a2
        jmp     we_rest
