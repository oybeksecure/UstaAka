/* Darvoza tasviri: tanlangan qismlardan SVG yig'adi. Hammasi ustalar yasay oladigan qismlar. */
(function () {
  var S = 100, WALL = '#e9edf0';
  var FR = {yupqa: 7, orta: 10, qalin: 14};
  var COLORS = {qora:'#1b1d20', jigar:'#4a2f20', yashil:'#1f4a3a', kulrang:'#6b737b', oq:'#f1f1ee', oltin:'#a8802f'};
  var uid = 0;

  function f(n) { return Math.round(n * 10) / 10; }

  // list ichidagi lazer naqshlar (WALL rangda, ya'ni teshik)
  function cutouts(key, x, y, w, h) {
    var out = '', m = 10, i, j;
    x += m; y += m; w -= 2 * m; h -= 2 * m;
    if (w < 20 || h < 20) return '';
    if (key === 'romb' || key === 'doira') {
      var c = key === 'romb' ? 30 : 26, nx = Math.max(1, Math.floor(w / c)), ny = Math.max(1, Math.floor(h / c));
      var cw = w / nx, ch = h / ny, r = Math.min(cw, ch) * (key === 'romb' ? 0.36 : 0.26);
      for (i = 0; i < nx; i++) for (j = 0; j < ny; j++) {
        var cx = x + cw * (i + 0.5), cy = y + ch * (j + 0.5);
        out += key === 'romb'
          ? '<path d="M' + f(cx) + ' ' + f(cy - r) + 'L' + f(cx + r) + ' ' + f(cy) + 'L' + f(cx) + ' ' + f(cy + r) + 'L' + f(cx - r) + ' ' + f(cy) + 'Z"/>'
          : '<circle cx="' + f(cx) + '" cy="' + f(cy) + '" r="' + f(r) + '"/>';
      }
    } else if (key === 'toolqin') {
      var rows = Math.max(2, Math.floor(h / 34)), step = h / rows, wl = 44, k, d;
      for (j = 0; j < rows; j++) {
        var cy2 = y + step * (j + 0.5);
        d = 'M' + f(x) + ' ' + f(cy2);
        for (k = 0; k * wl < w; k++) d += 'q' + wl / 4 + ' -11 ' + wl / 2 + ' 0t' + wl / 2 + ' 0';
        out += '<path d="' + d + '" fill="none" stroke="' + WALL + '" stroke-width="9" stroke-linecap="round"/>';
      }
    } else if (key === 'gul' || key === 'yulduz') {
      var cols = Math.max(1, Math.round(w / 84)), s = w / cols, rws = Math.max(1, Math.floor(h / s));
      var oy = y + (h - rws * s) / 2;
      for (i = 0; i < cols; i++) for (j = 0; j < rws; j++) {
        var px = x + s * (i + 0.5), py = oy + s * (j + 0.5), a;
        if (key === 'gul') {
          for (a = 0; a < 8; a++) out += '<ellipse cx="' + f(px) + '" cy="' + f(py - s * 0.22) + '" rx="' + f(s * 0.065) + '" ry="' + f(s * 0.17) + '" transform="rotate(' + a * 45 + ' ' + f(px) + ' ' + f(py) + ')"/>';
          out += '<circle cx="' + f(px) + '" cy="' + f(py) + '" r="' + f(s * 0.07) + '"/>';
        } else {
          var q = s * 0.34;
          out += '<rect x="' + f(px - q) + '" y="' + f(py - q) + '" width="' + f(2 * q) + '" height="' + f(2 * q) + '" fill="none" stroke="' + WALL + '" stroke-width="4"/>' +
                 '<rect x="' + f(px - q) + '" y="' + f(py - q) + '" width="' + f(2 * q) + '" height="' + f(2 * q) + '" fill="none" stroke="' + WALL + '" stroke-width="4" transform="rotate(45 ' + f(px) + ' ' + f(py) + ')"/>' +
                 '<circle cx="' + f(px) + '" cy="' + f(py) + '" r="' + f(s * 0.07) + '"/>';
        }
      }
    }
    return out;
  }

  // bitta qanotning ichki qismi
  function leafInner(cfg, color, x, y0, w, H, padTop, id) {
    // y0: qanot tepasi (yoy tepaligi), padTop: naqsh boshlanadigan chiziq
    var bottom = H, out = '';
    var useBars = cfg.material === 'truba' || cfg.pattern === 'chiziq';
    if (useBars) {
      var n = Math.max(2, Math.floor(w / 17)), sp = w / n, i;
      for (i = 0; i < n; i++) out += '<rect x="' + f(x + sp * (i + 0.5) - 2.5) + '" y="' + f(y0) + '" width="5" height="' + f(bottom - y0) + '" fill="' + color + '"/>';
      out += '<rect x="' + f(x) + '" y="' + f((padTop + bottom) / 2 - 3) + '" width="' + f(w) + '" height="6" fill="' + color + '"/>';
      return out;
    }
    out += '<rect x="' + f(x - 0.8) + '" y="' + f(y0 - 1) + '" width="' + f(w + 1.6) + '" height="' + f(bottom - y0 + 1.8) + '" fill="' + color + '"/>';
    var cut = cutouts(cfg.pattern, x, padTop, w, bottom - padTop);
    if (cut) {
      var cid = 'gc' + (id);
      out += '<clipPath id="' + cid + '"><rect x="' + f(x) + '" y="' + f(padTop) + '" width="' + f(w) + '" height="' + f(bottom - padTop) + '"/></clipPath>' +
             '<g clip-path="url(#' + cid + ')" fill="' + WALL + '">' + cut + '</g>';
    }
    return out;
  }

  function outline(i, W, H, R) {
    return 'M' + f(i) + ' ' + f(H - i) + 'L' + f(i) + ' ' + f(R + i) + 'Q' + f(W / 2) + ' ' + f(-R + i) + ' ' + f(W - i) + ' ' + f(R + i) + 'L' + f(W - i) + ' ' + f(H - i) + 'Z';
  }

  // cfg: shape, top, frame, material, pattern, color, w, h, wicket
  // opts: {dims: bool}
  function render(cfg, opts) {
    opts = opts || {};
    var id = ++uid, W = cfg.w * S, H = cfg.h * S, fw = FR[cfg.frame] || 10;
    var color = COLORS[cfg.color] || COLORS.qora;
    var R = cfg.top === 'arka' ? Math.min(48, H * 0.17) : 0;
    var padTop = R + fw + 8;
    var vx = -34, vy = -14, vw = W + 68, vh = H + (opts.dims ? 46 : 26);
    var g = '', inner = '';
    var innerPath = outline(fw, W, H, R);
    var x0 = fw, x1 = W - fw, segs = [], bars = [], bw = fw * 0.8, dw = 95;
    if (cfg.wicket) { segs.push({a: x0, b: x0 + dw, door: true}); bars.push(x0 + dw + bw / 2); x0 += dw + bw; }
    if (cfg.shape === 'ikki') {
      var mid = (x0 + x1) / 2;
      segs.push({a: x0, b: mid - bw / 2}); segs.push({a: mid + bw / 2, b: x1}); bars.push(mid);
    } else segs.push({a: x0, b: x1});
    segs.forEach(function (l, k) { inner += leafInner(cfg, color, l.a, 0, l.b - l.a, H - fw, padTop, id + '_' + k); });
    bars.forEach(function (x) { inner += '<rect x="' + f(x - bw / 2) + '" y="0" width="' + f(bw) + '" height="' + f(H) + '" fill="' + color + '"/>'; });
    if (cfg.wicket) {
      var d0 = segs[0];
      inner += '<circle cx="' + f(d0.b - 12) + '" cy="' + f(H * 0.55) + '" r="4.5" fill="' + WALL + '"/>';
    }

    g += '<rect x="' + vx + '" y="' + vy + '" width="' + vw + '" height="' + vh + '" fill="' + WALL + '"/>';
    g += '<rect x="' + vx + '" y="' + f(H) + '" width="' + vw + '" height="' + (vh - H + vy) + '" fill="#cdd3d8"/>';
    // ustunlar
    g += '<rect x="-16" y="' + f(-6 + R * 0.2) + '" width="16" height="' + f(H + 6 - R * 0.2) + '" fill="#8c959d"/>' +
         '<rect x="' + f(W) + '" y="' + f(-6 + R * 0.2) + '" width="16" height="' + f(H + 6 - R * 0.2) + '" fill="#8c959d"/>';
    g += '<clipPath id="gi' + id + '"><path d="' + innerPath + '"/></clipPath>' +
         '<g clip-path="url(#gi' + id + ')">' + inner + '</g>';
    g += '<path fill="' + color + '" stroke="' + color + '" stroke-width="1.6" stroke-linejoin="round" fill-rule="evenodd" d="' + outline(0, W, H, R) + innerPath + '"/>';
    if (cfg.shape === 'surma') {
      g += '<rect x="-20" y="' + f(H - 1) + '" width="' + f(W + 40) + '" height="6" fill="#59616b"/>' +
           '<circle cx="' + f(W * 0.12) + '" cy="' + f(H + 2) + '" r="6" fill="#59616b"/><circle cx="' + f(W * 0.88) + '" cy="' + f(H + 2) + '" r="6" fill="#59616b"/>';
    }
    if (opts.dims) {
      g += '<g font-family="Archivo,system-ui,sans-serif" font-size="15" fill="#58616b" text-anchor="middle">' +
           '<path d="M0 ' + f(H + 22) + 'H' + f(W) + 'M0 ' + f(H + 17) + 'v10M' + f(W) + ' ' + f(H + 17) + 'v10" stroke="#58616b" stroke-width="1.5" fill="none"/>' +
           '<text x="' + f(W / 2) + '" y="' + f(H + 40) + '">' + cfg.w.toFixed(1) + ' m</text>' +
           '<text transform="translate(' + (vx + 12) + ' ' + f(H / 2) + ') rotate(-90)">' + cfg.h.toFixed(1) + ' m</text></g>';
    }
    return '<svg viewBox="' + vx + ' ' + vy + ' ' + vw + ' ' + vh + '" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Darvoza tasviri" preserveAspectRatio="xMidYMid meet">' + g + '</svg>';
  }

  window.GateArt = {render: render, colors: COLORS};

  // sahifada tayyor namuna bo'lsa chizib qo'yadi: <div data-gate-sample='{"shape":...}'>
  document.querySelectorAll('[data-gate-sample]').forEach(function (el) {
    try { el.innerHTML = render(JSON.parse(el.getAttribute('data-gate-sample')), {}); } catch (e) {}
  });
})();
