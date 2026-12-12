"""How the dial-category setting (896) and the family memories change with the picture mode on the cp2 build (stock
behaviour for these settings: cp2 never writes them).  A fresh instance is assumed.

    python -I dial_family.py <port> <token>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_a as V

ids = [111, 896, 897, 898, 899, 900, 901, 966, 902, 967]
a = V.Inst(int(sys.argv[1]), sys.argv[2])
if not a.wait() or not a.goto_pm():
    print('not on the Picture Mode page: %s' % (a.state(),)); sys.exit(1)
for v in (1, 0, 2, 5, 3, 6, 7, 21, 28, 9, 11, 63, 54, 55, 57, 59, 1):
    n = a.select(v)
    vals = a.read(ids)
    print('mode %2d (dial %2d): 896=%d  897..901=%s  966=%d  902=%d 967=%d' % (vals[111], n, vals[896], [vals[i] for i in (897, 898, 899, 900, 901)], vals[966], vals[902], vals[967]))
