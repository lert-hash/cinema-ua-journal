#!/usr/bin/env python3
"""Cinema UA Journal: static SEO build.

Builds a real HTML page for every published article (/a/<slug>/), the journal
home (index.html = SPA + proper SEO head), sitemap.xml, news-sitemap.xml and
robots.txt. Run from the repo root:  python3 tools/build_static.py
"""
import hashlib, json, os, re, html, subprocess, datetime, urllib.request, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://journal.cinema.ua"
SB_URL = "https://upydvqzpruqdtfailhcq.supabase.co"
SB_KEY = "sb_publishable_z5yFlyvPunoiyLUv7hmNEQ_lhAGcOo-"
SITE_NAME = "Cinema UA Journal"
HOME_TITLE = "Cinema UA Journal: новини кіно, що подивитися, рецензії та прем'єри"
HOME_DESC = ("Український кіножурнал кінокомпанії Cinema UA: головні новини Голлівуду й українського кіно, "
             "що подивитися в кіно і вдома, рецензії, фестивалі, нагороди та кінотехнології. Щодня.")

SECMAP = {'Technology': 'Технології кіно', 'Interviews': 'Зірки', 'Інтервʼю': 'Зірки', "Інтерв'ю": 'Зірки'}
SECLABEL = {'Ukrainian Cinema': 'Українське кіно', 'Festivals & Awards': 'Фестивалі та нагороди', 'Industry': 'Індустрія',
            'Entertainment': 'Entertainment', 'Технології кіно': 'Технології кіно', 'Рецензії': 'Рецензії', 'Зірки': 'Зірки та інтервʼю'}
MONTHS = ['січня', 'лютого', 'березня', 'квітня', 'травня', 'червня', 'липня', 'серпня', 'вересня', 'жовтня', 'листопада', 'грудня']

# seed issue-1 stories that live inside club.html (not in the DB)
SEED_SLUGS = {7001: 'fincher-ai-cinema', 7002: 'thanksgiving-box-office-hunger-games-hexed',
              7003: 'netflix-radford-studio-center', 7004: 'poff-tallinn-grand-prix-2026',
              7005: 'mashyna-chasu-maidan', 7006: 'tekhnika-tyzhnia-sony-fx5'}
SEED_DATES = {7001: '2026-11-25', 7002: '2026-11-28', 7003: '2026-11-24', 7004: '2026-11-20', 7005: '2026-11-19', 7006: '2026-11-26'}


def sec_label(sec):
    sec = SECMAP.get(sec, sec or 'Entertainment')
    return SECLABEL.get(sec, sec)


RUB_SLUG = {"Що подивитися": "shcho-podyvytysia", "Entertainment": "rozvagy", "Ukrainian Cinema": "ukrainske-kino",
            "Technology": "tekhnolohii-kino", "Технології кіно": "tekhnolohii-kino", "Festivals & Awards": "festyvali-ta-nahorody",
            "Industry": "industriia", "Рецензії": "retsenzii", "Зірки": "zirky", "Інтервʼю": "zirky", "Зірки та інтерв'ю": "zirky"}
def rub_slug(sec):
    lab = sec_label(sec)
    for k in (sec, SECMAP.get(sec, sec), lab):
        if k in RUB_SLUG:
            return RUB_SLUG[k]
    return re.sub(r'[^a-z0-9]+', '-', (lab or 'rozvagy').lower()).strip('-') or 'rozvagy'


def norm(t):
    return re.sub(r'[^a-zа-яіїєґ0-9]+', '', (t or '').lower())


_DB_CACHE = None
def fetch_db():
    global _DB_CACHE
    if _DB_CACHE is not None:
        return _DB_CACHE
    url = (SB_URL + "/rest/v1/articles?select=id,slug,section,title,dek,excerpt,body,hero_url,credit,imdb,is_ai,published_at"
           "&status=eq.published&order=published_at.desc&limit=1000")
    req = urllib.request.Request(url, headers={'apikey': SB_KEY, 'Accept-Profile': 'cinema'})
    _DB_CACHE = json.load(urllib.request.urlopen(req, timeout=60))
    return _DB_CACHE


def fetch_seeds():
    s = open(os.path.join(ROOT, 'club.html'), encoding='utf-8').read()
    i = s.index('const ARTICLES=[')
    j = i + len('const ARTICLES=')
    depth = 0
    for k in range(j, len(s)):
        if s[k] == '[':
            depth += 1
        elif s[k] == ']':
            depth -= 1
            if depth == 0:
                end = k + 1
                break
    js = 'const ARTICLES=' + s[j:end] + ';\nconsole.log(JSON.stringify(ARTICLES));'
    out = subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout
    return [a for a in json.loads(out) if a['id'] in SEED_SLUGS]


def parse_dt(v):
    if not v:
        return None
    v = v.replace('Z', '+00:00')
    try:
        return datetime.datetime.fromisoformat(v)
    except ValueError:
        return datetime.datetime.fromisoformat(v[:10] + 'T12:00:00+02:00')


def uk_date(dt):
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}"


def strip_tags(t):
    return re.sub(r'<[^>]+>', '', t or '')


# ===== SEO helpers (Dec 2026) =====
_TR = {'а':'a','б':'b','в':'v','г':'h','ґ':'g','д':'d','е':'e','є':'ie','ж':'zh','з':'z','и':'y','і':'i','ї':'i','й':'i',
       'к':'k','л':'l','м':'m','н':'n','о':'o','п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f','х':'kh','ц':'ts','ч':'ch',
       'ш':'sh','щ':'shch','ь':'','ю':'iu','я':'ia','ъ':'','ы':'y','э':'e','ё':'io',"'":'','ʼ':'','’':''}
_STOP = {'i','ta','v','u','z','iz','na','do','za','pro','dlia','vid','yak','shcho','a','the','of','and'}

def translit_slug(title, max_words=7):
    """Readable Latin slug from a Ukrainian headline (KMU 2010 style)."""
    t = strip_tags(title or '').lower()
    t = ''.join(_TR.get(ch, ch) for ch in t)
    words = [w for w in re.split(r'[^a-z0-9]+', t) if w]
    keep = [w for w in words if w not in _STOP and len(w) > 1] or words
    return '-'.join(keep[:max_words])[:80].strip('-') or 'stattia'

ROBOT_SLUG = re.compile(r'^cu-news-\d{8}-\d+$')
SLUG_REDIRECTS = {}   # old slug -> new slug, written to .htaccess as 301
AUTHOR_REDIRECTS = {}  # author page with no articles -> author page that has them (301)

IMG_DIR = os.path.join('journal', 'press', 'auto')

def localize_img(url, key):
    """Copy a remote image to our own host (journal/press/auto/<key>.jpg), max 1600px wide.
    Returns a site-relative path, or the original URL if the download fails."""
    if not url or not url.startswith('http') or url.startswith(SITE):
        return url
    rel = os.path.join(IMG_DIR, key + '.jpg')
    path = os.path.join(ROOT, rel)
    if os.path.exists(path):
        return '/' + rel.replace(os.sep, '/')
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; CinemaUAJournalBot/1.0)'})
        data = urllib.request.urlopen(req, timeout=30).read(15_000_000)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(data)).convert('RGB')
            if im.width > 1600:
                im = im.resize((1600, round(im.height * 1600 / im.width)), Image.LANCZOS)
            im.save(path, 'JPEG', quality=82, optimize=True, progressive=True)
        except ImportError:
            if not data[:3] == b'\xff\xd8\xff':
                return url
            open(path, 'wb').write(data)
        return '/' + rel.replace(os.sep, '/')
    except Exception as e:
        print('image localize failed', key, url, e)
        return url

def localize_body(body, slug):
    out, n = [], 0
    for p in body:
        p = str(p)
        if '<img' in p and 'src="http' in p:
            def _sub(m):
                nonlocal n
                n += 1
                return 'src="' + localize_img(m.group(1), f"{slug}-{n}") + '"'
            p = re.sub(r'src="(https?://[^"]+)"', _sub, p)
        out.append(p)
    return out

def cut_headline(t, limit=110):
    t = strip_tags(t)
    if len(t) <= limit:
        return t
    cut = t[:limit].rsplit(' ', 1)[0].rstrip(' ,:;—-')
    return cut + '…'


def abs_url(u):
    if not u:
        return None
    if u.startswith('http'):
        return u
    return SITE + '/' + u.lstrip('/')



def card_img(u):
    """Cards are ~360px wide: serve the 960px .m.jpg copy instead of the full hero when it exists."""
    p = (u or '').replace(SITE + '/', '', 1)
    if p.endswith('.jpg') and not p.endswith('.m.jpg') and not p.startswith('http'):
        m = p[:-4] + '.m.jpg'
        if os.path.exists(os.path.join(ROOT, m)):
            return SITE + '/' + m
    return u


# ===== HERO LAW =====
# A: every article hero is a landscape still (w/h >= 1.5, width >= 1200). Always look for this first.
# B: only a poster exists -> compact "poster card" layout (blurred poster band + sharp poster), never a giant poster.
# Every build prints which articles fell to B so a proper still can be found for them.
def hero_law(it):
    h = it.get('hero')
    if h and not it.get('tall'):
        lp = os.path.join(ROOT, h.lstrip('/')) if not h.startswith('http') else None
        if lp and os.path.exists(lp):
            try:
                from PIL import Image
                w, hh = Image.open(lp).size
                if w / hh < 1.2:
                    return 'B'  # portrait or square: a poster, not a still
                return 'A' if (w / hh >= 1.5 and w >= 1200) else 'A-'  # landscape but small/4:3: rendered as A, flagged for a better still
            except Exception:
                return 'A'
        return 'A'
    return 'B' if (h or it.get('poster')) else 'NONE'


# ===== REAL "last modified" dates =====
# a/modified.json keeps a content hash per article. When title, dek, body or hero change in the DB,
# the next build stamps the article with the current time (schema dateModified, sitemap lastmod).
# First sight of an article: modified = published.
MOD_FILE = os.path.join('a', 'modified.json')

def stamp_modified(items):
    p = os.path.join(ROOT, MOD_FILE)
    try:
        led = json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        led = {}
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    for it in items:
        old = led.get(it['slug'])
        if old and old.get('h') == it['hash']:
            m = parse_dt(old.get('m'))
        else:
            m = now if old else it['dt']
            led[it['slug']] = {'h': it['hash'], 'm': m.isoformat() if m else None}
        if m and it['dt'] and m < it['dt']:
            m = it['dt']
        it['mod'] = m or it['dt']
    json.dump(led, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)


def collect():
    films = json.load(open(os.path.join(ROOT, 'film-images.json'), encoding='utf-8'))
    items = []
    seen = set()
    for a in fetch_seeds():
        dt = parse_dt(SEED_DATES[a['id']] + 'T10:00:00+02:00')
        items.append(dict(site_id=a['id'], ai=a.get('ai', True) is not False, slug=SEED_SLUGS[a['id']], sec=a.get('sec'), title=a['title'], dek=a.get('dek') or a.get('ex') or '',
                          body=a.get('body') or [], hero=a.get('heroUrl'), tall=bool(a.get('heroTall')), credit=a.get('credit'), imdb=a.get('imdb'), dt=dt))
        seen.add(norm(a['title']))
    for r in fetch_db():
        if norm(r['title']) in seen:
            continue
        seen.add(norm(r['title']))
        body = r['body'] if isinstance(r['body'], list) else ([str(r['body'])] if r['body'] else [])
        items.append(dict(site_id=900000 + int(r['id']), ai=r.get('is_ai', True) is not False, slug=r['slug'], db_slug=r['slug'], sec=r.get('section'), title=r['title'], dek=r.get('dek') or r.get('excerpt') or '',
                          body=body, hero=r.get('hero_url'), tall=False, credit=r.get('credit'), imdb=r.get('imdb'), dt=parse_dt(r.get('published_at'))))
    taken = {it['slug'] for it in items}
    for it in items:
        if ROBOT_SLUG.match(it['slug'] or ''):
            new = translit_slug(it['title'])
            while new in taken:
                new += '-' + (it['dt'].strftime('%Y%m%d') if it['dt'] else 'n')
            taken.add(new)
            SLUG_REDIRECTS[it['slug']] = new
            it['slug'] = new
    for it in items:
        it['hash'] = hashlib.sha1(json.dumps([it['title'], it['dek'], it['body'], it['hero']], ensure_ascii=False).encode('utf-8')).hexdigest()[:12]
        if not (it['slug'].startswith('cu-seed')):
            it['hero'] = localize_img(it['hero'], it['slug'] + '-hero')
            it['body'] = localize_body(it['body'], it['slug'])
        it['poster'] = films.get(it['imdb']) if it['imdb'] else None
        it['image'] = abs_url(it['hero']) or it['poster']
        it['law'] = hero_law(it)
        it['url'] = f"{SITE}/a/{it['slug']}/"
        words = len(strip_tags(' '.join(it['body'])).split())
        it['rmin'] = max(1, round(words / 200))
        it['thin'] = it['slug'].startswith('cu-seed') or words < 100
    items.sort(key=lambda x: x['dt'] or datetime.datetime(2000, 1, 1, tzinfo=datetime.timezone.utc), reverse=True)
    return items


CSS = """
:root{--ink:#141414;--ink2:#4a4a4a;--mut:#8a8a8a;--rule:#e6e2da;--accent:#c8102e;--gold:#b8860b;
--serif:"Playfair Display",Georgia,serif;--read:"Lora",Georgia,serif;--sans:"Manrope",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
*{box-sizing:border-box}html,body{margin:0;background:#fff;color:var(--ink)}
body{font-family:var(--sans);-webkit-font-smoothing:antialiased}
a{color:inherit}
.top{display:none} /* 12.12: one logo only, the masthead */
.mast{position:sticky;top:0;z-index:20;background:rgba(255,255,255,.72);-webkit-backdrop-filter:saturate(180%) blur(20px);backdrop-filter:saturate(180%) blur(20px);padding-top:calc(env(safe-area-inset-top,0px) + 10px)!important}.fback{display:none}@media (max-width:760px){.fback{display:inline-flex;align-items:center;gap:8px;position:fixed;left:14px;bottom:calc(14px + env(safe-area-inset-bottom,0px));z-index:50;height:52px;padding:0 22px 0 18px;border-radius:999px;background:rgba(20,20,20,.86);-webkit-backdrop-filter:saturate(180%) blur(18px);backdrop-filter:saturate(180%) blur(18px);border:1px solid rgba(255,255,255,.14);color:#fff;font:700 16px var(--sans,system-ui);text-decoration:none;box-shadow:0 8px 24px rgba(0,0,0,.30)}}
.mast .hm{position:absolute;left:8px;top:50%;transform:translateY(-50%);display:flex;align-items:center;justify-content:center;width:44px;height:44px;font-size:20px;text-decoration:none;color:var(--ink)}.fbk{display:none}@media(max-width:760px){.mast .hm{display:none}.fbk{display:flex;align-items:center;justify-content:center;position:fixed;top:auto;left:6px;bottom:calc(env(safe-area-inset-bottom,0px) + 6px);transform:none;width:76px;height:76px;z-index:120;font-size:0;-webkit-tap-highlight-color:transparent;touch-action:manipulation}.fbk::before{content:"";position:absolute;left:9px;top:9px;width:58px;height:58px;border-radius:50%;background:rgba(245,245,245,.72);border:1px solid rgba(0,0,0,.10);box-shadow:0 6px 22px rgba(0,0,0,.18);-webkit-backdrop-filter:saturate(180%) blur(22px);backdrop-filter:saturate(180%) blur(22px);box-sizing:border-box}.fbk::after{content:"";position:relative;width:13px;height:13px;border-left:2.6px solid #111;border-bottom:2.6px solid #111;border-radius:1.5px;transform:translateX(3px) rotate(45deg)}.fbk:active::before{transform:scale(.92);background:rgba(255,255,255,.9)}body{padding-bottom:84px}}
.allbtn{display:inline-flex;align-items:center;justify-content:center;min-height:48px;padding:0 26px;border-radius:999px;background:var(--ink);color:#fff!important;font-weight:800;letter-spacing:.14em;text-transform:uppercase;font-size:13px;text-decoration:none}
.top .in{max-width:1180px;margin:0 auto;width:100%;padding:0 22px;display:flex;align-items:center;justify-content:space-between}
.top img{height:22px;display:block}
.top nav a{color:#f4efe4;font-size:12px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;text-decoration:none;opacity:.8;margin-left:18px}
.top nav a:hover{opacity:1}
.mast{text-align:center;padding:26px 16px 12px;border-bottom:1px solid var(--ink);max-width:1180px;margin:0 auto}
.mast .eb{font-size:11px;font-weight:800;letter-spacing:.28em;text-transform:uppercase;color:var(--ink2)}
.mast a.lg{display:inline-block;font-family:var(--serif);font-weight:900;font-size:clamp(30px,6vw,54px);line-height:1;text-decoration:none;margin-top:8px}
.mast a.lg i{font-style:normal;color:var(--gold)}
article{max-width:760px;margin:0 auto;padding:0 20px}
.hero{max-width:1100px;margin:28px auto 0;padding:0 20px}
.hero figure{margin:0;position:relative}
.hero img{width:100%;display:block;max-height:640px;object-fit:cover}
.hero.tall img{max-height:none;width:auto;max-width:100%;height:min(70vh,640px);margin:0 auto;object-fit:contain;background:#ece9e2}
.hero.b .pb{position:relative;overflow:hidden;background:#16120f;height:clamp(230px,42vw,380px);display:flex;align-items:center;justify-content:center}.hero.b .bgb{position:absolute;inset:-30px;width:calc(100% + 60px);height:calc(100% + 60px);max-height:none;object-fit:cover;filter:blur(28px) brightness(.45) saturate(1.2)}.hero.b .pc{position:relative;width:auto;height:86%;max-height:none;object-fit:contain;box-shadow:0 14px 36px rgba(0,0,0,.55);border-radius:3px}
.hero figcaption{font-family:var(--sans,system-ui);font-size:10px;line-height:1.4;letter-spacing:.02em;color:#9a9a9a;margin-top:7px;text-align:right}.body p.srcs{font-family:var(--sans,system-ui);font-size:11px;line-height:1.55;letter-spacing:.02em;color:#9a9a9a;margin:30px 0 0;padding-top:12px;border-top:1px solid #eee;font-style:normal}.body p.srcs a{color:inherit}.body figure.inl{margin:30px 0 34px}.body figure.inl img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#ececec}.body figure.inl figcaption{margin-top:7px;text-align:right;font-family:var(--sans,system-ui);font-size:10px;line-height:1.4;letter-spacing:.02em;color:#9a9a9a}@media (max-width:640px){.body figure.inl{margin:24px -18px 28px}.body figure.inl figcaption{padding:0 18px;font-size:9.5px}}
.k{display:block;text-align:center;margin:16px 0 0;padding:14px 0;font-size:11px;font-weight:800;letter-spacing:.2em;text-transform:uppercase;color:var(--accent);text-decoration:none}
h1{font-family:var(--serif);font-weight:900;font-size:clamp(30px,5vw,52px);line-height:1.06;text-align:center;margin:0 0 16px;letter-spacing:-.01em}
.dek{font-family:var(--read);font-size:clamp(18px,2vw,22px);line-height:1.5;color:var(--ink2);text-align:center;margin:0 0 20px}
.by{display:flex;justify-content:center;gap:14px;flex-wrap:wrap;border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:12px 0;font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--mut)}
.body{font-family:var(--read);font-size:19px;line-height:1.75;color:#222;margin-top:26px}
.body p{margin:0 0 1.15em}
.t26p{float:left;width:96px;height:auto;aspect-ratio:2/3;object-fit:cover;margin:4px 18px 10px 0;border-radius:4px;box-shadow:0 2px 10px rgba(0,0,0,.18)}
p:has(> .t26p){overflow:hidden}
.t26h{display:block;font-family:'Playfair Display',Georgia,serif;font-size:1.45em;font-weight:900;line-height:1.2;margin:1.4em 0 .2em}
.t26s{font-family:system-ui,-apple-system,sans-serif;font-size:.78em;letter-spacing:.02em;color:#8a7a5c}
.t26w{font-family:system-ui,-apple-system,sans-serif;font-size:.85em;color:#b0302a}
@media(max-width:560px){.t26p{width:76px;margin-right:12px}}

.body p:first-child::first-letter{float:left;font-family:var(--serif);font-weight:900;font-size:4.3em;line-height:.82;padding:6px 10px 0 0;color:var(--ink)}
.body a{color:var(--accent);text-decoration:none}.body a:hover{text-decoration:underline}
.end{text-align:center;color:var(--accent);letter-spacing:.6em;margin:26px 0}
.share{border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:22px 0;text-align:center}
.share h3{font-size:11px;font-weight:800;letter-spacing:.22em;text-transform:uppercase;color:var(--mut);margin:0 0 14px}
.share .row{display:flex;flex-wrap:wrap;gap:10px;justify-content:center}
.share a,.share button{display:inline-flex;align-items:center;gap:8px;padding:10px 16px;border:1px solid #d9d4cb;border-radius:999px;background:#fff;color:#111;font:700 13px var(--sans);text-decoration:none;cursor:pointer}
.share b{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:50%;color:#fff;font-size:12px}
.fb b{background:#1877f2}.tg b{background:#229ed9}.wa b{background:#25d366}.vb b{background:#7360f2}.x b{background:#111}
.more{max-width:1100px;margin:44px auto 0;padding:0 20px}
.more h2{font-family:var(--serif);font-size:28px;margin:0 0 16px;padding-bottom:10px;border-bottom:2px solid var(--ink)}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:26px 22px}
.card{text-decoration:none;display:block}
.card .im{aspect-ratio:3/2;background:#111;overflow:hidden}
.card .im img{width:100%;height:100%;object-fit:cover;display:block}
.card .s{font-size:11px;font-weight:800;letter-spacing:.16em;text-transform:uppercase;color:var(--accent);margin:10px 0 6px}
.card h3{font-family:var(--serif);font-size:19px;line-height:1.2;margin:0}
.card:hover h3{text-decoration:underline}
.about{max-width:1100px;margin:56px auto 0;background:#0b0a08;color:#f4efe4;padding:40px;display:grid;grid-template-columns:1fr 2fr;gap:30px;align-items:center}
.about img{width:100%;max-width:300px}
.about p{font-family:var(--read);font-size:17px;line-height:1.6;color:#e4ddd0;margin:0 0 10px}
.about a{color:#f6c000}
footer{max-width:1100px;margin:40px auto;padding:20px;border-top:1px solid var(--ink);display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;font-size:12px;color:var(--mut)}
@media (max-width:760px){.grid{grid-template-columns:1fr 1fr}.about{grid-template-columns:1fr;margin:40px 20px 0}.top nav a.hide-m{display:none}.body{font-size:18px}}
@media (max-width:640px){.top{height:54px}.top img{height:19px}.mast{padding:10px 16px 8px}.mast .eb{display:none}.mast a.lg{font-size:24px;margin-top:0}.hero{padding:0;margin-top:0}.hero figcaption{padding:0 14px;font-size:9.5px}.hero.b .pb{height:240px}article{padding:0 18px}.k{text-align:left;margin:20px 0 8px}h1{text-align:left;font-size:29px;line-height:1.12;margin-bottom:12px}.dek{text-align:left;font-size:18px;line-height:1.5;margin-bottom:16px}.by{justify-content:flex-start;gap:10px;font-size:11px}.body{font-size:18px;line-height:1.7;margin-top:22px}.body p:first-child::first-letter{font-size:3.5em;padding:5px 8px 0 0}.share a,.share button{padding:11px 14px}.more{padding:0 18px}.more h2{font-size:24px}.card h3{font-size:16px}}
@media (max-width:460px){.grid{grid-template-columns:1fr 1fr;gap:20px 14px}.card .s{font-size:10px;letter-spacing:.12em}}
"""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=Manrope:wght@400;700;800&family=Lora:wght@400;500&display=swap" rel="stylesheet">')


def esc(t):
    return html.escape(t or '', quote=True)


AUTHORS = {
    "vova-lert": {"name": "Вова Лерт", "role": "Засновник Cinema UA, кінорежисер", "about": "Засновник Cinema UA і журналу, кінорежисер. Пише про те, як знімають великі фільми: камери, плівку, операторську роботу, а також добірки «Що подивитися» і рецензії.", "rubs": ["Technology", "Що подивитися", "Рецензії"]},
    "valeriia-didenko": {"name": "Валерія Діденко", "role": "Авторка", "about": "Авторка Cinema UA Journal. Пише про українське кіно: прем'єри, фестивалі, нові фільми українських режисерів і їхній шлях у світі.", "rubs": ["Ukrainian Cinema"]},
    "vita-zyma": {"name": "Віта Зима", "role": "Авторка", "about": "Авторка Cinema UA Journal. Пише про голлівудські прем'єри, зірок і найгучніші новини кіно.", "rubs": ["Entertainment", "Зірки"]},
    "volodymyr-kokhnovych": {"name": "Володимир Кохнович", "role": "Автор", "about": "Автор Cinema UA Journal. Пише про кінофестивалі, нагороди і кіноіндустрію.", "rubs": ["Festivals & Awards", "Industry"]},
    # Articles prepared with AI tools (is_ai) are signed by the newsroom, not by a person (Google News transparency).
    "redaktsiia": {"name": "Редакція Cinema UA Journal", "role": "Редакція", "about": "Матеріали, підготовлені редакцією Cinema UA Journal з використанням інструментів штучного інтелекту і перевірені за відкритими джерелами. Як ми працюємо, описано в редакційній політиці.", "rubs": ["Що подивитися", "Entertainment", "Ukrainian Cinema", "Festivals & Awards", "Industry", "Technology", "Рецензії", "Зірки"], "org": True},
}

def author_of(it):
    if it.get('ai', True):
        return "redaktsiia"
    a = it.get('author')
    if a in AUTHORS:
        return a
    for k, v in AUTHORS.items():
        if a and v['name'] == a:
            return k
    rs = rub_slug(it['sec'])
    for k, v in AUTHORS.items():
        if not v.get('org') and rs in [rub_slug(r) for r in v['rubs']]:
            return k
    return "vova-lert"

def person_ld(k):
    v = AUTHORS[k]
    if v.get('org'):
        return {"@type": "Organization", "name": v['name'], "url": f"{SITE}/avtor/{k}/",
                "parentOrganization": {"@type": "Organization", "name": "Cinema UA", "url": "https://cinema.ua/"}}
    return {"@type": "Person", "name": v['name'], "url": f"{SITE}/avtor/{k}/", "jobTitle": v['role'], "worksFor": {"@type": "Organization", "name": "Cinema UA", "url": "https://cinema.ua/"}}


def article_page(it, items):
    title = strip_tags(it['title'])
    desc = strip_tags(it['dek'])[:300] or title
    img = it['image']
    pub = it['dt'].isoformat() if it['dt'] else None
    mod = it['mod'].isoformat() if it.get('mod') else pub
    ld = {
        "@context": "https://schema.org", "@type": "NewsArticle",
        "headline": cut_headline(title), "description": desc,
        "mainEntityOfPage": {"@type": "WebPage", "@id": it['url']},
        "datePublished": pub, "dateModified": mod, "inLanguage": "uk",
        "articleSection": sec_label(it['sec']),
        "author": person_ld(author_of(it)),
        "publisher": {"@type": "Organization", "name": "Cinema UA", "url": "https://cinema.ua/",
                      "logo": {"@type": "ImageObject", "url": SITE + "/icons/icon-512.png"}},
    }
    if img:
        ld["image"] = [img]
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": sec_label(it['sec']), "item": SITE + "/rubryka/" + rub_slug(it['sec']) + "/"},
        {"@type": "ListItem", "position": 3, "name": title, "item": it['url']}]}
    u = it['url']
    from urllib.parse import quote
    qu, qt = quote(u, safe=''), quote(title, safe='')
    hero = ''
    if img:
        cap = f"<figcaption>{esc(it['credit'])}</figcaption>" if it['credit'] else ''
        if it.get('law') in ('B', 'NONE'):
            hero = (f'<div class="hero b"><figure><div class="pb"><img class="bgb" src="{esc(img)}" alt="" aria-hidden="true">'
                    f'<img class="pc" src="{esc(img)}" alt="{esc(title)}" fetchpriority="high"></div>{cap}</figure></div>')
        else:
            hero = f'<div class="hero"><figure><img src="{esc(img)}" alt="{esc(title)}" fetchpriority="high">{cap}</figure></div>'
    def _bp(p):
        if re.match(r'^\s*<figure', str(p)):
            return str(p)
        if re.match(r'^\s*(<i>)?\s*Джерел[ао]\s*:', str(p)):
            return '<p class="srcs">' + re.sub(r'</?i>', '', str(p)) + '</p>'
        return f'<p>{p}</p>'
    body = ''.join(_bp(p) for p in it['body'])
    _pool = [x for x in items if x is not it and not x['thin'] and x['image']]
    more = ([x for x in _pool if rub_slug(x['sec']) == rub_slug(it['sec'])][:4] + [x for x in _pool if rub_slug(x['sec']) != rub_slug(it['sec'])])[:6]
    cards = ''.join(
        f'<a class="card" href="/a/{x["slug"]}/"><div class="im">' + (f'<img src="{esc(card_img(x["image"]))}" alt="{esc(strip_tags(x["title"]))}" loading="lazy" width="600" height="400">' if x['image'] else '') +
        f'</div><div class="s">{esc(sec_label(x["sec"]))}</div><h3>{esc(strip_tags(x["title"]))}</h3></a>' for x in more)
    date_h = uk_date(it['dt']) if it['dt'] else ''
    upd_h = (f'<time datetime="{mod}">Оновлено {uk_date(it["mod"])}</time>'
             if it.get('mod') and it['dt'] and it['mod'].date() > it['dt'].date() else '')
    tix = ''
    banner = ('<div class="cu-banner" role="img" aria-label="«Брудний Ангел», режисер Вова Лерт. Тільки в кінотеатрах з 7 січня" style="margin:22px 0;border-radius:12px;overflow:hidden;background:#0b0a08;aspect-ratio:3/1;line-height:0"><video src="/journal/banners/dirty-angel.mp4" poster="/journal/banners/dirty-angel.jpg" autoplay muted loop playsinline preload="metadata" width="1920" height="640" style="width:100%;height:100%;object-fit:cover;display:block"></video></div>') if it.get('sec') == 'Що подивитися' else ''
    for f in (fetch_films() or []):
        if f.get('rerelease') or not f.get('buy_url'):
            continue
        if f'«{f["title"]}'.lower() in title.lower():
            lab = 'Іде в кіно' if f['release_status'] == 'now' else 'Скоро в кіно'
            pst = ('/' + f['poster_url'].lstrip('/')) if f.get('poster_url') and not f['poster_url'].startswith('http') else (f.get('poster_url') or '')
            tix = (f'<a class="tix" href="{esc(f["buy_url"])}" target="_blank" rel="noopener" data-tix="{f["id"]}" data-title="{esc(f["title"])}" data-poster="{esc(pst)}"><span>{lab}</span>'
                   f'<b>Сеанси і квитки на «{esc(f["title"])}» →</b></a><script src="/journal/tix.js" defer></script>')
            break
    og_img = f'<meta property="og:image" content="{esc(img)}"><meta name="twitter:image" content="{esc(img)}">' if img else ''
    return f"""<!DOCTYPE html>
<html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)} | {SITE_NAME}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="{"noindex,follow" if it["thin"] else "index,follow,max-image-preview:large"}">
<link rel="canonical" href="{u}">
<meta property="og:type" content="article"><meta property="og:site_name" content="{SITE_NAME}"><meta property="og:locale" content="uk_UA">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{u}">
{og_img}<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}">
{f'<meta property="article:published_time" content="{pub}"><meta property="article:modified_time" content="{mod}">' if pub else ''}<meta property="article:section" content="{esc(sec_label(it['sec']))}">
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/icons/apple-touch-icon.png"><meta name="theme-color" content="#0b0a08">
{FONTS}
<style>{CSS}{FOOT_CSS}.tix{{display:flex;flex-direction:column;gap:4px;margin:18px 0 6px;padding:14px 18px;border-radius:14px;background:#111;color:#fff;text-decoration:none}}.tix span{{font:700 11px/1 var(--sans,system-ui);letter-spacing:.08em;text-transform:uppercase;color:#f6c000}}.tix b{{font-size:16px}}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<script type="application/ld+json">{json.dumps(crumbs, ensure_ascii=False)}</script>
</head><body>
<header class="top"><div class="in"><a href="https://cinema.ua/" aria-label="Cinema UA"><img src="/icons/cinema-ua-logo.svg" alt="Cinema UA" width="208" height="24"></a>
<nav><a href="/" >Журнал</a><a href="/afisha/">Афіша</a><a class="hide-m" href="https://cinema.ua/">Про компанію</a></nav></div></header>
<a class="fbk" href="/" aria-label="Назад" onclick="return !(document.referrer.indexOf(location.host)>-1&&history.length>1&&(history.back(),1))"></a><div class="mast"><a class="hm" href="/" aria-label="На головну журналу">←</a><div class="eb">Український кіножурнал · щодня</div><a class="lg" href="/">CINEMA <i>UA</i> JOURNAL</a></div>
{hero}
<article>
<a class="k" href="/rubryka/{rub_slug(it['sec'])}/">{esc(sec_label(it['sec']))}</a>
<h1>{esc(title)}</h1>
{f'<p class="dek">{esc(strip_tags(it["dek"]))}</p>' if it['dek'] else ''}
<div class="by"><a href="/avtor/{author_of(it)}/" rel="author" style="color:inherit">{esc(AUTHORS[author_of(it)]['name'])}</a>{f'<time datetime="{pub}">{date_h}</time>' if pub else ''}{upd_h}<span>{it['rmin']} хв читання</span></div>
{tix}{banner}<div class="body">{body}</div>
<div class="end">◆ ◆ ◆</div>
<div class="share"><h3>Поділитися</h3><div class="row">
<a class="fb" href="https://www.facebook.com/sharer/sharer.php?u={qu}" target="_blank" rel="noopener"><b>f</b>Facebook</a>
<a class="tg" href="https://t.me/share/url?url={qu}&amp;text={qt}" target="_blank" rel="noopener"><b>✈</b>Telegram</a>
<a class="wa" href="https://wa.me/?text={qt}%20{qu}" target="_blank" rel="noopener"><b>✆</b>WhatsApp</a>
<a class="vb" href="viber://forward?text={qt}%20{qu}"><b>☏</b>Viber</a>
<a class="x" href="https://twitter.com/intent/tweet?url={qu}&amp;text={qt}" target="_blank" rel="noopener"><b>𝕏</b>X</a>
<button onclick="navigator.clipboard&&navigator.clipboard.writeText('{u}').then(()=>{{this.textContent='Скопійовано ✓'}})">🔗 Скопіювати посилання</button>
</div></div>
</article>
<section class="more"><h2>Читайте також</h2><div class="grid">{cards}</div><p style="text-align:center;margin:30px 0 0"><a class="allbtn" href="/">Усі матеріали журналу →</a></p></section>
<section class="about"><div><img src="/icons/cinema-ua-logo.svg" alt="Cinema UA"></div><div><p>Cinema UA: українська кінокомпанія. Ми знімаємо кіно і розповідаємо про нього: щодня Cinema UA Journal збирає головне зі світу Голлівуду, українського кіно, фестивалів і кінотехнологій.</p><p><a href="https://cinema.ua/">cinema.ua</a></p></div></section>
{footer_html()}
</body></html>"""


def build_home(items):
    s = open(os.path.join(ROOT, 'club.html'), encoding='utf-8').read()
    lead = items[0] if items else None
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": SITE + "/", "inLanguage": "uk"},
          {"@context": "https://schema.org", "@type": "NewsMediaOrganization", "name": SITE_NAME, "url": SITE + "/",
           "logo": SITE + "/icons/icon-512.png", "parentOrganization": {"@type": "Organization", "name": "Cinema UA", "url": "https://cinema.ua/"}},
          {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [
              {"@type": "ListItem", "position": i + 1, "url": x['url'], "name": strip_tags(x['title'])} for i, x in enumerate([y for y in items if not y["thin"]][:20])]}]
    head = (f'<title>{esc(HOME_TITLE)}</title>\n<meta name="description" content="{esc(HOME_DESC)}">\n'
            f'<link rel="canonical" href="{SITE}/">\n<meta name="robots" content="index,follow,max-image-preview:large">\n'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="{SITE_NAME}"><meta property="og:locale" content="uk_UA">'
            f'<meta property="og:title" content="{esc(HOME_TITLE)}"><meta property="og:description" content="{esc(HOME_DESC)}"><meta property="og:url" content="{SITE}/">'
            + (f'<meta property="og:image" content="{esc(lead["image"])}">' if lead and lead['image'] else '') +
            '<meta name="twitter:card" content="summary_large_image">\n'
            + ''.join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld))
    s = re.sub(r'<title>[^<]*</title>', lambda m: head, s, count=1)
    # crawlable headline list for robots without JS (visible link list in noscript)
    links = ''.join(f'<li><a href="/a/{x["slug"]}/">{esc(strip_tags(x["title"]))}</a></li>' for x in items if not x['thin'])
    s = re.sub(r'<body[^>]*>', lambda m: m.group(0) + '\n<noscript><div style="max-width:900px;margin:30px auto;padding:0 20px;font-family:Georgia,serif"><h1>Cinema UA Journal</h1><ul>' + links + '</ul></div></noscript>', s, count=1)
    # visible static archive of latest articles (crawlable without JS, useful for readers)
    latest = [x for x in items if not x['thin']][:40]
    arch = ''.join(f'<li><a href="/a/{x["slug"]}/">{esc(strip_tags(x["title"]))}</a></li>' for x in latest)
    s = s.replace('</body>', '<nav class="cu-arch" aria-label="Останні статті журналу" style="max-width:1120px;margin:40px auto 30px;padding:0 20px;font-family:var(--sans,system-ui);font-size:14px;line-height:1.5"><h2 style="font-family:Georgia,serif;font-size:22px;margin:0 0 12px">Останні статті</h2><ul style="columns:2 320px;column-gap:32px;padding-left:18px;margin:0">' + arch + '</ul><p style="margin:14px 0 0"><a href="/afisha/">Афіша: що йде в кіно зараз →</a></p><p style="margin:10px 0 0;display:flex;flex-wrap:wrap;gap:6px 16px">' + ''.join(f'<a href="/rubryka/{rub_slug(r)}/">{esc(sec_label(r))}</a>' for r in RUB_ORDER) + '<a href="/pro-redaktsiiu/">Про редакцію</a><a href="/redaktsiina-polityka/">Редакційна політика</a><a href="/kontakty/">Контакти</a><a href="/rss.xml">RSS</a></p></nav>\n</body>', 1)
    # speed: ship published DB articles inside the page (no wait for Supabase on first paint)
    local = {it.get('db_slug') or it['slug']: it for it in items}
    rows = []
    for r in fetch_db()[:60]:   # the rest is loaded by cuLoadArticles() when the journal view opens
        r = dict(r, is_ai=True)
        it = local.get(r['slug'])
        if it:
            r['hero_url'] = it['hero']
            r['body'] = it['body']
            r['slug'] = it['slug']
        rows.append(r)
    inline = '<script>window.CU_DB_ROWS=' + json.dumps(rows, ensure_ascii=False).replace('</', '<\\/') + ';</script>\n'
    s = s.replace('<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>', inline + '<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>', 1)
    # one real H1 on the home page: section titles of the app become H2 (same look)
    s = re.sub(r'<h1 class="(vh|quizh|cmp-t)">(.*?)</h1>', r'<h2 class="\1">\2</h2>', s, flags=re.S)
    s = s.replace('h1.vh{', 'h1.vh,h2.vh{', 1)
    s = s.replace('<noscript><div style="max-width:900px;margin:30px auto;padding:0 20px;font-family:Georgia,serif"><h1>Cinema UA Journal</h1>',
                  '<noscript><div style="max-width:900px;margin:30px auto;padding:0 20px;font-family:Georgia,serif"><h2>Останні статті</h2>', 1)
    s = re.sub(r'(<body[^>]*>)', lambda m: m.group(1) + '\n<h1 style="position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);border:0">'
               + esc(HOME_TITLE) + '</h1>', s, count=1)
    open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(s)


def build_sitemaps(items):
    now = datetime.datetime.now(datetime.timezone.utc)
    urls = [f"<url><loc>{SITE}/</loc><lastmod>{now.date().isoformat()}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>",
            f"<url><loc>{SITE}/afisha/</loc><lastmod>{now.date().isoformat()}</lastmod><changefreq>daily</changefreq><priority>0.9</priority></url>"]
    urls += [f"<url><loc>{SITE}{u}</loc><lastmod>{now.date().isoformat()}</lastmod></url>" for u in EXTRA_URLS]
    for it in items:
        if it['thin']:
            continue
        lm = (it.get('mod') or it['dt'] or now).date().isoformat()
        img = f"<image:image><image:loc>{esc(it['image'])}</image:loc></image:image>" if it['image'] else ''
        urls.append(f"<url><loc>{it['url']}</loc><lastmod>{lm}</lastmod>{img}</url>")
    open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + '\n'.join(urls) + '\n</urlset>\n')
    recent = [it for it in items if it['dt'] and not it['thin'] and (now - it['dt']).days < 2]
    news = ''.join(
        f"<url><loc>{it['url']}</loc><news:news><news:publication><news:name>{SITE_NAME}</news:name><news:language>uk</news:language></news:publication>"
        f"<news:publication_date>{it['dt'].isoformat()}</news:publication_date><news:title>{esc(strip_tags(it['title']))}</news:title></news:news></url>\n" for it in recent)
    open(os.path.join(ROOT, 'news-sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n' + news + '</urlset>\n')
    open(os.path.join(ROOT, 'robots.txt'), 'w').write(
        f"User-agent: *\nAllow: /\nDisallow: /club.html\n\nSitemap: {SITE}/sitemap.xml\nSitemap: {SITE}/news-sitemap.xml\n")
    # slug map for the SPA (share links, crawlable anchors)
    open(os.path.join(ROOT, 'journal', 'slugs.json'), 'w', encoding='utf-8').write(
        json.dumps({str(it['site_id']): it['slug'] for it in items}, ensure_ascii=False))
    return len(recent)


def build_assets():
    # light poster map for journal mode: only films referenced by the journal
    src = open(os.path.join(ROOT, 'club.html'), encoding='utf-8').read()
    ids = set(re.findall(r'tt\d{7,8}', src)) | {r['imdb'] for r in fetch_db() if r.get('imdb')}
    full = json.load(open(os.path.join(ROOT, 'film-images.json'), encoding='utf-8'))
    lite = {k: v for k, v in full.items() if k in ids}
    json.dump(lite, open(os.path.join(ROOT, 'journal', 'fi.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    # medium card images (960px) next to every local press photo
    try:
        from PIL import Image
    except ImportError:
        return
    import glob
    for f in glob.glob(os.path.join(ROOT, 'journal', '**', '*.jpg'), recursive=True):
        if f.endswith('.m.jpg'):
            continue
        m = f[:-4] + '.m.jpg'
        if os.path.exists(m) and os.path.getmtime(m) >= os.path.getmtime(f):
            continue
        im = Image.open(f).convert('RGB')
        if im.width > 960:
            im = im.resize((960, round(im.height * 960 / im.width)), Image.LANCZOS)
        im.save(m, 'JPEG', quality=74, optimize=True, progressive=True)


AF_CSS = """
.af{max-width:1120px;margin:0 auto;padding:0 20px 40px}
.af h1{text-align:left;font-family:'Playfair Display',Georgia,serif;font-size:clamp(30px,5vw,48px);line-height:1.08;margin:26px 0 10px}
.af .lead{font-size:18px;line-height:1.55;color:#444;max-width:760px;margin:0 0 8px}
.af .upd{font-size:12px;color:#888;letter-spacing:.04em;margin:0 0 24px}
.af h2{font-family:'Playfair Display',Georgia,serif;font-size:28px;margin:34px 0 16px;border-top:2px solid #111;padding-top:14px}
.afg{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:22px}
.afc{display:flex;flex-direction:column;background:#fff;border:1px solid #e8e4dc;border-radius:14px;overflow:hidden}
.afc .im{position:relative;aspect-ratio:600/412;background:#eee}
.afc .im img{width:100%;height:100%;object-fit:cover;display:block}
.afc .tag{position:absolute;left:10px;top:10px;background:rgba(255,255,255,.82);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);font:700 11px/1 var(--sans,system-ui);letter-spacing:.06em;text-transform:uppercase;padding:6px 9px;border-radius:999px;color:#111}
.afc .tag.hot{background:#f6c000}
.afc .tx{padding:14px 16px 16px;display:flex;flex-direction:column;gap:6px;flex:1}
.afc h3{font-family:'Playfair Display',Georgia,serif;font-size:21px;line-height:1.15;margin:0}
.afc .mt{font-size:12.5px;color:#777;line-height:1.4}
.afc p{font-size:14.5px;line-height:1.5;color:#333;margin:4px 0 6px;flex:1}
.afc .bt{display:flex;flex-wrap:wrap;gap:8px;margin-top:4px}
.afc .bt a{font:700 13.5px/1 var(--sans,system-ui);padding:11px 14px;border-radius:999px;text-decoration:none}
.afc .buy{background:#111;color:#fff}
.afc .rd{background:#f2efe8;color:#111}
.af .note{font-size:12px;color:#888;margin-top:26px}
"""

_FILMS=None
EXTRA_URLS=[]
def fetch_films():
    global _FILMS
    if _FILMS is not None:
        return _FILMS
    url = (SB_URL + "/rest/v1/films?select=id,title,orig_title,year,genres,runtime,director,overview,poster_url,buy_url,"
           "release_status,release_date,rerelease,imdb&release_status=in.(now,soon)")
    req = urllib.request.Request(url, headers={'apikey': SB_KEY, 'Accept-Profile': 'cinema'})
    try:
        _FILMS = json.load(urllib.request.urlopen(req, timeout=60))
    except Exception as e:
        print('afisha: films fetch failed', e)
        _FILMS = []
    return _FILMS

UK_MON = ['січня','лютого','березня','квітня','травня','червня','липня','серпня','вересня','жовтня','листопада','грудня']

def build_afisha(items):
    films = fetch_films()
    if not films:
        return
    def rel(f):
        keys = [k.lower() for k in {f['title'], (f['title'] or '').split(':')[0]} if k and len(k) > 3]
        best = None
        for it in items:
            t = strip_tags(it['title']).lower()
            if it['thin'] or not any(f'«{k}' in t for k in keys):
                continue
            # a dedicated page (title starts with the film name, a release-date guide) beats a passing mention
            rank = (2 if any(t.startswith(f'«{k}') for k in keys) else 0) + (1 if 'дата виходу' in t else 0)
            if best is None or rank > best[0]:
                best = (rank, it)
        return best[1] if best else None
    def card(f):
        g = ', '.join((f.get('genres') or [])[:3])
        rt = f"{f['runtime']//60} год {f['runtime']%60:02d} хв" if f.get('runtime') else ''
        meta = ' · '.join(x for x in [g, rt] if x)
        sub = ' · '.join(x for x in [f.get('orig_title') or '', str(f['year']) if f.get('year') else ''] if x)
        tag = ''
        if f['release_status'] == 'soon' and f.get('release_date'):
            d = datetime.date.fromisoformat(f['release_date'])
            tag = f'<span class="tag hot">З {d.day} {UK_MON[d.month-1]}</span>'
        elif f.get('rerelease'):
            tag = '<span class="tag">Повторний прокат</span>'
        img = ('/' + f['poster_url'].lstrip('/')) if f.get('poster_url') and not f['poster_url'].startswith('http') else (f.get('poster_url') or '')
        a = rel(f)
        btn = (f'<a class="buy" href="{esc(f["buy_url"])}" target="_blank" rel="noopener"' + ('' if f.get('rerelease') else f' data-tix="{f["id"]}" data-title="{esc(f["title"])}" data-poster="{esc(img)}"') + '>Купити квиток</a>' if f.get('buy_url') else '')
        btn += (f'<a class="rd" href="/a/{a["slug"]}/">Читати в журналі</a>' if a else '')
        return (f'<div class="afc"><div class="im">' + (f'<img src="{esc(img)}" alt="«{esc(f["title"])}», постер" loading="lazy" width="600" height="412">' if img else '') +
                f'{tag}</div><div class="tx"><h3>{esc(f["title"])}</h3><div class="mt">{esc(sub)}</div><div class="mt">{esc(meta)}</div>'
                + (f'<div class="mt">Режисер: {esc(f["director"])}</div>' if f.get('director') else '') +
                f'<p>{esc(f.get("overview") or "")}</p><div class="bt">{btn}</div></div></div>')
    now = sorted([f for f in films if f['release_status'] == 'now'], key=lambda f: (bool(f.get('rerelease')), -(f.get('year') or 0), f['title']))
    soon = sorted([f for f in films if f['release_status'] == 'soon'], key=lambda f: f.get('release_date') or '9999')
    today = datetime.date.today()
    title = "Афіша кіно в Україні: що йде в кінотеатрах зараз"
    desc = f"Що подивитися в кіно: {len(now)} фільмів у прокаті України і найближчі прем'єри. Опис, жанр, тривалість і квитки. Оновлюється щодня."
    url = SITE + '/afisha/'
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": title, "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "item": {"@type": "Movie", "name": f['title'],
         **({"image": SITE + '/' + f['poster_url'].lstrip('/')} if f.get('poster_url') else {}),
         **({"director": {"@type": "Person", "name": f['director']}} if f.get('director') else {}),
         **({"description": f['overview']} if f.get('overview') else {}),
         **({"url": SITE + '/a/' + rel(f)['slug'] + '/'} if rel(f) else {})}} for i, f in enumerate(now + soon)]}
    og = f'<meta property="og:image" content="{SITE}/{now[0]["poster_url"]}">' if now and now[0].get('poster_url') else ''
    pg = f"""<!DOCTYPE html>
<html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)} | {SITE_NAME}</title><meta name="description" content="{esc(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{SITE_NAME}"><meta property="og:locale" content="uk_UA">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}">{og}
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/icons/apple-touch-icon.png"><meta name="theme-color" content="#ffffff">
{FONTS}<style>{CSS}{AF_CSS}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head><body>
<header class="top"><div class="in"><a href="https://cinema.ua/" aria-label="Cinema UA"><img src="/icons/cinema-ua-logo.svg" alt="Cinema UA" width="208" height="24"></a>
<nav><a href="/">Журнал</a><a href="/afisha/">Афіша</a></nav></div></header>
<a class="fbk" href="/" aria-label="Назад" onclick="return !(document.referrer.indexOf(location.host)>-1&&history.length>1&&(history.back(),1))"></a><div class="mast"><a class="hm" href="/" aria-label="На головну журналу">←</a><div class="eb">Український кіножурнал · щодня</div><a class="lg" href="/">CINEMA <i>UA</i> JOURNAL</a></div>
<main class="af"><h1>Афіша: що йде в кіно зараз</h1>
<p class="lead">Усі фільми, які зараз показують у кінотеатрах України, і найближчі прем'єри. До кожного фільму короткий опис, жанр, тривалість і пряме посилання на квитки.</p>
<p class="upd">Оновлено {today.day} {UK_MON[today.month-1]} {today.year} · {len(now)} фільмів у прокаті</p>
<h2>Зараз у кіно</h2><div class="afg">{''.join(card(f) for f in now)}</div>
{f'<h2>Скоро в кіно</h2><div class="afg">{"".join(card(f) for f in soon)}</div>' if soon else ''}
<p class="note">Репертуар за даними мережі кінотеатрів Multiplex, постери і описи: пресматеріали прокатників. Розклад сеансів і ціни дивіться на сайті кінотеатру.</p>
</main>
<footer><b>Cinema UA · Journal</b><span>© Cinema UA, Київ, {today.year}</span></footer>
<script src="/journal/tix.js" defer></script>
</body></html>"""
    d = os.path.join(ROOT, 'afisha'); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(pg)
    print(f"afisha: {len(now)} now, {len(soon)} soon")


RUB_ORDER = ["Що подивитися", "Entertainment", "Ukrainian Cinema", "Festivals & Awards", "Industry", "Technology", "Рецензії", "Зірки"]

def footer_html():
    rubs = ''.join(f'<a href="/rubryka/{rub_slug(r)}/">{esc(sec_label(r))}</a>' for r in RUB_ORDER)
    return (f'<footer class="cuf"><div class="cuf-r"><b>Рубрики:</b> {rubs}<a href="/afisha/">Афіша</a></div>'
            f'<div class="cuf-r"><a href="/pro-redaktsiiu/">Про редакцію</a><a href="/redaktsiina-polityka/">Редакційна політика</a>'
            f'<a href="/kontakty/">Контакти</a><a href="/rss.xml">RSS</a></div>'
            f'<div class="cuf-r"><b>Cinema UA · Journal</b><span>Факти з відкритих джерел · посилання наприкінці кожної статті · © Cinema UA, Київ, {datetime.date.today().year}</span></div></footer>')

FOOT_CSS = ".cuf{display:block!important}.cuf-r{display:flex;flex-wrap:wrap;gap:6px 16px;margin:0 0 10px;align-items:baseline}.cuf a{color:var(--ink2);text-decoration:none}.cuf a:hover{text-decoration:underline}"

def simple_page(path, title, desc, inner, ld=None, robots="index,follow,max-image-preview:large"):
    url = SITE + path
    lds = ''.join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ld or []))
    pg = f"""<!DOCTYPE html>
<html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)} | {SITE_NAME}</title><meta name="description" content="{esc(desc)}"><meta name="robots" content="{robots}">
<link rel="canonical" href="{url}"><link rel="alternate" type="application/rss+xml" title="{SITE_NAME}" href="{SITE}/rss.xml">
<meta property="og:type" content="website"><meta property="og:site_name" content="{SITE_NAME}"><meta property="og:locale" content="uk_UA">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}">
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/icons/apple-touch-icon.png"><meta name="theme-color" content="#ffffff">
{FONTS}<style>{CSS}{FOOT_CSS}.pg{{max-width:1100px;margin:0 auto;padding:0 20px 30px}}.pg h1{{text-align:left;margin:26px 0 12px}}.pg .lead{{font-family:var(--read);font-size:19px;line-height:1.6;color:var(--ink2);max-width:780px;margin:0 0 24px}}.pg .txt{{font-family:var(--read);font-size:18px;line-height:1.7;max-width:760px}}.pg .txt h2{{font-family:var(--serif);font-size:24px;margin:28px 0 8px}}</style>
{lds}</head><body>
<a class="fbk" href="/" aria-label="Назад" onclick="return !(document.referrer.indexOf(location.host)>-1&&history.length>1&&(history.back(),1))"></a><div class="mast"><a class="hm" href="/" aria-label="На головну журналу">←</a><div class="eb">Український кіножурнал · щодня</div><a class="lg" href="/">CINEMA <i>UA</i> JOURNAL</a></div>
<main class="pg">{inner}</main>
{footer_html()}
</body></html>"""
    d = os.path.join(ROOT, path.strip('/'))
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(pg)


def card_html(x):
    return (f'<a class="card" href="/a/{x["slug"]}/"><div class="im">' +
            (f'<img src="{esc(card_img(x["image"]))}" alt="{esc(strip_tags(x["title"]))}" loading="lazy" width="600" height="400">' if x['image'] else '') +
            f'</div><div class="s">{esc(uk_date(x["dt"])) if x["dt"] else ""}</div><h3>{esc(strip_tags(x["title"]))}</h3></a>')


RUB_DESC = {
    "Що подивитися": "Добірки фільмів і серіалів на будь-який настрій: що подивитися в кіно цього тижня, вдома на стрімінгах, з дітьми, на побачення і на свята.",
    "Entertainment": "Головні новини Голлівуду: прем'єри, трейлери, дати виходу, касові збори і найгучніші фільми року.",
    "Ukrainian Cinema": "Українське кіно: прем'єри, фестивалі, нові фільми українських режисерів і їхній шлях у світі.",
    "Festivals & Awards": "Кінофестивалі і нагороди: «Оскар», «Золотий глобус», Канни, Берлінале, Венеція, Sundance і українські фестивалі.",
    "Industry": "Кіноіндустрія: студії, угоди, касові збори, стрімінги і бізнес Голлівуду.",
    "Technology": "Технології кіно: камери, плівка, IMAX, операторська робота і як знімають великі фільми.",
    "Рецензії": "Рецензії та критика: що кажуть критики про нові фільми.",
    "Зірки": "Зірки та інтерв'ю: новини про акторів і режисерів, їхні нові ролі, заяви і кар'єру.",
}

def build_rubrics(items):
    made = []
    for r in RUB_ORDER:
        slug = rub_slug(r)
        lst = [x for x in items if not x['thin'] and rub_slug(x['sec']) == slug]
        if not lst:
            continue
        lab = sec_label(r)
        title = f"{lab}: новини і статті"
        desc = RUB_DESC.get(r, lab)
        ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "description": desc, "url": f"{SITE}/rubryka/{slug}/", "inLanguage": "uk",
               "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": x['url']} for i, x in enumerate(lst[:50])]}},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE + "/"},
                  {"@type": "ListItem", "position": 2, "name": lab, "item": f"{SITE}/rubryka/{slug}/"}]}]
        inner = f'<h1>{esc(lab)}</h1><p class="lead">{esc(desc)}</p><div class="grid">{"".join(card_html(x) for x in lst)}</div>'
        simple_page(f"/rubryka/{slug}/", title, desc, inner, ld)
        made.append(slug)
    return made


INFO_PAGES = {
    "/pro-redaktsiiu/": ("Про редакцію", "Cinema UA Journal: щоденний український кіножурнал кінокомпанії Cinema UA. Хто ми, про що пишемо і як працюємо.",
        """<h1>Про редакцію</h1><div class="txt">
<p class="lead" style="font-size:21px">Наше завдання: збирати найсвіжіші кіноновинки, щоб людям не треба було ламати голову, що подивитися ввечері.</p>
<p><b>Cinema UA Journal</b> це щоденний український кіножурнал кінокомпанії Cinema UA. Ми розповідаємо про головне зі світу кіно українською мовою: новини Голлівуду і українського кіно, прем'єри і дати виходу, фестивалі і нагороди, кінотехнології, а також добірки «Що подивитися» на будь-який настрій.</p>
<h2>Хто ми</h2><p>Cinema UA це українська кінокомпанія з Києва. Ми самі знімаємо кіно, тому пишемо про нього зсередини: як знімали, на що, хто працював за камерою і чому фільм вийшов саме таким.</p>
<h2>Що ми робимо</h2><p>Щодня ми стежимо за провідними світовими і українськими кіновиданнями, перевіряємо факти щонайменше за двома джерелами і пишемо власні матеріали з контекстом і предисторією. Наприкінці кожної статті ми вказуємо джерела. Розділ «Афіша» щодня показує, що зараз іде в кінотеатрах України.</p>
<h2>Редакція</h2>"""+''.join(f'<p><a href="/avtor/{k}/"><b>{v["name"]}</b></a>. {v["role"]}. {v["about"].split(". ",1)[1]}</p>' for k, v in AUTHORS.items() if not v.get('org'))+"""
<h2>Наші принципи</h2><p>Тільки перевірені факти, справжні цитати з атрибуцією, чутки ми позначаємо як чутки. Як ми працюємо з джерелами, ілюстраціями і технологіями, описано в <a href="/redaktsiina-polityka/">редакційній політиці</a>.</p>
<p>Зв'язатися з редакцією: <a href="mailto:contact@cinema.ua">contact@cinema.ua</a>.</p></div>"""),
    "/redaktsiina-polityka/": ("Редакційна політика", "Як Cinema UA Journal перевіряє факти, працює з джерелами, ілюстраціями, виправленнями і технологіями штучного інтелекту.",
        """<h1>Редакційна політика</h1><div class="txt">
<h2>Факти і джерела</h2><p>Ми публікуємо лише факти, які можна перевірити у відкритих джерелах, і звіряємо їх щонайменше за двома незалежними виданнями. Наприкінці кожної статті вказано джерела. Цитати подаються лише справжні, з указанням, хто і де їх сказав. Чутки і неофіційні повідомлення ми прямо позначаємо як чутки з назвою видання, яке їх поширило.</p>
<h2>Ілюстрації</h2><p>Для ілюстрацій ми використовуємо офіційні пресматеріали правовласників (кадри з фільмів і серіалів, промо-фото студій і прокатників), які надаються для преси, а також зображення з вільними ліцензіями. Під кожним кадром вказано його походження.</p>
<h2>Технології</h2><p>Редакція використовує інструменти штучного інтелекту для пошуку і структурування інформації та підготовки чернеток новин. Кожен матеріал спирається на перевірені джерела, а редакція відповідає за опублікований текст. Ми не генеруємо фотографії реальних людей і не вигадуємо цитат.</p>
<h2>Виправлення</h2><p>Якщо ви помітили помилку, напишіть нам на <a href="mailto:contact@cinema.ua">contact@cinema.ua</a>. Ми виправляємо неточності якнайшвидше і, якщо помилка суттєва, зазначаємо це в тексті.</p>
<h2>Незалежність</h2><p>Cinema UA Journal належить кінокомпанії Cinema UA. Ми не публікуємо матеріали, що популяризують сучасне російське кіно.</p></div>"""),
    "/kontakty/": ("Контакти", "Як зв'язатися з редакцією Cinema UA Journal: пропозиції, виправлення, співпраця і реклама.",
        """<h1>Контакти</h1><div class="txt">
<p><b>Cinema UA Journal</b><br>Кінокомпанія Cinema UA<br>Київ, Україна</p>
<p>Сайт компанії: <a href="https://cinema.ua/">cinema.ua</a></p>
<p>Пошта редакції: <a href="mailto:contact@cinema.ua"><b>contact@cinema.ua</b></a></p>
<p>Пишіть нам, якщо хочете запропонувати тему, повідомити про помилку, надіслати прес-реліз фільму чи фестивалю або обговорити співпрацю і рекламу.</p></div>"""),
}

def build_info_pages():
    org = {"@context": "https://schema.org", "@type": "NewsMediaOrganization", "name": SITE_NAME, "url": SITE + "/",
           "logo": SITE + "/icons/icon-512.png", "parentOrganization": {"@type": "Organization", "name": "Cinema UA", "url": "https://cinema.ua/"},
           "publishingPrinciples": SITE + "/redaktsiina-polityka/", "correctionsPolicy": SITE + "/redaktsiina-polityka/",
           "verificationFactCheckingPolicy": SITE + "/redaktsiina-polityka/", "ethicsPolicy": SITE + "/redaktsiina-polityka/",
           "address": {"@type": "PostalAddress", "addressLocality": "Київ", "addressCountry": "UA"}, "email": "contact@cinema.ua",
           "founder": person_ld("vova-lert"), "employee": [person_ld(k) for k in AUTHORS if not AUTHORS[k].get('org')]}
    for path, (title, desc, inner) in INFO_PAGES.items():
        simple_page(path, title, desc, inner, [org])
    return list(INFO_PAGES)


def build_authors(items):
    out = []
    for k, v in AUTHORS.items():
        lst = [x for x in items if not x['thin'] and author_of(x) == k]
        if not lst and not v.get('org'):
            # a person with no articles: no empty profile page, 301 to the newsroom page instead
            AUTHOR_REDIRECTS[k] = 'redaktsiia'
            d = os.path.join(ROOT, 'avtor', k)
            if os.path.isdir(d):
                import shutil
                shutil.rmtree(d)
            continue
        ld = [dict({"@context": "https://schema.org"}, **{"@type": "ProfilePage", "url": f"{SITE}/avtor/{k}/", "mainEntity": dict(person_ld(k), description=v['about'])}),
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE + "/"},
                  {"@type": "ListItem", "position": 2, "name": "Про редакцію", "item": SITE + "/pro-redaktsiiu/"},
                  {"@type": "ListItem", "position": 3, "name": v['name'], "item": f"{SITE}/avtor/{k}/"}]}]
        rubs = ', '.join(f'<a href="/rubryka/{rub_slug(r)}/">{esc(sec_label(r))}</a>' for r in v['rubs'])
        inner = (f'<h1>{esc(v["name"])}</h1><p class="lead">{esc(v["role"])}. {esc(v["about"])}</p>'
                 f'<p class="txt" style="margin:0 0 22px">Рубрики: {rubs} · Матеріалів: {len(lst)}</p><div class="grid">{"".join(card_html(x) for x in lst)}</div>')
        simple_page(f"/avtor/{k}/", f"{v['name']}: статті та новини", f"{v['name']}, {v['role'].lower()} Cinema UA Journal. {v['about']}", inner, ld)
        out.append(f"/avtor/{k}/")
    return out

def build_rss(items):
    from email.utils import format_datetime
    lst = [x for x in items if not x['thin'] and x['dt']][:50]
    its = ''.join(
        f"<item><title>{esc(strip_tags(x['title']))}</title><link>{x['url']}</link><guid isPermaLink=\"true\">{x['url']}</guid>"
        f"<pubDate>{format_datetime(x['dt'])}</pubDate><dc:creator>{esc(AUTHORS[author_of(x)]['name'])}</dc:creator><category>{esc(sec_label(x['sec']))}</category>"
        f"<description>{esc(strip_tags(x['dek']))}</description>" + (f"<enclosure url=\"{esc(x['image'])}\" type=\"image/jpeg\" length=\"0\"/>" if x['image'] else '') + "</item>\n"
        for x in lst)
    rss = (f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel>'
           f'<title>{SITE_NAME}</title><link>{SITE}/</link><description>{esc(HOME_DESC)}</description><language>uk</language>'
           f'<atom:link href="{SITE}/rss.xml" rel="self" type="application/rss+xml"/>\n{its}</channel></rss>\n')
    open(os.path.join(ROOT, 'rss.xml'), 'w', encoding='utf-8').write(rss)


def write_redirects():
    """301 from old robot slugs (/a/cu-news-.../) to readable ones. Managed block in .htaccess."""
    p = os.path.join(ROOT, '.htaccess')
    s = open(p, encoding='utf-8').read()
    s = re.sub(r'\n# BEGIN slug-redirects.*?# END slug-redirects\n', '\n', s, flags=re.S)
    if SLUG_REDIRECTS or AUTHOR_REDIRECTS:
        lines = ''.join(f'RewriteRule ^a/{re.escape(o)}/?$ /a/{n}/ [R=301,L]\n' for o, n in sorted(SLUG_REDIRECTS.items()))
        lines += ''.join(f'RewriteRule ^avtor/{re.escape(o)}/?$ /avtor/{n}/ [R=301,L]\n' for o, n in sorted(AUTHOR_REDIRECTS.items()))
        block = '# BEGIN slug-redirects (generated by tools/build_static.py)\n' + lines + '# END slug-redirects\n'
        s = s.replace('RewriteRule ^club/?$', block + 'RewriteRule ^club/?$', 1)
    open(p, 'w', encoding='utf-8').write(s)
    for o in SLUG_REDIRECTS:   # drop the old static copies so only the 301 answers
        d = os.path.join(ROOT, 'a', o)
        if os.path.isdir(d):
            import shutil
            shutil.rmtree(d)


def main():
    build_assets()
    items = collect()
    stamp_modified(items)
    adir = os.path.join(ROOT, 'a')
    os.makedirs(adir, exist_ok=True)
    for it in items:
        d = os.path.join(adir, it['slug'])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(article_page(it, items))
    build_home(items)
    build_afisha(items)
    # Квиткова шторка: сеанси всіх мереж (оновлюємо, якщо дані старші за 100 хвилин)
    try:
        import subprocess
        idx = os.path.join(ROOT, 'journal', 'sessions', 'index.json')
        stale = True
        if os.path.exists(idx):
            upd = json.load(open(idx, encoding='utf-8')).get('updated', '')
            kyiv_now = datetime.datetime.utcnow() + datetime.timedelta(hours=2)
            stale = not upd or (kyiv_now - datetime.datetime.fromisoformat(upd)).total_seconds() > 6000
        if os.environ.get('CU_SESSIONS') == '1' or (stale and os.environ.get('CU_SESSIONS') != '0'):
            subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'sessions.py')], timeout=1500, check=False)
    except Exception as e:
        print('sessions skipped:', e)
    global EXTRA_URLS
    EXTRA_URLS = ['/rubryka/' + r + '/' for r in build_rubrics(items)] + build_info_pages() + build_authors(items)
    build_rss(items)
    write_redirects()
    n_news = build_sitemaps(items)
    print(f"articles: {len(items)}, news-sitemap: {n_news}")
    fallen=[i for i in items if i.get('law')!='A' and not i['thin']]
    print(f"HERO LAW: {len(fallen)} article(s) need a better still (A- = small/4:3 photo, B = poster layout):")
    for i in fallen: print('   ', i['law'], i['slug'], i['hero'] or i['poster'])


if __name__ == '__main__':
    main()
