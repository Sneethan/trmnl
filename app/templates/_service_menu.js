// Keep the native select as the form value and the no-script fallback.
function installServiceMenu(select) {
  const picker = document.getElementById('service-picker');
  const button = document.getElementById('service-button');
  const menu = document.getElementById('service-menu');
  const options = [...menu.children];

  function sync() {
    for (const option of options) {
      option.setAttribute('aria-selected', String(option.dataset.mode === select.value));
    }
    const selected = options[select.selectedIndex];
    document.getElementById('service-value').replaceChildren(selected.firstElementChild.cloneNode(true));
  }

  function toggle(open) {
    button.setAttribute('aria-expanded', String(open));
    menu.hidden = !open;
    if (open) options[select.selectedIndex].focus();
  }

  function choose(option) {
    toggle(false);
    button.focus();
    if (select.value === option.dataset.mode) return;
    select.value = option.dataset.mode;
    select.dispatchEvent(new Event('input', {bubbles: true}));
    select.dispatchEvent(new Event('change', {bubbles: true}));
  }

  button.onclick = () => toggle(menu.hidden);
  for (const option of options) option.onclick = () => choose(option);
  picker.addEventListener('keydown', event => {
    const focused = options.indexOf(document.activeElement);
    switch (event.key) {
      case 'ArrowDown':
      case 'ArrowUp':
        if (menu.hidden) toggle(true);
        else options[(focused + (event.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length].focus();
        break;
      case 'Home':
      case 'End':
        toggle(true);
        options[event.key === 'Home' ? 0 : options.length - 1].focus();
        break;
      case 'Enter':
      case ' ':
        if (focused < 0) return;
        choose(options[focused]);
        break;
      case 'Escape':
        toggle(false);
        button.focus();
        break;
      default: {
        if (event.key.length !== 1 || event.ctrlKey || event.metaKey || event.altKey) return;
        const match = options.find(item => item.textContent.trim().toLowerCase().startsWith(event.key.toLowerCase()));
        if (!match) return;
        toggle(true);
        match.focus();
      }
    }
    event.preventDefault();
  });
  picker.addEventListener('focusout', event => {
    if (!picker.contains(event.relatedTarget)) toggle(false);
  });
  document.addEventListener('click', event => {
    if (!picker.contains(event.target)) toggle(false);
  });
  select.addEventListener('change', sync);
  sync();
  select.hidden = true;
  document.getElementById('service-label').htmlFor = button.id;
  picker.hidden = false;
}
installServiceMenu(routeTypeSelect);
