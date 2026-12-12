#!/usr/bin/env python3
"""Cinema UA Journal: static SEO build.

Builds a real HTML page for every published article (/a/<slug>/), the journal
home (index.html = SPA + proper SEO head), sitemap.xml, news-sitemap.xml and
robots.txt. Run from the repo root:  python3 tools/build_static.py
"""
import json, os, re, html, subprocess, datetime, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://journal.cinema.ua"
SB_URL = "https://upydvqzpruqdtfailhcq.supabase.co"
SB_KEY = "sb_publishable_z5yFlyvPunoiyLUv7hmNEQ_lhAGcOo-"
SITE_NAME = "Cinema UA Journal"
HOME_TITLE = "Cinema UA Journal: новини кіно, що подивитися, рецензії та прем'єри"
HOME_DESC = ("Український кіножурнал кінокомпанії Cinema UA: головні новини Голлівуду й українського кіно, "
             "що подивитися в кіно і вдома, рецензії, фестивалі, нагороди та кінотехнології. Щотижня.")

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


def norm(t):
    return re.sub(r'[^a-zа-яіїєґ0-9]+', '', (t or '').lower())


def fetch_db():
    url = (SB_URL + "/rest/v1/articles?select=id,slug,section,title,dek,excerpt,body,hero_url,credit,imdb,published_at"
           "&status=eq.published&order=published_at.desc&limit=1000")
    req = urllib.request.Request(url, headers={'apikey': SB_KEY, 'Accept-Profile': 'cinema'})
    return json.load(urllib.request.urlopen(req, timeout=60))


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


def abs_url(u):
    if not u:
        return None
    if u.startswith('http'):
        return u
    return SITE + '/' + u.lstrip('/')


def collect():
    films = json.load(open(os.path.join(ROOT, 'film-images.json'), encoding='utf-8'))
    items = []
    seen = set()
    for a in fetch_seeds():
        dt = parse_dt(SEED_DATES[a['id']] + 'T10:00:00+02:00')
        items.append(dict(site_id=a['id'], slug=SEED_SLUGS[a['id']], sec=a.get('sec'), title=a['title'], dek=a.get('dek') or a.get('ex') or '',
                          body=a.get('body') or [], hero=a.get('heroUrl'), tall=bool(a.get('heroTall')), credit=a.get('credit'), imdb=a.get('imdb'), dt=dt))
        seen.add(norm(a['title']))
    for r in fetch_db():
        if norm(r['title']) in seen:
            continue
        seen.add(norm(r['title']))
        body = r['body'] if isinstance(r['body'], list) else ([str(r['body'])] if r['body'] else [])
        items.append(dict(site_id=900000 + int(r['id']), slug=r['slug'], sec=r.get('section'), title=r['title'], dek=r.get('dek') or r.get('excerpt') or '',
                          body=body, hero=r.get('hero_url'), tall=False, credit=r.get('credit'), imdb=r.get('imdb'), dt=parse_dt(r.get('published_at'))))
    for it in items:
        it['poster'] = films.get(it['imdb']) if it['imdb'] else None
        it['image'] = abs_url(it['hero']) or it['poster']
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
.top{background:#0b0a08;height:62px;display:flex;align-items:center}
.top .in{max-width:1180px;margin:0 auto;width:100%;padding:0 22px;display:flex;align-items:center;justify-content:space-between}
.top img{height:22px;display:block}
.top nav a{color:#f4efe4;font-size:12px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;text-decoration:none;opacity:.8;margin-left:18px}
.top nav a:hover{opacity:1}
.mast{text-align:center;padding:22px 16px 12px;border-bottom:1px solid var(--ink);max-width:1180px;margin:0 auto}
.mast .eb{font-size:11px;font-weight:800;letter-spacing:.28em;text-transform:uppercase;color:var(--ink2)}
.mast a.lg{display:inline-block;font-family:var(--serif);font-weight:900;font-size:clamp(30px,6vw,54px);line-height:1;text-decoration:none;margin-top:8px}
.mast a.lg i{font-style:normal;color:var(--gold)}
article{max-width:760px;margin:0 auto;padding:0 20px}
.hero{max-width:1100px;margin:28px auto 0;padding:0 20px}
.hero figure{margin:0;position:relative}
.hero img{width:100%;display:block;max-height:640px;object-fit:cover}
.hero.tall img{max-height:none;width:auto;max-width:100%;height:min(70vh,640px);margin:0 auto;object-fit:contain;background:#ece9e2}
.hero figcaption{font-size:11px;color:var(--mut);margin-top:8px;text-align:right}
.k{display:block;text-align:center;margin:30px 0 10px;font-size:11px;font-weight:800;letter-spacing:.2em;text-transform:uppercase;color:var(--accent);text-decoration:none}
h1{font-family:var(--serif);font-weight:900;font-size:clamp(30px,5vw,52px);line-height:1.06;text-align:center;margin:0 0 16px;letter-spacing:-.01em}
.dek{font-family:var(--read);font-size:clamp(18px,2vw,22px);line-height:1.5;color:var(--ink2);text-align:center;margin:0 0 20px}
.by{display:flex;justify-content:center;gap:14px;flex-wrap:wrap;border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:12px 0;font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--mut)}
.body{font-family:var(--read);font-size:19px;line-height:1.75;color:#222;margin-top:26px}
.body p{margin:0 0 1.15em}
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
@media (max-width:460px){.grid{grid-template-columns:1fr}}
"""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=Manrope:wght@400;700;800&family=Lora:wght@400;500&display=swap" rel="stylesheet">')


def esc(t):
    return html.escape(t or '', quote=True)


def article_page(it, items):
    title = strip_tags(it['title'])
    desc = strip_tags(it['dek'])[:300] or title
    img = it['image']
    pub = it['dt'].isoformat() if it['dt'] else None
    ld = {
        "@context": "https://schema.org", "@type": "NewsArticle",
        "headline": title[:110], "description": desc,
        "mainEntityOfPage": {"@type": "WebPage", "@id": it['url']},
        "datePublished": pub, "dateModified": pub, "inLanguage": "uk",
        "articleSection": sec_label(it['sec']),
        "author": {"@type": "Organization", "name": SITE_NAME, "url": SITE + "/"},
        "publisher": {"@type": "Organization", "name": "Cinema UA", "url": "https://cinema.ua/",
                      "logo": {"@type": "ImageObject", "url": SITE + "/icons/icon-512.png"}},
    }
    if img:
        ld["image"] = [img]
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": sec_label(it['sec']), "item": SITE + "/"},
        {"@type": "ListItem", "position": 3, "name": title, "item": it['url']}]}
    u = it['url']
    from urllib.parse import quote
    qu, qt = quote(u, safe=''), quote(title, safe='')
    hero = ''
    if img:
        cap = f"<figcaption>{esc(it['credit'])}</figcaption>" if it['credit'] else ''
        tall = ' tall' if (it['tall'] or not it['hero']) else ''
        hero = f'<div class="hero{tall}"><figure><img src="{esc(img)}" alt="{esc(title)}" fetchpriority="high">{cap}</figure></div>'
    body = ''.join(f'<p>{p}</p>' for p in it['body'])
    more = [x for x in items if x is not it and not x['thin'] and x['image']][:6]
    cards = ''.join(
        f'<a class="card" href="/a/{x["slug"]}/"><div class="im">' + (f'<img src="{esc(x["image"])}" alt="" loading="lazy">' if x['image'] else '') +
        f'</div><div class="s">{esc(sec_label(x["sec"]))}</div><h3>{esc(strip_tags(x["title"]))}</h3></a>' for x in more)
    date_h = uk_date(it['dt']) if it['dt'] else ''
    og_img = f'<meta property="og:image" content="{esc(img)}"><meta name="twitter:image" content="{esc(img)}">' if img else ''
    return f"""<!DOCTYPE html>
<html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} | {SITE_NAME}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="{"noindex,follow" if it["thin"] else "index,follow,max-image-preview:large"}">
<link rel="canonical" href="{u}">
<meta property="og:type" content="article"><meta property="og:site_name" content="{SITE_NAME}"><meta property="og:locale" content="uk_UA">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{u}">
{og_img}<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}">
{f'<meta property="article:published_time" content="{pub}">' if pub else ''}<meta property="article:section" content="{esc(sec_label(it['sec']))}">
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/icons/apple-touch-icon.png"><meta name="theme-color" content="#0b0a08">
{FONTS}
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<script type="application/ld+json">{json.dumps(crumbs, ensure_ascii=False)}</script>
</head><body>
<header class="top"><div class="in"><a href="https://cinema.ua/" aria-label="Cinema UA"><img src="/icons/cinema-ua-logo.svg" alt="Cinema UA" width="208" height="24"></a>
<nav><a href="/" >Журнал</a><a class="hide-m" href="https://cinema.ua/">Про компанію</a></nav></div></header>
<div class="mast"><div class="eb">Український кіножурнал · щотижня</div><a class="lg" href="/">CINEMA <i>UA</i> JOURNAL</a></div>
{hero}
<article>
<a class="k" href="/">{esc(sec_label(it['sec']))}</a>
<h1>{esc(title)}</h1>
{f'<p class="dek">{esc(strip_tags(it["dek"]))}</p>' if it['dek'] else ''}
<div class="by"><span>{SITE_NAME}</span>{f'<time datetime="{pub}">{date_h}</time>' if pub else ''}<span>{it['rmin']} хв читання</span></div>
<div class="body">{body}</div>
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
<section class="more"><h2>Читайте також</h2><div class="grid">{cards}</div><p style="text-align:center;margin:30px 0 0"><a href="/" style="font-weight:800;letter-spacing:.14em;text-transform:uppercase;font-size:13px;color:var(--accent);text-decoration:none">Усі матеріали журналу →</a></p></section>
<section class="about"><div><img src="/icons/cinema-ua-logo.svg" alt="Cinema UA"></div><div><p>Cinema UA: українська кінокомпанія. Ми знімаємо кіно і розповідаємо про нього: щотижня Cinema UA Journal збирає головне зі світу Голлівуду, українського кіно, фестивалів і кінотехнологій.</p><p><a href="https://cinema.ua/">cinema.ua</a></p></div></section>
<footer><b>Cinema UA · Journal</b><span>Факти з відкритих джерел · посилання наприкінці кожної статті · © Cinema UA, Київ, {datetime.date.today().year}</span></footer>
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
    s = s.replace('<body>', '<body>\n<noscript><div style="max-width:900px;margin:30px auto;padding:0 20px;font-family:Georgia,serif"><h1>Cinema UA Journal</h1><ul>' + links + '</ul></div></noscript>', 1)
    open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(s)


def build_sitemaps(items):
    now = datetime.datetime.now(datetime.timezone.utc)
    urls = [f"<url><loc>{SITE}/</loc><lastmod>{now.date().isoformat()}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>"]
    for it in items:
        if it['thin']:
            continue
        lm = (it['dt'] or now).date().isoformat()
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


def main():
    items = collect()
    adir = os.path.join(ROOT, 'a')
    os.makedirs(adir, exist_ok=True)
    for it in items:
        d = os.path.join(adir, it['slug'])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(article_page(it, items))
    build_home(items)
    n_news = build_sitemaps(items)
    print(f"articles: {len(items)}, news-sitemap: {n_news}")


if __name__ == '__main__':
    main()
