// Renders the README images in light and dark. Usage: node assets/src/render.cjs
// The README uses .webp copies (quality 90) to keep the page light: convert the PNGs after rendering.
const { chromium } = require('playwright');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

(async () => {
  const browser = await chromium.launch();
  for (const [name, width] of [['hero', 1280], ['demo', 1100]]) {
    for (const theme of ['light', 'dark']) {
      const page = await browser.newPage({ viewport: { width, height: 600 }, deviceScaleFactor: 2 });
      await page.goto(pathToFileURL(path.join(__dirname, `${name}.html`)).href, { waitUntil: 'networkidle' });
      await page.evaluate((t) => document.documentElement.classList.toggle('dark', t === 'dark'), theme);
      await page.evaluate(() => document.fonts.ready);
      await page.locator('.card').screenshot({
        path: path.join(__dirname, '..', `${name}-${theme}.png`),
        omitBackground: true,
      });
      await page.close();
    }
  }
  await browser.close();
})();
