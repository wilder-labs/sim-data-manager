"""The public leaderboard site: one link, tabs across the top, real numbers from the database.

Tabs: The Tote, Trainer Rating, Claiming Poll, Top 10 Poll, Stakes Room, Claiming Crown, Member Cards, Week in the Books.
Every tab is its own page with plain links (no script except the Tote's row-open). Look, dates and sort come from the link.
Nothing here contacts any other server. Called from residency_portal.live_page.
"""
import datetime, math, re
from . import residency as RS
from . import residency_portal as P
from . import trainer_rating as TR

_X = P._X
TABS = (('tote', 'The Tote'), ('rating', 'Trainer Rating'), ('poll', 'Claiming Poll'), ('top10', 'Top 10 Poll'), ('stakes', 'Stakes Room'),
        ('crown', 'Claiming Crown'), ('cards', 'Member Cards'), ('week', 'Week in the Books'))
SITE_BOARDS = tuple(k for k, _ in TABS)
GRADES = ('All', 'G1', 'G2', 'G3', 'Stk')
CROWN_SORTS = ('itm', 'win', 'w')
CROWN_NAMES = {'itm': 'ITM %', 'win': 'Win %', 'w': 'Wins'}
RANGE_NAMES = (('latest', 'Newest week'), ('this_week', 'This week'), ('last_4', 'Last 4 weeks'), ('season', 'Season'))
LOOK_NAMES = (('auto', 'Auto'), ('dark', 'Dark'), ('light', 'Light'), ('paper', 'Paper'))
TIER_GOLD, TIER_SILVER = 70, 60
FEED_MAX = 100

# ---------------------------------------------------------------- look (SDC: Daylight in light mode, Night in dark mode)
_L = ('--bg:#F3F5FA;--panel:#fff;--card:#fff;--band:#F4F7FD;--ink:#0E1628;--ink2:#3A4558;--mute:#586273;--line:#E3E9F7;--cardline:#E1E7F4;'
      '--accent:#3B6BE3;--accent2:#7C5CE6;--good:#1D4ED8;--num:#173B9E;--led:#173B9E;--w:#173B9E;--pl:#5B7BD0;--sh:#7C5CE6;--warn:#9a6200;'
      '--track:#E3E9F7;--segbg:#fff;--segline:#DCE4F5;--segon:linear-gradient(90deg,#173B9E,#3B6BE3);--segonink:#fff;'
      '--hero:radial-gradient(1000px 420px at 90% 0%,rgba(124,92,230,.16),transparent 65%),radial-gradient(900px 400px at 0% 100%,rgba(59,107,227,.14),transparent 60%),linear-gradient(180deg,#F5F8FF,#E9EFFF);'
      '--heroink:#0E1628;--herosub:#3A4558;--herosh:0 18px 30px -24px rgba(23,59,158,.45);--tick:#0E1628;--lnum:#0E1628;--chnum:#F1F5FF;'
      '--sh1:0 1px 0 rgba(255,255,255,.9) inset,0 14px 32px -18px rgba(23,59,158,.38),0 2px 4px rgba(23,59,158,.05);--input:#fff;color-scheme:light;')
_D = ('--bg:#0E141E;--panel:#172238;--card:linear-gradient(180deg,#1E2A44,#172238);--band:rgba(255,255,255,.035);--ink:#F1F4F9;--ink2:#C9D3E6;--mute:#9AA5B6;--line:#2A3650;--cardline:#2A3650;'
      '--accent:#5B86EC;--accent2:#9B85F0;--good:#A9C0F5;--num:#C9D8FA;--led:#A9C0F5;--w:#A9C0F5;--pl:#7F9BE0;--sh:#C3B4F7;--warn:#f0b24b;'
      '--track:#2A3650;--segbg:rgba(255,255,255,.08);--segline:rgba(255,255,255,.2);--segon:#fff;--segonink:#0B1324;'
      '--hero:radial-gradient(900px 360px at 82% -10%,rgba(76,124,240,.45),transparent 60%),radial-gradient(600px 300px at 8% 120%,rgba(30,128,96,.22),transparent 60%),repeating-linear-gradient(115deg,rgba(255,255,255,.035) 0 2px,transparent 2px 46px),linear-gradient(160deg,#0B1324,#172A55);'
      '--heroink:#fff;--herosub:#C9D3E6;--herosh:none;--tick:#06101F;--lnum:#0B1324;--chnum:rgba(255,255,255,.05);'
      '--sh1:0 18px 40px -14px rgba(0,0,0,.55),0 0 0 1px rgba(255,255,255,.03) inset;--input:#101828;color-scheme:dark;')

NEW_CSS = (
    P.FONTS_CSS + ':root{' + _L + '}'
    '@media (prefers-color-scheme:dark){html[data-look="auto"]{' + _D + '}}html[data-look="dark"]{' + _D + '}'
    '*,*::before,*::after{box-sizing:border-box}html{-webkit-text-size-adjust:100%}'
    "body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 'Fira Sans',system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}"
    'h1,h2,h3,p{margin:0}a{color:inherit}ul{list-style:none;margin:0;padding:0}'
    '.wrap{width:min(1280px,calc(100% - 64px));margin:0 auto}'
    '.hero{background:var(--hero);color:var(--heroink);border-radius:0 0 40px 40px;box-shadow:var(--herosh);padding:20px 0 26px}'
    '.hero.lift{padding-bottom:84px}'
    '.toprow{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 20px}'
    '.brand{display:flex;align-items:center;gap:12px;text-decoration:none}'
    '.mono{width:40px;height:40px;border-radius:11px;display:grid;place-items:center;font-weight:800;font-size:15px;color:#fff;background:linear-gradient(135deg,#173B9E,#5B3FC4);box-shadow:0 6px 14px -6px rgba(23,59,158,.6)}'
    '.brand b{display:block;font-size:16px;font-weight:700;line-height:1.2}.brand div span{display:block;font-size:12.5px;color:var(--herosub)}'
    '.ctls{display:flex;flex-wrap:wrap;align-items:center;gap:10px}'
    '.seg{display:inline-flex;flex-wrap:wrap;padding:3px;border-radius:10px;gap:2px;background:var(--segbg);box-shadow:0 1px 2px rgba(23,59,158,.1),0 0 0 1px var(--segline)}'
    '.seg a{display:inline-flex;align-items:center;height:30px;padding:0 12px;border-radius:8px;font-size:13px;font-weight:600;color:var(--ink2);text-decoration:none;white-space:nowrap}'
    '.seg a:hover{color:var(--ink)}.seg a[aria-current]{background:var(--segon);color:var(--segonink)}'
    '.hero .seg a{color:var(--herosub)}.hero .seg a[aria-current]{color:var(--segonink)}'
    '.titlerow{margin-top:26px}.titlerow h1{font-size:56px;line-height:1;font-weight:800;letter-spacing:-.035em}'
    '.titlerow p{font-size:15px;margin-top:10px;color:var(--herosub);max-width:900px}'
    'nav.tabs{display:flex;flex-wrap:wrap;gap:2px;margin-top:18px}'
    'nav.tabs a{display:inline-flex;align-items:center;height:42px;padding:0 13px;font-size:14px;font-weight:600;color:var(--herosub);text-decoration:none;border-bottom:3px solid transparent;white-space:nowrap}'
    'nav.tabs a:hover{color:var(--heroink)}nav.tabs a[aria-current]{color:var(--heroink);border-bottom-color:var(--accent);font-weight:700}'
    'form.dates{display:flex;flex-wrap:wrap;align-items:center;gap:6px;font-size:12.5px;color:var(--herosub)}'
    'form.dates input{font:500 13px inherit;font-family:inherit;color:var(--ink);background:var(--input);border:1px solid var(--segline);border-radius:8px;height:32px;padding:0 8px}'
    'form.dates button{font:600 13px inherit;font-family:inherit;height:32px;padding:0 12px;border-radius:8px;border:0;background:var(--segon);color:var(--segonink);cursor:pointer}'
    '.ticker{display:flex;margin-top:18px;border-radius:14px;overflow:hidden;background:var(--tick);color:#fff;box-shadow:0 14px 28px -16px rgba(14,22,40,.6)}'
    '.ticker .tk-l{display:flex;flex-direction:column;justify-content:center;padding:10px 18px;min-width:140px;background:linear-gradient(135deg,#1D4ED8,#5B3FC4)}'
    '.ticker ul{display:flex;flex:1;min-width:0;overflow-x:auto}.ticker li{flex:1 1 auto;padding:10px 16px;display:flex;flex-direction:column;justify-content:center;white-space:nowrap}'
    '.ticker li+li{border-left:1px solid rgba(255,255,255,.12)}.ticker .lab{font-size:10.5px;color:#A9B8D9}.tk-l .lab{color:#DCE4FF}'
    '.ticker b{font-size:15px;font-weight:700}.ticker b small{font-size:12.5px;font-weight:600;color:#C9D3E6}'
    '.lab{font-size:11.5px;font-weight:600;letter-spacing:.08em;text-transform:uppercase}'
    'main.wrap{padding:28px 0 40px}main.wrap.up{padding-top:0}'
    '.card{background:var(--card);border:1px solid var(--cardline);border-radius:16px;box-shadow:var(--sh1)}'
    '.mute{color:var(--mute)}.ink2{color:var(--ink2)}'
    'h2.sec{font-size:24px;font-weight:800;letter-spacing:-.02em}h2.sec::after{content:"";display:block;width:44px;height:4px;border-radius:2px;margin-top:10px;background:linear-gradient(90deg,var(--accent),var(--accent2))}'
    '.bhead{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:10px 20px;margin:40px 0 16px}.bhead p{font-size:13.5px;color:var(--mute)}'
    # movement marks
    '.up,.dn,.eq,.nw{display:inline-flex;align-items:center;gap:4px;font-weight:700;font-size:13px;white-space:nowrap}'
    '.up::before{content:"";border-left:5px solid transparent;border-right:5px solid transparent;border-bottom:7px solid currentColor}'
    '.dn::before{content:"";border-left:5px solid transparent;border-right:5px solid transparent;border-top:7px solid currentColor}'
    '.eq::before{content:"";width:9px;height:2.5px;background:currentColor;border-radius:2px}'
    '.nw{font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;border:1.5px solid currentColor;border-radius:5px;padding:0 5px;line-height:16px}'
    '.up{color:var(--good)}.dn{color:var(--ink2)}.eq{color:var(--mute)}.nw{color:var(--num)}'
    # spotlight
    '.spot{display:grid;grid-template-columns:1.7fr 1fr;gap:20px;margin-top:-58px;position:relative;z-index:2}'
    '.leader{display:grid;grid-template-columns:150px 1fr;overflow:hidden}'
    '.lnum{background:var(--lnum);color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:20px 8px;gap:6px;border-right:6px solid var(--accent)}'
    '.lnum .lab{color:#A9B8D9}.lnum b{font-size:120px;line-height:.9;font-weight:800;letter-spacing:-.06em;background:linear-gradient(180deg,#fff 30%,#A9C0F5);-webkit-background-clip:text;background-clip:text;color:transparent}'
    '.lnum .eq,.lnum .dn{color:#C9D3E6}.lnum .up{color:#A9C0F5}.lnum .nw{color:#fff}.lnum small{font-size:12px;color:#C9D3E6}'
    '.lmain{padding:22px 26px 20px;min-width:0}.lhead{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-start;gap:12px 20px}'
    '.lhead h2{font-size:38px;font-weight:800;letter-spacing:-.03em;line-height:1.05;overflow-wrap:anywhere}.lhead p{font-size:13px;margin-top:4px;color:var(--mute)}'
    '.lpts{text-align:right}.lpts b{font-size:52px;line-height:1;font-weight:800;letter-spacing:-.035em;color:var(--num)}'
    '.lpts span{display:block;font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}.lpts p{font-size:13px;margin-top:6px;color:var(--ink2)}'
    'dl{margin:0}dd{margin:0}'
    '.lstats{display:grid;grid-template-columns:1.6fr 1fr .8fr 1.1fr 1.2fr;margin-top:18px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}'
    '.lstats>div{padding:11px 0 11px 14px}.lstats>div:first-child{padding-left:0}.lstats>div+div{border-left:1px solid var(--line)}'
    '.lstats dt{font-size:12px;color:var(--mute)}.lstats dd{font-size:19px;font-weight:800;letter-spacing:-.02em;margin-top:2px;white-space:nowrap}.lstats dd small{font-size:12px;font-weight:500;color:var(--mute)}'
    '.slab{font-size:12px;margin:14px 0 7px;color:var(--mute)}'
    '.spread{display:flex;height:12px;border-radius:6px;overflow:hidden;gap:2px;background:var(--track)}.spread i{display:block;height:100%}'
    '.sleg{display:flex;flex-wrap:wrap;gap:4px 14px;margin-top:8px;font-size:12px;color:var(--ink2)}.sleg li{display:flex;align-items:center;gap:5px}'
    '.sleg i{width:9px;height:9px;border-radius:2px;display:inline-block}.sleg b{color:var(--ink)}'
    '.f1{background:#173B9E}.f2{background:#3B6BE3}.f3{background:#8AA8F0}.f4{background:#B4BCCB}.f5{background:#C9CFDA}.f6{background:#D7DCE4}.f7{background:#E2E6EC}.f8{background:#ECEFF3}'
    'html[data-look="dark"] .f1{background:#A9C0F5}html[data-look="dark"] .f2{background:#6F93EA}html[data-look="dark"] .f3{background:#4A6DC4}html[data-look="dark"] .f4{background:#5A6578}html[data-look="dark"] .f5{background:#4A5466}html[data-look="dark"] .f6{background:#3D4657}html[data-look="dark"] .f7{background:#343C4C}html[data-look="dark"] .f8{background:#2C3342}'
    '@media (prefers-color-scheme:dark){html[data-look="auto"] .f1{background:#A9C0F5}html[data-look="auto"] .f2{background:#6F93EA}html[data-look="auto"] .f3{background:#4A6DC4}html[data-look="auto"] .f4{background:#5A6578}html[data-look="auto"] .f5{background:#4A5466}html[data-look="auto"] .f6{background:#3D4657}html[data-look="auto"] .f7{background:#343C4C}html[data-look="auto"] .f8{background:#2C3342}}'
    '.chasers{display:grid;grid-auto-rows:1fr;gap:20px}'
    '.chase{display:grid;grid-template-columns:76px 1fr;overflow:hidden}'
    '.cnum{display:grid;place-items:center;font-size:58px;font-weight:800;letter-spacing:-.05em;color:var(--num);background:var(--chnum);border-right:1px solid var(--line)}'
    '.cmain{padding:14px 18px;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 12px;align-content:center}'
    '.cmain h3{font-size:21px;font-weight:800;letter-spacing:-.02em;line-height:1.1;overflow-wrap:anywhere}.cmain p{font-size:12px;color:var(--mute)}'
    '.cpts{text-align:right}.cpts b{font-size:28px;font-weight:800;letter-spacing:-.03em;line-height:1;color:var(--num)}.cpts span{display:block;font-size:11px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}'
    '.cgap{grid-column:1/-1;font-size:13px;margin-top:4px;color:var(--ink2)}'
    '.cstats{grid-column:1/-1;display:grid;grid-template-columns:1.3fr 1fr .8fr .9fr;gap:8px;margin-top:6px;padding-top:9px;border-top:1px solid var(--line)}'
    '.cstats dt{font-size:11.5px;color:var(--mute)}.cstats dd{font-size:15px;font-weight:700;white-space:nowrap}'
    # trophy shelf
    '.shelf{padding:20px 22px 8px}.shelf h3{font-size:17px;font-weight:700}.shelf>p{font-size:13px;color:var(--mute);margin-top:3px}'
    '.trophies{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0 22px;margin-top:10px}'
    '.trophy{display:flex;gap:12px;align-items:center;padding:12px 0;border-top:1px solid var(--line);min-width:0}'
    '.ic{flex:none;width:40px;height:40px;border-radius:11px;display:grid;place-items:center;color:#fff;background:linear-gradient(135deg,#1D4ED8,#5B3FC4);box-shadow:0 6px 14px -8px rgba(23,59,158,.7)}'
    '.ic svg{width:20px;height:20px}.trophy div{min-width:0}.trophy small{display:block;font-size:12px;color:var(--mute)}'
    '.trophy b{display:block;font-size:15px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.trophy span{font-size:12.5px;color:var(--ink2)}'
    # tables
    '.tcard{overflow:hidden;padding:6px 8px 8px}.scroll{overflow-x:auto}'
    'table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}'
    'th{font-size:12px;font-weight:600;color:var(--mute);text-align:right;padding:10px;border-bottom:2px solid var(--accent);white-space:nowrap}'
    'td{padding:0 10px;height:56px;font-size:15px;text-align:right;white-space:nowrap}'
    'th:first-child,td:first-child{text-align:left}th.l,td.l{text-align:left}'
    'tbody tr:nth-child(even)>*{background:var(--band)}table.tote tbody tr.exp>*{background:var(--band)}'
    'table.tote tbody tr.row:nth-child(4n+3)>*{background:var(--band)}table.tote tbody tr.row:nth-child(4n+1)>*{background:transparent}'
    'tr.row{cursor:pointer}tr.row:hover>*{background:rgba(59,107,227,.07)!important}'
    '.rk{font-size:24px;font-weight:800;letter-spacing:-.03em;color:var(--num);text-align:center!important;width:52px}'
    '.nm b{display:block;font-size:15.5px;font-weight:700}.nm small{display:block;font-size:12px;color:var(--mute);line-height:1.2}'
    '.ptc b{font-size:18px;font-weight:800;color:var(--ink)}.pbar{display:block;height:5px;border-radius:3px;background:var(--track);margin-top:5px;width:120px;margin-left:auto;overflow:hidden}'
    '.pbar i{display:block;height:100%;border-radius:3px;background:linear-gradient(90deg,var(--accent),var(--accent2))}'
    '.strong{font-weight:700}.gd{color:var(--good);font-weight:700}'
    'tr.exp td{height:auto;text-align:left;white-space:normal;padding:14px 16px 18px}'
    '.exg{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px 22px}.exg .k{font-size:11.5px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}'
    '.exg .v{font-size:17px;font-weight:700}.exg .v small{font-size:12.5px;font-weight:500;color:var(--mute)}.trend{color:var(--accent)}'
    # points rules
    '.two{display:grid;grid-template-columns:1.5fr 1fr;gap:20px;margin-top:28px}.pad{padding:22px 24px}'
    '.pad h3{font-size:17px;font-weight:700}.pad>p{font-size:13px;color:var(--mute);margin-top:3px}'
    '.pts7{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px;margin-top:14px}'
    '.pts7>div{background:var(--band);border-radius:10px;padding:10px 4px 8px;text-align:center;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:118px}'
    '.pts7 i{display:block;width:16px;border-radius:4px 4px 2px 2px;background:linear-gradient(180deg,var(--accent),var(--num));min-height:3px}'
    '.pts7 b{font-size:20px;font-weight:800;margin-top:6px}.pts7 small{font-size:12px;color:var(--mute)}'
    '.rl{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin-top:14px;font-size:13px}.rl>b{width:110px}'
    '.chip{display:inline-block;padding:3px 9px;border-radius:7px;background:var(--band);border:1px solid var(--line);font-weight:600;font-size:12.5px}'
    '.work{font-size:13px;color:var(--ink2);margin-top:12px;line-height:1.7}.work b{color:var(--ink)}'
    '.legend li{display:grid;grid-template-columns:62px 1fr;gap:10px;align-items:center;font-size:13px;color:var(--ink2);padding:5px 0}'
    '.foot{color:var(--mute);font-size:12px;padding:22px 0 0}'
    '.none{padding:30px 18px;color:var(--mute)}'
    # other boards, same cards
    '.bd{margin-top:-58px;position:relative;z-index:2;overflow:hidden}.bd .bh{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;justify-content:space-between;padding:16px 18px;border-bottom:1px solid var(--line)}'
    '.bd .bh .sub{font-size:13px;color:var(--mute)}'
    '.poll details.pd{border-bottom:1px solid var(--line)}.poll details.pd:nth-child(even){background:var(--band)}'
    '.poll details.pd>summary{display:grid;grid-template-columns:72px minmax(0,1fr) 120px;gap:6px 16px;align-items:center;padding:14px 18px;cursor:pointer;list-style:none}'
    '.poll details.pd>summary::-webkit-details-marker{display:none}.poll details.pd>summary:hover{background:rgba(59,107,227,.07)}'
    '.pn{font-size:46px;line-height:.95;font-weight:800;letter-spacing:-.04em;color:var(--num);text-align:center}.pd .mv{display:flex;justify-content:center;margin-top:2px}'
    '.pnm{font-size:22px;font-weight:800;letter-spacing:-.02em;overflow-wrap:anywhere}.rec{color:var(--mute);font-size:13px;margin-top:3px}'
    '.prt{text-align:right}.prt b{display:block;font-size:34px;line-height:1;font-weight:800;letter-spacing:-.03em;color:var(--num)}.prt span{font-size:11px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}'
    '.badge{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:2px 8px;border-radius:6px;margin-left:8px;vertical-align:3px;background:linear-gradient(90deg,#173B9E,#3B6BE3);color:#fff}'
    '.comp{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px 18px;padding:2px 18px 18px 106px}'
    '.comp .k{display:flex;justify-content:space-between;font-size:12px;font-weight:600;color:var(--mute)}'
    '.meter{height:6px;background:var(--track);border-radius:3px;margin-top:5px;overflow:hidden}.meter i{display:block;height:100%;border-radius:3px;background:linear-gradient(90deg,var(--accent),var(--accent2))}'
    '.votes{padding:16px 18px 6px;font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}'
    '.call{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;padding:16px 18px;border-bottom:1px solid var(--line)}'
    '.call>div{border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:var(--band)}.call b{display:block;font-size:11.5px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}'
    '.call span{font-size:20px;font-weight:800;letter-spacing:-.02em}.call small{display:block;color:var(--mute);font-size:12px}'
    'details.algo{padding:14px 18px 18px;border-top:1px solid var(--line);font-size:13.5px;color:var(--ink2)}'
    'details.algo summary{cursor:pointer;font-size:15px;font-weight:700;color:var(--ink)}details.algo p{margin:10px 0;max-width:900px}'
    'details.algo table{margin:10px 0;max-width:900px}details.algo td,details.algo th{text-align:left;white-space:normal;height:auto;padding:7px 10px;font-size:13.5px}'
    '.ladder{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;padding:16px 18px;border-bottom:1px solid var(--line)}'
    '.lad{border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:var(--band)}.lad .nm{font-size:17px;font-weight:800;letter-spacing:-.01em}'
    '.lad .mut{font-size:12.5px;color:var(--mute)}.pips{display:flex;gap:5px;margin-top:8px;flex-wrap:wrap}'
    '.pip{font-size:12.5px;font-weight:700;padding:2px 8px;border-radius:6px;border:1px solid var(--line);background:var(--panel)}.pip b{color:var(--num);margin-left:5px}'
    '.lad.g1{border-top:3px solid #173B9E}.lad.g2{border-top:3px solid #3B6BE3}.lad.g3{border-top:3px solid #7C5CE6}'
    '.win{display:grid;grid-template-columns:58px minmax(0,1fr) auto;gap:6px 14px;align-items:center;padding:12px 18px;border-bottom:1px solid var(--line)}.win:nth-child(even){background:var(--band)}'
    '.gr{font-size:15px;font-weight:800;text-align:center;padding:6px 0;border-radius:8px;color:#fff}'
    '.gr.G1{background:#173B9E}.gr.G2{background:#3B6BE3}.gr.G3{background:#7C5CE6}.gr.Stk{background:#5A6578}'
    '.win .h{font-size:17px;font-weight:700}.win .m{color:var(--mute);font-size:12.5px}'
    '.win .p{font-size:17px;font-weight:700;text-align:right}.win .p small{font-size:12px;font-weight:500;color:var(--mute)}'
    '.ctl{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;padding:12px 18px;border-bottom:1px solid var(--line)}.ctl label{font-size:12px;font-weight:600;color:var(--mute)}'
    '.ctl .mut,.mut{color:var(--mute);font-size:12.5px}'
    'svg text{font-family:inherit;fill:var(--mute)}'
    '.rank{font-size:20px;font-weight:800;color:var(--num);display:inline-block;min-width:30px}.who{font-size:15.5px;font-weight:700}'
    '.wcol{color:var(--w)}.pcol{color:var(--pl)}.scol{color:var(--sh)}'
    '.stack{display:flex;height:8px;border-radius:4px;overflow:hidden;background:var(--track);min-width:100px}.stack i{display:block;height:100%}'
    '.tcg{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:16px;padding:18px}'
    '.tc{border-radius:14px;background:var(--band);border:1px solid var(--line);border-top:4px solid var(--accent);padding:14px}'
    '.tc .top{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}'
    '.tc .tnm{font-size:21px;font-weight:800;letter-spacing:-.02em;overflow-wrap:anywhere}.tc .tier{font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}'
    '.tc .trt{font-size:30px;line-height:1;font-weight:800;color:var(--num);text-align:right}.tc .trt small{display:block;font-size:10.5px;font-weight:600;letter-spacing:.08em;color:var(--mute)}'
    '.tc svg{display:block;margin:6px auto 2px;max-width:100%}.tc .st{display:grid;grid-template-columns:1fr 1fr;gap:6px;border-top:1px solid var(--line);padding-top:8px;text-align:center}'
    '.tc .st>div:first-child{grid-column:1/-1}.tc .st b{display:block;font-size:18px;font-weight:800;white-space:nowrap}.tc .st span{font-size:10.5px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--mute)}'
    '.wkwrap{margin-top:-58px;position:relative;z-index:2;max-width:560px;margin-left:auto;margin-right:auto}'
    '@media (max-width:1100px){.spot{grid-template-columns:1fr}.chasers{grid-template-columns:1fr 1fr;grid-auto-rows:auto}.trophies{grid-template-columns:repeat(2,minmax(0,1fr))}.two{grid-template-columns:1fr}}'
    '@media (max-width:760px){.wrap{width:calc(100% - 28px)}.hero{border-radius:0 0 26px 26px}.titlerow h1{font-size:38px}'
    'nav.tabs{flex-wrap:nowrap;overflow-x:auto;margin-left:-14px;margin-right:-14px;padding:0 14px}'
    '.ticker{flex-direction:column}.ticker .tk-l{flex-direction:row;gap:8px;align-items:baseline;padding:8px 14px}'
    '.leader{grid-template-columns:1fr}.lnum{flex-direction:row;padding:10px 16px;border-right:0;border-bottom:4px solid var(--accent);justify-content:flex-start;gap:14px}.lnum b{font-size:56px}'
    '.lhead h2{font-size:28px}.lpts{text-align:left}.lpts b{font-size:40px}.lstats{grid-template-columns:repeat(2,minmax(0,1fr))}.lstats>div{padding-left:0!important;border-left:0!important;border-top:1px solid var(--line)}.lstats>div:first-child{grid-column:1/-1;border-top:0}'
    '.chasers{grid-template-columns:1fr}.chase{grid-template-columns:58px 1fr}.cnum{font-size:40px}.cstats{grid-template-columns:1fr 1fr}'
    '.trophies{grid-template-columns:1fr}.pts7>div{height:96px}.pts7 b{font-size:16px}'
    '.poll details.pd>summary{grid-template-columns:52px minmax(0,1fr)}.prt{grid-column:2;text-align:left;display:flex;gap:10px;align-items:baseline}.prt b{font-size:26px}.pn{font-size:36px}.pnm{font-size:19px}.comp{padding-left:18px}'
    '.win{grid-template-columns:50px minmax(0,1fr)}.win .p{grid-column:2;text-align:left}}'
    'a:focus-visible,tr.row:focus-visible,summary:focus-visible,button:focus-visible,input:focus-visible{outline:2px solid var(--accent);outline-offset:2px}'
    '@media print{.hero{box-shadow:none}.ctls,nav.tabs{display:none}}')


# the week card brings its own dark card styling; drop its page-level rules so the shell controls the page
_WEEK_CARD_CSS = re.sub(r'html,body\{[^}]*\}body\{[^}]*\}', '', P.WEEK_CSS, count=1)


def _num(v, d=1):
    return ('%.' + str(d) + 'f') % v


def _res(roster):
    return roster.get('residency') or (roster.get('code') or '').upper()


def _order(roster):
    return [m['name'] for m in roster.get('members', [])]


ACCENT = '#3B6BE3'     # one color for every member: no made-up silks (a residency's real silks are a later add-on)


def _board(title, extra_head='', inner=''):
    """A board below the page header, which carries its title and sub line. Switches for the board sit in its own top row."""
    return ('<section class="card bd" aria-label="%s">%s%s</section>' % (_X(title), ('<div class="bh">%s</div>' % extra_head) if extra_head else '', inner))


# ---------------------------------------------------------------- polls
_WHAT = dict(
    win='Win rate, pulled toward the field average until a stable has run 8 or so races',
    itm='Win, place or show rate, same pull toward the average',
    fin='3 for a win, 2 for a second, 1 for a third, per race run',
    form='Finish quality in the last quarter of the range. A member who did not run then gets a middle score',
    qual='Stakes wins count 1, graded wins 2 more, stakes places and shows 0.4, all stables combined')


def _mv(r):
    if r['previous_rank'] is None:
        return '<span class="mv"><span class="nw">new</span></span>'
    m = r['move'] or 0
    if m > 0:
        return '<span class="mv"><span class="up">%d</span></span>' % m
    if m < 0:
        return '<span class="mv"><span class="dn">%d</span></span>' % -m
    return '<span class="mv"><span class="eq">same</span></span>'


def poll_inner(data, mode):
    """mode: 'claiming' or 'overall'. Returns (title, sub, body html)."""
    d = data[mode]
    claim = mode == 'claiming'
    title = 'Claiming Trainer Poll' if claim else 'Top 10 Poll'
    days = data['period']['days']
    sub = '%s to %s (%d days) &middot; %s' % (P._md(P._date(data['period']['from'], 'From')), P._md(P._date(data['period']['to'], 'To')), days,
                                              'claiming races only' if claim else 'all races, stakes and graded form counts here')
    rows = d['rows']
    top, also = rows[:d['top']], rows[d['top']:d['top'] + d['also']]
    if not rows:
        return title, sub, '<div class="none">No member has enough starts in these dates yet (%d needed).</div>' % d['min_starts']
    movers = [r for r in rows if r['move'] is not None]
    climb = max(movers, key=lambda r: r['move'], default=None)
    small = min(top, key=lambda r: r['starts'])
    labels = data['labels']
    weights = data['weights'][mode]

    def row(r):
        badges = ''
        if r is small and r['starts'] <= 12:
            badges += '<span class="badge">Light schedule</span>'
        if climb is not None and r is climb and r['move'] >= 2:
            badges += '<span class="badge">Climber</span>'
        stakes = ''
        comp = ''.join('<div><div class="k"><span>%s</span><span>%d%%</span></div><div class="meter"><i style="width:%d%%"></i></div></div>'
                       % (_X(labels[k]), weights[k], r['parts'][k]) for k in weights)
        return ('<details class="pd"><summary><div><div class="pn">%d</div>%s</div><div style="min-width:0"><div class="pnm">%s%s</div>'
                '<div class="rec">%d %s &middot; %d-%d-%d from %d %s &middot; %s%% wins &middot; %s%% ITM</div></div>'
                '<div class="prt"><b>%s</b><span>rating</span></div></summary><div class="comp">%s</div></details>'
                % (r['rank'], _mv(r), _X(r['name']), badges, r['stables'], 'stable' if r['stables'] == 1 else 'stables', r['wins'], r['seconds'], r['thirds'],
                   r['starts'], 'claiming starts' if claim else 'starts', _num(r['win_pct']), _num(r['itm_pct']), _num(r['rating']), comp))
    call = ('<div class="call">%s<div><b>Fewest races in the top %d</b><span>%s</span><small>%d starts across %d %s, rated %s</small></div>'
            '<div><b>In the field</b><span>%d members</span><small>%d+ starts to qualify</small></div></div>'
            % (('<div><b>Biggest climb</b><span>%s</span><small>up %d to No. %d</small></div>' % (_X(climb['name']), climb['move'], climb['rank'])) if climb is not None and climb['move'] > 0 else '',
               d['top'], _X(small['name']), small['starts'], small['stables'], 'stable' if small['stables'] == 1 else 'stables', _num(small['rating']), d['field'], d['min_starts']))
    al = ''.join('<tr><td><span class="rank">%d</span> <span class="who">%s</span> <span class="mut">%d %s</span></td><td>%d-%d-%d</td><td>%d</td><td>%s</td></tr>'
                 % (r['rank'], _X(r['name']), r['stables'], 'stable' if r['stables'] == 1 else 'stables', r['wins'], r['seconds'], r['thirds'], r['starts'], _num(r['rating'])) for r in also)
    cfg = P.POLL_CFG[mode]
    vcap = int(round(max(6, cfg['vcap'] * min(1, days / 28.0))))
    what = dict(_WHAT, vol='Rises with races run and flattens at %d for this range, so a member with a small barn can still reach the top' % vcap)
    wt = ''.join('<tr><td>%s</td><td>%d%%</td><td>%s</td></tr>' % (_X(labels[k]), weights[k], _X(what[k])) for k in weights)
    algo = ('<details class="algo"><summary>How the rating works</summary><p>Each member gets %s scores, using the results of all their stables together, from 0 to 1, '
            'multiplied by these weights and added up to a rating out of 100.</p><table><thead><tr><th>Part</th><th>Weight</th><th>What it measures</th></tr></thead><tbody>%s</tbody></table>'
            '<p>Ties go to the member with more wins. Arrows compare with the poll for the dates just before, of the same length.</p></details>' % ('five' if claim else 'six', wt))
    body = (call + '<div class="poll">' + ''.join(row(r) for r in top) + '</div>'
            + (('<div class="votes">Also receiving votes</div><div class="scroll"><table class="also"><thead><tr><th>Stable</th><th>W-P-S</th><th>Starts</th><th>Rating</th></tr></thead><tbody>%s</tbody></table></div>' % al) if al else '')
            + algo)
    return title, sub, body


# ---------------------------------------------------------------- stakes
def stakes_wins(store, roster, d_from, d_to):
    """Every stakes or graded win by a roster stable in the dates, newest first. Stable ownership follows Joined and Left dates."""
    d0, d1 = P._date(d_from, 'From'), P._date(d_to, 'To')
    w0, w1 = P.week_of(store, d0), P.week_of(store, d1)
    db = store.db
    stables = [dict(s, member_key=s.get('member_key') or RS.norm_key(s['member'])) for s in roster.get('stables', [])]
    keys = {s['key'] for s in stables}
    key_of_id = P.key_of_ids(store, keys)
    lines = {}
    for s in stables:
        lines.setdefault(s['key'], []).append(s)
    out, ids = [], sorted(key_of_id)
    _days = {}
    for i in range(0, len(ids), 400):
        part = ids[i:i + 400]
        sql = (('SELECT e.owner_id, e.week, r.restr, r.dist, r.surf, r.purse, r.age, r.loc_etc, h.hname, e.earn FROM entries e JOIN races r ON r.racenum = e.racenum '
                'LEFT JOIN horses h ON h.hid = e.hid WHERE ' + P.owner_in(w0, w1) + ' AND e.week BETWEEN ? AND ? AND e.fin = 1 AND r.restr IN %s')
               % (','.join('?' * len(part)), P.STAKES_SQL))
        for oid, wk, restr, dist, surf, purse, age, loc, hname, earn in db.execute(sql, part + P.span_args(w0, w1) + [w0, w1]):
            day = _days.get(wk) or _days.setdefault(wk, P.date_of(store, wk).isoformat())
            seen = set()
            for k in key_of_id[oid]:
                line = next((x for x in lines[k] if (not x['joined'] or x['joined'] <= day) and (not x['left'] or day <= x['left'])), None)
                if line is None or line['member_key'] in seen:
                    continue
                seen.add(line['member_key'])
                out.append(dict(member=line['member'], stable=line.get('name') or k, date=day, grade='G1' if restr in ('GI', 'G1') else restr,
                                horse=hname or 'Unnamed', dist=dist, surf=surf or '', purse=int(purse or earn or 0), age=age or '', loc=(loc or '').strip()))
    out.sort(key=lambda w: (w['date'], w['purse']), reverse=True)
    return out


def stakes_money(store, roster, d_from, d_to):
    """Money actually earned in stakes and graded races by each member's stables: the winner's share plus place, show and other money finishes.
    Returns {member name: dollars}. Stable ownership follows Joined and Left dates, same as stakes_wins."""
    d0, d1 = P._date(d_from, 'From'), P._date(d_to, 'To')
    w0, w1 = P.week_of(store, d0), P.week_of(store, d1)
    db = store.db
    stables = [dict(s, member_key=s.get('member_key') or RS.norm_key(s['member'])) for s in roster.get('stables', [])]
    keys = {s['key'] for s in stables}
    key_of_id = P.key_of_ids(store, keys)
    lines = {}
    for s in stables:
        lines.setdefault(s['key'], []).append(s)
    money = {}
    ids = sorted(key_of_id)
    _days = {}
    for i in range(0, len(ids), 400):
        part = ids[i:i + 400]
        sql = (('SELECT e.owner_id, e.week, e.earn FROM entries e JOIN races r ON r.racenum = e.racenum '
                'WHERE ' + P.owner_in(w0, w1) + ' AND e.week BETWEEN ? AND ? AND e.earn > 0 AND r.restr IN %s')
               % (','.join('?' * len(part)), P.STAKES_SQL))
        for oid, wk, earn in db.execute(sql, part + P.span_args(w0, w1) + [w0, w1]):
            day = _days.get(wk) or _days.setdefault(wk, P.date_of(store, wk).isoformat())
            seen = set()
            for k in key_of_id[oid]:
                line = next((x for x in lines[k] if (not x['joined'] or x['joined'] <= day) and (not x['left'] or day <= x['left'])), None)
                if line is None or line['member_key'] in seen:
                    continue
                seen.add(line['member_key'])
                money[line['member']] = money.get(line['member'], 0) + (earn or 0)
    return money


def stakes_inner(store, roster, d_from, d_to, grade, base):
    wins = stakes_wins(store, roster, d_from, d_to)
    money = stakes_money(store, roster, d_from, d_to)
    names = []
    for m in roster.get('members', []):
        if m['name'] not in names:
            names.append(m['name'])
    by = {n: [w for w in wins if w['member'] == n] for n in names}
    lad = []
    for n in sorted(names, key=lambda n: (-len(by[n]), n.lower())):
        w = by[n]
        c = lambda g: sum(1 for x in w if x['grade'] == g)
        cls = 'g1' if c('G1') else 'g2' if c('G2') else 'g3' if c('G3') else 'gs'
        lad.append('<div class="lad %s"><div class="nm">%s</div><div class="pips">%s</div><div class="mut" style="margin-top:6px">%d stakes win%s &middot; $%s earned in stakes</div></div>'
                   % (cls, _X(n), ''.join('<span class="pip">%s<b>%d</b></span>' % (g, c(g)) for g in ('G1', 'G2', 'G3', 'Stk')),
                   len(w), '' if len(w) == 1 else 's', format(int(round(money.get(n, 0))), ',')))
    shown = [w for w in wins if grade == 'All' or w['grade'] == grade][:FEED_MAX]
    feed = []
    for w in shown:
        meta = ' &middot; '.join(x for x in [_X(w['member']) + ' (' + _X(w['stable']) + ')' if w['stable'] and w['stable'] != w['member'] else _X(w['member']),
                                             _X(w['loc']) if w['loc'] and len(w['loc']) <= 24 else '',
                                             ('%g %s' % (w['dist'], _X(w['surf']))).strip() if w['dist'] else _X(w['surf']), _X(w['age']), _X(w['date'])] if x)
        feed.append('<div class="win"><div class="gr %s">%s</div><div><div class="h">%s</div><div class="m">%s</div></div><div class="p">$%s<small> purse</small></div></div>'
                    % (_X(w['grade']), _X(w['grade']), _X(w['horse']), meta, format(w['purse'], ',')))
    segs = '<div class="seg" role="group" aria-label="Grade">%s</div>' % ''.join('<a href="%sgrade=%s" %s>%s</a>' % (base, g, 'aria-current="true"' if g == grade else '', g) for g in GRADES)
    feed_html = ''.join(feed) or '<div class="none">No wins at this grade in these dates.</div>'
    note = ('<div class="foot" style="padding:12px 16px">Showing the newest %d.</div>' % FEED_MAX) if len(wins) > FEED_MAX and grade == 'All' else ''
    return 'Stakes Room', 'Every stakes and graded win, newest first &middot; cards show money earned in all stakes finishes', segs, '<div class="ladder">' + ''.join(lad) + '</div><div class="feed">' + feed_html + '</div>' + note


# ---------------------------------------------------------------- claiming crown
def crown_inner(store, roster, d_from, d_to, sort, minimum, base):
    tl = P._tally(store, roster, d_from, d_to, 'all')
    rows = []
    for a in tl.values():
        n = a['cs']
        if n < minimum or n == 0:
            continue
        w, p, s = a['cfin'][0], a['cfin'][1], a['cfin'][2]
        rows.append(dict(name=a['name'], n=n, w=w, p=p, s=s, win=P._pctf(w, n), itm=P._pctf(w + p + s, n)))
    key = {'itm': lambda r: (r['itm'], r['n']), 'win': lambda r: (r['win'], r['n']), 'w': lambda r: (r['w'], r['n'])}[sort]
    rows.sort(key=lambda r: (tuple(-x for x in key(r)), r['name'].lower()))
    W, H, L, B, T, R = 520, 300, 44, 34, 14, 16
    xmax = max(30, int(math.ceil(max([r['win'] for r in rows] or [0]) / 10.0)) * 10)
    ymax = max(60, int(math.ceil(max([r['itm'] for r in rows] or [0]) / 20.0)) * 20)
    xs = lambda v: L + (W - L - R) * v / float(xmax)
    ys = lambda v: H - B - (H - B - T) * v / float(ymax)
    g = ''
    for v in range(0, ymax + 1, 20):
        g += '<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end" font-size="12">%d%%</text>' % (L, W - R, ys(v), ys(v), L - 6, ys(v) + 4, v)
    for v in range(0, xmax + 1, 10):
        g += '<text x="%.1f" y="%d" text-anchor="middle" font-size="12">%d%%</text>' % (xs(v), H - B + 16, v)
    g += ('<text x="%.1f" y="%d" text-anchor="middle" font-size="12">win %% in claiming races</text>'
          '<text x="12" y="%.1f" font-size="12" transform="rotate(-90 12 %.1f)" text-anchor="middle">ITM %%</text>' % ((L + W - R) / 2.0, H - 4, (T + H - B) / 2.0, (T + H - B) / 2.0))
    nmax = max([r['n'] for r in rows] or [1])
    labels = []
    for i, r in enumerate(rows):
        rad = 4 + 14 * math.sqrt(r['n'] / float(nmax))
        g += ('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" fill-opacity=".45" stroke="%s" stroke-width="1.2"><title>%s: %.1f%% wins, %.1f%% ITM, %d starts</title></circle>'
              % (xs(r['win']), ys(r['itm']), rad, ACCENT, ACCENT, _X(r['name']), r['win'], r['itm'], r['n']))
        if i < 6:
            labels.append((xs(r['win']), ys(r['itm']), rad, r))
    placed = []
    for x, y, rad, r in labels:                                     # top six get a name; a label that would sit on another moves down
        right = x <= W - 110
        lx, ly = (x + rad + 4) if right else (x - rad - 4), y + 4
        while any(abs(ly - py) < 14 and abs(lx - px) < 90 for px, py in placed):
            ly += 14
        placed.append((lx, ly))
        g += ('<text x="%.1f" y="%.1f" font-size="12.5" text-anchor="%s" style="fill:var(--ink);font-weight:700;paint-order:stroke;stroke:var(--panel);stroke-width:3px">%d %s</text>'
              % (lx, ly, 'start' if right else 'end', rows.index(r) + 1, _X(r['name'])))
    body = ''.join('<tr><td><span class="rank">%d</span><span class="who">%s</span></td><td>%s</td><td class="wcol">%s</td><td class="pcol">%s</td><td class="scol">%s</td>'
                   '<td style="min-width:120px"><div class="stack" role="img" aria-label="%d wins, %d seconds, %d thirds"><i style="width:%.1f%%;background:var(--w)"></i><i style="width:%.1f%%;background:var(--pl)"></i><i style="width:%.1f%%;background:var(--sh)"></i></div></td>'
                   '<td>%.1f%%</td><td style="color:var(--led);font-weight:700">%.1f%%</td></tr>'
                   % (i + 1, _X(r['name']), _f(r['n']), _f(r['w']), _f(r['p']), _f(r['s']), r['w'], r['p'], r['s'],
                      P._pctf(r['w'], r['n']), P._pctf(r['p'], r['n']), P._pctf(r['s'], r['n']), r['win'], r['itm']) for i, r in enumerate(rows))
    if not rows:
        body = '<tr><td colspan="8" style="text-align:left;padding:20px 16px;font:400 14px var(--body);color:var(--mute)">No member has %d claiming starts yet. Pick a lower minimum.</td></tr>' % minimum
    segs = '<div class="seg" role="group" aria-label="Rank by">%s</div>' % ''.join('<a href="%ssort=%s&amp;min=%d" %s>%s</a>' % (base, k, minimum, 'aria-current="true"' if k == sort else '', CROWN_NAMES[k]) for k in CROWN_SORTS)
    ctl = '<div class="ctl"><label>Minimum claiming starts</label><div class="seg" role="group" aria-label="Minimum claiming starts">%s</div><span class="mut">Keeps a 2-for-3 stable from topping the board.</span></div>' % ''.join(
        '<a href="%ssort=%s&amp;min=%d" %s>%d</a>' % (base, sort, m, 'aria-current="true"' if m == minimum else '', m) for m in MIN_CHOICES)
    chart = ('<div style="padding:10px 16px 0"><svg viewBox="0 0 %d %d" style="display:block;width:100%%;max-width:640px;margin:0 auto" role="img" aria-label="Win percent against in-the-money percent, one bubble per member, sized by starts. The top six are named.">%s</svg></div>' % (W, H, g)) if rows else ''
    tbl = ('<div class="scroll"><table><thead><tr><th>Member</th><th>Starts</th><th class="wcol">Win</th><th class="pcol">Place</th><th class="scol">Show</th><th>W / P / S</th><th>Win %</th><th>ITM %</th></tr></thead><tbody>'
           + body + '</tbody></table></div>')
    return 'Claiming Crown', 'Claiming races only &middot; who wins and hits the board most', segs, ctl + chart + tbl


MIN_CHOICES = (0, 3, 6, 12, 20, 30)


def default_min(days):
    return max(3, int(round(12 * min(1, days / 28.0)))) if days < 28 else 12


# ---------------------------------------------------------------- member cards
def _radar(parts, keys, labels, color):
    S, cx, cy, r, n = 170, 130, 89, 60, len(keys)
    pt = lambda i, v: (cx + r * v * math.sin(2 * math.pi * i / n), cy - r * v * math.cos(2 * math.pi * i / n))
    g = ''
    for v in (.33, .66, 1):
        g += '<polygon points="%s" fill="none" stroke="var(--line)"/>' % ' '.join('%.1f,%.1f' % pt(i, v) for i in range(n))
    for i, k in enumerate(keys):
        e, l = pt(i, 1), pt(i, 1.28)
        g += ('<line x1="%d" y1="%d" x2="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%.1f" y="%.1f" text-anchor="middle" font-size="11" style="letter-spacing:.06em">%s</text>'
              % (cx, cy, e[0], e[1], l[0], l[1] + 4, _X(labels[k].upper())))
    vals = [parts[k] / 100.0 for k in keys]
    g += '<polygon points="%s" fill="%s" fill-opacity=".28" stroke="%s" stroke-width="2.5" stroke-linejoin="round"/>' % (' '.join('%.1f,%.1f' % pt(i, v) for i, v in enumerate(vals)), color, color)
    g += ''.join('<circle cx="%.1f" cy="%.1f" r="3" fill="%s"/>' % (pt(i, v) + (color,)) for i, v in enumerate(vals))
    desc = ', '.join('%s %d' % (labels[k], parts[k]) for k in keys)
    return '<svg viewBox="0 0 260 %d" width="100%%" style="max-width:260px" role="img" aria-label="Rating parts: %s">%s</svg>' % (S + 8, _X(desc), g)


def cards_inner(data, roster):
    d = data['claiming']
    keys = list(data['weights']['claiming'].keys())
    rows = d['rows'][:6]
    if not rows:
        return 'Member Cards', 'Claiming Poll top six, with the parts of each rating', '<div class="none">No member has enough claiming starts in these dates yet.</div>'
    cards = []
    for r in rows:
        col = ACCENT
        tier = 'Gold' if r['rating'] >= TIER_GOLD else 'Silver' if r['rating'] >= TIER_SILVER else 'Bronze'
        cards.append('<div class="tc"><div class="top"><div><div class="tier">%s &middot; %d %s</div><div class="tnm">%s</div></div><div class="trt">%s<small>RATING</small></div></div>%s'
                     '<div class="st"><div><b>%s-%s-%s</b><span>W-P-S</span></div><div><b>%s%%</b><span>Win %%</span></div><div><b>%s%%</b><span>ITM %%</span></div></div></div>'
                     % (tier, r['stables'], 'stable' if r['stables'] == 1 else 'stables', _X(r['name']), _num(r['rating']), _radar(r['parts'], keys, data['labels'], col),
                        _f(r['wins']), _f(r['seconds']), _f(r['thirds']), _num(r['win_pct']), _num(r['itm_pct'])))
    return ('Member Cards', 'Claiming Poll top six, with the parts of each rating',
            '<div class="tcg">' + ''.join(cards) + '</div><div class="foot" style="padding:0 16px 14px">Gold is %d and up, Silver %d and up, then Bronze.</div>' % (TIER_GOLD, TIER_SILVER))


# ---------------------------------------------------------------- the Tote (site version): ticker, leader and chasers, trophy shelf, full board, how points work
_ICON = dict(
    wins='<path d="M7 4h10v4a5 5 0 0 1-10 0V4z"/><path d="M7 6H4v1a3 3 0 0 0 3 3M17 6h3v1a3 3 0 0 1-3 3M12 13v4M8 20h8"/>',
    pct='<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="1"/>',
    itm='<path d="M5 20V12M10 20V7M15 20v-6M20 20V4"/>',
    stakes='<path d="M12 4l2.4 4.9 5.4.8-3.9 3.8.9 5.4-4.8-2.5-4.8 2.5.9-5.4-3.9-3.8 5.4-.8z"/>',
    graded='<circle cx="12" cy="9" r="5"/><path d="M9 13.5 7.5 21 12 18.5 16.5 21 15 13.5"/>',
    earn='<path d="M12 3v18M16.5 7.5c0-1.7-2-3-4.5-3s-4.5 1.3-4.5 3 2 2.6 4.5 3 4.5 1.4 4.5 3.2-2 3-4.5 3-4.5-1.3-4.5-3"/>',
    starts='<path d="M6 21V4M6 4h11l-2 4 2 4H6"/>',
    week='<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>')


def _icon(k):
    return ('<span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg></span>'
            % _ICON[k])


def _move(cur, prev, light=False):
    """Movement mark: places gained or lost since the comparison board."""
    if prev is None:
        return '<span class="nw">new</span>'
    m = prev - cur
    if m > 0:
        return '<span class="up" title="Up %d">%d</span>' % (m, m)
    if m < 0:
        return '<span class="dn" title="Down %d">%d</span>' % (-m, -m)
    return '<span class="eq">same</span>'


def _ranks(board):
    """name -> points place, for members who ran in that window."""
    return {m['name']: m['rank'] for m in board['members'] if m['starts']}


def _stables_line(m, full=False):
    names = [st['name'] for ms in m['masters'] for st in ms['stables']]
    n = len(names)
    if full and 1 < n <= 3:
        return '%d stables: %s' % (n, ', '.join(_X(x) for x in names))
    return '%d stable%s' % (n, '' if n == 1 else 's')


def _f(n):
    return format(int(round(n)), ',')


def _pts(v):
    return format(int(v), ',') if float(v) == int(v) else '{:,.1f}'.format(v)


def _ordinal(i):
    return {1: '1st', 2: '2nd', 3: '3rd'}.get(i, '%dth' % i)


def _qual(rows):
    """Starts a member needs for the percent trophies: half the middle member's starts, at least 5."""
    s = sorted(r['starts'] for r in rows if r['starts'])
    return max(5, int(s[len(s) // 2] * 0.5)) if s else 5


def tote_site(store, roster, d_from, d_to, rule, sort, base):
    """Returns (sub line, ticker html, sort links html, body html) for the Tote tab."""
    f, t = P._date(d_from, 'From'), P._date(d_to, 'To')
    days = (t - f).days + 1
    b = P.compute(store, roster, d_from, d_to, rule, 'all')
    rule = b['rule']
    tl = P._tally(store, roster, d_from, d_to, 'all')
    long_range = days > 7
    # the board to compare with: this range less its newest 7 days, or the same number of days just before a short range
    if long_range:
        pf, pt = f, t - datetime.timedelta(days=7)
        cmp_txt = 'the board through %s' % P._md(pt)
    else:
        pf, pt = f - datetime.timedelta(days=days), f - datetime.timedelta(days=1)
        cmp_txt = 'the %d days before (%s to %s)' % (days, P._md(pf), P._md(pt))
    prev = _ranks(P.compute(store, roster, pf.isoformat(), pt.isoformat(), rule, 'all'))
    l7f = t - datetime.timedelta(days=6)
    last7 = {m['name']: m['total'] for m in P.compute(store, roster, l7f.isoformat(), d_to, rule, 'all')['members']} if long_range else {}
    l7_txt = '%s to %s' % (P._md(l7f), P._md(t))
    weeks = []                                       # eight 7-day blocks ending on the last day, oldest first (the trend in each row)
    for k in range(7, -1, -1):
        e = t - datetime.timedelta(days=7 * k)
        r = P.compute(store, roster, (e - datetime.timedelta(days=6)).isoformat(), e.isoformat(), rule, 'all')
        weeks.append({m['name']: m['total'] for m in r['members']})
    rows = []
    for m in b['members']:
        a = tl.get(RS.norm_key(m['name']), {})
        n = m['starts']
        rows.append(dict(m=m, name=m['name'], starts=n, w=m['wins'], p=m['seconds'], s=m['thirds'], pts=m['total'], rank=m['rank'],
                         win=P._pctf(m['wins'], n), itm=P._pctf(m['wins'] + m['seconds'] + m['thirds'], n), earn=a.get('earn', 0) or 0,
                         sw=a.get('sw', 0), gw=a.get('gw', 0), l7=last7.get(m['name'], 0), prev=prev.get(m['name']) if n else None,
                         weekly=[wk.get(m['name'], 0) for wk in weeks]))
    ran = [r for r in rows if r['starts']]
    res = _res(roster)
    sort_name = P.TOTE_SORT_NAMES[sort].lower()
    sub = ('%s to %s, %d. %d members, %d stables, every race. Sorted by %s.'
           % (P._md(f), P._md(t), t.year, len(rows), b['counts']['stables'], sort_name))
    segs = ''.join('<a href="%ssort=%s" %s>%s</a>' % (base, k, 'aria-current="true"' if k == sort else '', P.TOTE_SORT_NAMES[k]) for k in P.TOTE_SORTS)
    if not ran:
        return sub, '', segs, '<div class="card none" style="margin-top:-58px;position:relative">No results in these dates yet.</div>'
    lead = ran[0]
    second = ran[1] if len(ran) > 1 else None
    q = _qual(ran)
    qual = [r for r in ran if r['starts'] >= q]
    best = lambda key, pool=ran: max(pool, key=lambda r: (key(r), r['pts'])) if pool else None
    mw, bw, bi = best(lambda r: r['w']), best(lambda r: r['win'], qual), best(lambda r: r['itm'], qual)
    # ticker
    tk = [('Leader', '%s <small>%s pts</small>' % (_X(lead['name']), _pts(lead['pts'])))]
    if second:
        tk.append(('Lead over 2nd', '%s <small>pts</small>' % _pts(lead['pts'] - second['pts'])))
    tk.append(('Most wins', '%s <small>%s</small>' % (_X(mw['name']), _f(mw['w']))))
    if bw:
        tk.append(('Best win %%, %d+ starts' % q, '%s <small>%.1f%%</small>' % (_X(bw['name']), bw['win'])))
    if long_range:
        hot = max(ran, key=lambda r: (r['l7'], r['pts']))
        tk.append(('Top scorer, ' + l7_txt, '%s <small>%s pts</small>' % (_X(hot['name']), _pts(hot['l7']))))
    tk.append(('Starts, all members', _f(sum(r['starts'] for r in ran))))
    ticker = ('<div class="ticker" role="region" aria-label="Key numbers"><div class="tk-l"><span class="lab">Through</span><b>%s</b></div><ul>%s</ul></div>'
              % (P._md(t) + ' ' + str(t.year), ''.join('<li><span class="lab">%s</span><b>%s</b></li>' % (k, v) for k, v in tk)))
    # leader and chasers (always by points)
    fins = lead['m']['finishes']
    nf = sum(fins) or 1
    names8 = ['1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th or worse']
    spread = ''.join('<i class="f%d" style="width:%.2f%%" title="%s: %d"></i>' % (i + 1, 100.0 * c / nf, names8[i], c) for i, c in enumerate(fins) if c)
    sleg = ''.join('<li><i class="f%d"></i>%s <b>%s</b></li>' % (i + 1, names8[i], _f(c)) for i, c in enumerate(fins) if c)
    since = 'since %s' % P._md(pt)
    leader = ('<article class="card leader" aria-label="Leader"><div class="lnum"><span class="lab">Leader</span><b>1</b><small>%s %s</small></div>'
              '<div class="lmain"><div class="lhead"><div><h2>%s</h2><p>%s</p></div><div class="lpts"><b>%s</b><span>points</span>%s</div></div>'
              '<dl class="lstats"><div><dt>Win-place-show</dt><dd>%s-%s-%s</dd></div><div><dt>Starts</dt><dd>%s</dd></div><div><dt>Win %%</dt><dd>%.1f</dd></div>'
              '<div><dt>In the money %%</dt><dd>%.1f</dd></div><div><dt>%s</dt><dd>%s</dd></div></dl>'
              '<p class="slab">How the %s starts finished</p><div class="spread" role="img" aria-label="Finishes: %s">%s</div><ul class="sleg">%s</ul></div></article>'
              % (_move(1, lead['prev']), since, _X(lead['name']), _stables_line(lead['m'], True), _pts(lead['pts']),
                 ('<p>%s ahead of %s</p>' % (_pts(lead['pts'] - second['pts']), _X(second['name']))) if second else '',
                 _f(lead['w']), _f(lead['p']), _f(lead['s']), _f(lead['starts']), lead['win'], lead['itm'],
                 _X(l7_txt) if long_range else 'Earnings', ('+' + _pts(lead['l7'])) if long_range else '$' + _f(lead['earn']),
                 _f(lead['starts']), ', '.join('%s %d' % (names8[i], c) for i, c in enumerate(fins) if c), spread, sleg))
    ch = []
    for r in ran[1:3]:
        ch.append('<article class="card chase"><div class="cnum">%d</div><div class="cmain"><div><h3>%s</h3><p>%s</p></div><div class="cpts"><b>%s</b><span>pts</span></div>'
                  '<div class="cgap">Behind leader <b>%s</b></div><dl class="cstats"><div><dt>W-P-S</dt><dd>%s-%s-%s</dd></div><div><dt>Starts</dt><dd>%s</dd></div>'
                  '<div><dt>Win %%</dt><dd>%.1f</dd></div><div><dt>Move</dt><dd>%s</dd></div></dl></div></article>'
                  % (r['rank'], _X(r['name']), _stables_line(r['m'], True), _pts(r['pts']), _pts(lead['pts'] - r['pts']),
                     _f(r['w']), _f(r['p']), _f(r['s']), _f(r['starts']), r['win'], _move(r['rank'], r['prev'])))
    spot = '<section class="spot">%s<div class="chasers">%s</div></section>' % (leader, ''.join(ch))
    # trophy shelf: one trophy per line, to the member with the best number in these dates
    tro = [('wins', 'Most wins', mw, '%s wins' % _f(mw['w']))]
    if bw:
        tro.append(('pct', 'Best win %', bw, '%.1f%% of %s starts' % (bw['win'], _f(bw['starts']))))
    if bi:
        tro.append(('itm', 'Best in the money', bi, '%.1f%% 1st to 3rd' % bi['itm']))
    ms, mg, te, mo = best(lambda r: r['sw']), best(lambda r: r['gw']), best(lambda r: r['earn']), best(lambda r: r['starts'])
    tro.append(('stakes', 'Most stakes wins', ms, '%s stakes wins' % _f(ms['sw'])) if ms['sw'] else ('stakes', 'Most stakes wins', None, 'None in these dates'))
    tro.append(('graded', 'Most graded wins', mg, '%s graded wins' % _f(mg['gw'])) if mg['gw'] else ('graded', 'Most graded wins', None, 'None in these dates'))
    tro.append(('earn', 'Top earner', te, '$%s earned' % _f(te['earn'])))
    tro.append(('starts', 'Most starts', mo, '%s starts' % _f(mo['starts'])))
    if long_range:
        tro.append(('week', 'Won ' + l7_txt, hot, '%s points' % _pts(hot['l7'])))
    else:
        pps = best(lambda r: r['pts'] / float(r['starts']), qual)
        if pps:
            tro.append(('week', 'Most points per start', pps, '%.2f a start' % (pps['pts'] / float(pps['starts']))))
    shelf = ('<section class="card shelf" style="margin-top:20px" aria-label="Trophy shelf"><h3>Trophy shelf</h3><p>One trophy per line, to the member with the best number in these dates. '
             'The percent trophies need %d or more starts.</p><div class="trophies">%s</div></section>'
             % (q, ''.join('<div class="trophy">%s<div><small>%s</small><b>%s</b><span>%s</span></div></div>' % (_icon(k), _X(lab), _X(r['name']) if r else '&ndash;', txt)
                           for k, lab, r, txt in tro)))
    # full board
    key = {'pts': lambda r: (r['pts'], r['w']), 'w': lambda r: (r['w'], r['pts']), 'itm': lambda r: (r['itm'], r['starts']), 'earn': lambda r: (r['earn'], r['pts'])}[sort]
    order = sorted(rows, key=lambda r: (tuple(-x for x in key(r)), r['name'].lower()))
    top = lead['pts'] or 1
    body = []
    for i, r in enumerate(order):
        m = r['m']
        fn = m['finishes']
        width = max(0.0, min(100.0, 100.0 * r['pts'] / top)) if lead['pts'] > 0 else 0
        body.append('<tr class="row" tabindex="0" aria-expanded="false"><td class="rk">%d</td><td class="l">%s</td><td class="l nm"><b>%s</b><small>%s</small></td>'
                    '<td class="ptc"><b>%s</b><span class="pbar" aria-hidden="true"><i style="width:%.1f%%"></i></span></td><td class="mute">%s</td><td>%s</td>'
                    '<td class="strong">%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td class="strong">%.1f</td><td>%.1f</td><td>$%s</td>%s</tr>'
                    % (i + 1 if sort != 'pts' else r['rank'], _move(r['rank'], r['prev']) if r['starts'] else '<span class="mute">&ndash;</span>', _X(r['name']), _stables_line(m),
                       _pts(r['pts']), width, '&mdash;' if r['pts'] == lead['pts'] else '&minus;' + _pts(lead['pts'] - r['pts']), _f(r['starts']),
                       _f(fn[0]), _f(fn[1]), _f(fn[2]), _f(fn[3]), _f(fn[4]), r['win'], r['itm'], _f(r['earn']),
                       (('<td class="gd">+%s</td>' % _pts(r['l7'])) if r['l7'] else '<td class="mute">0</td>') if long_range else ''))
        stl = ', '.join(_X(st['name']) for ms_ in m['masters'] for st in ms_['stables'])
        body.append('<tr class="exp" hidden><td colspan="%d"><div class="exg">'
                    '<div><div class="k">Stables</div><div class="v" style="font-size:14px;font-weight:500">%s</div></div>'
                    '<div><div class="k">6th, 7th, 8th or worse</div><div class="v">%s, %s, %s</div></div>'
                    '<div><div class="k">Earnings per start</div><div class="v">$%s</div></div>'
                    '<div><div class="k">Stakes wins</div><div class="v">%s <small>%s graded</small></div></div>'
                    '<div><div class="k">Points, last 8 weeks</div><div class="v trend">%s</div></div></div></td></tr>'
                    % (15 if long_range else 14, stl or '&ndash;', _f(fn[5]), _f(fn[6]), _f(fn[7]), _f(r['earn'] / float(r['starts'])) if r['starts'] else '0',
                       _f(r['sw']), _f(r['gw']), P._spark(r['weekly'], 'currentColor')))
    table = ('<div class="card tcard"><div class="scroll"><table class="tote"><thead><tr><th class="rk">#</th><th class="l">Move</th><th class="l">Member</th><th>Points</th><th>Behind</th>'
             '<th>Starts</th><th>1st</th><th>2nd</th><th>3rd</th><th>4th</th><th>5th</th><th>Win %%</th><th>ITM %%</th><th>Earnings</th>%s</tr></thead><tbody>%s</tbody></table></div></div>'
             % (('<th>%s</th>' % _X(l7_txt)) if long_range else '', ''.join(body)))
    head = ('<div class="bhead"><h2 class="sec">Full board</h2><div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center"><p>Move compares points places with %s. Click a row for more.</p>'
            '<div class="seg" role="group" aria-label="Sort by">%s</div></div></div>' % (cmp_txt, segs))
    # how points work, from this residency's own rules
    pts = rule['points']
    hi = max(pts) or 1
    last = max([i for i, p in enumerate(pts) if p] or [-1]) + 1
    cols = ''.join('<div><i style="height:%dpx"></i><b>%s</b><small>%s</small></div>' % (max(3, int(round(56.0 * p / hi))), _X('%g' % p), _ordinal(i + 1)) for i, p in enumerate(pts))
    bon = rule['bonus']
    bonus = ''.join('<span class="chip">%s %s</span>' % (lab, _X('%g' % bon[k])) for k, lab in (('stk', 'Stakes'), ('g3', 'G3'), ('g2', 'G2'), ('g1', 'G1')))
    any_bonus = any(bon[k] for k in bon)
    btxt = ('Added for a win only.' if rule['bonus_on'] == 'win' else 'Added for any finish that earns points.') if any_bonus else 'No bonus is set.'
    work = ' &nbsp; '.join('%s %s &times; %s = <b>%s</b>' % (_f(c), names8[i] if i < 3 else _ordinal(i + 1), _X('%g' % pts[i]), _pts(c * pts[i]))
                           for i, c in enumerate(fins[:7]) if pts[i] and c)
    if lead['m']['bonus']:
        work += ' &nbsp; stakes bonus <b>%s</b>' % _pts(lead['m']['bonus'])
    rules = ('<section class="two"><div class="card pad"><h3>How points work</h3><p>Set by %s. Each finish earns points%s.</p><div class="pts7">%s</div>'
             '<div class="rl"><b>Stakes bonus</b>%s<span class="mute">%s</span></div><div class="rl"><b>Counts</b><span class="chip">All ages</span><span class="chip">All races</span></div>'
             '<p class="work">Worked out for %s: %s. Total <b>%s points</b>.</p></div>'
             '<div class="card pad"><h3>Reading the board</h3><ul class="legend" style="margin-top:10px">'
             '<li><span class="up">2</span><span>Places gained compared with %s</span></li><li><span class="dn">1</span><span>Places lost</span></li>'
             '<li><span class="eq">same</span><span>No change</span></li><li><span class="nw">new</span><span>No starts in the board it is compared with</span></li>'
             '<li><span class="pbar" style="margin:0;width:56px"><i style="width:60%%"></i></span><span>Points against the leader, who fills the bar</span></li>'
             '<li><span class="mute" style="font-weight:700">&minus;%s</span><span>Behind is the gap to 1st</span></li></ul></div></section>'
             % (_X(res), ('; %s and lower earn none' % _ordinal(last + 1)) if 0 < last < 8 else '', cols, bonus, btxt, _X(lead['name']), work or 'no scoring finishes',
                _pts(lead['pts']), _X(cmp_txt), _pts(lead['pts'] - second['pts']) if second else '0'))
    return sub, ticker, segs, spot + shelf + head + table + rules


# ---------------------------------------------------------------- the page
def _url(code, board, look, rng, **kw):
    dates = kw.pop('dates', None)
    if rng == 'custom' and dates:
        u = '/api/residency/live?code=%s&amp;board=%s&amp;look=%s&amp;from=%s&amp;to=%s' % (code, board, look, dates[0], dates[1])
    else:
        u = '/api/residency/live?code=%s&amp;board=%s&amp;look=%s&amp;range=%s' % (code, board, look, rng if rng != 'custom' else 'latest')
    for k, v in kw.items():
        if v not in (None, '', False):
            u += '&amp;%s=%s' % (k, v)
    return u


def _mono(name):
    w = [x for x in name.replace('-', ' ').split() if x[:1].isalnum()]
    return ((w[0][0] + w[1][0]) if len(w) > 1 else (w[0][:2] if w else 'R')).upper()


def site_document(store, roster, d_from, d_to, rule, code, board, look, rng, sort='pts', grade='All', minimum=None, bare=False):
    f, t = P._date(d_from, 'From'), P._date(d_to, 'To')
    days = (t - f).days + 1
    keep = dict(bare='1' if bare else None, dates=(d_from, d_to) if rng == 'custom' else None)
    title_name = dict(TABS)[board]
    base = _url(code, board, look, rng, **keep) + '&amp;'
    script, ticker, head = '', '', ''
    if board == 'tote':
        title = 'The Tote'
        sub, ticker, segs, inner = tote_site(store, roster, d_from, d_to, rule, sort, base)
        content = inner
        script = '<script>%s</script>' % P.TOTE_JS
    elif board == 'week':
        title, sub = 'Week in the Books', 'A card to share: the top three, the biggest jump, best in the money and stakes wins.'
        content = '<div class="wkwrap">' + P.week_page(store, roster, d_from, d_to, rule).replace('class="wk"', 'class="wk" style="margin-top:0"', 1) + '</div>'
    else:
        if board == 'rating':
            title, sub, inner = TR.site_inner(TR.board(store, roster, d_from, d_to))
        elif board in ('poll', 'top10'):
            title, sub, inner = poll_inner(P.polls(store, roster, d_from, d_to, 'all'), 'claiming' if board == 'poll' else 'overall')
        elif board == 'stakes':
            title, sub, head, inner = stakes_inner(store, roster, d_from, d_to, grade, base)
        elif board == 'crown':
            mn = default_min(days) if minimum is None else minimum
            title, sub, head, inner = crown_inner(store, roster, d_from, d_to, sort if sort in CROWN_SORTS else 'itm', mn, base)
        else:
            title, sub, inner = cards_inner(P.polls(store, roster, d_from, d_to, 'all'), roster)
        content = _board(title, head, inner)
    res = _res(roster)
    nav = ''.join('<a href="%s" %s>%s</a>' % (_url(code, k, look, rng, **keep), 'aria-current="page"' if k == board else '', _X(n)) for k, n in TABS)
    ropts = ''.join('<a href="%s" %s>%s</a>' % (_url(code, board, look, k, **dict(keep, dates=None)), 'aria-current="true"' if k == rng else '', n) for k, n in RANGE_NAMES)
    lopts = ''.join('<a href="%s" %s>%s</a>' % (_url(code, board, k, rng, **keep), 'aria-current="true"' if k == look else '', n) for k, n in LOOK_NAMES if k != 'paper' or look == 'paper')
    lo, hi = P.data_range(store)
    hidden = ''.join('<input type="hidden" name="%s" value="%s">' % (k, _X(str(v))) for k, v in (('code', code), ('board', board), ('look', look), ('bare', '1' if bare else ''), ('sort', sort if sort != 'pts' else ''),
                                                                                       ('grade', grade if grade != 'All' else ''), ('min', '' if minimum is None else minimum)) if v != '')
    form = ('<form method="get" action="/api/residency/live" class="dates">%s<label for="df">From</label><input id="df" type="date" name="from" value="%s" min="%s" max="%s" required>'
            '<label for="dt">to</label><input id="dt" type="date" name="to" value="%s" min="%s" max="%s" required><button type="submit">Show</button></form>'
            % (hidden, d_from, _X(lo or ''), _X(hi or ''), d_to, _X(lo or ''), _X(hi or '')))
    if bare:
        top = '<header class="hero lift"><div class="wrap"><div class="titlerow" style="margin-top:0"><h1 style="font-size:34px">%s</h1><p>%s</p></div>%s</div></header>' % (_X(title), sub, ticker)
        foot = ''
    else:
        top = ('<header class="hero lift"><div class="wrap"><div class="toprow"><div class="brand"><span class="mono" aria-hidden="true">%s</span><div><b>%s</b><span>Leaderboards</span></div></div>'
               '<div class="ctls"><div class="seg" role="group" aria-label="Dates">%s</div>%s<div class="seg" role="group" aria-label="Look">%s</div></div></div>'
               '<div class="titlerow"><h1>%s</h1><p>%s</p></div><nav class="tabs" aria-label="Boards">%s</nav>%s</div></header>'
               % (_X(_mono(res)), _X(res), ropts, form, lopts, _X(title), sub, nav, ticker))
        foot = '<p class="foot">Numbers come straight from the race database and update on their own. Data through %s, %d. Sim Data Center.</p>' % (_X(P._md(t)), t.year)
    return ('<!doctype html><html lang="en" data-look="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
            '<title>%s %s</title><style>%s%s</style></head><body>%s<main class="wrap">%s%s</main>%s</body></html>'
            % (look, _X(res), _X(title_name), NEW_CSS, _WEEK_CARD_CSS if board == 'week' else '', top, content, foot, script)).encode('utf-8')
