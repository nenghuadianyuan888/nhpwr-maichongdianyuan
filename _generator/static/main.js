(function () {
  'use strict';

  // 移动端菜单
  var mb = document.querySelector('.menu-btn'), nav = document.querySelector('.nav');
  if (mb && nav) mb.addEventListener('click', function () { nav.classList.toggle('open'); });

  // 首页 Hero 轮播
  var slides = [].slice.call(document.querySelectorAll('.hero .slide'));
  var dots = [].slice.call(document.querySelectorAll('.hero-dots button'));
  var cur = 0, timer = null;
  function show(i) {
    if (!slides.length) return;
    cur = (i + slides.length) % slides.length;
    slides.forEach(function (s, k) { s.classList.toggle('on', k === cur); });
    dots.forEach(function (d, k) { d.classList.toggle('on', k === cur); });
  }
  function auto() { clearInterval(timer); timer = setInterval(function () { show(cur + 1); }, 6000); }
  dots.forEach(function (d, i) { d.addEventListener('click', function () { show(i); auto(); }); });
  var pv = document.querySelector('.hero-arrow.prev'), nx = document.querySelector('.hero-arrow.next');
  if (pv) pv.addEventListener('click', function () { show(cur - 1); auto(); });
  if (nx) nx.addEventListener('click', function () { show(cur + 1); auto(); });
  if (slides.length > 1) { show(0); auto(); }

  // tab 过滤（产品 / 解决方案 / 新闻 / 常见问题）
  function bindTabs(groupAttr, itemAttr, btnSel, itemSel) {
    var btns = [].slice.call(document.querySelectorAll(btnSel));
    if (!btns.length) return;
    var items = [].slice.call(document.querySelectorAll(itemSel));
    btns.forEach(function (b) {
      b.addEventListener('click', function () {
        var v = b.getAttribute(groupAttr);
        btns.forEach(function (x) { x.classList.toggle('on', x === b); });
        items.forEach(function (it) {
          var cats = (it.getAttribute(itemAttr) || '').split('|');
          it.classList.toggle('hide', !(v === 'all' || cats.indexOf(v) > -1));
        });
      });
    });
  }
  bindTabs('data-cat', 'data-cats', '.ptabs button', '.pgrid .pcard');
  bindTabs('data-sol', 'data-sols', '.sol-tabs button', '.sol-grid .sol-card');
  bindTabs('data-ncat', 'data-ncats', '.news-tabs button', '.nfilter-item');

  // FAQ 手风琴
  [].slice.call(document.querySelectorAll('.faq-q')).forEach(function (q) {
    q.addEventListener('click', function () { q.parentNode.classList.toggle('on'); });
  });

  // 产品图库缩略图
  [].slice.call(document.querySelectorAll('.pd-thumbs')).forEach(function (box) {
    var main = document.querySelector('.pd-main img');
    [].slice.call(box.querySelectorAll('img')).forEach(function (t) {
      t.addEventListener('click', function () {
        if (main) main.src = t.getAttribute('data-full') || t.src;
        [].slice.call(box.querySelectorAll('img')).forEach(function (x) { x.classList.remove('on'); });
        t.classList.add('on');
      });
    });
  });

  // 搜索：产品列表页按 ?q= 过滤
  var q = new URLSearchParams(location.search).get('q');
  if (q) {
    var cards = [].slice.call(document.querySelectorAll('.pgrid .pcard'));
    if (cards.length) {
      var kw = q.trim().toLowerCase();
      var n = 0;
      cards.forEach(function (c) {
        var ok = (c.textContent || '').toLowerCase().indexOf(kw) > -1;
        c.classList.toggle('hide', !ok); if (ok) n++;
      });
      var cnt = document.querySelector('.list-count');
      if (cnt) cnt.textContent = '搜索 “' + q + '” 共 ' + n + ' 条结果';
    }
  }

  // 客服飘窗
  function pop(id) {
    [].slice.call(document.querySelectorAll('.fab-pop')).forEach(function (p) {
      p.classList.toggle('on', p.id === id);
    });
  }
  [].slice.call(document.querySelectorAll('.fab .fbtn[data-pop]')).forEach(function (b) {
    b.addEventListener('click', function () {
      var el = document.getElementById(b.getAttribute('data-pop'));
      var on = el && el.classList.contains('on');
      pop(null); if (!on) pop(b.getAttribute('data-pop'));
    });
  });
  document.addEventListener('click', function (e) {
    if (!e.target.closest || !e.target.closest('.fab')) pop(null);
  });

  // 返回顶部
  var top = document.querySelector('.to-top');
  if (top) {
    window.addEventListener('scroll', function () { top.classList.toggle('on', window.scrollY > 500); });
    top.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });
  }

  // 留言表单（静态站：只做必填提示）
  var form = document.querySelector('.c-form form');
  if (form) form.addEventListener('submit', function (e) {
    e.preventDefault();
    var t = form.querySelector('.form-tip');
    if (t) t.textContent = '已记录，请直接拨打 0531-68684888 或添加微信 18766446695 联系我们。';
  });
})();