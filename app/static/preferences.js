'use strict';

((app) => {
  const {$, $$, escape, byId, remember, cards, announce, icon, preferenceStore: store, moviePicker} = app;
  const setup = $('#group-setup');
  const edit = $('#preference-edit');
  const results = $('#preference-results');
  const grid = $('#preference-grid');
  const next = $('#preference-next');
  const status = $('#preference-status');
  const params = new URLSearchParams(location.search);
  let personal = store.personal();
  let group = store.group();
  let mode = params.get('mode') === 'group' ? 'group' : 'personal';
  let request, result;

  const emptyMember = () => ({name: '', ids: [], done: false});
  const memberName = index => store.memberName(group.members[index], index);
  const activeIds = () => mode === 'personal' ? personal : group.members[group.active].ids;
  const titleList = ids => ids.map(id => byId.get(id)?.title).filter(Boolean);
  const listFormat = new Intl.ListFormat('vi');

  function persist() { store.saveGroup(group); }
  function updateNext() {
    next.disabled = !activeIds().length;
    next.textContent = mode === 'personal' ? 'Tìm phim hợp gu' :
      group.members.every((member, index) => index === group.active || member.done) ?
        'Xem kết quả chung' : 'Xong, chọn người tiếp theo';
  }

  function paintRoster() {
    $('#group-roster').innerHTML = group.members.map((member, index) => `
      <div class="group-member">
        <span class="preference-avatar">${icon('solo')}</span>
        <label for="member-name-${index}">Người xem ${index + 1}
          <input id="member-name-${index}" data-member-name="${index}" maxlength="40"
                 placeholder="Tên hiển thị (không bắt buộc)" value="${escape(member.name)}">
        </label>
        <span class="preference-note">${member.done ? 'Đã chọn xong' : member.ids.length ? member.ids.length + ' phim' : 'Chưa chọn'}</span>
        <button type="button" class="text-action" data-member-remove="${index}" ${group.members.length === 2 ? 'disabled' : ''}
                aria-label="Xóa người xem ${index + 1}">${icon('close')}</button>
      </div>`).join('');
    $('#group-add').disabled = group.members.length >= 5;
  }

  function paintSteps() {
    $('#member-progress').textContent = 'Bước 2 / 3 · Người ' + (group.active + 1) + ' / ' + group.members.length;
    $('#member-steps').innerHTML = group.members.map((member, index) =>
      `<button type="button" class="more" data-member-step="${index}" aria-current="${index === group.active ? 'step' : 'false'}">
        ${escape(memberName(index))}${member.done ? ' · Đã xong' : ''}</button>`).join('');
  }

  function showEditor() {
    request?.abort();
    status.textContent = '';
    results.hidden = true;
    const isGroup = mode === 'group';
    setup.hidden = !isGroup || group.stage !== 'setup';
    edit.hidden = !setup.hidden;
    if (!setup.hidden) { paintRoster(); return; }
    $('#member-progress').hidden = !isGroup;
    $('#member-steps').hidden = !isGroup;
    $('#preference-back').hidden = !isGroup;
    $('#picker-heading').textContent = isGroup ? 'Phim yêu thích của ' + memberName(group.active) : 'Phim bạn thích';
    if (isGroup) paintSteps();
    updateNext();
    moviePicker.start(activeIds(), ids => {
      request?.abort();
      status.textContent = '';
      if (mode === 'personal') {
        personal = ids;
        store.savePersonal(ids);
      } else {
        const member = group.members[group.active];
        member.ids = ids;
        member.done = false;
        group.vote = null;
        persist();
        paintSteps();
      }
      updateNext();
    });
  }

  function changeMode(value) {
    mode = value;
    const url = new URL(location.href);
    if (mode === 'group') url.searchParams.set('mode', 'group');
    else url.searchParams.delete('mode');
    url.searchParams.delete('show');
    url.hash = '';
    history.replaceState(null, '', url);
    $$('[data-mode]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.mode === mode)));
    if (mode === 'group' && group.stage === 'results' && group.members.every(member => member.done)) submit();
    else {
      if (mode === 'group' && group.stage === 'results') group.stage = 'select';
      showEditor();
    }
  }

  function missingNote(payload) {
    if (mode === 'personal') {
      const missing = titleList(payload.missing_movie_ids);
      return missing.length ? ' Chưa có gợi ý mô hình cho ' + listFormat.format(missing) + '.' : '';
    }
    const missing = payload.members.flatMap((member, index) => {
      const names = titleList(member.missing_movie_ids);
      return names.length ? [memberName(index) + ' (' + listFormat.format(names) + ')'] : [];
    });
    return missing.length ? ' Thiếu dữ liệu mô hình: ' + listFormat.format(missing) + '.' : '';
  }

  function explain(list, nominees) {
    [...grid.children].forEach((card, index) => {
      const movie = list[index];
      const note = document.createElement('p');
      note.className = 'preference-reason';
      if (nominees) {
        note.textContent = 'Đề cử của ' + listFormat.format(movie.member_indexes.map(memberName)) +
          (movie.source === 'genre_fallback' ? ' · Cùng thể loại' : ' · Từ phim yêu thích');
      } else if (mode === 'personal') {
        const names = titleList(movie.from_movie_ids);
        note.textContent = (result.source === 'genre_fallback' ? 'Cùng thể loại với ' : 'Vì bạn thích ') +
          listFormat.format(names) + '.';
      } else {
        const details = document.createElement('details');
        details.className = 'recommendation-reason';
        const summary = document.createElement('summary');
        summary.textContent = 'Vì sao phù hợp với cả nhóm?';
        details.append(summary);
        movie.contributions.forEach((ids, member) => {
          const reason = document.createElement('p');
          reason.textContent = memberName(member) + ': ' + listFormat.format(titleList(ids));
          details.append(reason);
        });
        card.append(details);
        return;
      }
      card.append(note);
    });
  }

  function showResults(showAll = false) {
    const isGroup = mode === 'group';
    const nominees = isGroup && !result.items.length;
    const source = nominees ? result.nominees : result.items;
    const films = remember(isGroup && !nominees && !showAll ? source.slice(0, 3) : source);
    $('#result-progress').hidden = !isGroup;
    $('#preference-results-heading').textContent = isGroup ?
      (nominees ? 'Đề cử để bình chọn' : 'Phim hợp gu cả nhóm') :
      result.source === 'genre_fallback' ? 'Phim cùng thể loại' : 'Phim hợp gu bạn';
    let message = '';
    if (nominees) message = 'Chưa tìm thấy bộ phim chung cho cả nhóm. Hãy thử bình chọn từ những gợi ý của từng người.';
    else if (isGroup) message = group.members.length === 2 ?
      'Được gợi ý từ sở thích của cả hai bạn.' : 'Được gợi ý từ sở thích của cả nhóm.';
    else if (result.source === 'genre_fallback') message = 'Danh sách dự phòng theo thể loại MovieLens.';
    else if (!films.length) message = 'Chưa tìm thấy phim phù hợp. Thử thay đổi lựa chọn.';
    if (nominees && !films.length) message += ' Chưa có đề cử; hãy chỉnh lựa chọn của nhóm.';
    $('#result-message').textContent = message + missingNote(result);
    cards(grid, films);
    explain(films, nominees);
    $('#more-preferences').hidden = showAll || source.length <= films.length;
    $('#group-voting').hidden = !nominees;
    if (nominees) app.groupVoting.start(group, films, vote => { group.vote = vote; persist(); }, () => {
      group.vote = null;
      group.stage = 'select';
      group.active = 0;
      persist();
      showEditor();
    });
  }

  async function submit() {
    request?.abort();
    const current = new AbortController();
    request = current;
    next.disabled = true;
    status.textContent = 'Đang tìm gợi ý…';
    try {
      const payload = mode === 'personal' ? {movie_ids: personal} : {members: group.members.map(member => member.ids)};
      result = await store.request(mode, payload, current.signal);
      if (current.signal.aborted) return;
      if (mode === 'group') { group.stage = 'results'; persist(); }
      setup.hidden = edit.hidden = true;
      results.hidden = false;
      status.textContent = '';
      showResults();
      results.focus();
    } catch {
      if (current.signal.aborted) return;
      if (edit.hidden) {
        if (mode === 'group') group.stage = 'select';
        showEditor();
      }
      status.textContent = 'Chưa tải được gợi ý. Hãy kiểm tra các phim đã chọn rồi thử lại.';
      updateNext();
    }
  }

  function goToMember(index) {
    group.active = index;
    group.stage = 'select';
    persist();
    showEditor();
    $('#picker-heading').focus();
  }

  $$('[data-mode]').forEach(button => button.addEventListener('click', () => changeMode(button.dataset.mode)));
  $('#group-add').addEventListener('click', () => {
    if (group.members.length >= 5) return;
    group.members.push(emptyMember());
    group.vote = null;
    persist();
    paintRoster();
    $('#member-name-' + (group.members.length - 1)).focus();
  });
  $('#group-roster').addEventListener('input', event => {
    if (event.target.matches('[data-member-name]')) {
      group.members[Number(event.target.dataset.memberName)].name = event.target.value;
      persist();
    }
  });
  $('#group-roster').addEventListener('click', event => {
    const button = event.target.closest('[data-member-remove]');
    if (!button || group.members.length <= 2) return;
    group.members.splice(Number(button.dataset.memberRemove), 1);
    group.active = 0;
    group.vote = null;
    persist();
    paintRoster();
    $('#group-add').focus();
  });
  $('#group-reset').addEventListener('click', () => {
    group = {members: [emptyMember(), emptyMember()], active: 0, stage: 'setup', vote: null};
    persist();
    showEditor();
    announce('Đã bắt đầu lượt chọn mới cho nhóm.');
  });
  $('#group-begin').addEventListener('click', () => {
    const pending = group.members.findIndex(member => !member.done);
    goToMember(Math.max(pending, 0));
  });
  $('#member-steps').addEventListener('click', event => {
    const button = event.target.closest('[data-member-step]');
    if (button) goToMember(Number(button.dataset.memberStep));
  });
  $('#preference-back').addEventListener('click', () => {
    if (group.active > 0) goToMember(group.active - 1);
    else { group.stage = 'setup'; persist(); showEditor(); }
  });
  next.addEventListener('click', () => {
    if (mode === 'personal') { submit(); return; }
    group.members[group.active].done = true;
    persist();
    const pending = group.members.findIndex(member => !member.done);
    if (pending < 0) submit();
    else goToMember(pending);
  });
  $('#edit-preferences').addEventListener('click', () => {
    if (mode === 'group') goToMember(0);
    else showEditor();
  });
  $('#more-preferences').addEventListener('click', () => {
    showResults(true);
    grid.querySelectorAll('.card')[3]?.focus();
  });

  async function init() {
    const allIds = [...new Set([...personal, ...group.members.flatMap(member => member.ids)])];
    let loaded = false;
    try { await app.loadMovies(allIds); loaded = true; }
    catch { announce('Chưa tải được một số phim đã chọn.'); }
    if (loaded) {
      personal = personal.filter(id => byId.has(id));
      for (const member of group.members) {
        member.ids = member.ids.filter(id => byId.has(id));
        member.done &&= Boolean(member.ids.length);
      }
    }
    const showPersonal = params.get('show') === 'personal' && mode === 'personal' && personal.length;
    changeMode(mode);
    if (showPersonal) submit();
  }
  init();
})(window.MovieMatch);
