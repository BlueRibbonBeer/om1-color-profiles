"""print the simulator session's phase and error.   python -I phase.py <port> <token>"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

c = omdbg.om.Client(int(sys.argv[1]), sys.argv[2])
s = c.status()
print('phase', s.get('phase'), '| state', ((s.get('last') or {}).get('record') or {}).get('state_after'), '| error', str(s.get('error'))[:600])
