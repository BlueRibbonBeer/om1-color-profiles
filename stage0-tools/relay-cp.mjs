// HTTP-aware TCP relay for om-emu's play server behind a different port (the 8903 / 8905 pair; from OMS/relay2.mjs).
// Start as its own background task:  wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/wsl_relay.sh
// Rewrites Host/Origin/Referer header ports (1890x -> 890x) per request so the
// server's Host/Origin checks pass; bodies (Content-Length) pass through raw.
import net from "node:net";

// stage 0 / color-wheel work pair: 8903 = the cp2 build, 8905 = the stock OM-3 (E147) reference
const PAIRS = [[18903, 8903], [18905, 8905]];
const EMPTY = Buffer.alloc(0);

function patchHeads(block) {
  let s = block.toString("latin1");
  for (const [ext, intl] of PAIRS) {
    s = s.split(`127.0.0.1:${ext}`).join(`127.0.0.1:${intl}`);
    s = s.split(`localhost:${ext}`).join(`localhost:${intl}`);
  }
  return Buffer.from(s, "latin1");

}

function makeRelay(ext, intl) {
  net.createServer((c) => {
    const u = net.connect(intl, "127.0.0.1");
    u.on("error", () => c.destroy());
    c.on("error", () => u.destroy());
    let buf = EMPTY, state = "head", bodyLeft = 0;
    c.on("data", (chunk) => {
      buf = Buffer.concat([buf, chunk]);
      for (;;) {
        if (state === "body") {
          if (buf.length < bodyLeft) { u.write(buf); buf = EMPTY; return; }
          u.write(buf.subarray(0, bodyLeft));
          buf = buf.subarray(bodyLeft);
          bodyLeft = 0; state = "head";
        }
        const idx = buf.indexOf("\r\n\r\n");
        if (idx < 0) return;                       // wait for the full header block
        const block = buf.subarray(0, idx + 4);
        buf = buf.subarray(idx + 4);
        const text = block.toString("latin1");
        if (/transfer-encoding:\s*chunked/i.test(text)) { u.write(block); u.write(buf); c.pipe(u); c.removeAllListeners("data"); return; }
        const m = /content-length:\s*(\d+)/i.exec(text);
        const len = m ? Number(m[1]) : 0;
        u.write(patchHeads(block));
        if (len > 0) { state = "body"; bodyLeft = len; }
      }
    });
    u.pipe(c);
  }).listen(ext, "0.0.0.0", () => console.log(`relay 0.0.0.0:${ext} -> 127.0.0.1:${intl} (header rewrite)`));
}

for (const [ext, intl] of PAIRS) makeRelay(ext, intl);
