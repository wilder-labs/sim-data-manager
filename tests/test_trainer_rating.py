"""Tests for the trainer rating (sdmmodern/trainer_rating.py). Run: python -m unittest tests.test_trainer_rating"""
import datetime, unittest
from sdmmodern import trainer_rating as TR, residency as R
from tests.test_residency_portal import FakeStore, csv_bytes, wk
import tempfile


ROWS = [['Member', 'Master stable', 'Stable', 'Joined', 'Left'],
        ['Small', 'Small', 'Small', '', ''], ['Big', 'Big', 'Big', '', ''], ['New', 'New', 'New', '2026-10-08', '']]


class TrainerRating(unittest.TestCase):
    def setUp(self):
        self.st = FakeStore(tempfile.mkdtemp())
        db = self.st.db
        for i, n in enumerate(['Small', 'Big', 'New'], 1):
            db.execute('INSERT INTO owners(id,oname,o15,o12,o10) VALUES(?,?,?,?,?)', (i, n.upper(), n, n, n))
        self.roster = R.build('r.csv', csv_bytes(ROWS), code='tst')
        self.rn, self.eid = 1000, 0

    def race(self, day, size, finishes, restr='Alw', earn=1000):
        """finishes: list of (owner id, finish). Fills the rest of the field with an outside owner."""
        self.rn += 1
        w = wk(day)
        self.st.db.execute('INSERT INTO races(racenum,week,restr,size) VALUES(?,?,?,?)', (self.rn, w, restr, size))
        for oid, fin in finishes:
            self.eid += 1
            self.st.db.execute('INSERT INTO entries(id,racenum,week,owner_id,fin,earn) VALUES(?,?,?,?,?,?)', (self.eid, self.rn, w, oid, fin, earn if fin == 1 else 0))

    def test_field_size_counts(self):
        # same record (5 wins from 20) but Small runs in 4-horse fields and Big in 12-horse fields
        for i in range(20):
            self.race('2026-10-05', 4, [(1, 1 if i < 5 else 3)])
            self.race('2026-10-05', 12, [(2, 1 if i < 5 else 3)])
        b = TR.board(self.st, self.roster, '2026-10-05', '2026-10-11')
        by = {r['name']: r for r in b['rows']}
        self.assertEqual(by['Small']['wins'], by['Big']['wins'])
        self.assertAlmostEqual(by['Small']['exp_wins'], 5.0)
        self.assertAlmostEqual(by['Big']['exp_wins'], 20 / 12.0, places=2)
        self.assertGreater(by['Big']['rating'], by['Small']['rating'])
        self.assertEqual(by['Big']['rank'], 1)

    def test_small_fields_left_out_of_top5_and_top3(self):
        # Small: 10 starts in 4-horse fields (top 5 is certain) plus 10 in 8-horse fields finishing 4th
        for i in range(10):
            self.race('2026-10-05', 4, [(1, 4)])
            self.race('2026-10-05', 8, [(1, 4)])
            self.race('2026-10-05', 3, [(2, 3)])             # Big: 3-horse fields, top 3 is certain
            self.race('2026-10-05', 8, [(2, 6)])
        by = {r['name']: r for r in TR.board(self.st, self.roster, '2026-10-05', '2026-10-11')['rows']}
        s, b = by['Small'], by['Big']
        self.assertEqual((s['top5'], s['top5_starts']), (10, 10))   # only the 8-horse starts count
        self.assertAlmostEqual(s['exp_top5'], 10 * 5 / 8.0)
        self.assertEqual(s['itm_starts'], 20)
        self.assertEqual(b['itm_starts'], 10)                        # 3-horse starts left out of top 3
        self.assertEqual(b['itm_pct'], 0.0)

    def test_start_mark_and_join_date(self):
        for i in range(5):
            self.race('2026-10-06', 8, [(1, 1)])           # Small: 5 starts, under the 10-a-week mark
        for i in range(12):
            self.race('2026-10-06', 8, [(3, 2)])           # New: raced before joining, so nothing counts
            self.race('2026-10-09', 8, [(3, 2)])           # ... and after joining, 12 starts count
        b = TR.board(self.st, self.roster, '2026-10-05', '2026-10-11')
        by = {r['name']: r for r in b['rows']}
        self.assertIsNone(by['Small']['rating'])
        self.assertIsNone(by['Small']['rank'])
        self.assertEqual(by['New']['starts'], 12)
        self.assertEqual(by['New']['rank'], 1)

    def test_stakes_points(self):
        for i in range(12):
            self.race('2026-10-05', 8, [(2, 1)], restr='G1' if i == 0 else 'Stk' if i == 1 else 'Alw')
        r = next(x for x in TR.board(self.st, self.roster, '2026-10-05', '2026-10-11')['rows'] if x['name'] == 'Big')
        self.assertEqual((r['g1'], r['stk'], r['stakes_points']), (1, 1, 6))

    def test_site_tab_renders(self):
        for i in range(12):
            self.race('2026-10-05', 8, [(2, 1 if i % 3 == 0 else 4)])
        title, sub, body = TR.site_inner(TR.board(self.st, self.roster, '2026-10-05', '2026-10-11'))
        self.assertEqual(title, 'Trainer of the Week')
        self.assertIn('BIG', body.upper())
        self.assertIn('How the rating works', body)


if __name__ == '__main__':
    unittest.main()


class GameRating(unittest.TestCase):
    """The Trainer Rating for every trainer in the game (Trainer Rankings list)."""

    def tally(self, n, w, field=10, earn=6000, sp=0):
        return dict(starts=n, w=w, i3=min(n, w * 3), t5=min(n, w * 4), xw=n / field, xi=3.0 * n / field, x5=5.0 * n / field, earn=earn * n, sp=sp)

    def test_weights_add_to_100_and_no_size_credit(self):
        self.assertEqual(sum(TR.GAME_WEIGHTS.values()), 100)
        r, parts = TR.score(self.tally(200, 40), 40, TR.GAME)
        self.assertNotIn('vol', parts)
        big, _ = TR.score(self.tally(2000, 400), 40, TR.GAME)      # ten times the barn, same rates
        self.assertAlmostEqual(r, big, delta=3)                   # running more horses doesn't buy rating

    def test_start_mark_is_two_a_week(self):
        self.assertEqual(TR.score(self.tally(79, 10), 40, TR.GAME), (None, None))
        self.assertIsNotNone(TR.score(self.tally(80, 10), 40, TR.GAME)[0])

    def test_better_trainer_rates_higher_and_top_is_not_capped_flat(self):
        avg = TR.score(self.tally(200, 20), 40, TR.GAME)[0]
        good = TR.score(self.tally(200, 50), 40, TR.GAME)[0]
        great = TR.score(self.tally(200, 70, earn=20000, sp=0.04 * 200), 40, TR.GAME)[0]
        self.assertTrue(avg < good < great <= 100)

    def test_residency_rating_is_unchanged(self):
        a = self.tally(400, 60)
        self.assertEqual(TR.score(a, 4), TR.score(a, 4, TR.RESIDENCY))
