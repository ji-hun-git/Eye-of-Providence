/** Rain on real ground: where the water runs and where it stands.
 *
 * Two-dimensional shallow water without the advection term (the "local
 * inertial" equations of Bates et al. 2010, with the smoothing of de Almeida
 * et al. 2012), on a square grid. tests/flood.test.mjs holds it against
 * solutions known exactly.
 */
const G = 9.81, THETA = 0.8, DRY = 1e-4;

export class Flood {
  /** z: ground height in metres, n by n, row 0 in the north. dx: cell size in metres. */
  constructor(z, n, dx, { rough = 0.05, walls = false } = {}) {
    Object.assign(this, { z, n, dx, rough, walls, t: 0, fell: 0, left: 0 });
    const size = n * n;
    this.h = new Float64Array(size);
    this.qx = new Float64Array(size); this.qy = new Float64Array(size);  // through the east and south side of each cell, m²/s
    this.nx = new Float64Array(size); this.ny = new Float64Array(size);
    this.out = new Float64Array(size);
  }

  /** The longest step that stays stable: a wave must not cross a cell. */
  limit() {
    let deep = 0;
    for (const h of this.h) if (h > deep) deep = h;
    return Math.min(10, 0.5 * this.dx / Math.sqrt(G * Math.max(deep, 0.02)));
  }

  flow(a, b, q, before, after, dt) {
    const { z, h, dx, rough } = this, ea = z[a] + h[a], eb = z[b] + h[b];
    const deep = Math.max(ea, eb) - Math.max(z[a], z[b]);
    if (deep <= DRY) return 0;
    const smooth = THETA * q + (1 - THETA) / 2 * (before + after);
    const next = (smooth - G * deep * dt * (eb - ea) / dx) / (1 + G * dt * rough * rough * Math.abs(q) / (deep * deep * Math.cbrt(deep)));
    const most = deep * Math.sqrt(G * deep);  // without advection the scheme cannot carry faster-than-wave flow
    return next > most ? most : next < -most ? -most : next;
  }

  /** rain in metres per second */
  step(dt, rain = 0) {
    const { z, h, n, dx, qx, qy, nx, ny, out } = this;
    for (let y = 0, i = 0; y < n; y++) {
      for (let x = 0; x < n; x++, i++) {
        nx[i] = x < n - 1 ? this.flow(i, i + 1, qx[i], x ? qx[i - 1] : qx[i], x < n - 2 ? qx[i + 1] : qx[i], dt) : 0;
        ny[i] = y < n - 1 ? this.flow(i, i + n, qy[i], y ? qy[i - n] : qy[i], y < n - 2 ? qy[i + n] : qy[i], dt) : 0;
      }
    }
    // Nobody can give away more water than they have.
    for (let i = 0; i < out.length; i++) {
      const x = i % n;
      const gives = Math.max(nx[i], 0) + Math.max(ny[i], 0) + (x ? Math.max(-nx[i - 1], 0) : 0) + (i >= n ? Math.max(-ny[i - n], 0) : 0);
      out[i] = gives * dt > h[i] * dx ? h[i] * dx / (gives * dt) : 1;
    }
    for (let i = 0; i < out.length; i++) {
      if (nx[i]) nx[i] *= nx[i] > 0 ? out[i] : out[i + 1];
      if (ny[i]) ny[i] *= ny[i] > 0 ? out[i] : out[i + n];
    }
    const wet = rain * dt, k = dt / dx, cell = dx * dx;
    for (let i = 0; i < h.length; i++) {
      const x = i % n;
      h[i] = Math.max(0, h[i] + wet + k * ((x ? nx[i - 1] : 0) - nx[i] + (i >= n ? ny[i - n] : 0) - ny[i]));
      if (z[i] <= 0) { this.left += h[i] * cell; h[i] = 0; }  // the sea takes everything
    }
    this.fell += wet * cell * h.length;
    if (!this.walls) this.edge(dt);
    [this.qx, this.nx, this.qy, this.ny] = [nx, qx, ny, qy];
    this.t += dt;
  }

  /** Water at the rim runs off at the speed its own slope allows. */
  edge(dt) {
    const { z, h, n, dx, rough } = this;
    const drain = (i, inner) => {
      if (h[i] <= DRY) return;
      const slope = Math.max(0.001, (z[inner] + h[inner] - z[i] - h[i]) / dx);
      const gone = Math.min(h[i], h[i] ** (5 / 3) * Math.sqrt(slope) / rough * dt / dx);
      h[i] -= gone; this.left += gone * dx * dx;
    };
    for (let k = 0; k < n; k++) { drain(k, k + n); drain(n * (n - 1) + k, n * (n - 2) + k); drain(k * n, k * n + 1); drain(k * n + n - 1, k * n + n - 2); }
  }

  get stored() { let s = 0; for (const h of this.h) s += h; return s * this.dx * this.dx; }
}

/** Height, how far above the lowest ground within a kilometre, and steepness, at one cell. */
export function lie(z, n, dx, x, y) {
  const i = y * n + x, reach = Math.round(1000 / dx);
  let low = Infinity;
  for (let v = Math.max(0, y - reach); v <= Math.min(n - 1, y + reach); v++) {
    for (let u = Math.max(0, x - reach); u <= Math.min(n - 1, x + reach); u++) if (Math.hypot(u - x, v - y) <= reach) low = Math.min(low, z[v * n + u]);
  }
  const slope = Math.atan(Math.hypot((z[i + 1] - z[i - 1]) / (2 * dx), (z[i + n] - z[i - n]) / (2 * dx))) * 180 / Math.PI;
  return { height: z[i], above: z[i] - Math.max(low, Math.min(0, z[i])), slope };
}

const ZOOM = 12, TILE = 256;
export const SIZE = 256;

/** The ground around a point, from the same tiles the globe is drawn with: 256 cells of about 30 m. */
export async function ground(lon, lat) {
  const world = TILE * 2 ** ZOOM, r = Math.PI / 180;
  const px = (lon + 180) / 360 * world, py = (1 - Math.asinh(Math.tan(lat * r)) / Math.PI) / 2 * world;
  const left = Math.round(px) - SIZE / 2, top = Math.round(py) - SIZE / 2;
  const canvas = new OffscreenCanvas(SIZE, SIZE), c = canvas.getContext('2d', { willReadFrequently: true });
  const jobs = [];
  for (let ty = Math.floor(top / TILE); ty * TILE < top + SIZE; ty++) {
    for (let tx = Math.floor(left / TILE); tx * TILE < left + SIZE; tx++) {
      jobs.push(fetch(`https://s3.amazonaws.com/elevation-tiles-prod/terrarium/${ZOOM}/${(tx + 2 ** ZOOM) % 2 ** ZOOM}/${ty}.png`).then(async a => {
        if (!a.ok) throw new Error(`${a.status} for the ground`);
        const tile = await createImageBitmap(await a.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
        c.drawImage(tile, tx * TILE - left, ty * TILE - top);
      }));
    }
  }
  await Promise.all(jobs);
  const d = c.getImageData(0, 0, SIZE, SIZE).data, z = new Float32Array(SIZE * SIZE);
  for (let i = 0; i < z.length; i++) z[i] = d[i * 4] * 256 + d[i * 4 + 1] + d[i * 4 + 2] / 256 - 32768;
  const degree = (x, y) => [x / world * 360 - 180, Math.atan(Math.sinh(Math.PI * (1 - 2 * y / world))) / r];
  return {
    z, n: SIZE, dx: 40075016.686 * Math.cos(lat * r) / world, x: SIZE / 2, y: SIZE / 2,
    corners: [degree(left, top), degree(left + SIZE, top), degree(left + SIZE, top + SIZE), degree(left, top + SIZE)],
  };
}
