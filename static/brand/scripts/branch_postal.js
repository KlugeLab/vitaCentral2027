(function () {
  'use strict';
  const root = document.querySelector('[data-postal-root]');
  if (!root) return;
  const fields = ['estado', 'municipio', 'codigo_postal', 'colonia'];
  const selects = Object.fromEntries(fields.map(f => [f, root.querySelector(`[data-postal-select="${f}"]`)]));
  if (fields.some(f => !selects[f])) return;
  const cascades = {
    estado: { target: 'municipio', api: '/ubicaciones/municipios/', param: 'estado', key: 'uuid', label: 'nombre' },
    municipio: { target: 'codigo_postal', api: '/ubicaciones/codigos-postales/', param: 'municipio', key: 'uuid', label: 'codigo' },
    codigo_postal: { target: 'colonia', api: '/ubicaciones/colonias/', param: 'codigo_postal', key: 'uuid', label: 'nombre' }
  };
  const placeholders = { municipio: 'Selecciona municipio', codigo_postal: 'Selecciona código postal', colonia: 'Selecciona colonia' };
  const version = { municipio: 0, codigo_postal: 0, colonia: 0 };
  function empty(name) {
    const el = selects[name];
    el.replaceChildren(new Option(placeholders[name], ''));
    el.disabled = true;
  }
  async function update(name) {
    const cfg = cascades[name];
    const idx = fields.indexOf(cfg.target);
    fields.slice(idx).forEach(f => { if (f !== 'estado') empty(f); });
    const value = selects[name].value;
    if (!value) return;
    const epoch = ++version[cfg.target];
    const url = new URL(cfg.api, window.location.origin);
    url.searchParams.set(cfg.param, value);
    try {
      const response = await fetch(url, { credentials: 'same-origin', headers: {'Accept': 'application/json'} });
      if (!response.ok) throw Error('No fue posible cargar opciones.');
      const results = await response.json();
      if (epoch !== version[cfg.target] || selects[name].value !== value) return;
      const el = selects[cfg.target];
      results.forEach(row => el.add(new Option(row[cfg.label], row[cfg.key])));
      el.disabled = false;
    } catch (e) {
      console.error(e);
      selects[cfg.target].title = 'Error cargando catálogo; vuelve a seleccionar la opción anterior.';
    }
  }
  Object.keys(cascades).forEach(name => selects[name].addEventListener('change', () => { update(name); }));
  // En GET/POST de edición el servidor ya rellena las opciones correctas.
  for (const name of ['municipio','codigo_postal','colonia']) {
    if (selects[name].options.length < 2) selects[name].disabled = true;
  }
  const form = root.closest('form') || root;
  const previous = form.querySelector('select[name="activa"]');
  if (previous) {
    const original = previous.value;
    form.addEventListener('submit', event => {
      if (previous.value === 'false' && original !== 'false' &&
          !window.confirm('¿Desactivar esta sucursal? El servidor verificará asignaciones e instalaciones activas.'))
        event.preventDefault();
    });
  }
})();
