// Header search and keyboard checks for the racing pages.
//   NODE_PATH=$(npm root -g) node tests/browser/search_keys_test.js [base]
const { chromium } = require('playwright');
const BASE = process.argv[2] || 'http://127.0.0.1:8099';
let fails = 0;
const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };
(async () => {
  const b = await chromium.launch();
  const p = await (await b.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  const errs = []; p.on('pageerror', e => errs.push(String(e)));
  const ready = () => p.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 20000 });
  const search = async (q, expectNav) => {
    await p.keyboard.press('/');
    await p.keyboard.type(q);
    if (expectNav) { await Promise.all([p.waitForNavigation(), p.keyboard.press('Enter')]); await ready(); }
    else { await p.keyboard.press('Enter'); await p.waitForFunction(() => { const s = document.querySelector('#sdc-sres'); return s && !s.hidden && !/Searching/.test(s.textContent); }); }
  };
  await p.goto(BASE + '/race?id=8618.5303'); await ready();
  // Tab order starts with the skip link, then the header
  await p.keyboard.press('Tab');
  ok(await p.evaluate(() => document.activeElement.className) === 'skip', 'first Tab reaches "Skip to the page"');
  const order = [];
  for (let i = 0; i < 9; i++) { await p.keyboard.press('Tab'); order.push(await p.evaluate(() => (document.activeElement.textContent || document.activeElement.getAttribute('aria-label') || document.activeElement.tagName).trim().slice(0, 24))); }
  console.log('     tab order: ' + order.join(' | '));
  ok((order.indexOf('Data Center') >= 0) === (order.indexOf('Registry') >= 0) && order.some(t => /Back to/.test(t)), 'header, switch (when the site has the Registry) and Back are reachable by keyboard');

  await search('2100009107', true);
  ok(p.url().endsWith('/horse?id=2100009107'), 'a horse ID goes straight to the horse');
  await search('8618.5303', true);
  ok(p.url().endsWith('/race?id=8618.5303'), 'a race ID goes to the race');
  await search('orkan pit crew', true);
  ok(p.url().endsWith('/horse?id=2100009107'), 'an exact name with one horse goes to that horse');
  await search('alabasta0', true);
  ok(/\/trainer\?name=alabasta0$/.test(p.url()), 'a name with no horse goes to the trainer');
  await search('gaia', false);
  const n = await p.$$eval('#sdc-sres a', x => x.length);
  ok(n > 2, 'a name with several horses shows a short list (' + n + ' links)');
  await p.keyboard.press('ArrowDown');
  ok(await p.evaluate(() => document.activeElement.closest('#sdc-sres') !== null), 'Arrow Down moves into the list');
  await p.keyboard.press('Escape');
  ok(await p.evaluate(() => document.querySelector('#sdc-sres').hidden), 'Escape closes the list');
  ok(await p.evaluate(() => document.activeElement.matches('#sdc-search input')), 'focus returns to the box');
  // a name of a trainer that also matches horses: the list offers the trainer
  await p.fill('#sdc-search input', 'gaia'); await p.keyboard.press('Enter');
  await p.waitForFunction(() => { const s = document.querySelector('#sdc-sres'); return s && !s.hidden && !/Searching/.test(s.textContent); });
  ok(await p.isVisible('#sdc-sres >> text=Trainer named'), 'the list also offers the trainer of that name');
  await p.keyboard.press('Escape');

  // columns menu by keyboard
  await p.goto(BASE + '/horse?id=2100009107'); await ready();
  await p.focus('button[data-cols]'); await p.keyboard.press('Enter');
  ok(await p.isVisible('.popbox'), 'Columns opens with Enter');
  await p.keyboard.press('Space');                       // first box: Date
  ok(!(await p.$('#races-in thead button[data-sort="date"]')), 'Space on a column box hides that column');
  ok(/c=/.test(p.url()), 'the column choice is in the address');
  await p.keyboard.press('Space');
  await p.keyboard.press('Escape');
  ok(!(await p.isVisible('.popbox')), 'Escape closes Columns');
  // sort by keyboard
  await p.focus('#races-in button.th[data-sort="sp"]'); await p.keyboard.press('Enter');
  ok(await p.evaluate(() => document.activeElement.dataset.sort) === 'sp', 'focus stays on the sort button after sorting');
  // names from the data with markup in them stay text
  const out = await p.evaluate(() => {
    const S = window.SDC, bad = '<img src=x onerror="window.__x=1">', badT = '"><script>window.__x=1</script>';
    const r = { hid: 2100009107, hname: bad, oname: badT, racenum: 8618.5303, track: '<b>VIC</b>', race_no: '3<i>', date: '2022-02-23', fin: 1, size: '10<u>',
      sp: 104.98, ppos: '<s>1', odds: 9.86, earn: 1491, bps: '7<b>', surf: 'T', cond: 'F', dist: 9, restr: '<x>A4L', purse: 49700, cprice: 0, age: '<a>F-4+' };
    const html = S.raceTable([r], { cols: Object.keys(S.COLS), sortKey: 'date', sortDir: 'desc', years: true, mark: r.hid, markTag: bad }) +
      S.raceCard(r, 'horse') + S.raceCard(r, 'trainer') + S.trainerLink(badT) + S.horseLink(r.hid, bad);
    const box = document.createElement('div'); box.innerHTML = html; document.body.appendChild(box);
    const res = { img: box.querySelectorAll('img').length, script: box.querySelectorAll('script').length, b: box.querySelectorAll('b,i,u,s,x').length,
      href: [...box.querySelectorAll('a')].map(a => a.getAttribute('href')).filter(h => !/^\/(horse|race|trainer)\?/.test(h)) };
    box.remove(); return res;
  });
  ok(out.img === 0 && out.script === 0 && out.href.length === 0, 'markup in names, tracks and trainers stays text (' + JSON.stringify(out) + ')');
  ok(await p.evaluate(() => window.__x === undefined), 'nothing from the data ran as script');
  ok(errs.length === 0, 'no script errors' + (errs.length ? ': ' + errs.join(' | ') : ''));
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASSED');
  process.exit(fails ? 1 : 0);
})();
