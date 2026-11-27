/* ============================================================================
   site.js — поведение страницы Елены Масловской
   Без зависимостей. Каждый модуль включается сам, если нашёл свой элемент.
   ========================================================================= */
(function () {
  'use strict';

  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* --- 1. Шапка: тень после прокрутки + мобильное меню ------------------- */
  var header = document.querySelector('.site-header');
  var burger = document.querySelector('.burger');
  var mobileNav = document.getElementById('mobile-nav');

  if (header) {
    var onScroll = function () {
      header.classList.toggle('is-stuck', window.scrollY > 8);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  if (burger && mobileNav) {
    var setMenu = function (open) {
      burger.setAttribute('aria-expanded', String(open));
      mobileNav.classList.toggle('is-open', open);
      mobileNav.setAttribute('aria-hidden', String(!open));
    };

    setMenu(false);
    burger.addEventListener('click', function () {
      setMenu(burger.getAttribute('aria-expanded') !== 'true');
    });

    mobileNav.addEventListener('click', function (e) {
      if (e.target.closest('a')) setMenu(false);
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && burger.getAttribute('aria-expanded') === 'true') {
        setMenu(false);
        burger.focus();
      }
    });
  }

  /* --- 2. Появление блоков снизу при скролле ----------------------------- */
  var revealTargets = Array.prototype.slice.call(document.querySelectorAll('[data-reveal]'));

  if (!reduceMotion && 'IntersectionObserver' in window) {
    // Шаг задержки для соседей внутри одной группы (карточки, отзывы и т.п.)
    document.querySelectorAll('[data-reveal-group]').forEach(function (group) {
      Array.prototype.forEach.call(group.querySelectorAll('[data-reveal]'), function (el, i) {
        if (!el.style.getPropertyValue('--d')) el.style.setProperty('--d', String(i % 6));
      });
    });

    var io = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          entry.target.classList.add('is-in');
          io.unobserve(entry.target);
        });
      },
      { root: null, rootMargin: '0px 0px -8% 0px', threshold: 0.12 }
    );

    revealTargets.forEach(function (el) { io.observe(el); });

    // Страховка при быстрой прокрутке: если блок уже проскочили выше экрана,
    // IntersectionObserver мог его не поймать — показываем принудительно.
    var sweepQueued = false;
    var sweep = function () {
      sweepQueued = false;
      // Один замер на кадр: сначала читаем все позиции, потом пишем классы —
      // так браузер не пересчитывает layout между чтениями.
      var pending = [];
      for (var i = 0; i < revealTargets.length; i++) {
        var el = revealTargets[i];
        if (el.classList.contains('is-in')) continue;
        if (el.getBoundingClientRect().bottom < 40) pending.push(el);
      }
      for (var k = 0; k < pending.length; k++) pending[k].classList.add('is-in');
    };
    window.addEventListener('scroll', function () {
      if (sweepQueued) return;
      sweepQueued = true;
      window.requestAnimationFrame(sweep);
    }, { passive: true });

    // Страховка: если что-то осталось скрытым (старый браузер, печать) — показать
    window.addEventListener('beforeprint', function () {
      revealTargets.forEach(function (el) { el.classList.add('is-in'); });
    });
  } else {
    revealTargets.forEach(function (el) { el.classList.add('is-in'); });
  }

  /* --- 3. Активный пункт меню ------------------------------------------- */
  var navLinks = Array.prototype.slice.call(document.querySelectorAll('.nav-links a[href^="#"]'));
  var sections = navLinks
    .map(function (a) { return document.querySelector(a.getAttribute('href')); })
    .filter(Boolean);

  if (sections.length && 'IntersectionObserver' in window) {
    var navObserver = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          navLinks.forEach(function (a) {
            a.classList.toggle('is-current', a.getAttribute('href') === '#' + entry.target.id);
          });
        });
      },
      { rootMargin: '-45% 0px -50% 0px', threshold: 0 }
    );
    sections.forEach(function (s) { navObserver.observe(s); });
  }

  /* --- 4. Карусель отзывов ---------------------------------------------- */
  var track = document.getElementById('reviews-track');
  if (track) {
    var slides = Array.prototype.slice.call(track.children);
    var prev = document.getElementById('review-prev');
    var next = document.getElementById('review-next');
    var counter = document.getElementById('reviews-count');
    var dotsBox = document.getElementById('reviews-dots');
    var index = 0;
    var total = slides.length;

    var dots = slides.map(function (_, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'dot';
      b.setAttribute('aria-label', 'Отзыв ' + (i + 1) + ' из ' + total);
      b.addEventListener('click', function () { go(i); });
      if (dotsBox) dotsBox.appendChild(b);
      return b;
    });

    function go(i) {
      index = (i + total) % total;
      track.style.transform = 'translateX(-' + index * 100 + '%)';
      if (counter) counter.textContent = 'Отзыв ' + (index + 1) + ' из ' + total;
      dots.forEach(function (d, n) { d.setAttribute('aria-current', n === index ? 'true' : 'false'); });
      slides.forEach(function (s, n) {
        s.setAttribute('aria-hidden', n === index ? 'false' : 'true');
        // скрытые слайды не должны ловить фокус и проговариваться скринридером
        s.querySelectorAll('a, button').forEach(function (el) {
          if (n === index) el.removeAttribute('tabindex');
          else el.setAttribute('tabindex', '-1');
        });
      });
    }

    if (prev) prev.addEventListener('click', function () { go(index - 1); });
    if (next) next.addEventListener('click', function () { go(index + 1); });

    // Свайп на тач-устройствах
    var startX = 0, startY = 0, tracking = false;
    track.addEventListener('touchstart', function (e) {
      var t = e.changedTouches[0];
      startX = t.clientX; startY = t.clientY; tracking = true;
    }, { passive: true });

    track.addEventListener('touchend', function (e) {
      if (!tracking) return;
      tracking = false;
      var t = e.changedTouches[0];
      var dx = t.clientX - startX;
      var dy = t.clientY - startY;
      if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy)) go(dx < 0 ? index + 1 : index - 1);
    }, { passive: true });

    document.addEventListener('keydown', function (e) {
      var shell = document.getElementById('reviews');
      if (!shell) return;
      var r = shell.getBoundingClientRect();
      if (r.bottom < 0 || r.top > window.innerHeight) return;
      if (e.key === 'ArrowLeft') go(index - 1);
      if (e.key === 'ArrowRight') go(index + 1);
    });

    go(0);
  }

  /* --- 5. Ссылка «наверх» ------------------------------------------------ */
  document.querySelectorAll('[data-scroll-top]').forEach(function (el) {
    el.addEventListener('click', function (e) {
      e.preventDefault();
      window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
    });
  });
})();
