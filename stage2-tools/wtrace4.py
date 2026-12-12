"""stage 4: execution trace of the FIRST build of the picture mode page on a freshly started instance (the build
faults with an unknown row item; the trace file survives the fault).
    python -I wtrace4.py <port> <token> <mode> <out.jsonl> [tail] [lo hi]
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
outp = sys.argv[4]
tail = int(sys.argv[5]) if len(sys.argv) > 5 else 60
LO = int(sys.argv[6], 16) if len(sys.argv) > 6 else 0x61000000
HI = int(sys.argv[7], 16) if len(sys.argv) > 7 else 0x61600000
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:300])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
print('after boot:', gui()[:70], flush=True)
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        key('menu', 1.8)
    else:
        break
print('before the page: %s  111 = %s' % (gui()[:70], d.setting(111)), flush=True)
subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c', 'rm -f /tmp/p0/exec.jsonl; mkdir -p /tmp/p0'], check=True)
d.detach()
c.settle()
st = c.dbg({'op': 'state'})
assert st.get('ok') and st.get('state') == 'running', st
c.dbg({'op': 'halt'})
r = c.dbg({'op': 'trace', 'exec': '/tmp/p0/exec.jsonl', 'format': 'jsonl', 'from': LO, 'to': HI})
print('trace:', json.dumps(r)[:200], flush=True)
try:
    c.inp({'type': 'key', 'id': 'menu', 'action': 'down'}); r = c.dbg({'op': 'cont', 'maxMs': 200})
    c.inp({'type': 'key', 'id': 'menu', 'action': 'up'}); r = c.dbg({'op': 'cont', 'maxMs': 2500})
    print('menu:', json.dumps(r)[:120], (c.status().get('last') or {}).get('record', {}).get('state_after'), flush=True)
    c.inp({'type': 'key', 'id': 'ok', 'action': 'down'}); r = c.dbg({'op': 'cont', 'maxMs': 200})
    c.inp({'type': 'key', 'id': 'ok', 'action': 'up'}); r = c.dbg({'op': 'cont', 'maxMs': 4000})
    print('ok:', json.dumps(r)[:200], flush=True)
except Exception as e:
    print('session ended: %s' % str(e)[:200])
try:
    c.dbg({'op': 'trace', 'off': True})
except Exception:
    pass
print('phase=%s %s' % (c.status().get('phase'), str(c.status().get('error'))[:200]))
data = subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c', 'sync; cat /tmp/p0/exec.jsonl'], capture_output=True).stdout
open(outp, 'wb').write(data)
lines = [x for x in data.decode('utf-8', 'replace').splitlines() if x.startswith('{')]
print('%s: %d instructions traced' % (outp, len(lines)))
recs = []
for x in lines[-tail * 4:]:
    try:
        recs.append(json.loads(x))
    except ValueError:
        pass
for r in recs[-tail:]:
    op = r.get('op', '')
    mark = '  <call' if op in ('0xdd', '0xcd') else '  <jmp' if op in ('0xdc', '0xcc', '0xca') else '  <ret' if op in ('0xdf', '0xde') else ''
    print('   pc %s op %-4s d0=%s d1=%s d2=%s d3=%s a0=%s a1=%s a2=%s a3=%s sp=%s%s' % (
        r.get('pc'), op, r.get('d0'), r.get('d1'), r.get('d2'), r.get('d3'), r.get('a0'), r.get('a1'), r.get('a2'),
        r.get('a3'), r.get('sp'), mark))
