(() => {
  'use strict';
  document.documentElement.classList.add('js-enabled');

  // メニューの開閉。aria-expanded と aria-label を切り替え、リンク・Esc・768px 以上への変化で閉じる。
  const toggle = document.querySelector('[data-nav-toggle]');
  const list = document.querySelector('[data-nav]');
  if (toggle && list) {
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
    window.matchMedia('(min-width: 768px)').addEventListener('change', (e) => {
      if (e.matches) setOpen(false);
    });
  }

  // バナーのカルーセル。8 秒ごとに送り、手で送ったら数え直す。
  // 利用者が止めたとき・動きを減らす設定・マウスを乗せている間・フォーカス中・タブが隠れている間は送らない。
  const INTERVAL = 8000;
  const root = document.querySelector('[data-carousel]');
  const track = root?.querySelector('[data-carousel-track]');
  const slides = root ? [...root.querySelectorAll('[data-carousel-slide]')] : [];
  if (!root || !track || slides.length < 2) return;

  const controls = root.querySelector('[data-carousel-controls]');
  const dotsBox = root.querySelector('[data-carousel-dots]');
  const pauseBtn = root.querySelector('[data-carousel-pause]');
  const viewport = root.querySelector('[data-carousel-viewport]');

  const dots = slides.map((_, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'carousel__dot';
    b.setAttribute('aria-label', `${i + 1} 枚目のスライドを表示`);
    b.addEventListener('click', () => go(i, true));
    dotsBox.append(b);
    return b;
  });

  const state = {
    index: 0,
    userPaused: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
    hover: false,
    focus: false,
    pageHidden: document.visibilityState === 'hidden',
  };
  let timer = 0;
  let manual = false; // 最後の送りが手か。手のときは次の自動の送りまで aria-live を polite にする
  const running = () => !state.userPaused && !state.hover && !state.focus && !state.pageHidden;

  const render = () => {
    slides.forEach((s, i) => {
      const current = i === state.index;
      s.inert = !current;
      if (current) s.removeAttribute('aria-hidden');
      else s.setAttribute('aria-hidden', 'true');
    });
    dots.forEach((d, i) => {
      if (i === state.index) d.setAttribute('aria-current', 'true');
      else d.removeAttribute('aria-current');
    });
    track.style.transform = `translateX(${-100 * state.index}%)`;
    pauseBtn.setAttribute('aria-label', state.userPaused ? '自動再生を始める' : '自動再生を止める');
    pauseBtn.dataset.paused = String(state.userPaused);
  };

  // 止める条件が変わるたびに呼ぶ。動いていれば 8 秒を数え直す。
  // aria-live はスライドを書き換える前に決める（後だと手で送った 1 枚目が読み上げられない）
  const schedule = () => {
    clearTimeout(timer);
    if (running()) timer = setTimeout(() => go(state.index + 1, false), INTERVAL);
    track.setAttribute('aria-live', running() && !manual ? 'off' : 'polite');
  };

  function go(i, byHand) {
    manual = byHand;
    state.index = (i + slides.length) % slides.length;
    schedule();
    render();
  }

  root.querySelector('[data-carousel-prev]').addEventListener('click', () => go(state.index - 1, true));
  root.querySelector('[data-carousel-next]').addEventListener('click', () => go(state.index + 1, true));
  pauseBtn.addEventListener('click', () => {
    state.userPaused = !state.userPaused;
    schedule();
    render();
  });
  root.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowLeft') go(state.index - 1, true);
    else if (e.key === 'ArrowRight') go(state.index + 1, true);
  });

  root.addEventListener('mouseenter', () => { state.hover = true; schedule(); });
  root.addEventListener('mouseleave', () => { state.hover = false; schedule(); });
  root.addEventListener('focusin', () => { state.focus = true; schedule(); });
  root.addEventListener('focusout', (e) => {
    if (root.contains(e.relatedTarget)) return;
    state.focus = false;
    schedule();
  });
  document.addEventListener('visibilitychange', () => {
    state.pageHidden = document.visibilityState === 'hidden';
    schedule();
  });

  // スワイプ: 横に 40px 以上かつ縦より大きいときだけ送る
  let start = null;
  viewport.addEventListener('pointerdown', (e) => { start = { x: e.clientX, y: e.clientY }; });
  viewport.addEventListener('pointercancel', () => { start = null; });
  viewport.addEventListener('pointerup', (e) => {
    if (!start) return;
    const dx = e.clientX - start.x;
    const dy = e.clientY - start.y;
    start = null;
    if (Math.abs(dx) >= 40 && Math.abs(dx) > Math.abs(dy)) go(state.index + (dx < 0 ? 1 : -1), true);
  });

  controls.hidden = false;
  schedule();
  render();
})();
