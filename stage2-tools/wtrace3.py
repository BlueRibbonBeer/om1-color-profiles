"""stage 4: execution trace from the menu (OK opens the picture mode page), read back from the emulator's file even when
the firmware faults during the trace (the debug session closes on a fault; the file is read straight from WSL).

    python -I wtrace2.py <port> <token> <mode> "<pre inputs>" "<traced inputs>" <out.jsonl> [tail lines]
Prints the last instructions before the end (pc, opcode, the registers) with calls and indirect jumps marked.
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
pre, traced = sys.argv[4], sys.argv[5]
outp = sys.argv[6]
tail = int(sys.argv[7]) if len(sys.argv) > 7 else 80
LO, HI = 0x60021020, 0x60708120
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:300])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(cc, act):
    if act.startswith('key:'):
        cc.key(act[4:])
    elif act.startswith('sub:'):
        cc.dial('sub', int(act[4:]))
    elif act.startswith('main:'):
        cc.dial('main', int(act[5:]))
    then = time.sleep
    then(1.8)
    cc.settle(max_s=5)
    then(0.4)


print('start state:', gui(), flush=True)
if gui() == '?':
    c.power(1); time.sleep(9); one(c, 'key:menu')
print('after boot+menu:', gui(), flush=True)
for _ in range(6):
    g = gui()
    print('exit loop sees:', g, flush=True)
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g:
        one(c, 'key:menu')
    else:
        break
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
one(c, 'key:menu')                      # the menu / super control panel, where OK opens the picture mode page
print('after the menu key:', gui(), flush=True)
print('mode %d: %s  111 = %s' % (mode, gui(), d.setting(111)), flush=True)
for a in [x for x in pre.split(';') if x]:
    one(c, a)
subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c', 'rm -f /tmp/p0/exec.jsonl; mkdir -p /tmp/p0'], check=True)
d.detach()
c.settle()
st = c.dbg({'op': 'state'})
assert st.get('ok') and st.get('state') == 'running', st
c.dbg({'op': 'halt'})
r = c.dbg({'op': 'trace', 'exec': '/tmp/p0/exec.jsonl', 'format': 'jsonl', 'from': LO, 'to': HI})
print('trace:', json.dumps(r)[:300], flush=True)
try:
    for act in traced.split(';'):
        if not act:
            continue
        if act.startswith('key:'):
            c.inp({'type': 'key', 'id': act[4:], 'action': 'down'})
            r = c.dbg({'op': 'cont', 'maxMs': 250})
            c.inp({'type': 'key', 'id': act[4:], 'action': 'up'})
            r = c.dbg({'op': 'cont', 'maxMs': 2500})
        else:
            c.dial('sub' if act.startswith('sub:') else 'main', int(act.split(':')[1]))
            r = c.dbg({'op': 'cont', 'maxMs': 3000})
        print('%s: %s' % (act, json.dumps(r)[:200]), flush=True)
        if not r.get('ok') or r.get('stop') != 'halt':
            break
finally:
    try:
        r = c.dbg({'op': 'trace', 'off': True})
        print('trace off:', json.dumps(r)[:200])
    except Exception as e:
        print('trace off failed (expected after a fault): %s' % str(e)[:200])
print('phase=%s' % c.status().get('phase'))
data = subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c',
                       'sync; ls -la /tmp/p0/exec.jsonl; cat /tmp/p0/exec.jsonl'], capture_output=True).stdout
open(outp, 'wb').write(data)
lines = [x for x in data.decode('utf-8', 'replace').splitlines() if x.startswith('{')]
print('%s: %d instructions traced' % (outp, len(lines)))
recs = []
for x in lines[-tail * 3:]:
    try:
        recs.append(json.loads(x))
    except ValueError:
        pass
# keep the last `tail` instructions, marking calls (0xdd/0xcd), jmp (0xdc/0xcc/0xca) and ret
shown = 0
for r in recs[::-1]:
    op = r.get('op', '')
    pc = r.get('pc', '')
    mark = ''
    if op in ('0xdd', '0xcd'):
        mark = '  <call'
    elif op in ('0xdc', '0xcc', '0xca'):
        mark = '  <jmp'
    elif op in ('0xdf', '0xde'):
        mark = '  <ret'
    if shown < tail:
        shown += 1
    else:
        break
out = []
for r in recs[::-1][:shown]:
    out.append('pc %s op %s d0=%s d1=%s d2=%s d3=%s a0=%s a1=%s a2=%s a3=%s sp=%s%s' % (
        r.get('pc'), r.get('op'), r.get('d0'), r.get('d1'), r.get('d2'), r.get('d3'), r.get('a0'), r.get('a1'),
        r.get('a2'), r.get('a3'), r.get('sp'),
        '  <call' if r.get('op') in ('0xdd', '0xcd') else '  <jmp' if r.get('op') in ('0xdc', '0xcc', '0xca') else
        '  <ret' if r.get('op') in ('0xdf', '0xde') else ''))
for x in reversed(out):
    print('   ' + x)
