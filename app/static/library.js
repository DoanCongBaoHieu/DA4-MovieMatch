'use strict';

((app) => {
  const {$, $$, member, announce} = app;
  const snapshot = new Map(), inFlight = new Set(), changed = new Map();
  let timer, version = 0;

  async function request(path, body) {
    const options = {cache: 'no-store', signal: AbortSignal.timeout(12000)};
    if (body !== undefined) Object.assign(options, {method: 'POST', body: JSON.stringify(body), headers: {
      'Content-Type': 'application/json', 'X-CSRF': $('meta[name="library-csrf"]').content,
    }});
    let response;
    try { response = await fetch('/api/library' + path, options); }
    catch { throw Error('Không kết nối được thư viện. Hãy thử lại.'); }
    if (!response.ok) throw Error(response.status === 401 ? 'Phiên đã hết hạn. Hãy đăng nhập lại.' :
      'Chưa thể cập nhật thư viện. Vui lòng thử lại.');
    return response.json();
  }

  function paint(container = document) {
    for (const button of container.querySelectorAll('[data-save],[data-favorite]')) {
      const kind = button.dataset.save ? 'watchlist' : 'favorites';
      const id = Number(button.dataset.save || button.dataset.favorite);
      const on = Boolean(snapshot.get(id)?.[kind]);
      const label = kind === 'watchlist' ? (on ? 'Đã lưu' : 'Lưu phim') : (on ? 'Đã yêu thích' : 'Yêu thích');
      button.setAttribute('aria-pressed', String(on));
      button.setAttribute('aria-label', label + ' ' + (app.byId.get(id)?.title || ''));
      button.title = label;
      const span = button.querySelector('span');
      if (span) span.textContent = label;
    }
    for (const area of container.querySelectorAll('[data-personal-rating]')) {
      const rating = snapshot.get(Number(area.dataset.personalRating))?.ratings;
      const checked = area.querySelector('input:checked');
      if (checked && !rating) checked.checked = false;
      if (rating) {
        const input = area.querySelector(`[value="${rating}"]`);
        if (input) input.checked = true;
      }
      area.querySelector('output').textContent = rating ? rating.toLocaleString('vi') + '/5' : 'Chưa đánh giá';
      area.querySelector('[data-remove-rating]').hidden = !rating;
    }
  }

  async function fetchVisible() {
    const ids = [...new Set($$('[data-save],[data-favorite],[data-personal-rating]').filter(el=>el.getClientRects().length)
      .map(el=>Number(el.dataset.save || el.dataset.favorite || el.dataset.personalRating)))]
      .filter(id=>id && !snapshot.has(id) && !inFlight.has(id)).slice(0,500);
    if (!ids.length) return;
    ids.forEach(id => inFlight.add(id));
    const start = version;
    try {
      const data = await request('/states?ids=' + ids.join(','));
      ids.forEach(id => { if ((changed.get(id) || 0) <= start) snapshot.set(id, data[id] || {}); });
      paint();
    } catch { /* Không đoán trạng thái đã lưu khi mạng lỗi. */ }
    finally { ids.forEach(id => inFlight.delete(id)); }
  }
  function refresh(container = document, reset = false) {
    if (reset) snapshot.clear();
    paint(container);
    if (!member.scope) return;
    clearTimeout(timer);
    timer = setTimeout(fetchVisible, 45);
  }

  const saving = new Set();
  async function flip(kind, id, control) {
    if (!member.scope) { member.invite(); return; }
    if (!snapshot.has(id)) {
      control.disabled = true;
      try {
        const values = await request('/states?ids=' + id);
        if (!snapshot.has(id)) snapshot.set(id, values[id] || {});
      } catch (error) { announce(error.message); return; }
      finally { control.disabled = false; }
    }
    await change(kind, id, !snapshot.get(id)[kind], control);
  }

  async function change(kind, id, enabled, control, rating) {
    if (!member.scope) { member.invite(); return false; }
    const key = kind + ':' + id;
    if (saving.has(key)) return false;
    saving.add(key);
    if (control) control.disabled = true;
    try {
      await request('/item/' + kind + '/' + id, {enabled, rating});
      changed.set(id, ++version);
      const current = snapshot.get(id) || {};
      current[kind] = enabled ? rating ?? true : null;
      snapshot.set(id, current);
      paint();
      document.dispatchEvent(new CustomEvent('library-change', {detail: {kind, id}}));
      announce('Đã cập nhật thư viện.');
      return true;
    } catch (error) {
      paint();
      announce(error.message);
      return false;
    } finally {
      saving.delete(key);
      if (control) control.disabled = false;
    }
  }

  if (member.scope) {
    document.addEventListener('click', event => {
      const button = event.target.closest('[data-favorite],[data-remove-rating]');
      if (!button) return;
      if (button.dataset.favorite) flip('favorites', Number(button.dataset.favorite), button);
      else change('ratings', Number(button.closest('[data-personal-rating]').dataset.personalRating), false, button);
    });
    document.addEventListener('change', event => {
      const area = event.target.closest('[data-personal-rating]');
      if (area && event.target.matches('input[type="radio"]')) {
        change('ratings', Number(area.dataset.personalRating), true, event.target, Number(event.target.value));
      }
    });
  }
  app.library = {get: request, post: request, refresh, change, flip};
})(window.MovieMatch);
