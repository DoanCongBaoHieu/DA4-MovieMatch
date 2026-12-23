'use strict';

((app) => {
  const {$, escape, poster, remember, movieRequest} = app;
  const form = $('#quick-search');
  const trigger = $('[data-quick-open]');
  const input = $('#quick-query');
  const list = $('#quick-results');
  const status = $('#quick-status');
  const skeleton = $('.quick-skeleton');
  let timer;
  let controller;
  let movies = [];
  let active = -1;

  function highlight(index) {
    active = index;
    [...list.children].forEach((option, i) => option.setAttribute('aria-selected', String(i === active)));
    if (active >= 0) {
      input.setAttribute('aria-activedescendant', list.children[active].id);
      list.children[active].scrollIntoView({block: 'nearest'});
    } else input.removeAttribute('aria-activedescendant');
  }

  function clear() {
    clearTimeout(timer);
    controller?.abort();
    movies = [];
    app.artwork?.unwatch(list);
    list.replaceChildren();
    input.setAttribute('aria-expanded', 'false');
    highlight(-1);
    skeleton.hidden = true;
    status.replaceChildren();
  }

  function close(focus = false) {
    form.hidden = true;
    trigger.setAttribute('aria-expanded', 'false');
    clear();
    if (focus) trigger.focus();
  }

  function open() {
    form.hidden = false;
    trigger.setAttribute('aria-expanded', 'true');
    input.focus();
    if (input.value.trim()) queue();
  }

  async function fetchResults(query) {
    const request = new AbortController();
    controller = request;
    skeleton.hidden = false;
    status.textContent = 'Đang tìm phim…';
    try {
      const data = await movieRequest('/api/movies/search?' + new URLSearchParams({q: query}), request.signal);
      if (request.signal.aborted || form.hidden) return;
      movies = remember(data.items);
      list.innerHTML = movies.map((movie, index) => `
        <a class="quick-item" href="/movies/${movie.id}" tabindex="-1" role="option" aria-selected="false" id="quick-option-${index}">
          ${poster(movie, false)}
          <span><strong>${escape(movie.title)}</strong>${movie.year ? `<small>${escape(movie.year)}</small>` : ''}</span>
        </a>`).join('');
      app.artwork?.watch(list);
      input.setAttribute('aria-expanded', String(movies.length > 0));
      status.textContent = movies.length ? '' : 'Chưa tìm thấy phim phù hợp.';
    } catch {
      if (request.signal.aborted) return;
      status.textContent = 'Chưa tải được gợi ý. Bạn vẫn có thể xem toàn bộ kết quả.';
    } finally {
      if (controller === request) skeleton.hidden = true;
    }
  }

  function queue() {
    clear();
    const query = input.value.trim();
    if (query) timer = setTimeout(() => fetchResults(query), 300);
  }

  function choose(index) {
    const movie = movies[index];
    if (!movie) return;
    close(true);
    location.assign('/movies/' + movie.id);
  }

  trigger.addEventListener('click', () => form.hidden ? open() : close(true));
  $('[data-quick-close]').addEventListener('click', () => close(true));
  input.addEventListener('input', queue);
  form.addEventListener('submit', event => {
    if (event.submitter?.classList.contains('quick-all') || active < 0) return;
    event.preventDefault();
    choose(active);
  });
  document.addEventListener('pointerdown', event => {
    if (!form.hidden && !form.contains(event.target) && !trigger.contains(event.target)) close();
  });
  form.addEventListener('focusout', event => {
    if (event.relatedTarget && !form.contains(event.relatedTarget) && event.relatedTarget !== trigger) close();
  });
  document.addEventListener('keydown', event => {
    if (event.key === '/' && !$('dialog:modal') && !event.target.matches('input,textarea,select,[contenteditable]') &&
        !event.ctrlKey && !event.altKey && !event.metaKey) {
      event.preventDefault();
      open();
    }
    if (form.hidden) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      close(true);
    }
    if (event.target === input && movies.length && ['ArrowDown', 'ArrowUp'].includes(event.key)) {
      event.preventDefault();
      const step = event.key === 'ArrowDown' ? 1 : -1;
      highlight(active < 0 ? (step === 1 ? 0 : movies.length - 1) : (active + step + movies.length) % movies.length);
    }
    if (event.target === input && event.key === 'Enter' && active >= 0) {
      event.preventDefault();
      choose(active);
    }
  });
})(window.MovieMatch);
