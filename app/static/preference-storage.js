'use strict';

((app) => {
  const groupKey = 'moviematch.group.v1';
  const movieIds = ids => Array.isArray(ids) ?
    [...new Set(ids.filter(id => Number.isSafeInteger(id) && id > 0))].slice(0, 5) : [];
  let memory;
  let temporaryPersonal;

  function groupState() {
    let data;
    try { data = JSON.parse(sessionStorage.getItem(groupKey)); } catch { /* Dùng bộ nhớ của trang. */ }
    if (!data || !Array.isArray(data.members) || data.members.length < 2 || data.members.length > 5) {
      data = {members: [{}, {}]};
    }
    return {
      members: data.members.map(member => {
        const ids = movieIds(member?.ids);
        return {name: typeof member?.name === 'string' ? member.name.slice(0, 40) : '',
          ids, done: Boolean(member?.done && ids.length)};
      }),
      active: Math.min(Math.max(Number.isInteger(data.active) ? data.active : 0, 0), data.members.length - 1),
      stage: ['setup', 'select', 'results'].includes(data.stage) ? data.stage : 'setup',
      vote: data.vote,
    };
  }

  app.preferenceStore = {
    personal: () => temporaryPersonal ?? [],
    savePersonal: ids => {
      temporaryPersonal = movieIds(ids);
      return true;
    },
    group: () => memory ??= groupState(),
    saveGroup: state => {
      memory = state;
      try { sessionStorage.setItem(groupKey, JSON.stringify(state)); } catch { /* Giữ trạng thái trong trang. */ }
    },
    memberName: (member, index) => member.name.trim() || 'Người xem ' + (index + 1),
    request: async (mode, body, signal) => {
      const response = await fetch('/api/recommendations/' + mode, {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), signal,
      });
      if (!response.ok) throw new Error('Không tải được gợi ý');
      return response.json();
    },
  };
})(window.MovieMatch);
