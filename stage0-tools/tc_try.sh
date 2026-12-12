#!/bin/bash
# Assemble one instruction per file, print the encoding and what objdump (binary mode, as PITFALLS uses) reads back.
AS=/root/binutils-2.43/gas/as-new
OC=/root/binutils-2.43/binutils/objcopy
OD=/root/binutils-2.43/binutils/objdump
W=/tmp/tctry; rm -rf $W; mkdir -p $W; cd $W
try() { # line
  printf ' .set G, 0x605b4d6a\n .text\n .globl _s\n_s:\n %s\n' "$1" > t.s
  rm -f t.o t.bin
  if $AS -o t.o t.s 2>err.txt && $OC -O binary -j .text t.o t.bin 2>>err.txt; then
    back=$($OD -D -b binary -m mn10300 --adjust-vma=0x60a00000 t.bin 2>/dev/null | tail -n +8 | sed -E 's/^[0-9a-f]+:\s+(( [0-9a-f]{2})+)\s*/\1 | /' | tr -s ' ' | paste -sd ';')
    printf '%-28s %-18s %s\n' "$1" "$(xxd -p t.bin | tr -d '\n')" "$back"
  else
    printf '%-28s FAIL: %s\n' "$1" "$(tr '\n' ' ' < err.txt | cut -c1-100)"
  fi
}
for l in "mov 111,d0" "mov 111,d3" "mov 111,a0" "mov 902,d0" "mov 902,d1" "mov 902,d3" "mov 902,a2" \
         "cmp 111,d0" "cmp 902,d0" "cmp 902,d2" "cmp 111,d2" "add 921,d2" "add -921,d2" \
         "mov (G),d0" "mov (G),d1" "movhu (G),d0" "movhu (G),d3" "movbu (G),d0" "movbu (G),d3" \
         "mov d0,(G)" "mov d3,(G)" "movhu d3,(G)" "movbu d3,(G)" \
         "mov 0x60600000,a3" "mov 0x60600000,a0" "mov 0x12345678,d2" "mov 0x12345678,a1" \
         "calls (a2)" "call 0x60600004,[],0" "jmp 0x60600000" "btst 54,d0" "btst 1,d3" "btst 256,d0" \
         "cmp 5397,d0" "cmp 0x1415,d0" "movhu (G),d0" "mov (0x605b4d6a),d0" "movhu (8,a3),d3" "movbu (a3),a1" "movbu d1,(a3)" \
         "setlb" "lsetlb" "llt" "setln" "ret [],0" "retf [],0" "retf [d2,d3,a2,a3],16" "movm [d2,d3,a2,a3],(sp)" "movm (sp),[d2,d3,a2,a3]" \
         "inc d0" "inc4 d0" "clr d0" "extbu d0" "exthu d0" "exth d0" "asl2 d2" "lsr 2,d3" "and 63,d3" "jmp (a3)" "jmp (a0)" "bra 1f\n1: nop" "call foo\nfoo: ret [],0"; do
  try "$l"
done
