// Back test for stage 2: home, search results, quick lists (Playwright, run against a running copy).
//   NODE_PATH=$(npm root -g) node tests/browser/back_test_stage2.js [base] [width]
// home (/) -> search "big r*" -> a horse from the results (search results kept)
// home -> trainer search with one match goes straight to the trainer, and Back skips the search page
// home -> best speeds list, sort and page 2 (no Back steps) -> a horse -> Back lands on page 2 with its sort -> Back to home
const { chromium } = require('playwright');
const BASE = process.argv[2] || 'http://127.0.0.1:8099';
const W = Number(process.argv[3] || 1440);
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? 'PASS ' : 'FAIL ') + msg); if (!cond) fails++; };
(async () => {
  const b = await chromium.launch();
  const phone = W < 760;
  const ctx = await b.newContext({ viewport: { width: W, height: 900 }, isMobile: phone, hasTouch: phone });
  const p = await ctx.newPage();
  const errs = []; p.on('pageerror', e => errs.push(String(e)));
  const ready = () => p.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 20000 });
  const go = async (fn) => { await Promise.all([p.waitForNavigation({ waitUntil: 'load' }), fn()]); await ready(); };
  const hlen = () => p.evaluate(() => history.length);
  const path = () => p.url().replace(BASE, '');
  const backLabel = () => p.evaluate(() => { const a = document.querySelector('a[data-back]'); return a && !a.hidden ? a.querySelector('.bk').textContent : '(hidden)'; });

  // 1. home: no Back button yet; pick Trainer then Horse: no Back step
  await p.goto(BASE + '/'); await ready();
  const h0 = await hlen();
  ok(await backLabel() === '(hidden)', 'home with no trail shows no Back button');
  await p.click('#home-form [data-k="owner"]'); await p.click('#home-form [data-k="horse"]');
  ok(await hlen() === h0, 'switching Horse/Trainer adds no Back step');
  // 2. search a wildcard: results page
  await p.fill('#home-form input[name=q]', 'big r*');
  await go(() => p.press('#home-form input[name=q]', 'Enter'));
  ok(path().startsWith('/search?k=horse&q=big'), 'results page opened: ' + path());
  ok(await p.isVisible('text=horses match'), 'a list of horses is shown');
  ok(['Data Center home', 'Home'].includes(await backLabel()), 'Back names the home page: ' + await backLabel());
  // filter the results: no Back step, and in the address under its own name
  const hs = await hlen();
  if (!phone) { await p.fill('#res input[data-q]', 'rebecca'); await p.waitForTimeout(400); ok(/rq=rebecca/.test(p.url()) && /q=big/.test(p.url()), 'results filter kept apart from the search words: ' + path()); }
  ok(await hlen() === hs, 'filtering the results adds no Back step');
  const first = await p.$('#res a[href^="/horse"]');
  const href = await first.getAttribute('href');
  await go(() => first.click());
  ok(path() === href, 'horse opened from the results: ' + path());
  await go(() => p.goBack());
  ok(path().startsWith('/search?k=horse&q=big'), 'Back 1: the results again');
  if (!phone) ok(await p.inputValue('#res input[data-q]') === 'rebecca', 'Back 1: the results filter is still there');
  await go(() => p.goBack());
  ok(/^\/(\?|$)/.test(path()), 'Back 2: home');

  // 3. a trainer with one match goes straight to the trainer page, and the search page is not a Back step
  await p.click('#home-form [data-k="owner"]');
  await p.fill('#home-form input[name=q]', 'alabasta0');
  await go(() => p.press('#home-form input[name=q]', 'Enter'));
  await p.waitForFunction(() => location.pathname === '/trainer', null, { timeout: 20000 }); await ready();
  ok(path().startsWith('/trainer?name=alabasta0'), 'one trainer found: straight to the trainer page: ' + path());
  ok(['Data Center home', 'Home'].includes(await backLabel()), 'Back names home, not the search: ' + await backLabel());
  await go(() => p.goBack());
  ok(/^\/(\?|$)/.test(path()), 'Back from the trainer lands on home in one step: ' + path());

  // 4. the best speeds list: sort and page, then a horse and back
  await go(() => p.click(phone ? '#h-spd a.btn' : 'a.more-link[href="/lists/best-speeds"]'));
  ok(path() === '/lists/best-speeds', 'best speeds list opened');
  const hl = await hlen();
  if (!phone) {
    await p.click('#list-in button.th[data-sort="date"]');
    await p.click('#list-in a[data-page="2"]');
    ok(/s=date/.test(p.url()) && /p=2/.test(p.url()), 'sort and page in the address: ' + path());
  } else {
    await p.click('#list-in [data-moreb]');
    ok(/n=110/.test(p.url()), 'Show more is in the address: ' + path());
  }
  ok(await hlen() === hl, 'sorting and paging add no Back step');
  const there = path();
  const h2 = await p.$(phone ? '#list-in .rc a.sec[href^="/horse"] >> nth=12' : '#list-in td a.lk[href^="/horse"]');
  await go(() => h2.click());
  ok(path().startsWith('/horse?id='), 'a horse from the list: ' + path());
  ok(await backLabel() === 'Best speeds, last 30 days', 'Back names the list: ' + await backLabel());
  await go(() => p.click('a[data-back]'));
  ok(path() === there, 'Back button: the list with its sort and page: ' + path());
  await go(() => p.goBack());
  ok(/^\/(\?|$)/.test(path()), 'Back: home');

  // 5. Quick lists in the header (desktop) or the Lists tab (phone), then another list from the side menu
  await go(() => p.click(phone ? '.m-tabs a[href="/lists"]' : '.sub a[href="/lists"]'));
  ok(path() === '/lists', 'the quick lists page');
  await go(() => p.click('main .qmenu a[href="/lists/trainer-rankings"]'));
  ok(await p.isVisible('text=The rankings'), 'trainer rankings shown');
  ok(errs.length === 0, 'no script errors' + (errs.length ? ': ' + errs.join(' | ') : ''));
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASSED');
  process.exit(fails ? 1 : 0);
})();
