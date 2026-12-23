'use strict';

((app) => {
  const {$, announce, cards, byId, icon} = app;
  const main = $('.movie-detail');
  const id = Number(main.dataset.movie);
  const movie = byId.get(id);
  const prepareTrailer = app.trailerControl($('#trailer-open'), $('#trailer-dialog'), true);
  const overview = $('#movie-overview');
  const toggle = $('#overview-toggle');
  app.history.track(id);

  const nearby = $('#movie-related-grid');
  if (nearby) cards(nearby, app.movies.filter(item => item.id !== id));

  function write(selector, value) {
    if (!value) return;
    const element = $(selector);
    element.textContent = value;
    element.hidden = false;
  }

  function castList(cast) {
    if (!cast.length) return;
    const rail = $('.cast-rail');
    for (const person of cast.slice(0, 10)) {
      const item = document.createElement('li');
      item.innerHTML = `<div class="cast-photo">${icon('solo')}</div><strong></strong><span></span>`;
      item.querySelector('strong').textContent = person.name;
      item.querySelector('span').textContent = person.character;
      const photo = item.querySelector('.cast-photo');
      if (person.image) {
        const image = document.createElement('img');
        image.loading = 'lazy';
        image.decoding = 'async';
        image.alt = '';
        image.src = person.image;
        photo.append(image);
      }
      rail.append(item);
    }
    $('#movie-cast').hidden = false;
  }

  toggle.addEventListener('click', () => {
    const expanded = toggle.getAttribute('aria-expanded') === 'true';
    toggle.setAttribute('aria-expanded', String(!expanded));
    toggle.textContent = expanded ? 'Xem thêm' : 'Thu gọn';
    overview.classList.toggle('is-clamped', expanded);
  });
  $('#movie-share').addEventListener('click', async () => {
    const url = new URL('/movies/' + id, location.origin).href;
    try {
      if (navigator.share) {
        await navigator.share({title: $('#movie-title').textContent, url});
        return;
      }
      await navigator.clipboard.writeText(url);
      announce('Đã sao chép đường dẫn phim');
    } catch (error) {
      if (error.name === 'AbortError') return;
      const field = $('#movie-share-url');
      field.value = url;
      field.hidden = false;
      field.focus();
      field.select();
    }
  });
  if (document.referrer) {
    const previous = new URL(document.referrer);
    if (previous.origin === location.origin && (previous.pathname === '/explore' || previous.pathname === '/')) {
      const back = $('.movie-back');
      back.href = previous.href;
      back.textContent = previous.pathname === '/' ? '‹ Quay lại Trang chủ' : '‹ Quay lại Khám phá';
      back.addEventListener('click', event => {
        if (history.length > 1 && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
          event.preventDefault();
          history.back();
        }
      });
    }
  }

  app.artwork.get(id).then(data => {
    if (!data) return;
    const title = data.title || movie.title;
    write('#movie-title', title);
    document.title = 'MovieMatch · ' + title;
    const original = data.original_title || movie.title;
    if (original !== title) write('#movie-original', original);
    if (!movie.year && data.release_date) write('#movie-year', data.release_date.slice(0, 4));
    if (data.runtime > 0) {
      const hours = Math.floor(data.runtime / 60);
      const minutes = data.runtime % 60;
      write('#movie-runtime', [hours && hours + ' giờ', minutes && minutes + ' phút'].filter(Boolean).join(' '));
    }
    write('#movie-countries', data.countries.join(', '));
    app.artwork.setImage($('.movie-poster'), data.poster);
    app.artwork.setImage($('.movie-backdrop'), data.backdrop);
    if (data.overview) {
      overview.textContent = data.overview;
      if (data.overview.length > 430) {
        overview.classList.add('is-clamped');
        toggle.hidden = false;
      }
    }
    for (const [target, values] of [['#director-credit', data.directors], ['#production-credit', data.production]]) {
      if (!values.length) continue;
      write(target + ' dd', values.join(', '));
      $(target).hidden = false;
      $('.movie-credits').hidden = false;
    }
    castList(data.cast);
    prepareTrailer(data.trailer);
  });
})(window.MovieMatch);
