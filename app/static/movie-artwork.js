'use strict';

((app) => {
  const enabled = 'tmdb' in document.body.dataset;
  const requests = new Map();
  const queue = [];
  const pendingImages = new WeakMap();
  let running = 0;

  function drain() {
    while (running < 4 && queue.length) {
      const job = queue.shift();
      running++;
      job().finally(() => { running--; drain(); });
    }
  }

  function get(id) {
    if (!enabled || app.byId.get(id)?.tmdbId === null) return Promise.resolve(null);
    if (!requests.has(id)) {
      const entry = {settled: false};
      entry.task = new Promise(resolve => {
        queue.push(async () => {
          let result;
          try {
            for (let attempt = 0; attempt < 4; attempt++) {
              result = await app.movieRequest('/api/movies/' + id + '/metadata', AbortSignal.timeout(6500));
              if (result.status !== 'busy' || attempt === 3) break;
              await new Promise(done => setTimeout(done, 300 * (attempt + 1)));
            }
          } catch { /* Dữ liệu cục bộ vẫn hiển thị. */ }
          entry.settled = true;
          if (!result?.metadata) requests.delete(id);
          if (requests.size > 96) {
            const oldest = [...requests].find(([, value]) => value.settled);
            if (oldest) requests.delete(oldest[0]);
          }
          resolve(result?.metadata || null);
        });
      });
      requests.set(id, entry);
      drain();
    }
    return requests.get(id).task;
  }

  function setImage(container, url) {
    if (!container || !url || !/^https:\/\/image\.tmdb\.org\/t\/p\/w\d+\/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp)$/.test(url)) return;
    if (container.classList.contains('poster')) {
      const pixels = container.getBoundingClientRect().width * devicePixelRatio;
      const width = [92, 154, 185, 342, 500, 780].find(size => size >= pixels) || 780;
      if (pixels > 0) url = url.replace(/\/w\d+\//, '/w' + width + '/');
    }
    if (container.querySelector('img')?.src === url || pendingImages.get(container) === url) return;
    pendingImages.set(container, url);
    const image = new Image();
    image.alt = '';
    image.decoding = 'async';
    image.referrerPolicy = 'no-referrer';
    image.addEventListener('load', () => {
      if (pendingImages.get(container) !== url) return;
      pendingImages.delete(container);
      if (!container.isConnected) return;
      image.dataset.loaded = '';
      container.querySelector('img')?.remove();
      container.classList.remove('wide');
      container.prepend(image);
    }, {once: true});
    image.addEventListener('error', () => {
      if (pendingImages.get(container) === url) pendingImages.delete(container);
    }, {once: true});
    // Chỉ thay ảnh dự phòng khi ảnh CDN đã tải được.
    image.src = url;
  }

  const observer = enabled && new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const poster = entry.target;
      observer.unobserve(poster);
      if (!poster.isConnected) continue;
      get(Number(poster.dataset.posterMovie)).then(metadata => setImage(poster, metadata?.poster));
    }
  }, {rootMargin: '80px'});

  function watch(container) {
    if (observer) container.querySelectorAll('[data-poster-movie]').forEach(poster => observer.observe(poster));
  }
  function unwatch(container) {
    if (observer) container.querySelectorAll('[data-poster-movie]').forEach(poster => observer.unobserve(poster));
  }

  app.artwork = {get, setImage, watch, unwatch};
  watch(document);
})(window.MovieMatch);
