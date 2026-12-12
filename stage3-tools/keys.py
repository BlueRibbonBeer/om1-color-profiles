"""Send a key/dial sequence to a play instance and print the GUI state after each step.

    python -u -I keys.py <port> <token> <step> [<step> ...]

step: a key name (ok, menu, up, down, left, right, js_up ...), or sub+1 / sub-1 / main+1 / main-1 (a dial).
"""
import sys
import time

sys.path.insert(0, '../stage0-tools')
import omdbg


def main(argv):
    port, tok = int(argv[0]), argv[1]
    d = omdbg.Dbg(port, tok, 'e146')
    c = d.c
    st = d.state()
    print('start: phase=%s gui=%s 111=%s' % (st.get('phase'), st.get('gui'), d.setting(111)), flush=True)
    for s in argv[2:]:
        if s.startswith('sub') or s.startswith('main'):
            c.dial(s[:3], int(s[3:]))
            time.sleep(0.6)
            c.settle(max_s=3, still=2)
            time.sleep(0.4)
        else:
            c.key(s)
            time.sleep(1.4)
            c.settle(max_s=4)
            time.sleep(0.4)
        st = d.state()
        print('%-8s -> %s | %s' % (s, st.get('phase'), st.get('gui')), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
