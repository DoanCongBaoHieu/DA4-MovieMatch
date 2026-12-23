'use strict';

((app) => {
  function init(context, showDetails) {
    const buttons = app.$$('[data-pick-for-me]');
    const recent = new Map();
    let pending = false;
    async function pick() {
      if (pending) return;
      const key = context();
      const history = recent.get(key) || [];
      const details = app.$('#details');
      const alreadyOpen = details.open;
      const status = app.$(alreadyOpen ? '#pick-retry-status' : '#pick-status');
      pending = true;
      buttons.forEach(button => button.setAttribute('aria-disabled', 'true'));
      status.textContent = 'Đang chọn phim…';
      try {
        let id;
        if (app.online) {
          const query = new URLSearchParams({context: key});
          history.forEach(movieId => query.append('recent', movieId));
          const movie = await app.movieRequest('/api/discovery/pick?' + query);
          id = app.remember([movie])[0].id;
        } else {
          const pool = app.picks[key];
          const fresh = pool.filter(movieId => !history.includes(movieId));
          id = fresh.length ? fresh[Math.floor(Math.random() * fresh.length)] : history.find(movieId => pool.includes(movieId));
        }
        if (!id) throw new Error('Empty pool');
        recent.set(key, [...history.filter(movieId => movieId !== id), id].slice(-20));
        status.textContent = '';
        if (context() === key && (!alreadyOpen || details.open)) showDetails(id, true);
      } catch {
        status.textContent = 'Chưa chọn được phim. Hãy thử lại.';
      } finally {
        pending = false;
        buttons.forEach(button => button.removeAttribute('aria-disabled'));
      }
    }
    buttons.forEach(button => button.addEventListener('click', pick));
  }
  app.discovery = {init};
})(window.MovieMatch);
