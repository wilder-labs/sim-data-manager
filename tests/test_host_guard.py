"""The desktop server answers only requests sent to this computer's own address (127.0.0.1 or localhost on its port).
A web page that points its own name at 127.0.0.1 (DNS rebinding) is refused. The hosted site, reached by its own name, is not affected.
Run from the program folder:  python -m unittest tests.test_host_guard"""
import http.client, inspect, json, os, sys, tempfile, threading, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from http.server import ThreadingHTTPServer
from sdmmodern import server as SV
from sdmmodern.store import Store
from hosted import run_hosted as RH


def ask(port, path, host, method='GET', headers=None, body=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
    if host is None:                                     # no Host line at all (an HTTP/1.0 style request)
        c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for k, v in (headers or {}).items():
            c.putheader(k, v)
        c.endheaders(body)
    else:
        c.request(method, path, body=body, headers=dict(headers or {}, Host=host))
    r = c.getresponse()
    b = r.read()
    c.close()
    return r.status, b


class Desktop(unittest.TestCase):
    def setUp(self):
        self.store = Store(os.path.join(tempfile.mkdtemp(), 'sdm.db'))
        self.app = SV.App(self.store, local_only=True)            # what run() makes for the desktop app
        self.srv = ThreadingHTTPServer(('127.0.0.1', 0), SV.make_handler(self.app))
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def test_own_address_works(self):
        for h in ('127.0.0.1:%d' % self.port, 'localhost:%d' % self.port, 'LOCALHOST:%d' % self.port):
            self.assertEqual(ask(self.port, '/api/info', h)[0], 200, h)
        self.assertEqual(ask(self.port, '/', '127.0.0.1:%d' % self.port)[0], 200)

    def test_other_names_are_refused(self):
        for h in ('evil.example', 'evil.example:%d' % self.port, '127.0.0.1', '127.0.0.1:1', 'localhost', '127.0.0.1:%d.evil.example' % self.port, ''):
            st, b = ask(self.port, '/api/info', h)
            self.assertEqual(st, 403, h)
            self.assertNotIn(b'entries', b, h)
        self.assertEqual(ask(self.port, '/', 'evil.example:%d' % self.port)[0], 403)
        self.assertEqual(ask(self.port, '/api/info', None)[0], 403)

    def test_post_from_another_name_changes_nothing(self):
        hdr = {'Content-Type': 'application/json', 'X-SDM': '1'}
        st, b = ask(self.port, '/api/shared/start', 'rebind.example:%d' % self.port, 'POST', hdr, b'{}')
        self.assertEqual(st, 403)
        self.assertIsNone(self.app.pull)
        st, b = ask(self.port, '/api/quit', 'rebind.example:%d' % self.port, 'POST', hdr, b'{}')
        self.assertEqual(st, 403)
        self.assertFalse(self.app.quit)


    def test_the_desktop_start_turns_the_guard_on(self):
        self.assertIn('App(store, local_only=True)', inspect.getsource(SV.run))


class Hosted(unittest.TestCase):
    def test_hosted_site_still_answers_by_its_own_name(self):
        app = SV.App(Store(os.path.join(tempfile.mkdtemp(), 'sdm.db')))
        app.registry = None
        srv = ThreadingHTTPServer(('127.0.0.1', 0), RH.build_handler(app, 'test', RH.Limiter(), RH.AnswerCache()))
        srv.daemon_threads = True
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            for h in ('sdm.wilderlabs.cloud', 'sim-data-center.wilderlabs.cloud', '127.0.0.1:%d' % port):
                st, b = ask(port, '/api/info', h)
                self.assertEqual(st, 200, h)
                self.assertIn('entries', json.loads(b))
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == '__main__':
    unittest.main()
