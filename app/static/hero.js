'use strict';

((app) => {
  const {$, $$, byId, featured, score, reducedMotion} = app;
  const hero = $('.hero');
  const control = $('[data-autoplay]');
  const delay = 6000;
  const backdrops = new Map($$('[data-banner]').map(image => [Number(image.dataset.banner), image]));
  let active;
  let paused = false;
  let onScreen = true;
  let timer;
  let touchStart;
  let selection = 0;
  let switching = false;

  function prepare(id) {
    const image = backdrops.get(id);
    if (image.dataset.src) {
      image.src = image.dataset.src;
      delete image.dataset.src;
    }
    return image;
  }

  async function select(id, manual = false) {
    const request = ++selection;
    clearTimeout(timer);
    const image = prepare(id);
    switching = true;
    if (active && !image.complete) {
      // Giữ backdrop đang xem cho đến khi ảnh được chọn sẵn sàng.
      await image.decode().catch(() => {});
      if (request !== selection) return;
    }
    switching = false;
    const previous = active?.id;
    active = byId.get(id);
    if (previous !== id) {
      backdrops.forEach((image, key) => {
        image.classList.toggle('is-outgoing', key === previous && !reducedMotion.matches);
        image.classList.toggle('is-visible', key === id);
      });
    }
    $('#feature-info').setAttribute('aria-live', manual ? 'polite' : 'off');
    const link = $('#featured-link');
    if (link) link.href = '/movies/' + id;
    const recommendations = $('#hero-recommendations');
    if (recommendations) {
      recommendations.href = '/recommendations/' + id;
      recommendations.querySelector('span').textContent = $(`[data-feature="${id}"]`).dataset.recommendationLabel;
    }
    (link || $('#title')).textContent = active.title;
    $('#rating').textContent = score(active);
    $('#year').textContent = active.year;
    $('#genre').textContent = active.lead;
    $('#summary').textContent = active.summary;
    $('#save-hero').dataset.save = id;
    $$('[data-feature]').forEach(button => button.setAttribute('aria-pressed', String(Number(button.dataset.feature) === id)));
    app.favorites.refresh(hero);
    schedule();
  }

  function move(step, manual) {
    const index = featured.indexOf(active.id);
    select(featured[(index + step + featured.length) % featured.length], manual);
  }

  function schedule() {
    clearTimeout(timer);
    const focusedAction = hero.querySelector('.intro :focus-visible');
    if (featured.length < 2 || paused || reducedMotion.matches || switching || focusedAction || !onScreen || touchStart ||
        document.hidden || $('dialog[open]')) return;
    prepare(featured[(featured.indexOf(active.id) + 1) % featured.length]);
    timer = setTimeout(() => move(1, false), delay);
  }

  function updateControl() {
    control.hidden = reducedMotion.matches;
    control.textContent = paused ? 'Tiếp tục chuyển phim' : 'Tạm dừng chuyển phim';
    schedule();
  }

  function init() {
    select(featured[0]);
    updateControl();
    control.addEventListener('click', () => { paused = !paused; updateControl(); });
    hero.addEventListener('transitionend', event => {
      if (event.propertyName === 'opacity' && event.target.matches('.backdrop.is-visible')) {
        hero.querySelector('.backdrop.is-outgoing')?.classList.remove('is-outgoing');
      }
    });
    hero.addEventListener('focusin', schedule);
    hero.addEventListener('focusout', () => requestAnimationFrame(schedule));
    hero.addEventListener('touchstart', event => {
      if (event.touches.length !== 1 || event.target.closest('button')) return;
      touchStart = event.touches[0];
      schedule();
    }, {passive: true});
    hero.addEventListener('touchend', event => {
      if (!touchStart) return;
      const touch = event.changedTouches[0];
      const dx = touch.clientX - touchStart.clientX;
      const dy = touch.clientY - touchStart.clientY;
      touchStart = null;
      if (Math.abs(dx) > 48 && Math.abs(dx) > 1.4 * Math.abs(dy)) move(dx < 0 ? 1 : -1, true);
      else schedule();
    }, {passive: true});
    hero.addEventListener('touchcancel', () => { touchStart = null; schedule(); });
    reducedMotion.addEventListener('change', updateControl);
    document.addEventListener('visibilitychange', schedule);
    if ('IntersectionObserver' in window) new IntersectionObserver(([entry]) => {
      onScreen = entry.isIntersecting;
      schedule();
    }, {rootMargin: '-72px 0px 0px 0px'}).observe(hero);
  }

  app.hero = {init, select, schedule, current: () => active};
})(window.MovieMatch);
