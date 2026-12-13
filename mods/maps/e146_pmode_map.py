"""E146 / E14P picture-mode structure map (runtime addresses in the 0x60021020 image).

Every address below was located in the flashable base image
(out-fs1/E1431900-fs1-2bytes-only.BIN, main block sha256 d21d4b5c...) and
cross-checked against the OM-5 II recipe (caduceus-om5 firmware/om5ii/color_profiles.py).
Names in CAPS follow that recipe where the structure is the same.
"""
import struct

BASE = 0x60021020

# --- the picture mode value list and its 40 x 64 B record table (setting 111) ---------------
# descriptor DB @0x605fe3fc (1607 x 20 B): {u16 id, u16 key, u32 records, u32 values, u16 bytes, u16 stride, u16, u8, u8}
DESC_DB = 0x605fe3fc
DESC_N = 1607
D111 = {'id': 111, 'rec': 0x605ecaa8, 'val': 0x605e7010}      # MODE_COLORTONE
D504 = {'id': 504, 'rec': 0x605ef0e8, 'val': 0x605e7274}      # raw-edit 1
D505 = {'id': 505, 'rec': 0x605efae8, 'val': 0x605e7314}      # raw-edit 2
N_MODES = 40                                                   # 40 entries + the implicit sentinel read
VALUES = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32, 11, 33, 34, 35, 36, 37,
          38, 39, 40, 41, 16, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 61, 62, 63]
# 54..59 are absent: 54-56 Color Profile 1-3, 57-59 Monochrome Profile 1-3 (as E148 / E147).

# --- group membership (34 B records, 17 x u16) ----------------------------------------------
# E148: {111, 111, 361, 903, 989, 3200, 0...}; E146 carries one more word (1710):
GROUP_111 = 0x605a50b6
GROUP_111_WORDS = (111, 111, 1710, 361, 3200, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)

# --- value -> resource label (8 B rows {value, label}) and its row count in code ----------------
LBL_TABLE = 0x6151c2b4           # 67 rows: 39 base rows (7..62), 27 ART-variant rows {u16 type, u16 art, label},
                                 # then the row of the sentinel {63, 0xd11 "Instant Film"}; lookups are by value
LBL_COUNT_SITE = 0x611c5ede      # `mov 67,d2` (8a 43): the count, immediate at +1
LBL_COUNT = 67

# --- SCP carousel (20 B rows {family, value, label, type, availability}) ---------------------
CAR_TABLE = 0x61506c28          # 40 rows, no descriptor found; referenced from code
CAR_AVAIL = [0x157, 0x158, 0x159, 0x15a, 0x15b, 0x15c, 0x15d, 0x361, 0x24a, 0x414, 0x415, 0x15f,
             0x416, 0x417, 0x161, 0x418, 0x419, 0x41a, 0x41b, 0x41c, 0x41d, 0x41e, 0x41f, 0x420,
             0x166, 0x421, 0x422, 0x423, 0x424, 0x425, 0x426, 0x427, 0x428, 0x429, 0x42a, 0x42b,
             0x42c, 0x594, 0x595, 0x59f]

# --- rules -------------------------------------------------------------------------------------
RULE_REC = 0x605c93c4           # {u16 id 0x3b7b, u16 3200, u32 clause_ptr, u16 21, u16 0, u32 0, u32 0}
RULE_CLAUSES = 0x605af2fc       # 21 x 16 B {cond_ptr, cond_n, mask_ptr, mask_n=40, tag}; six more clauses with
                                # the same kind of mask sit further on (0x605af4a4, 4b4, 4c4, 4dc, 4ec, 4fc)
RULE_PHOTO_MODE_CLAUSES = [     # 5 of the clauses whose mask spans the 40 picture-mode values
    (0x605af2fc, [(44, 1), (0, 0)], 0x605aefdc, 0xd2a),
    (0x605af34c, [(598, 1)], 0x605af1bc, 0x1d7),
    (0x605af39c, [(146, 1), (0, 0)], 0x605af07c, 0x92),
    (0x605af3ec, [(2138, 1)], 0x605aefdc, 0x85a),
    (0x605af43c, [(15209, 1), (0, 0)], 0x605af07c, 0xd2a),
]
MASKS = {                        # 40 x {u16 value, u16 mapped}
    0x605aefdc: 'partial (first 8 identity, rest -> 1)',
    0x605af07c: 'partial (first 9 identity, rest -> 1)',
    0x605af11c: 'identity',
    0x605af1bc: 'all -> 1 (Natural)',
    0x605af25c: 'partial (first 8 identity, rest -> 1)',
}

# --- family selector ---------------------------------------------------------------------------
FAMILY_SEL = 896                 # MODE_COLORTONE_DIAL; allowed [897, 898, 899, 900, 966]
FAMILY_ALLOWED = [897, 898, 899, 900, 966]
CC2_SELECT = 902                 # MODE_COLOR_CREATOR_2_SELECT (0..3)
MONO_SELECT = 967                # MODE_MONOCHROME_CREATOR_SELECT (0..3)


def desc_record(img, rid):
    """The descriptor DB record of setting id rid: (records, values, bytes, stride)."""
    for i in range(DESC_N):
        o = DESC_DB - BASE + 20 * i
        if struct.unpack_from('<H', img, o)[0] == rid:
            _, key, rec, val, nbytes, stride = struct.unpack_from('<HHIIHH', img, o)
            return rec, val, nbytes, stride
    raise KeyError(rid)


# =====================================================================================================
# v2 (2026-11-26): EVERY table keyed by the picture-mode value list, and the code sites that bound it.
# Found by scanning the main block for tables whose rows carry VALUES in order at any stride and key width,
# then reading each one's consumers in a linear objdump of the GUI code (0x61050000..0x612d0000), then
# confirming on a live session which pcs read which table (debug-API log watchpoints over a tile move, a
# super-control-panel dial step and a menu close/reopen).
# =====================================================================================================
NEW_VALUES = [54, 55, 56, 57, 58, 59]      # Color Profile 1-3, Monochrome Profile 1-3
CP, MONO = [54, 55, 56], [57, 58, 59]
N_NEW = len(NEW_VALUES)
N_EXT = N_MODES + N_NEW                   # 46
INS = N_MODES - 1                         # new rows go BEFORE the sentinel, so 63 (Instant Film) stays last
V_COLOR_CREATOR, V_MONOCHROME = 21, 3     # the stock modes the new rows are modelled on
TEXT_CP = [0xabd, 0xabe, 0xabf]           # "Color Profile 1..3" (present in all 17 language tables)
TEXT_MONO = [0xac5, 0xac6, 0xac7]         # "Monochrome Profile 1..3"

# The 64 B records are 4 u32 + zeros and are INDEX-aligned with the value list (record i belongs to VALUES[i]).
# Record word k = the RAW value written into setting group_111[1+k] when that list entry is selected (group 111 =
# {111, 111, 1710, 361}: word 0 -> setting 111, the raw picture mode the engine knows; word 1 -> 1710; word 2 ->
# 361, the ART type). The user-visible value is the reverse lookup: the first record whose word 0 equals the raw
# value in 111, e.g. raw 9 -> index 8 -> 21 "Color Creator". Raw modes: 1 Vivid, 2 Natural, 3 Muted, 4 Portrait,
# 5 Monochrome ({5,1,0,0}), 6 Custom, 7 i-Enhance, 9 Color Creator, 10 Underwater, 100..124 ART ({100+n, 0, type, 0}).
# Raw 54..59 (the new rows) are NOT engine picture modes: the image does not change.
# Label table rows 0..38 are the 39 modes before the sentinel; rows 39..65 are {u16 variant, u16 art, label}
# ({1, 362, 0xa75} = Pop Art I ...) and row 66 is {63, 0xd11 "Instant Film"}.

# --- label tables: 8 B rows {u32 value, u32 id}, by-value (0x611b7e15), count 67 in code ----------------
LBL2 = 0x6151efa4                          # second copy of LBL_TABLE (identical), EVF
LBL3 = 0x615765f4                          # {value, artwork id}: 40 rows (63 at row 39) + 27 ART-variant rows;
                                           # the super control panel's Picture Mode cell
LBL_SITES = [                              # (pointer imm32 site, count-immediate site) of `mov imm32,aN; mov 67,dN`
    (0x611c5eda, 0x611c5edf),              # LBL_TABLE
    (0x611c9f34, 0x611c9f39),              # LBL2
    (0x6122009b, 0x612200a0),              # LBL3, label lookup
    (0x612200e1, 0x612200e6),              # LBL3, the mode carousel's value list
    (0x61220188, 0x6122018d),
]

# --- page tables: 12 B rows {u32 value, u32 icon id, u32 shared}; 12 B descriptors {u16 sid, u16 count, ptr} ---
PM_PAGE = [(0x614f0418, 0x614edb30), (0x6154c174, 0x61549c84)]     # setting 111: 40 still rows; the 13 movie
                                                                   # rows after them belong to setting 0x60c and stay
# The direct Picture Mode page's own three tables, named by the descriptor block at 0x61518d58 (12 descriptors of
# 40 B; setting 111's is the first). Static data -- the tiles' names and icons are read straight from here, by
# value -- so a row with label id 0 draws a nameless tile.
PTBL_DESC = 0x61518d58
PTBL = [                                  # (rows, row layout) -- 40 rows each, count at desc + 12 / + 24 / + 36
    (0x615182ec, 'label'),                 # {u32 value, u16 4, u16 label id, u32 shared}
    (0x61518670, 'iconA'),                 # {u32 value, u16 3, u16 icon id, u32 shared}
    (0x615189ec, 'iconB'),
]
PTBL_SHARED = 0x615182b0                # the rows' shared pointer; the descriptor's own word is 0x615182b4
PTBL_DESC_SHARED = 0x615182b4

# --- other by-value tables -------------------------------------------------------------------------
ICON_DESC = [(0x61601bc0, 0x61601bc4), (0x61601c68, 0x61601c6c)]   # {u32 sid, ptr, count} entries (504, 497)
ICON_TABLE = 0x61601588                    # 40 x {u32 value, u32 icon id}
AVAIL2 = 0x61600fe8                        # 40 x {u32 value, u32 availability setting}, raw-edit side
AVAIL2_PTR, AVAIL2_COUNT = 0x612b6ce5, 0x612b6ce9   # the imm32; `mov 40,d0` (80 28) -> 46
# Ordinal tables (value -> 1-based position), 4 copies: 0x6151da24, 0x6151f9cc, 0x615216f0, 0x61522fe8. Left
# untouched on purpose: their only visible consumer stores the ordinal and never reads it back, and an unknown
# value follows the same path the stock movie modes (253..255) already take.

# --- SCP carousel (0x61506c28): code that bounds it by 40 or names its interior -----------------------
CAR_SCP_PTRS = [0x611b769b, 0x611b76f8, 0x611b7c4a, 0x611b7c9c, 0x611b7cfb]      # imm32 sites -> new table
CAR_SCP_PTRS_OFF = [(0x611b766a, 4), (0x611b76bc, 4), (0x611b762d, 16)]            # -> new table + offset:
                                               # +4 the value column, +16 the availability column
CAR_SCP_LAST = 0x611b7d57                    # -> the LAST row (sentinel 63): prev() wraps onto it by pointer
CAR_SCP_COUNTS = [0x611b7c39, 0x611b7c85, 0x611b7681, 0x611b76d3]      # `cmp 40,dN` -> 46 (next(), find-by-value x2)
CAR_SCP_LAST_INDEX = 0x611b7d4b              # `mov 39,d2` -> 45
# --- PM carousel (0x614fe7f0) ------------------------------------------------------------------------
CAR_PM_PTRS = [0x611a3d21, 0x611a3eb1, 0x611a3ed5, 0x611a3fce]
CAR_PM_PTRS_OFF = [(0x611a3fd9, 8)]          # the availability column of row 0 (a diagnostic print)
CAR_PM_COUNT = 0x611a3f08                    # `mov 40,d2` (8a 28), the count -> 46

# Rule clauses are 16 B {u32 cond, u16 cond_n, u16 rule, u32 mask, u16 mask_n, u16 0}; the picture-mode mask
# (40 x {u16 value, u16 mapped}) is referenced by 27 clauses, not all of them under RULE_REC's 21.


# Words in the image whose four bytes happen to spell an address inside one of the old picture-mode tables
# without being a pointer: diagnostic strings (the ...totalPage, ...cancelPairing, ::setFocusStackingWarningDisp
# families), small-number byte tables, and the bytes of other instructions. None is preceded by an 0xfc/0xfe
# opcode (every 32-bit address operand of MN10300 code is) and none sits in a pointer table; the aligned ones
# were each read in context. cp_build.py refuses the build when a word points into a freed table and is
# neither repointed nor listed here.
COINCIDENCES = (
    0x6022831d, 0x60228399, 0x602bc949, 0x60439662, 0x604ba5f1, 0x606bc75a,
    0x606f2b0b, 0x607e1741, 0x607f073e, 0x60b68957, 0x60c030dd, 0x60c1dc4f,
    0x60cee2ee, 0x60de9e28, 0x60deb064, 0x60dec512, 0x60dece01, 0x60def3b7,
    0x60e000c1, 0x60e084c7, 0x60e17d08, 0x60e18c72, 0x60e19cb0, 0x60e31b17,
    0x60e36127, 0x60e4bde3, 0x60e4bdfe, 0x60e4be17, 0x60e4d84d, 0x60e5482c,
    0x60e56221, 0x60e580b5, 0x60e580dd, 0x60e58fa5, 0x60e5e18c, 0x60e5ea60,
    0x60e937ad, 0x60e938ca, 0x60e93993, 0x60e93a38, 0x60e93a79, 0x60e93a96,
    0x60e93b99, 0x60e93bba, 0x60ea7916, 0x60ec1606, 0x60ec2a99, 0x60ec2af5,
    0x60ec5e06, 0x60ee0992, 0x60f0c4b5, 0x6107a57e, 0x61154600, 0x612cb5e0,
    0x612cb5f0, 0x612ed1a6, 0x612f9ca6, 0x613022eb, 0x61302310, 0x6130233f,
    0x613215cd, 0x61346cf8, 0x61349914, 0x61349ff7, 0x6135164e, 0x616bf150,
    0x616cae9d, 0x617c5e0a, 0x617c5e66, 0x617cb297, 0x617d6e91, 0x618d7ca8,
    0x61a1defd, 0x61a3a4ca, 0x61a57350, 0x61a57634, 0x61a6d213, 0x61a76b6b,
    0x61a949e5,
)
