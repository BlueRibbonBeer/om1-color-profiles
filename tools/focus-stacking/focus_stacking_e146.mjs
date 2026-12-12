// E146 (OM-1 Mark II) firmware 1.3 stacking eligibility, directly executed in om-emu.
// OM_EMU_MODEL=E146 node focus_stacking_e146.mjs EMU_DIR MAIN.BIN CARD.omsd OUT.json
// Lens hardware is not emulated. Substitute only the two query results, then run
// the actual eligibility routine. This tests the branch, not capture or merging.
// Port of caduceus-om3's tools/emulator/focus_stacking.mjs (fs1, PR #79) to E146.
const [EMU, IMAGE, CARD, OUT] = process.argv.slice(2);
const fs = await import('node:fs');
const { createHash } = await import('node:crypto');
const zlib = await import('node:zlib');
const { expandImage } = await import(EMU + '/src/fw/expand.mjs');
const { loadBlock } = await import(EMU + '/bin/run.mjs');
const { Player } = await import(EMU + '/src/lab/player.mjs');
const { PLAYER_PARSER } = await import(EMU + '/scenarios/session_replay.mjs');
const { cardFromImage } = await import(EMU + '/src/lab/sdcard.mjs');
const { Debugger } = await import(EMU + '/src/debug/debugger.mjs');
let c0 = cardFromImage(new Uint8Array(fs.readFileSync(CARD)));
const card = { open: () => c0, save: (x) => { c0 = x; } };
const env = { rom: expandImage(new Uint8Array(fs.readFileSync(IMAGE))), resBlock: loadBlock(), createHash, card,
  deflate: (b, l) => new Uint8Array(zlib.deflateSync(b, { level: l })), inflate: (b) => new Uint8Array(zlib.inflateSync(b)) };
const pl = new Player({ ...PLAYER_PARSER, no_browser: true, idle: 'off', a15: 'on', out: '<out>',
  no_wait_on_error: true, device: 'tft' }, { ...env, wallClock: () => performance.now() / 1000 });
pl.open_session();
const s = pl.session, lab = s.lab;
s.idle_slice(lab.lab_time() + 1500e6);
const dd = Debugger.attach(lab.sim, { lab });
const saved = dd.m.getRegs().slice();
const SP = ((saved[8] - 0x800) & ~3) >>> 0, STUB = 0xa7f00000;
const u32b = (v) => [v & 255, v >> 8 & 255, v >> 16 & 255, v >>> 24 & 255];

// E146 1.3: fcs_check_focus_stacking_enable 0x608fd3dc; query1 0x602e1db1 (exclusion),
// query2 0x602ec3a8 (lens-record capability byte at +119091); patch site 0x608fd3f2.
const ROUTINE = 0x608fd3dc, QUERY1 = 0x602e1db1, QUERY2 = 0x602ec3a8;
const DEBUG_WORD = 0xa340c7fc;             // the diagnostic print's gate word (btst bit 9)
const PATCH_SITE = 0x608fd3f2;             // c9 04 bne reject -> cb cb nop nop
const original = [QUERY1, QUERY2].map((a) => lab.sim.read(a, 5).slice());
const debugWord = lab.sim.read(DEBUG_WORD, 4).slice();
const siteBytes = lab.sim.read(PATCH_SITE, 2);
const patched = siteBytes[0] === 0xcb && siteBytes[1] === 0xcb;
console.log(`build under test: ${patched ? 'PATCHED (cbcb)' : 'stock (' + Array.from(siteBytes).map((b) => b.toString(16)).join('') + ')'} at ${PATCH_SITE.toString(16)}`);
const results = [];
try {
  // Disable only this routine's optional diagnostic print, so it cannot wait on a task.
  dd.write(DEBUG_WORD, Uint8Array.from([0, 0, 0, 0]));
  // call ROUTINE, mask 0x80 (saves d2), 8 bytes of arg stack — as its thunk calls it.
  dd.write(STUB, Uint8Array.from([0xdd, ...u32b(ROUTINE - STUB), 0x80, 0x08, 0xcb]));
  for (const [name, excluded, capability, wantStock] of [
    ['unlisted-af-lens', 0, 0, 0], ['listed-af-lens', 0, 1, 1],
    ['excluded-unlisted-lens', 1, 0, 0], ['excluded-listed-lens', 1, 1, 0],
  ]) {
    // mov value,d0; ret [],4: stand in for the hardware queries, not the decision.
    dd.write(QUERY1, Uint8Array.from([0x80, excluded, 0xdf, 0x00, 0x04]));
    dd.write(QUERY2, Uint8Array.from([0x80, capability, 0xdf, 0x00, 0x04]));
    const r = saved.slice();
    r[2] = 0x22222222; r[3] = 0x33333333; r[6] = 0x66666666; r[7] = 0x77777777;
    r[8] = SP; r[9] = STUB; r[14] = 0; dd.m.setRegs(r);
    let steps = 0;
    while ((dd.m.getRegs()[9] >>> 0) !== STUB + 7 && steps < 1000) { dd.m.step(); steps++; }
    const g = dd.m.getRegs();
    const want = name === 'unlisted-af-lens' && patched ? 1 : wantStock;
    results.push({ name, want, got: g[0] >>> 0, returned: (g[9] >>> 0) === STUB + 7,
      registers: g[2] === r[2] && g[3] === r[3] && g[6] === r[6] && g[7] === r[7] && (g[8] >>> 0) === SP });
  }
} finally {
  [QUERY1, QUERY2].forEach((a, i) => dd.write(a, original[i]));
  dd.write(DEBUG_WORD, debugWord); dd.m.setRegs(saved);
}
fs.writeFileSync(OUT, JSON.stringify(results, null, 2));
console.log(JSON.stringify(results));
process.exitCode = results.every((r) => r.returned && r.registers && r.got === r.want) ? 0 : 1;
