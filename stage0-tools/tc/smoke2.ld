/* link the transcription where the routine sits in the firmware */
SECTIONS {
  . = 0x608fd3dc;
  .text : { *(.text) }
}
