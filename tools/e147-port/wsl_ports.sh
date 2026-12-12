#!/bin/bash
# how om-emu adapts each build to the E143 reference board: the shape of PORTS / FACTS for E143, E146, E147
cd /root/om-emu/emu
N=/root/node-v26.11.1-linux-x64/bin/node
echo "--- where PORTS/FACTS/KNOBS are defined and what E147's look like"
grep -n "PORTS\.E147\|PORTS\[.E147\|FACTS\.E147\|KNOBS\.E147\|E147:" src/fw/ports.mjs | head -20
cat > /root/p3/portsinfo.mjs <<'EOM'
const base = '/root/om-emu/emu/src/fw/';
const p = await import(base + 'ports.mjs');
const m = await import(base + 'models.mjs');
const cnt = (v) => { if (v == null) return 'none'; if (Array.isArray(v)) return 'array ' + v.length; return 'object ' + Object.keys(v).length + ' keys'; };
for (const k of ['E143', 'E146', 'E147']) {
  console.log(k, 'PORTS:', cnt(p.PORTS[k]), '| FACTS:', cnt(p.FACTS[k]), '| KNOBS:', cnt(p.KNOBS[k]), '| port_via:', m.MODELS[k].port_via ?? '-', '| carry:', m.MODELS[k].carry ?? '-');
}
for (const k of ['E143', 'E146', 'E147']) {
  const P = p.PORTS[k];
  if (P && !Array.isArray(P)) {
    const ks = Object.keys(P);
    console.log(k, 'PORTS keys sample:', ks.slice(0, 6).join(' '));
    for (const key of ks.slice(0, 4)) console.log('   ', key, '->', JSON.stringify(P[key]).slice(0, 200));
  } else if (P) {
    console.log(k, 'PORTS array sample:', JSON.stringify(P.slice(0, 5)).slice(0, 500));
  }
}
console.log('exports of ports.mjs:', Object.keys(p).join(', '));
EOM
$N /root/p3/portsinfo.mjs 2>&1 | cut -c1-520 | head -40
echo "--- the first 60 lines of ports.mjs (the conventions)"
sed -n '1,60p' src/fw/ports.mjs | cut -c1-330
