/* stage 2, build H2: two row-list stubs for the picture-mode page's chooser, and a post-write hook that makes the
   settings library run the picture-mode refresh when one of the profiles' own settings was written.

   1. stubs (as build H1): the chooser's switch jumps through a table to a short stub per picture-mode value which loads
      a row list into a3 and its length into d0, then branches to the common code at 0x611ae281.  Values 54..59 point here.

   2. post-write hook.  The settings library's writer ends with (0x603e7f33):
          cmp 0,a3 ; beq done ; add 24,a3 ; mov (a3),d0 ; cmp 0,d0 ; beq done ; mov (a3),a0 ; calls (a0)
      i.e. "if the setting's property record has a callback at +24, call it".  The stock monochrome family settings
      (126, 127, 128, 129) have one, 0x603f33bf: "if the picture mode value is 3, run the refresh caller 0x603f6818".
      The profiles' settings (903.., 968.., 978.., 981..) have no record, so nothing ran and the effective settings
      only followed at the next refresh.  The six bytes `cmp 0,a3 ; beq ; add 24,a3` become `jmp post_write ; nop`:
      the stock path is reproduced, and a setting without a callback whose id is in our list gets cb_profile, the same
      callback with the condition "picture mode value in 54..59".
      Entered with a3 = the record (or 0) and d3 = the setting id; d0 and a0 are the only registers it changes, as stock. */

        .section .text,"ax"
        .globl  stub_colour
stub_colour:
        mov     list_colour,a3
        mov     3,d0
        jmp     cont

        .globl  stub_mono
stub_mono:
        mov     list_mono,a3
        mov     5,d0
        jmp     cont

        .globl  post_write
post_write:
        cmp     0,a3
        beq     pw_check                /* no property record (the profiles' settings have none): only ours can apply */
        add     24,a3
        mov     (a3),d0                 /* the record's callback */
        cmp     0,d0
        bne     pw_call
pw_check:
        mov     ids,a0                  /* none: ours? */
pw_loop:
        movhu   (a0),d0
        cmp     0,d0
        beq     pw_done
        cmp     d0,d3
        beq     pw_ours
        add     2,a0
        bra     pw_loop
pw_ours:
        mov     cb_profile,d0
pw_call:
        mov     d0,a0
        calls   (a0)
pw_done:
        mov     d3,d0                   /* the stock code goes on with the setting id in d0 */
        jmp     pw_cont

/* the stock 0x603f33bf with "value == 3" replaced by "54 <= value <= 59" */
        .globl  cb_profile
cb_profile:
        add     -4,sp
        mov     111,d0
        call    inner,[d2,d3,a2,a3],20
        mov     d0,d1
        add     -54,d1
        cmp     5,d1
        bhi     cp_out
        clr     d0
        call    caller,[d2],88
cp_out:
        clr     d0
        ret     [],4

        .balign 2
ids:
        .hword  903, 904, 905, 906, 907, 908          /* colour sets: sharpness, contrast */
        .hword  968, 969, 970, 971, 972, 973          /* monochrome sets: sharpness, contrast */
        .hword  978, 979, 980, 981, 982, 983          /* monochrome sets: colour, filter */
        .hword  0
