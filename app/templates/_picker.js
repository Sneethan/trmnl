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
    const all = document.getElementById('all-services');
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
      all.checked = true;
      all.disabled = true;
      all.indeterminate = false;
      save.disabled = false;
    }

    function setSelectionState() {
      const boxes = [...choices.querySelectorAll('input')];
      const checked = boxes.filter(box => box.checked).length;
      all.checked = checked === boxes.length;
      all.indeterminate = checked > 0 && !all.checked;
      save.disabled = !checked && boxes.length > 0;
      note.textContent = save.disabled ? 'Select at least one direction.' : '';
    }

    all.onchange = () => {
      choices.querySelectorAll('input').forEach(box => box.checked = all.checked);
      setSelectionState();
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
            const number = document.createElement('strong');
            number.textContent = service.route_number;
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
          box.checked = !selected.length || keys.has(key);
          box.setAttribute('aria-label', service.route_number + ' towards ' + service.destination);
          keys.delete(key);
          label.append(box, document.createTextNode(service.destination));
          groups.get(service.route_id).append(label);
        }
        if (!groups.size) throw new Error();
        all.disabled = false;
        setSelectionState();
        if (keys.size) {
          note.textContent = 'Some saved directions are unavailable. Review your selection.';
        }
        // Keep an explicit subset even if today's results only contain those directions.
        if (selected.length && all.checked) {
          all.checked = false;
          all.indeterminate = true;
        }
      } catch {
        if (request !== directionRequest) return;
        choices.replaceChildren();
        note.textContent = selected.length
          ? 'Could not confirm saved directions. Retry or choose another stop.'
          : 'Direction filters unavailable. Showing all directions.';
        save.disabled = selected.length > 0;
        retry.hidden = false;
        retry.onclick = () => loadDirections(routes, selected);
      }
    }

    function updatePlatformState() {
      const metro = routeTypeSelect.value === '0';
      platformInput.disabled = !metro;
      platformInput.closest('.field').hidden = !metro;
      if (!metro) platformInput.value = '';
      searchInput.placeholder = {'1': 'e.g. Catani Gardens', '2': 'e.g. Reservoir Station'}[routeTypeSelect.value] || 'e.g. Flinders Street';
      searchInput.required = !stopIdInput.value;
      searchInput.setCustomValidity(stopIdInput.value ? '' : 'Choose a stop from the results.');
    }

    updatePlatformState();
    loadDirections([], saved);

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
      resetDirections();
      resultsDiv.classList.remove('open');
      stopIdInput.value = '';
      stationNameInput.value = '';
      resultsDiv.innerHTML = '';
      latestSearchId++;
      updatePlatformState();

      const q = searchInput.value.trim();
      if (q.length >= 2) {
        clearTimeout(debounceTimer);
        fetchStations(q);
      }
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

    document.addEventListener('click', (e) => {
      if (!resultsDiv.contains(e.target) && e.target !== searchInput) {
        resultsDiv.classList.remove('open');
      }
    });
