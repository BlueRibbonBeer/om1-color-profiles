#!/usr/bin/env python3
# (WSL) which inputs moved a play session into / out of a GUI state: session.json of a finished play session
import json, sys
j = json.load(open(sys.argv[1]))
want = sys.argv[2]
log = j['inputs']
for i, e in enumerate(log):
    r = e.get('record') or {}
    if r.get('state_after', '').startswith(want) and not (r.get('state_before') or '').startswith(want):
        ctx = []
        for k in range(max(0, i - 5), min(len(log), i + 1)):
            rr = log[k].get('record') or {}
            inp = log[k].get('input') or {}
            ctx.append('%s%s@%s>%s' % (inp.get('id', inp.get('type')), inp.get('action', ''), (rr.get('state_before') or '?')[6:14], (rr.get('state_after') or '?')[6:14]))
        print('seq %s client %s : %s' % (e.get('seq'), (e.get('input') or {}).get('client', '-'), '  '.join(ctx)))
