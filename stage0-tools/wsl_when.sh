#!/bin/bash
echo "now: $(date '+%F %T')"
stat -c '%y  %n' /tmp/s0pub /tmp/s0pub/*.tbl /root/s0/*.tbl /root/s0/*.txt /root/s0/bootloads.mjs 2>/dev/null
echo "--- last inputs of the two sessions (time, token) ---"
python3 - <<'PY'
import json
for m, d in (('E14P', '20261126-115359'), ('E147', '20261126-184527')):
    p = '/root/om-emu/emu/out/play/%s/%s/session.json' % (m, d)
    j = json.load(open(p))
    log = j.get('log') or j.get('inputs') or []
    print(m, 'keys:', list(j.keys())[:14], 'entries:', len(log))
    import datetime
    for e in log[-4:]:
        inp = e.get('input', {})
        print('   seq %s lab_ns %s  %s %s %s client=%s' % (e.get('seq'), e.get('lab_ns'), inp.get('type'), inp.get('id', ''), inp.get('action', '') or inp.get('detents', ''), inp.get('client', '-')))
    for k in ('stop', 'quit', 'end', 'close', 'reason', 'phase'):
        if k in j: print('   %s: %s' % (k, str(j[k])[:200]))
PY
