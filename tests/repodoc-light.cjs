// Check both document paths, independently of the macOS controls' light/dark mode.
const {webkit, chromium} = require('playwright');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {resolve} = require('node:path');

const markdown = '# Title\n\n## Section\n\n### Detail\n\nBody [link](#here) and `inline`.\n\n    block\n\n> quote\n\n| A | B |\n|---|---|\n| 1 | 2 |';
const html = '<h1>Title</h1><h2>Section</h2><h3>Detail</h3><p>Body <a href="#here">link</a> and <code>inline</code>.</p><pre><code>block</code></pre><blockquote>quote</blockquote><table><tr><th>A</th></tr></table>';

async function check(engine) {
  const browser = await engine.launch();
  try {
    const page = await browser.newPage({colorScheme:'light'});
    page.setDefaultTimeout(4000);
    await page.goto(pathToFileURL(resolve('web/index.html')).href);
    for (const [ext,content,root] of [['md',markdown,'#doc-content'],['html',html,'#html-preview body']]) {
      await page.setInputFiles('#fileInput',{name:'test.'+ext,mimeType:'text/plain',buffer:Buffer.from(content)});
      await page.locator(root+' h1').waitFor();
      for (const media of ['screen','print']) {
        await page.emulateMedia({media});
        const css = (selector, key='color') => page.locator(root+' '+selector).first().evaluate((node,k)=>getComputedStyle(node)[k],key);
        for (const [sel,color] of Object.entries({
          p:'19, 33, 46',h1:'74, 108, 247',h2:'6, 112, 95',h3:'31, 95, 174',
          a:'6, 112, 95','p code':'91, 47, 184','pre code':'19, 40, 59',blockquote:'75, 96, 117'
        })) assert.equal(await css(sel),'rgb('+color+')',ext+' '+media+' '+sel);
        for (const [sel,bg] of Object.entries({th:'233, 240, 246','p code':'239, 233, 251',pre:'237, 243, 248'}))
          assert.equal(await css(sel,'backgroundColor'),'rgb('+bg+')',ext+' '+media+' '+sel);
        assert.match(await css('p','fontFamily'),/^-apple-system, (BlinkMacSystemFont|"system-ui"), system-ui, /);
        assert.match(await css('code','fontFamily'),/ui-monospace/);
        assert.equal(await css('p','fontSize'),'16px');
        assert.equal(await css('h1','fontSize'),'32px');
      }
      await page.emulateMedia({media:'screen'});
      const bg = ()=>page.locator('#preview-container').evaluate(el=>getComputedStyle(el).backgroundColor);
      assert.equal(await bg(),'rgb(246, 249, 252)');
      await page.locator('.theme-chip',{hasText:'Ocean Blue'}).click();
      assert.equal(await bg(),'rgb(255, 255, 255)');
      await page.locator('.theme-chip',{hasText:'Default'}).click();
      assert.equal(await bg(),'rgb(246, 249, 252)');
      if (ext==='html') {
        await page.selectOption('#htmlMode','original');
        assert.equal(await bg(),'rgb(255, 255, 255)');
      }
      console.log('PASS',engine.name(),ext,'RepoDoc light preview, print and switching');
    }
  } finally { await browser.close(); }
}
(async()=>{for (const engine of [webkit,chromium]) await check(engine)})().catch(e=>{console.error(e);process.exitCode=1});
