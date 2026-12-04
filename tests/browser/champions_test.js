// Champions pages: home strip, the Champions page, full results, year and title tabs, the horse page line.
// Run: NODE_PATH=$(npm root -g) node tests/browser/champions_test.js [http://127.0.0.1:8099]
const { chromium } = require('playwright');
const BASE = process.argv[2] || 'http://127.0.0.1:8099';
let fails = 0;
const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };
(async () => {
  const b = await chromium.launch();
  const errs = [];
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  p.on('pageerror', e => errs.push(e.message));
  const ready = () => p.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 90000 });
  const go = async (path) => { await p.goto(BASE + path); await ready(); };

  await go('/');
  await p.waitForSelector('#champs:not([hidden]) .stile', { timeout: 60000 });
  ok(await p.locator('.strip .stile').count() === 7, 'home shows 7 leaders');
  ok(/leads Horse of the Year/.test(await p.locator('.qmenu').innerText()), 'quick lists menu names the leader');
  await Promise.all([p.waitForNavigation(), p.locator('.strip .stile').first().click()]);
  await ready();
  ok(p.url().endsWith('/lists/champions'), 'first tile opens the Champions page');
  ok(await p.locator('.dcard').count() === 6, 'six division cards');
  ok(await p.locator('.hcard h3').innerText() !== '', 'Horse of the Year card has a name');
  ok(await p.locator('.ch-hoty .rchip').count() > 0, 'counted races shown as chips');
  ok(await p.locator('table.gtab').count() <= 1, 'Beat the boys is one table or a note');

  // keyboard: Tab reaches a Full results link, Enter opens it
  await p.locator('.dcard .dmore').first().focus();
  await Promise.all([p.waitForNavigation(), p.keyboard.press('Enter')]);
  await ready();
  ok(/\/lists\/champions\/full\?div=2/.test(p.url()), 'Full results opens the 2-Year-Old list');
  ok(await p.locator('main tbody tr').count() === 10, 'opens on the top 10');
  await Promise.all([p.waitForNavigation(), p.getByRole('link', { name: 'Top 20', exact: true }).click()]);
  await ready();
  ok(await p.locator('main tbody tr').count() === 20, 'Top 20 shows 20');
  await Promise.all([p.waitForNavigation(), p.getByRole('link', { name: 'All, 100 a page' }).click()]);
  await ready();
  ok(await p.locator('main tbody tr').count() === 100, 'All shows 100 a page');
  await Promise.all([p.waitForNavigation(), p.getByRole('link', { name: 'Next 100' }).click()]);
  await ready();
  ok((await p.locator('main tbody tr td').first().innerText()).trim() === '101', 'Next 100 starts at 101');
  await Promise.all([p.waitForNavigation(), p.locator('.ttabs a', { hasText: 'Older Filly or Mare' }).click()]);
  await ready();
  ok(/div=4f/.test(p.url()) && /Older Filly or Mare/.test(await p.locator('h1').innerText()), 'title tab switches the list');
  await p.fill('[data-f] input[name=q]', 'tarkin');
  await Promise.all([p.waitForNavigation(), p.press('[data-f] input[name=q]', 'Enter')]);
  await ready();
  ok(await p.locator('main tbody tr').count() === 1, 'find a horse narrows the list');

  // another year: worked out in the background, then shown
  await p.goto(BASE + '/lists/champions?year=2025');
  await p.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 90000 });
  ok(/Champions of 2025/.test(await p.locator('h1').innerText()), '2025 champions load');
  ok(await p.locator('.ytabs a[aria-current]').innerText() === '2025', 'year tab marks 2025');

  // the horse page
  await go('/horse?id=250026543');
  ok(/championship/.test(await p.locator('.hline').innerText()), 'horse page shows the championship line');
  ok(await p.locator('.ytabs a').count() >= 3, 'horse page has year tabs');
  await Promise.all([p.waitForNavigation(), p.locator('.ytabs a', { hasText: '2025' }).click()]);
  await ready();
  ok(/year=2025/.test(p.url()) && (await p.locator('#races-in tbody tr').count()) > 0, '2025 tab shows only 2025 races');
  ok(await p.locator('#champ').count() === 1, 'counted races section for the year');
  ok(await p.locator('.fbar').count() === 0, 'no date banner: the tabs say the year');
  await p.goBack(); await ready();
  ok(!/year=/.test(p.url()), 'Back returns to all years');

  // phone
  const ph = await (await b.newContext({ viewport: { width: 390, height: 844 } })).newPage();
  ph.on('pageerror', e => errs.push(e.message));
  await ph.goto(BASE + '/lists/champions');
  await ph.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 90000 });
  ok(await ph.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'no sideways scroll on the phone');
  ok(errs.length === 0, 'no script errors ' + errs.join(' | '));
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASSED');
  process.exit(fails ? 1 : 0);
})();
