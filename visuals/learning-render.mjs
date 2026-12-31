// Local, muted Three.js render. Serve a fixed set of in-memory files to a fresh profile.
import {spawn} from 'node:child_process';
import {existsSync} from 'node:fs';
import {mkdtemp, readdir, readFile, rm, stat} from 'node:fs/promises';
import {createServer} from 'node:http';
import {tmpdir} from 'node:os';
import {extname, join} from 'node:path';
import {randomUUID} from 'node:crypto';
import {once} from 'node:events';

const [clock, scene, assetsDir] = process.argv.slice(2);
const chrome = [process.env.CHROME_BIN, process.env.CHROMIUM_BIN,
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium',
  '/usr/bin/chromium', '/usr/bin/google-chrome', '/usr/bin/chromium-browser',
].find(p => p && existsSync(p));
if (!chrome) throw Error('Set CHROME_BIN to a Chrome or Chromium executable');
const base = '/' + randomUUID() + '/';
const MIME = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.gif': 'image/gif'};
const plan = JSON.parse(await readFile(clock, 'utf8'));
const assetNames = [];
const files = new Map([
  ['', ['text/html', '<!doctype html><meta charset="utf-8"><script type=module src="draw.js"></script>']],
  ['draw.js', ['text/javascript', await readFile(new URL('./learning-draw.mjs', import.meta.url))]],
  ['stage.mjs', ['text/javascript', await readFile(new URL('./learning-stage.mjs', import.meta.url))]],
  ['toon.mjs', ['text/javascript', await readFile(new URL('./learning-toon.mjs', import.meta.url))]],
  ['scene.mjs', ['text/javascript', await readFile(scene)]],
]);
if (assetsDir) {
  for (const name of (await readdir(assetsDir)).sort()) {
    if (name.startsWith('.')) continue;
    const type = MIME[extname(name).toLowerCase()];
    if (!type) continue;
    const full = join(assetsDir, name);
    const info = await stat(full);
    if (!info.isFile() || info.size > 20 * 1024 * 1024) continue;
    files.set('assets/' + name, [type, await readFile(full)]);
    assetNames.push(name);
  }
}
plan.assets = assetNames;
files.set('clock', ['application/json', Buffer.from(JSON.stringify(plan))]);
for (const file of ['three.module.js','three.core.js']) {
  files.set(file, ['text/javascript', await readFile(new URL('./node_modules/three/build/'+file, import.meta.url))]);
}
const total = plan.only?.length ?? plan.frames;
let browser, timer, done, fail, origin, count = 0;
const finished = new Promise((resolve,reject) => { done=resolve; fail=reject; });
function reset() {
  clearTimeout(timer);
  timer = setTimeout(() => fail(Error('No frame received for 60s at frame '+count)), 60000);
}
const server = createServer(async (req,res) => {
  const key = decodeURIComponent(req.url.slice(base.length));
  if (req.headers.host !== origin.host || !req.url.startsWith(base)) return res.writeHead(404).end();
  if (req.method === 'GET' && files.has(key)) {
    const [type, body] = files.get(key);
    res.setHeader('Content-Security-Policy', "default-src 'none'; script-src 'self'; connect-src 'self'; img-src 'self' data: blob:");
    return res.writeHead(200,{'Content-Type':type}).end(body);
  }
  if (req.method !== 'POST' || req.headers.origin !== origin.origin ||
      !['error',String(count)].includes(key) || !(Number(req.headers['content-length']) <= 8000000)) {
    return res.writeHead(400).end();
  }
  try {
    const chunks=[];
    for await (const chunk of req) chunks.push(chunk);
    const buf=Buffer.concat(chunks);
    if(key==='error') throw Error(buf.toString().slice(0,2000));
    if(!process.stdout.write(buf)) await once(process.stdout,'drain');
    count++;
    res.end('ok');
    reset();
    if(count===total) done();
  } catch(err) { res.destroy(); fail(err); }
});
// Node hangs up on a quiet connection after 5 seconds. A slow frame is quiet, not finished.
server.keepAliveTimeout = 0;
server.requestTimeout = 0;
const profile = await mkdtemp(join(tmpdir(),'eprs-learning-'));
try {
  server.listen(0,'127.0.0.1');
  await once(server,'listening');
  origin=new URL('http://127.0.0.1:'+server.address().port+base);
  reset();
  browser=spawn(chrome,['--headless=new','--mute-audio','--no-first-run','--disable-background-networking',
    '--user-data-dir='+profile, origin.href],{stdio:'ignore'});
  browser.once('error',fail);
  browser.once('exit',()=>fail(Error('Chrome stopped before frame '+count)));
  await finished;
} finally {
  clearTimeout(timer);
  server.close();
  server.closeAllConnections();
  if(browser?.pid && browser.exitCode===null && !browser.signalCode) {
    const closed=once(browser,'exit');
    browser.kill();
    await closed;
  }
  await rm(profile,{force:true,recursive:true,maxRetries:4});
}
