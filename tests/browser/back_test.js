// Back test for the direction-B racing pages (Playwright, run against a running copy).
//   NODE_PATH=$(npm root -g) node tests/browser/back_test.js [base] [width]
// horse -> race -> another horse in that race -> its trainer, sorting and paging on the way;
// then Back three times: one step each, on the right page, with its sort kept.
const { chromium } = require('playwright');
const BASE = process.argv[2] || 'http://127.0.0.1:8099';
const W = Number(process.argv[3] || 1440);
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? 'PASS ' : 'FAIL ') + msg); if (!cond) fails++; };
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: W, height: 900 } });
  const p = await ctx.newPage();
  const errs = []; p.on('pageerror', e => errs.push(String(e)));
  const ready = () => p.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 15000 });
  const go = async (fn) => { await Promise.all([p.waitForNavigation({ waitUntil: 'load' }), fn()]); await ready(); };
  const hlen = () => p.evaluate(() => history.length);
  const sortOf = () => p.evaluate(() => { const th = document.querySelector('#races-in th[aria-sort], #tbl th[aria-sort]'); return th ? th.textContent.trim() + ':' + th.getAttribute('aria-sort') : ''; });
  const trail = () => p.evaluate(() => [...document.querySelectorAll('#sdc-trail li')].map(li => li.textContent.trim()).join(' > '));
  const backLabel = () => p.evaluate(() => (document.querySelector('a[data-back] .bk') || {}).textContent);

  // 1. the horse; sort by speed and use the surface filter: no Back step
  await p.goto(BASE + '/horse?id=2100009107'); await ready();
  const h0 = await hlen();
  await p.click('#races-in button.th[data-sort="sp"]');
  await p.click('#races-in [data-seg="t"]');
  ok(await hlen() === h0, 'sorting and filtering add no Back step');
  ok(/s=sp/.test(p.url()) && /w=t/.test(p.url()), 'sort and filter are in the address: ' + p.url().replace(BASE, ''));
  // 2. the race; sort by odds
  await go(() => p.click('#races-in a.lk[href*="8618.5303"]'));
  ok(p.url().includes('/race?id=8618.5303'), 'race page opened');
  ok(await p.isVisible('text=You came from her page'), 'her row is marked');
  await p.click('#tbl button.th[data-sort="odds"]');
  ok(/s=odds/.test(p.url()), 'race sort in the address');
  // 3. another horse in that race; oldest first
  await go(() => p.click('#tbl a.lk[href*="2000064986"]'));
  ok(p.url().includes('/horse?id=2000064986'), 'second horse opened');
  await p.click('#races-in button.th[data-sort="date"]');
  ok(/d=asc/.test(p.url()), 'second horse sorted oldest first');
  // 4. its trainer, from the lede; page 2 and a sort
  await go(() => p.click('.lede a.lk[href^="/trainer"]'));
  ok(p.url().includes('/trainer?name='), 'trainer page opened: ' + p.url().replace(BASE, ''));
  const pages = await p.$('#races-in [data-page="2"]');
  if (pages) { await p.click('#races-in a[data-page="2"]'); ok(/p=2/.test(p.url()), 'page 2 is in the address'); }
  await p.click('#races-in button.th[data-sort="sp"]');
  ok(await backLabel() === 'Covered In Red, races', 'Back button names the page before: ' + await backLabel());
  console.log('     trail: ' + await trail());
  const hTrainer = await hlen();
  ok(hTrainer === h0 + 3, 'four pages, four history entries (' + hTrainer + ')');

  // Back three times
  await go(() => p.goBack());
  ok(p.url().includes('/horse?id=2000064986') && /d=asc/.test(p.url()), 'Back 1: second horse, oldest first kept');
  ok((await sortOf()) === 'Date:ascending', 'Back 1: table sorted by date, ascending (' + await sortOf() + ')');
  console.log('     trail: ' + await trail());
  await go(() => p.goBack());
  ok(p.url().includes('/race?id=8618.5303') && /s=odds/.test(p.url()), 'Back 2: the race, odds sort kept');
  ok((await sortOf()).startsWith('Odds:'), 'Back 2: table sorted by odds (' + await sortOf() + ')');
  console.log('     trail: ' + await trail());
  await go(() => p.goBack());
  ok(p.url().includes('/horse?id=2100009107') && /s=sp/.test(p.url()) && /w=t/.test(p.url()), 'Back 3: first horse, speed sort and turf filter kept');
  ok((await sortOf()).startsWith('Speed:'), 'Back 3: table sorted by speed (' + await sortOf() + ')');
  ok((await p.$$eval('#races-in [data-seg="t"][aria-pressed="true"]', x => x.length)) === 1, 'Back 3: Turf still chosen');
  console.log('     trail: ' + await trail());

  // the named Back button uses the browser's Back when it can: forward to the race, then press it
  await go(() => p.goForward());
  const before = await hlen();
  await go(() => p.click('a[data-back]'));
  ok(p.url().includes('/horse?id=2100009107') && await hlen() === before, 'named Back button goes back one step without a new history entry');

  // a fresh visit to the race (typed address): Back button is a plain link, trail is kept
  await p.goto(BASE + '/race?id=8618.5303'); await ready();
  ok(await p.getAttribute('a[data-back]', 'href') !== null, 'Back button is a link on a typed address');
  // theme button: no Back step, remembered
  const h1 = await hlen();
  await p.click('.themebtn');
  ok(await hlen() === h1 && await p.evaluate(() => localStorage.getItem('sdc_theme')) === 'dark', 'theme button: no Back step, remembered');
  await p.click('.themebtn');
  ok(errs.length === 0, 'no script errors' + (errs.length ? ': ' + errs.join(' | ') : ''));
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASSED');
  process.exit(fails ? 1 : 0);
})();
