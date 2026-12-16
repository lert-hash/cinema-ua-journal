"""Квиткова шторка: збирає сеанси кінотеатрів і пише статичні JSON для сайту.

Multiplex: усі кінотеатри, сеанси на 7 днів з прямими посиланнями на покупку.
Планета Кіно: кінотеатри і сторінка фільму (розклад і квитки на їхньому сайті).

Вихід: journal/sessions/<film_id>.json і journal/sessions/index.json
Запуск: python3 tools/sessions.py   (викликається з build_static.py)
"""
import datetime
import html
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'journal', 'sessions')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36 CinemaUAJournal'
DAYS = 7
KYIV = datetime.timezone(datetime.timedelta(hours=2))  # зимовий час; для дат сеансів достатньо

CITY_ORDER = ['Київ', 'Львів', 'Одеса', 'Дніпро', 'Харків', 'Запоріжжя', 'Вінниця', 'Полтава', 'Черкаси',
              'Чернігів', 'Житомир', 'Хмельницький', 'Рівне', 'Луцьк', 'Ужгород', 'Миколаїв', 'Кривий Ріг', 'Суми',
              'Івано-Франківськ', 'Тернопіль', 'Чернівці', 'Кропивницький']

HIDE_TAGS = {'SDH'}
LANG_TAGS = {'UaVO': 'мовою оригіналу з укр. субтитрами', 'OV': 'мовою оригіналу', 'ENG': 'мовою оригіналу'}


def get(url, tries=4, timeout=25):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'uk-UA,uk;q=0.9'})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:  # noqa
            last = e
            time.sleep(2 + 3 * k)
    raise last


def norm_title(t):
    t = html.unescape(t or '').lower().replace('’', "'").replace('ʼ', "'")
    t = re.sub(r"допрем'єрний показ|допрем'єра|\(infinity vision\)|\(imax\)|\(4dx\)", ' ', t)
    t = re.sub(r'[«»"“”:.,!?\-–—()]', ' ', t)
    return re.sub(r'\s+', ' ', t).strip()


# ---------------- Multiplex ----------------

def mx_cinemas(home):
    cities = {cid: html.unescape(name.strip()) for cid, name in
              re.findall(r'<option\s+data-city-id="(\d+)"[^>]*>\s*([^<]+?)\s*</option>', home)}
    out, seen = [], set()
    for block in re.finditer(r'<select[^>]*cinema_sel[^>]*data-city-id="(\d+)"[^>]*>(.*?)</select>', home, re.S):
        cid, body = block.group(1), block.group(2)
        for m in re.finditer(r'<option[^>]*value="(\d+)"[^>]*data-name="([^"]*)"[^>]*data-addrtwo="([^"]*)"[^>]*data-url="([^"]*)"', body, re.S):
            code, name, addr, slug = m.groups()
            if code in seen:
                continue
            seen.add(code)
            out.append({'code': code, 'name': html.unescape(name), 'addr': html.unescape(addr), 'slug': slug,
                        'city': cities.get(cid, '')})
    # шлях /cinema/<city_slug>/<slug> беремо з посилань на головній
    paths = dict((s, c) for c, s in re.findall(r'href="/cinema/([a-z_]+)/([a-z0-9_]+)"', home))
    for c in out:
        c['path'] = f"/cinema/{paths.get(c['slug'], '')}/{c['slug']}" if c['slug'] in paths else None
    return [c for c in out if c['path'] and c['city']]


def mx_sessions(page, today):
    res = []
    for m in re.finditer(r'<a\s+class="ns[^"]*"(.*?)</a>', page, re.S):
        a = m.group(1)
        mv = re.search(r'data-moviehref="/movie/(\d+)"', a)
        d = re.search(r'data-anchor="(\d{2})(\d{2})(\d{4})"', a)
        href = re.search(r'\shref="([^"]+)"', a)
        tm = re.search(r'<p class="time"><span>(\d{1,2}:\d{2})</span>', a)
        if not (mv and d and href and tm):
            continue
        date = datetime.date(int(d.group(3)), int(d.group(2)), int(d.group(1)))
        if date < today or date >= today + datetime.timedelta(days=DAYS):
            continue
        attrs = re.findall(r'"Typ":"(format|lang)","ua_SiteName":"([^"]*)"', html.unescape(a))
        fmt = [v for t, v in attrs if t == 'format']
        lang = [LANG_TAGS.get(v, v) for t, v in attrs if t == 'lang' and v not in HIDE_TAGS]
        res.append({'mx': mv.group(1), 'date': date.isoformat(), 't': tm.group(1), 'tags': fmt + lang,
                    'u': href.group(1)})
    return res


# ---------------- Планета Кіно ----------------

def pk_cinemas():
    page = get('https://planetakino.ua/cinemas/')
    body = page[:page.find('window.__NUXT__')] if 'window.__NUXT__' in page else page
    body = re.sub(r'<(svg|style|script)\b.*?</\1>', '', body, flags=re.S)
    lines = [html.unescape(l.strip()) for l in re.sub(r'<[^>]+>', '\n', body).split('\n') if l.strip()]
    out = []
    for i, l in enumerate(lines[:-1]):
        m = re.match(r'^([А-ЯІЇЄҐ][^()]{1,30}) \(([^()]{2,40})\)$', l)
        if m and i + 2 < len(lines) and lines[i + 2] == 'Обрати сеанс':
            out.append({'city': m.group(1).strip(), 'name': 'Планета Кіно · ' + m.group(2).strip(), 'addr': lines[i + 1]})
    return out


def pk_movies():
    """Повертає список (текст картки, slug) з головної, «Вже в кіно» і «Скоро»."""
    found = []
    for url in ('https://planetakino.ua/schedule/', 'https://planetakino.ua/', 'https://planetakino.ua/already-on-sale/', 'https://planetakino.ua/coming-soon/'):
        try:
            page = get(url, tries=2)
        except Exception:
            continue
        for slug, inner in re.findall(r'<a[^>]*href="/movie/([a-z0-9-]+)/"[^>]*>(.*?)</a>', page, re.S):
            t = norm_title(re.sub(r'<[^>]+>', ' ', inner))
            if t:
                found.append((t, slug))
    return found


def pk_match(title, movies):
    nt = norm_title(title)
    if len(nt) < 3:
        return None
    cands = []
    for t, slug in movies:
        if re.search(r'(^| )' + re.escape(nt) + r'( |$)', t):
            ov = 'оригіналу' in t or slug.endswith('-ov') or '-ov-' in slug or 'original' in slug
            cands.append((ov, 'pre-premiere' in slug, len(slug), slug))
    if not cands:
        return None
    cands.sort()
    return cands[0][3]


# ---------------- головне ----------------

def films_from_supabase():
    url = 'https://upydvqzpruqdtfailhcq.supabase.co/rest/v1/films?select=id,title,orig_title,source,release_status,buy_url,rerelease&release_status=not.is.null'
    key = 'sb_publishable_z5yFlyvPunoiyLUv7hmNEQ_lhAGcOo-'
    req = urllib.request.Request(url, headers={'apikey': key, 'Authorization': 'Bearer ' + key,
                                               'Accept-Profile': 'cinema', 'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode())


def city_key(c):
    return (CITY_ORDER.index(c) if c in CITY_ORDER else 99, c)


def main():
    now = datetime.datetime.now(KYIV)
    today = now.date()
    films = films_from_supabase()
    print('films', len(films), flush=True)
    by_mx = {f['source'].split(':', 1)[1]: f for f in films if (f.get('source') or '').startswith('multiplex:')}
    data = {f['id']: {} for f in films}  # film_id -> city -> list of cinemas

    # Multiplex
    try:
        home = get('https://multiplex.ua/', tries=3)
    except Exception as e:
        print('multiplex недоступний, лишаємо попередні дані:', e, file=sys.stderr)
        return
    cins = mx_cinemas(home)
    n_mx = 0
    pages, todo = {}, list(cins)
    deadline = time.time() + 480
    for rnd in range(3):
        failed = []
        for c in todo:
            if time.time() > deadline:
                failed.append(c)
                continue
            try:
                t0 = time.time()
                pages[c['code']] = get('https://multiplex.ua' + c['path'], tries=2)
            except Exception as e:
                failed.append(c)
            time.sleep(1.0)
        todo = failed
        if not todo:
            break
        time.sleep(8)
    for c in todo:
        print('multiplex fail', c['path'], file=sys.stderr)
    for c in cins:
        page = pages.get(c['code'])
        if not page:
            continue
        per_film = {}
        for s in mx_sessions(page, today):
            f = by_mx.get(s['mx'])
            if not f:
                continue
            if s['date'] == today.isoformat() and s['t'] < now.strftime('%H:%M'):
                continue
            per_film.setdefault(f['id'], {}).setdefault(s['date'], []).append({'t': s['t'], 'tags': s['tags'], 'u': s['u']})
            n_mx += 1
        for fid, days in per_film.items():
            for d in days.values():
                d.sort(key=lambda x: x['t'])
            data[fid].setdefault(c['city'], []).append({
                'chain': 'Multiplex', 'name': c['name'], 'addr': c['addr'],
                'url': 'https://multiplex.ua' + c['path'], 'days': dict(sorted(days.items()))})

    # Планета Кіно
    n_pk = 0
    try:
        pkc = pk_cinemas()
        pkm = pk_movies()
    except Exception as e:
        print('planeta fail', e, file=sys.stderr)
        pkc, pkm = [], []
    for f in films:
        if f.get('rerelease'):
            continue
        slug = pk_match(f['title'], pkm)
        if not slug:
            continue
        n_pk += 1
        for c in pkc:
            data[f['id']].setdefault(c['city'], []).append({
                'chain': 'Планета Кіно', 'name': c['name'], 'addr': c['addr'],
                'url': f'https://planetakino.ua/movie/{slug}/', 'days': {}})

    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(OUT):
        if old.endswith('.json'):
            os.remove(os.path.join(OUT, old))
    index = {}
    for f in films:
        cities = data[f['id']]
        if not cities:
            continue
        ordered = {c: sorted(v, key=lambda x: (0 if x['days'] else 1, x['chain'], x['name'])) for c, v in sorted(cities.items(), key=lambda kv: city_key(kv[0]))}
        doc = {'film': f['id'], 'title': f['title'], 'updated': now.strftime('%Y-%m-%dT%H:%M'), 'cities': ordered,
               'fallback': f.get('buy_url')}
        with open(os.path.join(OUT, f"{f['id']}.json"), 'w', encoding='utf-8') as fh:
            json.dump(doc, fh, ensure_ascii=False, separators=(',', ':'))
        index[f['id']] = {'title': f['title'], 'cities': list(ordered)}
    with open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8') as fh:
        json.dump({'updated': now.strftime('%Y-%m-%dT%H:%M'), 'films': index}, fh, ensure_ascii=False, separators=(',', ':'))
    print(f'sessions: {len(index)} films, multiplex cinemas {len(cins)}, multiplex sessions {n_mx}, planeta films {n_pk}, planeta cinemas {len(pkc)}')


if __name__ == '__main__':
    main()
