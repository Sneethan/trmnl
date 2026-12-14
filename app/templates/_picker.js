    const searchInput = document.getElementById('search');
    const resultsDiv = document.getElementById('results');
    const stopIdInput = document.getElementById('stop_id');
    const stationNameInput = document.getElementById('station_name_hidden');
    const routeTypeSelect = document.getElementById('route_type');
    const platformInput = document.getElementById('platform_numbers');
    let debounceTimer;
    let latestSearchId = 0;

    const stopSettings = document.getElementById('stop-settings');
    const choices = document.getElementById('choices');
    const directionFilter = document.getElementById('direction-filter');
    const directionTools = document.getElementById('direction-tools');
    const counter = document.getElementById('selection-count');
    const clear = document.getElementById('clear-services');
    const selectedList = document.getElementById('selected-services');
    const noMatches = document.getElementById('no-matches');
    const limit = {{ max_directions }};
    {% include "_service_menu.js" %}
    {% include "_route_badges.js" %}
    const note = document.getElementById('direction-note');
    const retry = document.getElementById('retry');
    const save = document.querySelector('#settings-form [type=submit]');
    const saved = {{ selected_services|default([])|tojson }};
    let directionRequest = 0;

    function resetDirections() {
      directionRequest++;
      stopSettings.hidden = true;
      choices.replaceChildren();
      note.textContent = '';
      retry.hidden = true;
      directionFilter.value = '';
      directionFilter.hidden = directionTools.hidden = selectedList.hidden = noMatches.hidden = true;
      selectedList.replaceChildren();
      save.disabled = false;
    }

    function filterDirections() {
      const words = directionFilter.value.toLowerCase().replaceAll('–', '-').trim().split(/\s+/);
      let matches = 0;
      for (const row of choices.children) {
        let visible = false;
        for (const label of row.querySelectorAll('label')) {
          const text = (row.dataset.number + ' ' + label.textContent).toLowerCase();
          label.hidden = !words.every(word => text.includes(word));
          if (!label.hidden) visible = true;
        }
        row.hidden = !visible;
        if (visible) matches++;
      }
      noMatches.hidden = matches > 0;
    }

    function setSelectionState() {
      const boxes = [...choices.querySelectorAll('input')];
      const checked = boxes.filter(box => box.checked);
      const count = checked.length;
      counter.textContent = count + ' of ' + limit + ' selected';
      clear.hidden = !count;
      save.disabled = count === 0 || count > limit;
      note.textContent = count > limit ? 'Reduce your selection to ' + limit + ' directions.' : '';
      for (const box of boxes) box.disabled = !box.checked && count >= limit;
      selectedList.hidden = directionFilter.hidden || !count;
      selectedList.replaceChildren();
      if (selectedList.hidden) return;
      for (const box of checked) {
        const remove = document.createElement('button');
        remove.type = 'button';
        const text = box.getAttribute('aria-label');
        remove.setAttribute('aria-label', 'Remove ' + text);
        remove.textContent = box.closest('.route-group').querySelector('strong').textContent + ' · ' + box.parentElement.textContent + ' ×';
        remove.onclick = () => {
          box.click();
          directionFilter.focus();
        };
        selectedList.append(remove);
      }
    }

    directionFilter.oninput = filterDirections;
    directionFilter.onkeydown = event => {
      if (event.key === 'Enter') event.preventDefault();
    };
    clear.onclick = () => {
      choices.querySelectorAll('input').forEach(box => box.checked = false);
      directionFilter.value = '';
      filterDirections();
      setSelectionState();
      choices.dispatchEvent(new Event('input', {bubbles: true}));
    };
    choices.onchange = setSelectionState;

    async function loadDirections(routes = [], selected = []) {
      resetDirections();
      if (!['1', '2'].includes(routeTypeSelect.value) || !stopIdInput.value) return;
      const request = directionRequest;
      stopSettings.hidden = false;
      note.textContent = 'Loading directions...';
      save.disabled = true;
      const params = new URLSearchParams({stop_id: stopIdInput.value, route_type: routeTypeSelect.value});
      const ids = new Set([...routes.map(r => r.id), ...selected.map(s => s.route_id)]);
      ids.forEach(id => params.append('route_id', id));
      try {
        const response = await fetch('{{ api_prefix|default('') }}/api/stations/services?' + params);
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (request !== directionRequest) return;
        const keys = new Set(selected.map(s => s.route_id + ':' + s.direction_id));
        const groups = new Map();
        for (const service of data.services) {
          const key = service.route_id + ':' + service.direction_id;
          if (!groups.has(service.route_id)) {
            const row = document.createElement('div');
            row.className = 'route-group';
            row.dataset.number = service.route_number;
            const number = routeBadge(String(service.route_number));
            const list = document.createElement('div');
            row.append(number, list);
            choices.append(row);
            groups.set(service.route_id, list);
          }
          const label = document.createElement('label');
          const box = document.createElement('input');
          box.type = 'checkbox';
          box.name = 'service';
          box.value = key;
          box.checked = selected.length ? keys.has(key) : data.services.length <= limit;
          box.setAttribute('aria-label', service.route_number + ' towards ' + service.destination);
          if (routeTypeSelect.value === '1' && nightTrams.has(String(service.route_number))) {
            box.setAttribute('aria-label', box.getAttribute('aria-label') + ' (Night Network)');
          }
          keys.delete(key);
          label.append(box, document.createTextNode(service.destination));
          groups.get(service.route_id).append(label);
        }
        if (!groups.size) throw new Error();
        directionTools.hidden = false;
        directionFilter.hidden = data.services.length <= 6;
        setSelectionState();
        if (keys.size) {
          note.textContent = 'Some saved directions are unavailable. Review your selection.';
        }
      } catch {
        if (request !== directionRequest) return;
        choices.replaceChildren();
        note.textContent = 'Could not load directions.';
        save.disabled = true;
        retry.hidden = false;
        retry.onclick = () => loadDirections(routes, selected);
      }
    }

    function updatePlatformState() {
      const metro = routeTypeSelect.value === '0';
      platformInput.disabled = !metro;
      platformInput.closest('.field').hidden = !metro;
      if (!metro) platformInput.value = '';
      const rail = ['0', '3'].includes(routeTypeSelect.value);
      document.querySelector('label[for=search]').textContent = rail ? 'Station' : 'Stop';
      searchInput.placeholder = rail ? 'Search stations' : 'Search stops';
      searchInput.required = !stopIdInput.value;
      searchInput.setCustomValidity(stopIdInput.value ? '' : 'Choose a stop from the results.');
    }

    updatePlatformState();
    loadDirections([], saved);

    searchInput.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        clearTimeout(debounceTimer);
        latestSearchId++;
        resultsDiv.classList.remove('open');
      }
      if (event.key === 'ArrowDown' && resultsDiv.classList.contains('open')) {
        event.preventDefault();
        resultsDiv.querySelector('button')?.focus();
      }
    });

    searchInput.addEventListener('focus', () => {
      if (stopIdInput.value) searchInput.select();
    });
    searchInput.addEventListener('input', () => {
      resetDirections();
      resultsDiv.classList.remove('open');
      stopIdInput.value = '';
      stationNameInput.value = '';
      searchInput.setCustomValidity('Choose a stop from the results.');
      latestSearchId++;
      clearTimeout(debounceTimer);
      const q = searchInput.value.trim();
      if (q.length < 2) { resultsDiv.classList.remove('open'); return; }
      debounceTimer = setTimeout(() => fetchStations(q), 300);
    });

    routeTypeSelect.addEventListener('change', () => {
      clearTimeout(debounceTimer);
      latestSearchId++;
      resetDirections();
      resultsDiv.classList.remove('open');
      resultsDiv.replaceChildren();
      stopIdInput.value = stationNameInput.value = searchInput.value = '';
      updatePlatformState();
      searchInput.focus();
    });

    async function fetchStations(q) {
      const searchId = ++latestSearchId;
      const routeType = routeTypeSelect.value;
      try {
        const params = new URLSearchParams({
          q: q,
          route_type: routeType
        });
        const res = await fetch('{{ api_prefix|default('') }}/api/stations/search?' + params.toString());
        if (!res.ok) throw new Error();
        const data = await res.json();
        if (searchId !== latestSearchId || routeType !== routeTypeSelect.value) {
          return;
        }
        if (!data.stops || data.stops.length === 0) {
          resultsDiv.innerHTML = '<div class="search-result" style="color:#aaa;">No stops found</div>';
        } else {
          resultsDiv.replaceChildren(...data.stops.map(stop => {
            const el = document.createElement('button');
            el.type = 'button';
            el.className = 'search-result';
            el.dataset.id = stop.stop_id;
            el.dataset.name = stop.stop_name;
            const id = document.createElement('span');
            id.className = 'stop-id';
            id.textContent = '#' + stop.stop_id;
            el.append(stop.stop_name, id);
            if (stop.routes) {
              const detail = document.createElement('small');
              const numbers = [...new Set(stop.routes.map(r => r.number))].join(', ');
              detail.textContent = [stop.suburb, numbers && 'Routes ' + numbers].filter(Boolean).join(' · ');
              el.append(detail);
            }
            el.addEventListener('click', () => selectStation(el, stop.routes));
            return el;
          }));
        }
        resultsDiv.classList.add('open');
      } catch (e) {
        if (searchId !== latestSearchId || routeType !== routeTypeSelect.value) return;
        resultsDiv.innerHTML = '<div class="search-result" style="color:#f87171;">Search failed</div>';
        resultsDiv.classList.add('open');
      }
    }

    function selectStation(el, routes) {
      searchInput.setCustomValidity('');
      stopIdInput.value = el.dataset.id;
      stationNameInput.value = el.dataset.name;
      searchInput.value = el.dataset.name;
      loadDirections(routes);
      resultsDiv.classList.remove('open');
    }

    resultsDiv.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        resultsDiv.classList.remove('open');
        searchInput.focus();
      } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        if (event.key === 'ArrowDown') event.target.nextElementSibling?.focus();
        else (event.target.previousElementSibling || searchInput).focus();
      }
    });

    document.addEventListener('click', (e) => {
      if (!resultsDiv.contains(e.target) && e.target !== searchInput) {
        resultsDiv.classList.remove('open');
      }
    });
