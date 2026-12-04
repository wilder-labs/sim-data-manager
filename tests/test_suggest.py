"""Search as you type: horses and trainers from the race data, A to Z, prefix first, then word starts.
Run from the program folder:  python -m pytest -q tests/test_suggest.py"""
import os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from sdmmodern import store as ST, search as S
from hosted import run_hosted as RH


class Suggest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.s = ST.Store(os.path.join(cls.tmp, 'sdm.db'))
        db = cls.s.db
        horses = [(2100009107, 'ORKAN PIT CREW', 'F'), (2100018286, 'ORKAN PACO BIRD', 'F'), (2100000001, 'BALTIC ORKAN', 'M'),
                  (2100000002, 'ORKAN UNRACED', 'M'), (2100000003, "O'BRIEN'S PIT", 'G')]
        db.executemany('INSERT INTO horses VALUES(?,?,?)', horses)
        db.executemany('INSERT INTO owners(id,oname,o15,o12,o10) VALUES(?,?,?,?,?)',
                       [(1, 'alabasta0', 'alabasta0', 'alabasta0', 'alabasta0'), (2, 'alabasta1', 'alabasta1', 'alabasta1', 'alabasta1'),
                        (3, 'big orkan', 'big orkan', 'big orkan', 'big orkan')])
        rows = []
        for i, (hid, _, _) in enumerate(horses):
            if hid == 2100000002:
                continue                                  # never raced: not in the list
            rows.append((8618.5303 + i / 10000, 8618, hid, 1 + i % 3, 'x', 1, 1, 90.0, 2.0, 0, 0))
        db.executemany('INSERT INTO entries(racenum,week,hid,owner_id,tag,fin,ppos,sp,odds,bps,earn) VALUES(?,?,?,?,?,?,?,?,?,?,?)', rows)
        db.commit()

    def names(self, r):
        return [h['name'] for h in r['horses']]

    def test_prefix_a_to_z_then_word_starts(self):
        r = S.suggest(self.s, 'orkan')
        self.assertEqual(self.names(r), ['ORKAN PACO BIRD', 'ORKAN PIT CREW', 'BALTIC ORKAN'])
        self.assertEqual([t['name'] for t in r['trainers']], ['big orkan'])

    def test_word_start_and_case(self):
        self.assertEqual(self.names(S.suggest(self.s, 'PIT c')), ['ORKAN PIT CREW'])
        self.assertIn("O'BRIEN'S PIT", self.names(S.suggest(self.s, "o'brien")))

    def test_each_horse_carries_its_record(self):
        h = S.suggest(self.s, 'orkan pit')['horses'][0]
        self.assertEqual((h['hid'], h['starts'], h['sex']), (2100009107, 1, 'F'))
        self.assertTrue(h['first'] and h['last'])

    def test_kinds(self):
        self.assertEqual(S.suggest(self.s, 'alab', 'horse')['trainers'], [])
        r = S.suggest(self.s, 'alab', 'owner')
        self.assertEqual((r['horses'], [t['name'] for t in r['trainers']]), ([], ['alabasta0', 'alabasta1']))

    def test_too_short_or_wildcard_gives_nothing(self):
        for q in ('', 'o', 'ork*', 'or%', 'or_k'):
            r = S.suggest(self.s, q)
            self.assertEqual((r['horses'], r['trainers']), ([], []), q)

    def test_odd_input_is_only_text(self):
        for q in ("' OR 1=1 --", '"; DROP TABLE horses; --', 'x' * 500):
            S.suggest(self.s, q)
        self.assertEqual(self.s.db.execute('SELECT COUNT(*) FROM horses').fetchone()[0], 5)

    def test_hosted_copy_allows_it(self):
        self.assertIn('/api/suggest', RH.GET_OK)
        self.assertIn('/api/trainer-rating', RH.GET_OK)

    def test_trainer_rating_lookup(self):
        r = S.trainer_rating(self.s, 'alabasta0')                 # one start: not on the list, so no rating
        self.assertFalse(r['found']); self.assertIn('year', r); self.assertIn('rating_min', r)
        self.assertFalse(S.trainer_rating(self.s, "' OR 1=1 --")['found'])



class FormRaces(unittest.TestCase):
    """The racing form's race picker: one day's stakes races, graded first, with the days before and after."""
    @classmethod
    def setUpClass(cls):
        cls.s = ST.Store(os.path.join(tempfile.mkdtemp(), 'sdm.db'))
        db = cls.s.db
        races = [(10350.0101, 10350, 'D', 'Stk', 'F', 8.0, 8, 100000, 0, 'O-3', '-', 1),
                 (10352.0102, 10352, 'T', 'GI', 'F', 10.0, 12, 750000, 0, 'O-3+', '-', 2),
                 (10352.0103, 10352, 'D', 'Stk', 'F', 6.0, 7, 100000, 0, 'F-2', '-', 3),
                 (10352.0104, 10352, 'D', 'Clm', 'F', 6.0, 7, 20000, 20000, 'O-3+', '-', 4),
                 (10355.0101, 10355, 'P', 'G2', 'F', 8.5, 9, 375000, 0, 'O-3', '-', 5)]
        db.executemany('INSERT INTO races VALUES(?,?,?,?,?,?,?,?,?,?,?,?)', races)
        db.execute("INSERT INTO horses VALUES(2100000009,'GRADED WINNER','F')")
        db.execute('INSERT INTO entries(racenum,week,hid,owner_id,tag,fin,ppos,sp,odds,bps,earn) VALUES(10352.0102,10352,2100000009,NULL,"x",1,3,112.5,4.0,0,0)')
        db.commit()

    def test_newest_day_graded_first(self):
        r = S.form_races(self.s)
        self.assertEqual(r['date'], ST.week_to_date(10355, *self.s.anchor()).isoformat())
        self.assertEqual(r['next'], None)
        d = S.form_races(self.s, r['prev'])
        self.assertEqual([x['restr'] for x in d['rows']], ['GI', 'Stk'])      # the claiming race is left out
        self.assertEqual((d['rows'][0]['hname'], d['rows'][0]['track'] is not None), ('GRADED WINNER', True))
        self.assertTrue(d['prev'] and d['next'])

    def test_a_day_without_stakes_falls_back_to_the_one_before(self):
        aw, ad = self.s.anchor()
        r = S.form_races(self.s, ST.week_to_date(10354, aw, ad).isoformat())
        self.assertEqual(r['date'], ST.week_to_date(10352, aw, ad).isoformat())

    def test_bad_dates_are_ignored(self):
        for d in ('', 'not a date', '2026-13-45', "1' OR 1=1"):
            self.assertTrue(S.form_races(self.s, d)['rows'])

    def test_hosted_copy_allows_it(self):
        self.assertIn('/api/form-races', RH.GET_OK)


if __name__ == '__main__':
    unittest.main()
