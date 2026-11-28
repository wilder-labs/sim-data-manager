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
