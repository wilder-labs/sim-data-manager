"""The direction-B racing pages on the hosted copy: /horse, /race and /trainer answer, the files under /sdc/ come only
from a fixed list with the right types, and nothing else can be read through /sdc/.
Run from the program folder:  python -m pytest -q tests/test_sdc_pages.py"""
import http.client, os, re, sys, threading, unittest
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from hosted import run_hosted as RH
from sdmmodern import server as SV

SDC = os.path.join(ROOT, 'sdmmodern', 'static', 'sdc')
HAS_DOOR = os.path.exists(os.path.join(ROOT, 'sdc', 'gate.py'))      # Sim Data Center's front door; Sim Data Manager has none


class SdcRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = SV.App(None)              # these routes never touch the database
        app.registry = None
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), RH.build_handler(app, 'test', RH.Limiter(), RH.AnswerCache()))
        cls.srv.daemon_threads = True
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def get(self, path):
        """Sends the path exactly as written (no client-side clean-up of '..' or '%2F')."""
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        c.putrequest('GET', path, skip_accept_encoding=True)
        c.endheaders()
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, dict((k.lower(), v) for k, v in r.getheaders()), body

    def test_each_page_answers(self):
        for path, marker in (('/horse?id=2100009107', b'horse'), ('/race?id=8618.5303', b'race'), ('/trainer?name=alabasta0', b'trainer')):
            st, h, b = self.get(path)
            self.assertEqual(st, 200, path)
            self.assertTrue(h['content-type'].startswith('text/html'), path)
            self.assertIn(b'/sdc/sdc.js', b)
            self.assertIn(b'/sdc/sdc.css', b)
            self.assertIn(marker, b.lower())
            self.assertIn("default-src 'self'", h.get('content-security-policy', ''))

    def test_listed_files_have_the_right_types(self):
        st, h, b = self.get('/sdc/sdc.css')
        self.assertEqual((st, h['content-type']), (200, 'text/css; charset=utf-8'))
        st, h, b = self.get('/sdc/sdc.js')
        self.assertEqual((st, h['content-type']), (200, 'text/javascript; charset=utf-8'))
        for w in (400, 500, 600, 700, 800):
            st, h, b = self.get('/sdc/fonts/fira-sans-%d.woff2' % w)
            self.assertEqual((st, h['content-type']), (200, 'font/woff2'))
            self.assertEqual(b[:4], b'wOF2')
        st, h, b = self.get('/sdc/fonts/OFL.txt')
        self.assertEqual(st, 200)
        self.assertIn(b'SIL Open Font License', b)

    def test_every_listed_file_exists(self):
        for name in RH.SDC_FILES:
            self.assertTrue(os.path.isfile(os.path.join(SDC, *name.split('/'))), name)
        for page in RH.SDC_PAGES.values():
            self.assertTrue(os.path.isfile(os.path.join(SDC, page)), page)

    def test_unknown_file_is_404(self):
        for path in ('/sdc/nope.css', '/sdc/horse.html', '/sdc/', '/sdc/fonts/', '/sdc/fonts/fira-sans-900.woff2', '/sdc/SDC.CSS'):
            st, h, b = self.get(path)
            self.assertEqual(st, 404, path)
            self.assertNotIn(b'<html', b.lower())

    def test_dot_dot_and_encoded_paths_are_refused(self):
        for path in ('/sdc/../hosted/run_hosted.py', '/sdc/../../main.py', '/sdc/fonts/../sdc.css', '/sdc/..%2Fregistry.py',
                     '/sdc/fonts%2Ffira-sans-400.woff2', '/sdc/%2e%2e/registry.py', '/sdc/%2E%2E%2Fsearch.py', '/sdc//etc/passwd',
                     '/sdc/fonts\\..\\sdc.css', '/sdc/sdc.css%00.js'):
            st, h, b = self.get(path)
            self.assertIn(st, (400, 404), path)
            self.assertNotIn(b'import ', b, path)
            self.assertNotIn(b'root:', b, path)
        st, h, b = self.get('/sdc/../hosted/run_hosted.py')
        self.assertEqual(st, 400)
        st, h, b = self.get('/sdc/fonts%2Ffira-sans-400.woff2')
        self.assertEqual(st, 400)

    def test_other_paths_stay_closed(self):
        for path in ('/sdc', '/horses', '/static/sdc/sdc.js', '/sdmmodern/static/sdc/sdc.js'):
            st, h, b = self.get(path)
            self.assertEqual(st, 404, path)

    def test_race_deep_link_in_the_old_screen(self):
        self.assertIn("#race-(\\d{4,5}\\.\\d{4})$", RH.HIDE_JS)
        self.assertIn("setKind('race')", RH.HIDE_JS)
        self.assertIn('#horse-(\\d{9,10})$', RH.HIDE_JS)      # the old horse link still works


class SdcFiles(unittest.TestCase):
    def test_pages_load_nothing_from_other_sites(self):
        for name in ('sdc.css', 'sdc.js', 'horse.html', 'race.html', 'trainer.html'):
            text = open(os.path.join(SDC, name), encoding='utf-8').read()
            self.assertIsNone(re.search(r'(src|href)\s*=\s*["\']?(https?:)?//', text), name)
            self.assertNotIn('fonts.googleapis', text, name)
            self.assertNotIn('ehorseracing', text.lower(), name)
            self.assertNotIn('url(http', text, name)

    def test_values_from_data_go_through_esc(self):
        """Spot check: the race row and race card builders escape names and use encodeURIComponent for addresses."""
        js = open(os.path.join(SDC, 'sdc.js'), encoding='utf-8').read()
        self.assertIn("S.hrefTrainer = function (name) { return '/trainer?name=' + enc(name); };", js)
        self.assertIn("esc(S.tc(r.hname))", js)
        self.assertNotRegex(js, r"innerHTML\s*=\s*[^;]*\b(r|h|x|c)\.(hname|oname)\b(?![^;]*esc)")


if __name__ == '__main__':
    unittest.main()


class Stage2Routes(unittest.TestCase):
    """Home, search results and the quick list pages, the home summary, and compression at the door."""
    @classmethod
    def setUpClass(cls):
        import json
        cls.json = json
        app = SV.App(None)
        app.registry = None
        cls.cache = RH.AnswerCache()
        RH.HOME.clear()
        rows = [dict(rank=i + 1, hid=2100000000 + i, hname='HORSE %d' % i, oname='t%d' % i, sp=120 - i, racenum=10000.01 + i) for i in range(30)]
        fake = {
            ('/api/best-speeds', RH.SPEEDS_BODY): dict(rows=rows, speeds=dict(first_date='2026-10-31', last_date='2026-11-29', top=120.0, horses=77623, days=30, cats=[])),
            ('/api/owner-rankings', b'{}'): dict(rows=[dict(rank=i + 1, oname='t%d' % i, wins=99 - i) for i in range(20)], owners=dict(year=2026, count=12655, min_starts=25, first_date='2026-01-01', last_date='2026-11-29')),
            ('/api/stakes-year', b'{}'): dict(rows=[], graded=dict(year=2026, races=6213)),
            ('/api/first-time-starters', b'{}'): dict(rows=[], debuts=dict(year=2026, count=48843, stats=dict(total=dict(wins=8303, debuts=48843)))),
        }
        for k, v in fake.items():
            cls.cache.put(k, json.dumps(v).encode())
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), RH.build_handler(app, 'test', RH.Limiter(), cls.cache))
        cls.srv.daemon_threads = True
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        RH.HOME.clear()

    get = SdcRoutes.get

    def test_new_pages_answer(self):
        pages = ['/', '/search?k=horse&q=big%20r*', '/lists', '/race/form?id=8618.5303', '/race/form'] + ['/lists/' + s for s in RH.LIST_SLUGS]
        for path in pages:
            st, h, b = self.get(path)
            self.assertEqual(st, 200, path)
            self.assertTrue(h['content-type'].startswith('text/html'), path)
            self.assertIn(b'/sdc/sdc.js', b, path)

    def test_classic_screen_moved(self):
        st, h, b = self.get('/classic')
        self.assertEqual(st, 200)
        self.assertIn(b'id="search"', b)          # the old search screen
        self.assertNotIn(b'/sdc/sdc.js', b)
        st, h, b = self.get('/')
        self.assertIn(b'/sdc/sdc.js', b)           # the new home

    def test_unknown_list_is_404(self):
        st, h, b = self.get('/home?k=owner')
        self.assertEqual((st, h.get('location')), (301, '/?k=owner'))
        for path in ('/lists/nope', '/lists/best-speeds/x', '/lists/../home', '/home.html', '/classic/x'):
            st, h, b = self.get(path)
            self.assertEqual(st, 404, path)

    def test_home_summary_is_small_and_trimmed(self):
        st, h, b = self.get('/api/home')
        self.assertEqual(st, 200)
        d = self.json.loads(b)
        self.assertEqual(len(d['speeds']['rows']), 8)
        self.assertEqual(len(d['rankings']['rows']), 8)
        self.assertEqual(d['stakes']['races'], 6213)
        self.assertEqual(d['debuts']['wins'], 8303)
        self.assertNotIn('changes', d)                      # the new-trainer list is not ready yet
        self.assertLess(len(b), 20000)
        # once the new-trainer list is kept, the summary is worked out again with its count
        self.cache.put(('/api/owner-changes', RH.CHANGES_BODY), self.json.dumps(dict(rows=[], changes=dict(year=2026, pairs=44749))).encode())
        d = self.json.loads(self.get('/api/home')[2])
        self.assertEqual(d['changes']['pairs'], 44749)

    def test_page_bodies_match_the_kept_answers(self):
        """The list pages must send the warm-up's bytes, or every visitor works the list out again."""
        import json
        self.assertEqual(RH.SPEEDS_BODY, json.dumps(dict(two_yo=False, three_yo=False, graded=False), separators=(',', ':')).encode())
        self.assertEqual(RH.CHANGES_BODY, json.dumps(dict(first_week='', last_week='', two_yo=False, three_yo=False, graded=False, no_cpu=True), separators=(',', ':')).encode())
        src = open(os.path.join(SDC, 'lists.html'), encoding='utf-8').read()
        self.assertIn("body: { two_yo: false, three_yo: false, graded: false }", src)
        self.assertIn("body: { first_week: '', last_week: '', two_yo: false, three_yo: false, graded: false, no_cpu: true }", src)
        for path, body in RH.WARM:
            self.assertIn(path, RH.CACHE_PATHS)


@unittest.skipUnless(HAS_DOOR, 'Sim Data Center only: the front door')
class DoorCompression(unittest.TestCase):
    """The door sends text answers gzipped when the browser accepts it, and never fonts."""
    @classmethod
    def setUpClass(cls):
        from sdc import gate as GT
        app = SV.App(None)
        app.registry = None
        cls.inner = ThreadingHTTPServer(('127.0.0.1', 0), RH.build_handler(app, 'test', RH.Limiter(), RH.AnswerCache()))
        cls.inner.daemon_threads = True
        threading.Thread(target=cls.inner.serve_forever, daemon=True).start()
        cfg = GT.Config({'SDC_HOSTS': '127.0.0.1', 'PORT': '0', 'SDC_BIND': '127.0.0.1', 'SDC_PROXIED': '0'})
        g, cls.door = GT.serve(cfg, cls.inner.server_address[1])
        cls.port = cls.door.server_address[1]
        cls.host = '127.0.0.1:%d' % cls.port
        cfg.hosts.add(cls.host)                 # the door answers only its own site name, with the port it got
        threading.Thread(target=cls.door.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.door, cls.inner):
            s.shutdown(); s.server_close()

    def ask(self, path, enc):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        c.putrequest('GET', path, skip_host=True, skip_accept_encoding=True)
        c.putheader('Host', self.host)
        if enc:
            c.putheader('Accept-Encoding', enc)
        c.endheaders()
        r = c.getresponse()
        b = r.read()
        c.close()
        return r.status, dict((k.lower(), v) for k, v in r.getheaders()), b

    def test_text_is_gzipped_when_asked(self):
        import gzip
        st, h, b = self.ask('/sdc/sdc.js', 'gzip, deflate, br')
        self.assertEqual(st, 200)
        self.assertEqual(h.get('content-encoding'), 'gzip')
        self.assertEqual(h.get('vary'), 'Accept-Encoding')
        self.assertEqual(int(h['content-length']), len(b))
        self.assertEqual(gzip.decompress(b), self.served_js())

    def test_plain_when_not_asked(self):
        st, h, b = self.ask('/sdc/sdc.js', None)
        self.assertEqual(st, 200)
        self.assertNotIn('content-encoding', h)
        self.assertEqual(b, self.served_js())

    def served_js(self):
        """sdc.js as the server sends it: the file, with its SITE line filled in for this copy (no registry in these tests)."""
        import re
        raw = open(os.path.join(SDC, 'sdc.js'), 'rb').read()
        return re.sub(rb'/\*SITE\*/.*?/\*/SITE\*/', b'/*SITE*/{"name": "Sim Data Center", "registry": false}/*/SITE*/', raw, count=1)

    def test_site_line_says_no_registry_without_one(self):
        st, h, b = self.ask('/sdc/sdc.js', None)
        self.assertIn(b'/*SITE*/{"name": "Sim Data Center", "registry": false}/*/SITE*/', b)

    def test_fonts_are_not_gzipped(self):
        st, h, b = self.ask('/sdc/fonts/fira-sans-400.woff2', 'gzip')
        self.assertEqual(st, 200)
        self.assertNotIn('content-encoding', h)
        self.assertEqual(b[:4], b'wOF2')


@unittest.skipUnless(RH.HAS_REGISTRY, 'Sim Data Center only: the Sim Registry')
class RegistryPages(unittest.TestCase):
    """Stage 3: the Registry's new pages at the usual addresses, the old ones at /classic."""
    @classmethod
    def setUpClass(cls):
        app = SV.App(None)
        app.registry = None
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), RH.build_handler(app, 'test', RH.Limiter(), RH.AnswerCache()))
        cls.srv.daemon_threads = True
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    get = SdcRoutes.get

    def test_new_and_classic_pages(self):
        for path, marker in (('/registry', b'/sdc/sdc.js'), ('/registry?id=12100009107', b'/sdc/sdc.js'), ('/registry/sires', b'/sdc/sdc.js'),
                             ('/registry/sires?id=516128061', b'/sdc/sdc.js'), ('/registry/classic', b'Sim Registry'), ('/registry/sires/classic', b'Sires and combos')):
            st, h, b = self.get(path)
            self.assertEqual(st, 200, path)
            self.assertIn(marker, b, path)
        for page in RH.REG_PAGES.values():
            folder = SDC if page in ('registry.html', 'sires.html') else os.path.join(ROOT, 'sdmmodern', 'static')
            self.assertTrue(os.path.isfile(os.path.join(folder, page)), page)

    def test_old_addresses_forward(self):
        st, h, b = self.get('/family?id=12100009107')
        self.assertEqual((st, h.get('location')), (301, '/registry?id=12100009107'))
        st, h, b = self.get('/breeding')
        self.assertEqual((st, h.get('location')), (301, '/registry/sires'))

    def test_other_registry_paths_are_404(self):
        for path in ('/registry/x', '/registry/sires/x', '/registry/classic/x', '/registry.html'):
            self.assertEqual(self.get(path)[0], 404, path)


class SiteName(unittest.TestCase):
    """Sim Data Manager runs these same pages under its own name and without the Sim Registry (SITE_NAME setting)."""
    def test_name_and_registry_follow_the_settings(self):
        import urllib.request
        os.environ['SITE_NAME'] = 'Sim Data Manager'
        try:
            RH.SDC_CACHE.clear()
            app = SV.App(None)
            app.registry = None
            srv = ThreadingHTTPServer(('127.0.0.1', 0), RH.build_handler(app, 'test', RH.Limiter(), RH.AnswerCache()))
            srv.daemon_threads = True
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = 'http://127.0.0.1:%d' % srv.server_address[1]
            js = urllib.request.urlopen(base + '/sdc/sdc.js').read()
            self.assertIn(b'/*SITE*/{"name": "Sim Data Manager", "registry": false}/*/SITE*/', js)
            page = urllib.request.urlopen(base + '/lists').read()
            self.assertIn(b'Sim Data Manager', page)
            self.assertNotIn(b'Sim Data Center', page)
            srv.shutdown()
        finally:
            os.environ.pop('SITE_NAME', None)
            RH.SDC_CACHE.clear()


@unittest.skipIf(RH.HAS_REGISTRY, 'Sim Data Manager only: no Sim Registry')
class NoRegistry(unittest.TestCase):
    """Sim Data Manager ships without the Sim Registry: its addresses answer 404 and the pages say so."""
    def test_named_sim_data_manager(self):
        import urllib.request
        os.environ.pop('SITE_NAME', None)
        RH.SDC_CACHE.clear()
        app = SV.App(None)
        app.registry = None
        srv = ThreadingHTTPServer(('127.0.0.1', 0), RH.build_handler(app, 'test', RH.Limiter(), RH.AnswerCache()))
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = 'http://127.0.0.1:%d' % srv.server_address[1]
        js = urllib.request.urlopen(base + '/sdc/sdc.js').read()
        self.assertIn(b'/*SITE*/{"name": "Sim Data Manager", "registry": false}/*/SITE*/', js)
        self.assertNotIn(b'Sim Data Center', urllib.request.urlopen(base + '/').read())
        srv.shutdown()
        RH.SDC_CACHE.clear()

    def test_registry_addresses_are_404(self):
        import urllib.request, urllib.error
        app = SV.App(None)
        app.registry = None
        srv = ThreadingHTTPServer(('127.0.0.1', 0), RH.build_handler(app, 'test', RH.Limiter(), RH.AnswerCache()))
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = 'http://127.0.0.1:%d' % srv.server_address[1]
        for path in ('/registry', '/registry/sires', '/family?id=1', '/api/family?id=12100009107', '/api/reg-suggest?q=ork'):
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + path)
            self.assertEqual(e.exception.code, 404, path)
        self.assertIn(b'"registry": false', urllib.request.urlopen(base + '/sdc/sdc.js').read())
        srv.shutdown()
