"""Horse of the Year and the division champions, worked out from the race database only.

One championship rating per horse per calendar year, 0 to 100, in one division by age and sex (2yo, 3yo, 4 and up;
colts, horses and geldings together, fillies and mares together). The rating's make-up stays inside the program:
the answers sent to pages carry ratings and places, never the parts or weights (Jef, Dec 3 2026).

A season takes a pass over that year's entries, a few seconds, so it is built in a background thread on its own
read-only connection and kept until the race data changes. Nothing here writes to the database.
"""
import datetime
import sqlite3
import threading
import time

from .store import week_to_date, date_to_week, split_racenum

VERSION = 2
MIN_STARTS = 3                              # fewer starts in the year: not rated
W = dict(rec=35, earn=20, spd=30, cons=15)  # the rating's parts; never sent to a page
BEST = 8                                    # races that count
GATE = 0.9                                  # a filly's rating against the males must reach 90% of the best male's
CLASS = {'GI': 10, 'G1': 10, 'G2': 6, 'G3': 4, 'Stk': 3}
SHARE_TOP = {1: 1.0, 2: 0.6, 3: 0.4, 4: 0.2}
SHARE = {1: 1.0, 2: 0.5, 3: 0.25}
DIVS = (('hoty', 'Horse of the Year', 'Any age, the best open record'),
        ('2', 'Champion 2-Year-Old', 'Colts and geldings'),
        ('2f', 'Champion 2-Year-Old Filly', 'Fillies'),
        ('3', 'Champion 3-Year-Old', 'Colts and geldings'),
        ('3f', 'Champion 3-Year-Old Filly', 'Fillies'),
        ('4', 'Champion Older Horse', '4 and up, horses and geldings'),
        ('4f', 'Champion Older Filly or Mare', '4 and up, fillies and mares'))
DIV_KEYS = tuple(k for k, _, _ in DIVS)
TITLES = {k: t for k, t, _ in DIVS}
def race_class(restr):
    if restr in CLASS:
        return CLASS[restr]
    r = restr or ''
    if r.startswith('M'):
        return 0.5                          # maiden
    if r[:1] in ('A', 'S'):
        return 1                            # allowance, starter
    return 0.5                              # claiming and anything else


def race_points(restr, purse, fin, size):
    """Points for one finish. 0 when the finish earns nothing."""
    top = restr in ('GI', 'G1') or (purse or 0) >= 1000000
    sh = (SHARE_TOP if top else SHARE).get(fin or 0, 0)
    if not sh:
        return 0.0
    big = 2.0 if (purse or 0) >= 3000000 else 1.5 if (purse or 0) >= 1000000 else 1.0
    return race_class(restr) * big * sh * (0.7 + 0.3 * min(size or 0, 10) / 10)


def open_points(pts, age, sex, fin):
    """The same race counted for the open score."""
    a = age or ''
    fil = a.startswith('F-')
    one = a[2:] in ('2', '3')                       # '_-2' or '_-3': one age only ('_-3+' is not)
    beat = sex == 'F' and a.startswith('O-') and 1 <= (fin or 0) <= 3
    return pts * (0.75 if fil else 1) * (0.9 if one else 1) * (1.25 if beat else 1)


def consistency(starts, wins, itm):
    """0 to 1: win rate (full at 50%) and in-the-money rate (full at 80%)."""
    if starts < MIN_STARTS:
        return 0.0
    return 0.6 * min(1.0, wins / starts / 0.5) + 0.4 * min(1.0, itm / starts / 0.8)


def pool(stats, hids, opened=False):
    """The marks a pool of horses is measured against: best race record, best earnings, fastest and middle speeds."""
    if not hids:
        return None
    k = 1 if opened else 0
    sps = sorted(stats[h][3] for h in hids)
    return (max(stats[h][k] for h in hids) or 1.0, max(stats[h][2] for h in hids) or 1.0, sps[-1], sps[len(sps) // 2])


def rate(st, ref, opened=False):
    """A rating, 0 to 100, for one horse's season against a pool. st: (record, open record, earned, best speeds, consistency)."""
    mrec, mearn, top, mid = ref
    rec = st[1 if opened else 0] / mrec
    earn = (st[2] / mearn) ** 0.5 if st[2] > 0 else 0.0
    spd = max(0.0, min(1.0, (st[3] - mid) / (top - mid))) if top > mid else 0.0
    return W['rec'] * min(1.0, rec) + W['earn'] * min(1.0, earn) + W['spd'] * spd + W['cons'] * st[4]


def crop_age(hid, year):
    """Age in a year from the horse ID: the first two digits are the crop (25 = a 2-year-old of 2024)."""
    h = str(int(hid))
    if len(h) < 9:
        return None
    return int(year) - 1997 - int(h[:2])


def division(age, sex):
    if age is None or age < 2:
        return None
    g = '2' if age == 2 else '3' if age == 3 else '4'
    return g + ('f' if sex == 'F' else '')


class Season:
    """One year's ratings, kept in memory.
    rows: hid -> (division, rating, starts, wins, in the money, G1 wins, best speeds, beat males at the top, sex, earned)
    vs: hid -> a filly or mare's rating against the males of her age (only those who beat males at the top)
    open: hid -> rating for Horse of the Year. order: title -> hids, best first. cross: fillies and mares in an open title."""

    def __init__(self, year, first_week, last_week, through, rows, order, vs, opn, cross):
        self.year, self.first_week, self.last_week, self.through = year, first_week, last_week, through
        self.rows, self.order, self.vs, self.open, self.cross = rows, order, vs, opn, cross
        self.built = time.time()
        self.summary = None

    def place(self, dv, hid):
        try:
            return self.order[dv].index(hid)
        except ValueError:
            return None

    def score(self, dv, hid):
        """A horse's rating as shown in a title's list, to one decimal."""
        if dv == 'hoty':
            v = self.open.get(hid)
        elif hid in self.cross and dv in ('2', '3', '4'):
            v = self.vs.get(hid)
        else:
            v = self.rows[hid][1]
        return None if v is None else round(v, 1)


class Champions:
    """The seasons of one database. Safe to share between request threads."""

    def __init__(self, db_path, anchor, log=None):
        self.db_path = db_path
        self.aw, self.ad = anchor
        self.log = log or (lambda *a: None)
        self.local = threading.local()
        self.lock = threading.Lock()
        self.build_lock = threading.Lock()     # one season at a time: a build briefly needs about 200 MB
        self.seasons = {}            # year -> Season
        self.building = {}           # year -> thread
        self.failed = {}             # year -> message
        self.ver = None

    # ---- connections and data range
    def db(self):
        c = getattr(self.local, 'c', None)
        if c is None:
            c = sqlite3.connect('file:%s?mode=ro' % self.db_path.replace('\\', '/'), uri=True, check_same_thread=False)
            c.execute('PRAGMA query_only=1')
            self.local.c = c
        return c

    def data_version(self):
        return tuple(self.db().execute('SELECT MIN(week), MAX(week), MAX(racenum) FROM races').fetchone())

    def years(self):
        lo, hi, _ = self.data_version()
        if lo is None:
            return []
        a, b = week_to_date(lo, self.aw, self.ad), week_to_date(hi, self.aw, self.ad)
        # a year that starts in late December (the data's first days) has too few races to name champions
        first = a.year if (a.month, a.day) <= (1, 31) else a.year + 1
        return list(range(b.year, first - 1, -1))

    def current_year(self):
        y = self.years()
        return y[0] if y else None

    def _check_version(self):
        v = self.data_version()
        if v != self.ver:
            with self.lock:
                self.seasons.clear()
                self.failed.clear()
                self.ver = v

    # ---- building
    def season(self, year, wait=False):
        """The Season for a year, or None while it is being worked out (a build starts in the background)."""
        self._check_version()
        s = self.seasons.get(year)
        if s is not None:
            return s
        with self.lock:
            t = self.building.get(year)
            if t is None or not t.is_alive():
                t = threading.Thread(target=self._build_safe, args=(year,), daemon=True)
                self.building[year] = t
                t.start()
        if wait:
            t.join()
            return self.seasons.get(year)
        return None

    def _build_safe(self, year):
        try:
            with self.build_lock:
                if year in self.seasons:
                    return
                t0 = time.time()
                s = self._build(year)
            with self.lock:
                self.seasons[year] = s
                # keep the two years asked for last; each holds every horse that ran that year
                for y in sorted(self.seasons, key=lambda y: self.seasons[y].built)[:-2]:
                    del self.seasons[y]
            self.log('champions', year, 'built %.1fs' % (time.time() - t0))
        except Exception as e:
            self.failed[year] = type(e).__name__
            self.log('champions', year, 'not built:', type(e).__name__, str(e)[:120])

    def bounds(self, year):
        lo, hi, _ = self.data_version()
        w0 = max(date_to_week(datetime.date(year, 1, 1), self.aw, self.ad), lo or 0)
        w1 = min(date_to_week(datetime.date(year, 12, 31), self.aw, self.ad), hi or 0)
        return w0, w1

    def _build(self, year):
        w0, w1 = self.bounds(year)
        db = self.db()
        H = {}
        q = ('SELECT e.hid, h.sex, e.fin, e.sp, r.restr, r.purse, r.age, r.size, e.earn FROM entries e '
             'JOIN races r ON r.racenum = e.racenum JOIN horses h ON h.hid = e.hid WHERE e.racenum >= ? AND e.racenum < ?')
        for hid, sex, fin, sp, restr, purse, age, size, earn in db.execute(q, (w0, w1 + 1)):
            h = H.get(hid)
            if h is None:
                h = H[hid] = [sex, 0, 0, 0, 0, [], [], [], False, 0.0]   # sex, starts, wins, itm, g1w, speeds, pts, open pts, gate, earned
            f = fin or 0
            h[1] += 1
            h[9] += earn or 0
            if f == 1:
                h[2] += 1
                if restr in ('GI', 'G1'):
                    h[4] += 1
            if 1 <= f <= 3:
                h[3] += 1
            if sp:
                h[5].append(sp)
            p = race_points(restr, purse, f, size)
            if p:
                h[6].append(p)
                h[7].append(open_points(p, age, sex, f))
            if sex == 'F' and (age or '').startswith('O-') and ((restr in ('GI', 'G1') and f == 1) or ((purse or 0) >= 1000000 and 1 <= f <= 2)):
                h[8] = True
        rows, stats, order = {}, {}, {k: [] for k in DIV_KEYS}
        for hid, (sex, st, w, itm, g1, sps, pts, ops, gate, earn) in H.items():
            dv = division(crop_age(hid, year), sex)
            if dv is None or st < MIN_STARTS or not sps:
                continue
            sp3 = round(sum(sorted(sps, reverse=True)[:3]) / min(3, len(sps)), 1)
            stats[hid] = (sum(sorted(pts, reverse=True)[:BEST]), sum(sorted(ops, reverse=True)[:BEST]), earn, sp3, consistency(st, w, itm))
            rows[hid] = [dv, 0.0, st, w, itm, g1, sp3, gate, sex, round(earn)]
            order[dv].append(hid)
        H = None
        for dv in ('2', '2f', '3', '3f', '4', '4f'):
            ref = pool(stats, order[dv])
            for hid in order[dv]:
                rows[hid][1] = rate(stats[hid], ref)
        rows = {h: tuple(r) for h, r in rows.items()}
        key = lambda hid: (-rows[hid][1], -rows[hid][6], hid)
        for dv in ('2', '2f', '3', '3f', '4', '4f'):
            order[dv].sort(key=key)
            self._h2h(order[dv], lambda h: rows[h][1], w0, w1)
        # a filly or mare who beat males at the top is also rated against the males of her age, on the open record;
        # within 90% of the best male's rating, she is ranked in the open title too
        vs, cross = {}, set()
        for g in ('2', '3', '4'):
            males = list(order[g])
            if not males:
                continue
            ref = pool(stats, males)
            best = rows[males[0]][1]
            for hid in order[g + 'f']:
                if rows[hid][7]:
                    vs[hid] = rate(stats[hid], ref, opened=True)
                    if vs[hid] >= GATE * best:
                        cross.add(hid)
                        order[g].append(hid)
            if any(h in cross for h in order[g]):
                sc = lambda h: vs[h] if h in cross else rows[h][1]
                order[g].sort(key=lambda h: (-sc(h), -rows[h][6], h))
        # Horse of the Year: the top 3 of each open title and any filly or mare who crossed over, rated together on the open record
        everyone = [h for g in ('2', '3', '4') for h in order[g]]
        ref = pool(stats, everyone, opened=True)
        noms = []
        for g in ('2', '3', '4'):
            noms += order[g][:3] + [h for h in order[g][3:] if h in cross]
        opn = {h: rate(stats[h], ref, opened=True) for h in dict.fromkeys(noms)}
        order['hoty'] = sorted(opn, key=lambda h: (-opn[h], -rows[h][6], h))
        self._h2h(order['hoty'], lambda h: opn[h], w0, w1)
        through = week_to_date(min(w1, self.data_version()[1] or w1), self.aw, self.ad)
        return Season(year, w0, w1, through, rows, order, vs, opn, cross)

    def _h2h(self, lst, score, w0, w1):
        """Equal ratings near the top: whoever finished ahead when they met goes first."""
        db = self.db()
        for i in range(min(len(lst), 100) - 1):
            a, b = lst[i], lst[i + 1]
            if score(a) != score(b):
                continue
            r = db.execute('SELECT SUM(x.fin < y.fin AND x.fin > 0), SUM(y.fin < x.fin AND y.fin > 0) FROM entries x JOIN entries y '
                           'ON y.racenum = x.racenum AND y.hid = ? WHERE x.hid = ? AND x.racenum >= ? AND x.racenum < ?',
                           (b, a, w0, w1 + 1)).fetchone()
            if (r[1] or 0) > (r[0] or 0):
                lst[i], lst[i + 1] = b, a

    # ---- reading
    def _names(self, hids):
        if not hids:
            return {}
        db = self.db()
        out = {}
        for i in range(0, len(hids), 500):
            part = hids[i:i + 500]
            out.update(db.execute('SELECT hid, hname FROM horses WHERE hid IN (%s)' % ','.join('?' * len(part)), part).fetchall())
        return out

    def _trainer(self, hid, w1):
        r = self.db().execute('SELECT o.oname FROM entries e JOIN owners o ON o.id = e.owner_id WHERE e.hid = ? AND e.racenum < ? '
                              'ORDER BY e.racenum DESC LIMIT 1', (hid, w1 + 1)).fetchone()
        return r[0] if r else ''

    def races(self, hid, s, n=6):
        """A horse's biggest results of the season, for the pages: class, purse, finish, field. No points."""
        out = []
        for rn, wk, fin, sp, restr, purse, size, dist, surf in self.db().execute(
                'SELECT e.racenum, e.week, e.fin, e.sp, r.restr, r.purse, r.size, r.dist, r.surf FROM entries e '
                'JOIN races r ON r.racenum = e.racenum WHERE e.hid = ? AND e.racenum >= ? AND e.racenum < ?',
                (hid, s.first_week, s.last_week + 1)):
            p = race_points(restr, purse, fin, size)
            if p:
                out.append((p, dict(racenum=rn, date=week_to_date(wk, self.aw, self.ad).isoformat(), fin=fin, sp=round(sp, 2) if sp else None,
                                    cls={'GI': 'G1'}.get(restr, restr), purse=purse, size=size, dist=dist, surf=surf)))
        out.sort(key=lambda x: (-x[0], x[1]['date']))
        return [r for _, r in out[:n]]

    def _row(self, s, hid, rank, names, dv, races=False):
        r = s.rows[hid]
        age = crop_age(hid, s.year)
        out = dict(rank=rank, hid=hid, name=names.get(hid, ''), age=age, sex_word=sex_word(r[8], age), div=r[0],
                   score=s.score(dv, hid), starts=r[2], wins=r[3], itm=r[4], g1w=r[5], sp3=r[6], earned=r[9],
                   cross=hid in s.cross, trainer=self._trainer(hid, s.last_week))
        if races:
            out['races'] = self.races(hid, s)
        return out

    def summary(self, year):
        """The Champions page: Horse of the Year with the ballot, the top 5 of each title, Beat the boys."""
        s = self.season(year)
        if s is None:
            return self._pending(year)
        if s.summary is None:
            s.summary = self._summary(s, year)
        return s.summary

    def _summary(self, s, year):
        want = set()
        for dv in DIV_KEYS:
            want.update(s.order[dv][:5])
        bb = self._beat_the_boys(s)
        want.update(x['hid'] for x in bb)
        want.update(x['best_hid'] for x in bb)
        most = max((h for h in s.rows if s.rows[h][5]), key=lambda h: (s.rows[h][5], s.rows[h][1]), default=None)
        if most:
            want.add(most)
        names = self._names(sorted(want))
        divs = []
        for k, t, sub in DIVS:
            rows = [self._row(s, hid, i + 1, names, k, races=(k == 'hoty' and i == 0)) for i, hid in enumerate(s.order[k][:5])]
            divs.append(dict(key=k, title=t, sub=sub, count=len(s.order[k]), rows=rows))
        for b in bb:
            b['name'], b['best_name'] = names.get(b['hid'], ''), names.get(b['best_hid'], '')
        return dict(ready=True, year=year, years=self.years(), current=self.current_year(), first_date=datetime.date(year, 1, 1).isoformat(),
                    through=s.through.isoformat(), horses=len(s.rows), divisions=divs, beat_the_boys=bb,
                    most_g1=(dict(hid=most, name=names.get(most, ''), g1w=s.rows[most][5]) if most else None))

    def _beat_the_boys(self, s, n=6):
        out = []
        for g in ('2', '3', '4'):
            males = [x for x in s.order[g] if x not in s.cross]
            if not males:
                continue
            best, bs = males[0], s.rows[males[0]][1]
            need = GATE * bs
            for hid in s.order[g + 'f']:
                if hid in s.vs:
                    v = s.vs[hid]
                    out.append(dict(hid=hid, age=crop_age(hid, s.year), div=g + 'f', score=round(v, 1), need=round(need, 1), pct=min(100, round(100 * v / need)) if need else 0,
                                    best_hid=best, best_score=round(bs, 1), crossed=hid in s.cross, qual=self._qual(hid, s)))
        out.sort(key=lambda x: (-x['pct'], -x['score'], x['hid']))
        return out[:n]

    def _qual(self, hid, s):
        """The race against males that let a filly or mare try for the open title: the richest one."""
        r = self.db().execute(
            "SELECT r.restr, r.purse, e.fin, e.week, e.racenum FROM entries e JOIN races r ON r.racenum = e.racenum WHERE e.hid = ? AND e.racenum >= ? "
            "AND e.racenum < ? AND r.age LIKE 'O-%' AND ((r.restr IN ('GI', 'G1') AND e.fin = 1) OR (r.purse >= 1000000 AND e.fin BETWEEN 1 AND 2)) "
            "ORDER BY r.purse DESC, e.fin LIMIT 1", (hid, s.first_week, s.last_week + 1)).fetchone()
        if not r:
            return None
        return dict(cls={'GI': 'G1'}.get(r[0], r[0]), purse=r[1], fin=r[2], date=week_to_date(r[3], self.aw, self.ad).isoformat(), racenum=r[4])

    def division_page(self, year, dv, page=0, per=10, q=''):
        """Full results for one title: `per` rows (10, 20 or 100) from `page`, with each horse's biggest results."""
        if dv not in DIV_KEYS:
            raise ValueError('no such title')
        s = self.season(year)
        if s is None:
            return self._pending(year)
        lst = s.order[dv]
        per = per if per in (10, 20, 100) else 10
        if q:
            ql = q.lower().strip()[:40]
            names = self._names(lst) if len(lst) <= 60000 else {}
            idx = [i for i, hid in enumerate(lst) if ql in (names.get(hid) or '').lower()][:per * 5]
            hids = [(i, lst[i]) for i in idx][page * per:(page + 1) * per]
            total = len(idx)
        else:
            page = max(0, min(int(page), max(0, (len(lst) - 1) // per)))
            hids = [(i, lst[i]) for i in range(page * per, min(len(lst), (page + 1) * per))]
            total = len(lst)
        names = self._names([h for _, h in hids])
        rows = [self._row(s, hid, i + 1, names, dv, races=True) for i, hid in hids]
        t = dict(key=dv, title=TITLES[dv], sub=DIVS[DIV_KEYS.index(dv)][2])
        return dict(ready=True, year=year, years=self.years(), current=self.current_year(), through=s.through.isoformat(),
                    first_date=datetime.date(year, 1, 1).isoformat(), division=t, titles=[dict(key=k, title=tt) for k, tt, _ in DIVS],
                    total=total, page=page, per=per, q=q, rows=rows)

    def horse_years(self, hid):
        """Starts in each calendar year, newest first: the horse page's year tabs."""
        n = {}
        for (wk,) in self.db().execute('SELECT week FROM entries WHERE hid = ?', (hid,)):
            y = week_to_date(wk, self.aw, self.ad).year
            n[y] = n.get(y, 0) + 1
        return [dict(year=y, starts=n[y]) for y in sorted(n, reverse=True)]

    def horse(self, hid, year):
        """One horse's championship line for a year: rating, place in its title and for Horse of the Year, its biggest results."""
        yrs = self.horse_years(hid)
        base = dict(ready=True, year=year, years=yrs, current=self.current_year())
        if not any(y['year'] == year for y in yrs):
            return dict(base, found=False)
        s = self.season(year)
        if s is None:
            return dict(self._pending(year), years=yrs)
        r = s.rows.get(hid)
        if r is None:
            st = next(y['starts'] for y in yrs if y['year'] == year)
            return dict(base, found=False, starts=st, min_starts=MIN_STARTS)
        dv = r[0]
        out = dict(base, found=True, through=s.through.isoformat(), div=dv, title=TITLES[dv], score=round(r[1], 1),
                   place=s.place(dv, hid) + 1, of=len(s.order[dv]), races=self.races(hid, s))
        if hid in s.cross:
            out['open_place'] = s.place(dv[0], hid) + 1
            out['open_title'] = TITLES[dv[0]]
        hp = s.place('hoty', hid)
        if hp is not None:
            out['hoty_place'] = hp + 1
        return out

    def _pending(self, year):
        if year in self.failed:
            return dict(ready=False, error='The %d champions could not be worked out.' % year)
        return dict(ready=False, year=year, years=self.years(), note='Working out the %d champions. This takes a few seconds.' % year)


def sex_word(sex, age):
    """colt, gelding, horse, filly or mare."""
    if sex == 'G':
        return 'gelding'
    old = age is not None and age >= 4
    if sex == 'F':
        return 'mare' if old else 'filly'
    return 'horse' if old else 'colt'
