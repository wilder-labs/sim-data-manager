"""Start-up offer of the weekly shared database: what the app reads from GitHub, when it asks, and what it offers.
No real network: GitHub's answer is a stand-in. Run from the program folder:  python -m unittest tests.test_data_update"""
import http.client, io, json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from http.server import ThreadingHTTPServer
from sdmmodern import server as SV, shared as SD
from sdmmodern.store import Store, week_to_date

# the exact wording release-tools/weekly_release.py writes on the 'data' release
NOTES = ('Shared race database for Sim Data Manager. It is replaced every week.\n\n'
         'Race data through the weekly pack dated %s (pack %s). %s race entries. Built %s.\n\n'
         'You do not need to download this by hand. In the program, use Data > Get the Shared Database.\n')


def release(week=10365, date='2026-12-06', size=511400429, asset=True):
    assets = [dict(name='SDM-database.zip', size=size)] if asset else [dict(name='other.zip', size=5)]
    return dict(tag_name='data', prerelease=True, body=NOTES % (date, week, '11,200,385', '2026-12-08'), assets=assets)


def put_week(store, week):
    store.db.execute('INSERT OR REPLACE INTO weeks(week, races, entries) VALUES(?,?,?)', (week, 10, 100))
    store.db.commit()


class Notes(unittest.TestCase):
    def test_reads_the_weekly_notes(self):
        self.assertEqual(SD.read_data_notes(release()['body']), (10365, '2026-12-06'))

    def test_other_text_gives_nothing(self):
        self.assertEqual(SD.read_data_notes('A database. Built today.'), (None, ''))
        self.assertEqual(SD.read_data_notes(''), (None, ''))
        self.assertEqual(SD.read_data_notes(None), (None, ''))


class Fetch(unittest.TestCase):
    def setUp(self):
        self.real = urllib.request.build_opener
        self.asked = []

    def tearDown(self):
        urllib.request.build_opener = self.real

    def answer(self, payload):
        me = self

        class Op:
            def open(self, req, timeout=None):
                me.asked.append((req.full_url, req.get_header('User-agent'), timeout))
                return io.BytesIO(json.dumps(payload).encode())
        urllib.request.build_opener = lambda *a: Op()

    def test_reads_week_date_and_size(self):
        self.answer(release())
        self.assertEqual(SD.fetch_data_release(), dict(week=10365, date='2026-12-06', size=511400429))
        self.assertEqual(self.asked[0][0], 'https://api.github.com/repos/wilder-labs/sim-data-manager/releases/tags/data')
        self.assertTrue(self.asked[0][1].startswith('SimDataManager/'))

    def test_release_without_the_database_gives_nothing(self):
        self.answer(release(asset=False))
        self.assertIsNone(SD.fetch_data_release())

    def test_notes_without_a_pack_give_nothing(self):
        r = release(); r['body'] = 'Rebuilt.'
        self.answer(r)
        self.assertIsNone(SD.fetch_data_release())

    def test_redirect_to_another_host_is_refused(self):
        h = SD._ApiRedirect()
        req = urllib.request.Request(SD.DATA_API)
        with self.assertRaises(urllib.error.URLError):
            h.redirect_request(req, None, 302, 'Found', {}, 'https://evil.example/x')
        with self.assertRaises(urllib.error.URLError):
            h.redirect_request(req, None, 302, 'Found', {}, 'http://api.github.com/x')


class Status(unittest.TestCase):
    def setUp(self):
        self.store = Store(os.path.join(tempfile.mkdtemp(), 'sdm.db'))
        self.lock = threading.Lock()
        self.calls = 0
        self.rel = dict(week=10365, date='2026-12-06', size=511400429)

    def fetch(self):
        self.calls += 1
        if isinstance(self.rel, Exception):
            raise self.rel
        return self.rel

    def status(self, **k):
        return SD.data_status(self.store, self.lock, fetch=self.fetch, **k)

    def test_newer_database_is_offered(self):
        put_week(self.store, 10358)
        s = self.status()
        aw, ad = self.store.anchor()
        self.assertEqual((s['state'], s['have'], s['week'], s['date'], s['size_mb']), ('available', 10358, 10365, '2026-12-06', 488))
        self.assertEqual(s['have_date'], week_to_date(10358, aw, ad).isoformat())

    def test_same_or_newer_data_is_current(self):
        put_week(self.store, 10365)
        self.assertEqual(self.status()['state'], 'current')
        put_week(self.store, 10372)                       # a pack from the archive arrived before the shared database
        self.assertEqual(self.status(force=True)['state'], 'current')

    def test_empty_database_is_offered(self):
        s = self.status()
        self.assertEqual((s['state'], s['have'], s['have_date']), ('available', 0, ''))

    def test_offline_stays_quiet_and_checks_again_next_time(self):
        put_week(self.store, 10358)
        self.rel = urllib.error.URLError('offline')
        self.assertEqual(self.status()['state'], 'unknown')
        self.assertEqual(self.store.get_setting('data_check', ''), '')
        self.rel = dict(week=10365, date='2026-12-06', size=5 << 20)
        self.assertEqual(self.status()['state'], 'available')

    def test_release_that_does_not_say_is_unknown(self):
        self.rel = None
        self.assertEqual(self.status()['state'], 'unknown')

    def test_own_link_is_never_compared(self):
        self.store.set_setting('shared_link', 'https://drive.google.com/drive/folders/abcdefghijklmnopqrstuvwxyz')
        self.assertEqual(self.status()['state'], 'custom')
        self.assertEqual(self.calls, 0)

    def test_github_is_asked_at_most_every_6_hours(self):
        put_week(self.store, 10358)
        t = 1_800_000_000
        self.status(now=t)
        self.status(now=t + 3600)
        self.assertEqual(self.calls, 1)
        self.status(now=t + 6 * 3600 + 1)
        self.assertEqual(self.calls, 2)
        self.status(now=t - 7200)                         # the PC clock went back: ask again rather than trust the old answer
        self.assertEqual(self.calls, 3)
        self.status(now=t + 7 * 3600, force=True)
        self.assertEqual(self.calls, 4)

    def test_cached_answer_still_compares_with_the_data_in_use(self):
        put_week(self.store, 10358)
        t = 1_800_000_000
        self.assertEqual(self.status(now=t)['state'], 'available')
        put_week(self.store, 10365)                       # the user updated; the cached release did not change
        self.assertEqual(self.status(now=t + 60)['state'], 'current')
        self.assertEqual(self.calls, 1)


class Route(unittest.TestCase):
    def setUp(self):
        self.real = SD.fetch_data_release
        SD.fetch_data_release = lambda: dict(week=10365, date='2026-12-06', size=511400429)
        self.store = Store(os.path.join(tempfile.mkdtemp(), 'sdm.db'))
        put_week(self.store, 10358)
        self.app = SV.App(self.store)
        self.srv = ThreadingHTTPServer(('127.0.0.1', 0), SV.make_handler(self.app))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        SD.fetch_data_release = self.real
        self.srv.shutdown()
        self.srv.server_close()

    def get(self, path, method='GET', headers=None, body=None):
        c = http.client.HTTPConnection('127.0.0.1', self.srv.server_address[1], timeout=20)
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        b = r.read()
        c.close()
        return r.status, json.loads(b)

    def start(self, headers={'Content-Type': 'application/json', 'X-SDM': '1'}):
        return self.get('/api/shared/start', 'POST', headers, b'{}')

    def test_check_offers_the_newer_database(self):
        st, j = self.get('/api/shared/check')
        self.assertEqual((st, j['state'], j['week'], j['have']), (200, 'available', 10365, 10358))

    def test_running_download_is_reported_not_checked(self):
        class Busy:
            state = dict(running=True, phase='Downloading', pct=40)
        self.app.pull = Busy()
        st, j = self.get('/api/shared/check')
        self.assertEqual((j['state'], j['job']['pct']), ('busy', 40))

    def test_update_now_is_refused_from_another_site(self):
        st, j = self.start({'Content-Type': 'application/json'})
        self.assertEqual(st, 403)
        self.assertIsNone(self.app.pull)

    def test_update_now_waits_for_a_program_update(self):
        class Upd:
            state = dict(running=False, done=True)
        self.app.update = Upd()
        st, j = self.start()
        self.assertEqual(st, 400)
        self.assertIn('Restart', j['error'])
        self.assertIsNone(self.app.pull)
        Upd.state = dict(running=True, done=False)
        self.assertEqual(self.start()[0], 400)
        self.assertIsNone(self.app.pull)

    def test_a_failing_check_answers_unknown(self):
        SD.fetch_data_release = lambda: (_ for _ in ()).throw(ValueError('bad json'))
        self.store.set_setting('data_check', '')
        st, j = self.get('/api/shared/check')
        self.assertEqual((st, j['state']), (200, 'unknown'))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


class Page(unittest.TestCase):
    def test_page_offers_and_never_downloads_by_itself(self):
        s = read('sdmmodern', 'static', 'index.html')
        self.assertIn('id="databar"', s)
        self.assertIn("api('/api/shared/check')", s)
        self.assertEqual(s.count("api('/api/shared/start'"), 2)          # the Data menu dialog and the Update now button, nothing else
        self.assertNotIn('Sim Data Manager Personal', s)

    def test_hosted_site_does_not_serve_the_check(self):
        s = read('hosted', 'run_hosted.py')
        self.assertNotIn('/api/shared', s)


if __name__ == '__main__':
    unittest.main()
