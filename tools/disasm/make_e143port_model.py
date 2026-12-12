#!/usr/bin/env python3
"""Rework the hybrid entry as its own model code E14P (E146-on-E143 port).

E143 is om-emu's reference model (identity port map, hardcoded facts), so a
hybrid entry under the E143 code can never use E146's tables. E14P is a fresh
ported-model code: MODELS.E14P (E146 facts, E14P bin name), PORTS/FACTS aliases,
and restore the stock E143 entry from the backup.
"""
import shutil

root = "/root/om-emu/emu/src/fw/"

# 1) models.mjs: restore stock E143 entry, insert the hybrid as E14P
models = root + "models.mjs"
bak = root + "models.mjs.bak"
stock = open(bak).read()

def entry_in(s, name):
    start = s.find("  " + name + ": {")
    assert start >= 0, name
    end = s.find("\n  },", start) + len("\n  },")
    return start, end, s[start:end]

cur = open(models).read()
_, _, hybrid = entry_in(cur, "E143")          # current hybrid (E146-derived) text

e14p = hybrid.replace("  E143: {", "  E14P: {", 1)
e14p = e14p.replace("OLY_E_143_9999_0000_0000.BIN", "OLY_E_14P_9999_0000_0000.BIN")
assert "OLY_E_14P_9999_0000_0000.BIN" in e14p

a, b, stock_e143 = entry_in(stock, "E143")    # stock E143 entry from the backup
out = stock[:a] + stock_e143 + "\n" + e14p + stock[b:]
open(models, "w").write(out)
print("models.mjs: stock E143 restored; E14P hybrid added")

# 2) ports.mjs: alias E14P (not E143) to the E146 tables
ports = root + "ports.mjs"
s = open(ports).read()
marker = "\n// E143 (hybrid entry, models.mjs)"
if marker in s:
    s = s[:s.rfind(marker)] + "\n"
tail = (
    "\n// E14P (models.mjs): the E146-on-E143 port firmware carries the E146\n"
    "// build code layout, so it uses E146 cross-build tables.\n"
    "PORTS.E14P = PORTS.E146;\n"
    "if (FACTS.E146 && !FACTS.E14P) FACTS.E14P = FACTS.E146;\n"
    "if (KNOBS.E146 && !KNOBS.E14P) KNOBS.E14P = KNOBS.E146;\n"
)
if "PORTS.E14P = PORTS.E146;" not in s:
    s += tail
open(ports, "w").write(s)
print("ports.mjs: E14P aliased to E146 tables")
