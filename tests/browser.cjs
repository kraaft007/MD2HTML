// Optional integration tests. Run from the repo with Playwright and Poppler.
const {chromium, webkit} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {mkdirSync, readFileSync, writeFileSync} = require('node:fs');
const {resolve} = require('node:path');
const {pathToFileURL} = require('node:url');
const out = resolve('outputs/browser');
mkdirSync(out, {recursive:true});
const url = path => pathToFileURL(resolve(path)).href;
const run = (cmd,...args)=>execFileSync(cmd,args,{encoding:'utf8'});
const rows = Array.from({length:160}, (_,i)=>'ROW-'+String(i+1).padStart(3,'0'));
const sample = `<!doctype html><html><head><style>
:root{--accent:#8039bc} body {background:#182330;color:#fff}
#panel {display:none!important} h1{color:var(--accent)!important}
@page {margin:2in} td{padding:5px}
</style></head><body><h1>First marker</h1><p style="color:red">Keep **literal**</p>
<script>window.bad=1</script><img src="missing.png" alt="Map" onerror="window.bad=2">
<img src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==">
<svg viewBox="0 0 100 10" width="100"><circle cx="5" cy="5" r="4" fill="orange"/></svg>
<table>${rows.map(x=>'<tr><td>'+x+'</td><td>parts</td></tr>').join('')}</table>
<p>Last marker</p></body></html>`;
const input = out + '/Report.HTML';
writeFileSync(input, sample);
const generated = out + '/finder.html';
run('python3','-B','-c',`from web import launch
from unittest.mock import patch
import sys,shutil
with patch.object(launch.subprocess, 'run') as job:
    launch.launch_file(sys.argv[1])
shutil.move(job.call_args[0][0][-1],sys.argv[2])`,input,generated);
const cli = out + '/Report.print.html';
run('python3','-B','md2print.py',input,'--theme','forest','--no-open');
const guide = out+'/Guide.print.html';
run('python3','-B','md2print.py','examples/Guide-Lessons1.md','--theme','ocean','--no-open','-o',guide);

async function pdf(page, name, label) {
  const path = out+'/'+name+'.pdf';
  await page.pdf({path,preferCSSPageSize:true,printBackground:true});
  const text = run('pdftotext','-layout',path,'-');
  const pages = text.split('\f').filter(s=>s.trim());
  assert(pages.length > 1);
  assert.deepEqual(text.match(/ROW-\d+/g),rows);
  assert(text.includes('First marker') && text.includes('Last marker') && text.includes('**literal**'));
  assert(!text.includes('Print / Save as PDF'));
  for (const [index, sheet] of pages.entries()) {
    assert(sheet.includes('Page '+(index+1)+' of '+pages.length), 'missing page number '+(index+1));
    assert.equal(sheet.split(label).length,2,'filename count on page '+(index+1));
    assert(sheet.includes('Date:'),'missing date');
  }
  const bbox = run('pdftotext','-bbox',path,'-');
  const first = bbox.match(/xMin="([.\d]+)"[^>]*>First<\/word>/);
  assert(first && Math.abs(Number(first[1])-(name==='cli'?36:54)) < 2,first?.[0]);
  console.log(name, pages.length,'pages,',rows.length,'rows in order, labels and left margin verified');
}

const diagramCLI = out + '/diagram.print.html';
run('python3','-B','md2print.py','tests/diagram.html','--no-open','-o',diagramCLI);

async function checkNumberLayout(page,table,ext,mode) {
  for (const media of ['screen','print']) {
    await page.emulateMedia({media});
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    const broken = await table.evaluate(t=>{
      const cells = t.querySelectorAll('th:nth-child(2),td:not(:first-child)');
      const range = document.createRange();
      return [...cells].filter(cell=>{
        range.selectNodeContents(cell.querySelector('strong') || cell);
        return range.getClientRects().length !== 1 || cell.scrollWidth > cell.clientWidth;
      }).map(cell=>cell.textContent);
    });
    assert.deepEqual(broken,[],[ext,mode,media].join(' '));
  }
  await page.emulateMedia({media:null});
}

async function checkNumbers(page,browser) {
  // Exercise imported column widths and wrapping on nested formatting.
  const style = `<style>table{width:100%;table-layout:fixed!important}
    table th:nth-child(2){width:22px}
    table th, table td strong{overflow-wrap:anywhere;word-break:break-all;white-space:normal}</style>`;
  const headers = ['Category','Items','Shown at least once','Opened in work','Never shown or opened'];
  const data = [['Reference documents','2,196','70%','14%','16%'],
    ['All','9,895','−2.75 %','1 234,56','($8,900.00)']];
  const html = style+'<table><thead><tr>'+headers.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+
    data.map(row=>'<tr>'+row.map(v=>'<td><strong>'+v+'</strong></td>').join('')+'</tr>').join('')+'</tbody></table>';
  const md = [headers,headers.map(()=>'---'),...data].map(row=>'| '+row.join(' | ')+' |').join('\n');
  for (const [ext,source] of [['html',html],['md',md]]) {
    await page.setInputFiles('#fileInput',{name:'counts.'+ext,mimeType:'text/plain',buffer:Buffer.from(source)});
    const table = page.locator((ext==='md'?'#doc-content':'#html-preview')+' table').first();
    await table.locator('th',{hasText:'Items'}).waitFor();
    for (const mode of ext==='md'?['theme']:['theme','original']) {
      if (ext==='html') await page.selectOption('#htmlMode',mode);
      await checkNumberLayout(page,table,ext,mode);
      const sourcePath = out+'/counts.'+ext;
      const target = sourcePath+'-'+mode+'.html';
      writeFileSync(sourcePath,source);
      run('python3','-B','md2print.py',sourcePath,'--no-open','-o',target,...(mode==='original'?['--keep-original']:[]));
      const converted = await browser.newPage({viewport:{width:720,height:960}});
      await converted.goto(url(target));
      await checkNumberLayout(converted,converted.locator('table'),ext,'converter '+mode);
      await converted.close();
    }
  }
}

async function checkSidebar(page) {
  const dark = await page.locator('html').evaluate(el=>el.classList.contains('dark'));
  const headings = await page.locator('#panel h3').evaluateAll(nodes=>nodes.map(node=>{
    const css = getComputedStyle(node);
    return [css.color,css.fontWeight,css.textTransform];
  }));
  assert.equal(headings.length,10);
  for (const heading of headings)
    assert.deepEqual(heading,[dark?'rgb(94, 234, 212)':'rgb(6, 112, 95)','700','uppercase']);
}

async function checkDiagram(page) {
  const nodes = Array.from({length:5}, (_,i) =>
    `<g class="node"><text x="10" y="${30+i*60}">Row ${i}</text></g>`).join('');
  const chart = `<figure class="diagram"><svg class="flowchart" id="tall" viewBox="0 0 100 300">
    ${nodes}</svg><figcaption>Key</figcaption></figure>`;
  await page.setInputFiles('#fileInput',{name:'chart.html',mimeType:'text/html',buffer:Buffer.from(chart)});
  const split = page.locator('#splitDiagrams');
  const parts = page.locator('#html-preview .flow-part');
  await split.waitFor();
  assert.equal(await split.isChecked(),false);
  assert.equal(await parts.count(),0);
  await split.check();
  for (const mode of ['original','theme']) {
    await page.selectOption('#htmlMode',mode);
    assert.deepEqual(await parts.evaluateAll(rows=>rows.map(row=>
      [...row.querySelectorAll('text,figcaption')].map(item=>item.textContent)
    )), [['Row 0','Row 1'],['Row 2'],['Row 3','Row 4','Key']]);
  }
  await page.setInputFiles('#fileInput','tests/diagram.html');
  await page.locator('#html-preview #flow-light').waitFor();
  assert.equal(await split.isChecked(),false);
  assert.equal(await split.isVisible(),false);
  await page.locator('.theme-chip',{hasText:'Default'}).click();
  const brief = page.locator('#html-preview .brief');
  for (const media of ['screen', 'print']) {
    await page.emulateMedia({media});
    assert.deepEqual(await brief.evaluate(box=>{
      const css = getComputedStyle(box);
      const title = getComputedStyle(box.querySelector('.callout-title'));
      return [css.backgroundColor,css.borderTopColor,css.borderTopWidth,css.borderRadius,
        css.padding,title.color,title.fontWeight];
    }), ['rgb(233, 240, 246)','rgb(6, 112, 95)','2px','10px','16px 20px','rgb(6, 112, 95)','600']);
  }
  await page.emulateMedia({media:null});
  for (const mode of ['theme','original','cli']) {
    if (mode === 'cli') await page.goto(url(diagramCLI));
    else await page.selectOption('#htmlMode',mode);
    await page.emulateMedia({media:'print'});
    if (mode !== 'original') {
      const bubble = page.locator(mode === 'cli' ? '.nod' : '#html-preview .nod');
      assert.deepEqual(await bubble.evaluate(el=>{
        const css = getComputedStyle(el);
        return [css.backgroundColor,css.borderTopColor,css.borderRadius,css.padding,
          getComputedStyle(el,'::before').width,getComputedStyle(el,'::after').width];
      }),['rgb(233, 240, 246)','rgb(75, 96, 117)','22px','12px 18px','16px','9px']);
    }
    const result = await page.evaluate(()=>{
      const doc = document.querySelector('#html-preview')?.shadowRoot || document;
      const style = selector => getComputedStyle(doc.querySelector(selector));
      return {
        text:doc.querySelector('body').innerText,
        key:style('.legend .swatch').backgroundColor,
        only:style('figure:last-of-type .diagram-dark').display,
        fill:style('.node rect').fill,
        anchor:style('.label text').textAnchor,
        arrow:style('.flowchart-link').stroke
      };
    });
    assert.equal(result.only,'block');
    assert.equal(result.key,'rgb(6, 112, 95)');
    assert.equal(result.fill,'rgb(233, 240, 246)');
    assert.equal(result.anchor,'middle');
    assert.equal(result.arrow,'rgb(75, 96, 117)');
    assert.match(result.text,/^Printed article/);
    assert.doesNotMatch(result.text,/Sidebar link|Diagram source|Toggle appearance|Duplicate/);
    for (const entry of ['Keep this note','Keep caption','Keep these details','Keep example','Step key']) assert(result.text.includes(entry),mode + ' missing ' + entry);
    await page.emulateMedia({media:null});
  }
}

async function check(engine) {
  const browser=await engine.launch();
  try {
    const page=await browser.newPage({viewport:{width:1350,height:950}});
    page.setDefaultTimeout(5000);
    const errors=[], requests=[];
    page.on('pageerror',err=>errors.push(err.message));
    page.on('request',req=>{if(/^https?:/.test(req.url())) requests.push(req.url())});
    await page.route(/^https?:/, route => route.abort());
    await page.goto(url('web/index.html'));
    const heading=page.locator('#html-preview h1').first();
    const colour=()=>heading.evaluate(el=>getComputedStyle(el).color);
    await checkSidebar(page);
    const initialMode = await page.innerText('#modeSwitch');
    await page.click('#modeSwitch');
    await page.reload();
    await checkSidebar(page);
    assert.notEqual(await page.innerText('#modeSwitch'), initialMode);
    await page.setInputFiles('#fileInput',input);
    await heading.waitFor();
    assert.equal(await heading.innerText(),'First marker');
    assert.match(await page.innerText('#loadMessage'),/skips scripts in imported HTML/);
    assert.match(await page.innerText('#loadMessage'),/Missing image/);
    assert.equal(await page.locator('#html-preview svg circle').count(),1);
    assert.equal(await page.locator('#html-preview img').evaluate(e=>e.naturalWidth),1);
    await page.fill('#marginLeft','0.75');
    await page.selectOption('#footerLeft','date');
    await page.selectOption('#footerRight','pagenum');
    for (const [theme, rgb] of Object.entries({
      'Default':'74, 108, 247','Ocean Blue':'30, 58, 95','Warm Amber':'124, 74, 3',
      'Slate Gray':'26, 32, 44','Forest Green':'27, 67, 50'
    })) {
      await page.locator('.theme-chip',{hasText:theme}).click();
      assert.equal(await colour(), 'rgb('+rgb+')');
    }
    assert.equal(await colour(),'rgb(27, 67, 50)');
    assert.equal(await page.inputValue('#marginLeft'),'0.75');
    if (engine===chromium) await pdf(page,'themed','Report.HTML');
    await page.selectOption('#htmlMode','original');
    assert.equal(await colour(),'rgb(128, 57, 188)');
    assert(await page.isVisible('#panel'));
    assert.equal(await page.evaluate(()=>window.bad),undefined);
    if (engine===chromium) await pdf(page,'original','Report.HTML');
    await page.selectOption('#htmlMode','theme');
    await page.fill('#h1Color','#123456');
    page.once('dialog', d=>d.accept('Custom test'));
    await page.getByText('Save as Theme',{exact:true}).click();
    await page.locator('.theme-chip',{hasText:'Default'}).click();
    await page.locator('.theme-chip',{hasText:'Custom test'}).click();
    assert.equal(await colour(),'rgb(18, 52, 86)');
    await page.selectOption('#htmlMode','original');
    await page.fill('#bodySize','15');
    assert.equal(await page.inputValue('#htmlMode'),'theme');
    assert.equal(await page.locator('#html-preview p').first().evaluate(el=>getComputedStyle(el).fontSize),'20px');
    await page.evaluate(()=>{
      const transfer = new DataTransfer();
      transfer.items.add(new File(['<h1>Dropped</h1><p>ok</p>'],'drop.HTM',{type:'text/html'}));
      document.querySelector('#preview-wrap').dispatchEvent(new DragEvent('drop',{dataTransfer:transfer}));
    });
    await page.locator('#html-preview h1',{hasText:'Dropped'}).waitFor();
    await page.setInputFiles('#fileInput',{name:'empty.html',mimeType:'text/html',buffer:Buffer.from(' ')});
    await page.locator('#loadMessage',{hasText:'empty'}).waitFor();
    assert.equal(await heading.innerText(),'Dropped');
    await page.setInputFiles('#fileInput',guide);
    await page.locator('#html-preview h1',{hasText:'Persistence Guide'}).first().waitFor();
    assert.equal(await page.locator('#html-preview .print-header').count(),0);
    await page.setInputFiles('#fileInput','examples/Guide-Lessons1.md');
    await page.locator('#doc-content h1').first().waitFor();
    assert.equal(await page.isVisible('#htmlMode'),false);
    await checkNumbers(page,browser);
    await checkDiagram(page);
    await page.goto(url(generated));
    await heading.waitFor();
    assert.equal(await heading.innerText(),'First marker');
    assert.equal(await page.evaluate(()=>window.bad),undefined);
    await page.screenshot({path:out+'/'+engine.name()+'.png'});
    await page.goto(url(cli));
    assert.equal(await page.locator('h1').innerText(),'First marker');
    if(engine===chromium) await pdf(page,'cli','Report.HTML');
    assert.deepEqual(errors,[]);
    assert.deepEqual(requests,[]);
    assert.equal(readFileSync(input,'utf8'),sample);
    console.log(engine.name(), browser.version(), 'offline picker, 5 presets, custom theme, original, margins, diagram, image, drop, empty file, guide, Markdown, Finder payload, CLI, dark mode persistence and unchanged source verified');
  } finally { await browser.close(); }
}
(async()=>{for(const engine of [chromium,webkit]) await check(engine)})().catch(e=>{console.error(e);process.exitCode=1});
