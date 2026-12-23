'use strict';

((app) => {
  const {$, member, library, cards, remember, escape, announce} = app;
  if (!member.scope) return;
  const counts = $('#library-counts');
  async function loadCounts() {
    if (!counts) return;
    try {
      const result = await library.get('/stats');
      counts.querySelectorAll('[data-library-count]').forEach(el => {
        el.textContent = Number(result[el.dataset.libraryCount]).toLocaleString('vi');
      });
      counts.hidden = false;
    } catch { counts.hidden = true; }
  }
  loadCounts();
  document.addEventListener('library-change', loadCounts);
  window.addEventListener('pageshow', e => { if (e.persisted) loadCounts(); });

  const section = $('#account-library');
  if (!section) return;
  const kind = section.dataset.kind;
  const form = $('#library-search');
  const grid = $('#library-grid');
  const status = $('#library-list-status');
  const retry = $('#library-retry');
  const dialog = $('#library-confirm');
  const confirm = $('#library-confirm-apply');
  const nav = $('#library-pager');
  let page = 1, serial = 0;
  let action;
  const date = new Intl.DateTimeFormat('vi-VN', {dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Ho_Chi_Minh'});
  function extra(movie) {
    const row = document.createElement('div');
    row.className = 'library-card-tools';
    row.innerHTML = `<time datetime="${escape(movie.library_time)}">${date.format(new Date(movie.library_time))}</time>`;
    if (kind === 'ratings') {
      const available = Array.from({length: 10}, (_, i) => (i + 1) / 2);
      row.insertAdjacentHTML('beforeend', `<label>Điểm cá nhân
        <select data-library-rating="${movie.id}" aria-label="Điểm cá nhân của ${escape(movie.title)}">
        ${available.map(value => `<option value="${value}" ${value === movie.personal_rating ? 'selected' : ''}>${value.toLocaleString('vi')}/5</option>`).join('')}
        </select></label>`);
    }
    const label = {favorites:'Bỏ yêu thích', watchlist:'Bỏ lưu', history:'Xóa khỏi lịch sử', ratings:'Xóa đánh giá'}[kind];
    row.insertAdjacentHTML('beforeend', `<button class="text-action" type="button" data-library-remove="${movie.id}"
        aria-label="${label} — ${escape(movie.title)}">${label}</button>`);
    return row;
  }
  async function load() {
    const current = ++serial;
    const query = form.elements.q.value.trim();
    status.textContent = 'Đang tải danh sách…';
    section.setAttribute('aria-busy', 'true');
    retry.hidden = nav.hidden = $('#library-empty').hidden = true;
    grid.hidden = true;
    const params = new URLSearchParams({q: query, page, sort: form.elements.sort?.value || 'recent'});
    try {
      const result = await library.get('/list/' + kind + '?' + params);
      if (current !== serial) return;
      page = result.page;
      const films = remember(result.items);
      cards(grid, films, kind === 'ratings' ? 'library-ratings' : undefined);
      films.forEach((movie, i) => grid.children[i].append(extra(movie)));
      grid.hidden = !films.length;
      library.refresh(grid);
      status.textContent = result.total.toLocaleString('vi') + ' phim';
      $('#library-empty').hidden = Boolean(films.length);
      $('#library-empty-title').textContent = query ? 'Không tìm thấy phim phù hợp' : 'Danh sách chưa có phim';
      nav.hidden = result.pages <= 1;
      nav.querySelector('span').textContent = 'Trang ' + page + ' / ' + result.pages;
      $('#library-prev').disabled = page <= 1;
      $('#library-next').disabled = page >= result.pages;
      const clear = $('#clear-library-history');
      if (clear && !query) clear.hidden = !result.total;
    } catch {
      if (current !== serial) return;
      status.textContent = 'Chưa tải được danh sách. Hãy thử lại.';
      retry.hidden = false;
    } finally {
      if (current === serial) section.setAttribute('aria-busy', 'false');
    }
  }
  form.addEventListener('submit', event => { event.preventDefault(); page = 1; load(); });
  form.elements.sort?.addEventListener('change', () => { page = 1; load(); });
  retry.addEventListener('click', load);
  $('#library-next').addEventListener('click', () => { page++; load(); $('#library-heading').focus(); });
  $('#library-prev').addEventListener('click', () => { page--; load(); $('#library-heading').focus(); });
  grid.addEventListener('click', event => {
    const button = event.target.closest('[data-library-remove]');
    if (button) library.change(kind, Number(button.dataset.libraryRemove), false, button);
  });
  grid.addEventListener('change', async event => {
    const select = event.target.closest('[data-library-rating]');
    if (select && !await library.change('ratings', Number(select.dataset.libraryRating), true, select, Number(select.value))) load();
  });
  document.addEventListener('library-change', event => { if (event.detail.kind === kind) load(); });
  window.addEventListener('pageshow', event => { if (event.persisted) load(); });

  function ask(title, message, apply) {
    $('#library-confirm-title').textContent = title;
    dialog.querySelector('p').textContent = message;
    action = apply;
    dialog.showModal();
  }
  confirm.addEventListener('click', async () => {
    confirm.disabled = true;
    try { await action(); dialog.close(); }
    catch (error) { announce(error.message); }
    finally { confirm.disabled = false; }
  });
  $('#clear-library-history')?.addEventListener('click', () => ask('Xóa toàn bộ lịch sử?',
    'Chỉ xóa các lần mở chi tiết phim. Tủ phim, yêu thích và đánh giá không đổi.', async () => {
      await library.post('/history/clear', {confirm:true});
      page = 1;
      load();
      $('#library-heading').focus();
    }));
  const importButton = $('#import-library');
  if (importButton) {
    const ids = member.read('saved').filter(id => Number.isInteger(id) && id > 0 && id < 2**31);
    if (ids.length && ids.length <= 500) library.get('/stats').then(stats => {
      importButton.hidden = stats.imported;
    }).catch(() => {});
    importButton.addEventListener('click', () => ask('Nhập tủ phim cũ?',
      'Chỉ nhập phim đã lưu của tài khoản này trên trình duyệt này. Không nhập lịch sử và không xóa dữ liệu cũ.', async () => {
        await library.post('/import-watchlist', {scope:member.scope, ids, confirm:true});
        importButton.hidden = true;
        load();
        announce('Đã nhập tủ phim cũ.');
      }));
  }
  load();
})(window.MovieMatch);
