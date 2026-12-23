'use strict';

((app) => {
  const format = new Intl.ListFormat('vi');
  app.tasteResults = (container, result, limit = 20) => {
    const seeds = new Map(result.inputs.map(movie => [movie.movieId, movie.title]));
    const movies = app.remember(result.items.slice(0, limit));
    app.cards(container, movies);
    movies.forEach((movie, i) => {
      const names = movie.from_movie_ids.map(id => seeds.get(id)).filter(Boolean);
      const reason = (result.source === 'genre_fallback' ? 'Cùng thể loại với ' : 'Vì bạn thích ') + format.format(names) + '.';
      const details = document.createElement('details');
      details.className = 'recommendation-reason';
      const summary = document.createElement('summary');
      summary.textContent = 'Vì sao gợi ý?';
      const message = document.createElement('p');
      message.textContent = reason;
      details.append(summary, message);
      container.children[i].append(details);
      const favorite = document.createElement('button');
      favorite.type = 'button';
      favorite.className = 'text-action';
      favorite.dataset.favorite = movie.id;
      favorite.innerHTML = app.icon('heart') + '<span>Yêu thích</span>';
      container.children[i].append(favorite);
    });
    app.library.refresh(container);
  };
})(window.MovieMatch);
