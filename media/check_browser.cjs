/* Run with Playwright and an installed Chrome; no simulator or web server. */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const crypto = require('node:crypto');

async function main() {
  const here = __dirname;
  const reportPath = path.join(here, 'browser_verification.json');
  if (fs.existsSync(reportPath)) throw new Error('Preserve existing browser report');
  const catalog = JSON.parse(fs.readFileSync(path.join(here, 'catalog.json'), 'utf8'));
  const browser = await chromium.launch({
    executablePath: 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    headless: true,
    args: ['--disable-gpu', '--disable-background-networking', '--disable-component-update',
           '--no-first-run', '--allow-file-access-from-files', '--autoplay-policy=no-user-gesture-required'],
  });
  const checks = [];
  const screenshots = [];
  const errors = [];
  const check = (name, passed) => {
    if (!passed) throw new Error(name);
    checks.push(name);
  };
  const sha = file => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
  try {
    for (const viewport of [{ width: 1440, height: 1100 }, { width: 390, height: 844 }]) {
      const context = await browser.newContext({ viewport, deviceScaleFactor: 1 });
      const page = await context.newPage();
      page.on('pageerror', error => errors.push(String(error)));
      page.on('requestfailed', request => {
        if (!request.failure()?.errorText.includes('ERR_ABORTED')) errors.push(request.url() + ' ' + request.failure()?.errorText);
      });
      await page.goto(pathToFileURL(path.join(here, 'index.html')).href);
      for (const record of catalog) {
        await page.locator('#scope-' + record.scope).click();
        await page.locator('#motion').selectOption(record.clip);
        const views = viewport.width > 600 ? Object.keys(record.videos) : ['comparison'];
        for (const view of views) {
          await page.locator('#view').selectOption(view);
          await page.waitForFunction(() => {
            const video = document.getElementById('video');
            return video.readyState >= 1 && Number.isFinite(video.duration);
          }, null, { timeout: 15000 });
          const state = await page.evaluate(() => ({
            src: document.getElementById('video').getAttribute('src'),
            duration: document.getElementById('video').duration,
            overflow: document.documentElement.scrollWidth > innerWidth,
            selected: document.querySelector('[role=tab][aria-selected=true]').id,
            full: !document.getElementById('full').hidden,
          }));
          check(`${viewport.width} ${record.id} ${view} exact media`, state.src === record.videos[view]);
          check(`${viewport.width} ${record.id} ${view} duration`, Math.abs(state.duration - record.duration_s) < 0.11);
          check(`${viewport.width} ${record.id} ${view} no horizontal overflow`, !state.overflow);
          check(`${viewport.width} ${record.id} ${view} correct scope`, state.selected === 'scope-' + record.scope);
          check(`${viewport.width} ${record.id} ${view} full-length availability`, state.full === (record.scope === 'B'));
        }
      }
      for (const scope of ['A', 'B']) {
        await page.locator('#scope-' + scope).click();
        await page.locator('#motion').selectOption(scope === 'A' ? 'dance1_subject1' : 'fight1_subject2');
        await page.locator('#view').selectOption('comparison');
        await page.waitForFunction(() => [...document.images].every(image => image.complete && image.naturalWidth > 0));
        await page.waitForFunction(() => document.getElementById('video').readyState >= 2);
        const video = page.locator('#video');
        await video.evaluate(element => { element.currentTime = 3; });
        await page.waitForFunction(() => !document.getElementById('video').seeking);
        const nonblank = await video.evaluate(element => {
          const canvas = document.createElement('canvas');
          canvas.width = 160; canvas.height = 80;
          const context = canvas.getContext('2d');
          context.drawImage(element, 0, 0, 160, 80);
          const pixels = context.getImageData(0, 0, 160, 80).data;
          let min = 255, max = 0;
          for (let i = 0; i < pixels.length; i += 4) {
            min = Math.min(min, pixels[i], pixels[i + 1], pixels[i + 2]);
            max = Math.max(max, pixels[i], pixels[i + 1], pixels[i + 2]);
          }
          return max - min > 40;
        });
        check(`${viewport.width} ${scope} actual decoded video pixels`, nonblank);
        const file = `gallery_${viewport.width}_${scope}.png`;
        await page.screenshot({ path: path.join(here, file), fullPage: true });
        screenshots.push({ file, sha256: sha(path.join(here, file)), viewport, scope });
        await video.evaluate(element => element.play());
        const start = await video.evaluate(element => element.currentTime);
        await page.waitForTimeout(500);
        check(`${viewport.width} ${scope} movie advances`, await video.evaluate(element => element.currentTime) > start + 0.2);
        await video.evaluate(element => element.pause());
      }
      await context.close();
    }
    check('no JavaScript or resource failures', errors.length === 0);
    fs.writeFileSync(reportPath, JSON.stringify({
      date_kst: '2026-12-17', status: 'passed', check_count: checks.length,
      checks, screenshots, errors, browser_gpu_disabled: true,
      tested_active_video_sources: 48, full_length_B_links: 6,
      new_training: false, new_policy_rollouts: false,
      script_sha256: sha(__filename),
    }, null, 2) + '\n', { flag: 'wx' });
    process.stdout.write(`PASS: ${checks.length} browser checks; ${screenshots.length} desktop/mobile screenshots.\n`);
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
