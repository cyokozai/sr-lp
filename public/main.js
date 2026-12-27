(() => {
  'use strict';
  document.documentElement.classList.add('js-enabled');

  // メニューの開閉。aria-expanded と aria-label を切り替え、リンク・Esc・1024px 以上への変化で閉じる。
  const toggle = document.querySelector('[data-nav-toggle]');
  const list = document.querySelector('[data-nav]');
  if (!toggle || !list) return;

  const setOpen = (open) => {
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'メニューを閉じる' : 'メニューを開く');
    list.dataset.open = String(open);
  };
  const isOpen = () => toggle.getAttribute('aria-expanded') === 'true';

  setOpen(false);
  toggle.hidden = false;
  toggle.addEventListener('click', () => setOpen(!isOpen()));
  list.addEventListener('click', (e) => {
    if (e.target.closest('a')) setOpen(false);
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && isOpen()) {
      setOpen(false);
      toggle.focus();
    }
  });
  window.matchMedia('(min-width: 1024px)').addEventListener('change', (e) => {
    if (e.matches) setOpen(false);
  });
})();
