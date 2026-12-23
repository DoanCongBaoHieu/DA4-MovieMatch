'use strict';

((app) => {
  const scope = document.body.dataset.member || null;
  const storageKey = feature => scope ? 'moviematch.member.' + scope + '.' + feature + '.v1' : null;
  function invite() {
    const dialog = app.$('#member-invite');
    if (!dialog) {
      app.announce('Mở phiên bản web và đăng nhập để lưu phim.');
      return;
    }
    const next = location.pathname + location.search + location.hash;
    dialog.querySelector('[data-invite-login]').href = '/login?' + new URLSearchParams({next});
    if (!dialog.open) dialog.showModal();
  }
  app.member = {
    scope,
    storageKey,
    read: feature => scope ? app.readIds(storageKey(feature)) : [],
    write: (feature, ids) => Boolean(scope && app.writeIds(storageKey(feature), ids)),
    invite,
  };
  if (!app.online) return;

  let checking;
  let channel;
  function checkSession() {
    if (!checking) {
      checking = fetch('/api/auth/session', {cache: 'no-store', signal: AbortSignal.timeout(4500)})
        .then(async response => {
          if (!response.ok) throw new Error('Phiên chưa sẵn sàng');
          const current = await response.json();
          if (current.scope !== scope) {
            document.documentElement.classList.add('checking-member');
            location.reload();
            return;
          }
          document.documentElement.classList.remove('checking-member');
        })
        .catch(() => {
          if (document.documentElement.classList.contains('checking-member')) location.reload();
        })
        .finally(() => { checking = null; });
    }
    return checking;
  }
  window.addEventListener('pagehide', () => {
    if (scope) document.documentElement.classList.add('checking-member');
  });
  window.addEventListener('pageshow', event => {
    if (event.persisted) checkSession();
  });
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && scope) checkSession();
  });
  if ('BroadcastChannel' in window) {
    channel = new BroadcastChannel('moviematch.auth.v1');
    channel.addEventListener('message', checkSession);
    // Chỉ báo thay đổi, không truyền thông tin tài khoản hay cookie giữa tab.
    if (document.referrer && new URL(document.referrer).origin === location.origin &&
        ['/login', '/register', '/logout'].includes(new URL(document.referrer).pathname)) channel.postMessage('changed');
  }
})(window.MovieMatch);
