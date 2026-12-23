'use strict';

(() => {
  const panel = document.querySelector('#advanced-filters');
  if (!panel) return;
  const form = document.querySelector('#advanced-filter-form');
  const search = document.querySelector('#movie-search-form');
  const query = search.elements.q;
  const toggles = [...document.querySelectorAll('[data-filter-toggle]')];
  const compact = matchMedia('(max-width: 640px)');
  const years = form.querySelector('#filter-year-range');
  const from = form.elements.year_from;
  const to = form.elements.year_to;
  const genres = [...form.querySelectorAll('[name="genre"]')];
  const allGenres = form.elements.all_genres;
  let opener;
  let sortTouched = form.elements.sort.value !== (query.value.trim() ? 'relevance' : 'popular');

  function syncExpanded() {
    toggles.forEach(toggle => toggle.setAttribute('aria-expanded', String(panel.open)));
  }

  function show(trigger, focus = true) {
    opener = trigger;
    if (compact.matches) panel.showModal();
    else panel.show();
    syncExpanded();
    if (focus) document.querySelector('#filter-heading').focus();
  }

  toggles.forEach(toggle => toggle.addEventListener('click', () => {
    if (!panel.open) return show(toggle);
    opener = toggle;
    panel.close();
  }));
  panel.querySelectorAll('[data-filter-close]').forEach(button => button.addEventListener('click', () => panel.close()));
  panel.addEventListener('close', () => {
    if (panel.open) return;
    syncExpanded();
    opener?.focus({preventScroll: true});
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && panel.open && !panel.matches(':modal') &&
        (panel.contains(document.activeElement) || toggles.includes(document.activeElement))) {
      event.preventDefault();
      panel.close();
    }
  });
  compact.addEventListener('change', () => {
    if (!panel.open) return;
    panel.close();
    show(opener, false);
  });
  if (panel.open) {
    panel.removeAttribute('open');
    show(toggles[0], false);
  }

  function syncYear() {
    const isRange = form.elements.year.value === 'range';
    years.hidden = !isRange;
    from.disabled = to.disabled = !isRange;
    to.setCustomValidity('');
  }

  function syncSort() {
    const hasQuery = Boolean(query.value.trim());
    document.querySelector('#filter-relevance').hidden = !hasQuery;
    if (!sortTouched || (!hasQuery && form.elements.sort.value === 'relevance')) {
      form.elements.sort.value = hasQuery ? 'relevance' : 'popular';
    }
  }

  form.addEventListener('change', event => {
    const {name} = event.target;
    if (name === 'all_genres') {
      if (allGenres.checked) genres.forEach(input => { input.checked = false; });
      allGenres.checked = !genres.some(input => input.checked);
    }
    if (name === 'genre') allGenres.checked = !genres.some(input => input.checked);
    if (['year', 'year_from', 'year_to'].includes(name)) syncYear();
    if (name === 'sort') sortTouched = true;
  });
  query.addEventListener('input', syncSort);
  panel.querySelector('[data-filter-reset]').addEventListener('click', () => {
    genres.forEach(input => { input.checked = false; });
    allGenres.checked = true;
    for (const name of ['year', 'min_rating', 'min_votes']) {
      form.querySelector(`input[name="${name}"][value=""]`).checked = true;
    }
    from.value = to.value = '';
    sortTouched = false;
    syncSort();
    syncYear();
  });

  function navigate(values) {
    const params = new URLSearchParams();
    for (const [key, value] of values) {
      if (value.trim() && key !== 'all_genres' && !(key === 'year' && value === 'range')) params.append(key, value.trim());
    }
    const defaultSort = params.has('q') ? 'relevance' : 'popular';
    if (params.get('sort') === defaultSort) params.delete('sort');
    location.assign('/explore' + (params.size ? '?' + params : ''));
  }
  search.addEventListener('submit', event => {
    event.preventDefault();
    navigate(new FormData(search));
  });
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (!from.disabled && from.value && to.value && Number(from.value) > Number(to.value)) {
      to.setCustomValidity('Đến năm phải bằng hoặc sau Từ năm.');
      to.reportValidity();
      return;
    }
    const values = new FormData(form);
    values.set('q', query.value);
    navigate(values);
  });
})();
