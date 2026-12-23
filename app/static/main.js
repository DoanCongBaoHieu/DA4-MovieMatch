'use strict';

((app) => {
  const {$, $$, byId, picks, escape, poster, icon, score, cards, reducedMotion} = app;
  const header = $('header');
  const nav = $('#main-nav');
  const menu = $('.menu-toggle');
  const details = $('#details');
  const retry = details.querySelector('[data-pick-for-me]');
  let context = 'solo';
  let recentOpener;

  function setMenu(open) {
    menu.setAttribute('aria-expanded', String(open));
    nav.classList.toggle('is-open', open);
  }

  function syncNavigation() {
    header.classList.toggle('is-scrolled', !app.isHome || scrollY > 12);
    if (!app.isHome) return;
    const edge = header.offsetHeight + 32;
    const section = !app.online && $('#the-loai').getBoundingClientRect().top <= edge ? '#the-loai' :
      $('#chon-phim').getBoundingClientRect().top <= edge ? '#chon-phim' : '#dau';
    nav.querySelectorAll('a').forEach(link => {
      if (link.hash === section) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  }

  function selectContext(key, animate = true) {
    context = key;
    $$('[data-context]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.context === key)));
    const grid = $('#picks');
    cards(grid, picks[key].map(id => byId.get(id)));
    if (animate && !reducedMotion.matches) grid.animate([{opacity: .6}, {opacity: 1}], {duration: 220});
  }

  function showDetails(id, fromPick = false) {
    const movie = byId.get(id);
    $('#detail-title').textContent = movie.title;
    $('#detail-content').innerHTML = `
      ${poster(movie, false)}
      <div class="detail-copy">
        ${fromPick ? '<p class="pick-note">' + (app.online ? 'Chọn ngẫu nhiên theo hoàn cảnh xem.' : 'Chọn ngẫu nhiên từ danh sách biên tập.') + '</p>' : ''}
        <p>${escape([movie.year, ...movie.genres].filter(Boolean).join(' · ')) || 'Chưa có năm phát hành hoặc thể loại'}</p>
        <p><b class="score">${movie.rating === null ? '' : icon('star')} ${score(movie)}</b>${movie.count ? ' · ' + movie.count.toLocaleString('vi') + ' lượt đánh giá trên MovieLens' : ' trên MovieLens'}</p>
        ${movie.summary ? '<p>' + escape(movie.summary) + '</p>' : ''}
        ${app.online ? `<a class="text-action" href="/movies/${id}">Xem chi tiết ${icon('arrow')}</a>` : ''}
        <button class="save" data-save="${id}">${icon('bookmark')}<span>Lưu phim</span></button>
      </div>`;
    if (fromPick && !reducedMotion.matches) $('#detail-content').animate([{opacity:.65}, {opacity:1}], 240);
    app.favorites.refresh(details);
    app.artwork?.watch(details);
    retry.hidden = !fromPick;
    if (!details.open) {
      details.showModal();
      details.scrollTop = 0;
    }
    app.hero?.schedule();
  }

  document.addEventListener('error', event => {
    if (event.target.matches?.('.poster img, .cast-photo img, .movie-backdrop img, .member-avatar img')) event.target.hidden = true;
  }, true);
  function markPosterLoaded(image) {
    if (image.matches?.('.poster img') && image.naturalWidth > 0) image.dataset.loaded = '';
  }
  document.addEventListener('load', event => markPosterLoaded(event.target), true);
  $$('.poster img').forEach(markPosterLoaded);
  $$('.member-avatar img').forEach(image => {
    if (image.complete && !image.naturalWidth) image.hidden = true;
  });
  window.addEventListener('scroll', syncNavigation, {passive: true});
  window.addEventListener('resize', () => {
    syncNavigation();
    if (matchMedia('(min-width: 901px)').matches) setMenu(false);
  });
  details.addEventListener('close', () => {
    if (recentOpener) $('#recent-rail [data-details="' + recentOpener + '"]')?.focus({preventScroll: true});
    recentOpener = null;
    app.hero?.schedule();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && nav.classList.contains('is-open') && !$('dialog[open]')) {
      setMenu(false);
      menu.focus();
    }
    if (!app.online && event.key === '/' && !$('dialog[open]') && !event.ctrlKey && !event.altKey && !event.metaKey) {
      event.preventDefault();
      setMenu(false);
      app.search.open('search');
    }
  });
  document.addEventListener('click', event => {
    if (nav.classList.contains('is-open') && !menu.contains(event.target)) {
      if (nav.contains(event.target)) menu.focus({preventScroll: true});
      setMenu(false);
    }
    const button = event.target.closest('button');
    if (!button) return;
    const data = button.dataset;
    if (button === menu) {
      const open = menu.getAttribute('aria-expanded') !== 'true';
      setMenu(open);
      if (open) nav.querySelector('a').focus();
    }
    if (button.id === 'related') app.search.open('related');
    if (data.open) app.search.open(data.open);
    if (data.genre) app.search.open('all', data.genre);
    if (data.feature) app.hero.select(Number(data.feature), true);
    if (data.context) selectContext(data.context);
    if (data.save) app.favorites.toggle(Number(data.save), button);
    if (data.details) {
      if (button.closest('#recent-rail')) recentOpener = data.details;
      showDetails(Number(data.details));
    }
    if ('close' in data) button.closest('dialog').close();
  });
  app.search?.init();
  if (app.isHome) {
    app.hero.init();
    selectContext(context, false);
    app.discovery.init(() => context, showDetails);
    app.carousel.init();
    app.history.sync();
  }
  app.favorites.refresh();
  const recommendations = $('#recommendations-grid');
  if (recommendations) cards(recommendations, app.movies, 'recommendations');
  window.addEventListener('pageshow', event => {
    if (!event.persisted) return;
    app.favorites.sync();
    if (app.isHome) app.history.sync();
  });
  syncNavigation();
})(window.MovieMatch);
