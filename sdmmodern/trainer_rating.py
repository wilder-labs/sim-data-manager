"""Trainer rating: Trainer of the Week, last 4 weeks and Trainer of the Year for a residency.

The same rating the Orphans Racing site shows on its Tote and member pages, worked out here from the race database so
every residency gets it. Out of 100, and every part is per start, so more entries alone never raise a rating:

  Wins compared to expected      28   a runner in an N-horse race wins 1 time in N by chance, so a win in a 4-horse race
                                      counts about a third as much as a win in a 12-horse race
  In the money compared to exp.  22   same idea: 3 in N for a top-3 finish, counted only in fields of 4 or more
  Stakes points per start        16   G1 win 5, G2 3, G3 2, other stakes 1
  $ per start                    14   log scale; earnings above 5x the club average per start don't count
  Top 5 compared to expected     14   5 in N, counted only in fields of 6 or more

A field of 5 or fewer puts every runner in the top 5, so those starts say nothing about the trainer and are left out
of the top-5 part (and fields of 3 or fewer out of the top-3 part). Wins count in every field.
  Starts credit                   6   log scale: nothing at 10 starts a week, full marks at 100 a week

Small samples are pulled toward average before scoring, and every part sits on a fixed scale (set from the 2026 season),
so one member entering or dropping out never moves anyone else. Members need 10 starts a week on average to be rated.
Written Nov 28, 2026. Reads the local database and roster only.
"""
import datetime, math
from . import residency as RS
from . import residency_portal as P

WEIGHTS = dict(win=28, itm=22, stakes=16, eps=14, top5=14, vol=6)
LABELS = dict(win='Wins vs expected', itm='In the money vs expected', stakes='Stakes per start', eps='$ per start', top5='Top 5 vs expected', vol='Starts credit')
# fixed scales from the 2026 season: (low, high) maps to 0..1
SCALE = dict(win=(0.6, 1.8), itm=(0.8, 1.4), top5=(0.85, 1.35), eps=(3.66477, 4.08173), sp=(0.0, 0.045))
PULL = dict(win=5.0, itm=10.0, top5=15.0)       # expected finishes of average luck added before dividing
CLUB_EPS, EARN_CAP, EVEN_EPS = 8194.32, 5, 15   # $ per start: club average, cap as a multiple of it, starts of average added
CLUB_SP, EVEN_SP = 0.0187, 150                  # stakes points per start: club average, starts of average added
SPW = {'GI': 5, 'G1': 5, 'G2': 3, 'G3': 2, 'Stk': 1}
V_LO, V_HI, MIN_WEEK = 10, 100, 10


def tally(store, roster, d_from, d_to):
    """Per member: starts, wins, top-3 and top-5 finishes, the same expected from field sizes, earnings, stakes points.
    Entries count for a stable only on days it belonged to the member (Joined and Left dates)."""
    d0, d1 = P._date(d_from, 'From'), P._date(d_to, 'To')
    w0, w1 = P.week_of(store, d0), P.week_of(store, d1)
    db = store.db
    stables = [dict(s, member_key=s.get('member_key') or RS.norm_key(s['member'])) for s in roster.get('stables', [])]
    keys = {s['key'] for s in stables}
    key_of_id = P.key_of_ids(store, keys)
    lines = {}
    for s in stables:
        lines.setdefault(s['key'], []).append(s)
    out = {}
    for s in stables:
        out.setdefault(s['member_key'], dict(name=s['member'], stables=set(), starts=0, w=0, p=0, s=0, t5=0, i3=0, ni=0, n5=0, xw=0.0, xi=0.0, x5=0.0,
                                             earn=0.0, sp=0, g1=0, g2=0, g3=0, stk=0, small=0))['stables'].add(s['key'])
    ids = sorted(key_of_id)
    _days = {}
    for i in range(0, len(ids), 400):
        part = ids[i:i + 400]
        sql = (('SELECT e.owner_id, e.week, e.fin, r.restr, r.size, e.earn FROM entries e JOIN races r ON r.racenum = e.racenum '
                'WHERE ' + P.owner_in(w0, w1) + ' AND e.week BETWEEN ? AND ?') % ','.join('?' * len(part)))
        for oid, wk, fin, restr, size, earn in db.execute(sql, part + P.span_args(w0, w1) + [w0, w1]):
            day = _days.get(wk) or _days.setdefault(wk, P.date_of(store, wk).isoformat())
            seen = set()
            for k in key_of_id[oid]:
                line = next((x for x in lines[k] if (not x['joined'] or x['joined'] <= day) and (not x['left'] or day <= x['left'])), None)
                if line is None or line['member_key'] in seen:
                    continue
                seen.add(line['member_key'])
                a = out[line['member_key']]
                n = max(1, int(size or 1))
                a['starts'] += 1
                a['xw'] += 1.0 / n
                if n > 3:
                    a['ni'] += 1
                    a['xi'] += 3.0 / n
                if n > 5:
                    a['n5'] += 1
                    a['x5'] += 5.0 / n
                a['earn'] += earn or 0
                if n <= 5:
                    a['small'] += 1
                if not fin or fin < 1:
                    continue
                if fin <= 3 and n > 3:
                    a['i3'] += 1
                if fin <= 5 and n > 5:
                    a['t5'] += 1
                if fin == 1:
                    a['w'] += 1
                    if restr in SPW:
                        a['sp'] += SPW[restr]
                        a[{'GI': 'g1', 'G1': 'g1', 'G2': 'g2', 'G3': 'g3', 'Stk': 'stk'}[restr]] += 1
                elif fin == 2:
                    a['p'] += 1
                elif fin == 3:
                    a['s'] += 1
    return out


def _clip(x):
    return max(0.0, min(1.0, x))


RESIDENCY = dict(weights=WEIGHTS, scale=SCALE, club_eps=CLUB_EPS, club_sp=CLUB_SP, min_week=MIN_WEEK)

# The same rating for every trainer in the game (Trainer Rankings list). Scales set from the whole 2026 game (through
# Nov 29): every non-computer trainer with 95 or more starts, low end near the 1st percentile and high end near the best
# trainer, so the top of the list spreads out instead of tying at 100. Fixed, so a 2027
# rating reads the same as a 2026 one. No starts credit (every part is per start), and the start mark is 2 a week,
# since one game stable runs far fewer races than a residency member with dozens of stables.
GAME_WEIGHTS = dict(win=30, itm=23, stakes=17, eps=15, top5=15)
GAME_SCALE = dict(win=(0.4, 2.4), itm=(0.5, 1.55), top5=(0.55, 1.4), eps=(3.2, 4.4), sp=(0.004, 0.06))
GAME = dict(weights=GAME_WEIGHTS, scale=GAME_SCALE, club_eps=6092.0, club_sp=0.0108, min_week=2)


def score(a, weeks, cfg=None):
    """Rating out of 100 and each part out of 100, or (None, None) when under the start mark.
    cfg: RESIDENCY (default) or GAME."""
    cfg = cfg or RESIDENCY
    W, SC, ceps, csp = cfg['weights'], cfg['scale'], cfg['club_eps'], cfg['club_sp']
    n = a['starts']
    if n < round(cfg['min_week'] * weeks) or n == 0:
        return None, None
    ae = dict(win=(a['w'] + PULL['win']) / (a['xw'] + PULL['win']),
              itm=(a['i3'] + PULL['itm']) / (a['xi'] + PULL['itm']),
              top5=(a['t5'] + PULL['top5']) / (a['x5'] + PULL['top5']))
    earn = min(a['earn'], EARN_CAP * ceps * n)
    eps = math.log10(max(1.0, (earn + EVEN_EPS * ceps) / (n + EVEN_EPS)))
    sp = (a['sp'] + EVEN_SP * csp) / (n + EVEN_SP)
    sc = lambda v, k: _clip((v - SC[k][0]) / (SC[k][1] - SC[k][0]))
    parts = dict(win=sc(ae['win'], 'win'), itm=sc(ae['itm'], 'itm'), top5=sc(ae['top5'], 'top5'), eps=sc(eps, 'eps'), stakes=sc(sp, 'sp'),
                 vol=_clip(math.log(max(n / weeks, 1e-9) / V_LO) / math.log(float(V_HI) / V_LO)))
    total = sum(W[k] * parts[k] for k in W)
    return round(total, 1), {k: int(round(100 * parts[k])) for k in W}


def board(store, roster, d_from, d_to):
    """The rating for a date range, best first. Members under the start mark follow, unrated."""
    d0, d1 = P._date(d_from, 'From'), P._date(d_to, 'To')
    if d1 < d0:
        raise P.PortalError('The To date is before the From date.')
    days = (d1 - d0).days + 1
    if days > 400:
        raise P.PortalError('Pick a range of 400 days or less.')
    weeks = max(1.0, round(days / 7.0, 1))
    rows = []
    for k, a in tally(store, roster, d0.isoformat(), d1.isoformat()).items():
        r, parts = score(a, weeks)
        n, ni, n5 = a['starts'], a['ni'], a['n5']
        rows.append(dict(name=a['name'], stables=len(a['stables']), starts=n, wins=a['w'], seconds=a['p'], thirds=a['s'], top5=a['t5'], top5_starts=n5, itm_starts=ni,
                         exp_wins=round(a['xw'], 2), exp_itm=round(a['xi'], 2), exp_top5=round(a['x5'], 2),
                         win_pct=round(100.0 * a['w'] / n, 1) if n else 0.0, exp_win_pct=round(100.0 * a['xw'] / n, 1) if n else 0.0,
                         itm_pct=round(100.0 * a['i3'] / ni, 1) if ni else 0.0, exp_itm_pct=round(100.0 * a['xi'] / ni, 1) if ni else 0.0,
                         win_vs_exp=round(a['w'] / a['xw'], 2) if a['xw'] else None, itm_vs_exp=round(a['i3'] / a['xi'], 2) if a['xi'] else None, top5_vs_exp=round(a['t5'] / a['x5'], 2) if a['x5'] else None,
                         avg_field=round(n / a['xw'], 1) if a['xw'] else None, small_field_pct=round(100.0 * a['small'] / n, 1) if n else 0.0,
                         earnings=int(round(a['earn'])), stakes_points=a['sp'], g1=a['g1'], g2=a['g2'], g3=a['g3'], stk=a['stk'],
                         rating=r, parts=parts))
    rated = sorted((r for r in rows if r['rating'] is not None), key=lambda r: (-r['rating'], -r['wins'], r['name'].lower()))
    for i, r in enumerate(rated):
        r['rank'] = i + 1
    rest = sorted((r for r in rows if r['rating'] is None), key=lambda r: (-r['starts'], r['name'].lower()))
    for r in rest:
        r['rank'] = None
    return dict(format=1, code=roster.get('code'), residency=roster.get('residency', ''),
                period={'from': d0.isoformat(), 'to': d1.isoformat(), 'days': days}, weeks=weeks, min_starts=int(round(MIN_WEEK * weeks)),
                weights=WEIGHTS, labels=LABELS, generated_at=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                rows=rated + rest)


def title_for(days):
    return 'Trainer of the Week' if days <= 8 else 'Trainer of the Year' if days >= 180 else 'Trainer rating'


def site_inner(data):
    """Returns (title, sub, body html) for the Trainer Rating tab of the leaderboard site."""
    X = P._X
    days = data['period']['days']
    title = title_for(days)
    sub = '%s to %s (%d days) &middot; %d+ starts to qualify &middot; rated per start, with wins and places weighed against field size' % (
        P._md(P._date(data['period']['from'], 'From')), P._md(P._date(data['period']['to'], 'To')), days, data['min_starts'])
    rated = [r for r in data['rows'] if r['rating'] is not None]
    if not rated:
        return title, sub, '<div class="none">No member has enough starts in these dates yet (%d needed).</div>' % data['min_starts']
    w = data['weights']

    def row(r):
        comp = ''.join('<div><div class="k"><span>%s</span><span>%d%%</span></div><div class="meter"><i style="width:%d%%"></i></div></div>'
                       % (X(data['labels'][k]), w[k], r['parts'][k]) for k in w)
        return ('<details class="pd"><summary><div><div class="pn">%d</div></div><div style="min-width:0"><div class="pnm">%s</div>'
                '<div class="rec">%d %s &middot; %d-%d-%d from %d starts &middot; %s%% wins (%s%% expected) &middot; average field %s</div></div>'
                '<div class="prt"><b>%.1f</b><span>rating</span></div></summary><div class="comp">%s</div></details>'
                % (r['rank'], X(r['name']), r['stables'], 'stable' if r['stables'] == 1 else 'stables', r['wins'], r['seconds'], r['thirds'], r['starts'],
                   '%.1f' % r['win_pct'], '%.1f' % r['exp_win_pct'], r['avg_field'] if r['avg_field'] else '-', r['rating'], comp))
    unrated = [r for r in data['rows'] if r['rating'] is None and r['starts']]
    rest = ''.join('<tr><td><span class="who" style="font-size:19px">%s</span></td><td>%d</td><td>%d-%d-%d</td></tr>' % (X(r['name']), r['starts'], r['wins'], r['seconds'], r['thirds']) for r in unrated)
    wt = ''.join('<tr><td>%s</td><td>%d%%</td></tr>' % (X(data['labels'][k]), w[k]) for k in w)
    algo = ('<details class="algo"><summary>How the rating works</summary><p>Every part is per start, so more entries alone never raise a rating. '
            'Wins, top-3 and top-5 finishes are weighed against field size: a runner in an N-horse race wins 1 time in N by chance, so a win in a '
            '4-horse race counts about a third as much as a win in a 12-horse race. Top-5 finishes only count in fields of 6 or more, and '
            'top-3 finishes in fields of 4 or more, since a smaller field puts every runner there. Stakes points are 5 for a G1 win, 3 for a G2, 2 for a G3 and 1 '
            'for other stakes. Small samples are pulled toward average, and every part sits on a fixed scale, so one member entering or dropping out '
            'never moves anyone else.</p><table><thead><tr><th>Part</th><th>Weight</th></tr></thead><tbody>%s</tbody></table></details>' % wt)
    body = ('<div class="poll">' + ''.join(row(r) for r in rated) + '</div>'
            + (('<div class="votes">Under the start mark</div><div class="scroll"><table class="also"><thead><tr><th>Member</th><th>Starts</th><th>W-P-S</th></tr></thead><tbody>%s</tbody></table></div>' % rest) if rest else '')
            + algo)
    return title, sub, body
