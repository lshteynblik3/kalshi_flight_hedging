// Render index.html frame by frame into an MP4 for LinkedIn / X.
//   cd web && python -m http.server 8780 &
//   node render_video.js --out hedge-your-flight-home.mp4 --seconds 42 --fps 30
// Needs: npm i playwright (or the preinstalled one), ffmpeg on PATH.
const {chromium} = require('playwright');
const {execFileSync} = require('child_process');
const fs = require('fs'), path = require('path');

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const W = +arg('w', 1080), H = +arg('h', 1350), FPS = +arg('fps', 30), SEC = +arg('seconds', 30);
const FROM = +arg('from', 0), TO = +arg('to', 1);   // fraction of the replay window
const OUT = arg('out', 'hedge-your-flight-home.mp4'), URL = arg('url', 'http://localhost:8780/index.html#video');
const DECK = arg('deck', '');                       // optional local deck.gl bundle (offline)
const dir = fs.mkdtempSync(path.join(require('os').tmpdir(), 'frames-'));

(async () => {
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']});
  const p = await b.newPage({viewport: {width: W, height: H}, deviceScaleFactor: 1});
  if (DECK) await p.route('https://unpkg.com/**', r => r.fulfill({path: DECK, contentType: 'application/javascript'}));
  await p.goto(URL);
  await p.waitForFunction(() => window.__ready, {timeout: 180000});
  await p.waitForTimeout(1500);
  const span = await p.evaluate(() => window.__span());
  const N = Math.round(FPS * SEC), t0 = Date.now();
  for (let i = 0; i < N; i++) {
    const m = span * (FROM + (TO - FROM) * i / (N - 1));
    await p.evaluate(m => window.__seek(m), m);
    await p.screenshot({path: path.join(dir, `f${String(i).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 92});
    if (i % 30 === 0) process.stdout.write(`\r${i}/${N} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  await b.close();
  // hold the last frame for 2 s so the final numbers can be read
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(FPS), '-i', path.join(dir, 'f%05d.jpg'),
    '-vf', `tpad=stop_mode=clone:stop_duration=2,format=yuv420p`, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23',
    '-movflags', '+faststart', OUT]);
  fs.rmSync(dir, {recursive: true});
  console.log(`\nwrote ${OUT}`);
})();
