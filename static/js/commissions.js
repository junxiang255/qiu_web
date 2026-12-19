(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const toggle = $('toggle'), drawer = $('drawer');
  function menu(open) {
    drawer.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
  }
  toggle.onclick = () => menu(drawer.hidden);
  document.addEventListener('click', e => {
    if (!toggle.contains(e.target)) menu(false);
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !drawer.hidden) {
      menu(false);
      toggle.focus();
    }
  });
  matchMedia('(max-width:940px)').onchange = () => menu(false);

  const search = $('search');
  if (search) {
    const entries = Array.from(document.querySelectorAll('.commission'), card => ({
      card, text: Array.from(card.querySelectorAll('.name,.style,dt'), el => el.textContent.trim()).join(' ').toLowerCase()
    }));
    function filter() {
      const terms = search.value.trim().toLowerCase().split(/\s+/);
      let count = 0;
      for (const {card, text} of entries) {
        card.hidden = !terms.every(word => text.includes(word));
        if (!card.hidden) count++;
      }
      $('matches').textContent = search.value.trim() ? '找到 ' + count + ' 位画师' : '';
      $('no-results').hidden = count > 0;
    }
    search.closest('.find').hidden = false;
    search.oninput = filter;
    $('reset').onclick = () => { search.value = ''; filter(); search.focus(); };
    window.addEventListener('pageshow', filter);
  }

  const guide = $('guide'), viewer = $('viewer');
  function notify(text) {
    const status = guide.open ? guide.querySelector('[role=status]') : $('toast');
    clearTimeout(status.dismissTimer);
    status.textContent = text;
    status.dismissTimer = setTimeout(() => { status.textContent = ''; }, 2300);
  }
  async function copy(text, label) {
    try {
      await navigator.clipboard.writeText(text);
      notify(label + '已复制');
    } catch {
      if (guide.open) {
        $('brief').select();
        notify('请手动复制选中的消息');
      } else {
        window.prompt('请手动复制' + label, text);
      }
    }
  }
  document.querySelectorAll('[data-copy],[data-share]').forEach(button => {
    button.hidden = false;
    button.onclick = () => button.hasAttribute('data-share')
      ? copy(location.origin + location.pathname, '链接')
      : copy(button.dataset.copy, 'QQ 号');
  });

  for (const link of document.querySelectorAll('.sample')) {
    const image = link.querySelector('img');
    const portfolio = link.closest('.portfolio');
    const alternatives = Array.from(portfolio.querySelectorAll('.thumbs a'));
    function onFailure() {
      if (image.src !== link.href) { image.src = link.href; return; }
      const failed = alternatives.find(a => a.href === link.href);
      if (failed) failed.hidden = true;
      const next = alternatives.find(a => !a.hidden);
      if (next) {
        link.href = image.src = next.href;
        const amount = link.querySelector('.amount');
        if (amount) amount.hidden = true;
        return;
      }
      link.hidden = true;
      link.nextElementSibling.hidden = false;
    }
    image.onerror = onFailure;
    if (image.complete && !image.naturalWidth) onFailure();
  }
  if (!viewer.showModal) return;
  for (const dialog of [guide, viewer]) {
    dialog.querySelector('.close').onclick = () => dialog.close();
    dialog.addEventListener('click', event => {
      if (event.target !== dialog) return;
      const rect = dialog.getBoundingClientRect();
      const {clientX:x, clientY:y} = event;
      if (x < rect.left || x > rect.right || y < rect.top || y > rect.bottom) dialog.close();
    });
  }
  const help = document.querySelector('[data-guide]');
  help.hidden = false;
  help.onclick = () => {
    guide.querySelector('[role=status]').textContent = '';
    guide.showModal();
  };
  $('copy-brief').onclick = () => {
    const text = $('brief').value.trim();
    if (text) copy(text, '约稿消息');
    else { $('brief').focus(); notify('请先填写约稿消息'); }
  };

  const full = $('full');
  let urls = [], index = 0;
  function display(i) {
    index = (i + urls.length) % urls.length;
    $('prev').hidden = $('next').hidden = urls.length <= 1;
    $('position').textContent = (index + 1) + ' / ' + urls.length;
    $('load-error').hidden = true;
    full.hidden = false;
    full.alt = $('art-label').textContent + ' · 第 ' + (index + 1) + ' 张';
    full.src = $('original').href = urls[index];
  }
  full.onerror = () => { full.hidden = true; $('load-error').hidden = false; };
  document.querySelectorAll('.portfolio').forEach(portfolio => {
    portfolio.addEventListener('click', e => {
      const link = e.target.closest('a');
      if (!link || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      const name = portfolio.closest('.commission').querySelector('.name').textContent.trim();
      $('art-label').textContent = name + '的样图';
      urls = Array.from(new Set(Array.from(portfolio.querySelectorAll('a:not([hidden])'), a => a.href)));
      display(urls.indexOf(link.href));
      viewer.showModal();
    });
  });
  $('prev').onclick = () => display(index - 1);
  $('next').onclick = () => display(index + 1);
  viewer.addEventListener('keydown', e => {
    if (urls.length < 2) return;
    if (e.key === 'ArrowLeft') display(index - 1);
    if (e.key === 'ArrowRight') display(index + 1);
  });
  let start;
  viewer.addEventListener('touchstart', e => {
    start = e.touches.length === 1 ? e.touches[0] : null;
  }, {passive:true});
  viewer.addEventListener('touchcancel', () => { start = null; });
  viewer.addEventListener('touchend', e => {
    if (!start || urls.length < 2) return;
    const end = e.changedTouches[0], dx = end.clientX - start.clientX;
    if (Math.abs(dx) > 55 && Math.abs(dx) > 2 * Math.abs(end.clientY - start.clientY)) {
      display(index + (dx > 0 ? -1 : 1));
    }
    start = null;
  });
  viewer.onclose = () => { full.removeAttribute('src'); urls = []; start = null; };
})();
