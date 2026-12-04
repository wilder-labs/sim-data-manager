/* Sim Data Center, direction B: the shared code for the racing pages.
   Formatting, labels, the data helper, the header with search and theme, the trail and the named Back button,
   and the race row (wide screens) and race card (phones). Everything from the data goes through esc(). */
(function () {
'use strict';
var S = window.SDC = {};
/* Which site this is. The server fills this line in from its settings (SITE_NAME, and whether the Sim Registry is loaded),
   so Sim Data Center and Sim Data Manager run the same files. */
S.SITE = /*SITE*/{ "name": "Sim Data Center", "registry": true }/*/SITE*/;
S.SITE.short = S.SITE.name.replace(/^Sim /, '');
/* the home page's name in the trail: 'Data Center home' beside the Registry; just 'Home' on a site without it */
S.SITE.home = S.SITE.registry ? S.SITE.short + ' home' : 'Home';

/* ------------------------------------------------------------ theme (set before the page paints) */
var THEME_KEY = 'sdc_theme';
function getTheme() { try { return localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light'; } catch (e) { return 'light'; } }
function applyTheme(t) { document.documentElement.setAttribute('data-theme', t); }
applyTheme(getTheme());
S.toggleTheme = function () {
  var t = getTheme() === 'dark' ? 'light' : 'dark';
  try { localStorage.setItem(THEME_KEY, t); } catch (e) {}
  applyTheme(t);
  document.querySelectorAll('.themebtn').forEach(paintThemeBtn);
};
function paintThemeBtn(b) {
  var dark = getTheme() === 'dark';
  b.setAttribute('aria-label', dark ? 'Switch to the light theme' : 'Switch to the dark theme');
  b.innerHTML = (dark ? I.sun : I.moon) + '<span>' + (dark ? 'Light' : 'Dark') + '</span>';
}

/* ------------------------------------------------------------ text and numbers */
var esc = S.esc = function (s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
  });
};
var enc = S.enc = encodeURIComponent;
var num = S.num = function (x) { return x == null || x === '' ? '' : Number(x).toLocaleString('en-US'); };
var money = S.money = function (x) { return x == null ? '' : '$' + Math.round(Number(x)).toLocaleString('en-US'); };
var sp = S.sp = function (x) { return x == null || x === '' ? '' : Number(x).toFixed(2); };
var f1 = S.f1 = function (x) { return x == null || x === '' ? '' : Number(x).toFixed(1); };
var pl = S.pl = function (n, w) { return num(n) + ' ' + w + (Number(n) === 1 ? '' : 's'); };
var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
var date = S.date = function (s) {
  if (!s) return '';
  var p = String(s).split('-');
  if (p.length < 3) return esc(s);
  return Number(p[2]) + ' ' + MON[Number(p[1]) - 1] + ' ' + p[0];
};
S.ordn = function (n) {
  n = Number(n);
  if (n % 100 >= 10 && n % 100 <= 13) return n + 'th';
  return n + ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th');
};
/* horse names are stored in capitals: show them in title case, as the boards do */
S.tc = function (name) {
  return String(name == null ? '' : name).split(' ').map(function (w) {
    if (/^\([A-Z]+\)$/.test(w)) return w;
    w = w.toLowerCase().replace(/(^|[-.(])([a-z])/g, function (m, a, b) { return a + b.toUpperCase(); });
    return w.replace(/^([do])'([a-z])/, function (m, a, b) { return a.toUpperCase() + "'" + b.toUpperCase(); })
            .replace(/^mc([a-z])/, function (m, a) { return 'Mc' + a.toUpperCase(); });
  }).join(' ');
};
S.rec = function (x) { var n = function (v) { return String(Math.round(Number(v) || 0)); }; return n(x.w) + '-' + n(x.p) + '-' + n(x.s); };
S.poss = function (n) { return n + (/s$/i.test(n) ? "'" : "'s"); };
S.furl = function (d) {
  if (d == null) return '';
  d = Number(d);
  return Math.round(d * 10) !== d * 10 ? d.toFixed(2) : d.toFixed(1);
};

/* track condition codes to words (turf and dirt use different words for the same code); port of index.html */
var COND = { D: { F: 'Fast', G: 'Good', S: 'Muddy' }, P: { F: 'Fast', G: 'Good', S: 'Muddy' }, T: { F: 'Firm', G: 'Good', Y: 'Yielding', O: 'Soft', S: 'Heavy' } };
S.condName = function (surf, c) { return c == null || c === '' ? '' : ((COND[surf] && COND[surf][c]) || c); };
/* 75000 -> 75k, 2500 -> 2.5k, 1250000 -> 1.25M */
S.short$ = function (v) {
  v = Number(v);
  if (v >= 1e6) return String(Math.round(v / 1e4) / 100).replace(/\.?0+$/, '') + 'M';
  if (v >= 1000) return String(Math.round(v / 100) / 10).replace(/\.0$/, '') + 'k';
  return String(v);
};
var SURF = { D: 'Dirt', T: 'Turf', P: 'Poly' };
S.surfWord = function (r) { return r.surface_label || SURF[r.surf] || r.surf || ''; };
S.condWord = function (r) { return r.cond_label || S.condName(r.surf, r.cond); };
/* the race-type rule of the old screen: class code plus the claiming price, or the purse when it is not a claimer */
S.raceType = function (r) {
  if (r.race_type_label) return r.race_type_label;
  var v = r.restr || '';
  if (!v) return '';
  var amt = r.cprice > 100 ? r.cprice : r.purse;
  return amt > 0 ? v + ' ' + S.short$(amt) : v;
};
S.raceName = function (r) { return r.track + ' race ' + r.race_no; };
/* age group codes such as F-4+ in words */
S.ageWords = function (code) {
  var m = /^([FO])-(\d*)(\+?)$/.exec(code || '');
  if (!m) return '';
  var a = m[2] ? Number(m[2]) : null, plus = !!m[3];
  var who = m[1] === 'F' ? ((a && a <= 3 && !plus) ? 'fillies' : 'fillies and mares') : 'open to all';
  if (a == null || a === 0) return who + ', any age';
  return who + ', ' + (plus ? a + ' and up' : a + '-year-olds');
};

/* ------------------------------------------------------------ horses */
/* The first two digits of an SDM horse ID are its crop: the year it was a 2-year-old is 1999 + those digits. */
S.crop = function (hid) { var h = String(hid || ''); return h.length >= 9 ? 1999 + Number(h.slice(0, 2)) : null; };
S.horseAge = function (hid, dateStr) {
  var h = String(hid || '');
  if (h.length < 9 || !/^\d{4}/.test(dateStr || '')) return null;
  return Number(String(dateStr).slice(0, 4)) - 1997 - Number(h.slice(0, 2));
};
S.sexWord = function (sex, age) {
  if (sex === 'F') return age != null && age <= 4 ? 'filly' : 'mare';
  if (sex === 'M') return age != null && age <= 4 ? 'colt' : 'horse';
  if (sex === 'G') return 'gelding';
  return '';
};
/* registry ID from an SDM horse ID: a 10-digit ID gets a leading 1; a 9-digit ID becomes 1 + first two digits + 0 + the rest */
S.lidFromHid = function (hid) {
  var s = String(hid == null ? '' : hid).replace(/\D/g, '');
  if (s.length === 10) return '1' + s;
  if (s.length === 9) return '1' + s.slice(0, 2) + '0' + s.slice(2);
  return '';
};

/* ------------------------------------------------------------ links */
/* the home and the quick lists. Since stage 4 the new home is the main address; the old screen is at /classic. */
S.HOME = '/';
S.CLASSIC = '/classic';
S.LISTS = '/lists';
S.hrefList = function (slug) { return S.LISTS + '/' + slug; };
S.hrefSearch = function (k, q, o) { var p = new URLSearchParams(); p.set('k', k); p.set('q', q); o = o || {}; ['from', 'to', 'cur'].forEach(function (x) { if (o[x]) p.set(x, o[x]); }); return '/search?' + p.toString(); };
S.hrefHorse = function (hid) { return '/horse?id=' + enc(hid); };
S.hrefRace = function (rn) { return '/race?id=' + enc(Number(rn).toFixed(4)); };
S.hrefTrainer = function (name) { return '/trainer?name=' + enc(name); };
S.hrefRegistry = function (hid) { var l = S.lidFromHid(hid); return '/registry' + (l ? '?id=' + l : ''); };
S.hasRegistry = function (hid) { return !!(S.SITE.registry && S.lidFromHid(hid)); };
S.hrefForm = function (rn) { return '/race/form?id=' + enc(Number(rn).toFixed(4)); };
S.lk = function (href, text, cls) { return '<a class="' + (cls || 'lk') + '" href="' + esc(href) + '">' + text + '</a>'; };
S.horseLink = function (hid, hname, cls) { return S.lk(S.hrefHorse(hid), esc(S.tc(hname)), cls); };
S.trainerLink = function (name, cls) { return name ? S.lk(S.hrefTrainer(name), esc(name), cls || 'lk q') : ''; };
S.raceLink = function (r, text, cls) { return S.lk(S.hrefRace(r.racenum), text == null ? esc(S.raceName(r)) : text, cls); };

/* ------------------------------------------------------------ icons */
function svg(path, size) {
  size = size || 16;
  return '<svg aria-hidden="true" width="' + size + '" height="' + size + '" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">' + path + '</svg>';
}
var I = S.I = {
  back: svg('<path d="M10 3 5 8l5 5"/>'),
  next: svg('<path d="m6 3 5 5-5 5"/>'),
  down: svg('<path d="m3 6 5 5 5-5"/>'),
  up: svg('<path d="m3 10 5-5 5 5"/>'),
  search: svg('<circle cx="7" cy="7" r="4.5"/><path d="m10.5 10.5 3 3"/>'),
  search20: svg('<circle cx="7" cy="7" r="4.5"/><path d="m10.5 10.5 3 3"/>', 20),
  list20: svg('<path d="M2.5 4h11M2.5 8h11M2.5 12h7"/>', 20),
  tree20: svg('<path d="M2.5 8h3M5.5 3.5v9M5.5 3.5h3M5.5 12.5h3M11 3.5h2.5M11 12.5h2.5"/>', 20),
  flag: svg('<path d="M3.5 14V2.5M3.5 3h8l-1.8 2.6L11.5 8.2h-8"/>', 14),
  tree: svg('<path d="M2.5 8h3M5.5 3.5v9M5.5 3.5h3M5.5 12.5h3M11 3.5h2.5M11 12.5h2.5"/>', 16),
  info: svg('<circle cx="8" cy="8" r="6.2"/><path d="M8 7.2v3.6M8 5v.2"/>'),
  moon: svg('<path d="M13 9.6A5.5 5.5 0 0 1 6.4 3a5.5 5.5 0 1 0 6.6 6.6z"/>'),
  sun: svg('<circle cx="8" cy="8" r="3"/><path d="M8 1.5v1.5M8 13v1.5M1.5 8H3M13 8h1.5M3.4 3.4l1 1M11.6 11.6l1 1M3.4 12.6l1-1M11.6 4.4l1-1"/>'),
  covFull: '<svg aria-hidden="true" class="cv-i" width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="8" cy="8" r="6" fill="currentColor" stroke="none"/></svg>',
  covLate: '<svg aria-hidden="true" class="cv-i" width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="8" cy="8" r="5.2"/><path d="M8 2.8a5.2 5.2 0 0 1 0 10.4z" fill="currentColor" stroke="none"/></svg>'
};

/* ------------------------------------------------------------ marks */
/* speed figure: solid chip 115 or more, pale chip 100 to 114.99, plain under 100 */
S.chip = function (v) {
  if (v == null || v === '' || Number(v) <= 0) return '<span class="sp none">no figure</span>';
  v = Number(v);
  if (v >= 115) return '<span class="sp top" title="Top class: 115 or more">' + sp(v) + '</span>';
  if (v >= 100) return '<span class="sp mid" title="Solid: 100 to 114.99">' + sp(v) + '</span>';
  return '<span class="sp low">' + sp(v) + '</span>';
};
S.chip1 = function (v) {
  if (v == null || v === '') return '<span class="sp none">none</span>';
  v = Number(v);
  return '<span class="sp ' + (v >= 115 ? 'top' : v >= 100 ? 'mid' : 'low') + '">' + f1(v) + '</span>';
};
S.fin = function (fin, size) {
  if (fin == null) return '';
  var cls = fin === 1 ? 'w' : (fin === 2 || fin === 3) ? 'pl' : '';
  var lab = fin === 1 ? 'won' : S.ordn(fin);
  return '<span class="fin ' + cls + '" title="' + lab + '">' + esc(fin) + '</span>' + (size ? '<span class="of">of ' + esc(size) + '</span>' : '');
};
S.surf = function (r, withCond) {
  var w = S.surfWord(r), letter = (w || '?').charAt(0);
  var c = withCond === false ? '' : S.condWord(r);
  return '<span class="sf"><span class="sfm ' + esc(letter.toLowerCase()) + '" aria-hidden="true">' + esc(letter) + '</span>' + esc(w) +
    (c ? ' <span class="cd">' + esc(c) + '</span>' : '') + '</span>';
};
S.surfLetter = function (word) {
  var l = String(word || '?').charAt(0);
  return '<span class="sfm ' + esc(l.toLowerCase()) + '" aria-hidden="true">' + esc(l) + '</span>';
};
/* thin record bar: wins, seconds, thirds, the rest */
S.wps = function (st) {
  if (!st || !st.starts) return '';
  var rest = st.starts - st.w - st.p - st.s, segs = '';
  [['w', st.w], ['p', st.p], ['s', st.s], ['u', rest]].forEach(function (x) { if (x[1] > 0) segs += '<span class="' + x[0] + '" style="flex:' + Number(x[1]) + '"></span>'; });
  var lab = st.w + ' wins, ' + st.p + ' seconds, ' + st.s + ' thirds from ' + st.starts + ' starts';
  return '<span class="wps" role="img" aria-label="' + esc(lab) + '" title="' + esc(lab) + '">' + segs + '</span>';
};
/* win % as a ring: the arc is the share of starts won */
S.ring = function (pct, label) {
  pct = Math.max(0, Math.min(100, Number(pct) || 0));
  var c = 2 * Math.PI * 37, dash = pct / 100 * c;
  return '<div class="ring" role="img" aria-label="' + esc(label || 'win') + ' ' + pct.toFixed(1) + '%"><svg width="88" height="88" viewBox="0 0 88 88" aria-hidden="true">' +
    '<circle cx="44" cy="44" r="37" fill="none" stroke="var(--track)" stroke-width="8"/>' +
    (pct > 0 ? '<circle cx="44" cy="44" r="37" fill="none" stroke="var(--g2)" stroke-width="8" stroke-linecap="round" stroke-dasharray="' + dash.toFixed(1) + ' ' + c.toFixed(1) + '" transform="rotate(-90 44 44)"/>' : '') +
    '</svg><div><b>' + pct.toFixed(1) + '%</b><span>' + esc(label || 'win') + '</span></div></div>';
};

S.KEYS_D = '<div class="legend2">' +
  '<span class="key"><span>Finish</span><span><span class="fin w">1</span>won</span><span><span class="fin pl">2</span><span class="fin pl">3</span>placed</span><span><span class="fin">4</span>the rest</span></span>' +
  '<span class="key"><span>Speed</span><span><span class="sp top">115.00</span>or more: top class</span><span><span class="sp mid">100.00</span>to 114.99: solid</span><span>under 100: no mark</span></span>' +
  '<span class="key"><span>Surface</span><span><span class="sfm d" aria-hidden="true">D</span>Dirt</span><span><span class="sfm t" aria-hidden="true">T</span>Turf</span><span><span class="sfm p" aria-hidden="true">P</span>Poly</span></span></div>';
S.KEYS_M = '<div class="key keyrow"><span><span class="fin w">1</span>won</span><span><span class="fin pl">2</span>2nd or 3rd</span>' +
  '<span><span class="sp top">115.00</span>top class</span><span><span class="sp mid">100.00</span>solid</span>' +
  '<span><span class="sfm d" aria-hidden="true">D</span>Dirt</span><span><span class="sfm t" aria-hidden="true">T</span>Turf</span><span><span class="sfm p" aria-hidden="true">P</span>Poly</span></div>';

/* ------------------------------------------------------------ data */
S.api = function (path, body) {
  var opt = body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
  return fetch(path, opt).then(function (r) {
    return r.json().catch(function () { return {}; }).then(function (j) {
      if (!r.ok) throw new Error(j.error || 'The data did not load (' + r.status + ').');
      return j;
    });
  });
};
S.searchApi = function (o) {
  return S.api('/api/search', Object.assign({ kind: 'horse', name: '', hid: '', first_week: '', last_week: '', two_yo: false, three_yo: false, graded: false, current_owner_only: false }, o));
};
/* the data range, kept for the visit (the full answer is large; only the counts and dates are kept) */
S.info = function () {
  try { var c = JSON.parse(sessionStorage.getItem('sdc_info2') || 'null'); if (c && c.last_date) return Promise.resolve(c); } catch (e) {}
  return S.api('/api/info').then(function (j) {
    var k = { entries: j.entries, races: j.races, horses: j.horses, first_date: j.first_date, last_date: j.last_date, first_week: j.first_week, last_week: j.last_week };
    try { sessionStorage.setItem('sdc_info2', JSON.stringify(k)); } catch (e) {}
    return k;
  }).catch(function () { return {}; });
};
/* race days are numbered one a day ("weeks" in the data): the day of a number, for display only */
S.dateOfWeek = function (w, info) {
  if (!info || !info.first_date || info.first_week == null || w == null) return '';
  var d = new Date(info.first_date + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + (Number(w) - Number(info.first_week)));
  return d.toISOString().slice(0, 10);
};
/* dates typed in a form (yyyy-mm-dd) to the data's day numbers, asked of the server */
var ISO_RE = /^\d{4}-\d{2}-\d{2}$/;
S.isoOk = function (d) { return ISO_RE.test(String(d || '')); };
S.weeks = function (from, to) {
  var one = function (d) { return S.isoOk(d) ? S.api('/api/date?date=' + enc(d)).then(function (j) { return j.week; }) : Promise.resolve(''); };
  return Promise.all([one(from), one(to)]).then(function (x) { return { first: x[0], last: x[1] }; });
};
/* the date filter that came with a search, as a line for the page: '' when there is none */
S.rangeNote = function (from, to, extra) {
  if (!from && !to && !extra) return '';
  var what = from && to ? 'from ' + date(from) + ' to ' + date(to) : from ? 'from ' + date(from) + ' on' : to ? 'up to ' + date(to) : '';
  return [what, extra].filter(Boolean).join(', ');
};
S.rangeText = function (info) { return info && info.first_date ? 'Race data ' + date(info.first_date) + ' to ' + date(info.last_date) : ''; };
/* first year in which every race of a crop is in the data (as the Registry works it out) */
S.fullFrom = function (info) {
  if (!info || !info.first_date) return null;
  var y = Number(info.first_date.slice(0, 4));
  return info.first_date.slice(5) === '01-01' ? y : y + 1;
};

/* ------------------------------------------------------------ the address holds the view */
S.params = function () { return new URLSearchParams(location.search); };
S.get = function (k, d) { var v = S.params().get(k); return v == null || v === '' ? d : v; };
/* change the view without a Back step: the address is rewritten in place, and the trail entry follows it */
S.setParams = function (o) {
  var p = S.params();
  Object.keys(o).forEach(function (k) { var v = o[k]; if (v == null || v === '' || v === false) p.delete(k); else p.set(k, v); });
  var qs = p.toString().replace(/%2C/g, ',');
  var url = location.pathname + (qs ? '?' + qs : '') + location.hash;
  try { history.replaceState(history.state, '', url); } catch (e) {}
  var list = readTrail(), i = indexOf(list, S.pageKey);
  if (i >= 0) { list[i].u = location.pathname + location.search; writeTrail(list); }
};
S.phone = function () { return window.matchMedia('(max-width: 759px)').matches; };
S.onMode = function (fn) {
  var mq = window.matchMedia('(max-width: 759px)'), was = mq.matches;
  var h = function () { if (mq.matches !== was) { was = mq.matches; fn(); } };
  if (mq.addEventListener) mq.addEventListener('change', h); else if (mq.addListener) mq.addListener(h);
};

/* ------------------------------------------------------------ trail and Back
   The trail is a short list in sessionStorage: page title and address, at most 8. A page visit is one Back step;
   anything that changes the view rewrites the address in place. Returning to a page in the list cuts it after that page. */
var TRAIL = 'sdc_trail', NAV = 'sdc_nav', MAXT = 8;
function readTrail() { try { var l = JSON.parse(sessionStorage.getItem(TRAIL) || '[]'); return Array.isArray(l) ? l.filter(function (e) { return e && typeof e.k === 'string' && typeof e.u === 'string' && e.u.charAt(0) === '/' && e.u.charAt(1) !== '/'; }) : []; } catch (e) { return []; } }
function writeTrail(l) { try { sessionStorage.setItem(TRAIL, JSON.stringify(l)); } catch (e) {} }
function indexOf(l, k) { for (var i = 0; i < l.length; i++) if (l[i].k === k) return i; return -1; }
S.readTrail = readTrail;
function here() { return location.pathname + location.search; }
/* remember, for the next page, which page a link was followed from */
function markNav(href) {
  try {
    var u = new URL(href, location.href);
    if (u.origin !== location.origin) return;
    sessionStorage.setItem(NAV, JSON.stringify({ from: S.pageKey || null, to: u.pathname + u.search, t: Date.now() }));
  } catch (e) {}
}
document.addEventListener('click', function (e) {
  var a = e.target.closest && e.target.closest('a[href]');
  if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || a.target === '_blank') return;
  markNav(a.href);
}, true);
S.go = function (href) { markNav(href); location.href = href; };
/* a page that only passes the visitor on (search results with one match): replace it, so Back skips it,
   and hand on where the visitor came from */
S.forward = function (href) {
  try {
    var nav = JSON.parse(sessionStorage.getItem(NAV) || 'null'), u = new URL(href, location.href);
    if (nav && nav.to === here()) { nav.to = u.pathname + u.search; nav.t = Date.now(); sessionStorage.setItem(NAV, JSON.stringify(nav)); }
  } catch (e) {}
  location.replace(href);
};

/* called once a page knows its own name */
S.enter = function (key, title) {
  S.pageKey = key; S.pageTitle = title;
  var st = history.state && typeof history.state === 'object' ? history.state : {};
  if (!st.sdc) {
    var nav = null, from = null;
    try { nav = JSON.parse(sessionStorage.getItem(NAV) || 'null'); } catch (e) {}
    if (nav && nav.to === here() && Date.now() - nav.t < 120000 && nav.from !== key) from = nav.from;
    try { sessionStorage.removeItem(NAV); } catch (e) {}
    st = Object.assign({}, st, { sdc: 1, from: from });
    try { history.replaceState(st, '', location.href); } catch (e) {}
  }
  S.from = st.from || null;
  var list = readTrail(), i = indexOf(list, key);
  if (i >= 0) { list = list.slice(0, i + 1); list[i].t = title; list[i].u = here(); }
  else { list.push({ k: key, t: title, u: here() }); if (list.length > MAXT) list = list.slice(-MAXT); }
  writeTrail(list);
  S.trail = list;
  document.title = title + ' - ' + S.SITE.name;
  S.renderTrail();
};
/* a page restored from the browser's memory by Back runs no script: bring its trail up to date */
window.addEventListener('pageshow', function (e) {
  if (e.persisted && S.pageKey) S.enter(S.pageKey, S.pageTitle);
  closeSearch();
});

function backTarget() {
  var list = S.trail || [], i = indexOf(list, S.pageKey);
  var prev = i > 0 ? list[i - 1] : null;
  return prev ? { t: prev.t, u: prev.u, k: prev.k } : S.section === 'reg' ? { t: 'Registry home', u: S.REG, k: null } : { t: S.SITE.home, u: S.HOME, k: null };
}
function wireBack(root) {
  root.querySelectorAll('a[data-back]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      var b = backTarget();
      /* the browser's own Back when the page before is the one the user came from: it keeps that page's scroll */
      if (b.k && S.from === b.k && history.length > 1) { e.preventDefault(); history.back(); }
    });
  });
}

/* ------------------------------------------------------------ header, trail, footer */
var CUR = ' aria-current="page"';
/* opts.section: 'reg' for the Sim Registry pages; opts.nav: which header link is the current page */
S.section = 'dc';
S.REG = '/registry';
S.SIRES = '/registry/sires';
S.COMBO = '/registry/sires?combo=1';
S.header = function (opts) {
  opts = opts || {};
  var top = document.getElementById('sdc-top');
  if (!top) return;
  var reg = opts.section === 'reg';
  S.section = reg ? 'reg' : 'dc';
  var nv = function (id) { return opts.nav === id ? CUR : ''; };
  var homeHref = reg ? S.REG : S.HOME, homeName = reg ? 'Registry home' : S.SITE.home;
  var sw = function (cls) {
    if (!S.SITE.registry) return '';                  /* no Sim Registry on this site: no switch */
    return '<nav class="' + cls + '" aria-label="Section"><a href="' + S.HOME + '"' + (reg ? '' : CUR) + '>' + (cls === 'm-switch' ? '<span>Data Center</span>' : 'Data Center') + '</a>' +
      '<a href="' + S.REG + '"' + (reg ? CUR : '') + '>' + (cls === 'm-switch' ? '<span>Registry</span>' : 'Registry') + '</a></nav>';
  };
  var holder = reg ? 'Search any horse or sire' : 'Search any horse, trainer or race';
  if (S.phone()) {
    top.innerHTML = '<a class="skip" href="#main">Skip to the page</a><header class="m-top">' +
      '<a class="m-back" href="' + homeHref + '" data-back>' + I.back + '<span><small>Back to</small><b class="bk">' + homeName + '</b></span></a>' +
      (S.SITE.registry ? sw('m-switch') : '<a class="m-brand" href="' + S.HOME + '">' + esc(S.SITE.name) + '</a>') +
      '</header><nav class="m-trail" aria-label="How you got here"><ol id="sdc-trail"></ol><button class="themebtn" type="button"></button></nav>';
  } else {
    var sub = reg
      ? '<nav class="sub" aria-label="Sim Registry"><a href="' + S.REG + '"' + nv('horses') + '>Horses</a><a href="' + S.SIRES + '"' + nv('sires') + '>Sires</a><a href="' + S.COMBO + '"' + nv('combo') + '>Combo finder</a></nav>'
      : '<nav class="sub" aria-label="' + esc(S.SITE.name) + '"><a href="' + S.HOME + '"' + nv('home') + '>Home</a><a href="' + S.LISTS + '"' + nv('lists') + '>Quick lists</a></nav>';
    top.innerHTML = '<a class="skip" href="#main">Skip to the page</a><header class="top"><div class="wrap top-in">' +
      (S.SITE.registry ? '<a class="brand" href="' + homeHref + '" aria-label="Sim, ' + homeName + '">Sim</a>'
        : '<a class="brand" href="' + homeHref + '" aria-label="' + esc(S.SITE.name) + ', home">' + esc(S.SITE.name) + '</a>') + sw('switch') + sub +
      '<form class="search" role="search" id="sdc-search" autocomplete="off">' + I.search +
      '<input type="search" name="q" placeholder="' + holder + '" aria-label="' + holder + '" aria-controls="sdc-sres" aria-expanded="false"><kbd aria-hidden="true">/</kbd>' +
      '<div class="sres" id="sdc-sres" hidden></div></form>' +
      '<button class="themebtn" type="button"></button>' +
      '</div></header><div class="trailbar"><div class="wrap trail-in">' +
      '<a class="back" href="' + homeHref + '" data-back>' + I.back + '<span>Back to <b class="bk">' + homeName + '</b></span></a>' +
      '<span class="trail-label" id="sdc-tl" hidden>You came by</span><nav aria-label="How you got here"><ol class="trail" id="sdc-trail"></ol></nav>' +
      '<span class="datachip" id="sdc-range"></span></div></div>';
    wireSearch(top.querySelector('#sdc-search'));
  }
  top.querySelectorAll('.themebtn').forEach(function (b) { paintThemeBtn(b); b.addEventListener('click', S.toggleTheme); });
  wireBack(top);
  S.renderTrail();
  S.info().then(function (info) { var r = document.getElementById('sdc-range'); if (r) r.textContent = S.rangeText(info); });
};

S.renderTrail = function () {
  var ol = document.getElementById('sdc-trail');
  if (!ol) return;
  var b = backTarget();
  document.querySelectorAll('a[data-back]').forEach(function (a) {
    a.hidden = !b.k && (S.pageKey === 'home' || S.pageKey === 'reghome');
    a.setAttribute('href', b.u);
    var bk = a.querySelector('.bk'); if (bk) bk.textContent = b.t;
    a.setAttribute('aria-label', 'Back to ' + b.t);
  });
  var list = S.trail || [], i = indexOf(list, S.pageKey);
  var before = i > 0 ? list.slice(0, i) : [];
  var cur = S.pageTitle ? '<li aria-current="page">' + esc(S.pageTitle) + '</li>' : '';
  var tl = document.getElementById('sdc-tl'); if (tl) tl.hidden = !before.length;
  var li = function (e) { return '<li><a href="' + esc(e.u) + '">' + esc(e.t) + '</a></li>'; };
  if (S.phone() && before.length > 1 && !ol.dataset.open) {
    ol.innerHTML = '<li><button type="button" class="more-tr" aria-label="Show the whole trail (' + before.length + ' pages)">&hellip;</button></li>' + li(before[before.length - 1]) + cur;
    ol.querySelector('.more-tr').addEventListener('click', function () { ol.dataset.open = '1'; S.renderTrail(); var a = ol.querySelector('a'); if (a) a.focus(); });
  } else {
    ol.innerHTML = before.map(li).join('') + cur;
  }
};

S.footer = function (el, info) {
  if (!el) return;
  var nm = S.SITE.name + (S.SITE.registry ? ' and Sim Registry.' : '.');
  var t = info && info.entries ? nm + ' ' + num(info.entries) + ' runners in ' + num(info.races) + ' races. ' + S.rangeText(info) + '.' : nm;
  if (S.phone()) {
    var tabs = S.section === 'reg'
      ? '<nav class="m-tabs three" aria-label="Search, sires and combos"><button type="button" id="sdc-mtab-search" aria-expanded="false">' + I.search20 + 'Search</button>' +
        '<a href="' + S.SIRES + '"' + (S.navTab === 'sires' ? CUR : '') + '>' + I.tree20 + 'Sires</a><a href="' + S.COMBO + '"' + (S.navTab === 'combo' ? CUR : '') + '>' + I.list20 + 'Combos</a></nav>'
      : '<nav class="m-tabs" aria-label="Search and lists"><button type="button" id="sdc-mtab-search" aria-expanded="false">' + I.search20 + 'Search</button><a href="' + S.LISTS + '"' + (S.pageKey === 'lists' ? CUR : '') + '>' + I.list20 + 'Lists</a></nav>';
    el.innerHTML = '<p class="m-foot">' + esc(info && info.entries ? S.rangeText(info) + '. ' + num(info.entries) + ' runners in ' + num(info.races) + ' races.' : '') + '</p>' + tabs;
    el.querySelector('#sdc-mtab-search').addEventListener('click', openSheet);
  } else {
    el.innerHTML = '<footer class="foot"><div class="wrap">' + esc(t) + '</div></footer>';
  }
};

/* ------------------------------------------------------------ header search
   A horse name or ID, a trainer, or a race ID. One horse goes straight to its page; several show a short list;
   a race ID goes to the race; a name with no horse goes to the trainer of that name. */
var RACE_RE = /^\d{4,5}\.\d{1,4}$/, HID_RE = /^\d{5,10}$/;
S.lookup = function (q) {
  q = String(q || '').trim().replace(/\s+/g, ' ').slice(0, 60);
  if (!q) return Promise.resolve({ kind: 'none' });
  if (RACE_RE.test(q)) return Promise.resolve({ kind: 'go', href: S.hrefRace(q) });
  if (HID_RE.test(q)) return Promise.resolve({ kind: 'go', href: S.hrefHorse(q) });
  if (/^\d+$/.test(q)) return Promise.resolve({ kind: 'msg', text: 'A horse ID has 5 to 10 digits. A race ID looks like 8618.5303.' });
  if (q.replace(/\*/g, '').length < 3) return Promise.resolve({ kind: 'msg', text: 'Type at least 3 letters of a name.' });
  return S.searchApi({ kind: 'horse', name: q, exact: false }).then(function (r) {
    var c = (r.candidates || []).slice();
    if (!c.length && r.rows && r.rows.length) {
      var h = r.rows[0];
      if (String(h.hname).toLowerCase() === q.toLowerCase()) return { kind: 'go', href: S.hrefHorse(h.hid) };
      c = [{ hid: h.hid, hname: h.hname, sex: h.sex, starts: r.rows.length, owner: h.oname }];
    }
    if (!c.length) return { kind: 'go', href: S.hrefTrainer(q) };
    var exact = c.filter(function (x) { return String(x.hname).toLowerCase() === q.toLowerCase(); });
    if (exact.length === 1 && c.length === 1) return { kind: 'go', href: S.hrefHorse(exact[0].hid) };
    exact.forEach(function (x) { c.splice(c.indexOf(x), 1); c.unshift(x); });
    return { kind: 'list', q: q, horses: c };
  }, function (e) { return { kind: 'msg', text: e.message }; });
};
function resultsHtml(res) {
  if (res.kind === 'msg') return '<p>' + esc(res.text) + '</p>';
  if (res.kind !== 'list') return '';
  var n = res.horses.length, show = res.horses.slice(0, 12);
  return '<p>' + (n === 1 ? 'One horse' : num(n) + ' horses') + ' match &ldquo;' + esc(res.q) + '&rdquo;' + (n > 12 ? '. The 12 that ran last are shown.' : '.') + '</p>' +
    show.map(function (h) {
      return '<a href="' + esc(S.hrefHorse(h.hid)) + '"><span><b>' + esc(S.tc(h.hname)) + '</b><small>' + esc([S.sexWord(h.sex, S.horseAge(h.hid, new Date().toISOString())), h.owner ? 'trainer ' + h.owner : ''].filter(Boolean).join(', ')) + '</small></span><span class="k">' + pl(h.starts, 'start') + '</span></a>';
    }).join('') + (n > 12 ? '<a href="' + esc(S.hrefSearch('horse', res.q)) + '"><span><b>All ' + num(n) + ' horses</b><small>Open the full results</small></span>' + I.next + '</a>' : '') + '<hr><a href="' + esc(S.hrefTrainer(res.q)) + '"><span><b>Trainer named &ldquo;' + esc(res.q) + '&rdquo;</b><small>Open that trainer&rsquo;s page</small></span>' + I.next + '</a>';
}
/* the Registry's search: a horse (raced or not) by name or ID, or a sire */
S.hrefFamily = function (lid) { return S.REG + '?id=' + enc(lid); };
S.hrefSire = function (id) { return S.SIRES + '?id=' + enc(id); };
S.regLookup = function (q) {
  q = String(q || '').trim().replace(/\s+/g, ' ').slice(0, 60);
  if (!q) return Promise.resolve({ kind: 'none' });
  if (/^1\d{10}$/.test(q)) return Promise.resolve({ kind: 'go', href: S.hrefFamily(q) });
  if (/^\d{9,10}$/.test(q) && S.lidFromHid(q)) return Promise.resolve({ kind: 'go', href: S.hrefFamily(S.lidFromHid(q)) });
  if (/^\d+$/.test(q)) return Promise.resolve({ kind: 'msg', text: 'A horse ID has 9 or 10 digits, or 11 starting with 1.' });
  if (q.replace(/\*/g, '').length < 2) return Promise.resolve({ kind: 'msg', text: 'Type at least 2 letters of a name.' });
  var term = q.replace(/\*/g, '');
  return Promise.all([S.api('/api/reg-search?q=' + enc(term)).catch(function () { return { rows: [] }; }), S.api('/api/sires?q=' + enc(term)).catch(function () { return { rows: [] }; })]).then(function (x) {
    var hs = x[0].rows || [], ss = x[1].rows || [], lq = term.toLowerCase();
    var eh = hs.filter(function (h) { return String(h.name).toLowerCase() === lq; }), es = ss.filter(function (r) { return String(r.name).toLowerCase() === lq; });
    if (eh.length === 1 && !es.length && hs.length === 1) return { kind: 'go', href: S.hrefFamily(eh[0].lid) };
    if (es.length === 1 && !hs.length) return { kind: 'go', href: S.hrefSire(es[0].id) };
    if (!hs.length && !ss.length) return { kind: 'msg', text: 'No horse or sire by that name in the registry.' };
    return { kind: 'reg', q: q, horses: eh.concat(hs.filter(function (h) { return eh.indexOf(h) < 0; })), sires: es.concat(ss.filter(function (r) { return es.indexOf(r) < 0; })) };
  });
};
function regResultsHtml(res) {
  var h = res.horses.slice(0, 10), s = res.sires.slice(0, 6);
  return (s.length ? '<p>Sires</p>' + s.map(function (r) {
      return '<a href="' + esc(S.hrefSire(r.id)) + '"><span><b>' + esc(S.tc(r.name)) + '</b><small>' + (r.foals ? num(r.foals) + ' foals, crops ' + esc(r.first) + ' to ' + esc(r.last) : num(r.as_ds) + ' foals as a dam&rsquo;s sire') + '</small></span><span class="k">sire</span></a>';
    }).join('') : '') +
    (h.length ? (s.length ? '<hr>' : '') + '<p>' + (res.horses.length >= 50 ? 'Horses: the first 50 matches' : res.horses.length === 1 ? 'One horse' : num(res.horses.length) + ' horses') + (res.horses.length > 10 ? ', 10 shown' : '') + '</p>' + h.map(function (x) {
      return '<a href="' + esc(S.hrefFamily(x.lid)) + '"><span><b>' + esc(S.tc(x.name)) + '</b><small>' + esc([x.born ? x.born + ' crop' : '', x.sire ? 'by ' + S.tc(x.sire) : '', x.dsire ? 'out of a ' + S.tc(x.dsire) + ' mare' : ''].filter(Boolean).join(', ')) + '</small></span>' + I.next + '</a>';
    }).join('') + (res.horses.length > 10 ? '<a href="' + esc(S.REG + '?q=' + enc(res.q)) + '"><span><b>All ' + num(res.horses.length) + ' horses</b><small>Open the full list</small></span>' + I.next + '</a>' : '') : '');
}
/* ------------------------------------------------------------ search as you type
   Two letters in: horses (A to Z) and trainers whose name starts that way, or has a word that does. Each line is a
   plain link, so arrow keys, Enter and middle-click work. Enter in the box with nothing picked runs the normal search.
   kind(): 'all', 'horse', 'owner', 'reg' (Registry horses and sires), or null for no suggestions (a race ID). */
S.typeahead = function (form, input, box, kind) {
  var timer = 0, seq = 0;
  function close() { if (box.dataset.mode === 'ta') { box.hidden = true; box.dataset.mode = ''; input.setAttribute('aria-expanded', 'false'); } }
  function years(a, b) { a = String(a || '').slice(0, 4); b = String(b || '').slice(0, 4); return !a ? '' : a === b ? a : a + ' to ' + b; }
  function row(h) {
    var bits = [S.sexWord(h.sex, S.horseAge(h.hid, new Date().toISOString())), pl(h.starts, 'start'), years(h.first, h.last)].filter(Boolean).join(', ');
    return '<a href="' + esc(S.hrefHorse(h.hid)) + '"><span><b>' + esc(S.tc(h.name)) + '</b><small>' + esc(bits) + '</small></span></a>';
  }
  function trow(t) {
    var bits = [pl(t.starts, 'start'), t.last ? 'last ran ' + date(t.last) : ''].filter(Boolean).join(', ');
    return '<a href="' + esc(S.hrefTrainer(t.name)) + '"><span><b>' + esc(t.name) + '</b><small>' + bits + '</small></span></a>';
  }
  /* the Registry: any horse ever bred, raced or not, and sires */
  function rrow(h) {
    var bits = [h.born ? h.born + ' crop' : '', h.sire ? 'by ' + S.tc(h.sire) : '', h.dsire ? 'out of ' + (/^[aeiou]/i.test(h.dsire) ? 'an ' : 'a ') + S.tc(h.dsire) + ' mare' : ''].filter(Boolean).join(', ');
    return '<a href="' + esc(S.hrefFamily(h.lid)) + '"><span><b>' + esc(S.tc(h.name)) + '</b><small>' + esc(bits) + '</small></span></a>';
  }
  function srow(r) {
    var bits = r.foals ? num(r.foals) + ' foals' + (r.first ? ', crops ' + r.first + (r.last && r.last !== r.first ? ' to ' + r.last : '') : '') : num(r.as_ds) + ' as a dam\u2019s sire';
    return '<a href="' + esc(S.hrefSire(r.id)) + '"><span><b>' + esc(S.tc(r.name)) + '</b><small>' + esc(bits) + '</small></span></a>';
  }
  function show(j) {
    var q = j.q, reg = kind() === 'reg', h = j.horses || [], t = (reg ? j.sires : j.trainers) || [];
    box.dataset.mode = 'ta';
    box.innerHTML = (h.length || t.length
      ? (reg ? (t.length ? '<p class="ghd">Sires</p>' + t.map(srow).join('') : '') + (h.length ? (t.length ? '<hr>' : '') + '<p class="ghd">Horses</p>' + h.map(rrow).join('') : '')
        : (h.length ? '<p class="ghd">Horses</p>' + h.map(row).join('') : '') + (t.length ? (h.length ? '<hr>' : '') + '<p class="ghd">Trainers</p>' + t.map(trow).join('') : ''))
      : '<p>No ' + (reg ? 'horse or sire in the registry' : kind() === 'owner' ? 'trainer' : kind() === 'horse' ? 'horse' : 'horse or trainer') + ' starts with &ldquo;' + esc(q) + '&rdquo;' + (reg ? '' : ' in the race data') + '.</p>') +
      '<p class="tahint">Enter searches for &ldquo;' + esc(q) + '&rdquo;' + (reg ? ', including names that only contain it.' : '. Use * as a wildcard.') + '</p>';
    box.hidden = false; input.setAttribute('aria-expanded', 'true');
  }
  input.addEventListener('input', function () {
    clearTimeout(timer);
    var q = input.value.trim().replace(/\s+/g, ' '), k = kind();
    seq++;
    if (box.dataset.mode === 'res') box.dataset.mode = 'ta';    // typing again replaces an old result list
    if (!k || q.length < 2 || /[*%_]/.test(q) || /^\d/.test(q)) { close(); return; }
    timer = setTimeout(function () {
      var my = ++seq;
      S.api(k === 'reg' ? '/api/reg-suggest?q=' + enc(q) : '/api/suggest?k=' + enc(k) + '&q=' + enc(q)).then(function (j) { if (my === seq && input.value.trim().replace(/\s+/g, ' ') === q) show(j); }, function () {});
    }, 180);
  });
  form.addEventListener('submit', function () { seq++; clearTimeout(timer); box.dataset.mode = 'res'; });
  return { close: close };
};
/* arrow keys run through the links in a result list; Escape closes it */
var arrowNav = S.arrowNav = function (form, input, box, close) {
  form.addEventListener('keydown', function (e) {
    var links = [].slice.call(box.querySelectorAll('a'));
    if (e.key === 'Escape') { if (!box.hidden) { e.preventDefault(); close(); input.focus(); } return; }
    if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && !box.hidden && links.length) {
      e.preventDefault();
      var i = links.indexOf(document.activeElement);
      i = e.key === 'ArrowDown' ? Math.min(links.length - 1, i + 1) : i - 1;
      (i < 0 ? input : links[i]).focus();
    }
  });
  document.addEventListener('click', function (e) { if (!form.contains(e.target) && !box.contains(e.target)) close(); });
};
function wireSearch(form, box) {
  if (!form) return;
  box = box || form.querySelector('.sres');
  var input = form.querySelector('input'), token = 0;
  function close() { box.hidden = true; box.dataset.mode = ''; input.setAttribute('aria-expanded', 'false'); }
  form._close = close;
  S.typeahead(form, input, box, function () { return S.section === 'reg' ? 'reg' : 'all'; });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var my = ++token;
    box.hidden = false; input.setAttribute('aria-expanded', 'true'); box.innerHTML = '<p>Searching&hellip;</p>';
    (S.section === 'reg' ? S.regLookup : S.lookup)(input.value).then(function (res) {
      if (my !== token) return;
      if (res.kind === 'go') { close(); S.go(res.href); return; }
      if (res.kind === 'none') { close(); return; }
      box.innerHTML = res.kind === 'reg' ? regResultsHtml(res) : resultsHtml(res);
    });
  });
  arrowNav(form, input, box, close);
  document.addEventListener('keydown', function (e) {
    var t = e.target, typing = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable);
    if (e.key === '/' && !typing && !e.ctrlKey && !e.metaKey && document.body.contains(input) && !sheetEl) { e.preventDefault(); input.focus(); input.select(); }
  });
}
/* phone: the Search tab opens a full-screen sheet */
var sheetEl = null, sheetReturn = null;
function openSheet() {
  if (sheetEl) return;
  sheetReturn = document.activeElement;
  sheetEl = document.createElement('div');
  sheetEl.className = 'sheet';
  sheetEl.setAttribute('role', 'dialog'); sheetEl.setAttribute('aria-modal', 'true'); sheetEl.setAttribute('aria-label', 'Search');
  sheetEl.innerHTML = '<div class="sheet-top"><form class="search" role="search" autocomplete="off">' + I.search +
    (S.section === 'reg' ? '<input type="search" enterkeyhint="search" placeholder="Horse or sire" aria-label="Search any horse or sire"><div class="sres" hidden></div></form>' +
      '<button type="button" class="closebtn">Close</button></div><p class="hint">Any horse ever bred, raced or not, by name or ID. Or a sire, for his crops and crosses.</p>'
    : '<input type="search" enterkeyhint="search" placeholder="Horse, trainer or race ID" aria-label="Search any horse, trainer or race"><div class="sres" hidden></div></form>' +
      '<button type="button" class="closebtn">Close</button></div><p class="hint">A horse name or ID, a trainer, or a race ID such as 8618.5303.</p>');
  document.body.appendChild(sheetEl);
  var form = sheetEl.querySelector('form'), box = form.querySelector('.sres');
  sheetEl.appendChild(box);                      /* the list sits under the bar, not inside it */
  wireSearch(form, box);
  sheetEl.querySelector('.closebtn').addEventListener('click', closeSearch);
  sheetEl.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeSearch(); });
  var tab = document.getElementById('sdc-mtab-search'); if (tab) tab.setAttribute('aria-expanded', 'true');
  document.body.style.overflow = 'hidden';
  sheetEl.querySelector('input').focus();
}
function closeSearch() {
  document.querySelectorAll('.search').forEach(function (f) { if (f._close) f._close(); });
  if (!sheetEl) return;
  sheetEl.remove(); sheetEl = null;
  document.body.style.overflow = '';
  var tab = document.getElementById('sdc-mtab-search'); if (tab) tab.setAttribute('aria-expanded', 'false');
  if (sheetReturn && sheetReturn.focus) sheetReturn.focus();
}

/* ------------------------------------------------------------ race tables (wide screens) */
/* columns: heading, alignment, cell, sort value. Every value goes through esc(). */
S.COLS = {
  date: { h: 'Date', l: 1, cell: function (r) { return '<td class="l datec">' + date(r.date) + '</td>'; }, v: function (r) { return r.racenum; } },
  race: { h: 'Race', l: 1, cell: function (r) { return '<td class="l">' + S.raceLink(r) + '</td>'; }, v: function (r) { return r.track + ' ' + String(1000 + Number(r.race_no)); } },
  horse: { h: 'Horse', l: 1, cell: function (r, o) { return '<td class="l nm">' + S.horseLink(r.hid, r.hname) + (o.mark && String(r.hid) === String(o.mark) && o.markTag ? '<span class="tag fill">' + esc(o.markTag) + '</span>' : '') + '</td>'; }, v: function (r) { return String(r.hname || ''); } },
  trainer: { h: 'Trainer', l: 1, cell: function (r) { return '<td class="l">' + S.trainerLink(r.oname) + '</td>'; }, v: function (r) { return String(r.oname || '').toLowerCase(); } },
  fin: { h: 'Finish', l: 1, cell: function (r, o) { return '<td class="l">' + S.fin(r.fin, o.of === false ? null : r.size) + '</td>'; }, v: function (r) { return r.fin; } },
  sp: { h: 'Speed', cell: function (r) { return '<td>' + S.chip(r.sp) + '</td>'; }, v: function (r) { return r.sp; } },
  post: { h: 'Post', cell: function (r) { return '<td class="q">' + esc(r.ppos) + '</td>'; }, v: function (r) { return r.ppos; } },
  dist: { h: 'Furlongs', cell: function (r) { return '<td>' + S.furl(r.dist) + '</td>'; }, v: function (r) { return r.dist; } },
  surf: { h: 'Surface', l: 1, cell: function (r) { return '<td class="l">' + S.surf(r) + '</td>'; }, v: function (r) { return S.surfWord(r); } },
  age: { h: 'Age group', l: 1, cell: function (r) { return '<td class="l q">' + esc(r.age) + '</td>'; }, v: function (r) { return r.age || ''; } },
  type: { h: 'Race type', l: 1, cell: function (r) { return '<td class="l">' + esc(S.raceType(r)) + '</td>'; }, v: function (r) { return S.raceType(r); } },
  earn: { h: 'Earned', cell: function (r) { return '<td>' + money(r.earn) + '</td>'; }, v: function (r) { return r.earn; } },
  bp: { h: 'BP', cell: function (r) { return '<td class="q">' + esc(r.bps) + '</td>'; }, v: function (r) { return r.bps; } },
  odds: { h: 'Odds', cell: function (r) { return '<td class="q">' + (r.odds == null ? '' : Number(r.odds).toFixed(2)) + '</td>'; }, v: function (r) { return r.odds; } },
  purse: { h: 'Purse', cell: function (r) { return '<td class="q">' + money(r.purse) + '</td>'; }, v: function (r) { return r.purse; } },
  cprice: { h: 'Claim price', cell: function (r) { return '<td class="q">' + (r.cprice > 100 ? money(r.cprice) : '') + '</td>'; }, v: function (r) { return r.cprice; } },
  rk: { h: '#', cell: function (r) { return '<td class="rk">' + esc(r.rank) + '</td>'; }, v: function (r) { return r.rank; } },
  racenum: { h: 'Race ID', cell: function (r) { return '<td class="q">' + Number(r.racenum).toFixed(4) + '</td>'; }, v: function (r) { return r.racenum; } }
};
/* sort: numbers in number order, blanks always last */
S.sortRows = function (rows, key, dir, cols) {
  var c = (cols || S.COLS)[key];
  if (!c) return rows.slice();
  var d = dir === 'asc' ? 1 : -1;
  return rows.map(function (r, i) { return [c.v(r), i, r]; }).sort(function (a, b) {
    var x = a[0], y = b[0], nx = x == null || x === '', ny = y == null || y === '';
    if (nx || ny) return nx && ny ? a[1] - b[1] : (nx ? 1 : -1);
    var cmp = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y));
    return cmp ? cmp * d : a[1] - b[1];
  }).map(function (x) { return x[2]; });
};
/* sort buttons in the heading. A number column starts high to low; a word column starts A to Z. */
S.thead = function (cols, defs, sortKey, sortDir, plain) {
  return '<thead><tr>' + cols.map(function (k) {
    var c = defs[k], srt = k === sortKey;
    var aria = srt ? ' aria-sort="' + (sortDir === 'asc' ? 'ascending' : 'descending') + '"' : '';
    var label = 'Sort by ' + c.h.toLowerCase();
    return '<th scope="col" class="' + (c.l ? 'l' : '') + (srt ? ' sorted' : '') + '"' + aria + '>' +
      (c.nosort || plain ? '<span class="th">' + esc(c.h) + (srt && plain ? (sortDir === 'asc' ? I.up : I.down) : '') + '</span>' : '<button type="button" class="th" data-sort="' + k + '" title="' + esc(label) + '">' + esc(c.h) + (srt ? (sortDir === 'asc' ? I.up : I.down) : '') + '</button>') + '</th>';
  }).join('') + '</tr></thead>';
};
/* o: {cols, sortKey, sortDir, years, mark, markTag, of, defs} */
S.raceTable = function (rows, o) {
  var defs = o.defs || S.COLS, cols = o.cols;
  var body = '', prevY = null;
  var byYear = {};
  if (o.years) rows.forEach(function (r) { var y = (r.date || '').slice(0, 4); var b = byYear[y] || (byYear[y] = { n: 0, w: 0 }); b.n++; if (r.fin === 1) b.w++; });
  rows.forEach(function (r) {
    var y = (r.date || '').slice(0, 4);
    if (o.years && y !== prevY) body += '<tr class="grp yr"><th colspan="' + cols.length + '" scope="colgroup"><b>' + esc(y) + '</b> &nbsp;' + pl(byYear[y].n, 'start') + ', ' + pl(byYear[y].w, 'win') + '</th></tr>';
    prevY = y;
    var me = o.mark && String(r.hid) === String(o.mark);
    body += '<tr' + (me ? ' class="me"' : '') + '>' + cols.map(function (k) {
      var td = defs[k].cell(r, o);
      return k === o.sortKey ? td.replace(/^<td( class=")?/, function (m, c) { return c ? '<td class="sorted ' : '<td class="sorted"'; }) : td;
    }).join('') + '</tr>';
  });
  return '<table class="t rt">' + S.thead(cols, defs, o.sortKey, o.sortDir, o.plain) + '<tbody>' + body + '</tbody></table>';
};
/* wire the sort buttons of a table rendered by S.raceTable */
S.wireSort = function (root, cb) {
  root.querySelectorAll('button.th[data-sort]').forEach(function (b) {
    b.addEventListener('click', function () { cb(b.dataset.sort); });
  });
};
S.nextSort = function (key, curKey, curDir, defs) {
  var c = (defs || S.COLS)[key];
  if (key === curKey) return curDir === 'asc' ? 'desc' : 'asc';
  if (c && c.dir) return c.dir;
  return c && c.l && key !== 'date' && key !== 'fin' ? 'asc' : (key === 'fin' || key === 'post' || key === 'odds' || key === 'rk' ? 'asc' : 'desc');
};

/* the column chooser: a button and a short list of checkboxes; the choice lives in the address */
S.colsMenu = function (all, shown, defs) {
  defs = defs || S.COLS;
  return '<span class="pop"><button class="btn sm" type="button" aria-expanded="false" aria-haspopup="true" data-cols>Columns' + I.down + '</button>' +
    '<div class="popbox" hidden><p class="fine">Show these columns</p>' + all.map(function (k) {
      return '<label class="chk"><input type="checkbox" value="' + k + '"' + (shown.indexOf(k) >= 0 ? ' checked' : '') + '>' + esc(defs[k].h) + '</label>';
    }).join('') + '</div></span>';
};
S.wireColsMenu = function (root, onChange) {
  var btn = root.querySelector('button[data-cols]');
  if (!btn) return;
  var box = btn.nextElementSibling;
  var set = function (open) { box.hidden = !open; btn.setAttribute('aria-expanded', open ? 'true' : 'false'); };
  btn.addEventListener('click', function (e) { e.stopPropagation(); set(box.hidden); if (!box.hidden) { var f = box.querySelector('input'); if (f) f.focus(); } });
  box.addEventListener('click', function (e) { e.stopPropagation(); });
  box.addEventListener('change', function () {
    var on = [].slice.call(box.querySelectorAll('input:checked')).map(function (x) { return x.value; });
    onChange(on);
  });
  box.addEventListener('keydown', function (e) { if (e.key === 'Escape') { set(false); btn.focus(); } });
  document.addEventListener('click', function () { set(false); });
};

/* ------------------------------------------------------------ race cards (phones) */
S.pos = function (fin, size) {
  var cls = fin === 1 ? 'w' : (fin === 2 || fin === 3) ? 'pl' : '';
  return '<div class="pos ' + cls + '"><b>' + (fin == null ? '&ndash;' : S.ordn(fin)) + '</b>' + (size ? '<small>of ' + esc(size) + '</small>' : '') + '</div>';
};
S.spd = function (v, label, one) {
  if (v == null || v === '' || Number(v) <= 0) return '<div class="spd none"><b>no figure</b></div>';
  v = Number(v);
  var cls = v >= 115 ? 'top' : v >= 100 ? 'mid' : '';
  return '<div class="spd ' + cls + '"><b>' + (one ? f1(v) : sp(v)) + '</b><small>' + esc(label || 'speed') + '</small></div>';
};
function condBits(r) {
  return '<span>' + S.furl(r.dist) + 'f</span><span>' + S.surf(r) + '</span><span>' + esc(S.raceType(r)) + '</span>';
}
/* 'horse': on a horse's page the whole card opens the race.
   'trainer': the card opens the race; the underlined name opens the horse. */
S.raceCard = function (r, variant) {
  if (variant === 'horse') {
    var mid = '<div class="mid"><div class="l1"><span>' + esc(S.raceName(r)) + '</span><span class="dt">' + date(r.date) + '</span></div>' +
      '<div class="l2">' + condBits(r) + '</div>' +
      '<div class="l3"><span>Purse ' + money(r.purse) + '</span><span>odds ' + (r.odds == null ? '' : Number(r.odds).toFixed(2)) + '</span><span>post ' + esc(r.ppos) + '</span></div></div>';
    return '<a class="rc" href="' + esc(S.hrefRace(r.racenum)) + '" aria-label="' + esc(S.raceName(r) + ', ' + date(r.date) + ', finished ' + S.ordn(r.fin) + ' of ' + r.size + ', speed ' + sp(r.sp)) + '">' +
      S.pos(r.fin, r.size) + mid + S.spd(r.sp) + '</a>';
  }
  var mid2 = '<div class="mid"><div class="l1' + (variant === 'list' && r.oname ? ' two' : '') + '"><a class="sec" href="' + esc(S.hrefHorse(r.hid)) + '">' + esc(S.tc(r.hname)) + '</a>' +
    (variant === 'list' && r.oname ? '<a class="sec q" href="' + esc(S.hrefTrainer(r.oname)) + '">' + esc(r.oname) + '</a>' : '') + '</div>' +
    '<div class="l2"><a class="main" href="' + esc(S.hrefRace(r.racenum)) + '">' + esc(S.raceName(r)) + ', ' + date(r.date) + '</a></div>' +
    '<div class="l3">' + condBits(r) + '</div></div>';
  return '<div class="rc">' + S.pos(r.fin, r.size) + mid2 + S.spd(r.sp) + '</div>';
};

/* ------------------------------------------------------------ summary pieces shared by the horse and trainer pages */
S.meters = function (s) {
  return '<div class="meters">' + [['90 or better', s.n90, s.p90], ['100 or better', s.n100, s.p100], ['110 or better', s.n110, s.p110]].map(function (m) {
    var p = Number(m[2]) || 0;
    return '<div class="meter"><span>' + m[0] + '</span><span class="bar" aria-hidden="true"><span style="width:' + Math.min(100, p).toFixed(1) + '%"></span></span>' +
      '<span class="v"><b>' + num(m[1]) + '</b> ' + (m[1] === 1 ? 'run' : 'runs') + ', ' + p.toFixed(1) + '%</span></div>';
  }).join('') + '</div>';
};
S.byTypeTable = function (s, withHorse) {
  var rows = (s.by_type || []).map(function (b) {
    return '<tr><td class="l"><span class="sf">' + S.surfLetter(b.surface) + esc(b.surface) + ' ' + esc(String(b.dist).toLowerCase()) + '</span></td><td>' + num(b.n) + '</td><td>' + sp(b.avg) + '</td><td>' + S.chip(b.max) + '</td>' +
      (withHorse ? '<td class="l">' + (b.hid ? S.horseLink(b.hid, b.hname, 'lk q') : '') + '</td>' : '') + '</tr>';
  }).join('');
  return '<table class="t"><thead><tr><th scope="col" class="l">Surface and distance</th><th scope="col">Runs</th><th scope="col">Avg speed</th><th scope="col">Best speed</th>' +
    (withHorse ? '<th scope="col" class="l">Best run by</th>' : '') + '</tr></thead><tbody>' + rows + '</tbody></table>';
};
S.byClassTable = function (s) {
  var rows = (s.by_class || []).map(function (b) {
    if (!b.starts) return '<tr><td class="l">' + esc(b.cls) + '</td><td colspan="6" class="gap">No starts</td></tr>';
    return '<tr><td class="l">' + esc(b.cls) + '</td><td>' + num(b.starts) + '</td><td>' + num(b.wins) + '</td><td class="b">' + f1(b.win_pct) + '</td><td>' + money(b.earn) + '</td><td>' + sp(b.avg_speed) + '</td><td>' + S.chip(b.top_speed) + '</td></tr>';
  }).join('');
  return '<table class="t"><thead><tr><th scope="col" class="l">Class</th><th scope="col">Starts</th><th scope="col">Wins</th><th scope="col">Win %</th><th scope="col">Earned</th><th scope="col">Avg speed</th><th scope="col">Best speed</th></tr></thead><tbody>' + rows + '</tbody></table>';
};
S.byLayoffTable = function (s) {
  var rows = (s.by_layoff || []).map(function (b) {
    if (!b.starts) return '<tr><td class="l">' + esc(b.label) + '</td><td colspan="4" class="gap">No starts</td></tr>';
    return '<tr><td class="l">' + esc(b.label) + '</td><td>' + num(b.starts) + '</td><td>' + num(b.wins) + '</td><td class="b">' + f1(b.win_pct) + '</td><td>' + f1(b.itm_pct) + '</td></tr>';
  }).join('');
  return '<table class="t"><thead><tr><th scope="col" class="l">Days since the last run</th><th scope="col">Starts</th><th scope="col">Wins</th><th scope="col">Win %</th><th scope="col">In the money %</th></tr></thead><tbody>' + rows + '</tbody></table>';
};
S.mByType = function (s) {
  var rows = (s.by_type || []).map(function (b) {
    return '<tr class="solo"><td class="l"><span class="sf">' + S.surfLetter(b.surface) + esc(b.surface) + ' ' + esc(String(b.dist).toLowerCase()) + '</span></td><td>' + num(b.n) + '</td><td>' + sp(b.avg) + '</td><td>' + S.chip(b.max) + '</td></tr>';
  }).join('');
  return '<table class="mt"><thead><tr><th scope="col" class="l">Surface and distance</th><th scope="col">Runs</th><th scope="col">Avg speed</th><th scope="col">Best speed</th></tr></thead><tbody>' + rows + '</tbody></table>';
};
S.mByClass = function (s) {
  var rows = (s.by_class || []).map(function (b) {
    if (!b.starts) return '<div class="clsrow"><div class="top"><b>' + esc(b.cls) + '</b><span>No starts</span></div></div>';
    var p = Number(b.win_pct) || 0;
    return '<div class="clsrow"><div class="top"><b>' + esc(b.cls) + '</b><span>' + pl(b.wins, 'win') + ' in ' + num(b.starts) + ', ' + money(b.earn) + '</span></div>' +
      '<div class="bot"><span class="bar" aria-hidden="true"><span style="width:' + Math.min(100, p).toFixed(1) + '%"></span></span><span class="pc">' + p.toFixed(1) + '%</span>' + S.chip(b.top_speed) + '</div></div>';
  }).join('');
  return '<div class="clshead"><span>Share of starts won</span><span>Win %</span><span>Best speed</span></div><div class="clsrows">' + rows + '</div>';
};
S.mByLayoff = function (s) {
  var rows = (s.by_layoff || []).map(function (b) {
    if (!b.starts) return '<tr class="solo"><td class="l">' + esc(b.label) + '</td><td colspan="4" style="font-size:12.5px;color:var(--mute)">No starts</td></tr>';
    return '<tr class="solo"><td class="l">' + esc(b.label) + '</td><td>' + num(b.starts) + '</td><td>' + num(b.wins) + '</td><td class="b">' + f1(b.win_pct) + '</td><td>' + f1(b.itm_pct) + '</td></tr>';
  }).join('');
  return '<table class="mt"><thead><tr><th scope="col" class="l">Days since the last run</th><th scope="col">Starts</th><th scope="col">Wins</th><th scope="col">Win %</th><th scope="col">In the money %</th></tr></thead><tbody>' + rows + '</tbody></table>';
};
/* the six numbers that lead a profile */
S.scoreCells = function (s, bestHtml, span) {
  var st = { starts: s.starts, w: s.w, p: s.p, s: s.s };
  return '<div><dt>Starts</dt><dd>' + num(s.starts) + '</dd><p class="x">' + (span || '') + '</p></div>' +
    '<div><dt>Win-place-show</dt><dd>' + S.rec(s) + '</dd><p class="x">' + S.wps(st) + '4th ' + num(s.fourth) + ', 5th ' + num(s.fifth) + '</p></div>' +
    '<div><dt>Win %</dt><dd>' + f1(s.win_pct) + '%</dd><p class="x">in the money <b>' + f1(s.itm_pct) + '%</b></p></div>' +
    '<div><dt>Earned</dt><dd>' + money(s.earn) + '</dd><p class="x">' + money(s.earn_per_start) + ' per start</p></div>' +
    '<div><dt>Best speed</dt><dd>' + sp(s.max_speed) + '</dd><p class="x">' + (bestHtml || '') + '</p></div>' +
    '<div><dt>Average speed</dt><dd>' + sp(s.avg_speed) + '</dd><p class="x">100 is solid, 115 is top class</p></div>';
};
S.ringrow = function (s) {
  return '<div class="ringrow">' + S.ring(s.win_pct, 'win') + '<div><p class="lab">Win-place-show</p><p class="rec">' + S.rec(s) + '</p>' +
    '<p class="x">' + pl(s.starts, 'start') + ', in the money ' + f1(s.itm_pct) + '%</p><p class="x">4th ' + num(s.fourth) + ', 5th ' + num(s.fifth) + '</p></div></div>';
};
S.tiles4 = function (s, bestText) {
  var tier = s.max_speed >= 115 ? '<span class="sp top">top class</span>' : s.max_speed >= 100 ? '<span class="sp mid">solid</span>' : '';
  return '<dl class="tiles">' +
    '<div class="tile"><dt>Earned</dt><dd>' + money(s.earn) + '</dd><p class="x">best race ' + money(s.best_earn) + '</p></div>' +
    '<div class="tile"><dt>Best speed</dt><dd>' + sp(s.max_speed) + '</dd><p class="x">' + tier + (bestText || '') + '</p></div>' +
    '<div class="tile"><dt>Average speed</dt><dd>' + sp(s.avg_speed) + '</dd><p class="x">100 is solid</p></div>' +
    '<div class="tile"><dt>Per start</dt><dd>' + money(s.earn_per_start) + '</dd><p class="x">lifetime BP ' + num(s.bp_total) + '</p></div></dl>';
};
/* the row with the highest speed: the best-speed figure links to that race */
S.bestRow = function (rows) {
  var b = null;
  (rows || []).forEach(function (r) { if (r.sp != null && (!b || r.sp > b.sp)) b = r; });
  return b;
};
/* "On this page" marks the section on screen; the address does not change */
S.watchJump = function (nav) {
  if (!nav || !('IntersectionObserver' in window)) return;
  var links = [].slice.call(nav.querySelectorAll('a[href^="#"]'));
  var secs = links.map(function (a) { return document.getElementById(a.getAttribute('href').slice(1)); }).filter(Boolean);
  links.forEach(function (a) {
    a.addEventListener('click', function (e) {
      var t = document.getElementById(a.getAttribute('href').slice(1));
      if (!t) return;
      e.preventDefault();
      t.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
      links.forEach(function (x) { x.removeAttribute('aria-current'); }); a.setAttribute('aria-current', 'true');
    });
  });
  var io = new IntersectionObserver(function (ents) {
    ents.forEach(function (en) {
      if (!en.isIntersecting) return;
      links.forEach(function (x) { x.toggleAttribute('aria-current', x.getAttribute('href') === '#' + en.target.id); if (x.hasAttribute('aria-current')) x.setAttribute('aria-current', 'true'); });
    });
  }, { rootMargin: '-20% 0px -70% 0px' });
  secs.forEach(function (s) { io.observe(s); });
};
/* pages for a long list: 1 2 3 ... 14 15 */
S.pageList = function (cur, total) {
  var out = [];
  for (var p = 1; p <= total; p++) {
    if (p === 1 || p === total || Math.abs(p - cur) <= 1 || (cur <= 3 && p <= 5) || (cur >= total - 2 && p >= total - 4)) out.push(p);
    else if (out[out.length - 1] !== '…') out.push('…');
  }
  return out;
};

/* ------------------------------------------------------------ a list of races with its controls
   Used by the horse page and the trainer page. Every control rewrites the address in place (no Back step).
   o: {el, rows, title, desc, mdesc, variant:'horse'|'trainer', defaultCols, allCols, segs:[{id,label,count,test}],
       segLabel, segInHead, years, per} */
S.races = function (o) {
  var per = o.per || 100, FIRST = 10;
  /* o.defs: column set (S.COLS); o.defSort: [key, dir] the rows already come in; o.hay(r): text the filter looks in;
     o.ages: false hides the age boxes; o.card(r): a phone card; o.sortOpts: the phone's order choices; o.keys: false hides the key */
  var allCols = o.allCols, defs = o.defs || S.COLS, DS = o.defSort || ['date', 'desc'], noun = o.noun || 'races';
  var px = o.px || '';            /* a second list on one page keeps its view under its own names in the address */
  var g = function (k, d) { return S.get(px + k, d); };
  var st = {
    s: g('s', DS[0]), d: g('d', DS[1]), w: g('w', 'all'), q: g('q', '').slice(0, 60),
    ag: g('ag', '').split(',').filter(function (x) { return /^[234]$/.test(x); }),
    c: null, p: Math.max(1, parseInt(g('p', '1'), 10) || 1), n: Math.max(FIRST, parseInt(g('n', String(FIRST)), 10) || FIRST), f: g('f', '') === '1'
  };
  var cq = g('c', '');
  st.c = cq ? cq.split(',').filter(function (k) { return allCols.indexOf(k) >= 0; }) : o.defaultCols.slice();
  if (!st.c.length) st.c = o.defaultCols.slice();
  if (!defs[st.s] || (allCols.indexOf(st.s) < 0 && st.s !== DS[0])) st.s = DS[0];
  if (st.d !== 'asc' && st.d !== 'desc') st.d = DS[1];
  if (!o.segs.some(function (x) { return x.id === st.w; })) st.w = 'all';
  var orderCols = function (list) { return allCols.filter(function (k) { return list.indexOf(k) >= 0; }); };
  st.c = orderCols(st.c);

  function save() {
    var same = st.c.join(',') === orderCols(o.defaultCols).join(',');
    var v = { s: st.s === DS[0] ? '' : st.s, d: st.d === DS[1] ? '' : st.d, w: st.w === 'all' ? '' : st.w, q: st.q,
      ag: st.ag.join(','), c: same ? '' : st.c.join(','), p: st.p > 1 ? st.p : '', n: st.n > FIRST ? st.n : '', f: st.f ? '1' : '' }, out = {};
    Object.keys(v).forEach(function (k) { out[px + k] = v[k]; });
    S.setParams(out);
  }
  function view() {
    var seg = o.segs.filter(function (x) { return x.id === st.w; })[0];
    var q = st.q.trim().toLowerCase();
    var out = o.rows.filter(function (r) {
      if (seg && seg.test && !seg.test(r)) return false;
      if (st.ag.length && o.ages !== false) {
        var a = S.horseAge(r.hid, r.date), grp = a == null ? '' : a >= 4 ? '4' : String(a);
        if (st.ag.indexOf(grp) < 0) return false;
      }
      if (q) {
        var hay = (o.hay ? o.hay(r) : [S.raceName(r), r.date, date(r.date), r.oname, S.tc(r.hname), S.raceType(r), S.surfWord(r), S.condWord(r), r.age, Number(r.racenum).toFixed(4)].join(' ')).toLowerCase();
        if (hay.indexOf(q) < 0) return false;
      }
      return true;
    });
    return st.s === DS[0] && st.d === DS[1] ? out : S.sortRows(out, st.s, st.d, defs);
  }
  var phone = S.phone();
  var segBtns = function (chips) {
    return o.segs.map(function (x) {
      return '<button type="button" data-seg="' + esc(x.id) + '" aria-pressed="' + (x.id === st.w) + '">' + esc(chips && x.short ? x.short : x.label) + (x.count != null ? ' <span class="ct">' + num(x.count) + '</span>' : '') + '</button>';
    }).join('');
  };
  var ageChecks = o.ages === false ? '' : ['2', '3', '4'].map(function (a) {
    return '<label class="chk"><input type="checkbox" data-age="' + a + '"' + (st.ag.indexOf(a) >= 0 ? ' checked' : '') + '>' + (a === '4' ? '4yo and up' : a + 'yo') + '</label>';
  }).join('');
  var el = o.el;
  if (!phone) {
    var seg = o.segs.length > 1 ? '<div class="seg" role="group" aria-label="' + esc(o.segLabel) + '">' + segBtns(false) + '</div>' : '';
    el.innerHTML = '<div class="sec-head"><div><h2>' + o.title + '</h2><p>' + o.desc + '</p></div>' + (o.segInHead ? seg : '') + '</div>' +
      '<div class="toolbar"><label class="filter">' + I.search + '<input type="search" data-q placeholder="Filter these ' + noun + '" aria-label="Filter these ' + noun + '" value="' + esc(st.q) + '"></label>' +
      (o.segInHead ? '' : seg) + ageChecks +
      '<span class="sp8"><span data-ccount></span>' + S.colsMenu(allCols, st.c, defs) + '</span></div>' +
      '<div data-list></div>' + (o.keys === false ? '' : S.KEYS_D);
  } else {
    var sortOpts = (o.sortOpts || [['date|desc', 'Newest first'], ['date|asc', 'Oldest first'], ['sp|desc', 'Fastest first'], ['fin|asc', 'Best finish first'], ['earn|desc', 'Most earned first']]).slice();
    var curSort = st.s + '|' + st.d;
    if (!sortOpts.some(function (x) { return x[0] === curSort; })) sortOpts.push([curSort, 'By ' + (defs[st.s] ? defs[st.s].h.toLowerCase() : st.s)]);
    el.innerHTML = (o.mtitle === false ? '' : '<h2>' + o.title + '</h2>') + '<p class="sub-p">' + o.mdesc + '</p>' +
      '<div class="chips" role="group" aria-label="' + esc(o.segLabel || 'Which ' + noun) + '">' + (o.segs.length > 1 ? segBtns(true) : '') +
      '<button type="button" data-fold aria-expanded="' + st.f + '" aria-controls="' + o.id + '-fold">Filter and sort' + I.down + '</button></div>' +
      '<div class="fold" id="' + o.id + '-fold"' + (st.f ? '' : ' hidden') + '><div class="ctl"><label class="filter">' + I.search +
      '<input type="search" data-q placeholder="Filter these ' + noun + '" aria-label="Filter these ' + noun + '" value="' + esc(st.q) + '"></label></div>' +
      '<div class="row">' + ageChecks + '</div><label class="sel">Order<select data-sort>' + sortOpts.map(function (x) {
        return '<option value="' + x[0] + '"' + (x[0] === curSort ? ' selected' : '') + '>' + x[1] + '</option>'; }).join('') + '</select></label></div>' +
      '<div data-list></div>' + (o.keys === false ? '' : S.KEYS_M);
  }
  var list = el.querySelector('[data-list]');

  function drawList(focusSel) {
    var v = view(), total = o.rows.length, html = '';
    var note = v.length === total ? '' : 'Showing ' + num(v.length) + ' of ' + num(total) + '.';
    if (!v.length) {
      list.innerHTML = '<p class="empty">No ' + noun + ' match these filters. <button class="btn sm" type="button" data-clear>Clear the filters</button></p>';
    } else if (!phone) {
      var pages = Math.max(1, Math.ceil(v.length / per));
      if (st.p > pages) st.p = pages;
      var from = (st.p - 1) * per, slice = v.slice(from, from + per);
      html = '<div class="tscroll">' + S.raceTable(slice, { cols: st.c, sortKey: st.s, sortDir: st.d, years: o.years && st.s === 'date', defs: defs, rank: o.rank }) + '</div>';
      if (pages > 1 || note) {
        html += '<div class="more"><span>' + (pages > 1 ? num(from + 1) + ' to ' + num(from + slice.length) + ' of ' + num(v.length) : '') + (note ? (pages > 1 ? '. ' : '') + note : '') + '</span>';
        if (pages > 1) {
          html += '<span class="pager"><span>Page ' + st.p + ' of ' + pages + '</span><nav class="pages" aria-label="Pages">' + S.pageList(st.p, pages).map(function (p) {
            return p === '…' ? '<span class="gapp" aria-hidden="true">&hellip;</span>' : '<a href="#" data-page="' + p + '"' + (p === st.p ? ' aria-current="page"' : '') + ' aria-label="Page ' + p + '">' + p + '</a>';
          }).join('') + '</nav><button class="btn sm" type="button" data-page="' + (st.p - 1) + '"' + (st.p <= 1 ? ' disabled' : '') + '>Previous</button>' +
            '<button class="btn sm" type="button" data-page="' + (st.p + 1) + '"' + (st.p >= pages ? ' disabled' : '') + '>Next ' + Math.min(per, v.length - st.p * per > 0 ? v.length - st.p * per : per) + '</button></span>';
        }
        html += '</div>';
      }
      list.innerHTML = html;
    } else {
      var shown = v.slice(0, st.n), left = v.length - shown.length;
      html = (note ? '<p class="sub-p" style="margin-top:12px">' + note + '</p>' : '') +
        '<div class="cards">' + shown.map(function (r, i) { return o.card ? o.card(r, i, st) : S.raceCard(r, o.variant); }).join('') + '</div>' +
        (left > 0 ? '<div class="more"><button class="btn block" type="button" data-moreb>Show more (' + num(left) + ' left)</button></div>' : '');
      list.innerHTML = html;
    }
    var cc = el.querySelector('[data-ccount]');
    if (cc) cc.textContent = st.c.length + ' of ' + allCols.length + ' columns';
    S.wireSort(list, function (k) {
      st.d = S.nextSort(k, st.s, st.d, defs); st.s = k; st.p = 1; save(); drawList('button.th[data-sort="' + k + '"]');
    });
    list.querySelectorAll('[data-page]').forEach(function (b) {
      b.addEventListener('click', function (e) {
        e.preventDefault();
        var p = Number(b.dataset.page); if (!(p >= 1)) return;
        st.p = p; save(); drawList();
        var h = el.querySelector('h2'); el.scrollIntoView({ block: 'start' }); if (h) { h.setAttribute('tabindex', '-1'); h.focus({ preventScroll: true }); }
      });
    });
    var mb = list.querySelector('[data-moreb]');
    if (mb) mb.addEventListener('click', function () {
      var before = st.n; st.n += per; save(); drawList();
      var cards = list.querySelectorAll('.rc, .pc'); var t = cards[before]; if (t) { var a = t.matches('a') ? t : t.querySelector('a.main'); if (a) a.focus({ preventScroll: true }); }
    });
    var cl = list.querySelector('[data-clear]');
    if (cl) cl.addEventListener('click', function () {
      st.q = ''; st.ag = []; st.w = 'all'; st.p = 1; save();
      el.querySelectorAll('[data-q]').forEach(function (x) { x.value = ''; });
      el.querySelectorAll('[data-age]').forEach(function (x) { x.checked = false; });
      el.querySelectorAll('[data-seg]').forEach(function (x) { x.setAttribute('aria-pressed', String(x.dataset.seg === 'all')); });
      drawList();
    });
    if (focusSel) { var f = list.querySelector(focusSel); if (f) f.focus(); }
  }
  /* wire the controls once */
  var qt = null;
  el.querySelectorAll('[data-q]').forEach(function (inp) {
    inp.addEventListener('input', function () { clearTimeout(qt); qt = setTimeout(function () { st.q = inp.value.slice(0, 60); st.p = 1; st.n = FIRST; save(); drawList(); }, 150); });
  });
  el.querySelectorAll('[data-seg]').forEach(function (b) {
    b.addEventListener('click', function () {
      st.w = b.dataset.seg; st.p = 1; st.n = FIRST;
      el.querySelectorAll('[data-seg]').forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
      save(); drawList();
    });
  });
  el.querySelectorAll('[data-age]').forEach(function (c) {
    c.addEventListener('change', function () {
      st.ag = [].slice.call(el.querySelectorAll('[data-age]:checked')).map(function (x) { return x.dataset.age; }); st.p = 1; st.n = FIRST; save(); drawList();
    });
  });
  var fb = el.querySelector('[data-fold]');
  if (fb) fb.addEventListener('click', function () {
    st.f = !st.f; fb.setAttribute('aria-expanded', String(st.f)); el.querySelector('.fold').hidden = !st.f; save();
    if (st.f) { var i = el.querySelector('.fold [data-q]'); if (i) i.focus(); }
  });
  var ss = el.querySelector('[data-sort]');
  if (ss) ss.addEventListener('change', function () { var x = ss.value.split('|'); st.s = x[0]; st.d = x[1]; save(); drawList(); });
  S.wireColsMenu(el, function (on) { st.c = orderCols(on.length ? on : o.defaultCols); save(); drawList(); });
  drawList();
  return {
    redraw: function () { drawList(); },
    /* hide a choice that turned out to have no races (and fall back to All if it was chosen) */
    hideSeg: function (id) {
      el.querySelectorAll('[data-seg="' + id + '"]').forEach(function (b) { b.hidden = true; });
      if (st.w === id) { st.w = 'all'; el.querySelectorAll('[data-seg]').forEach(function (x) { x.setAttribute('aria-pressed', String(x.dataset.seg === 'all')); }); save(); }
      drawList();
    }
  };
};
/* ------------------------------------------------------------ stage 2: the quick lists menu, the trainer table */
/* H: the home answer (/api/home) for the counts under each name; cur: the list being shown */
S.QUICK = [
  { slug: 'best-speeds', name: 'Best speeds, last 30 days', sub: function (H) { return H && H.speeds && H.speeds.top ? 'Fastest so far: ' + sp(H.speeds.top) : ''; } },
  { slug: 'stakes', name: 'Stakes races this year', sub: function (H) { return H && H.stakes && H.stakes.races != null ? pl(H.stakes.races, 'race') : ''; } },
  { slug: 'first-starters', name: 'First-time starters this year', sub: function (H) { var d = H && H.debuts; return d && d.count ? num(d.count) + ' debuts' + (d.debuts ? ', ' + f1(100 * d.wins / d.debuts) + '% won' : '') : ''; } },
  { slug: 'trainer-rankings', name: 'Trainer rankings this year', sub: function (H) { return H && H.rankings && H.rankings.count != null ? (H.rankings.rated != null ? num(H.rankings.rated) + ' rated, ' : '') + num(H.rankings.count) + ' trainers' : ''; } },
  { slug: 'champions', name: 'Champions this year', sub: function (H) { return H && H.champ ? H.champ : 'Horse of the Year and every division'; } },
  { slug: 'new-trainer', name: 'First time for a new trainer', sub: function (H) { return H && H.changes && H.changes.pairs != null ? num(H.changes.pairs) + ' changes of trainer' : ''; } },
  { href: '/top25', name: 'Top 25 speeds of the week', sub: function () { return 'Opens in the current screen'; } },
  { href: '/residency', name: 'Residency leaderboards', sub: function () { return 'Opens in the current screen'; } }
];
S.quickMenu = function (H, cur, label) {
  return '<nav class="qmenu" aria-label="' + esc(label || 'Quick lists') + '">' + S.QUICK.map(function (x) {
    var href = x.href || S.hrefList(x.slug), sub = x.sub(H);
    return '<a href="' + esc(href) + '"' + (cur && x.slug === cur ? ' aria-current="page"' : '') + '><span><b>' + esc(x.name) + '</b>' + (sub ? '<small>' + esc(sub) + '</small>' : '') + '</span>' + I.next + '</a>';
  }).join('') + '</nav>';
};
S.home = function () { return S.api('/api/home'); };

/* trainer rankings: one row per trainer */
S.RANK_DEFS = {
  rk: S.COLS.rk,
  trainer: { h: 'Trainer', l: 1, cell: function (r) { return '<td class="l">' + S.trainerLink(r.oname, 'lk') + '</td>'; }, v: function (r) { return String(r.oname || '').toLowerCase(); } },
  starts: { h: 'Starts', cell: function (r) { return '<td>' + num(r.starts) + '</td>'; }, v: function (r) { return r.starts; } },
  wins: { h: 'Wins', cell: function (r) { return '<td class="b">' + num(r.wins) + '</td>'; }, v: function (r) { return r.wins; } },
  seconds: { h: '2nd', cell: function (r) { return '<td>' + num(r.seconds) + '</td>'; }, v: function (r) { return r.seconds; } },
  thirds: { h: '3rd', cell: function (r) { return '<td>' + num(r.thirds) + '</td>'; }, v: function (r) { return r.thirds; } },
  winp: { h: 'Win %', cell: function (r) { return '<td class="b">' + f1(r.win_pct) + '</td>'; }, v: function (r) { return r.win_pct; } },
  itm: { h: 'In the money %', cell: function (r) { return '<td>' + f1(r.itm_pct) + '</td>'; }, v: function (r) { return r.itm_pct; } },
  stk: { h: 'Stakes wins', cell: function (r) { return '<td>' + num(r.stakes_wins) + '</td>'; }, v: function (r) { return r.stakes_wins; } },
  grd: { h: 'Graded wins', cell: function (r) { return '<td>' + num(r.graded_wins) + '</td>'; }, v: function (r) { return r.graded_wins; } },
  horses: { h: 'Horses', cell: function (r) { return '<td class="q">' + num(r.horses) + '</td>'; }, v: function (r) { return r.horses; } },
  earn: { h: 'Earned', cell: function (r) { return '<td>' + money(r.earn) + '</td>'; }, v: function (r) { return r.earn; } },
  avg: { h: 'Avg speed', cell: function (r) { return '<td>' + sp(r.avg_sp) + '</td>'; }, v: function (r) { return r.avg_sp; } },
  top: { h: 'Top speed', cell: function (r) { return '<td>' + S.chip(r.top_sp) + '</td>'; }, v: function (r) { return r.top_sp; } },
  bp: { h: 'BP', cell: function (r) { return '<td class="q">' + num(r.bps) + '</td>'; }, v: function (r) { return r.bps; } },
  rate: { h: 'Rating', cell: function (r) {
    if (r.rating == null) return '<td class="q" title="Not rated: too few starts this year">&ndash;</td>';
    var p = r.parts || {}, L = S.RATE_LABELS, tip = Object.keys(L).filter(function (k) { return p[k] != null; }).map(function (k) { return L[k] + ' ' + p[k]; }).join(', ');
    return '<td class="rate" title="' + esc(tip) + '"><b>' + f1(r.rating) + '</b><span class="rbar" aria-hidden="true"><i style="width:' + Math.max(0, Math.min(100, r.rating)) + '%"></i></span></td>';
  }, v: function (r) { return r.rating; } }
};
S.RATE_LABELS = { win: 'Wins vs expected', itm: 'In the money vs expected', stakes: 'Stakes per start', eps: '$ per start', top5: 'Top 5 vs expected' };
S.RANK_COLS = ['rk', 'trainer', 'rate', 'starts', 'wins', 'seconds', 'thirds', 'winp', 'itm', 'stk', 'earn', 'avg', 'top', 'bp'];
/* a trainer on a phone: place in the current order on the left, the record between, top speed on the right */
S.rankCard = function (r, place, by) {
  var cls = place === 1 ? 'w' : (place === 2 || place === 3) ? 'pl' : '';
  return '<a class="rc" href="' + esc(S.hrefTrainer(r.oname)) + '"><div class="pos ' + cls + '"><b>' + S.ordn(place) + '</b><small>' + esc(by || 'by rating') + '</small></div>' +
    '<div class="mid"><div class="l1"><span>' + esc(r.oname) + '</span></div>' +
    '<div class="l2"><span>' + num(r.wins) + ' wins in ' + num(r.starts) + '</span><span>' + f1(r.win_pct) + '%</span></div>' +
    '<div class="l3"><span>' + money(r.earn) + '</span><span>' + pl(r.stakes_wins, 'stakes win') + '</span></div></div>' +
    (r.rating != null ? '<div class="spd rate"><b>' + f1(r.rating) + '</b><small>rating</small></div>' : '<div class="spd none"><b>not rated</b><small>few starts</small></div>') + '</a>';
};
/* ------------------------------------------------------------ the big search form (home and search results)
   o: {k, q, from, to, cur}. The kind lives in the address (?k=) without a Back step. */
var KINDS = [['horse', 'Horse'], ['owner', 'Trainer'], ['race', 'Race']];
var HOLDER = { horse: 'Horse name or ID. Use * as a wildcard', owner: 'Trainer name. Use * as a wildcard', race: 'Race ID, for example 8618.5303' };
var MHOLDER = { horse: 'Horse name or ID', owner: 'Trainer name', race: 'Race ID, such as 8618.5303' };
S.searchTarget = function (k, q, o) {
  q = String(q || '').trim().replace(/\s+/g, ' ').slice(0, 60);
  o = o || {};
  if (!q) return { err: k === 'race' ? 'Type a race ID, for example 8618.5303.' : k === 'owner' ? 'Type a trainer name.' : 'Type a horse name or ID.' };
  if (o.from && o.to && o.from > o.to) return { err: 'The first date is after the last date.' };
  var dates = function (href) {
    var p = new URLSearchParams();
    if (o.from) p.set('from', o.from); if (o.to) p.set('to', o.to); if (o.cur && k === 'horse') p.set('cur', '1');
    var t = p.toString(); return t ? href + '&' + t : href;
  };
  if (k === 'race' || (k !== 'owner' && RACE_RE.test(q))) {
    if (!RACE_RE.test(q)) return { err: 'A race ID looks like 8618.5303: the race day, a dot, then four digits.' };
    return { href: S.hrefRace(q) };
  }
  if (k === 'horse' && HID_RE.test(q)) return { href: dates(S.hrefHorse(q)) };
  if (q.replace(/[*\s]/g, '').length < (k === 'owner' ? 1 : 2)) return { err: 'Type at least ' + (k === 'owner' ? 'one letter' : 'two letters') + ' besides the *.' };
  return { href: S.hrefSearch(k, q, { from: o.from, to: o.to, cur: o.cur && k === 'horse' ? '1' : '' }) };
};
S.bigSearch = function (el, o) {
  o = o || {};
  var k = KINDS.some(function (x) { return x[0] === o.k; }) ? o.k : 'horse';
  var phone = S.phone();
  var segs = '<div class="seg" role="group" aria-label="What to look up">' + KINDS.map(function (x) {
    return '<button type="button" data-k="' + x[0] + '" aria-pressed="' + (x[0] === k) + '">' + x[1] + '</button>';
  }).join('') + '</div>';
  var dated = !!(o.from || o.to);
  if (!phone) {
    el.innerHTML = '<form class="bigsearch" role="search" autocomplete="off" novalidate>' + segs + I.search +
      '<input type="search" name="q" enterkeyhint="search" value="' + esc(o.q || '') + '" placeholder="' + esc(HOLDER[k]) + '" aria-label="' + esc(HOLDER[k]) + '">' +
      '<button class="btn ink" type="submit">Search</button><div class="sres" hidden></div></form>' +
      '<div class="opts" data-opts><span class="lab">Optional</span>' +
      '<label class="filter"><span>First date</span><input type="date" name="from" value="' + esc(o.from || '') + '" aria-label="First date"></label>' +
      '<label class="filter"><span>Last date</span><input type="date" name="to" value="' + esc(o.to || '') + '" aria-label="Last date"></label>' +
      '<label class="chk" data-cur><input type="checkbox" name="cur"' + (o.cur ? ' checked' : '') + '>Current trainer only</label></div>' +
      '<p class="formerr" role="alert" data-err></p>';
  } else {
    el.innerHTML = '<form class="m-big" role="search" autocomplete="off" novalidate>' + segs +
      '<label class="field">' + I.search + '<input type="search" name="q" enterkeyhint="search" value="' + esc(o.q || '') + '" placeholder="' + esc(MHOLDER[k]) + '" aria-label="' + esc(HOLDER[k]) + '"><button class="btn ink" type="submit">Go</button></label><div class="sres" hidden></div></form>' +
      '<p class="fine" data-hint></p><p class="formerr" role="alert" data-err></p>' +
      '<div class="chips"><button type="button" data-dates aria-expanded="' + dated + '" aria-controls="sdc-dates">Dates: ' + (dated ? 'set' : 'any') + I.down + '</button>' +
      '<button type="button" data-curchip aria-pressed="' + !!o.cur + '">Current trainer only: ' + (o.cur ? 'on' : 'off') + '</button></div>' +
      '<div class="m-opts" id="sdc-dates"' + (dated ? '' : ' hidden') + '><label class="dt">First date<input type="date" name="from" value="' + esc(o.from || '') + '"></label>' +
      '<label class="dt">Last date<input type="date" name="to" value="' + esc(o.to || '') + '"></label></div>';
  }
  var form = el.querySelector('form'), input = form.querySelector('input[name=q]'), err = el.querySelector('[data-err]');
  var cur = !!o.cur, sbox = form.querySelector('.sres');
  var ta = S.typeahead(form, input, sbox, function () { return k === 'race' ? null : k; });
  input.setAttribute('aria-controls', 'sdc-bres'); input.setAttribute('aria-expanded', 'false'); sbox.id = 'sdc-bres';
  arrowNav(form, input, sbox, function () { sbox.hidden = true; sbox.dataset.mode = ''; input.setAttribute('aria-expanded', 'false'); });
  function paint() {
    el.querySelectorAll('[data-k]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.k === k)); });
    input.placeholder = (phone ? MHOLDER : HOLDER)[k]; input.setAttribute('aria-label', HOLDER[k]);
    var c1 = el.querySelector('[data-cur]'), c2 = el.querySelector('[data-curchip]'), hint = el.querySelector('[data-hint]');
    if (c1) c1.hidden = k !== 'horse';
    if (c2) c2.hidden = k !== 'horse';
    var od = el.querySelector('[data-opts]'); if (od) od.querySelectorAll('.filter').forEach(function (f) { f.hidden = k === 'race'; });
    var dc = el.querySelector('[data-dates]'); if (dc) dc.hidden = k === 'race';
    if (k === 'race') { var mo = el.querySelector('.m-opts'); if (mo) mo.hidden = true; }
    if (hint) hint.textContent = k === 'race' ? 'The race ID is on every race page, for example 8618.5303.' : 'Use * as a wildcard, for example ' + (k === 'owner' ? 'lgb*' : 'big r*') + '.';
  }
  el.querySelectorAll('[data-k]').forEach(function (b) {
    b.addEventListener('click', function () { k = b.dataset.k; err.textContent = ''; S.setParams({ k: k === 'horse' ? '' : k }); paint(); ta.close(); input.focus(); input.dispatchEvent(new Event('input')); });
  });
  var dc = el.querySelector('[data-dates]');
  if (dc) dc.addEventListener('click', function () {
    var box = el.querySelector('.m-opts'), open = box.hidden; box.hidden = !open; dc.setAttribute('aria-expanded', String(open));
    if (open) box.querySelector('input').focus();
  });
  var cc = el.querySelector('[data-curchip]');
  if (cc) cc.addEventListener('click', function () { cur = !cur; cc.setAttribute('aria-pressed', String(cur)); cc.textContent = 'Current trainer only: ' + (cur ? 'on' : 'off'); });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var f = el.querySelector('input[name=from]'), t = el.querySelector('input[name=to]'), c = el.querySelector('input[name=cur]');
    var from = k === 'race' || !f || !S.isoOk(f.value) ? '' : f.value, to = k === 'race' || !t || !S.isoOk(t.value) ? '' : t.value;
    var res = S.searchTarget(k, input.value, { from: from, to: to, cur: phone ? cur : !!(c && c.checked) });
    if (res.err) { err.textContent = res.err; input.focus(); return; }
    err.textContent = '';
    if (o.onGo && o.onGo(res.href) === false) return;
    S.go(res.href);
  });
  paint();
  return { input: input };
};
/* a page opened with a date filter says so at the top, with a way back to every race */
S.pageFilter = function (trainer) {
  var from = S.isoOk(S.get('from', '')) ? S.get('from', '') : '', to = S.isoOk(S.get('to', '')) ? S.get('to', '') : '';
  var cur = !trainer && S.get('cur', '') === '1';
  return { from: from, to: to, cur: cur, on: !!(from || to || cur), note: S.rangeNote(from, to, cur ? 'current trainer only' : '') };
};
S.filterBar = function (F) {
  if (!F.on || !main0()) return;
  var p = S.params(); ['from', 'to', 'cur'].forEach(function (k) { p.delete(k); });
  var all = location.pathname + (p.toString() ? '?' + p.toString() : '');
  var bar = document.createElement('div'); bar.className = 'fbar';
  bar.innerHTML = '<div class="wrap">' + I.info + '<span>Showing races ' + esc(F.note) + ' only.</span><a class="lk" href="' + esc(all) + '">Show every race</a></div>';
  main0().insertBefore(bar, main0().firstChild);
};
function main0() { return document.getElementById('main'); }
S.filterWeeks = function (F) { return F.from || F.to ? S.weeks(F.from, F.to) : Promise.resolve({ first: '', last: '' }); };
/* ------------------------------------------------------------ stage 3: the sire picker
   Type two letters: every sire whose name starts that way comes first, then names that contain it. Arrow keys move,
   Enter picks, Escape closes. o: {id, label, placeholder, value: {id, name}, onPick(row|null)} */
var pickN = 0;
S.sirePick = function (el, o) {
  var n = ++pickN, lid = 'pk' + n, cur = o.value || null, rows = [], on = -1, timer = 0, seq = 0;
  el.className = 'pick' + (cur ? ' set' : '');
  el.innerHTML = '<label for="' + lid + '">' + esc(o.label) + '</label><div class="box">' + I.search +
    '<input id="' + lid + '" type="search" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="' + lid + '-l" autocomplete="off" spellcheck="false" placeholder="' + esc(o.placeholder || 'Type part of a name') + '" value="' + esc(cur ? S.tc(cur.name) : '') + '">' +
    '<button type="button" class="clr" aria-label="Clear ' + esc(o.label) + '"' + (cur ? '' : ' hidden') + '>&times;</button></div>' +
    '<div class="sugg" id="' + lid + '-l" role="listbox" aria-label="' + esc(o.label) + ' choices" hidden></div>';
  var inp = el.querySelector('input'), list = el.querySelector('.sugg'), clr = el.querySelector('.clr');
  function close() { list.hidden = true; inp.setAttribute('aria-expanded', 'false'); inp.removeAttribute('aria-activedescendant'); on = -1; }
  function mark() {
    list.querySelectorAll('[role=option]').forEach(function (b, k) { b.classList.toggle('on', k === on); b.setAttribute('aria-selected', String(k === on)); });
    var b = list.querySelector('#' + lid + '-o' + on); if (b) { b.scrollIntoView({ block: 'nearest' }); inp.setAttribute('aria-activedescendant', b.id); }
  }
  function set(r, quiet) {
    cur = r; el.classList.toggle('set', !!r); clr.hidden = !r; inp.value = r ? S.tc(r.name) : ''; close();
    if (!quiet && o.onPick) o.onPick(r);
  }
  function show() {
    list.innerHTML = rows.length ? rows.map(function (r, k) {
      return '<div role="option" id="' + lid + '-o' + k + '" data-i="' + k + '" aria-selected="false"><b>' + esc(S.tc(r.name)) + '</b><small>' + (r.foals ? num(r.foals) + ' foals, crops ' + esc(r.first) + ' to ' + esc(r.last) : num(r.as_ds) + ' as a dam&rsquo;s sire') + '</small></div>';
    }).join('') : '<p>No sire by that name.</p>';
    list.hidden = false; inp.setAttribute('aria-expanded', 'true'); on = -1;
  }
  inp.addEventListener('input', function () {
    if (cur) { cur = null; el.classList.remove('set'); clr.hidden = true; if (o.onPick) o.onPick(null); }
    clearTimeout(timer);
    var q = inp.value.trim();
    if (q.length < 2) { close(); return; }
    timer = setTimeout(function () {
      var my = ++seq;
      S.api('/api/sires?q=' + enc(q)).then(function (j) { if (my !== seq) return; rows = j.rows || []; show(); }, function () {});
    }, 200);
  });
  inp.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { if (!list.hidden) { e.preventDefault(); close(); } return; }
    if (list.hidden || !rows.length) return;
    if (e.key === 'ArrowDown') { on = Math.min(rows.length - 1, on + 1); mark(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { on = Math.max(0, on - 1); mark(); e.preventDefault(); }
    else if (e.key === 'Enter') { set(rows[Math.max(0, on)]); e.preventDefault(); }
  });
  list.addEventListener('mousedown', function (e) { e.preventDefault(); });
  list.addEventListener('click', function (e) { var b = e.target.closest('[role=option]'); if (b) set(rows[Number(b.dataset.i)]); });
  inp.addEventListener('blur', function () { setTimeout(close, 150); });
  clr.addEventListener('click', function () { set(null); inp.focus(); });
  return { get: function () { return cur; }, set: function (r) { set(r, true); }, input: inp };
};

/* ------------------------------------------------------------ stage 3: Registry pieces */
S.COVER = { full: 'Full career', late: 'Late career only', before: 'Before the data', unraced: 'Unraced', notyet: 'Not raced yet', unknown: '' };
S.COVER_SHORT = { full: 'Full', late: 'Late only', before: 'Before the data', unraced: 'Unraced', notyet: 'Not raced yet', unknown: '' };
/* how much of a horse's career the race data holds: a small mark and a word, never color alone */
S.cover = function (c, short) {
  var w = (short ? S.COVER_SHORT : S.COVER)[c] || '';
  if (!w) return '';
  var icon = c === 'full' ? I.covFull : c === 'late' ? I.covLate : '<svg aria-hidden="true" class="cv-i" width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-dasharray="2 2"><circle cx="8" cy="8" r="5.2"/></svg>';
  return '<span class="cv cv-' + esc(c) + '">' + icon + esc(w) + '</span>';
};
/* the registry's own word for a horse: filly, colt, mare, horse, gelding (age from its crop) */
S.regAge = function (h, year) { return h && h.born && year ? year - h.born + 2 : null; };
S.regSex = function (h, year) {
  var a = S.regAge(h, year), x = h.sex || (h.stats && h.stats.sex) || '';
  if (x === 'F') return a != null && a < 5 ? 'filly' : 'mare';
  if (x === 'M') return a != null && a < 5 ? 'colt' : 'horse';
  if (x === 'G') return 'gelding';
  return h.foals ? 'mare' : '';
};
S.short = function (n) { return S.tc(n).replace(/\s*\([A-Za-z]{2,3}\)$/, ''); };
S.possShort = function (n) { var t = S.short(n); return t + (/s$/i.test(t) ? "'" : "'s"); };
S.famLink = function (h, cls) { return S.lk(S.hrefFamily(h.lid), esc(S.tc(h.name)), cls); };
S.sireLink = function (id, name, cls) { return id ? S.lk(S.hrefSire(id), esc(S.tc(name)), cls || 'lk q') : (name ? esc(S.tc(name)) : '<span class="q">not on file</span>'); };
S.hrefCombo = function (p) {
  var q = new URLSearchParams();
  ['s', 'ds', 'dds', 'from', 'to'].forEach(function (k) { if (p[k]) q.set(k, p[k]); });
  return S.SIRES + '?' + q.toString();
};
/* the bar from a sire's own average (centre) to this row: right of the line is better than his usual */
S.dv = function (v, base, span) {
  if (v == null || base == null) return '';
  span = span || 20;
  var d = Math.max(-1, Math.min(1, (v - base) / span)), w = Math.abs(d) * 50;
  var lab = (v >= base ? 'above' : 'below') + ' his average of ' + f1(base);
  return '<span class="dv" role="img" aria-label="' + lab + '" title="' + lab + '"><span class="' + (d >= 0 ? 'up' : 'dn') + '" style="' + (d >= 0 ? 'left:50%' : 'right:50%') + ';width:' + w.toFixed(1) + '%"></span></span>';
};
S.tri = function (v, base) {
  if (v == null || base == null || v === base) return '';
  return v > base ? '<span class="tri up" aria-label="above his overall" title="above his overall">&#9650;</span>' : '<span class="tri dn" aria-label="below his overall" title="below his overall">&#9660;</span>';
};
S.raced = function (st) { if (!st || !st.first) return ''; var a = st.first.slice(0, 4), b = st.last.slice(0, 4); return a === b ? a : a + ' to ' + b; };

/* ------------------------------------------------------------ wide tables
   A table wider than its space first tightens: headings wrap onto two lines and the cells close up (fit1), then the
   text gets a little smaller (fit2). Only a table that still does not fit scrolls sideways, and then its scroll bar
   sits above it and stays at the top of the window while the table is on screen. Desktop only; a phone swipes. */
function over(box) { return box.scrollWidth > box.clientWidth + 2; }
function railFor(box) {
  var rail = box.previousElementSibling && box.previousElementSibling.classList.contains('hrail') ? box.previousElementSibling : null;
  box.classList.remove('fit1', 'fit2');
  if (S.phone() || !over(box)) { if (rail) rail.remove(); box.classList.remove('cut-r', 'cut-l'); return; }
  box.classList.add('fit1');
  if (over(box)) box.classList.add('fit2');
  if (!over(box)) { if (rail) rail.remove(); box.classList.remove('cut-r', 'cut-l'); return; }
  if (!rail) {
    rail = document.createElement('div'); rail.className = 'hrail'; rail.setAttribute('aria-hidden', 'true');
    rail.innerHTML = '<div></div>';
    box.parentNode.insertBefore(rail, box);
    var busy = false;
    rail.addEventListener('scroll', function () { if (busy) { busy = false; return; } busy = true; box.scrollLeft = rail.scrollLeft; });
    box.addEventListener('scroll', function () { edges(box); if (busy) { busy = false; return; } busy = true; rail.scrollLeft = box.scrollLeft; });
  }
  rail.firstChild.style.width = box.scrollWidth + 'px';
  rail.style.width = box.clientWidth + 'px';
  edges(box);
}
function edges(box) {
  box.classList.toggle('cut-r', box.scrollLeft + box.clientWidth < box.scrollWidth - 2);
  box.classList.toggle('cut-l', box.scrollLeft > 2);
}
var railT = null;
function rails() { clearTimeout(railT); railT = setTimeout(function () { document.querySelectorAll('.tscroll').forEach(railFor); }, 60); }
S.rails = rails;
if (window.MutationObserver) {
  new MutationObserver(function (list) {
    for (var i = 0; i < list.length; i++) { var t = list[i].target; if (!(t.classList && t.classList.contains('hrail'))) { rails(); return; } }
  }).observe(document.documentElement, { childList: true, subtree: true });
}
window.addEventListener('resize', rails);
})();
