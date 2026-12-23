'use strict';

((app) => {
  const results = app.$('#explore-results');
  if (results) app.cards(results, app.movies, 'explore');
})(window.MovieMatch);
