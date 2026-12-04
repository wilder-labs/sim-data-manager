"""Hosted, read-only demo of Sim Data Manager (for Railway or any server).

It serves the same search page, but only the search routes. No logins, no updates, no downloads of other data,
no changes to the database, no way to quit. The data is one year of the public shared race database.

Settings (environment variables):
  PORT       port to listen on (the host sets this)
  DATA_DIR   a folder that survives restarts, for example a Railway volume mounted at /data (default ./data)
  DB_URL     address of the one-year database zip (default: SDM-2026.zip on this project's 'data' release)
  DEMO_LABEL text shown in the banner (default: Demo: 2026 races only)
  QUERY_SECONDS longest a single search may run before it is stopped (default 20)
  AUTO_UPDATE set to 1 to check the release every 30 minutes (CHECK_MINUTES changes it, 10 at the least); when the database file there changes, download it
             beside the old one, then restart so the new one is used (the host starts the app again)
"""
import os, re, sys, io, time, json, shutil, zipfile, threading, collections, importlib
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

DEFAULT_URL = 'https://github.com/wilder-labs/sim-data-manager/releases/download/data/SDM-2026.zip'
GET_OK = {'/', '/classic', '/m', '/horse', '/race', '/race/form', '/trainer', '/home', '/search', '/lists', '/api/home', '/registry', '/family', '/api/family', '/api/reg-search', '/registry/sires', '/breeding', '/api/sires', '/api/reg-sire', '/api/offspring', '/api/cross', '/api/info', '/api/tracks', '/api/date', '/api/race-form', '/api/suggest', '/api/form-races', '/api/trainer-rating', '/api/champions', '/api/champions/full', '/api/champions/horse', '/lists/champions', '/lists/champions/full', '/api/reg-suggest', '/api/ping', '/healthz',
          '/top25', '/api/top25',
          '/residency', '/api/residency/status', '/api/residency/roster', '/api/residency/list', '/api/residency/board', '/api/residency/export', '/api/residency/polls', '/api/residency/rating', '/api/residency/embed', '/api/residency/live'}           # Top 25 Speeds: read-only lists from files in the program; adding files stays off
POST_OK = {'/api/search', '/api/last-runs', '/api/owner-changes', '/api/best-speeds', '/api/current-horses', '/api/first-time-starters',
           '/api/graded-races', '/api/stakes-year', '/api/owner-rankings',
           '/api/residency/upload', '/api/residency/rules', '/api/residency/public'}   # the residency write routes also need a key
MAX_BODY = 20000                      # a search request is a few hundred bytes
MAX_BODY_BY_PATH = {'/api/last-runs': 16000, '/api/residency/upload': 4 * 1024 * 1024, '/api/residency/rules': 4000, '/api/residency/public': 4000}
RATE_PER_MIN = 120                    # per visitor address
QUERY_SECONDS = int(os.environ.get('QUERY_SECONDS', '20'))   # a query running longer than this is stopped
CACHE_PATHS = {'/api/owner-rankings', '/api/first-time-starters', '/api/stakes-year', '/api/best-speeds', '/api/graded-races', '/api/owner-changes'}
CACHE_MAX_BYTES = 64 * 1048576        # all kept answers together; the oldest are dropped first
# The request bodies the pages send for the quick lists. The answers are kept under (path, body), so the pages and the
# warm-up must send exactly these bytes to share one kept answer.
SPEEDS_BODY = b'{"two_yo":false,"three_yo":false,"graded":false}'
CHANGES_BODY = b'{"first_week":"","last_week":"","two_yo":false,"three_yo":false,"graded":false,"no_cpu":true}'
WARM = [('/api/owner-rankings', b'{}'), ('/api/first-time-starters', b'{}'), ('/api/stakes-year', b'{}'),
        ('/api/best-speeds', SPEEDS_BODY), ('/api/owner-changes', CHANGES_BODY)]
# The quick lists as pages: one page file, one address per list.
def _top_rated(rows, n=8):
    """The home's first 8 trainers in the Trainer Rankings order: best rating first, then the unrated by wins."""
    out = sorted(rows, key=lambda r: (r.get('rating') is None, -(r.get('rating') or 0), -r['wins']))[:n]
    return [dict(r, rank=i) for i, r in enumerate(out, 1)]


LIST_SLUGS = ('best-speeds', 'stakes', 'first-starters', 'trainer-rankings', 'new-trainer')
GET_OK |= {'/lists/' + x for x in LIST_SLUGS}
# The direction-B racing pages and the files they use. Only these names are served from sdmmodern/static/sdc;
# nothing else is read from that folder, and a name is never joined from what the visitor typed.
SDC_DIR = os.path.join(ROOT, 'sdmmodern', 'static', 'sdc')
SDC_PAGES = {'/horse': 'horse.html', '/race': 'race.html', '/race/form': 'form.html', '/trainer': 'trainer.html', '/': 'home.html', '/search': 'search.html', '/lists': 'lists.html'}
SDC_PAGES.update({'/lists/' + x: 'lists.html' for x in LIST_SLUGS})
SDC_PAGES.update({'/lists/champions': 'champions.html', '/lists/champions/full': 'champions.html'})
# The Sim Registry pages: the new look at the usual addresses, the old ones at /classic for comparison
REG_PAGES = {'/registry': 'registry.html', '/registry/sires': 'sires.html', '/registry/classic': 'family.html', '/registry/sires/classic': 'breeding.html'}
GET_OK |= set(REG_PAGES)
SDC_FILES = {
    'sdc.css': 'text/css; charset=utf-8',
    'sdc.js': 'text/javascript; charset=utf-8',
    'fonts/fira-sans-400.woff2': 'font/woff2',
    'fonts/fira-sans-500.woff2': 'font/woff2',
    'fonts/fira-sans-600.woff2': 'font/woff2',
    'fonts/fira-sans-700.woff2': 'font/woff2',
    'fonts/fira-sans-800.woff2': 'font/woff2',
    'fonts/OFL.txt': 'text/plain; charset=utf-8',
}
SDC_CACHE = {}
# The Sim Registry ships only with Sim Data Center. Sim Data Manager runs the same files without registry.py.
HAS_REGISTRY = os.path.exists(os.path.join(ROOT, 'sdmmodern', 'registry.py'))
HOME = {}                              # the home page's lists, worked out once
HIDE_JS = r"""<style>#datachip{pointer-events:none}.hosted-bar{background:#243b53;color:#fff;padding:6px 14px;font:13px system-ui,sans-serif;text-align:center}</style>
<script>(function(){try{if(Math.min(screen.width,screen.height)<700&&location.search.indexOf('desktop')<0){location.replace('/m');return}}catch(e){}try{Object.keys(DEFHID).forEach(function(k){DEFHID[k]=DEFHID[k].filter(function(x){return x==='hid'})})}catch(e){}var hide=['t25import','denovo','import','shared','share','remove','compact','update','exit','simreset','archive','tracks'];var ids=['mystfs','claims','sirefind'];
function go(){var d=document;ids.forEach(function(i){var e=d.getElementById(i);if(e)e.style.display='none'});var em=d.getElementById('empty');if(em&&em.textContent.indexOf('First time')>-1)em.textContent='Search for a horse, a trainer or a race. This demo holds 2026 races only.';hide.forEach(function(a){d.querySelectorAll('[data-act="'+a+'"]').forEach(function(e){e.style.display='none'})});
d.querySelectorAll('.menu .drop hr + hr').forEach(function(e){e.style.display='none'});
if(!d.querySelector('.hosted-bar')){var b=d.createElement('div');b.className='hosted-bar';b.textContent=%LABEL%;d.body.insertBefore(b,d.body.firstChild)}
var nm=%NAME%;if(nm){var bw=d.querySelector('.brand .bw');if(bw&&bw.textContent!==nm)bw.textContent=nm;if(d.title.indexOf(nm)<0)d.title=nm}
if(%REGISTRY%&&!d.getElementById('brdmenu')){var help=null;d.querySelectorAll('#menubar .menu>button').forEach(function(x){if(x.textContent.trim()==='Help')help=x.parentElement});
if(help){var m=d.createElement('div');m.className='menu';m.id='brdmenu';m.innerHTML='<button type="button" title="Every horse ever bred: families, sires and breeding combos">Sim Registry</button>';
help.parentElement.insertBefore(m,help);m.firstChild.addEventListener('click',function(){location.href='/registry'})}}}
if(document.readyState!=='loading')go();else document.addEventListener('DOMContentLoaded',go);setInterval(go,1500);
function deep(){var r=/^#race-(\d{4,5}\.\d{4})$/.exec(location.hash||'');if(r){try{setKind('race');document.getElementById('name').value=r[1];document.getElementById('hid').value='';Promise.resolve(run({first_week:'',last_week:''})).then(function(){try{if(last&&last.race)FORM.open(last.race.racenum)}catch(e){}})}catch(e){}return}
var m=/^#horse-(\d{9,10})$/.exec(location.hash||'');if(!m)return;try{setKind('horse');document.getElementById('name').value='';document.getElementById('hid').value=m[1];run({hid:m[1],name:'',first_week:'',last_week:''})}catch(e){}}
window.addEventListener('hashchange',deep);window.addEventListener('load',function(){setTimeout(deep,300)})})();</script>"""


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def ensure_db(data_dir, url):
    """Gets the one-year database onto the volume the first time (or when REFRESH=1). Only github.com addresses are accepted."""
    from sdmmodern import updater as UP
    os.makedirs(data_dir, exist_ok=True)
    db = os.path.join(data_dir, 'sdm.db')
    new, mark = db + '.new', os.path.join(data_dir, 'db.version')
    if os.path.exists(new) and os.path.exists(new + '.ok'):      # a finished download is waiting: swap it in
        for suf in ('', '-wal', '-shm'):
            if os.path.exists(db + suf):
                os.remove(db + suf)
        os.replace(new, db)
        os.replace(new + '.ok', mark)
        log('new database in place: %.0f MB' % (os.path.getsize(db) / 1048576))
        return db
    if os.path.exists(db) and os.environ.get('REFRESH') != '1':
        log('database already on the volume: %.0f MB' % (os.path.getsize(db) / 1048576))
        return db
    if not url.startswith('https://github.com/wilder-labs/sim-data-manager/releases/download/'):
        raise SystemExit('DB_URL must be a release file of wilder-labs/sim-data-manager')
    tmpz, tmpdb = os.path.join(data_dir, 'download.zip'), os.path.join(data_dir, 'sdm.db.new')
    log('downloading', url)
    with UP._open(url) as r, open(tmpz, 'wb') as f:
        shutil.copyfileobj(r, f, 1 << 20)
    with zipfile.ZipFile(tmpz) as z:
        if z.namelist() != ['sdm.db']:
            raise SystemExit('the database zip should hold only sdm.db')
        with z.open('sdm.db') as s, open(tmpdb, 'wb') as o:
            shutil.copyfileobj(s, o, 1 << 20)
    os.remove(tmpz)
    for suf in ('', '-wal', '-shm'):
        if os.path.exists(db + suf):
            os.remove(db + suf)
    os.replace(tmpdb, db)
    try:
        open(mark, 'w').write(latest_version(url))
    except Exception:
        pass
    log('database ready: %.0f MB' % (os.path.getsize(db) / 1048576))
    return db


def latest_version(url):
    """Asks GitHub which version of the release file is newest. Returns a short text, or '' if it could not tell."""
    import urllib.request
    name = url.rsplit('/', 1)[-1]
    req = urllib.request.Request('https://api.github.com/repos/wilder-labs/sim-data-manager/releases/tags/data',
                                 headers={'User-Agent': 'sdm-hosted', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        for a in json.loads(r.read(2000000)).get('assets', []):
            if a.get('name') == name:
                return '%s|%s|%s' % (a.get('id'), a.get('updated_at'), a.get('size'))
    return ''


def fetch_new(url, data_dir, version):
    """Downloads the new database beside the old one. The running app keeps using the old file until it restarts."""
    from sdmmodern import updater as UP
    if not url.startswith('https://github.com/wilder-labs/sim-data-manager/releases/download/'):
        raise RuntimeError('DB_URL must be a release file of wilder-labs/sim-data-manager')
    db = os.path.join(data_dir, 'sdm.db')
    tmpz, new = os.path.join(data_dir, 'download.zip'), db + '.new'
    for f in (new, new + '.ok'):
        if os.path.exists(f):
            os.remove(f)
    log('new database found, downloading', version)
    with UP._open(url) as r, open(tmpz, 'wb') as f:
        shutil.copyfileobj(r, f, 1 << 20)
    with zipfile.ZipFile(tmpz) as z:
        if z.namelist() != ['sdm.db']:
            raise RuntimeError('the database zip should hold only sdm.db')
        with z.open('sdm.db') as s, open(new, 'wb') as o:
            shutil.copyfileobj(s, o, 1 << 20)
    os.remove(tmpz)
    import sqlite3
    c = sqlite3.connect('file:%s?mode=ro' % new.replace('\\', '/'), uri=True)   # sanity check before swapping
    try:
        if c.execute('PRAGMA quick_check(1)').fetchone()[0] != 'ok':
            raise RuntimeError('new database failed its check')
        c.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchone()
    finally:
        c.close()
    with open(new + '.ok', 'w') as f:
        f.write(version)


def check_seconds():
    """How long to wait between release checks. CHECK_MINUTES sets it; default 30, never under 10."""
    try:
        m = int(os.environ.get('CHECK_MINUTES', '30'))
    except ValueError:
        m = 30
    return max(10, m) * 60


def updater_loop(url, data_dir):
    mark = os.path.join(data_dir, 'db.version')
    while True:
        try:
            v = latest_version(url)
            have = open(mark).read().strip() if os.path.exists(mark) else ''
            if v and v != have:
                fetch_new(url, data_dir, v)
                log('restarting to use the new database')
                time.sleep(2)
                os._exit(1)                            # non-zero so the host starts the app again
            else:
                log('database is current' if v else 'could not read the release version, will try later')
        except Exception as e:
            log('update check failed:', type(e).__name__)
        time.sleep(check_seconds())


class TimedLock:
    """The app's one lock. While it is held, a query that runs too long is interrupted so one request cannot block everyone."""
    def __init__(self, conn_getter):
        self._l, self._conn, self.deadline = threading.Lock(), conn_getter, 0

    def __enter__(self):
        self._l.acquire()
        self.deadline = time.time() + QUERY_SECONDS
        return self

    def __exit__(self, *a):
        self.deadline = 0
        self._l.release()


class AnswerCache:
    """Keeps the answers to the heavy list pages in memory. The data only changes when a new database is installed,
    and that restarts the app, so the cache is empty again after every update. Only whitelisted pages with small
    request bodies are kept, and the total size is capped."""
    def __init__(self):
        self.d, self.size, self.lock, self.keylocks = collections.OrderedDict(), 0, threading.Lock(), {}

    def get(self, key):
        with self.lock:
            v = self.d.get(key)
            if v is not None:
                self.d.move_to_end(key)
            return v

    def put(self, key, b):
        with self.lock:
            if len(b) > CACHE_MAX_BYTES // 2:
                return
            if key in self.d:
                self.size -= len(self.d.pop(key))
            self.d[key] = b
            self.size += len(b)
            while self.size > CACHE_MAX_BYTES and self.d:
                self.size -= len(self.d.popitem(last=False)[1])

    def keylock(self, key):
        with self.lock:
            if len(self.keylocks) > 200:
                self.keylocks.clear()
            return self.keylocks.setdefault(key, threading.Lock())


class Limiter:
    def __init__(self):
        self.hits, self.lock = collections.defaultdict(collections.deque), threading.Lock()

    def ok(self, ip):
        now = time.time()
        with self.lock:
            q = self.hits[ip]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= RATE_PER_MIN:
                return False
            q.append(now)
            if len(self.hits) > 5000:
                for k in [k for k, v in self.hits.items() if not v or now - v[-1] > 60]:
                    self.hits.pop(k, None)
            return True


def build_handler(app, label, limiter, cache):
    from sdmmodern.server import make_handler
    H = make_handler(app)
    # Sim Data Center ships with the Sim Registry; the same files without it are Sim Data Manager. SITE_NAME overrides.
    site_name = os.environ.get('SITE_NAME') or ('Sim Data Center' if HAS_REGISTRY else 'Sim Data Manager')
    site_json = json.dumps({'name': site_name, 'registry': bool(getattr(app, 'registry', None))}).encode()
    page_bytes = lambda b: b if site_name == 'Sim Data Center' else b.replace(b'Sim Data Center', site_name.encode('utf-8'))
    page_extra = (HIDE_JS.replace('%LABEL%', json.dumps(label)).replace('%NAME%', json.dumps(os.environ.get('SITE_NAME', '')))
                  .replace('%REGISTRY%', 'true' if getattr(app, 'registry', None) else 'false'))

    class G(H):
        timeout = 15                                    # a connection that stalls is dropped

        def _ip(self):
            xff = self.headers.get('X-Forwarded-For', '')
            return (xff.split(',')[-1].strip() if xff else self.client_address[0]) or '?'

        def end_headers(self):
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            if self.path.split('?', 1)[0] == '/api/residency/live':
                return super().end_headers()                    # public boards: the route sends its own strict policy and allows framing by other sites
            self.send_header('X-Frame-Options', 'SAMEORIGIN')   # the Top 25 Speeds screen opens inside the page; other sites still cannot frame it
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
            super().end_headers()

        def _deny(self, code, msg):
            b = json.dumps({'error': msg}).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _guard(self, ok_set):
            path = self.path.split('?', 1)[0]
            if path not in ok_set:
                self._deny(404, 'not available in the demo')
                return None
            if not limiter.ok(self._ip()):
                self._deny(429, 'too many requests, wait a minute')
                return None
            return path

        def do_GET(self):
            raw = self.path.split('?', 1)[0]
            if raw.startswith('/sdc/'):
                return self._sdc_file(raw[5:])
            path = self._guard(GET_OK)
            if path is None:
                return
            if path == '/home':                 # stage 4: the new home took over '/'; links to /home still land there
                q = self.path.split('?', 1)[1] if '?' in self.path else ''
                self.send_response(301)
                self.send_header('Location', '/' + ('?' + q if q else ''))
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if path in SDC_PAGES:
                try:
                    return self._send(page_bytes(open(os.path.join(SDC_DIR, SDC_PAGES[path]), 'rb').read()), ctype='text/html; charset=utf-8')
                except OSError:
                    return self._deny(500, 'page missing')
            if path == '/healthz':
                return self._send({'ok': True})
            if path == '/api/home':
                return self._home()
            if path in REG_PAGES or path in ('/family', '/api/family', '/api/reg-search', '/api/reg-suggest', '/breeding', '/api/sires', '/api/reg-sire', '/api/offspring', '/api/cross'):
                return self._registry(path)
            if path == '/m':
                try:
                    return self._send(open(os.path.join(HERE, 'm.html'), 'rb').read(), ctype='text/html; charset=utf-8')
                except OSError:
                    return self._deny(500, 'page missing')
            if path == '/classic':                 # the old screen, kept for the racing form and anyone who wants it
                try:
                    html = open(os.path.join(ROOT, 'sdmmodern', 'static', 'index.html'), 'rb').read().decode('utf-8')
                    html = html.replace('</body>', page_extra + '</body>', 1) if '</body>' in html else html + page_extra
                    return self._send(html.encode('utf-8'), ctype='text/html; charset=utf-8')
                except OSError:
                    return self._deny(500, 'page missing')
            return super().do_GET()

        def _list_answer(self, path, body):
            """A quick list's whole answer as bytes: the kept one if there is one, otherwise worked out now and kept."""
            key = (path, body)
            b = cache.get(key)
            if b is not None:
                return b
            from sdmmodern import search as S
            with cache.keylock(key):
                b = cache.get(key)
                if b is None:
                    with app.lock:
                        st = app.store
                        if path == '/api/best-speeds':
                            out = S.best_speeds(st, two_yo=False, three_yo=False, graded=False, min_speed=0)
                        elif path == '/api/owner-rankings':
                            out = S.owner_rankings(st)
                        elif path == '/api/stakes-year':
                            out = S.stakes_this_year(st)
                        else:
                            out = S.first_time_starters(st)
                    b = json.dumps(out).encode()
                    cache.put(key, b)
            return b

        def _home(self):
            """The home page's lists: the first 8 of the best speeds and of the trainer rankings, and the counts on the
            quick list menu. Worked out once from the kept list answers and kept; a new database restarts the app."""
            has_ch = cache.get(('/api/owner-changes', CHANGES_BODY)) is not None
            b = HOME.get('b')
            if b is None or (has_ch and not HOME.get('ch')):
                try:
                    spd = json.loads(self._list_answer('/api/best-speeds', SPEEDS_BODY))
                    own = json.loads(self._list_answer('/api/owner-rankings', b'{}'))
                    stk = json.loads(self._list_answer('/api/stakes-year', b'{}'))
                    deb = json.loads(self._list_answer('/api/first-time-starters', b'{}'))
                except Exception as e:
                    return self._deny(503, 'The lists are still being worked out. Try again in a minute.' if 'interrupt' in str(e) else 'The lists did not load.')
                s, o, g, d = spd.get('speeds') or {}, own.get('owners') or {}, stk.get('graded') or {}, deb.get('debuts') or {}
                dt = ((d.get('stats') or {}).get('total') or {})
                out = dict(speeds=dict((k, s.get(k)) for k in ('first_date', 'last_date', 'top', 'horses', 'days')) | {'rows': spd.get('rows', [])[:8]},
                           rankings=dict((k, o.get(k)) for k in ('year', 'count', 'min_starts', 'first_date', 'last_date', 'rated', 'rating_min')) | {'rows': _top_rated(own.get('rows', []))},
                           stakes=dict(year=g.get('year'), races=g.get('races')),
                           debuts=dict(year=d.get('year'), count=d.get('count'), wins=dt.get('wins'), debuts=dt.get('debuts')))
                ch = cache.get(('/api/owner-changes', CHANGES_BODY))
                if ch is not None:
                    c = json.loads(ch).get('changes') or {}
                    out['changes'] = dict(year=c.get('year'), pairs=c.get('pairs'))
                b = HOME['b'] = json.dumps(out).encode()
                HOME['ch'] = 'changes' in out          # worked out once more when the new-trainer list is ready
            return self._send(b)

        def _sdc_file(self, name):
            """One of the listed files of the racing pages. Anything else, including '..', a backslash or an encoded
            character, is refused before the name is looked up."""
            if '..' in name or '%' in name or '\\' in name or '//' in name or name.startswith('/'):
                return self._deny(400, 'bad file name')
            ctype = SDC_FILES.get(name)
            if ctype is None:
                return self._deny(404, 'not available in the demo')
            # A few small fixed files, read once and kept: they do not count against the visitor's request limit,
            # which a page view (page, style, script and fonts) would otherwise use up eight times faster.
            b = SDC_CACHE.get(name)
            if b is None:
                try:
                    with open(os.path.join(SDC_DIR, *name.split('/')), 'rb') as f:
                        b = f.read()
                except OSError:
                    return self._deny(404, 'not available in the demo')
                if name == 'sdc.js':                    # this site's name, and whether the Sim Registry is here
                    b = re.sub(rb'/\*SITE\*/.*?/\*/SITE\*/', lambda m: b'/*SITE*/' + site_json + b'/*/SITE*/', b, count=1)
                SDC_CACHE[name] = b
            return self._send(b, ctype=ctype)

        def _registry(self, path):
            from urllib.parse import urlparse, parse_qs
            if not HAS_REGISTRY:                    # a copy without the Sim Registry (Sim Data Manager): its addresses don't exist here
                return self._deny(404, 'The Sim Registry is not part of this site.')
            from sdmmodern import registry as RG
            if path in ('/family', '/breeding'):    # the old addresses: shared links still work (the browser keeps any #sire=)
                q = urlparse(self.path).query
                self.send_response(301)
                self.send_header('Location', ('/registry' if path == '/family' else '/registry/sires') + ('?' + q if q else ''))
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if path in REG_PAGES:
                try:
                    page = REG_PAGES[path]          # the new look; the old pages stay at .../classic until Jef has checked the new ones
                    folder = SDC_DIR if page in ('registry.html', 'sires.html') else os.path.join(ROOT, 'sdmmodern', 'static')
                    return self._send(open(os.path.join(folder, page), 'rb').read(), ctype='text/html; charset=utf-8')
                except OSError:
                    return self._deny(500, 'page missing')
            reg = getattr(app, 'registry', None)
            if reg is None:
                return self._deny(503, 'The horse registry is not loaded on this copy.')
            qs = parse_qs(urlparse(self.path).query)
            one = lambda k, d='': (qs.get(k) or [d])[0][:40]
            num = lambda k: int(one(k)) if one(k).isdigit() else None
            if path == '/api/sires':
                return self._send({'rows': reg.sire_search(one('q'))})
            if path in ('/api/reg-sire', '/api/offspring', '/api/cross'):
                if not reg.ready():
                    return self._deny(503, 'The breeding numbers are still being worked out. That takes about a minute after each restart; try again shortly.')
                with app.lock:
                    if path == '/api/reg-sire':
                        out = reg.sire_page(app.store.db, num('id') or -1)
                    elif path == '/api/offspring':
                        out = reg.offspring(app.store.db, num('id') or -1, one('role', 's'), one('sort', 'best'), num('page') or 0, num('from'), num('to'))
                    else:
                        if not (num('s') or num('ds') or num('dds')):
                            return self._deny(400, 'Pick at least one sire.')
                        out = reg.cross(app.store.db, num('s'), num('ds'), num('dds'), num('from'), num('to'), one('sort', 'best'), num('page') or 0)
                if out is None:
                    return self._deny(404, 'That sire is not in the registry.')
                return self._send(out)
            if path == '/api/reg-suggest':
                return self._send(reg.suggest((qs.get('q') or [''])[0][:60]))
            if path == '/api/reg-search':
                q = (qs.get('q') or [''])[0][:60]
                rows = reg.search(q)
                return self._send({'rows': [dict(lid=h['lid'], name=h['name'], born=h['born'], sire=h['sire'], dsire=h['dsire']) for h in rows]})
            lid = RG.lid_from_any((qs.get('id') or [''])[0][:20])
            if not lid:
                return self._deny(400, 'Give a horse ID.')
            with app.lock:
                fam = reg.family(app.store.db, lid)
            if fam is None:
                return self._deny(404, 'That horse is not in the registry.')
            return self._send(fam)

        def do_POST(self):
            path = self._guard(POST_OK)
            if path is None:
                return
            try:
                n = int(self.headers.get('Content-Length') or 0)
            except ValueError:
                n = -1
            if n < 0 or n > MAX_BODY_BY_PATH.get(path, MAX_BODY):
                return self._deny(413, 'request too large')
            if path not in CACHE_PATHS or n > 400:
                return super().do_POST()
            body = self.rfile.read(n) if n else b''
            key = (path, body)
            hit = cache.get(key)
            if hit is None:
                with cache.keylock(key):                 # two visitors asking at once: one works, the other waits for the answer
                    hit = cache.get(key)
                    if hit is None:
                        self.rfile = io.BytesIO(body)
                        self._capkey = key
                        return super().do_POST()
            return super()._send(hit)

        def _send(self, obj, code=200, ctype='application/json'):
            b = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
            k = getattr(self, '_capkey', None)
            if k and code == 200:
                cache.put(k, b)
            return super()._send(b, code, ctype)

        def do_PUT(self):
            self._deny(405, 'not allowed')
        do_DELETE = do_PATCH = do_PUT
    return G


def build_changes(app):
    """The new-trainer list needs a table of every change of trainer. Building it reads every runner and takes longer
    than a visitor's request may run, so it is built here once after start, holding the app's lock with no time limit.
    Visitors wait for it only if they ask for something in those seconds."""
    from sdmmodern import search as S
    t0 = time.time()
    try:
        with app.lock._l:
            built = S._oc_ensure(app.store)
        log('trainer changes', 'built %.1fs' % (time.time() - t0) if built else 'already current')
    except Exception as e:
        log('trainer changes not built:', type(e).__name__, str(e)[:120])


def warm_up(port, app=None):
    """Asks for the slow list pages once after start, so the first visitor does not wait for them."""
    import urllib.request
    time.sleep(5)
    if app is not None:
        build_changes(app)
    for path, body in WARM:
        t0 = time.time()
        try:
            req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=body, headers={'Content-Type': 'application/json'})
            urllib.request.urlopen(req, timeout=120).read()
            log('warmed', path, '%.1fs' % (time.time() - t0))
        except Exception as e:
            log('warm-up skipped', path, type(e).__name__)
    try:                                    # this year's champions, built in the background on their own connection
        urllib.request.urlopen('http://127.0.0.1:%d/api/champions' % port, timeout=30).read()
    except Exception as e:
        log('warm-up skipped /api/champions', type(e).__name__)
    try:
        urllib.request.urlopen('http://127.0.0.1:%d/api/home' % port, timeout=120).read()
    except Exception as e:
        log('warm-up skipped /api/home', type(e).__name__)


def start(bind='0.0.0.0', port=None, warm=True):
    """Starts the read-only app and returns its server (not yet serving). Sim Data Center calls this with 127.0.0.1."""
    from sdmmodern.store import Store, week_to_date
    from sdmmodern import server as SV
    from sdmmodern import viewer as VW
    os.environ.setdefault('SDM_HOSTED', '1')            # the residency portal then needs SDM_RESIDENCY_KEY to accept uploads
    port = int(os.environ.get('PORT', '8080')) if port is None else port
    data_dir = os.environ.get('DATA_DIR', os.path.join(ROOT, 'data'))
    db = ensure_db(data_dir, os.environ.get('DB_URL', DEFAULT_URL))
    store = Store(db)
    VW.use_store(store)
    app = SV.App(store)
    tl = TimedLock(None)
    app.lock = tl
    store.db.set_progress_handler(lambda: 1 if tl.deadline and time.time() > tl.deadline else 0, 20000)
    label = os.environ.get('DEMO_LABEL', 'Demo: 2026 races only. Read-only.')
    if os.environ.get('AUTO_UPDATE') == '1':
        threading.Thread(target=updater_loop, args=(os.environ.get('DB_URL', DEFAULT_URL), data_dir), daemon=True).start()
    app.registry = None
    src = os.environ.get('REGISTRY_FILE', os.path.join(ROOT, 'registry', 'registry.tsv.xz'))
    try:
        if not HAS_REGISTRY:
            raise LookupError('no registry on this copy')
        from sdmmodern import registry as RG
        path = RG.ensure(src, data_dir, log)
        if path:
            aw, ad = store.anchor()
            app.registry = RG.Registry(path, store, lambda w: week_to_date(w, aw, ad))

            def stats_job(reg=app.registry):
                try:
                    st = os.stat(db)
                    reg.stats_path = RG.build_stats(db, os.path.join(data_dir, 'racestats.db'), '%d|%d|%s' % (st.st_size, int(st.st_mtime), RG.VERSION), log)
                except Exception as e:
                    log('race totals not built:', type(e).__name__, str(e)[:120])
            threading.Thread(target=stats_job, daemon=True).start()
    except LookupError:
        pass
    except Exception as e:
        log('registry not loaded:', type(e).__name__, str(e)[:120])
    srv = ThreadingHTTPServer((bind, port), build_handler(app, label, Limiter(), AnswerCache()))
    srv.daemon_threads = True
    if warm:
        threading.Thread(target=warm_up, args=(srv.server_address[1], app), daemon=True).start()
    log('listening on port', srv.server_address[1])
    return srv


def main():
    start().serve_forever()


if __name__ == '__main__':
    main()

