"""stage 4: open the page of <mode> on a blank instance and save frames: shot.png, and one per action.
    python -I shot.py <port> <token> <mode> <outdir> ["act;act;..."]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg
from PIL import Image

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
outdir = sys.argv[4]
acts = (sys.argv[5] if len(sys.argv) > 5 else '').split(';')
os.makedirs(outdir, exist_ok=True)
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.0):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:])); time.sleep(1.0)
    elif act.startswith('main:'):
        c.dial('main', int(act[5:])); time.sleep(1.0)
    c.settle(max_s=4)


def shot(name):
    png = c.frame()
    p = os.path.join(outdir, name + '.png')
    open(p, 'wb').write(png)
    im = Image.open(__import__('io').BytesIO(png))
    print('%s: %s %s' % (name, im.size, im.mode))


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        one('key:menu', 1.8)
    else:
        break
one('key:menu', 2.0); one('key:ok', 2.0)
print('page: %s' % gui()[:60])
shot('page')
for i, a in enumerate(acts):
    if a:
        one(a)
        shot('act%d-%s' % (i + 1, a.replace(':', '-')))
        print('  after %s: %s' % (a, gui()[:50]))
d.detach()
