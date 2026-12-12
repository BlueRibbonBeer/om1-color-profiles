#!/usr/bin/env python3
"""Append the E143 -> E146 table aliases to om-emu's ports.mjs (WSL copy).

The E146-on-E143 port firmware carries the E146 build's code layout, so the
hybrid E143 model entry must use E146's cross-build tables (ports/facts/knobs).
"""

p = "/root/om-emu/emu/src/fw/ports.mjs"
s = open(p).read()

# drop any previous partial append (a truncated comment block from a failed heredoc)
marker = "\n// E143 (hybrid entry, models.mjs)"
if marker in s:
    s = s[:s.rfind(marker)] + "\n"

tail = (
    "\n// E143 (hybrid entry, models.mjs): the E146-on-E143 port firmware carries\n"
    "// the E146 build code layout, so it uses E146 cross-build tables.\n"
    "PORTS.E143 = PORTS.E146;\n"
    "if (FACTS.E146 && !FACTS.E143) FACTS.E143 = FACTS.E146;\n"
    "if (KNOBS.E146 && !KNOBS.E143) KNOBS.E143 = KNOBS.E146;\n"
)
if "PORTS.E143 = PORTS.E146;" not in s:
    s += tail
open(p, "w").write(s)
print("ports.mjs: E143 aliased to E146 tables")
