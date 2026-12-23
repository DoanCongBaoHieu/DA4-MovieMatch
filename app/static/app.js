'use strict';

// Các script defer đăng ký vào một điểm chung để bản HTML mở từ đĩa cũng dùng được.
window.MovieMatch = (() => {
  const $ = selector => document.querySelector(selector);
  const $$ = selector => [...document.querySelectorAll(selector)];
  const online = 'online' in document.body.dataset;
  const isHome = document.body.dataset.page === 'home';
  const payload = JSON.parse($('#catalog').textContent);
  const {featured = [], picks = {}} = payload;
  const images = document.body.dataset.static + '/images/';
  function movieView(movie) {
    if ('movieId' in movie) {
      return {...movie, id: movie.movieId, rating: movie.average_rating, count: movie.rating_count};
    }
    return {...movie, poster: images + 'films/' + movie.id + '.webp'};
  }
  const movies = payload.movies.map(movieView);
  const byId = new Map(movies.map(movie => [movie.id, movie]));
  function remember(movies) {
    return movies.map(movie => {
      const view = movieView(movie);
      byId.set(view.id, view);
      return view;
    });
  }
  async function movieRequest(path, signal) {
    const response = await fetch(path, {signal});
    if (!response.ok) throw new Error('Không tải được dữ liệu phim');
    return response.json();
  }
  async function loadMovies(ids) {
    if (!online) return;
    const missing = ids.filter(id => id > 0 && !byId.has(id));
    for (let start = 0; start < missing.length; start += 48) {
      const query = new URLSearchParams();
      missing.slice(start, start + 48).forEach(id => query.append('id', id));
      remember((await movieRequest('/api/movies?' + query)).items);
    }
  }
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const escape = text => String(text).replaceAll('&', '&amp;').replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;');
  const icon = id => `<svg class="icon" aria-hidden="true"><use href="#${id}"/></svg>`;
  const score = movie => movie.rating === null ? 'Chưa có đánh giá' : movie.rating.toFixed(2).replace('.', ',') + '/5';
  let toastTimer;
  function announce(message) {
    const toast = $('.toast');
    const target = $('#library-confirm[open]') || $('#trailer-dialog[open]') || $('#details[open]') || $('#library[open]') || document.body;
    if (toast.parentElement !== target) target.append(toast);
    clearTimeout(toastTimer);
    toast.textContent = message;
    toastTimer = setTimeout(() => { toast.textContent = ''; }, 2600);
  }
  function readIds(key) {
    try {
      const ids = JSON.parse(localStorage.getItem(key) || '[]');
      return Array.isArray(ids) ? [...new Set(ids.filter(Number.isInteger))] : [];
    } catch { return []; }
  }
  function writeIds(key, ids) {
    try { localStorage.setItem(key, JSON.stringify(ids)); return true; }
    catch { return false; }
  }
  function poster(movie, lazy = true) {
    return `<div class="poster${movie.wide ? ' wide' : ''}" data-tone="${movie.id % 4}" data-poster-movie="${movie.id}">
      ${movie.poster ? `<img src="${escape(movie.poster)}" alt="" ${lazy ? 'loading="lazy"' : ''}>` : ''}
      <span class="poster-fallback" aria-hidden="true"><span>${escape(movie.title)}</span>
        ${movie.year ? `<small>${escape(movie.year)}</small>` : ''}</span>
    </div>`;
  }
  function cards(container, list, variant) {
    window.MovieMatch.artwork?.unwatch(container);
    container.innerHTML = list.map((movie, index) => `
      <article>
        ${online ? `<a class="card" href="/movies/${movie.id}">` : `<button class="card" data-details="${movie.id}">`}
          <div class="card-art">
            ${variant === 'rank' ? `<span class="rank-number" aria-label="Hạng ${index + 1}">${index + 1}</span>` : ''}
            ${poster(movie)}
          </div>
          <strong>${escape(movie.title)}</strong>
          <span>${movie.year ? `${escape(movie.year)} <i>·</i>` : ''} ${movie.rating === null ? '' : icon('star')} ${score(movie)}${variant === 'library-ratings' ? ' MovieLens' : ''}</span>
          ${variant === 'rank' || ['explore', 'recommendations'].includes(variant) && movie.count ? `<span class="rating-count">${movie.count.toLocaleString('vi')} lượt đánh giá</span>` : ''}
          ${variant === 'recommendations' && movie.genres.length ? `<span class="recommendation-genres">${escape(movie.genres.join(' · '))}</span>` : ''}
        ${online ? '</a>' : '</button>'}
        <button class="pin" data-save="${movie.id}">${icon('bookmark')}</button>
        ${variant === 'recent' ? `<button class="remove-recent" data-remove-history="${movie.id}" aria-label="Xóa ${escape(movie.title)} khỏi lịch sử">${icon('close')}</button>` : ''}
        ${variant === 'recommendations' && Number.isFinite(movie.similarity) ? `
          <details class="recommendation-reason">
            <summary aria-label="Vì sao gợi ý ${escape(movie.title)}?">Vì sao gợi ý?</summary>
            <p>Có ${movie.common_raters.toLocaleString('vi')} người đã chấm cả hai phim trên MovieLens.</p>
            <p>Điểm tương đồng: <strong>${movie.similarity.toFixed(6).replace('.', ',')}</strong></p>
          </details>` : ''}
      </article>`).join('');
    window.MovieMatch.favorites.refresh(container);
    window.MovieMatch.artwork?.watch(container);
  }
  return {$, $$, movies, featured, picks, byId, online, isHome, reducedMotion, escape, icon, score, announce,
    readIds, writeIds, poster, cards, remember, movieRequest, loadMovies};
})();
