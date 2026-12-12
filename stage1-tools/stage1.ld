/* stage 1 (E146, color-wheel port): the hook site and the new code's place.
   call / jmp targets must be symbols the linker resolves (never literals): the firmware functions are named here. */
SECTIONS {
  .hook  0x603f6932 : { *(.hook) }     /* the refresh caller's last write: call writer,[d2,a2],12 (setting 866) */
  .hook2 0x6002d828 : { *(.hook2) }    /* the wheel gates' mode helper's entry: jmp mode_map (fix7) */
  .text  0x6030f05b : { *(.text) }     /* the cave between two functions inside section 1 (1349 bytes of 0xFF) */
}
reader = 0x603e94a4;                   /* A(d0 = source 0, d1 = part, a0 = setting id) -> d0 = the setting's raw value */
writer = 0x603e94bd;                   /* B(d0 = 0, d1 = 2, a0 = setting id, a1 = value): sets the setting */
getter = 0x603e63fb;                   /* the settings getter: d0 = id -> d0 = the setting's (UI) value */
rawget = 0x6040b60c;                   /* the raw property read: d0 = id -> d0 = the stored raw value */
svcobj = 0x60b7b75f;                   /* the settings service object's getter: a0 = the object; +0 handler, +12 the read fn */
