"""print the emulator's phase, error and GUI state:  python -I st.py <port> <token>"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

d = omdbg.Dbg(int(sys.argv[1]), sys.argv[2], 'e146')
s = d.c.status()
print('phase', s.get('phase'), 'error', str(s.get('error'))[:500])
print('gui', d.state().get('gui'), 'seq', s.get('frame_seq'))
