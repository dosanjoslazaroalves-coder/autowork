const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '../tauri-app/web');
const server = http.createServer((req, res) => {
  const file = path.resolve(root, '.' + (req.url === '/' ? '/index.html' : req.url));
  if (!file.startsWith(root + path.sep)) { res.writeHead(403); return res.end(); }
  try {
    res.setHeader('Content-Type', file.endsWith('.js') ? 'text/javascript' : file.endsWith('.css') ? 'text/css' : 'text/html');
    res.end(fs.readFileSync(file));
  } catch { res.writeHead(404); res.end(); }
});
(async () => {
  let browser;
  try {
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    browser = await chromium.launch({ channel: 'msedge', headless: true });
    const page = await browser.newPage({ viewport: { width: 1440, height: 940 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(`http://127.0.0.1:${server.address().port}`);
    await page.waitForFunction(() => document.querySelector('#orb-state').textContent === 'DISCONNECTED');
    assert.equal(await page.locator('#send-button').isDisabled(), true);
    assert.equal(await page.locator('#page-home .side-stack').count(), 0);
    await page.locator('[data-page="diagnostics"]').click();
    assert.equal(await page.locator('#transcript-text').isVisible(), true);
    await page.locator('[data-page="settings"]').click();
    assert.equal(await page.locator('input[type="range"]').count(), 7);
    await page.locator('[data-page="home"]').click();
    await page.locator('#command-input').fill('primeira linha\n'.repeat(15));
    assert.ok(await page.locator('#command-input').evaluate(el => el.getBoundingClientRect().height) <= 105);
    await page.locator('#command-input').fill('');
    await page.locator('#attachment-input').setInputFiles({name:'contexto.md',mimeType:'text/markdown',buffer:Buffer.from('Conteúdo de teste')});
    await page.waitForFunction(() => !document.querySelector('#attachment-preview').hidden);
    assert.ok((await page.locator('#attachment-preview').innerText()).includes('contexto.md'));
    await page.locator('#attachment-preview button').click();
    await page.locator('#attachment-input').setInputFiles({name:'binario.exe',mimeType:'application/octet-stream',buffer:Buffer.from([0,1,2])});
    assert.equal(await page.locator('#attachment-preview').isHidden(),true);
    const safety = await page.evaluate(async () => {
      const {renderMessageContent} = await import('/js/message-content.js');
      const box = document.createElement('div');
      renderMessageContent(box, '<img src=x onerror=alert(1)>\n**negrito**\n```js\n<script>alert(1)</script>\n```');
      return { executable: box.querySelectorAll('img,script').length, bold:box.querySelector('strong')?.textContent, code:box.querySelector('code')?.textContent };
    });
    assert.equal(safety.executable, 0); assert.equal(safety.bold, 'negrito');
    assert.ok(safety.code.includes('<script>'));
    await page.screenshot({path:path.resolve(__dirname,'../docs/mission06/after.png'),fullPage:true});
    assert.deepEqual(errors, []);
    console.log('PASS: disconnected state, diagnostics, settings, composer bounds, safe Markdown, no JS errors.');
  } finally { await browser?.close(); server.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
