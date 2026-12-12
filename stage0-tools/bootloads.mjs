// stage 0 (read-only): what the camera's boot loads of a main block, by om-emu's own rule
// (src/fw/facts.mjs sectionLoader / headCopies, src/fw/sections.mjs bootLoads).
// Run in WSL from ext4 with Node 26:  cd /root/s0 && node bootloads.mjs e146 e146cp2 e147
import { readFileSync } from 'node:fs';
import { sectionLoader, headCopies } from '/root/om-emu/emu/src/fw/facts.mjs';
import { bootLoads } from '/root/om-emu/emu/src/fw/sections.mjs';

const h8 = (v) => '0x' + (v >>> 0).toString(16).padStart(8, '0');
const kb = (n) => (n / 1024).toFixed(1) + ' KiB';
for (const name of process.argv.slice(2)) {
  const img = readFileSync(`/root/s0/${name}.bin`);
  const f = sectionLoader(img);
  console.log(`\n===== ${name}: section-loader fact =====`);
  if (!f) { console.log('  none read'); continue; }
  console.log(`  loader ${h8(f.loader)}  end switch ${h8(f.switch)}  table ${h8(f.table)}  COPIED word ${h8(f.copied)}`);
  console.log(`  end words (run-time, section 1 first): ${f.ends.map(h8).join(' ')}`);
  console.log(`  reset head's copy call sites: ${f.head ? f.head.map(h8).join(' ') : 'null (not read)'}`);
  if (f.head === null) continue;
  const b = bootLoads(img, 0x60021020, f);
  const hc = headCopies(img);
  console.log(`--- reset head copies (each copies in place from the flash view) ---`);
  for (const c of hc.copies) console.log(`  call at ${h8(c.at)} -> ${h8(c.to)}: ${h8(c.dst)}..${h8(c.dst + c.len)}  ${kb(c.len)}`);
  for (const e of hc.ends) console.log(`  stored end ${h8(e.word)} = ${h8(e.end)} (at ${h8(e.at)}), never loaded by the head`);
  console.log(`--- sections (table row: dest, src; copied dest..end) ---`);
  for (const s of b.sections) console.log(`  section ${s.n}: ${h8(s.start)}..${h8(s.end)}  ${kb(s.end - s.start)}   (end word ${h8(s.word)})`);
  console.log(`--- NOT loaded: each section's tail up to the next section's start, less the head's copies ---`);
  const gaps = [...b.gaps].sort((x, y) => (y.hi - y.lo) - (x.hi - x.lo));
  let tot = 0;
  for (const g of gaps) { tot += g.hi - g.lo; if (g.hi - g.lo >= 4096) console.log(`  ${h8(g.lo)}..${h8(g.hi)}  ${kb(g.hi - g.lo)}  (past section ${g.n}'s end ${h8(g.end)})`); }
  console.log(`  (${gaps.length} ranges, ${kb(tot)} in all; those < 4 KiB not listed)`);
  console.log(`--- not shown to be loaded (?) ---`);
  for (const u of b.unshown) console.log(`  ${h8(u.lo)}..${h8(u.hi)}  ${kb(u.hi - u.lo)}  kind ${u.kind}`);
  // the caves the plan names (main-block runs of 0xff >= 4096), by loaded range
  console.log(`--- 0xff runs >= 4 KiB inside the image's used part: loaded or not ---`);
  let i = 0; const runs = [];
  while (i < img.length) { if (img[i] === 0xff) { let j = i; while (j < img.length && img[j] === 0xff) j++; if (j - i >= 4096) runs.push([i, j]); i = j; } else i++; }
  const B = 0x60021020;
  const loaded = (a) => { const c = a >>> 0; return b.head.some((x) => c >= x.start && c < x.end) || b.sections.some((x) => c >= x.start && c < x.end) ? 'loaded' : null; };
  for (const [lo, hi] of runs) {
    const parts = []; let p = B + lo; const e = B + hi;
    while (p < e) { const l = loaded(p); let q = p; while (q < e && loaded(q) === l) q += 4; parts.push(`${l ?? 'NOT loaded'}:${kb(q - p)}`); p = q; }
    console.log(`  ${h8(B + lo)}..${h8(B + hi)}  ${kb(hi - lo)}  ${parts.join(' | ')}`);
  }
}
