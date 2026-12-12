import sys, json
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import om
c = om.Client(int(sys.argv[1]), sys.argv[2])
s = c.status()
last = s.get('last') or {}
rec = last.get('record') or {}
print(json.dumps({k: s.get(k) for k in ('phase', 'queue', 'idle', 'frame_seq', 'pace', 'error')}))
print('last input:', json.dumps(last.get('input')))
print('state_before/after:', rec.get('state_before'), '->', rec.get('state_after'))
