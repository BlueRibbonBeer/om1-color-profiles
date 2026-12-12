SECTIONS {
  . = 0x608fd3dc;
  .text : { *(.text) }
}
/* firmware functions and words, named for the assembler (absolute symbols) */
diagsw     = 0xa340c7fc;
name_str   = 0x60a34fe4;
query1     = 0x602e1db1;
query2     = 0x602ec3a8;
printf_like = 0x609d840e;
