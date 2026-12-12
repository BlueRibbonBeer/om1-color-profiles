"""State-driven navigation without screenshots: every step checks the GUI state the firmware reports.

    python drv.py <port> <token> <goal> [n]
    goals: shooting | menu | pm            (get to that screen; from anywhere)
           pm_steps <n>                    (get to the Picture Mode page, then move the cursor n tiles:
                                            + = toward lower index (Vivid), - = toward higher (ART 16))
           scp                             (shooting screen, then the super control panel)
"""
import json
import sys
import time

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import om

port, token, goal = int(sys.argv[1]), sys.argv[2], sys.argv[3]
n = int(sys.argv[4]) if len(sys.argv) > 4 else 0
c = om.Client(port, token)
PM = 'ID_ST_DIRECT_PICTUREMODE'
SCP = 'ID_ST_MENU_DTL_SCP'
MENU = 'SS_MENU/'


def state():
    s = c.status()
    if s.get('phase') != 'running':
        print('PHASE', s.get('phase'), json.dumps(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=3.0):
    c.key(k)
    time.sleep(wait)
    c.settle()
    return state()


st = state()
print('start: %s' % st)
for _ in range(6):                                   # leave any page / panel / menu (MENU on the panel opens the menu)
    if PM in st or SCP in st or 'SS_MENU/' in st:
        st = key('menu')
    else:
        break
print('shooting: %s' % st)
if goal in ('menu', 'pm') or goal.startswith('pm_steps'):
    st = key('menu')
    print('menu: %s' % st)
    st = key('ok')
    print('after OK: %s' % st)
if goal.startswith('pm_steps'):
    if PM not in st:
        print('NOT ON THE PICTURE MODE PAGE - stop'); sys.exit(2)
    c.steps(n)
    time.sleep(2)
    print('after %d steps: %s' % (n, state()))
if goal == 'scp':
    st = key('ok')
    print('after OK: %s' % st)
