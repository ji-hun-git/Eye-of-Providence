import { Flood } from './flood.js';

/** in: {z, n, dx, x, y, rain (mm/h), hours, after}. out: a picture of the water about every 60 ms. */
onmessage = ({ data }) => {
  const { z, n, dx, x, y, rain, hours, after } = data;
  const f = new Flood(z, n, dx), stop = hours * 3600, end = stop + after * 3600;
  let most = 0, when = 0;
  const run = () => {
    const until = performance.now() + 60;
    while (performance.now() < until && f.t < end) {
      const next = f.t < stop ? stop : end;
      f.step(Math.min(f.limit(), next - f.t), f.t < stop ? rain / 3.6e6 : 0);
      if (next - f.t < 1e-6) f.t = next;
    }
    let deep = 0, area = 0, here = 0;
    for (let i = 0; i < f.h.length; i++) { if (f.h[i] > deep) deep = f.h[i]; if (f.h[i] >= .3) area++; }
    for (let v = y - 1; v <= y + 1; v++) for (let u = x - 1; u <= x + 1; u++) here = Math.max(here, f.h[v * n + u]);
    if (here > most) { most = here; when = f.t; }
    const h = Float32Array.from(f.h);
    postMessage({ t: f.t, h, deep, here, most, when, area: area * dx * dx, fell: Math.min(f.t, stop) / 3600 * rain,
      off: f.fell ? Math.abs(f.fell - f.left - f.stored) / f.fell : 0, done: f.t >= end }, [h.buffer]);
    if (f.t < end) setTimeout(run);
  };
  run();
};
