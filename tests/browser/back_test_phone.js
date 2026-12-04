// Back test on a phone width: "Show more", the filter fold and the order choice add no Back step and survive Back.
//   NODE_PATH=$(npm root -g) node tests/browser/back_test_phone.js [base] [width]
const { chromium } = require('playwright');
const BASE = process.argv[2] || 'http://127.0.0.1:8099';
const W = Number(process.argv[3] || 390);
let fails = 0;
const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: W, height: 844 }, isMobile: true, hasTouch: true });
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(String(e)));
  const ready = () => p.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 15000 });
  const go = async (fn) => { await Promise.all([p.waitForNavigation({ waitUntil: 'load' }), fn()]); await ready(); };
  const hlen = () => p.evaluate(() => history.length);
  await p.goto(BASE + '/horse?id=2100009107'); await ready();
  const h0 = await hlen();
  await p.tap('[data-moreb]');
  await p.tap('[data-fold]');
  await p.selectOption('[data-sort]', 'sp|desc');
  ok(await hlen() === h0, 'Show more, the fold and the order add no Back step');
  ok(/n=110/.test(p.url()) && /f=1/.test(p.url()) && /s=sp/.test(p.url()), 'they are kept in the address: ' + p.url().replace(BASE, ''));
  ok(await p.$$eval('#races-in .rc', x => x.length) === 23, 'all 23 cards shown after Show more');
  await go(() => p.tap('#races-in a.rc[href*="8618.5303"]'));
  ok(p.url().includes('/race?id=8618.5303'), 'card opens the race');
  ok(await p.$('.rc.me') !== null, 'her card is marked on the race');
  ok((await p.textContent('.m-back b')) === 'Orkan Pit Crew, races', 'Back names the horse page');
  await go(() => p.tap('.rc a.main[href*="2000064986"]'));
  ok(p.url().includes('/horse?id=2000064986'), 'runner card opens that horse');
  await go(() => p.tap('a.pill'));
  ok(p.url().includes('/trainer?name='), 'trained-by pill opens the trainer');
  const ht = await hlen();
  await p.tap('#races-in [data-seg="year"]');
  ok(await hlen() === ht, 'This year chip adds no Back step');
  await go(() => p.goBack());
  ok(p.url().includes('/horse?id=2000064986'), 'Back 1: second horse');
  await go(() => p.goBack());
  ok(p.url().includes('/race?id=8618.5303'), 'Back 2: the race');
  // the named Back button on the phone uses the browser's Back
  const hb = await hlen();
  await go(() => p.tap('a.m-back'));
  ok(p.url().includes('/horse?id=2100009107') && /n=110/.test(p.url()) && /s=sp/.test(p.url()), 'Back 3 (named button): first horse with its view kept');
  ok(await p.$$eval('#races-in .rc', x => x.length) === 23 && await p.isVisible('.fold'), 'Back 3: cards and the open fold are back');
  ok(await hlen() === hb, 'named Back adds no history entry');
  // search sheet opens and closes with Escape
  await p.tap('#sdc-mtab-search');
  ok(await p.isVisible('.sheet input'), 'Search tab opens the search sheet');
  await p.keyboard.press('Escape');
  ok(!(await p.$('.sheet')), 'Escape closes it');
  ok(errs.length === 0, 'no script errors' + (errs.length ? ': ' + errs.join(' | ') : ''));
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASSED');
  process.exit(fails ? 1 : 0);
})();
