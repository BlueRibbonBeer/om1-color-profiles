// dump PORTS.E147 (and PORTS.E146 for chaining) as JSON: E143-notation address -> model-notation address | null
const base = '/root/om-emu/emu/src/fw/';
const p = await import(base + 'ports.mjs');
const out = {};
for (const k of ['E146', 'E147']) out[k] = Object.fromEntries(Object.entries(p.PORTS[k] ?? {}).map(([a, b]) => [a, b]));
import fs from 'node:fs';
fs.writeFileSync('/mnt/c/Users/Administrator/Desktop/OMS/e147port-out/ports-e146-e147.json', JSON.stringify(out));
console.log('E147 entries:', Object.keys(out.E147).length, '| E146 entries:', Object.keys(out.E146).length);
