/* ============================================================================
   contact-widget.js — плавающее окно «связаться с Еленой»
   Работает само по себе: собирает заявку и отправляет её
      1) на /api/lead (если сайт стоит на Node-сервере с Telegram-ботом),
      2) в Telegram Елены напрямую по ссылке t.me (страховка без сервера),
      3) оставляет копию в localStorage, чтобы заявка не потерялась.
   Тексты и контакты задаются в data-атрибутах кнопки-лаунчера.
   ========================================================================= */
(function () {
  'use strict';

  var launcher = document.getElementById('cw-launcher');
  var panel = document.getElementById('cw-panel');
  if (!launcher || !panel) return;

  var TELEGRAM_USER = 'maslovskayaelena'; // @maslovskayaelena
  var form = document.getElementById('cw-form');
  var formView = document.getElementById('cw-form-view');
  var successView = document.getElementById('cw-success');
  var successText = document.getElementById('cw-success-text');
  var previewBox = document.getElementById('cw-preview');
  var statusBox = document.getElementById('cw-status');
  var submitBtn = document.getElementById('cw-submit');
  var sendTelegramBtn = document.getElementById('cw-send-telegram');
  var resetBtn = document.getElementById('cw-reset');
  var closeBtn = document.getElementById('cw-close');
  var teaser = document.getElementById('cw-teaser');
  var teaserClose = document.getElementById('cw-teaser-close');

  var lastFocused = null;
  var draft = null;
  var sending = false;

  /* ---------- открытие/закрытие ---------- */
  function openPanel() {
    setStatus('', '');
    lastFocused = document.activeElement;
    panel.classList.add('is-open');
    panel.setAttribute('aria-hidden', 'false');
    launcher.classList.add('is-hidden');
    launcher.setAttribute('aria-expanded', 'true');
    hideTeaser();
    window.setTimeout(function () {
      var first = formView && !formView.hidden ? form.querySelector('input:not([type=hidden])') : closeBtn;
      if (first) first.focus({ preventScroll: true });
    }, 260);
    track('open_form');
  }

  function closePanel() {
    panel.classList.remove('is-open');
    panel.setAttribute('aria-hidden', 'true');
    launcher.classList.remove('is-hidden');
    launcher.setAttribute('aria-expanded', 'false');
    if (lastFocused && document.contains(lastFocused) && typeof lastFocused.focus === 'function') {
      lastFocused.focus({ preventScroll: true });
    }
  }

  launcher.addEventListener('click', function (e) {
    e.stopPropagation();
    openPanel();
  });
  if (closeBtn) closeBtn.addEventListener('click', closePanel);

  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    if (panel.classList.contains('is-open')) closePanel();
    else hideTeaser();
  });

  // Закрытие по клику вне окна — только на больших экранах, чтобы не мешать на телефоне
  document.addEventListener('click', function (e) {
    if (!panel.classList.contains('is-open')) return;
    if (window.innerWidth < 720) return;
    if (panel.contains(e.target) || launcher.contains(e.target)) return;
    closePanel();
  });

  /* ---------- подсказка-тизер через 12 секунд ---------- */
  var teaserTimer;
  function showTeaser() {
    if (!teaser || panel.classList.contains('is-open')) return;
    if (sessionStorage.getItem('cw_teaser_off') === '1') return;
    if (localStorage.getItem('cw_subscribed') === '1') return;
    teaser.classList.add('is-visible');
    teaser.setAttribute('aria-hidden', 'false');
    teaserTimer = window.setTimeout(hideTeaser, 14000);
  }

  function hideTeaser() {
    if (!teaser) return;
    teaser.classList.remove('is-visible');
    teaser.setAttribute('aria-hidden', 'true');
    window.clearTimeout(teaserTimer);
  }

  if (teaserClose) {
    teaserClose.addEventListener('click', function (e) {
      e.stopPropagation();
      hideTeaser();
      sessionStorage.setItem('cw_teaser_off', '1');
    });
  }
  if (teaser) {
    teaser.addEventListener('click', function (e) {
      if (e.target === teaserClose) return;
      e.stopPropagation();
      openPanel();
    });
  }
  if (!localStorage.getItem('cw_subscribed')) {
    window.setTimeout(showTeaser, 12000);
  }

  /* ---------- валидация ---------- */
  function fieldOf(el) {
    return el.closest('.field');
  }

  function setError(el, message) {
    var wrap = fieldOf(el);
    if (!wrap) return;
    wrap.classList.toggle('has-error', Boolean(message));
    var box = wrap.querySelector('.err');
    if (box) box.textContent = message || '';
    el.setAttribute('aria-invalid', message ? 'true' : 'false');
  }

  function normalizeTelegram(v) {
    return v.trim().replace(/^https?:\/\/(t\.me|telegram\.me)\//i, '').replace(/^@+/, '').replace(/\/+$/, '');
  }

  function validate() {
    var ok = true;
    var name = form.elements.name;
    var tg = form.elements.telegram;
    var task = form.elements.task;

    if (name.value.trim().length < 2) {
      setError(name, 'Напишите, как к вам обращаться');
      ok = false;
    } else setError(name, '');

    var tgValue = normalizeTelegram(tg.value);
    if (!tgValue || !/^[a-zA-Z0-9_]{4,33}$/.test(tgValue)) {
      setError(tg, 'Укажите ник в Telegram: например, elena_m или @elena_m');
      ok = false;
    } else {
      setError(tg, '');
      tg.value = '@' + tgValue;
    }

    if (task.value.trim().length < 5) {
      setError(task, 'Пару слов о задаче — так ответ будет точнее');
      ok = false;
    } else setError(task, '');

    return ok;
  }

  // Мягкая проверка на вводе: убираем ошибку, как только поле исправили
  ['name', 'telegram', 'task'].forEach(function (key) {
    var el = form.elements[key];
    if (!el) return;
    el.addEventListener('input', function () {
      var wrap = fieldOf(el);
      if (wrap && wrap.classList.contains('has-error')) setError(el, '');
    });
  });

  /* ---------- сбор заявки ---------- */
  function collect() {
    var data = {
      name: form.elements.name.value.trim(),
      telegram: '@' + normalizeTelegram(form.elements.telegram.value),
      task: form.elements.task.value.trim(),
      extra: (form.elements.extra && form.elements.extra.value.trim()) || '',
      topic: (form.elements.topic && form.elements.topic.value) || '',
      page: location.href,
      time: new Date().toISOString()
    };
    return data;
  }

  function messageText(d) {
    var lines = [
      'Заявка с сайта maslovskaya.by',
      '',
      'Имя: ' + d.name,
      'Telegram: ' + d.telegram
    ];
    if (d.topic) lines.push('Тема: ' + d.topic);
    lines.push('Задача: ' + d.task);
    if (d.extra) lines.push('Другие способы связи: ' + d.extra);
    return lines.join('\n');
  }

  function storeLead(d) {
    try {
      var key = 'cw_leads';
      var list = JSON.parse(localStorage.getItem(key) || '[]');
      list.push(d);
      localStorage.setItem(key, JSON.stringify(list.slice(-20)));
    } catch (err) { /* приватный режим — молча пропускаем */ }
  }

  /* ---------- отправка ---------- */
  function setStatus(kind, text) {
    if (!statusBox) return;
    statusBox.className = 'cw-status' + (kind ? ' is-' + kind : '');
    statusBox.textContent = text || '';
  }

  function showSuccess(d) {
    draft = d;
    storeLead(d);
    localStorage.setItem('cw_subscribed', '1');
    if (formView) formView.hidden = true;
    if (successView) {
      successView.classList.add('is-visible');
      successView.hidden = false;
    }
    if (previewBox) previewBox.textContent = messageText(d);
    if (successText) {
      successText.textContent = 'Заявка сохранена. Открою чат с Еленой в Telegram — останется нажать «Отправить», чтобы она увидела сообщение.';
    }
    var tgLink = buildTelegramLink(d);
    if (sendTelegramBtn) {
      sendTelegramBtn.href = tgLink;
      sendTelegramBtn.addEventListener('click', function () { track('send_telegram'); });
    }
    // На телефоне сразу открываем Telegram — там человек и допишет сообщение
    if (/Android|iPhone|iPad|iPod/i.test(navigator.userAgent)) {
      window.setTimeout(function () { window.open(tgLink, '_blank', 'noopener'); }, 700);
    }
  }

  function buildTelegramLink(d) {
    return 'https://t.me/' + TELEGRAM_USER + '?text=' + encodeURIComponent(
      'Здравствуйте, Елена! Меня зовут ' + d.name + '.\n\n' + d.task +
      (d.topic ? '\n\nТема: ' + d.topic : '') +
      '\n\nМой Telegram: ' + d.telegram +
      (d.extra ? '\nДругие способы связи: ' + d.extra : '')
    );
  }

  function resetForm() {
    form.reset();
    ['name', 'telegram', 'task', 'extra'].forEach(function (k) {
      if (form.elements[k]) setError(form.elements[k], '');
    });
    setStatus('', '');
    if (formView) formView.hidden = false;
    if (successView) {
      successView.classList.remove('is-visible');
      successView.hidden = true;
    }
    var first = form.elements.name;
    if (first) first.focus({ preventScroll: true });
  }

  if (resetBtn) resetBtn.addEventListener('click', resetForm);

  if (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (sending) return;
      setStatus('', '');

      if (!validate()) {
        var bad = form.querySelector('.has-error input, .has-error textarea');
        if (bad) bad.focus({ preventScroll: true });
        return;
      }

      var data = collect();

      sending = true;
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.dataset.label = submitBtn.innerHTML;
        submitBtn.innerHTML = 'Отправляю…';
      }

      var finish = function (delivered) {
        sending = false;
        if (submitBtn) {
          submitBtn.disabled = false;
          if (submitBtn.dataset.label) submitBtn.innerHTML = submitBtn.dataset.label;
        }
        showSuccess(data);
        track(delivered ? 'lead_delivered' : 'lead_saved');
      };

      // Пробуем серверную отправку; если её нет — не считаем это ошибкой
      fetch('/api/lead', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
        keepalive: true
      })
        .then(function (r) { return r.ok ? r.json().catch(function () { return {}; }) : Promise.reject(r.status); })
        .then(function () { finish(true); })
        .catch(function () { finish(false); });

      // Страховка по времени: не держим человека дольше 8 секунд
      window.setTimeout(function () {
        if (sending) finish(false);
      }, 8000);
    });
  }

  /* ---------- кнопки-триггеры по всей странице ---------- */
  document.querySelectorAll('[data-open-contact]').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      // не даём этому клику дойти до обработчика «клик вне окна»
      e.stopPropagation();
      openPanel();
      var topic = btn.getAttribute('data-topic');
      var topicField = form && form.elements.topic;
      if (topic && topicField) topicField.value = topic;
    });
  });

  /* ---------- простой счётчик событий (необязательный) ---------- */
  function track(eventName) {
    window.dataLayer = window.dataLayer || [];
    window.dataLayer.push({ event: 'cw_' + eventName });
  }
})();
