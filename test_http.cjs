// Offline: feed actual embedded HTTP responses into Node through a memory stream.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const { Duplex } = require('node:stream');

function header(eol, cache) {
  return Buffer.from([
    'HTTP/1.1 200 OK', 'Content-Type: text/javascript', 'Cache-Control: ' + cache, '', ''
  ].join(eol));
}

const control = header('\r\n', 'Public,max-age=3600');
const broken = header('\n', 'Public,max-age=3600');
const fixed = header('\r\n', 'public,no-cache');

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
    http.get({ createConnection: () => memory, insecureHTTPParser: false }, res => {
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
  if (!process.argv[2] || process.argv.length > 4) {
    throw new Error('Usage: node test_http.cjs ORIGINAL.bin [PATCHED.bin]');
  }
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
    const patched = candidate.subarray(start, end);
    const before = i < 2 ? control : broken;
    const after = i < 2 ? control : fixed;
    assert.ok(stock.subarray(0, before.length).equals(before), name + ': unexpected original header');
    assert.ok(patched.subarray(0, after.length).equals(after), name + ': unexpected patched header');
    const body = stock.subarray(before.length);
    const baseline = await parse(stock).then(r => r.status, e => e.code);
    try {
      if (i < 2) assert.equal(baseline, 200);
      else assert.ok(['HPE_CR_EXPECTED', 'HPE_INVALID_HEADER_TOKEN'].includes(baseline),
        'expected the strict parser to reject LF headers');
      const parsed = await parse(patched);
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
