(function () {
  // Zakaz oynalarini ochish va yopish
  document.addEventListener('click', function (e) {
    var open = e.target.closest('[data-open]');
    if (open) {
      var d = document.getElementById(open.getAttribute('data-open'));
      if (d && d.showModal) { d.showModal(); var f = d.querySelector('input[type=tel]'); if (f) f.focus(); }
      return;
    }
    if (e.target.closest('[data-close]')) { var p = e.target.closest('dialog'); if (p) p.close(); return; }
    if (e.target.tagName === 'DIALOG') e.target.close();
  });
  // Ikki marta yuborilmasin
  document.addEventListener('submit', function (e) {
    var b = e.target.querySelector('button[type=submit]');
    if (b) { b.disabled = true; b.textContent = 'Yuborilmoqda'; }
  });
  // Havoladan #shop-... bilan kelsa, tegishli usta ajralib turadi (CSS :target) va ko'rinadi
  if (location.hash && document.querySelector(location.hash)) {
    document.querySelector(location.hash).scrollIntoView({block: 'center'});
  }
})();
