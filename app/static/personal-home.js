'use strict';

((app) => {
  const {$, member, library} = app;
  if (!member.scope) return;
  let version = 0;
  async function load() {
    const serial = ++version;
    const region = $('#personal-shelf');
    region.classList.add('taste-loading');
    try {
      const result = await library.get('/preferences');
      if (serial !== version) return;
      $('#personal-invite').hidden = Boolean(result.items.length);
      $('#personal-home-results').hidden = !result.items.length;
      if (result.items.length) {
        $('#personal-home-source').textContent = result.source === 'genre_fallback' ?
          'Phim cùng thể loại với những phim bạn đã chọn.' : result.mode === 'manual' ?
          'Dựa trên các phim bạn tự chọn.' : 'Dựa trên những phim bạn yêu thích hoặc đánh giá cao.';
        app.tasteResults($('#personal-home-grid'), result, 6);
      }
    } catch { /* Lời mời chỉnh gu vẫn hoạt động khi nguồn gợi ý lỗi. */ }
    finally { if(serial===version)region.classList.remove('taste-loading'); }
  }
  document.addEventListener('library-change',event=>{if(['favorites','ratings'].includes(event.detail.kind))load();});
  window.addEventListener('pageshow',event=>{if(event.persisted)load();});
  load();
})(window.MovieMatch);
