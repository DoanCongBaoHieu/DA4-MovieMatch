'use strict';

((app) => {
  const {$, $$, byId, poster, escape, remember, announce} = app;
  const input = $('#preference-query');
  const grid = $('#picker-movies');
  const selected = $('#selected-movies');
  const more = $('#picker-more');
  let ids = [], onChange, source = 'popular', controller, timer, page = 1, choices = [];

  function replace(container, html) {
    app.artwork.unwatch(container);
    container.innerHTML = html;
    app.artwork.watch(container);
  }

  function paintChoices() {
    const focused = document.activeElement?.dataset.chooseMovie;
    replace(grid, choices.map(movie => {
      const picked = ids.includes(movie.id);
      return `<button type="button" class="picker-card" data-choose-movie="${movie.id}" aria-pressed="${picked}"
          aria-label="${escape(movie.title)}${movie.year ? ', ' + escape(movie.year) : ''}" ${!picked && ids.length >= 5 ? 'aria-disabled="true"' : ''}>
        ${poster(movie)}<strong>${escape(movie.title)}</strong><small>${movie.year || ''}</small>
        <span class="picker-card-state">${picked ? 'Đã chọn' : 'Chọn'}</span>
      </button>`;
    }).join(''));
    if (focused) grid.querySelector(`[data-choose-movie="${focused}"]`)?.focus();
  }

  function paintSelection() {
    replace(selected, ids.map(id => {
      const movie = byId.get(id);
      if (!movie) return '';
      return `<button type="button" data-remove-movie="${id}" aria-label="Bỏ chọn ${escape(movie.title)}">
          ${poster(movie)}<span>${escape(movie.title)}</span>${app.icon('close')}</button>`;
    }).join(''));
    $('#selected-count').textContent = ids.length + ' / 5 phim đã chọn';
    $('#clear-selection').disabled = !ids.length;
    paintChoices();
  }

  async function load(append = false) {
    clearTimeout(timer);
    controller?.abort();
    const request = new AbortController();
    controller = request;
    const query = input.value.trim();
    const fromSaved = !query && source === 'saved';
    const status = $('#picker-status');
    const offset = append ? page + 1 : 1;
    status.textContent = 'Đang tìm phim…';
    more.hidden = true;
    if (!append) { choices = []; paintChoices(); }
    try {
      let items, hasMore;
      if (fromSaved) {
        const result = app.member.scope ? await app.library.get('/list/watchlist?size=12&page=' + offset) : null;
        items = result ? remember(result.items) : [];
        hasMore = Boolean(result && result.page < result.pages);
      } else {
        const params = new URLSearchParams({q: query, page: offset, page_size: 12});
        const result = await app.movieRequest('/api/movies?' + params, request.signal);
        items = remember(result.items);
        hasMore = result.page < result.total_pages;
      }
      if (request.signal.aborted) return;
      page = offset;
      choices = append ? [...choices, ...items] : items;
      paintChoices();
      more.hidden = !hasMore;
      status.textContent = choices.length ? '' : fromSaved ?
        (app.member.scope ? 'Bạn chưa có phim đã lưu.' : 'Đăng nhập để chọn từ tủ phim.') : 'Không tìm thấy phim. Thử tên hoặc năm khác.';
    } catch {
      if (!request.signal.aborted) status.textContent = 'Chưa tải được phim. Thử nhập lại hoặc chọn nguồn khác.';
    }
  }

  function update(next) {
    ids = next;
    onChange(ids);
    paintSelection();
  }

  input.addEventListener('input', () => {
    controller?.abort();
    clearTimeout(timer);
    choices = [];
    paintChoices();
    more.hidden = true;
    $('#picker-status').textContent = 'Đang tìm phim…';
    timer = setTimeout(load, 250);
  });
  $$('[data-picker-tab]').forEach(button => button.addEventListener('click', () => {
    source = button.dataset.pickerTab;
    input.value = '';
    $$('[data-picker-tab]').forEach(item => item.setAttribute('aria-pressed', String(item === button)));
    load();
  }));
  grid.addEventListener('click', event => {
    const choice = event.target.closest('[data-choose-movie]');
    if (!choice) return;
    const id = Number(choice.dataset.chooseMovie);
    if (ids.includes(id)) update(ids.filter(movieId => movieId !== id));
    else if (ids.length < 5) update([...ids, id]);
    else announce('Chỉ có thể chọn tối đa 5 phim.');
  });
  selected.addEventListener('click', event => {
    const button = event.target.closest('[data-remove-movie]');
    if (button) {
      const index = [...selected.children].indexOf(button);
      update(ids.filter(id => id !== Number(button.dataset.removeMovie)));
      (selected.children[Math.min(index, selected.children.length - 1)] || input).focus();
    }
  });
  $('#clear-selection').addEventListener('click', () => { update([]); input.focus(); });
  more.addEventListener('click', () => load(true));

  app.moviePicker = {
    start(next, change) {
      ids = next;
      onChange = change;
      input.value = '';
      paintSelection();
      load();
    },
  };
})(window.MovieMatch);
