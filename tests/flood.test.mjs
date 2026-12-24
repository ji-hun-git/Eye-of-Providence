import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Flood, lie } from '../anbu/web/flood.js';

function advance(f, seconds, rain = 0) {
  while (f.t < seconds) f.step(Math.min(f.limit(), seconds - f.t), rain);
}

test('a lake at rest over uneven ground stays at rest', () => {
  const n = 40, z = Float32Array.from({ length: n * n }, (_, i) => 5 + 2 * Math.sin(i % n / 4) * Math.cos(Math.floor(i / n) / 5));
  const f = new Flood(z, n, 30, { walls: true });
  for (let i = 0; i < f.h.length; i++) f.h[i] = 8 - z[i];
  advance(f, 3600);
  assert.ok(Math.max(...f.h.map((h, i) => Math.abs(z[i] + h - 8))) < 1e-9);
});

test('no water is made or lost on rough ground, and none is negative', () => {
  const n = 64;
  let seed = 7;
  const z = Float32Array.from({ length: n * n }, (_, i) => 50 + 3 * (i % n) + ((seed = seed * 16807 % 2147483647) / 2147483647) * 30);
  const f = new Flood(z, n, 30);
  advance(f, 7200, 100 / 3.6e6);
  assert.ok(Math.abs(f.fell - f.left - f.stored) / f.fell < 1e-9);
  assert.ok(f.h.every(h => h >= 0 && Number.isFinite(h)));
});

test('steady rain on an even slope reaches the depth Manning\'s equation gives', () => {
  const n = 60, dx = 30, slope = .01, rain = 100 / 3.6e6, rough = .05;
  const z = Float32Array.from({ length: n * n }, (_, i) => 100 - (i % n) * dx * slope);
  const f = new Flood(z, n, dx, { rough });
  advance(f, 3 * 3600, rain);
  for (const x of [15, 30, 45]) {
    const want = (rough * rain * (x + .5) * dx / Math.sqrt(slope)) ** .6, got = f.h[30 * n + x];
    assert.ok(Math.abs(got - want) / want < .05, `cell ${x}: ${got.toFixed(4)} m, expected ${want.toFixed(4)} m`);
  }
});

test('a wave running over flat ground keeps the exact shape (Hunter et al. 2005)', () => {
  const n = 100, dx = 25, u = 1, rough = .03, end = 1500;
  const exact = (x, t) => (u * t > x ? (7 / 3 * rough * rough * u * u * (u * t - x)) ** (3 / 7) : 0);
  const f = new Flood(new Float32Array(n * n).fill(10), n, dx, { rough, walls: true });
  while (f.t < end) {
    for (let y = 0; y < n; y++) f.h[y * n] = exact(0, f.t);
    f.step(Math.min(f.limit(), 2, end - f.t));
  }
  let error = 0, cells = 0;
  for (let x = 1; x < 52; x++) { error += (f.h[50 * n + x] - exact(x * dx, end)) ** 2; cells++; }
  error = Math.sqrt(error / cells);
  assert.ok(error < .03, `rms error ${error.toFixed(3)} m against a wave ${exact(0, end).toFixed(2)} m deep`);
});

test('water gathers in the hollow, not on the hill', () => {
  const n = 41, z = Float32Array.from({ length: n * n }, (_, i) => 20 + ((i % n - 20) ** 2 + (Math.floor(i / n) - 20) ** 2) / 20);
  const f = new Flood(z, n, 30, { walls: true });
  advance(f, 3600, 60 / 3.6e6);
  assert.ok(f.h[20 * n + 20] > 1 && f.h[2 * n + 2] < .05);
  assert.equal(Math.round(lie(z, n, 30, 5, 20).above * 100) / 100, 11.25);
});
