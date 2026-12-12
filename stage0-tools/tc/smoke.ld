/* stage 0: link at the runtime base of the main block */
SECTIONS {
  . = 0x60a00000;
  .text : { *(.text) }
}
