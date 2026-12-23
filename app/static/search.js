'use strict';

((app) => {
  const {$, movies, cards} = app;
  const library = $('#library');
  const input = library.querySelector('input[type=search]');
  const filter = library.querySelector('select');
  let mode, reference;
  const normalize = text => text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replaceAll('đ', 'd').trim();

  function render() {
    const query = normalize(input.value);
    const results = movies.filter(movie =>
      (mode !== 'related' || movie.id !== reference.id) &&
      (!filter.value || movie.genres.includes(filter.value)) &&
      normalize(movie.title + ' ' + movie.year).includes(query));
    $('#count').textContent = results.length ? results.length + ' phim · Xếp theo số lượt đánh giá' :
      'Chưa tìm thấy phim. Thử đổi tên, năm hoặc thể loại.';
    cards($('#results'), results);
  }

  function open(nextMode, genre = '') {
    mode = nextMode;
    reference = app.hero?.current();
    $('#list-title').textContent = mode === 'related' ? 'Phim cùng thể loại với ' + reference.title :
      mode === 'search' ? 'Tìm phim' : 'Khám phá phim';
    input.value = '';
    filter.value = mode === 'related' ? reference.lead : genre;
    filter.disabled = mode === 'related';
    render();
    library.showModal();
    library.scrollTop = 0;
    if (mode === 'search') input.focus();
    app.hero?.schedule();
  }

  function init() {
    const genres = [...new Set(movies.flatMap(movie => movie.genres))].sort((a,b)=>a.localeCompare(b,'vi'));
    for (const genre of genres) filter.add(new Option(genre, genre));
    input.addEventListener('input', render);
    filter.addEventListener('change', render);
    library.addEventListener('close', () => app.hero?.schedule());
  }

  app.search = {init, open};
})(window.MovieMatch);
