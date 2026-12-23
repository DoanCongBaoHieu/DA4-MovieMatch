'use strict';

((app) => {
  function refresh(container = document) { app.library.refresh(container); }
  function toggle(id, button) {
    if (!app.member.scope) { app.member.invite(); return; }
    app.library.flip('watchlist', id, button);
  }
  app.favorites = {refresh, toggle, sync: () => app.library.refresh(document, true)};
})(window.MovieMatch);
