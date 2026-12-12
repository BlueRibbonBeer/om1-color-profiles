/* stage 4 probe W8: start the COLOR_CREATOR2 (12-zone) wheel on the Color Profile pages.

   Stock behaviour: the picture-mode page asks the "various draw" module for a draw kind, and for the classic Color
   Creator (mode 21) that request has the type index 0; the module then starts the c3d layer, positions it, and the
   wheel's own data (setting 615) is fed by the page.  In the simulator, calling the same entry (0x60b122dc) with the
   type index 2 on a Color Profile page issues the same start sequence (0x60b11c59 -> 0x60424b14 -> 0x61048c2d ->
   0x60b131b8 -> 0x60b1374b).

   This build calls that entry once per visit of a Color Profile page, from the row-refresh dispatcher (0x611a2780),
   which runs in the GUI task with the page's locks held - the same context the stock request runs in.  A latch byte
   makes it once per page visit; leaving the pages clears the latch.

   The dispatcher's first six bytes are re-run here (mov d0,d2 ; mov a0,a3 ; mov 80,a0 ; add a3,a0), then this code
   jumps back to 0x611a2786.  d2, a3 and the a0 computed there are saved because the settings getter uses d0-d3/a0-a1
   as scratch.  gas writes `mov source,destination`. */

        .section .text,"ax"
        .globl  hook
hook:
        mov     d0,d2
        mov     a0,a3
        mov     80,a0
        add     a3,a0
        jmp     back
