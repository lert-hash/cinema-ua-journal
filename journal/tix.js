/* Cinema UA · Квиткова шторка. Сеанси всіх мереж в одному місці.
   Кнопка: <a href="FALLBACK" data-tix="FILM_ID" data-title="Назва" data-poster="URL">Купити квиток</a> */
(function () {
  if (window.CUTix) return;
  var CITY_GEO = {
    'Київ': [50.45, 30.52], 'Львів': [49.84, 24.03], 'Одеса': [46.48, 30.72], 'Дніпро': [48.46, 35.04],
    'Харків': [49.99, 36.23], 'Запоріжжя': [47.84, 35.14], 'Вінниця': [49.23, 28.47], 'Полтава': [49.59, 34.55],
    'Черкаси': [49.44, 32.06], 'Чернігів': [51.49, 31.29], 'Житомир': [50.25, 28.66], 'Хмельницький': [49.42, 26.99],
    'Рівне': [50.62, 26.25], 'Луцьк': [50.75, 25.34], 'Ужгород': [48.62, 22.29], 'Миколаїв': [46.97, 31.99],
    'Кривий Ріг': [47.91, 33.39], 'Суми': [50.91, 34.80], 'Івано-Франківськ': [48.92, 24.71], 'Тернопіль': [49.55, 25.59],
    'Чернівці': [48.29, 25.94], 'Кропивницький': [48.51, 32.26]
  };
  var GEN = { 'Планета Кіно': 'Планети Кіно', 'Оскар': 'Оскара' };
  var WD = ['нд', 'пн', 'вт', 'ср', 'чт', 'пт', 'сб'];
  var MO = ['січ', 'лют', 'бер', 'квіт', 'трав', 'черв', 'лип', 'серп', 'вер', 'жовт', 'лист', 'груд'];
  var css = '' +
    '.cut-ov{position:fixed;inset:0;z-index:2000;background:rgba(10,10,12,.42);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);opacity:0;transition:opacity .25s}' +
    '.cut-ov.on{opacity:1}' +
    '.cut-sh{position:fixed;z-index:2001;left:0;right:0;bottom:0;max-height:90vh;max-height:90dvh;display:flex;flex-direction:column;background:rgba(250,249,246,.92);-webkit-backdrop-filter:saturate(180%) blur(24px);backdrop-filter:saturate(180%) blur(24px);border-radius:22px 22px 0 0;box-shadow:0 -10px 40px rgba(0,0,0,.25);transform:translateY(100%);transition:transform .34s cubic-bezier(.2,.8,.2,1);font-family:var(--sans,"Manrope",system-ui,sans-serif);color:#141414;overflow:hidden}' +
    '.cut-sh.on{transform:none}' +
    '@media(min-width:761px){.cut-sh{left:auto;top:0;width:460px;max-height:none;border-radius:22px 0 0 22px;transform:translateX(100%)}}' +
    '.cut-bg{position:absolute;inset:0;background-size:cover;background-position:center;filter:blur(40px) saturate(1.4);opacity:.28;transform:scale(1.3);pointer-events:none}' +
    '.cut-hd{position:relative;flex:none;display:flex;gap:14px;align-items:center;padding:16px 18px 12px}' +
    '.cut-grab{position:absolute;top:7px;left:50%;width:40px;height:5px;margin-left:-20px;border-radius:9px;background:rgba(0,0,0,.18)}' +
    '@media(min-width:761px){.cut-grab{display:none}}' +
    '.cut-ps{width:54px;height:54px;border-radius:12px;background:#ddd center/cover;flex:none;box-shadow:0 4px 14px rgba(0,0,0,.18)}' +
    '.cut-tt{flex:1;min-width:0}.cut-tt small{display:block;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#c8102e;font-weight:800}' +
    '.cut-tt b{display:block;font-family:var(--serif,Georgia,serif);font-size:20px;line-height:1.15;margin-top:2px}' +
    '.cut-ib{width:40px;height:40px;flex:none;border:0;border-radius:50%;background:rgba(0,0,0,.06);font-size:18px;cursor:pointer;color:#141414;display:flex;align-items:center;justify-content:center}' +
    '.cut-ib:active{transform:scale(.92)}' +
    '.cut-row{position:relative;flex:none;display:flex;align-items:flex-start;gap:8px;overflow-x:auto;padding:4px 18px 10px;scrollbar-width:none}.cut-row::-webkit-scrollbar{display:none}' +
    '.cut-ch{flex:none;border:1px solid rgba(0,0,0,.12);background:rgba(255,255,255,.7);border-radius:999px;padding:9px 15px;font-size:14.5px;font-weight:700;cursor:pointer;color:#141414;white-space:nowrap;font-family:inherit}' +
    '.cut-ch.on{background:#141414;color:#fff;border-color:#141414}' +
    '.cut-days .cut-ch{line-height:1.2;padding:7px 15px 8px}.cut-ch small{display:block;margin-bottom:1px;font-size:10.5px;font-weight:600;opacity:.6;text-transform:uppercase;letter-spacing:.06em}' +
    '.cut-bd{position:relative;flex:1;overflow-y:auto;padding:4px 18px calc(24px + env(safe-area-inset-bottom,0px));-webkit-overflow-scrolling:touch}' +
    '.cut-h{font-size:12px;letter-spacing:.12em;text-transform:uppercase;font-weight:800;color:#6b6b6b;margin:14px 0 10px}' +
    '.cut-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}' +
    '.cut-grid .cut-ch{border-radius:14px;padding:14px;text-align:left;font-size:16px}' +
    '.cut-geo{grid-column:1/-1;background:#141414!important;color:#fff!important;text-align:center!important}' +
    '.cut-cn{background:rgba(255,255,255,.78);border:1px solid rgba(0,0,0,.07);border-radius:16px;padding:14px;margin:0 0 10px}' +
    '.cut-cn .ch{font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;font-weight:800;color:#c8102e}' +
    '.cut-cn .nm{font-weight:800;font-size:16px;margin:2px 0 1px}.cut-cn .ad{font-size:12.5px;color:#6b6b6b}' +
    '.cut-ts{display:flex;flex-wrap:wrap;gap:8px;margin-top:11px}' +
    '.cut-t{display:flex;flex-direction:column;align-items:center;justify-content:center;min-width:68px;padding:8px 10px;border-radius:12px;background:#141414;color:#fff;text-decoration:none;font-weight:800;font-size:16px;line-height:1.1}' +
    '.cut-t i{font-style:normal;font-size:10px;font-weight:700;opacity:.75;margin-top:3px;max-width:96px;text-align:center}' +
    '.cut-t:active{transform:scale(.95)}' +
    '.cut-lk{display:inline-flex;margin-top:11px;padding:10px 14px;border-radius:12px;background:rgba(0,0,0,.06);color:#141414;text-decoration:none;font-weight:700;font-size:14px}' +
    '.cut-emp{padding:22px 6px;text-align:center;color:#6b6b6b;font-size:15px;line-height:1.5}' +
    '.cut-nt{font-size:11.5px;color:#8a8a8a;line-height:1.45;margin:16px 2px 0}' +
    'body.cut-lock{overflow:hidden}';
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function dayLabel(iso) {
    var d = new Date(iso + 'T12:00:00'), t = new Date(); t.setHours(12, 0, 0, 0);
    var diff = Math.round((d - t) / 864e5);
    var sub = d.getDate() + ' ' + MO[d.getMonth()];
    if (diff === 0) return ['Сьогодні', sub]; if (diff === 1) return ['Завтра', sub];
    return [WD[d.getDay()].charAt(0).toUpperCase() + WD[d.getDay()].slice(1), sub];
  }
  var st = null, ov, sh;
  function close() {
    if (!sh) return; sh.classList.remove('on'); ov.classList.remove('on'); document.body.classList.remove('cut-lock');
    var a = sh, b = ov; setTimeout(function () { a.remove(); b.remove(); }, 350); sh = ov = null;
    document.removeEventListener('keydown', onKey);
  }
  function onKey(e) { if (e.key === 'Escape') close(); }
  function render() {
    var bd = sh.querySelector('.cut-bd'), cr = sh.querySelector('.cut-cities'), dr = sh.querySelector('.cut-days');
    var d = st.data, cities = d ? Object.keys(d.cities) : [];
    cr.innerHTML = ''; dr.innerHTML = ''; dr.style.display = 'none';
    if (!d) { bd.innerHTML = '<div class="cut-emp">Завантажуємо сеанси…</div>'; return; }
    if (!cities.length) {
      bd.innerHTML = '<div class="cut-emp">Сеансів поки не знайшли.' + (d.fallback ? '<br><a class="cut-lk" target="_blank" rel="noopener" href="' + esc(d.fallback) + '">Перевірити на сайті кінотеатру →</a>' : '') + '</div>';
      return;
    }
    if (!st.city || cities.indexOf(st.city) < 0) {
      cr.style.display = 'none';
      var h = '<div class="cut-h">Оберіть місто</div><div class="cut-grid">';
      if (navigator.geolocation) h += '<button class="cut-ch cut-geo" data-geo>📍 Визначити автоматично</button>';
      cities.forEach(function (c) { h += '<button class="cut-ch" data-city="' + esc(c) + '">' + esc(c) + '</button>'; });
      bd.innerHTML = h + '</div><p class="cut-nt">Ми запам\'ятаємо ваше місто для наступних фільмів.</p>';
      return;
    }
    cr.style.display = '';
    cities.forEach(function (c) { var b = el('button', 'cut-ch' + (c === st.city ? ' on' : ''), esc(c)); b.setAttribute('data-city', c); cr.appendChild(b); });
    var list = d.cities[st.city], days = {};
    var now = new Date(), todayIso = now.getFullYear() + '-' + ('0' + (now.getMonth() + 1)).slice(-2) + '-' + ('0' + now.getDate()).slice(-2), hm = ('0' + now.getHours()).slice(-2) + ':' + ('0' + now.getMinutes()).slice(-2);
    list.forEach(function (x) { Object.keys(x.days).forEach(function (k) { if (k > todayIso || (k === todayIso && x.days[k].some(function (s) { return s.t >= hm; }))) days[k] = 1; }); });
    var dk = Object.keys(days).sort();
    if (dk.length) {
      if (!st.day || dk.indexOf(st.day) < 0) st.day = dk[0];
      dr.style.display = '';
      dk.forEach(function (k) { var l = dayLabel(k), b = el('button', 'cut-ch' + (k === st.day ? ' on' : ''), '<small>' + l[1] + '</small>' + l[0]); b.setAttribute('data-day', k); dr.appendChild(b); });
    }
    var h2 = '', anyT = false;
    list.forEach(function (x) {
      var ts = (x.days[st.day] || []).filter(function (s) {
        var n = new Date(), today = n.getFullYear() + '-' + ('0' + (n.getMonth() + 1)).slice(-2) + '-' + ('0' + n.getDate()).slice(-2);
        return st.day !== today || s.t >= ('0' + n.getHours()).slice(-2) + ':' + ('0' + n.getMinutes()).slice(-2);
      });
      if (Object.keys(x.days).length && !ts.length) return;
      h2 += '<div class="cut-cn"><div class="ch">' + esc(x.chain) + '</div><div class="nm">' + esc(x.name.replace(/^Планета Кіно · /, '')) + '</div><div class="ad">' + esc(x.addr) + '</div>';
      if (ts.length) {
        anyT = true;
        h2 += '<div class="cut-ts">' + ts.map(function (s) {
          return '<a class="cut-t" target="_blank" rel="noopener" href="' + esc(s.u) + '">' + esc(s.t) + (s.tags && s.tags.length ? '<i>' + esc(s.tags.join(' · ')) + '</i>' : '') + '</a>';
        }).join('') + '</div>';
      } else {
        h2 += '<a class="cut-lk" target="_blank" rel="noopener" href="' + esc(x.url) + '">Розклад і квитки на сайті ' + esc(GEN[x.chain] || x.chain) + ' →</a>';
      }
      h2 += '</div>';
    });
    if (!h2) h2 = '<div class="cut-emp">На цей день сеансів у місті ' + esc(st.city) + ' немає. Спробуйте інший день.</div>';
    bd.innerHTML = h2 + '<p class="cut-nt">' + (anyT ? 'Натисніть на час, і відкриється покупка квитка саме на цей сеанс на сайті кінотеатру. ' : 'Квитки продає кінотеатр на своєму сайті. ') + 'Розклад оновлюється кілька разів на день' + (d.updated ? ', останнє оновлення о ' + esc(d.updated.slice(11, 16)) : '') + '.</p>';
    bd.scrollTop = 0;
  }
  function nearest(lat, lon) {
    var best = null, bd = 1e9, cities = Object.keys(st.data.cities);
    cities.forEach(function (c) { var g = CITY_GEO[c]; if (!g) return; var dd = Math.pow(g[0] - lat, 2) + Math.pow((g[1] - lon) * 0.65, 2); if (dd < bd) { bd = dd; best = c; } });
    return best;
  }
  function onClick(e) {
    var t = e.target.closest('[data-city],[data-day],[data-geo],[data-x],[data-share]');
    if (!t) return;
    if (t.hasAttribute('data-x')) return close();
    if (t.hasAttribute('data-share')) {
      var url = location.origin + location.pathname, txt = 'Ходімо на «' + st.title + '»?';
      if (navigator.share) navigator.share({ title: st.title, text: txt, url: url }).catch(function () {});
      else if (navigator.clipboard) navigator.clipboard.writeText(txt + ' ' + url).then(function () { t.textContent = '✓'; });
      return;
    }
    if (t.hasAttribute('data-geo')) {
      t.textContent = 'Визначаємо…';
      navigator.geolocation.getCurrentPosition(function (p) {
        var c = nearest(p.coords.latitude, p.coords.longitude); if (c) { st.city = c; ls('cu_city', c); }
        render();
      }, function () { t.textContent = 'Не вдалося. Оберіть місто зі списку'; }, { timeout: 8000, maximumAge: 6e5 });
      return;
    }
    if (t.hasAttribute('data-city')) { st.city = t.getAttribute('data-city'); st.day = null; ls('cu_city', st.city); render(); }
    if (t.hasAttribute('data-day')) { st.day = t.getAttribute('data-day'); render(); }
  }
  function open(film, title, poster, fallback) {
    if (!document.getElementById('cut-css')) { var s = el('style'); s.id = 'cut-css'; s.textContent = css; document.head.appendChild(s); }
    close();
    st = { film: film, title: title || '', city: ls('cu_city'), day: null, data: null };
    ov = el('div', 'cut-ov'); sh = el('div', 'cut-sh');
    sh.setAttribute('role', 'dialog'); sh.setAttribute('aria-modal', 'true'); sh.setAttribute('aria-label', 'Квитки на ' + (title || 'фільм'));
    sh.innerHTML = (poster ? '<div class="cut-bg" style="background-image:url(\'' + esc(poster) + '\')"></div>' : '') +
      '<div class="cut-hd"><span class="cut-grab"></span>' + (poster ? '<div class="cut-ps" style="background-image:url(\'' + esc(poster) + '\')"></div>' : '') +
      '<div class="cut-tt"><small>Квитки</small><b>' + esc(title) + '</b></div>' +
      '<button class="cut-ib" data-share aria-label="Піти разом: поділитися">↗</button><button class="cut-ib" data-x aria-label="Закрити">✕</button></div>' +
      '<div class="cut-row cut-cities"></div><div class="cut-row cut-days"></div><div class="cut-bd"></div>';
    ov.addEventListener('click', close); sh.addEventListener('click', onClick);
    document.body.appendChild(ov); document.body.appendChild(sh); document.body.classList.add('cut-lock');
    document.addEventListener('keydown', onKey);
    // свайп вниз закриває шторку на телефоні
    var y0 = null; sh.querySelector('.cut-hd').addEventListener('touchstart', function (e) { y0 = e.touches[0].clientY; }, { passive: true });
    sh.querySelector('.cut-hd').addEventListener('touchend', function (e) { if (y0 != null && e.changedTouches[0].clientY - y0 > 60) close(); y0 = null; });
    requestAnimationFrame(function () { ov.classList.add('on'); sh.classList.add('on'); });
    render();
    fetch('/journal/sessions/' + encodeURIComponent(film) + '.json', { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw 0; return r.json(); })
      .then(function (d) { if (!sh) return; st.data = d; render(); })
      .catch(function () { if (!sh) return; st.data = { cities: {}, fallback: fallback }; render(); });
  }
  window.CUTix = { open: open, close: close };
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('[data-tix]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    open(a.getAttribute('data-tix'), a.getAttribute('data-title'), a.getAttribute('data-poster'), a.getAttribute('href'));
  });
})();
