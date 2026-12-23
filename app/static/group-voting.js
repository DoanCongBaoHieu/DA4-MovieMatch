'use strict';

((app) => {
  const {$, escape, preferenceStore} = app;
  const block = $('#group-voting');
  const fields = $('#vote-fields');
  const finish = $('#vote-finish');
  const runoff = $('#vote-runoff');
  const winner = $('#vote-winner');
  const prepareTrailer = app.trailerControl($('#winner-trailer'), $('#preference-trailer'));
  let members, nominees, state, save, restart;

  function tally() {
    const counts = new Map(state.candidates.map(id => [id, 0]));
    for (const id of state.votes) {
      if (counts.has(id)) counts.set(id, counts.get(id) + 1);
    }
    return counts;
  }

  function paint() {
    const counts = tally();
    const votes = state.votes.filter(id => counts.has(id)).length;
    const closed = state.stage !== 'voting';
    $('#vote-tally').innerHTML = [...counts].map(([id, count]) =>
      `<li>${escape(nominees.get(id).title)} <strong>${count} phiếu</strong></li>`).join('');
    const options = state.candidates.map(id => {
      const movie = nominees.get(id);
      return `<option value="${id}">${escape(movie.title)} · ${counts.get(id)} phiếu</option>`;
    }).join('');
    const focused = document.activeElement?.dataset.voteMember;
    fields.innerHTML = members.map((member, index) => `
      <label>${escape(preferenceStore.memberName(member, index))}
        <select data-vote-member="${index}" ${closed ? 'disabled' : ''}>
          <option value="">Chưa chọn</option>${options}
        </select>
      </label>`).join('');
    [...fields.querySelectorAll('select')].forEach((select, index) => { select.value = state.votes[index] || ''; });
    if (focused !== undefined && !closed) fields.querySelector(`[data-vote-member="${focused}"]`)?.focus();
    $('#vote-status').textContent = state.stage === 'tie' ?
      'Các phim đứng đầu đang hòa. Hãy bình chọn lại giữa những phim này.' : votes + ' / ' + members.length + ' người đã bình chọn.';
    finish.hidden = closed;
    finish.disabled = votes < members.length;
    runoff.hidden = state.stage !== 'tie';
    winner.hidden = state.stage !== 'winner';
    if (state.stage === 'winner') showWinner();
  }

  function showWinner() {
    const id = state.winner;
    const movie = nominees.get(id);
    app.cards($('#winner-card'), [movie]);
    $('#winner-detail').href = '/movies/' + id;
    prepareTrailer('');
    app.artwork.get(id).then(data => {
      if (state.stage === 'winner' && state.winner === id) prepareTrailer(data?.trailer);
    });
  }

  fields.addEventListener('change', event => {
    if (state.stage !== 'voting' || !event.target.matches('[data-vote-member]')) return;
    state.votes[Number(event.target.dataset.voteMember)] = Number(event.target.value) || null;
    save(state);
    paint();
  });
  finish.addEventListener('click', () => {
    if (finish.disabled || state.stage !== 'voting') return;
    const counts = tally();
    const best = Math.max(...counts.values());
    state.leaders = [...counts].filter(([, count]) => count === best).map(([id]) => id);
    state.stage = state.leaders.length === 1 ? 'winner' : 'tie';
    state.winner = state.stage === 'winner' ? state.leaders[0] : null;
    save(state);
    paint();
    (state.winner ? $('#winner-detail') : runoff).focus();
  });
  runoff.addEventListener('click', () => {
    state = {candidates: state.leaders, votes: members.map(() => null), stage: 'voting'};
    save(state);
    paint();
    fields.querySelector('select')?.focus();
  });
  $('#vote-restart').addEventListener('click', () => restart());

  app.groupVoting = {
    start(group, movies, persist, onRestart) {
      members = group.members;
      nominees = new Map(movies.map(movie => [movie.id, movie]));
      save = persist;
      restart = onRestart;
      block.hidden = !movies.length;
      if (!movies.length) return;
      const previous = group.vote;
      const ids = [...nominees.keys()];
      const uniqueKnown = values => Array.isArray(values) ?
        [...new Set(values.filter(id => nominees.has(id)))] : [];
      const candidates = uniqueKnown(previous?.candidates);
      const votes = members.map((_, i) => candidates.includes(previous?.votes?.[i]) ? previous.votes[i] : null);
      state = {candidates: candidates.length ? candidates : ids, votes, stage: 'voting'};
      if (votes.every(Boolean)) {
        const counts = tally();
        const best = Math.max(...counts.values());
        const leaders = [...counts].filter(([, count]) => count === best).map(([id]) => id);
        if (previous?.stage === 'tie' && leaders.length > 1) Object.assign(state, {stage: 'tie', leaders});
        if (previous?.stage === 'winner' && leaders.length === 1) Object.assign(state, {stage: 'winner', winner: leaders[0]});
      }
      paint();
    },
  };
})(window.MovieMatch);
