// PTV Master Style Guide, Colour 1.0.13. A second value selects white lettering.
const tramPalette = {
  1: ['B5BD00'], 3: ['8DC8E8'], 5: ['D50032', true], 6: ['01426A', true],
  11: ['6ECEB2'], 12: ['007E92', true], 16: ['FBD872'], 19: ['8A1B61', true],
  30: ['534F96', true], 35: ['6B3529', true], 48: ['333434', true], 57: ['00C1D5'],
  58: ['969696', true], 59: ['00653A', true], 64: ['00AB8E', true], 67: ['956C58', true],
  70: ['F59BBB'], 72: ['9ABEAA'], 75: ['00A9E0'], 78: ['A0A0D6'],
  82: ['D2D755'], 86: ['FFB500'], 96: ['C6007E', true], 109: ['E87722']
};
const nightTrams = new Set({{ night_trams|tojson }});

function routeBadge(number) {
  const badge = document.createElement('strong');
  const tram = routeTypeSelect.value === '1';
  const [colour, light] = tram ? (Object.hasOwn(tramPalette, number) ? tramPalette[number] : ['78BE20']) : ['FF8200'];
  badge.className = 'route-badge';
  badge.style.backgroundColor = '#' + colour;
  badge.style.color = light ? '#fff' : '#000';
  badge.title = number;
  // PTV also supplies aggregate names such as "250-251 combined".
  badge.textContent = number.replace(/^(\d+)[-–](\d+)\s+combined.*$/i, '$1–$2');
  if (number.length > 4) badge.classList.add('long');
  if (tram && nightTrams.has(number)) {
    badge.append(document.getElementById('moon-icon').content.cloneNode(true));
    badge.title += ' · Night Network';
  }
  return badge;
}
