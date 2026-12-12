(function () {
  var root = document.getElementById('gb');
  if (!root || !window.GateArt) return;
  var C = JSON.parse(document.getElementById('gb-cfg').textContent);
  var st = {shape: 'ikki', top: 'tekis', frame: 'orta', material: 'list2', pattern: 'gul', color: 'qora', w: 3.5, h: 2.0, wicket: false};
  var steps = [
    {title: 'Shakl'}, {title: 'Profil'}, {title: 'Material'}, {title: 'Lazer gul'}, {title: "Rang va o'lcham"}
  ];
  var cur = 0, timer, seq = 0;
  var body = root.querySelector('#gb-body'), nav = root.querySelector('#gb-nav'),
      prev = root.querySelector('#gb-prev'), next = root.querySelector('#gb-next'),
      view = root.querySelector('#gb-preview'), res = root.querySelector('#gb-result');

  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function merge(o) { var r = {}, k; for (k in st) r[k] = st[k]; for (k in o) r[k] = o[k]; return r; }
  function money(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }

  function thumb(kind, key) {
    var G = window.GateArt;
    if (kind === 'shape') return G.render(merge({shape: key, w: 3.2, h: 2, wicket: false, top: 'tekis'}));
    if (kind === 'top') return G.render(merge({top: key, shape: 'bir', w: 1.8, h: 2}));
    if (kind === 'pattern') return G.render(merge({pattern: key, shape: 'bir', w: 1.4, h: 1.5, top: 'tekis', wicket: false, material: key === 'chiziq' ? 'truba' : 'list2'}));
    if (kind === 'color') return '<span class="sw" style="background:' + G.colors[key] + '"></span>';
    if (kind === 'frame') {
      var d = {yupqa: [40, 20], orta: [60, 40], qalin: [80, 40]}[key], k = 0.6;
      return '<svg viewBox="0 0 100 64" aria-hidden="true"><rect x="' + (50 - d[0] * k / 2) + '" y="' + (32 - d[1] * k / 2) + '" width="' + d[0] * k + '" height="' + d[1] * k + '" rx="2" fill="#1b1d20"/><rect x="' + (50 - d[0] * k / 2 + 3) + '" y="' + (32 - d[1] * k / 2 + 3) + '" width="' + (d[0] * k - 6) + '" height="' + (d[1] * k - 6) + '" fill="#e9edf0"/></svg>';
    }
    return '';
  }

  function group(title, name, items, kind, sub) {
    var h = '<fieldset class="gb-group"><legend>' + esc(title) + '</legend><div class="gb-opts">';
    items.forEach(function (it) {
      var checked = String(st[name]) === it.key, id = 'o-' + name + '-' + it.key;
      h += '<label class="gb-opt" data-name="' + name + '" data-key="' + it.key + '"><input type="radio" name="' + name + '" value="' + it.key + '"' + (checked ? ' checked' : '') + '>' +
        '<span class="gb-opt-in">' + (kind ? '<span class="gb-thumb" data-kind="' + kind + '" data-key="' + it.key + '">' + thumb(kind, it.key) + '</span>' : '') +
        '<b>' + esc(it.title) + '</b>' + (it.sub ? '<small>' + esc(it.sub) + '</small>' : '') + '</span></label>';
    });
    return h + '</div></fieldset>';
  }

  function panel(i) {
    var h = '';
    if (i === 0) {
      h += group('Darvoza turi', 'shape', C.shapes, 'shape');
      h += group('Tepa qismi', 'top', C.tops, 'top');
      h += '<label class="gb-check"><input type="checkbox" id="gb-wicket"' + (st.wicket ? ' checked' : '') + '><span>Kalitka (kichik eshik) qo\'shilsin</span></label>';
    } else if (i === 1) {
      h += group('Ramka profili (truba kesimi)', 'frame', C.frames, 'frame');
    } else if (i === 2) {
      h += group('Material', 'material', C.materials, '');
    } else if (i === 3) {
      h += '<p class="note" id="gb-patnote">' + (st.material === 'truba' ? 'Faqat truba tanlangan, lazer naqsh uchun list kerak. Oldingi qadamda listni tanlang.' : 'Lazer bilan list kesib shu naqsh chiqariladi.') + '</p>';
      h += group('Lazer gul (naqsh)', 'pattern', C.patterns, 'pattern');
    } else {
      h += group('Rang', 'color', C.colors, 'color');
      h += '<div class="gb-range"><label for="gb-w">Eni: <b id="gb-wv">' + st.w.toFixed(1) + ' m</b></label><input id="gb-w" type="range" min="' + C.w[0] + '" max="' + C.w[1] + '" step="0.1" value="' + st.w + '"></div>' +
           '<div class="gb-range"><label for="gb-h">Bo\'yi: <b id="gb-hv">' + st.h.toFixed(1) + ' m</b></label><input id="gb-h" type="range" min="' + C.h[0] + '" max="' + C.h[1] + '" step="0.1" value="' + st.h + '"></div>';
    }
    return h;
  }

  function sync() {
    // truba tanlansa naqsh majburan chiziq
    if (st.material === 'truba') st.pattern = 'chiziq';
    body.querySelectorAll('.gb-opt').forEach(function (l) {
      var name = l.getAttribute('data-name'), key = l.getAttribute('data-key');
      var dis = name === 'pattern' && st.material === 'truba' && key !== 'chiziq';
      var inp = l.querySelector('input');
      inp.disabled = dis; inp.checked = String(st[name]) === key;
      l.classList.toggle('is-off', dis);
    });
    body.querySelectorAll('.gb-thumb').forEach(function (t) {
      var k = t.getAttribute('data-kind');
      if (k === 'pattern' || k === 'shape' || k === 'top') t.innerHTML = thumb(k, t.getAttribute('data-key'));
    });
    var pn = body.querySelector('#gb-patnote');
    if (pn) pn.textContent = st.material === 'truba' ? 'Faqat truba tanlangan, lazer naqsh uchun list kerak. Oldingi qadamda listni tanlang.' : 'Lazer bilan list kesib shu naqsh chiqariladi.';
    view.innerHTML = window.GateArt.render(st, {dims: true});
  }

  function show(i) {
    cur = Math.max(0, Math.min(steps.length - 1, i));
    body.innerHTML = panel(cur);
    body.setAttribute('aria-label', steps[cur].title);
    nav.querySelectorAll('button').forEach(function (b, k) {
      b.setAttribute('aria-current', k === cur ? 'step' : 'false');
      b.classList.toggle('done', k < cur);
    });
    prev.hidden = cur === 0;
    next.textContent = cur === steps.length - 1 ? 'Narxni ko\'rish' : 'Keyingi qadam';
    sync();
  }

  function renderResult(d) {
    var h = '';
    if (!d.ok) {
      h = '<p class="note">' + esc(d.message || 'Narxni hisoblab bo\'lmadi.') + '</p>';
    } else {
      h += '<p class="gb-price">' + money(d.low) + ' – ' + money(d.high) + ' so\'m</p>';
      h += '<p class="note">Taxminiy narx. Usta borib o\'lchagach aniq narxni aytadi.</p>';
      if (d.match) {
        h += '<a class="gb-match" href="' + esc(d.match.url) + '">' +
          (d.match.photo ? '<img src="' + esc(d.match.photo) + '" alt="">' : '') +
          '<span><small>Eng o\'xshash darvoza (' + d.similarity + '% o\'xshash)</small><b>' + esc(d.match.title) + '</b>' +
          '<small>Narx shu darvoza va ustalar narxlaridan hisoblandi' + (d.match.per_piece ? ' (narxi dona uchun)' : '') + '.</small></span></a>';
      } else {
        h += '<p class="note">Katalogda aynan o\'xshash darvoza yo\'q, narx darvozalar o\'rtachasidan hisoblandi.</p>';
      }
    }
    h += '<p class="gb-sum"><b>Tanlovingiz:</b> ' + esc(d.summary || '') + '</p>';
    if (d.order_url) h += '<a class="btn" href="' + esc(d.order_url) + '">Ustalarni tanlab zakaz berish</a>';
    res.innerHTML = h;
    res.classList.remove('is-loading');
  }

  function estimate() {
    clearTimeout(timer);
    res.classList.add('is-loading');
    timer = setTimeout(function () {
      var q = new URLSearchParams({shape: st.shape, top: st.top, frame: st.frame, material: st.material, pattern: st.pattern, color: st.color, w: st.w, h: st.h, wicket: st.wicket ? 1 : 0});
      var my = ++seq;
      fetch(root.getAttribute('data-estimate') + '?' + q.toString(), {headers: {Accept: 'application/json'}})
        .then(function (r) { return r.json(); })
        .then(function (d) { if (my === seq) renderResult(d); })
        .catch(function () { res.innerHTML = '<p class="note">Narxni olib bo\'lmadi. Internetni tekshirib, qayta urinib ko\'ring.</p>'; res.classList.remove('is-loading'); });
    }, 300);
  }

  body.addEventListener('change', function (e) {
    var t = e.target;
    if (t.type === 'radio') { st[t.name] = t.value; }
    else if (t.id === 'gb-wicket') { st.wicket = t.checked; }
    sync(); estimate();
  });
  body.addEventListener('input', function (e) {
    var t = e.target;
    if (t.id === 'gb-w') { st.w = parseFloat(t.value); body.querySelector('#gb-wv').textContent = st.w.toFixed(1) + ' m'; }
    else if (t.id === 'gb-h') { st.h = parseFloat(t.value); body.querySelector('#gb-hv').textContent = st.h.toFixed(1) + ' m'; }
    else return;
    sync(); estimate();
  });
  nav.addEventListener('click', function (e) { var b = e.target.closest('button'); if (b) show(+b.getAttribute('data-i')); });
  prev.addEventListener('click', function () { show(cur - 1); });
  next.addEventListener('click', function () {
    if (cur < steps.length - 1) show(cur + 1);
    else res.scrollIntoView({behavior: 'smooth', block: 'center'});
  });

  nav.innerHTML = steps.map(function (s, i) { return '<button type="button" data-i="' + i + '"><span>' + (i + 1) + '</span>' + esc(s.title) + '</button>'; }).join('');
  show(0); estimate();
})();
