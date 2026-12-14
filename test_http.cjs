// Offline: feed actual embedded HTTP responses into Node through a memory stream.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const { Duplex } = require('node:stream');

function readImage(file) {
  const data = fs.readFileSync(file);
  for (let i = 0x5a6; i < data.length; i++) data[i] ^= 1;
  return data;
}

function parse(input) {
  return new Promise((resolve, reject) => {
    const memory = new Duplex({
      read() { this.push(input); this.push(null); },
      write(_, encoding, done) { done(); }
    });
    // No socket, DNS, or HTTP server. Discard the outbound request bytes.
    http.get({ createConnection: () => memory }, res => {
      const chunks = [];
      res.on('data', c => chunks.push(c));
      res.on('error', reject);
      res.on('end', () => resolve({
        status: res.statusCode, type: res.headers['content-type'], body: Buffer.concat(chunks)
      }));
    }).on('error', reject);
  });
}

async function main() {
  const original = readImage(process.argv[2]);
  const candidate = readImage(process.argv[3] || 'cpsrm2scdata_160.bin');
  assert.equal(candidate.length, original.length);
  const files = ['nacl', 'nacl-util', 'sjcl', 'shs256', 'crypto'];
  const pos = [0x1537d, 0x19bee, 0x1a182, 0x204f7, 0x2289c, 0x2308c];
  for (const [i, name] of files.entries()) {
    const start = pos[i], end = pos[i + 1] - 1;
    assert.equal(original.indexOf(0, start), end);
    assert.equal(candidate.indexOf(0, start), end);
    const stock = original.subarray(start, end);
    const sep = Buffer.from(i < 2 ? '\r\n\r\n' : '\n\n');
    assert.ok(stock.includes(sep));
    const body = stock.subarray(stock.indexOf(sep) + sep.length);
    const baseline = await parse(stock).then(r => r.status, e => e.code);
    try {
      const parsed = await parse(candidate.subarray(start, end));
      assert.equal(parsed.status, 200);
      assert.equal(parsed.type, 'text/javascript');
      assert.ok(body.equals(parsed.body), 'JS differs from original');
      console.log(name, baseline, '=> 200, identical body:', body.length);
    } catch (e) {
      console.error(name, baseline, '=>', e.message);
      process.exitCode = 1;
    }
  }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
