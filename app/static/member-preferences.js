'use strict';

((app) => {
  const {$, library, moviePicker} = app;
  let current, mode, draft = [], revision = 0, loading = false;
  const status = $('#taste-status'), save = $('#taste-save'), retry = $('#taste-retry');
  const controls = [...document.querySelectorAll('[data-taste-mode]')];

  function editor(value) {
    mode = value;
    controls.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.tasteMode === mode)));
    $('#taste-description').textContent = mode === 'auto' ?
      'Dựa trên phim bạn đánh giá từ 4 sao và phim yêu thích chưa được đánh giá.' : 'Giữ riêng từ 1 đến 5 phim bạn tự chọn.';
    $('#taste-inputs').hidden = mode === 'manual';
    $('#taste-editor').hidden = mode !== 'manual';
    if (mode === 'manual') {
      moviePicker.start(draft, ids => {
        draft = ids;
        save.disabled = !ids.length;
      });
      save.disabled = !draft.length;
      save.textContent = current?.mode === 'manual' ? 'Lưu thay đổi' : 'Lưu gu tự chọn';
    }
  }

  function render(result) {
    current = result;
    app.remember([...result.inputs, ...result.manual]);
    draft = result.manual.map(movie => movie.movieId);
    editor(result.mode);
    app.cards($('#taste-inputs'), app.remember(result.inputs));
    result.inputs.forEach((movie, i) => {
      const p = document.createElement('p');
      p.className = 'preference-note';
      p.textContent = movie.reason;
      $('#taste-inputs').children[i].append(p);
    });
    $('#taste-genres').replaceChildren(...result.genres.map(genre => {
      const tag = document.createElement('li'); tag.textContent = genre; return tag;
    }));
    app.tasteResults($('#taste-results'), result);
    $('#taste-empty').hidden = Boolean(result.items.length);
    $('#taste-results-title').textContent = result.source === 'genre_fallback' ? 'Phim cùng thể loại' : 'Dành riêng cho bạn';
    $('#taste-source').textContent = result.source === 'genre_fallback' ?
      'Chưa có gợi ý mô hình từ các phim này. Danh sách dựa trên thể loại.' :
      result.missing_movie_ids.length ? 'Một số phim đầu vào thiếu dữ liệu; danh sách dựa trên các phim còn lại.' : '';
  }
  async function load() {
    const version = ++revision;
    status.textContent = 'Đang tải gu phim…';
    retry.hidden = true;
    controls.forEach(button=>button.disabled=true);
    try {
      const result = await library.get('/preferences');
      if (version !== revision) return;
      render(result); status.textContent = '';
    } catch(error) { status.textContent = error.message; retry.hidden = false; }
    finally { if(version===revision)controls.forEach(button=>button.disabled=false); }
  }
  async function persist(value, ids) {
    if (loading) return;
    loading = true;
    save.disabled = true;
    controls.forEach(button=>button.disabled=true);
    status.textContent = 'Đang lưu gu phim…';
    try {
      await library.post('/preferences', {mode:value, ids});
      await load();
      status.textContent = 'Đã lưu gu phim.';
    } catch(error) {status.textContent=error.message;retry.hidden=false;}
    finally {loading=false;save.disabled=!draft.length;controls.forEach(button=>button.disabled=false);}
  }
  controls.forEach(button=>button.addEventListener('click',()=>{
    if(!current)return;
    if(button.dataset.tasteMode==='auto') persist('auto',[]);
    else editor('manual');
  }));
  save.addEventListener('click',()=>persist('manual',draft));
  $('#taste-cancel').addEventListener('click',()=>{draft=current.manual.map(movie=>movie.movieId);editor(current.mode);});
  $('#preference-next').hidden=true;
  $('#taste-retry').addEventListener('click',load);
  document.addEventListener('library-change',event=>{
    if(['favorites','ratings'].includes(event.detail.kind)){
      if(mode === 'manual' && current?.mode !== 'manual') return;
      load();
    }
  });
  window.addEventListener('pageshow',event=>{if(event.persisted)load();});
  load();
})(window.MovieMatch);
