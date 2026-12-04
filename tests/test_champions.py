"""Horse of the Year and the division champions (sdmmodern/champions.py) and their pages and routes.
Run from the program folder:  python -m pytest -q tests/test_champions.py"""
import datetime, http.client, json, os, re, shutil, sys, tempfile, threading, unittest
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from sdmmodern import champions as CH
from sdmmodern.store import Store, date_to_week
SDC = os.path.join(ROOT, 'sdmmodern', 'static', 'sdc')

# horse ids: the first two digits are the crop. In 2026, 27xxxxxxx is 2, 26xxxxxxx is 3, 25xxxxxxx is 4.
COLT2, FILLY2 = 270000001, 270000002
ACE, BOB, CAL = 250000001, 250000002, 250000003           # 4yo males
MARE, QUEEN = 250000004, 250000005                         # 4yo females
GELD3 = 260000001                                          # 3yo gelding
OLD = 1234567                                              # short id: age unknown, left out


def make_db(folder):
    st = Store(os.path.join(folder, 'sdm.db'))
    db = st.db
    for hid, name, sex in ((COLT2, 'COLT TWO', 'M'), (FILLY2, 'FILLY TWO', 'F'), (ACE, 'ACE', 'M'), (BOB, 'BOB', 'M'), (CAL, 'CAL', 'M'),
                           (MARE, 'MARE <B>', 'F'), (QUEEN, 'QUEEN', 'F'), (GELD3, 'GELD THREE', 'G'), (OLD, 'OLD', 'M')):
        db.execute('INSERT INTO horses(hid,hname,sex) VALUES(?,?,?)', (hid, name, sex))
    db.execute("INSERT INTO owners(id,oname,o15,o12,o10) VALUES(1,'trainer1','','','')")
    n = [0]

    def race(day, restr, purse, age, runners, size=10):
        """runners: [(hid, finish, speed)]"""
        w = date_to_week(datetime.date.fromisoformat(day), *st.anchor())
        n[0] += 1
        rn = w + n[0] / 10000.0
        db.execute('INSERT INTO races(racenum,week,surf,restr,dist,size,purse,age) VALUES(?,?,?,?,?,?,?,?)', (rn, w, 'D', restr, 8.0, size, purse, age))
        for hid, fin, sp in runners:
            db.execute('INSERT INTO entries(racenum,week,hid,owner_id,fin,sp) VALUES(?,?,?,?,?,?)', (rn, w, hid, 1, fin, sp))
        return rn

    # ACE: ten G1 wins against males: only the best 8 count
    for i in range(10):
        race('2026-03-%02d' % (i + 1), 'GI', 500000, 'O-3+', [(ACE, 1, 110 + i)])
    # BOB and CAL: the same record, so the same score; BOB beat CAL when they met
    race('2026-04-01', 'G2', 200000, 'O-3+', [(BOB, 1, 99), (CAL, 2, 99)])
    race('2026-04-08', 'G2', 200000, 'O-3+', [(CAL, 1, 99), (BOB, 3, 99)])
    race('2026-04-15', 'G2', 200000, 'O-3+', [(CAL, 3, 99), (BOB, 2, 99)])
    race('2026-04-22', 'G2', 200000, 'O-3+', [(BOB, 1, 99)])
    race('2026-04-23', 'G2', 200000, 'O-3+', [(CAL, 1, 99)])
    # MARE: wins a $3M G1 against males many times: she crosses over into the open title
    for i in range(8):
        race('2026-05-%02d' % (i + 1), 'GI', 3000000, 'O-3+', [(MARE, 1, 115)])
    # QUEEN: wins fillies-only G1s only: no gate
    for i in range(8):
        race('2026-06-%02d' % (i + 1), 'GI', 500000, 'F-3+', [(QUEEN, 1, 112)])
    # two-year-olds and a three-year-old gelding
    race('2026-07-01', 'G3', 100000, 'O-2', [(COLT2, 1, 90), (FILLY2, 2, 89)])
    race('2026-07-02', 'MS', 30000, 'F-2', [(FILLY2, 1, 85)])
    race('2026-07-05', 'Alw', 30000, 'O-2', [(COLT2, 2, 88), (FILLY2, 3, 86)])
    race('2026-07-06', 'Alw', 30000, 'O-2', [(COLT2, 1, 91)])
    for d in ('2026-07-03', '2026-07-10', '2026-07-17'):
        race(d, 'Alw', 40000, 'O-3', [(GELD3, 1, 95)], size=4)
    race('2026-07-04', 'Alw', 40000, 'O-3+', [(OLD, 1, 95)])
    # last year: counts for 2025 only
    race('2025-06-01', 'GI', 6000000, 'O-3', [(CAL, 1, 120)])
    race('2025-06-15', 'G2', 300000, 'O-3', [(CAL, 2, 112)])
    race('2025-07-01', 'Alw', 40000, 'O-3', [(CAL, 1, 105)])
    race('2025-01-05', 'Alw', 40000, 'O-3', [(BOB, 2, 90)])
    db.commit()
    return st


class Points(unittest.TestCase):
    def test_race_points(self):
        self.assertAlmostEqual(CH.race_points('GI', 500000, 1, 10), 10)
        self.assertAlmostEqual(CH.race_points('GI', 3000000, 1, 12), 20)         # a Breeders' Bowl win
        self.assertAlmostEqual(CH.race_points('GI', 500000, 2, 10), 6)
        self.assertAlmostEqual(CH.race_points('GI', 500000, 4, 10), 2)
        self.assertAlmostEqual(CH.race_points('G2', 200000, 2, 10), 3)           # not a top race: 2nd is half
        self.assertEqual(CH.race_points('G2', 200000, 4, 10), 0)
        self.assertAlmostEqual(CH.race_points('Alw', 40000, 1, 4), 0.82)        # a 4-horse field is worth 82%
        self.assertAlmostEqual(CH.race_points('C25', 25000, 1, 10), 0.5)
        self.assertAlmostEqual(CH.race_points('MS', 25000, 1, 10), 0.5)
        self.assertEqual(CH.race_points('GI', 500000, 0, 10), 0)                 # no finish

    def test_open_points(self):
        self.assertAlmostEqual(CH.open_points(10, 'F-3+', 'F', 1), 7.5)
        self.assertAlmostEqual(CH.open_points(10, 'O-2', 'M', 1), 9)
        self.assertAlmostEqual(CH.open_points(10, 'O-3+', 'M', 1), 10)
        self.assertAlmostEqual(CH.open_points(10, 'O-3+', 'F', 2), 12.5)        # a filly top 3 against males
        self.assertAlmostEqual(CH.open_points(10, 'O-3', 'F', 4), 9)

    def test_consistency_and_age(self):
        self.assertEqual(CH.consistency(2, 2, 2), 0)
        self.assertAlmostEqual(CH.consistency(10, 4, 7), 0.83)
        self.assertAlmostEqual(CH.consistency(10, 2, 0), 0.24)
        self.assertAlmostEqual(CH.consistency(10, 10, 10), 1)
        self.assertEqual(CH.crop_age(250026543, 2026), 4)
        self.assertEqual(CH.crop_age(2700000001, 2026), None if len('2700000001') < 9 else 2026 - 1997 - 27)
        self.assertIsNone(CH.crop_age(1234567, 2026))
        self.assertEqual(CH.division(2, 'G'), '2')
        self.assertEqual(CH.division(5, 'F'), '4f')
        self.assertIsNone(CH.division(None, 'M'))
        self.assertEqual([CH.sex_word(s, a) for s, a in (('G', 3), ('M', 3), ('M', 4), ('F', 2), ('F', 6))], ['gelding', 'colt', 'horse', 'filly', 'mare'])


class Season(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.st = make_db(cls.tmp)
        cls.C = CH.Champions(cls.st.path, cls.st.anchor())
        cls.s = cls.C.season(2026, wait=True)

    @classmethod
    def tearDownClass(cls):
        cls.st.db.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_years(self):
        self.assertEqual(self.C.years(), [2026, 2025])
        C = CH.Champions(self.st.path, self.st.anchor())
        C.data_version = lambda: (date_to_week(datetime.date(2017, 6, 26), *self.st.anchor()), date_to_week(datetime.date(2019, 3, 1), *self.st.anchor()), 0)
        self.assertEqual(C.years(), [2019, 2018])                    # a year the data starts halfway through is left out

    def test_ratings(self):
        d = self.s.rows[ACE]
        self.assertEqual((d[0], d[2]), ('4', 10))        # division, starts
        self.assertTrue(0 <= d[1] <= 100)
        self.assertGreater(d[1], self.s.rows[BOB][1])   # ten G1 wins beat two G2 wins
        self.assertEqual(self.s.order['4'][0], ACE)
        self.assertEqual(len(self.C.races(ACE, self.s)), 6)        # the biggest results shown: 6
        self.assertTrue(all(0 <= r[1] <= 100 for r in self.s.rows.values()))

    def test_rating_tops_out_at_100(self):
        ref = (10.0, 4e6, 110.0, 100.0)                  # best record, earnings and speeds in the pool, and the middle speed
        self.assertEqual(CH.rate((10.0, 10.0, 4e6, 110.0, 1.0), ref), 100)
        self.assertEqual(CH.rate((40.0, 40.0, 9e6, 125.0, 1.0), ref), 100)     # past the pool's best: still 100
        self.assertEqual(CH.rate((0.0, 0.0, 0.0, 90.0, 0.0), ref), 0)          # slower than the middle: 0 for speed

    def test_head_to_head_breaks_a_tie(self):
        self.assertAlmostEqual(self.s.rows[BOB][1], self.s.rows[CAL][1])
        o = self.s.order['4']
        self.assertLess(o.index(BOB), o.index(CAL))     # BOB finished ahead 2 times of 3

    def test_crossover_needs_both_parts(self):
        self.assertEqual(self.s.rows[MARE][0], '4f')
        self.assertTrue(self.s.rows[MARE][7] and MARE in self.s.cross)
        self.assertIn(MARE, self.s.order['4'])          # also ranked in the open title
        self.assertIn(MARE, self.s.order['4f'])
        self.assertFalse(self.s.rows[QUEEN][7])         # fillies-only wins: no gate
        self.assertNotIn(QUEEN, self.s.order['4'])
        self.assertIn(MARE, self.s.order['hoty'])
        self.assertEqual(self.s.order['hoty'][0], MARE)  # 8 $3M wins against males, +25% each

    def test_divisions_by_age_and_sex(self):
        self.assertEqual(self.s.rows[COLT2][0], '2')
        self.assertEqual(self.s.rows[FILLY2][0], '2f')
        self.assertEqual(self.s.rows[GELD3][0], '3')
        self.assertNotIn(OLD, self.s.rows)              # age unknown
        self.assertEqual(self.s.rows[CAL][2], 4)         # the 2025 races are not in 2026

    def test_last_year_separately(self):
        s25 = self.C.season(2025, wait=True)
        self.assertEqual(sorted(s25.rows), [CAL])         # BOB ran once in 2025: fewer than 3 starts, not rated
        self.assertEqual(s25.rows[CAL][0], '3')          # a 3-year-old in 2025

    def test_summary(self):
        sm = self.C.summary(2026)
        self.assertTrue(sm['ready'])
        keys = [d['key'] for d in sm['divisions']]
        self.assertEqual(keys, list(CH.DIV_KEYS))
        hoty = sm['divisions'][0]
        self.assertEqual(hoty['rows'][0]['hid'], MARE)
        self.assertEqual(hoty['rows'][0]['name'], 'MARE <B>')             # raw: the page escapes it
        self.assertTrue(hoty['rows'][0]['races'])
        self.assertTrue(hoty['rows'][0]['races'])
        bb = sm['beat_the_boys']
        self.assertEqual([b['hid'] for b in bb], [MARE])
        self.assertTrue(bb[0]['crossed'])
        self.assertEqual(bb[0]['qual']['purse'], 3000000)
        self.assertEqual(sm['most_g1']['hid'], ACE)

    def test_answers_carry_no_method(self):
        blob = json.dumps([self.C.summary(2026), self.C.division_page(2026, '4', 0, 20), self.C.horse(MARE, 2026)])
        for word in ('"pts"', '"open"', '"how"', '"weights"', '"parts"', '"cons"', '"rec"', '"spd"', '"best":'):
            self.assertNotIn(word, blob)

    def test_division_page(self):
        p = self.C.division_page(2026, '4', 0, 10)
        self.assertEqual(p['total'], len(self.s.order['4']))
        self.assertEqual(p['rows'][0]['rank'], 1)
        self.assertEqual(self.C.division_page(2026, '4', 0, 5000)['per'], 10)          # only 10, 20 or 100
        self.assertEqual(self.C.division_page(2026, '4', 99, 10)['page'], 0)           # past the end: the last page
        f = self.C.division_page(2026, '4', 0, 10, 'bob')
        self.assertEqual([r['hid'] for r in f['rows']], [BOB])
        self.assertEqual(self.C.division_page(2026, '4', 0, 10, "x' OR 1=1 --")['total'], 0)
        with self.assertRaises(ValueError):
            self.C.division_page(2026, '../x')

    def test_horse(self):
        h = self.C.horse(ACE, 2026)
        self.assertTrue(h['found'])
        self.assertEqual((h['div'], h['place']), ('4', self.s.order['4'].index(ACE) + 1))
        self.assertEqual(h['years'], [dict(year=2026, starts=10)])
        self.C.season(2025, wait=True)
        c = self.C.horse(CAL, 2025)
        self.assertEqual(c['place'], 1)
        self.assertEqual([y['year'] for y in c['years']], [2026, 2025])
        self.assertFalse(self.C.horse(ACE, 2025)['found'])
        self.assertFalse(self.C.horse(999999999, 2026)['found'])
        o = self.C.horse(OLD, 2026)
        self.assertEqual((o['found'], o['starts']), (False, 1))

    def test_rebuilt_when_the_data_changes(self):
        C = CH.Champions(self.st.path, self.st.anchor())
        C.season(2026, wait=True)
        self.assertIn(2026, C.seasons)
        C.ver = ('older',)
        self.assertIsNone(C.season(2026))               # a new build starts; the kept one is dropped
        C.building[2026].join()
        self.assertIn(2026, C.seasons)

    def test_read_only(self):
        with self.assertRaises(Exception):
            self.C.db().execute('DELETE FROM races')


class Routes(unittest.TestCase):
    """The pages and the read-only answers on the hosted copy, with odd inputs."""
    @classmethod
    def setUpClass(cls):
        from hosted import run_hosted as RH
        from sdmmodern import server as SV
        cls.tmp = tempfile.mkdtemp()
        cls.st = make_db(cls.tmp)
        app = SV.App(cls.st)
        app.registry = None
        SV.champions(app).season(2026, wait=True)
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), RH.build_handler(app, 'test', RH.Limiter(), RH.AnswerCache()))
        cls.srv.daemon_threads = True
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def get(self, path):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        c.putrequest('GET', path, skip_accept_encoding=True)
        c.endheaders()
        r = c.getresponse()
        b = r.read()
        c.close()
        return r.status, dict((k.lower(), v) for k, v in r.getheaders()), b

    def test_pages(self):
        for path in ('/lists/champions', '/lists/champions?year=2025', '/lists/champions/full?div=4&per=20'):
            st, h, b = self.get(path)
            self.assertEqual(st, 200, path)
            self.assertTrue(h['content-type'].startswith('text/html'))
            self.assertIn(b'/api/champions', b)
        for path in ('/lists/champions/x', '/lists/champions/full/x', '/champions.html', '/sdc/champions.html'):
            self.assertEqual(self.get(path)[0], 404, path)

    def test_answers(self):
        st, h, b = self.get('/api/champions')
        d = json.loads(b)
        self.assertEqual((st, d['year'], d['ready']), (200, 2026, True))
        d = json.loads(self.get('/api/champions/full?div=4f&per=20')[2])
        self.assertEqual((d['division']['key'], d['per']), ('4f', 20))
        d = json.loads(self.get('/api/champions/horse?id=%d' % ACE)[2])
        self.assertTrue(d['found'])

    def test_odd_inputs(self):
        for path in ('/api/champions?year=abc', '/api/champions?year=1999', '/api/champions/full?div=..%2F..&page=-4&per=99999&q=' + 'x' * 500,
                     '/api/champions/full?div=4&q=%3Cscript%3E', '/api/champions/horse?id=abc', '/api/champions/horse?id=99999999999999999999'):
            st, h, b = self.get(path)
            self.assertEqual(st, 200, path)
            d = json.loads(b)
            self.assertNotIn('Traceback', b.decode())
            self.assertNotIn(self.tmp, b.decode())
        d = json.loads(self.get('/api/champions/full?div=..%2F..&per=99999')[2])
        self.assertEqual((d['division']['key'], d['per']), ('hoty', 10))
        self.assertEqual(self.get('/api/champions/nope')[0], 404)


class PageFiles(unittest.TestCase):
    def test_nothing_from_other_sites(self):
        for name in ('champions.html', 'home.html', 'horse.html'):
            text = open(os.path.join(SDC, name), encoding='utf-8').read()
            self.assertIsNone(re.search(r'(src|href)\s*=\s*["\']?(https?:)?//', text), name)
            self.assertNotIn('ehorseracing', text.lower(), name)

    def test_names_are_escaped(self):
        js = open(os.path.join(SDC, 'champions.html'), encoding='utf-8').read()
        # every horse name, trainer and title from the answer goes through esc() or a link helper that escapes
        for m in re.finditer(r"\b(?:r|w|b|lead|d|t|x)\.(name|trainer|title|sub|best_name)\b", js):
            line = js[js.rfind('\n', 0, m.start()) + 1: js.find('\n', m.end())]
            ok = re.search(r"(esc|S\.tc|S\.horseLink|S\.trainerLink|S\.lk)\([^)]*" + re.escape(m.group(0)), line) or 'S.enter' in line or "!== " in line
            self.assertTrue(ok, line.strip()[:160])


if __name__ == '__main__':
    unittest.main()
