/* CC2 (base lineage): the hook sites, the cave and the firmware functions the code calls.
   call / jmp targets must be symbols the linker resolves (never literals). */
SECTIONS {
  .hookP 0x60540c39 : { *(.hookP) }     /* the request packer: movbu (a2),d0 ; cmp 11,d0 ; bne (6 bytes) */
  .hookM 0x60ba9c4f : { *(.hookM) }     /* the settings-being-modified handler's first four instructions (6 bytes) */
  .hookS 0x6006356f : { *(.hookS) }     /* the property setter's core: mov a1,a3 ; mov d1,d2 ; mov d0,d3 ; exthu d2 ; mov a0,a2 (5 bytes) */
  .hookG 0x60063401 : { *(.hookG) }     /* the property getter: mov d1,d3 ; mov d0,d2 ; cmp 0,a0 ; bne (6 bytes) */
  .hookA 0x60463765 : { *(.hookA) }     /* the node's handle accessor: mov (0xa32e8d30),a0 (6 bytes) */
  .text  0x6030f05b : { *(.text) }      /* the cave between two functions inside section 1 (1349 bytes of 0xFF) */
}
pack_next = 0x60540c5a;                 /* the packer's family-12 test */
pack_copy = 0x60540c3f;                 /* the packer's stock zone copy for a native family 11 */
mod_next  = 0x60ba9c55;                 /* the modified handler after the replaced instructions */
set_next  = 0x60063574;                 /* the setter's core after the five replaced instructions */
get_a     = 0x60063407;                 /* the getter: no object given, find it */
get_b     = 0x60063417;                 /* the getter: read from the object */
getter = 0x603e63fb;                    /* (d0 = setting id) -> d0 = the setting's UI value */
reader = 0x603e94a4;                    /* (d0 = 0, d1 = part, a0 = setting id) -> d0 = the setting's raw value */
writer = 0x603e94bd;                    /* (d0 = 0, d1 = 2, a0 = setting id, a1 = value): sets the setting; uses d3 */
pget   = 0x60063401;                    /* (d0 = property, d1 = part, a0 = 0) -> d0 = the property's value */
pset   = 0x600634b2;                    /* (d0 = property, d1 = part, a0 = 0, a1 = value): call with [d2,d3,a2,a3],40 */
pfind  = 0x60062554;                    /* (d0 = property) -> a0 = the property object */
pread  = 0x60063aa1;                    /* (d0 = property, d1 = part, a0 = object) -> d0 = the value */
