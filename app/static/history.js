'use strict';

((app) => {
  const {$, member, cards, remember, announce, library} = app;

  async function sync() {
    if (!member.scope || !app.isHome) return;
    const shelf = $('#recent-films');
    try {
      const result = await library.get('/list/history?size=6');
      shelf.hidden = !result.items.length;
      cards($('#recent-rail'), remember(result.items));
    } catch { shelf.hidden = true; }
  }

  function track(id) {
    if (!member.scope) return;
    const viewed = () => {
      if (document.prerendering || document.visibilityState !== 'visible') return;
      document.removeEventListener('visibilitychange', viewed);
      document.removeEventListener('prerenderingchange', viewed);
      library.post('/item/history/' + id, {enabled: true})
        .catch(() => announce('Chưa ghi được lần mở phim này vào lịch sử.'));
    };
    document.addEventListener('visibilitychange', viewed);
    document.addEventListener('prerenderingchange', viewed);
    viewed();
  }

  app.history = {sync, track};
})(window.MovieMatch);
