import { Map as GL, Marker, addProtocol } from './vendor/maplibre-gl.mjs';

const EMPTY = { type: 'FeatureCollection', features: [] };
const GRADE = ['match', ['get', 'grade'], 4, '#ff4d3d', 3, '#ff9d2e', '#ffd84a'];
const CALM = matchMedia('(prefers-reduced-motion: reduce)');
export const HOUR = 3600e3;

/** The 2016 pictures have blank white patches, one of them around Wonsan. Cut those out, so the coarser picture below shows. */
addProtocol('patched', async ({ url }, abort) => {
  const r = await fetch(url.replace('patched:', 'https:'), { signal: abort.signal });
  if (!r.ok) throw new Error(`${r.status} for the satellite picture`);
  const picture = await createImageBitmap(await r.blob());
  const c = new OffscreenCanvas(picture.width, picture.height).getContext('2d', { willReadFrequently: true });
  c.drawImage(picture, 0, 0);
  const image = c.getImageData(0, 0, picture.width, picture.height), d = image.data;
  let blank = 0;
  for (let i = 0; i < d.length; i += 4) if (d[i] > 253 && d[i + 1] > 253 && d[i + 2] > 253) blank++;
  if (blank < d.length / 4 * .02) return { data: picture };  // a snowfield or a roof, not a hole
  for (let i = 0; i < d.length; i += 4) if (d[i] > 244 && d[i + 1] > 244 && d[i + 2] > 244) d[i + 3] = 0;
  c.putImageData(image, 0, 0);
  return { data: await createImageBitmap(c.canvas) };
});

/** Kilometres between two [lon, lat] points. */
export function km(a, b) {
  const r = Math.PI / 180, p1 = a[1] * r, p2 = b[1] * r;
  const h = Math.sin((p2 - p1) / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin((b[0] - a[0]) * r / 2) ** 2;
  return 12742 * Math.asin(Math.min(1, Math.sqrt(h)));
}

/** The shortest way over the globe, as a line that does not jump at the date line. */
function arc(a, b, steps = 72) {
  const r = Math.PI / 180;
  const v = ([lon, lat]) => [Math.cos(lat * r) * Math.cos(lon * r), Math.cos(lat * r) * Math.sin(lon * r), Math.sin(lat * r)];
  const p = v(a), q = v(b);
  const w = Math.acos(Math.max(-1, Math.min(1, p[0] * q[0] + p[1] * q[1] + p[2] * q[2])));
  if (w < 1e-6) return [a, b];
  const out = [];
  for (let i = 0; i <= steps; i++) {
    const s = Math.sin((1 - i / steps) * w) / Math.sin(w), t = Math.sin(i / steps * w) / Math.sin(w);
    const [x, y, z] = [0, 1, 2].map(k => s * p[k] + t * q[k]);
    let lon = Math.atan2(y, x) / r;
    if (out.length) while (lon - out.at(-1)[0] > 180) lon -= 360;
    if (out.length) while (lon - out.at(-1)[0] < -180) lon += 360;
    out.push([lon, Math.atan2(z, Math.hypot(x, y)) / r]);
  }
  return out;
}

/** How high the sun stands, in degrees, as a function of place. */
export function sun(now) {
  const r = Math.PI / 180, d = now / 864e5 - 10957.5;
  const g = (357.529 + 0.98560028 * d) * r;
  const l = (280.459 + 0.98564736 * d + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * r;
  const tilt = 23.439 * r, dec = Math.asin(Math.sin(tilt) * Math.sin(l));
  const noon = Math.atan2(Math.cos(tilt) * Math.sin(l), Math.cos(l)) / r - (280.46062 + 360.98564737 * d);
  const height = (lon, lat) => Math.asin(Math.sin(lat * r) * Math.sin(dec) + Math.cos(lat * r) * Math.cos(dec) * Math.cos((lon - noon) * r)) / r;
  return { noon: ((noon % 360) + 540) % 360 - 180, height };
}

/** Where it is night. Thin layers of twilight make a soft edge. */
export function night(now) {
  const { noon, height } = sun(now), step = .5;
  return {
    type: 'FeatureCollection',
    features: [0, -1.5, -3, -4.5, -6, -7.5, -9, -10.5, -12, -14].map(dusk => {
      const low = [], high = [];
      for (let lon = noon; lon <= noon + 360; lon += 2) {  // from noon to noon, so the night is in one piece
        let from = null, to = null, before = null;
        for (let lat = -85; lat <= 85; lat += step) {
          const h = height(lon, lat) - dusk;
          const cross = before === null ? lat : lat - step * h / (h - before);
          if (h < 0) { from ??= cross; to = lat; } else if (from !== null) { to = cross; break; }
          before = h;
        }
        if (from !== null) { low.push([lon, from]); high.unshift([lon, to]); }
      }
      return { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [[...low, ...high, low[0]]] } };
    }),
  };
}

/** Event signs, drawn here so nothing has to be fetched. */
const SIGNS = {
  cyclone: c => { c.lineWidth = 5; for (const k of [0, Math.PI]) { c.beginPath(); c.arc(32, 32, 9, k, k + 2.6); c.stroke(); c.beginPath(); c.arc(32, 32, 16, k + .9, k + 2.6); c.stroke(); } },
  flood: c => { c.lineWidth = 4.5; for (const y of [24, 33, 42]) { c.beginPath(); c.moveTo(17, y); c.bezierCurveTo(22, y - 7, 27, y - 7, 32, y); c.bezierCurveTo(37, y + 7, 42, y + 7, 47, y); c.stroke(); } },
  volcano: c => { c.beginPath(); c.moveTo(15, 45); c.lineTo(27, 24); c.lineTo(37, 24); c.lineTo(49, 45); c.closePath(); c.fill(); c.lineWidth = 4; c.beginPath(); c.moveTo(32, 20); c.lineTo(32, 13); c.stroke(); },
  tsunami: c => { c.lineWidth = 5; c.beginPath(); c.moveTo(16, 44); c.bezierCurveTo(20, 18, 42, 14, 46, 30); c.bezierCurveTo(40, 25, 32, 28, 34, 36); c.bezierCurveTo(36, 42, 42, 44, 48, 44); c.stroke(); },
};
const SIGN_COLOURS = ['#2f8f6b', '#d97a00', '#d1301f'];

const named = lang => ['coalesce', ...(lang === 'ko' ? [['get', 'name:ko']] : []), ['get', 'name:en'], ['get', 'name']];
const peak = lang => ['concat', '▲\n', named(lang), '\n', ['to-string', ['get', 'ele']], ' m'];

function style(lang) {
  const name = named(lang);
  const label = (id, filter, more, paint = {}) => ({
    id, type: 'symbol', source: 'names', 'source-layer': 'place', filter,
    layout: { 'text-field': name, 'text-font': ['Noto Sans Regular'], 'text-max-width': 8, ...more.layout },
    paint: { 'text-color': '#f3f6fa', 'text-halo-color': 'rgba(6,12,20,.8)', 'text-halo-width': 1.4, ...paint },
    ...(more.minzoom ? { minzoom: more.minzoom } : {}), ...(more.maxzoom ? { maxzoom: more.maxzoom } : {}),
  });
  const height = {
    type: 'raster-dem', encoding: 'terrarium', tileSize: 256, maxzoom: 14,
    tiles: ['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'],
    attribution: '<a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md" target="_blank" rel="noopener">Terrain Tiles</a>',
  };
  return {
    version: 8,
    projection: { type: 'globe' },
    glyphs: 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',
    sky: {
      'sky-color': '#5d93c9', 'horizon-color': '#c9dbe9', 'fog-color': '#b8cad9', 'sky-horizon-blend': .6, 'horizon-fog-blend': .6, 'fog-ground-blend': .75,
      'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, .9, 5, .8, 8, 0],
    },
    sources: {
      earth: { type: 'raster', tileSize: 256, maxzoom: 8, tiles: ['https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg'], attribution: '<a href="https://earthdata.nasa.gov/gibs" target="_blank" rel="noopener">NASA GIBS</a>' },
      close: { type: 'raster', tileSize: 256, minzoom: 5, maxzoom: 14, tiles: ['patched://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg'], attribution: '<a href="https://s2maps.eu" target="_blank" rel="noopener">Sentinel-2 cloudless</a> by EOX (modified Copernicus Sentinel data 2016)' },
      height, shade: height,
      names: { type: 'vector', url: 'https://tiles.openfreemap.org/planet', attribution: '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> © OpenMapTiles, <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>' },
      night: { type: 'geojson', data: night(Date.now()) },
      quakes: { type: 'geojson', data: EMPTY }, events: { type: 'geojson', data: EMPTY }, fires: { type: 'geojson', data: EMPTY, maxzoom: 9 },
      warnings: { type: 'geojson', data: EMPTY, maxzoom: 9 }, coverage: { type: 'geojson', data: EMPTY, maxzoom: 9 }, links: { type: 'geojson', data: EMPTY },
    },
    layers: [
      { id: 'space', type: 'background', paint: { 'background-color': '#0a1626' } },
      { id: 'earth', type: 'raster', source: 'earth', paint: { 'raster-saturation': -.12, 'raster-fade-duration': 200 } },
      { id: 'close', type: 'raster', source: 'close', minzoom: 5, paint: { 'raster-opacity': ['interpolate', ['linear'], ['zoom'], 5.4, 0, 7, 1], 'raster-saturation': -.08, 'raster-contrast': .05 } },
      { id: 'relief', type: 'color-relief', source: 'shade', layout: { visibility: 'none' }, paint: { 'color-relief-color': ['interpolate', ['linear'], ['elevation'],
        -9000, '#050d1c', -5000, '#0a1c36', -2500, '#103055', -200, '#1c5078', -5, '#2c7196', 0, '#22463c', 150, '#33604a', 500, '#6d7f51', 1200, '#a3925f', 2200, '#a87f5e', 3500, '#b9a596', 5000, '#e9e6e3', 8000, '#ffffff'] } },
      { id: 'shade', type: 'hillshade', source: 'shade', paint: { 'hillshade-exaggeration': ['interpolate', ['linear'], ['zoom'], 3, .12, 9, .28, 13, .18], 'hillshade-shadow-color': '#08121f', 'hillshade-highlight-color': '#ffffff', 'hillshade-accent-color': '#1a2636' } },
      { id: 'night', type: 'fill', source: 'night', maxzoom: 7, paint: { 'fill-color': '#01040c', 'fill-antialias': false, 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 3, .095, 6.5, 0] } },
      { id: 'warn-area', type: 'fill', source: 'warnings', filter: ['==', ['geometry-type'], 'Polygon'], paint: { 'fill-color': GRADE, 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 3, .42, 7, .26, 11, .06] } },
      { id: 'warn-edge', type: 'line', source: 'warnings', filter: ['==', ['geometry-type'], 'Polygon'], paint: { 'line-color': GRADE, 'line-opacity': ['interpolate', ['linear'], ['zoom'], 8, .85, 11, .3], 'line-width': ['interpolate', ['linear'], ['zoom'], 3, .4, 8, 1.6] } },
      { id: 'border', type: 'line', source: 'names', 'source-layer': 'boundary', filter: ['all', ['==', ['get', 'admin_level'], 2], ['!=', ['get', 'maritime'], 1]], paint: { 'line-color': '#fff', 'line-opacity': ['interpolate', ['linear'], ['zoom'], 1, .35, 5, .6], 'line-width': ['interpolate', ['linear'], ['zoom'], 1, .5, 8, 1.6] } },
      { id: 'border-in', type: 'line', source: 'names', 'source-layer': 'boundary', minzoom: 5, filter: ['all', ['==', ['get', 'admin_level'], 4], ['!=', ['get', 'maritime'], 1]], paint: { 'line-color': '#fff', 'line-opacity': .35, 'line-width': .8, 'line-dasharray': [3, 2] } },
      { id: 'road', type: 'line', source: 'names', 'source-layer': 'transportation', minzoom: 10, filter: ['in', ['get', 'class'], ['literal', ['motorway', 'trunk', 'primary']]], paint: { 'line-color': '#ffe9b8', 'line-opacity': ['interpolate', ['linear'], ['zoom'], 10, .15, 13, .5], 'line-width': ['interpolate', ['linear'], ['zoom'], 10, .5, 15, 3] } },
      { id: 'building', type: 'fill-extrusion', source: 'names', 'source-layer': 'building', minzoom: 13.5, paint: { 'fill-extrusion-color': '#d9dee5', 'fill-extrusion-opacity': .82, 'fill-extrusion-height': ['coalesce', ['get', 'render_height'], 6], 'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0] } },
      { id: 'fires', type: 'circle', source: 'fires', paint: {
        'circle-color': ['interpolate', ['linear'], ['get', 'frp'], 0, '#ff7a2f', 60, '#ffb347', 400, '#fff0b8'], 'circle-blur': ['interpolate', ['linear'], ['zoom'], 2, .6, 8, .15],
        'circle-radius': ['interpolate', ['exponential', 1.5], ['zoom'], 1, ['interpolate', ['linear'], ['get', 'frp'], 0, .9, 300, 2.4], 6, ['interpolate', ['linear'], ['get', 'frp'], 0, 2.4, 300, 7], 11, ['interpolate', ['linear'], ['get', 'frp'], 0, 7, 300, 18]],
        'circle-opacity': ['interpolate', ['linear'], ['zoom'], 1, .7, 8, .9], 'circle-pitch-alignment': 'map' } },
      { id: 'warn-town', type: 'circle', source: 'warnings', filter: ['==', ['geometry-type'], 'Point'], paint: { 'circle-color': GRADE, 'circle-opacity': ['case', ['get', 'part'], .45, .9], 'circle-stroke-color': GRADE, 'circle-stroke-width': 1, 'circle-radius': ['interpolate', ['exponential', 1.6], ['zoom'], 3, 1.1, 7, 4, 11, 13], 'circle-pitch-alignment': 'map' } },
      { id: 'links', type: 'line', source: 'links', layout: { 'line-cap': 'round' }, paint: { 'line-color': '#bfe3ff', 'line-width': 2, 'line-opacity': .95, 'line-dasharray': [.2, 2.2] } },
      { id: 'quakes', type: 'circle', source: 'quakes', paint: {
        'circle-color': '#b48cff', 'circle-opacity': .3, 'circle-stroke-color': '#dcc8ff', 'circle-stroke-width': 1.6, 'circle-pitch-alignment': 'map',
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 1, ['interpolate', ['exponential', 1.7], ['get', 'mag'], 2, 2, 5, 7, 8, 28], 8, ['interpolate', ['exponential', 1.7], ['get', 'mag'], 2, 7, 5, 22, 8, 80]] } },
      { id: 'peak', type: 'symbol', source: 'names', 'source-layer': 'mountain_peak', minzoom: 8, filter: ['has', 'ele'], layout: { 'text-field': peak(lang), 'text-font': ['Noto Sans Regular'], 'text-size': 11, 'symbol-sort-key': ['-', 0, ['get', 'ele']], 'text-padding': 24 }, paint: { 'text-color': '#fff3d6', 'text-halo-color': 'rgba(6,12,20,.8)', 'text-halo-width': 1.3 } },
      label('village', ['==', ['get', 'class'], 'village'], { minzoom: 12, layout: { 'text-size': 12 } }, { 'text-opacity': .85 }),
      label('town', ['==', ['get', 'class'], 'town'], { minzoom: 8.5, layout: { 'text-size': 13 } }),
      label('city', ['==', ['get', 'class'], 'city'], { minzoom: 4, layout: { 'text-size': ['interpolate', ['linear'], ['zoom'], 4, 11, 10, 17], 'symbol-sort-key': ['get', 'rank'] } }),
      label('country', ['==', ['get', 'class'], 'country'], { maxzoom: 7, layout: { 'text-size': ['interpolate', ['linear'], ['zoom'], 1, 10, 5, 15], 'text-font': ['Noto Sans Bold'], 'symbol-sort-key': ['get', 'rank'], 'text-padding': 8 } }, { 'text-opacity': .88 }),
      { id: 'events', type: 'symbol', source: 'events', layout: { 'icon-image': ['concat', ['get', 'kind'], '-', ['to-string', ['get', 'level']]], 'icon-size': ['interpolate', ['linear'], ['zoom'], 1, .42, 8, .7], 'icon-allow-overlap': true, 'symbol-sort-key': ['get', 'level'] } },
    ],
  };
}

/** Deeper water is brighter, so it stands out on dark ground. Steps are 3 cm, 30 cm, 1 m and 3 m. */
const DEPTHS = [[-1.52, [45, 114, 210, 120]], [-.52, [76, 155, 245, 215]], [0, [168, 220, 255, 240]], [.48, [255, 255, 255, 250]]];
const NONE = [0, 0, 0, 0];
function blue(depth) {
  if (depth < .03) return NONE;
  const l = Math.log10(depth), k = DEPTHS.findIndex(s => l < s[0]);
  if (k < 1) return DEPTHS.at(-1)[1];
  const [[a, from], [b, to]] = [DEPTHS[k - 1], DEPTHS[k]], t = (l - a) / (b - a);
  return from.map((v, i) => v + t * (to[i] - v));
}

const LAYERS = { quakes: ['quakes'], events: ['events'], fires: ['fires'], warnings: ['warn-area', 'warn-edge', 'warn-town'], coverage: ['blind'], rain: ['rain'] };
const TOUCH = ['events', 'quakes', 'warn-town', 'fires', 'warn-area'];

export class Globe {
  /** hooks: {pick(kind, properties, at), ask(at), point(at, metres), broken(source)} */
  constructor(box, lang, hooks) {
    this.hooks = hooks;
    this.pins = new Map();
    this.shown = {};
    this.kept = {};
    this.until = null;
    this.frame();
    const gl = this.map = new GL({
      container: box, style: style(lang), center: [127, 24], zoom: this.whole(24), maxPitch: 80, maxZoom: 17,
      attributionControl: { compact: true }, localIdeographFontFamily: 'Pretendard, "Malgun Gothic", "Apple SD Gothic Neo", sans-serif',
    });
    this.ready = new Promise(done => gl.once('style.load', done)).then(() => this.dress());
    gl.on('click', e => this.click(e));
    gl.on('mousemove', e => {
      clearTimeout(this.wait);
      this.wait = setTimeout(() => {
        gl.getCanvas().style.cursor = this.under(e.point) ? 'pointer' : '';
        this.hooks.point([e.lngLat.lng, e.lngLat.lat], this.metres(e.lngLat));
      }, 40);
    });
    gl.on('error', e => this.hooks.broken(e.sourceId || '', e.error));
    gl.on('zoom', () => box.classList.toggle('far', gl.getZoom() < 5));
    box.classList.add('far');
    for (const type of ['pointerdown', 'wheel', 'keydown']) box.addEventListener(type, () => this.rest(), { passive: true });
    new ResizeObserver(() => this.frame()).observe(box);
    this.frame();
    setInterval(() => gl.getSource('night')?.setData(night(Date.now())), 5 * 60e3);
  }

  dress() {
    const gl = this.map;
    gl.setTerrain({ source: 'height', exaggeration: 1 });  // true height, nothing stretched
    if (innerWidth <= 860) gl.getContainer().querySelector('.maplibregl-ctrl-attrib')?.classList.remove('maplibregl-compact-show');
    for (const [name, colour] of [['hatch', 'rgba(214,226,238,.62)'], ['hatch-lost', 'rgba(255,122,107,.95)']]) {
      const c = new OffscreenCanvas(16, 16).getContext('2d');
      c.strokeStyle = colour; c.lineWidth = 1.7;
      for (const x of [-16, 0, 16]) { c.beginPath(); c.moveTo(x - 2, 18); c.lineTo(x + 18, -2); c.stroke(); }
      if (!gl.hasImage(name)) gl.addImage(name, c.getImageData(0, 0, 16, 16), { pixelRatio: 2 });
    }
    gl.addLayer({ id: 'blind', type: 'fill', source: 'coverage', paint: { 'fill-pattern': ['match', ['get', 'state'], 'failed', 'hatch-lost', 'hatch'], 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 1, .5, 6, .4, 11, .16] } }, 'warn-area');
    for (const [kind, draw] of Object.entries(SIGNS)) {
      SIGN_COLOURS.forEach((colour, level) => {
        const c = new OffscreenCanvas(64, 64).getContext('2d');
        c.fillStyle = colour; c.strokeStyle = '#fff'; c.lineWidth = 4;
        c.beginPath(); c.arc(32, 32, 28, 0, 7); c.fill(); c.stroke();
        c.fillStyle = '#fff'; c.lineCap = 'round'; draw(c);
        if (!gl.hasImage(`${kind}-${level}`)) gl.addImage(`${kind}-${level}`, c.getImageData(0, 0, 64, 64));
      });
    }
  }

  /** Settles once what was received can really be seen. */
  seen(name) {
    return new Promise(done => {
      const look = e => {
        if ((e.type === 'sourcedata' && e.sourceId !== name) || !this.map.isSourceLoaded(name)) return;
        this.map.off('sourcedata', look); this.map.off('idle', look);
        done();
      };
      this.map.on('sourcedata', look); this.map.on('idle', look);
    });
  }

  /** The zoom at which the whole Earth fits the free part of the screen. */
  whole(lat) {
    const p = this.pad || { left: 0, right: 0, top: 0, bottom: 0 };
    const free = Math.min(innerWidth - p.left - p.right, innerHeight - p.top - p.bottom);
    return Math.max(0, Math.log2(free * 1.02 / 163 * Math.cos(lat * Math.PI / 180)));
  }

  /** Panels cover part of the map, so its middle is the middle of what is left. */
  frame() {
    const wide = innerWidth > 860;
    const sheet = document.getElementById('people').getBoundingClientRect().height;
    const card = document.getElementById('card').getBoundingClientRect(), side = document.getElementById('people').getBoundingClientRect().width;
    this.pad = wide ? { left: side, right: card.width, top: 0, bottom: 56 } : { left: 0, right: 0, top: 48, bottom: Math.min(Math.max(sheet, card.height - 56), innerHeight * .6) + 56 };
    if (this.map && !this.map.isMoving()) this.map.easeTo({ padding: this.pad, duration: CALM.matches ? 0 : 250 });
  }

  spin() {
    if (CALM.matches || this.turning) return;
    let before = performance.now();
    const start = before;
    this.turning = true;
    const step = now => {
      if (!this.turning) return;
      if (now - start > 45e3) return this.rest();  // enough to show it is a globe; then let the computer rest
      const c = this.map.getCenter();
      this.map.setCenter([c.lng + (now - before) * .0022, c.lat]);
      before = now;
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  rest() { this.turning = false; }

  home() {
    this.rest();
    const lat = 24;
    this.map.flyTo({ center: [this.map.getCenter().lng, lat], zoom: this.whole(lat), pitch: 0, bearing: 0, duration: 2200, padding: this.pad });
  }
  zoom(by) { this.rest(); this.map.easeTo({ zoom: this.map.getZoom() + by, duration: 300 }); }
  north() { this.rest(); this.map.easeTo({ bearing: 0, duration: 500 }); }
  tilt() { this.rest(); this.map.easeTo({ pitch: this.map.getPitch() > 30 ? 0 : 65, duration: 900 }); }
  fly(at, zoom = 11.3, pitch = 62) {
    this.rest();
    this.map.flyTo({ center: at, zoom, pitch, bearing: pitch ? -18 : 0, duration: 4200, curve: 1.5, padding: this.pad });
  }

  speak(lang) {
    for (const id of ['country', 'city', 'town', 'village']) this.map.setLayoutProperty(id, 'text-field', named(lang));
    this.map.setLayoutProperty('peak', 'text-field', peak(lang));
  }

  base(kind) {
    for (const id of ['earth', 'close']) this.map.setLayoutProperty(id, 'visibility', kind === 'relief' ? 'none' : 'visible');
    this.map.setLayoutProperty('relief', 'visibility', kind === 'relief' ? 'visible' : 'none');
  }

  put(name, answer) {
    this.kept[name] = answer;
    if (name !== 'rain') {
      this.map.getSource(name).setData(answer.data);
      return this.seen(name);
    }
    if (this.tiles === answer.tiles) return;
    if (this.map.getLayer('rain')) { this.map.removeLayer('rain'); this.map.removeSource('rain'); }
    this.tiles = answer.tiles;
    if (!answer.tiles?.startsWith('https://gibs.earthdata.nasa.gov/')) return;
    this.map.addSource('rain', { type: 'raster', tileSize: 256, maxzoom: 6, tiles: [answer.tiles] });
    this.map.addLayer({ id: 'rain', type: 'raster', source: 'rain', paint: { 'raster-opacity': ['interpolate', ['linear'], ['zoom'], 3, .8, 9, .45] } }, 'warn-area');
    this.show('rain', this.shown.rain);
  }

  show(name, on) {
    this.shown[name] = on;
    for (const id of LAYERS[name]) if (this.map.getLayer(id)) this.map.setLayoutProperty(id, 'visibility', on === false ? 'none' : 'visible');
  }

  /** Shows earthquakes and fires as they stood at `t`; newer ones are brighter. */
  time(t, live) {
    const upTo = live ? null : ['<=', ['get', 't'], t];
    this.map.setFilter('quakes', upTo);
    this.map.setFilter('fires', upTo);
    const age = ['-', t, ['get', 't']];
    this.map.setPaintProperty('quakes', 'circle-opacity', ['interpolate', ['linear'], age, 0, .75, 2 * HOUR, .42, 24 * HOUR, .16]);
    this.map.setPaintProperty('quakes', 'circle-stroke-opacity', ['interpolate', ['linear'], age, 0, 1, 24 * HOUR, .6]);
    for (const name of ['warnings', 'coverage', 'events', 'rain']) {
      for (const id of LAYERS[name]) if (this.map.getLayer(id)) this.map.setLayoutProperty(id, 'visibility', live && this.shown[name] !== false ? 'visible' : 'none');
    }
  }

  /** A ring on the spot that is being checked. */
  spot(at) {
    this.ring?.remove();
    this.ring = null;
    if (!at) return;
    const el = document.createElement('div');
    el.className = 'spot';
    this.ring = new Marker({ element: el, opacityWhenCovered: '0' }).setLngLat(at).addTo(this.map);
  }

  /** The name on the map closest to a point, once the map there has been drawn. */
  async named(at, lang) {
    const gl = this.map;
    if (gl.getZoom() < 6) gl.flyTo({ center: at, zoom: 7, pitch: 0, duration: 1600, padding: this.pad });
    await Promise.race([new Promise(done => gl.once('idle', done)), new Promise(done => setTimeout(done, 5000))]);
    const { x, y } = gl.project(at);
    const near = gl.queryRenderedFeatures([[x - 110, y - 110], [x + 110, y + 110]], { layers: ['city', 'town', 'village'] })
      .map(f => ({ name: (lang === 'ko' && f.properties['name:ko']) || f.properties['name:en'] || f.properties.name, d: km(at, f.geometry.coordinates) }))
      .filter(f => f.name && f.d < 40).sort((a, b) => a.d - b.d)[0];
    return near?.name || '';
  }

  links(from, to) {
    this.map.getSource('links')?.setData({ type: 'FeatureCollection', features: to.map(t => ({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: arc(from, t) } })) });
  }

  /** list: [{id, at, el}]. Elements are kept, so a refresh does not make them blink. */
  places(list) {
    const ids = new Set(list.map(p => p.id));
    for (const [id, m] of this.pins) if (!ids.has(id)) { m.remove(); this.pins.delete(id); }
    for (const p of list) {
      this.pins.get(p.id)?.remove();
      this.pins.set(p.id, new Marker({ element: p.el, anchor: 'bottom', opacityWhenCovered: '0' }).setLngLat(p.at).addTo(this.map));
    }
  }

  metres(at) {
    const z = this.map.queryTerrainElevation(at);
    return z === null || this.map.getZoom() < 5 ? null : Math.round(z / 10) * 10;  // the ground data is no finer than that
  }
  under({ x, y }) {
    const ids = TOUCH.filter(id => this.map.getLayer(id));
    const found = this.map.queryRenderedFeatures([[x - 5, y - 5], [x + 5, y + 5]], { layers: ids });
    return found.sort((a, b) => ids.indexOf(a.layer.id) - ids.indexOf(b.layer.id))[0];
  }
  click(e) {
    const f = this.under(e.point);
    const here = [e.lngLat.lng, e.lngLat.lat];
    if (!f) return this.hooks.ask(here);
    const kind = f.layer.id.startsWith('warn') ? 'warnings' : f.layer.id;
    // Vector tiles flatten lists into text, so take the original where there is one.
    const own = f.properties.id && this.kept[kind]?.data.features.find(x => x.properties.id === f.properties.id);
    const at = f.geometry.type === 'Point' ? (own || f).geometry.coordinates : here;
    this.hooks.pick(kind, kind === 'warnings' ? this.stack(e.point, own.properties) : own ? own.properties : f.properties, at);
  }
  /** Warnings lie on top of each other: gather everything in force at one point. */
  stack(point, top) {
    const ids = new Set(this.map.queryRenderedFeatures(point, { layers: ['warn-area'] }).map(f => f.properties.id));
    const all = this.kept.warnings.data.features.filter(f => ids.has(f.properties.id)).flatMap(f => f.properties.items);
    const seen = new Set();
    const items = [...top.items, ...all].filter(i => !seen.has(i.title) && seen.add(i.title)).sort((a, b) => b.grade - a.grade);
    return { ...top, items };
  }

  /** Lays water over the ground: `ground` says where, wet() how deep. */
  flood(ground) {
    this.dry();
    const c = document.createElement('canvas');
    c.width = c.height = ground.n;
    this.water = { c, paint: c.getContext('2d'), image: new ImageData(ground.n, ground.n) };
    this.map.addSource('water', { type: 'canvas', canvas: c, coordinates: ground.corners, animate: true });
    this.map.addLayer({ id: 'water', type: 'raster', source: 'water', paint: { 'raster-fade-duration': 0, 'raster-opacity': .92 } }, 'links');
    for (const name of ['warnings', 'coverage', 'fires', 'rain']) for (const id of LAYERS[name]) if (this.map.getLayer(id)) this.map.setLayoutProperty(id, 'visibility', 'none');
  }
  wet(depth) {
    if (!this.water) return;
    const { paint, image } = this.water, d = image.data;
    for (let i = 0; i < depth.length; i++) {
      const [r, g, b, a] = blue(depth[i]);
      d[i * 4] = r; d[i * 4 + 1] = g; d[i * 4 + 2] = b; d[i * 4 + 3] = a;
    }
    paint.putImageData(image, 0, 0);
    this.map.triggerRepaint();
  }
  /** The picture no longer changes: stop redrawing it. */
  still() { setTimeout(() => this.map.getSource('water')?.pause(), 1500); }
  dry() {
    if (!this.water) return;
    this.water = null;
    this.map.removeLayer('water'); this.map.removeSource('water');
    for (const name of ['warnings', 'coverage', 'fires', 'rain']) this.show(name, this.shown[name]);
  }
}
