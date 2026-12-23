'use strict';

((app) => {
  app.trailerControl = (button, dialog, autoplay = false) => {
    const link = dialog.querySelector('a');
    const player = dialog.querySelector('.trailer-player');
    let key = '';
    button.addEventListener('click', () => {
      if (!key) return;
      const frame = document.createElement('iframe');
      frame.title = 'Trailer phim trên YouTube';
      frame.src = 'https://www.youtube-nocookie.com/embed/' + key + (autoplay ? '?autoplay=1' : '');
      frame.referrerPolicy = 'strict-origin-when-cross-origin';
      frame.allow = (autoplay ? 'autoplay; ' : '') + 'encrypted-media; picture-in-picture; fullscreen';
      player.replaceChildren(frame);
      dialog.showModal();
    });
    dialog.addEventListener('close', () => player.replaceChildren());
    return value => {
      key = /^[A-Za-z0-9_-]{11}$/.test(value || '') ? value : '';
      button.hidden = !key;
      if (key) link.href = 'https://www.youtube.com/watch?v=' + key;
      else link.removeAttribute('href');
    };
  };
})(window.MovieMatch);
