'use strict';

((app) => {
  const {$, movies, cards, reducedMotion} = app;
  const rail = $('#top-rail');
  const previous = $('[data-rail="-1"]');
  const next = $('[data-rail="1"]');

  function sync() {
    previous.setAttribute('aria-disabled', String(rail.scrollLeft <= 1));
    next.setAttribute('aria-disabled', String(rail.scrollLeft + rail.clientWidth >= rail.scrollWidth - 1));
  }

  function init() {
    cards(rail, movies.slice(0, 10), 'rank');
    for (const button of [previous, next]) {
      button.addEventListener('click', () => {
        if (button.getAttribute('aria-disabled') === 'true') return;
        const step = rail.firstElementChild.getBoundingClientRect().width + parseFloat(getComputedStyle(rail).columnGap);
        const visible = Math.max(1, Math.floor((rail.clientWidth + 1) / step));
        rail.scrollBy({left: step * visible * Number(button.dataset.rail), behavior: reducedMotion.matches ? 'instant' : 'smooth'});
      });
    }
    rail.addEventListener('scroll', sync, {passive: true});
    new ResizeObserver(sync).observe(rail);
    sync();
  }

  app.carousel = {init};
})(window.MovieMatch);
